"""Abonelik uclari: RevenueCat webhook'u ve istemci icin durum sorgusu.

Abonelik durumunun **tek yazma yolu** buradaki webhook'tur. Istemci kendi
abonelik kaydini yazamaz (``users/{uid}/private/**`` Firestore kurallarinda
istemciye kapalidir), cunku aksi halde ucretli icerik istemci tarafindan
acilabilirdi.

RevenueCat'in `app_user_id` alani Firebase uid'sidir; istemci satin alma
oncesi `Purchases.logIn(uid)` cagirir.
"""
from __future__ import annotations

import datetime as dt
import logging
import secrets
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from core import config, entitlements, revenuecat, wallet
from core import firestore as firestore_client
from core.auth import AuthUser, get_current_user
from core.i18n import get_language
from core.messages import text

logger = logging.getLogger(__name__)
router = APIRouter()

#: Aboneligi baslatan/surduren olaylar.
_ACTIVATING_EVENTS = {
    "INITIAL_PURCHASE", "RENEWAL", "TRIAL_STARTED", "TRIAL_CONVERTED",
    "UNCANCELLATION", "PRODUCT_CHANGE", "SUBSCRIPTION_EXTENDED",
}

#: Erisimi hemen bitiren olaylar.
#:
#: `REFUND` yalnız TAKMA AD: RevenueCat'in olay listesinde böyle bir tür
#: YOK (belgede yalnız `REFUND_REVERSED` var). İade `CANCELLATION` +
#: `cancel_reason=CUSTOMER_SUPPORT` olarak gelir — bkz. `_iade_iptali_mi`.
_DEACTIVATING_EVENTS = {"EXPIRATION", "SUBSCRIPTION_PAUSED", "REFUND"}

#: Otomatik yenilemeyi kapatan ama erisimi SURDUREN olaylar.
#: RevenueCat'te CANCELLATION çoğunlukla "iptal edildi" degil "yenilenmeyecek"
#: demektir; kullanici odedigi donemin sonuna kadar erisimini korur.
#: Abonelikte TEK İSTİSNA `cancel_reason=CUSTOMER_SUPPORT`: o iade demektir
#: ve ayrı dallanır (`_iade_iptali_mi`). İstisna olmasaydı Apple'dan
#: parasını geri alan abone "yenilenmeyecek ama açık" yazılır, son
#: kullanmasız olayda erişimi hiç kapanmazdı. (Paket ürününde her
#: CANCELLATION iadedir — o ayrım webhook'un paket dalında.)
_CANCELLATION_EVENTS = {"CANCELLATION", "BILLING_ISSUE"}

#: İade geri alındı (belgenin olay tablosunda yalnız App Store sütunu
#: işaretli). Paket dalında iadede düşülen kredi geri yüklenir; abonelik
#: dalında gelir defterine parasal yazılır ve erişim olayın son
#: kullanmasına göre açılır — iadenin aynı doktrini: para defterde, erişim
#: RevenueCat'in bildirdiği tarihte. Abonelikte eskiden "bilinmeyen olay"
#: diye onaylanıp geçiliyordu: mağaza parayı yeniden aldığı hâlde gelir
#: iade olarak kalıyor, erişim kapalı kalıyordu.
_REFUND_REVERSED_EVENT = "REFUND_REVERSED"

#: Eşleşmeyen paket geri almasının denetim izi adı, cüzdanın `durum`una
#: göre (bkz. `wallet.reverse_refund`). Ad panelde elle yapılacak işi
#: söyler; o yüzden elle işi FARKLI iki durum aynı adı taşımaz, adı da
#: ölçülenden fazlasını söylemez:
#:
#: * `already_reversed` — bu işlemin iadesi başka bir geri alma olayıyla
#:   ZATEN geri yüklendi: elle kredi ÇİFT kredi olur, verilmez.
#: * `unlinked` (`urun_farkli`, `baglanti_yok`) — iade bu kimlikle
#:   düşülmüş ama bu geri almaya bağlanamadı (bağlı iade başka ürünün ya da
#:   bağlantı dokümanı yok). Elle kredi gerekebilir; karar `iadeDusulen`
#:   ile verilir. İkisinde iş aynı yönde, ad ortak.
#: * `no_debit_for_txn` — ölçülen yalnız şu: bu işlem kimliğini taşıyan
#:   `refund-*` kaydı yok. İadenin hiç düşülmediği ÖLÇÜLMEDİ (başka
#:   kimlikle ya da kimliksiz düşülmüş olabilir); ayırmak için kullanıcının
#:   `refund-*` kayıtlarına bakılır.
#: * `untraceable` — olayda işlem kimliği yok, arama yapılamadı.
#: * `lookup_failed` — `refund-*` araması düştü; bu kimlikle düşüm olup
#:   olmadığı ölçülemedi.
_GERI_ALMA_IZI = {
    wallet.GERI_ALMA_ISLEM_KIMLIGI_YOK: "billing.refund_reversal_untraceable",
    wallet.GERI_ALMA_DUSULMUS_IADE_YOK:
        "billing.refund_reversal_no_debit_for_txn",
    wallet.GERI_ALMA_ZATEN_GERI_ALINDI:
        "billing.refund_reversal_already_reversed",
    wallet.GERI_ALMA_URUN_FARKLI: "billing.refund_reversal_unlinked",
    wallet.GERI_ALMA_BAGLANTI_YOK: "billing.refund_reversal_unlinked",
    wallet.GERI_ALMA_OLCULEMEDI: "billing.refund_reversal_lookup_failed",
}


def _iade_iptali_mi(event: dict[str, Any]) -> bool:
    """Bu CANCELLATION bir İADE mi? (U16)

    RevenueCat belgesi: CANCELLATION "bir abonelik ya da yenilenmeyen satın
    alma iptal edildi ya da iade edildi" demektir; iadeyi ayıran
    `cancel_reason=CUSTOMER_SUPPORT`tur (Apple desteğinden iade, RevenueCat
    üzerinden Google Play iadesi, Amazon/web iadesi). Belgenin "Refund"
    örnek olayı tam bu şekil ve fiyatı negatif. `UNSUBSCRIBE`,
    `BILLING_ERROR`, `PRICE_INCREASE`… iade DEĞİL — onlar bugünkü
    "yenilenmeyecek" yolunda kalır.
    """
    return (str(event.get("type") or "").upper() == "CANCELLATION"
            and str(event.get("cancel_reason") or "").upper()
            == "CUSTOMER_SUPPORT")


#: Parasal anlami olan olaylar — append-only gelir defterine yazilir (W3).
#: TRIAL_STARTED bilerek yok: deneme baslangicinda para el degistirmez.
_REVENUE_EVENTS = {
    "INITIAL_PURCHASE", "RENEWAL", "TRIAL_CONVERTED",
    "NON_RENEWING_PURCHASE", "REFUND",
}

#: Parasal OLMAYAN ama abonelik geçmişi için anlamlı olaylar (AD5). Aynı
#: deftere `price=0, monetary=false` ile yazılır: `private/subscription`
#: `set()` ile ezildiği için "ne zaman iptal etti, ödeme sorunu ne zaman
#: başladı" sorusunun tek kalıcı cevabı bu kayıtlardır. Panel gelir
#: toplamlarında `monetary` süzgeciyle ayrışırlar.
_NON_MONETARY_EVENTS = {
    "CANCELLATION", "BILLING_ISSUE", "EXPIRATION", "SUBSCRIPTION_PAUSED",
    "TRIAL_STARTED", "UNCANCELLATION", "PRODUCT_CHANGE",
    "SUBSCRIPTION_EXTENDED",
}

#: RevenueCat ortamı: `PRODUCTION` | `SANDBOX`. Alanı olmayan eski
#: olaylar backfill'de SANDBOX etiketlenir (kapalı test öncesi gerçek
#: satış yok); webhook'ta alan yoksa PRODUCTION varsayılır — canlıda
#: RevenueCat alanı her olayda gönderir.
_DEFAULT_ENVIRONMENT = "PRODUCTION"


def _environment(event: dict[str, Any]) -> str:
    return str(event.get("environment") or _DEFAULT_ENVIRONMENT).upper()

#: Aboneligi bir kimlikten digerine tasiyan olay.
#:
#: Anonim bir kimlikle satin alma yapilip sonra oturum acildiginda RevenueCat
#: kaydi devreder ve bu olayi gonderir. Islenmezse abonelik anonim dokumanda
#: kalir, kullanicinin uid'i altinda hicbir sey olmaz ve odeme yapmis kullanici
#: kilitli ekranla kalir.
#:
#: Bu olayin yukunde `app_user_id` YOKTUR; kimlikler `transferred_from` ve
#: `transferred_to` listelerinde gelir.
_TRANSFER_EVENT = "TRANSFER"

#: Abonelik kaydının olaydan değil RevenueCat REST OKUMASINDAN doğduğunu
#: söyleyen `kaynak` değeri. Ölçüleni yanlış adla sunmamak için: kayıt bir
#: mağaza olayının değil bir okumanın ürünü. Sonraki her webhook `set()` ile
#: tam yazdığı için alan kendiliğinden kalkar; yani alanın VARLIĞI "henüz
#: bir olayla doğrulanmadı" demek (panelin 360 görünümünde ham görünür).
_REST_KAYNAGI = "revenuecat-rest"

#: Anonim RevenueCat kimliklerinin öneki. Bu kimliklerin `users` dokümanı
#: yoktur; REST yedeği onlar için ÇAĞRILMAZ (bkz. `_rest_ile_devir`).
_ANONIM_ONEK = "$RCAnonymousID:"


class SubscriptionStatus(BaseModel):
    active: bool
    product_id: str | None = None
    expires_at: str | None = None
    will_renew: bool | None = None
    is_trial: bool | None = None
    #: OT6: sunucu taraflı 3 günlük deneme — paywall'daki geri sayım.
    #: Yalnız deneme aktifken dolu; mağaza aboneliğinde None.
    trial_days_left: int | None = None


@router.get("/status", response_model=SubscriptionStatus)
def status(user: AuthUser = Depends(get_current_user)):
    """Istemcinin arayuzu kilitlemek icin sordugu durum.

    Istemci RevenueCat SDK'sinin yerel durumunu da gorur; bu uc sunucunun
    gordugu gercegi doner ve ikisi ayrisirsa sunucu esas alinir.
    """
    subscription = entitlements.get_subscription(user.uid)
    expires_at = subscription.get("expiresAt")
    # OT6: mağaza aboneliği yokken deneme dönemi de "açık" sayılır
    # (is_subscriber zaten öyle diyor); istemci geri sayımı buradan okur.
    deneme_kalan = (None if subscription.get("active")
                    else entitlements.trial_days_left(user.uid))
    return SubscriptionStatus(
        # `is_subscriber` ile aynı kaynağa bakar — ham `active` alanına DEĞİL.
        #
        # İkisi ayrışabiliyordu: `RYTHO_FORCE_PLUS=1` ile uçlar açılıyor ama
        # bu uç "kapalı" diyordu, dolayısıyla istemci kilitli kart gösterip
        # kullanıcıyı çalışan bir özelliğe sokmuyordu. Bu ucun sözleşmesi
        # "sunucunun gördüğü gerçek"; sunucu çağrıyı kabul edecekse burada da
        # açık görünmeli, aksi halde istemci ile sunucu ayrışır.
        active=entitlements.is_subscriber(user.uid),
        product_id=subscription.get("productId"),
        expires_at=expires_at.isoformat() if hasattr(expires_at, "isoformat") else None,
        will_renew=subscription.get("willRenew"),
        is_trial=subscription.get("isTrial") or (deneme_kalan is not None),
        trial_days_left=deneme_kalan,
    )


class WalletStatus(BaseModel):
    allowance: int
    purchased: int
    total: int
    monthly_allowance: int
    allowance_resets_at: str | None = None
    costs: dict[str, int]
    #: Ürün kimliği -> paket adedi (`wallet.TOKEN_PACKS`). İstemci bunu
    #: kendi sabitinden çiziyordu; sayı burada ve webhook'ta tek kaynaktan
    #: gelsin diye yanıta girdi. Abone olmayana da döner (monthly_allowance
    #: gibi) — mağaza ekranı herkese görünüyor.
    packs: dict[str, int]


@router.get("/wallet", response_model=WalletStatus)
def wallet_status(user: AuthUser = Depends(get_current_user)):
    """İstemcinin bakiye göstergesi ve kredi mağazası için tek gerçek.

    Bedel tablosu VE paket adetleri buradan okunur; paket içerikleri satın
    alma sonrası webhook'la sunucuda yüklenir (istemciden gelen hiçbir
    sayıya güvenilmez — adet yalnız gösterim içindir).
    """
    # KT2: consent çağrısı düşmüşse deneme jetonunu ilk cüzdan okuması
    # tamamlar (defterle idempotent — çift yükleme imkânsız).
    wallet.ensure_trial_tokens(user.uid)
    cuzdan = wallet.get_wallet(user.uid)
    # Okunamayan cüzdan 200 DÖNMEZ. Sebep ölçüldü: depo geçici hata verince
    # `get_wallet` istisnayı yutup {allowance: 0, purchased: 0} döndürüyordu ve
    # HTTP 200 olduğu için istemcinin `WalletStatus.bilinmiyor` mekanizması
    # (yalnız taşıma hatasında tetikleniyor) devre dışı kalıyordu — dolu
    # cüzdan ekranda "0" görünüyordu. 503 o mekanizmayı yolundan geçiriyor:
    # ekranlar "—" çizer, "jetonun bitti" demez. "Ölçülmeyen söylenmez"
    # ilkesinin sunucu tarafındaki karşılığı bu satır.
    if not cuzdan.get("okundu", True):
        raise HTTPException(status_code=503, detail="wallet_unavailable")
    resets_at = cuzdan.get("allowance_resets_at")
    return WalletStatus(
        allowance=cuzdan["allowance"],
        purchased=cuzdan["purchased"],
        total=cuzdan["allowance"] + cuzdan["purchased"],
        monthly_allowance=cuzdan["monthly_allowance"],
        allowance_resets_at=(resets_at.isoformat()
                             if hasattr(resets_at, "isoformat") else None),
        costs=cuzdan["costs"],
        packs=cuzdan["packs"],
    )


class RedeemCodeRequest(BaseModel):
    code: str = Field(min_length=2, max_length=32)


@router.post("/redeem-code")
def redeem_code(req: RedeemCodeRequest,
                user: AuthUser = Depends(get_current_user),
                lang: str = Depends(get_language)):
    """Ortak kodu kullanımı (W7): atıf + jeton bonusu.

    Her hesapta TEK kod geçer (attribution tek sefer); kod satın almadan
    ÖNCE girilmiş olmalı ki sonraki gelir ortağa atfedilsin.
    """
    from services import partner_service
    try:
        sonuc = partner_service.redeem(user.uid, req.code)
    except partner_service.RedeemError as e:
        anahtar = {"not_found": "promo.not_found",
                   "inactive": "promo.expired",
                   "expired": "promo.expired",
                   "exhausted": "promo.exhausted",
                   "already_redeemed": "promo.already_redeemed",
                   # Ortak kendi kodunu kendi hesabında kullanamaz (OP).
                   "self_referral": "promo.self_referral",
                   }.get(e.reason, "promo.invalid")
        raise HTTPException(status_code=e.status,
                            detail=text(anahtar, lang,
                                        fallback="promo.invalid"))
    return {"status": "ok", "bonusTokens": sonuc["bonusTokens"]}


def _verify_secret(authorization: str | None) -> None:
    """Webhook'un gercekten RevenueCat'ten geldigini dogrular."""
    if not config.REVENUECAT_WEBHOOK_SECRET:
        # Gizli anahtar tanimsizken ucu acik birakmak, herkesin kendine
        # abonelik yazabilmesi demek olurdu.
        logger.error("REVENUECAT_WEBHOOK_SECRET tanimsiz; webhook reddedildi.")
        raise HTTPException(status_code=503, detail="Webhook yapilandirilmamis.")

    if not authorization or not secrets.compare_digest(
        authorization, config.REVENUECAT_WEBHOOK_SECRET
    ):
        raise HTTPException(status_code=401, detail="Gecersiz webhook imzasi.")


def _ms_to_datetime(value: Any) -> dt.datetime | None:
    if value is None:
        return None
    try:
        return dt.datetime.fromtimestamp(int(value) / 1000, tz=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def _subscription_ref(client, uid: str):
    return (client.collection("users").document(uid)
            .collection("private").document("subscription"))


def _devir_izi_mi(kayit: dict[str, Any]) -> bool:
    """Bu kaynak kaydı yalnız "abonelik buradan BAŞKA YERE devredildi"
    diyen bir iz mi?

    Devir kaynağı kapatırken `{active: False, lastEvent: TRANSFER}`
    yazıyor. Böyle bir kayıt devredilecek bir şey taşımaz: ya silinmiş bir
    hesaba yazılmış zombidir (üretimde ölçüldü: `users/A` yok,
    `users/A/private/subscription` = `{active: false, lastEvent, updatedAt}`)
    ya da aboneliğin çoktan başka kimliğe geçtiğini söyler. RevenueCat aynı
    kimliği YENİ bir devrin kaynağı olarak gösteriyorsa bizim kaydımız
    bayattır; onu kopyalamak hedefe "kapalı" yazıp ödeyen kullanıcıyı
    kilitlerdi.

    Bu kural olmasaydı REST yedeği tam gerektiği yerde koşmazdı: ilk geçişte
    kaynağa yazılan iz, aynı olay yeniden geldiğinde "kaynak kaydı" sayılıp
    hedefe `active: False` olarak kopyalanıyordu (ölçüldü).

    Aktif kayıt (`lastEvent` TRANSFER olsa bile — devirle AÇILMIŞ kayıt
    böyledir) iz DEĞİLDİR ve kopyalanır.
    """
    return (not kayit.get("active")
            and kayit.get("lastEvent") == _TRANSFER_EVENT)


def _kaynaklari_kapat(client, var_olanlar: list[str], kaynaklar: list[str],
                      event_id: str | None) -> None:
    """Kaynakları EN SONDA kapatır — yalnız VAR OLAN dokümanları.

    Var olmayan dokümana yazmak onu YARATIYORDU: silinmiş A hesabına
    `{active: False, lastEvent: TRANSFER}` zombisi böyle doğdu ve aynı olay
    tekrar gelince kopyalanıp hedefi kapatıyordu. `merge` korunuyor:
    kaynağın ürün/bitiş alanları geçmiş için kalır.

    `devirOlayi` = "bu olayın HEDEF yazımı TAMAMLANDI". Yalnız o zaman
    verilir (`event_id` dolu gelir): kopya yolunda hedefler yazıldıktan
    sonra, REST yolunda ise ancak sorulan HER hedef `aktif` olarak
    işlendiyse. Aynı olay yeniden gelirse (RevenueCat "en az bir kez"
    teslim ediyor) işaret hedeflerin yeniden yazılmasını keser; olmasaydı
    tekrar gelen olay kapatılmış kaynağı görüp hedefi de kapatırdı.

    REST yolunda hedefe HİÇBİR şey yazılmadan da işaret konuyordu (404,
    401, anahtarsız, boş liste) ve aynı olayın yeniden gönderimi REST'e hiç
    gitmeden "zaten-islendi" diye kapanıyordu (ölçüldü): proje kimliği ya da
    anahtar düzeltilse bile o kullanıcı kilitli kalırdı. Bu yüzden
    işaretsiz kapatma (`event_id=None`) yapılır; kaynak yine kapanır, iz
    biçimine döner ve yeniden gönderimde REST tekrar sorulur.
    """
    simdi = dt.datetime.now(dt.timezone.utc)
    kapanis: dict[str, Any] = {"active": False, "lastEvent": _TRANSFER_EVENT,
                               "updatedAt": simdi}
    if event_id:
        kapanis["devirOlayi"] = event_id
    for kaynak in var_olanlar:
        _subscription_ref(client, kaynak).set(kapanis, merge=True)
    for kaynak in kaynaklar:
        # `update()` tabanlı: doküman yoksa yazmaz, zombi üretmez.
        _mirror_plan(client, kaynak, {"active": False})


def _rest_izi_kimligi(event_id: str | None, hedef: str) -> str | None:
    return f"transfer-rest-{event_id}-{hedef}" if event_id else None


def _zaman(deger: Any) -> float | None:
    """Kayıt tarihinin karşılaştırılabilir hâli; tarih değilse None."""
    try:
        return float(deger.timestamp())
    except AttributeError:
        return None


def _etkin_aktif(kayit: dict[str, Any] | None) -> bool:
    """Kayıt BUGÜN erişim veriyor mu — `entitlements.get_subscription`ın
    kuralıyla: `active` ve bitişi (varsa) geçmemiş. Bayrağa tek başına
    bakmak, yenilemesi kaçmış süresi geçmiş bir kaydı aktif sayardı."""
    if not kayit or not kayit.get("active"):
        return False
    bitis = _zaman(kayit.get("expiresAt"))
    simdi = dt.datetime.now(dt.timezone.utc).timestamp()
    return bitis is None or bitis >= simdi


def _aktif_kayit_onde(mevcut: dict[str, Any] | None, bitis: Any) -> bool:
    """`mevcut` aktif ve bitişi `bitis`ten GERİDE DEĞİL mi?

    Devrin hedefe yazan iki yolunun (REST yedeği, kopya) ortak sorusu:
    hedefin kendi kaydı zaten en az bu kadar erişim veriyorsa onu ezmek
    erişimi ya kısaltır ya kapatır. İki bitişten biri yoksa (ya da tarih
    değilse) hangisinin ileride olduğu ÖLÇÜLEMEZ: False — karar çağıranın.
    """
    if not mevcut or not mevcut.get("active"):
        return False
    mevcut_bitis, yeni_bitis = _zaman(mevcut.get("expiresAt")), _zaman(bitis)
    if mevcut_bitis is None or yeni_bitis is None:
        return False
    return mevcut_bitis >= yeni_bitis


def _kopya_gereksiz(mevcut: dict[str, Any] | None,
                    kayit: dict[str, Any]) -> str | None:
    """Kopya yolunda hedefin kaydını EZMEMEK için gerekçe; yazılmalıysa None.

    Eski kopya hedefe körlemesine `set()` yazıyordu (ölçüldü 2026-12-14):
    hedef aktif 2101 + kaynak pasif 2020 → hedef KİLİTLENDİ; kaynak aktif
    2100 → hedefin 2101'i 2100'e KISALDI. Devir kaynağın aboneliğini hedefe
    getirir; hedefin kendi kaydının verdiği erişimi geri ALMAZ.

    * `hedef-kaydi-onde`: hedef aktif ve bitişi kopyanınkinden geride değil
      (REST yolunun `olay-kaydi-guncel` kapısıyla aynı soru,
      `_aktif_kayit_onde`).
    * `kaynak-pasif`: kopya PASİF, hedef bugün erişim veriyor. Pasif kayıt
      hiçbir erişim taşımaz; bitişi hedefinkinden ileride olsa bile yazmak
      hedefin kendi erişimini kapatırdı (`REFUND` takma adı ve
      `SUBSCRIPTION_PAUSED` olayın taşıdığı bitişle `active: False` yazar;
      o bitişin gerçek olayda ileride gelip gelmediği ÖLÇÜLMEDİ). Bu,
      "bitiş geride değilse" kuralından GENİŞ: pasif kopyanın tarihi erişim
      ölçüsü değil.

    Bitişsiz aktif kopya ile bitişli aktif hedef karşılaştırılamaz:
    eski davranış (yazılır) sürer.
    """
    if _aktif_kayit_onde(mevcut, kayit.get("expiresAt")):
        return "hedef-kaydi-onde"
    if not kayit.get("active") and _etkin_aktif(mevcut):
        return "kaynak-pasif"
    return None


def _kaynak_onceligi(kayit: dict[str, Any]) -> tuple[bool, float]:
    """Çok kaynaklı devirde kopyalanacak kaydın sırası: önce BUGÜN erişim
    veren, eşitlikte en geç bitişli. `max` eşitlikte ilk adayı tuttuğu
    için tam eşitlikte sıra (ilk kaynak) belirler.

    Eski kural "devir izi olmayan İLK kayıt kazanır"dı (ölçüldü
    2026-12-14): `[süresi geçmiş, aktif]` sırasında hedefe süresi geçmiş
    kayıt kopyalandı, aktif kaynak kapatılıp işaretlendi — ödeyen
    kullanıcı kilitlendi, yalnız `transferred_from` sırası yüzünden.
    Bitişsiz kayıt eşitlikte bitişliye yenilir: ölçülmüş son, ölçülmemişin
    önünde."""
    bitis = _zaman(kayit.get("expiresAt"))
    return (_etkin_aktif(kayit), bitis if bitis is not None else float("-inf"))


def _rest_kaydi_gereksiz(mevcut: dict[str, Any] | None,
                         yetki: revenuecat.PlusYetkisi,
                         okuma_basi: dt.datetime) -> str | None:
    """REST yazımını ATLATAN gerekçe; yazılmalıysa None.

    İki hâl, ikisi de "ölçüm mevcut kayıttan YENİ değil":

    * `eszamanli-olay`: kayıt REST okuması BAŞLADIKTAN sonra yazıldı.
      Webhook `def` (iş parçacığı havuzu) olduğu için aynı kimliğe gelen
      bir RENEWAL, REST çağrısı sürerken (bütçe 40 sn) işlenebiliyor; REST
      cevabı ondan ÖNCE okunmuş bir gerçektir. Ölçüldü: sahte REST'in
      içinden işlenen RENEWAL (bitiş 2101) TRANSFER'in `set()`iyle 2100'e
      ve `kaynak: revenuecat-rest`e eziliyordu — kullanıcı ödediği dönemin
      bir kısmında kilitli kalırdı, yani onarılan sınıfın ta kendisi.
    * `olay-kaydi-guncel`: kayıt bir OLAYLA yazılmış (`kaynak` yok), aktif
      ve bitişi REST'inkinden geride değil. REST ona bir şey eklemez; ezmek
      ölçülmüş ürün kimliğini (REST'te `products` gömülmezse) None'a
      indirir ve olayla doğrulanmış kaydı "henüz doğrulanmadı" diye
      etiketlerdi.

    Okuma ile yazım arasındaki pencere milisaniyelere iner, sıfırlanmaz
    (transaction yok; tek yazan bu webhook değil, bkz. `transfer_wallet`).
    """
    if not mevcut:
        return None
    try:
        guncellendi = mevcut.get("updatedAt")
        if guncellendi is not None and guncellendi >= okuma_basi:
            return "eszamanli-olay"
    except TypeError:
        pass
    if mevcut.get("kaynak") == _REST_KAYNAGI:
        return None
    if _aktif_kayit_onde(mevcut, yetki.bitis):
        return "olay-kaydi-guncel"
    return None


#: Panel izi gerektiren REST sonuçlarının adları (`adminAudit.action`).
#: Hepsi olay+hedef başına TEK sabit kimlikli dokümana yazılır
#: (`_rest_izi`): RevenueCat aynı olayı 5 kez daha yollayabiliyor, her
#: deneme ayrı satır bıraksaydı panel gürültüye boğulurdu; tek doküman
#: hep SON sonucun adını taşır.
_IZ_ANAHTARSIZ = "billing.transfer_kaynak_yok"
_IZ_MUSTERI_YOK = "billing.transfer_rest_musteri_yok"
_IZ_YAZILMADI = "billing.transfer_rest_yazilmadi"
_IZ_GECICI = "billing.transfer_rest_gecici"
_IZ_KALICI = "billing.transfer_rest_hatasi"
_IZ_COZULDU = "billing.transfer_rest_cozuldu"


def _rest_kaydi(yetki: revenuecat.PlusYetkisi,
                simdi: dt.datetime) -> dict[str, Any]:
    """REST'in ölçtüğünden abonelik kaydı — webhook kaydının alanlarıyla.

    `expiresAt` saat dilimli `datetime` OLMAK ZORUNDA: `get_subscription`
    tarih olmayan değerde süre kontrolünü atlıyor ve kayıt sonsuza dek açık
    kalırdı. `willRenew` yalnız ölçüldüyse yazılır (iade dalı emsali).
    """
    kayit: dict[str, Any] = {
        "active": True,
        "productId": yetki.urun,
        "expiresAt": yetki.bitis,
        "isTrial": bool(yetki.deneme),
        "lastEvent": _TRANSFER_EVENT,
        "store": yetki.magaza,
        "kaynak": _REST_KAYNAGI,
        "updatedAt": simdi,
    }
    if yetki.yenilenecek is not None:
        kayit["willRenew"] = yetki.yenilenecek
    return kayit


def _rest_ile_devir(client, event: dict[str, Any],
                    hedefler: list[str]) -> tuple[dict[str, Any], bool]:
    """Kaynak abonelik kaydı YOK: hedefin güncel yetkisini RevenueCat'e sor.

    (Cüzdansız kaynağın BİTİŞSİZ aktif kaydı da buraya gelir — tutma için
    dönem sonu yalnız buradan ölçülür; gerekçe `_handle_transfer`da.)

    Ölçülen olay (2026-12-13): A hesabı silindi (`private/subscription`
    silmeyle gitti), kullanıcı eski B hesabıyla satın al'a bastı, App Store
    ikinci abonelik satmadı, RevenueCat aboneliği B'ye devretti. Bu dal
    yokken B'ye hiçbir şey yazılmıyordu: istemci "alındı" dedi, sunucu
    kilitli tuttu. Hesap silme ekranı "hesabı silmek aboneliği durdurmaz"
    diyor, yani silip geri dönen her kullanıcı aynı yerden geçer.

    Döner: (yanıt gövdesi, tamamlandı). `tamamlandı` yalnız sorulan HER
    hedef `aktif` olarak işlendiyse True; çağıran kaynağa `devirOlayi`
    işaretini ancak o zaman koyar (bkz. `_kaynaklari_kapat`).

    Sonuçlar (RevenueCat aynı olayı 200 dışı yanıtta ~80 dk boyunca 5 kez
    yeniden yolluyor):

    * aktif → önce cüzdan işareti (hak VERİLMEZ, gerekçe
      `wallet.donem_isaretini_hak_vermeden_kur`), sonra tam `set()` kayıt,
      plan aynası, parasal OLMAYAN gelir kaydı. Hedefin kaydı REST
      okumasından yeni ya da ona eşitse yazılmaz (`_rest_kaydi_gereksiz`).
      `users/{hedef}` dokümanı OLMASA da yazılır: o dokümanı istemci
      kuruyor (doğum kaydı, bildirim tercihi), yani kurulumu bitmemiş yeni
      bir hesap da satın al/geri yükle'ye basabilir ve atlamak onu tam bu
      olayın sınıfında kilitli bırakırdı. Kopya yolu ve öteki olaylar da
      doküman varlığına bakmıyor.
    * yok → hedefe abonelik yazılmaz (mevcut kaydına da dokunulmaz).
      Gerekçe `revenuecat.CELISKILI_NEDENLER`deyse (RevenueCat'in kendi
      görüşü erişim verebilir: boş liste, yetki adı uyuşmazlığı, 404, ek
      süre, bitişsiz ya da promosyon erişimi) WARNING + panel izi;
      ötekilerde (süresi geçmiş, RevenueCat de erişim vermiyor) INFO.
    * okunamadı ve geçici → 503 (RevenueCat yeniden dener).
    * okunamadı ve kalıcı (401/403/bozuk yanıt/anahtar biçimi) → 200 +
      ERROR + panel izi: yeniden denemek anahtarı düzeltmez.

    TARİHSİZ TUTMA (musluk-3, ölçüldü 2026-12-14): REST X'i VEREMEDİĞİ her
    dalda — anahtarsız, müşteri-yok, çelişkili "yok", geçici, kalıcı —
    hedefin cüzdanına `wallet.donemi_bilinmeden_hakki_tut` yazılır. Yokken
    hedefe ne kayıt ne tutma kalıyordu; hedefe düşen ilk tarihli olay
    (iptal, geri açma) kaydı X ile yazıyor ve tembel tazeleme silinmiş
    kaynakta HARCANMIŞ dönemin 100'ünü yeniden veriyordu. Erişim yine
    olayla gelir; hak o dönemi başlatan olayla. "Tutarlı yok"ta (RevenueCat
    de erişim vermiyor) yazılmaz: o abonelik için bu hedefe gelecek dönem
    ortası olay beklenmiyor, yeniden alım dönem başlatan olaydır. Aktif
    dalda kayıt "olay yolu daha yeni" diye ATLANSA da tarihli tutma kurulur
    (`donem_isaretini_hak_vermeden_kur` işaret X'i kapsıyorsa yazmaz): 503
    penceresinde hedefe düşen iptal kaydı X ile yazıyor ve yeniden deneme
    eskiden tutmayı atlıyordu.

    Yeniden deneme güvenli: cüzdan devri iki uçlu defterle (hedefte
    `ledger/transfer-{id}`, kaynakta `devirCikisOlaylari` —
    `wallet.transfer_wallet`), gelir kaydı sabit kimlikle, tutmalar
    yalnız ileri/bir kez, REST yazımı güncel gerçeğe yakınsıyor.
    (Düzeltme 2026-12-14: burada "her yan etki idempotent" yazıyordu; cüzdan
    devrinin kaynak tarafı DEĞİLDİ — yeniden deneme iki deneme arasında
    kaynağa yüklenen krediyi siliyordu, ölçüldü 150 → 50.)
    """
    event_id = str(event.get("id") or "") or None
    sorulacak = [h for h in hedefler if not h.startswith(_ANONIM_ONEK)]
    if not sorulacak:
        # Anonim kimliğin kaydı, ileride gelecek "anonim → uid" devrinde o
        # devrin kendi REST yedeğiyle kurulur; anonim kimlik için `users`
        # dokümanı da cüzdan da yaratılmaz.
        logger.info("TRANSFER: kaynak abonelik kaydi yok, hedefler anonim; "
                    "REST sorulmadi (olay=%s).", event_id)
        return ({"status": "ok", "event": _TRANSFER_EVENT, "active": False,
                 "reason": "anonim-hedef"}, False)

    if not revenuecat.yapilandirildi():
        # Bugünkü davranış sürer ama SESSİZ değil: eski INFO satırı panelde
        # görünmüyordu; 2026-12-13 olayı ancak Cloud Run logu ve Firestore
        # elle okunarak teşhis edildi.
        logger.warning("TRANSFER: kaynak abonelik kaydi yok ve RevenueCat "
                       "REST anahtari tanimsiz; hedefe abonelik YAZILMADI "
                       "(olay=%s hedef=%s).", event_id, sorulacak)
        for hedef in sorulacak:
            wallet.donemi_bilinmeden_hakki_tut(client, hedef)
            _rest_izi(_rest_izi_kimligi(event_id, hedef), _IZ_ANAHTARSIZ,
                      hedef, event_id, "rest-anahtari-yok")
        return ({"status": "ok", "event": _TRANSFER_EVENT, "active": False,
                 "reason": "rest-anahtari-yok"}, False)

    son_an = revenuecat._saat() + revenuecat.WEBHOOK_REST_BUTCESI_SN
    gecici_hata = False
    aktif_yazildi = False
    aktif_sayisi = 0
    nedenler: list[str] = []
    for hedef in sorulacak:
        okuma_basi = dt.datetime.now(dt.timezone.utc)
        yetki = revenuecat.guncel_plus_yetkisi(hedef, son_an=son_an)
        iz_kimligi = _rest_izi_kimligi(event_id, hedef)
        if yetki.durum == "aktif":
            aktif_sayisi += 1
            # Hedefin kaydı REST ÇAĞRISINDAN SONRA, yazımdan hemen önce
            # yeniden okunur: çağrı saniyeler sürebiliyor ve araya giren
            # bir olay kaydı bayat okumayla ezilmemeli.
            mevcut_anlik = _subscription_ref(client, hedef).get()
            mevcut = ((mevcut_anlik.to_dict() or {})
                      if getattr(mevcut_anlik, "exists", False) else None)
            atla = _rest_kaydi_gereksiz(mevcut, yetki, okuma_basi)
            if atla is None:
                # SIRA: cüzdan işareti ÖNCE. Abonelik kaydı önce yazılsaydı
                # aradaki bir harcama hakkı tazeleyip X'i yazardı.
                wallet.donem_isaretini_hak_vermeden_kur(client, hedef,
                                                        yetki.bitis)
                simdi = dt.datetime.now(dt.timezone.utc)
                kayit = _rest_kaydi(yetki, simdi)
                _subscription_ref(client, hedef).set(kayit)
                _mirror_plan(client, hedef, kayit)
                aktif_yazildi = True
                logger.info("TRANSFER: kaynak kaydi yok, abonelik RevenueCat "
                            "REST'ten yazildi: hedef=%s urun=%s bitis=%s "
                            "sandbox=%s (olay=%s)", hedef, yetki.urun,
                            yetki.bitis, yetki.sandbox, event_id)
            else:
                # Erişim hedefte zaten olayla doğrulanmış, kayda dokunulmaz.
                # Cüzdanın HAK kararı ise yine kurulur: kaydı yazan olay
                # dönem ortası bir olay (iptal) olabilir ve o dönemin hakkı
                # silinmiş kaynakta harcandı. Eskiden "o dönemin hakkını olay
                # yolu yönetti" deniyordu; iptal hak yönetmez, yalnız X'i
                # yazar ve tembel tazeleme harcanmış dönemi yeniden veriyordu
                # (musluk-3'ün 503 hâli, ölçüldü). Dönem başlatan olay
                # gelmişse işaret X'i kapsar ve işlev hiçbir şey yazmaz.
                # Kaydın bitişi X'ten İLERİDEYSE (± aynı dönem sapması)
                # hedefin süren dönemi X değil: o dönemin kararı kendi olay
                # yolundadır, X'e tutma yazmak ona bir şey eklemez.
                kayit_bitisi = _zaman((mevcut or {}).get("expiresAt"))
                olculen = _zaman(yetki.bitis)
                if (kayit_bitisi is None or olculen is None
                        or kayit_bitisi - olculen
                        <= wallet._AYNI_DONEM_TOLERANSI_SN):
                    wallet.donem_isaretini_hak_vermeden_kur(client, hedef,
                                                            yetki.bitis)
                aktif_yazildi = aktif_yazildi or bool((mevcut or {}).get(
                    "active"))
                logger.info("TRANSFER: REST aktif ama hedefin kaydi daha "
                            "yeni (%s); yazilmadi (olay=%s hedef=%s).",
                            atla, event_id, hedef)
            # Devir bu hedefe oldu: zaman çizelgesi kaydı her iki hâlde de.
            _record_revenue_event(
                event, _TRANSFER_EVENT, hedef, monetary=False,
                doc_id=f"{event.get('id')}-{hedef}",
                ek={"kaynak": _REST_KAYNAGI, "productId": yetki.urun,
                    "store": yetki.magaza, "expirationAt": yetki.bitis,
                    "isTrial": bool(yetki.deneme),
                    # Ortam REST'in ölçtüğü: TRANSFER olayı `environment`ı
                    # belgeye göre yalnız "bazen" taşıyor. REST de
                    # söylemezse olayınki kalır.
                    **({"environment": "SANDBOX" if yetki.sandbox
                        else "PRODUCTION"}
                       if yetki.sandbox is not None else {})})
            _rest_izini_coz(iz_kimligi, "aktif" if atla is None
                            else f"aktif/{atla}")
            continue
        nedenler.append(str(yetki.neden))
        if (yetki.durum != "yok"
                or yetki.neden in revenuecat.CELISKILI_NEDENLER):
            # X bilinmiyor ama dönem bu hedefe gelebilir: tarihsiz tutma
            # (docstring "TARİHSİZ TUTMA"). Geçici hatada 503'ten ÖNCE —
            # iki deneme arasında hedefe düşen olay da tutmaya takılsın.
            wallet.donemi_bilinmeden_hakki_tut(client, hedef)
        if yetki.durum == "yok":
            if yetki.neden == "musteri-yok":
                # RevenueCat bu kimliği az önce devrin HEDEFİ olarak andı;
                # 404 ya yanlış proje kimliği ya da devrin REST'e henüz
                # yansımaması demek (ikisi de ölçülmedi).
                logger.warning("TRANSFER: RevenueCat REST hedefi tanimiyor "
                               "(404) — proje kimligini kontrol et "
                               "(olay=%s hedef=%s).", event_id, hedef)
                _rest_izi(iz_kimligi, _IZ_MUSTERI_YOK, hedef, event_id,
                          str(yetki.neden))
            elif yetki.neden in revenuecat.CELISKILI_NEDENLER:
                # Olayın kendi sessizlik sınıfı: RevenueCat hedefi devrin
                # alıcısı olarak andı, istemci erişimi görebilir, sunucu
                # yazmadı. INFO burada kimseye görünmezdi.
                logger.warning("TRANSFER: kaynak kaydi yok ve REST'ten "
                               "yazilabilir Plus yetkisi okunamadi (%s); "
                               "hedefe yazilmadi (olay=%s hedef=%s).",
                               yetki.neden, event_id, hedef)
                _rest_izi(iz_kimligi, _IZ_YAZILMADI, hedef, event_id,
                          str(yetki.neden))
            else:
                logger.info("TRANSFER: kaynak kaydi yok ve RevenueCat de "
                            "erisim vermiyor (%s); hedefe yazilmadi "
                            "(olay=%s hedef=%s).", yetki.neden, event_id,
                            hedef)
                _rest_izini_coz(iz_kimligi, f"yok/{yetki.neden}")
            continue
        if yetki.gecici:
            gecici_hata = True
            logger.warning("TRANSFER: RevenueCat REST gecici okunamadi (%s); "
                           "webhook 503 donuyor, RevenueCat yeniden "
                           "deneyecek (olay=%s hedef=%s).", yetki.neden,
                           event_id, hedef)
            _rest_izi(iz_kimligi, _IZ_GECICI, hedef, event_id,
                      str(yetki.neden), sayac=True)
        else:
            logger.error("TRANSFER: RevenueCat REST kalici hata (%s); hedefe "
                         "abonelik YAZILMADI (olay=%s hedef=%s).",
                         yetki.neden, event_id, hedef)
            _rest_izi(iz_kimligi, _IZ_KALICI, hedef, event_id,
                      str(yetki.neden))

    if gecici_hata:
        # Gövdede yalnız sabit bir ad: neden ve anahtar yanıta GİRMEZ.
        raise HTTPException(status_code=503,
                            detail="revenuecat_rest_unavailable")
    sonuc: dict[str, Any] = {"status": "ok", "event": _TRANSFER_EVENT,
                             "active": aktif_yazildi,
                             "kaynak": _REST_KAYNAGI}
    if nedenler:
        sonuc["reason"] = ",".join(nedenler)
    return sonuc, aktif_sayisi == len(sorulacak)


def _handle_transfer(client, event: dict[str, Any]) -> dict[str, Any]:
    """Aboneligi eski kimlik(ler)den yeni kimlige tasir.

    Olayin yukunde urun ve bitis tarihi gelmiyor, bu yuzden kayit eski
    dokumandan KOPYALANIR. Sifirdan "aktif" yazsaydik bitis tarihini
    kaybeder ve suresi gecmis bir aboneligi sonsuza kadar acik birakirdik.
    Kopyalanacak kayit YOKSA olcumu RevenueCat REST'ten alir
    (`_rest_ile_devir`). Kaynakta CUZDAN yoksa kopya aylik hakki vermez
    (donem tutulur; bitissiz kayitta donem REST'ten olculur, REST yoksa
    tarihsiz tutulur) — silinmis
    hesaba magaza olayinin yazdigi kayit "sil -> iptal -> geri yukle"
    dongusunu her turda +100 yapiyordu. Birden cok kaynakta once bugun
    erisim veren, esitlikte en gec biten kayit kopyalanir
    (`_kaynak_onceligi`); hedefin kendi kaydi ondeyse ya da kopya pasifken
    hedef aktifse hedef yazilmaz (`_kopya_gereksiz`).

    SIRA (cuzdan devrinin olculmus dersi, `wallet.transfer_wallet`): butun
    kaynaklar once OKUNUR, sonra hedefler yazilir, kaynaklar EN SONDA
    kapatilir. Eski sirada kaynak hedef yazilmadan kapatiliyordu; hedef
    yazimi gecici dusup webhook 500 donunce yeniden denemede kaynak zaten
    "kapali" oldugu icin hedefe kapali kayit gidiyordu (olculdu).
    """
    kaynaklar = [u for u in (event.get("transferred_from") or []) if u]
    hedefler = [u for u in (event.get("transferred_to") or []) if u]
    event_id = str(event.get("id") or "") or None

    if not hedefler:
        logger.warning("TRANSFER olayinda hedef kimlik yok; atlandi.")
        return {"status": "ignored", "event": _TRANSFER_EVENT}

    # Cüzdan devri ABONELİK kaydından ÖNCE ve ONDAN BAĞIMSIZ: satın alınmış
    # bakiye kullanıcının parasıdır ve abonelik olmadan da var olabilir (paket
    # almak için abonelik şart değil — bkz. core/wallet.py charge_metered). Bu
    # çağrı aşağıdaki "kaynak abonelik kaydi bulunamadi" erken çıkışının
    # ALTINDAYDI: yalnız kredi paketi almış bir kimlikten devirde parayla
    # alınmış bakiye eski kimlikte öksüz kalıyordu.
    # `event_id` ZORUNLU sayılmalı: devrin tekrar koruması artık kaynağın
    # sıfırlanmasına değil hedefteki `ledger/transfer-{id}` işaretine bağlı
    # (sıra tersine döndü — bkz. wallet.transfer_wallet). Kimlik geçmezsek
    # webhook tekrarı çift kredi verir. RevenueCat her olayda `id` yolluyor;
    # `_record_revenue_event` de aynı alanı idempotency için kullanıyor.
    kaynakta_cuzdan_var = wallet.transfer_wallet(client, kaynaklar, hedefler,
                                                 event_id=event_id)

    # 1) Bütün kaynaklar OKUNUR; hiçbirine henüz yazılmaz.
    adaylar: list[dict[str, Any]] = []
    var_olanlar: list[str] = []
    zaten_islendi = False
    for kaynak in kaynaklar:
        anlik = _subscription_ref(client, kaynak).get()
        if not anlik.exists:
            continue
        veri = anlik.to_dict() or {}
        var_olanlar.append(kaynak)
        if event_id and veri.get("devirOlayi") == event_id:
            zaten_islendi = True
        elif not _devir_izi_mi(veri):
            # Yalnız KULLANILABİLİR kaynaklar aday: bir iz, başka kaynağın
            # gerçek kaydını gölgelemez.
            adaylar.append(veri)
    # Önce bugün erişim veren, eşitlikte en geç biten (`_kaynak_onceligi`);
    # `transferred_from` sırası karar vermez.
    kayit: dict[str, Any] | None = (max(adaylar, key=_kaynak_onceligi)
                                    if adaylar else None)

    if zaten_islendi:
        # Bu olay hedefleri zaten yazdı (işaret ancak hedef yazımlarından
        # SONRA konuyor); yarım kalan kapanışı tamamla, hedefe dokunma.
        _kaynaklari_kapat(client, var_olanlar, kaynaklar, event_id)
        logger.info("TRANSFER tekrari: olay %s zaten islenmis.", event_id)
        return {"status": "ok", "event": _TRANSFER_EVENT,
                "reason": "zaten-islendi"}

    if (kayit is not None and not kaynakta_cuzdan_var
            and kayit.get("active") and kayit.get("expiresAt") is None
            and revenuecat.yapilandirildi()):
        # Cüzdansız kaynağın BİTİŞSİZ aktif kaydı: aşağıdaki tutma için X
        # yok. Kopyalansaydı hedefin işaretsiz cüzdanı, X taşıyan ilk olayda
        # (ör. B'de iptal) tembel tazelemeyle o dönemin hakkını yeniden
        # alıyordu — ölçüldü 2026-12-14: sil → iptal → bitişsiz geri aç →
        # geri yükle → iptal = +100. Böyle bir kayıt pratikte silinmiş
        # hesabın zombisidir (dönemi başlatan olay cüzdanı kurardı); ölçümü
        # REST'ten al. REST kapalıysa kopya sürer (erişim açık kalır) ve
        # hedefe TARİHSİZ tutma yazılır (aşağıda `tut_tarihsiz`).
        # (Düzeltme 2026-12-14: burada "bu artık yol açık kalır" yazıyordu;
        # REST sırları deploy betiğinde isteğe bağlı olduğu için açık kalan
        # yol varsayılan kurulumdu — musluk-3, ölçüldü.)
        logger.info("TRANSFER: kaynak kaydi bitissiz ve kaynakta cuzdan yok; "
                    "donem REST'ten olculuyor (olay=%s).", event_id)
        kayit = None

    if kayit is None:
        # Kopyalanacak kayıt yok. Uydurma bir kayıt yazmak ödemesi olmayan
        # kullanıcıya erişim vermek olurdu; ölçümü RevenueCat'ten al. 503
        # fırlarsa kaynaklar kapatılmaz — yeniden denemede yine okunurlar.
        sonuc, tamamlandi = _rest_ile_devir(client, event, hedefler)
        # İşaret YALNIZ her hedef yazıldıysa: hiçbir şey yazılmadan konan
        # işaret, aynı olayın yeniden gönderimini REST'e sormadan
        # kapatıyordu (bkz. `_kaynaklari_kapat`).
        _kaynaklari_kapat(client, var_olanlar, kaynaklar,
                          event_id if tamamlandi else None)
        return sonuc

    # 2) HEDEFLER. Kopyada `devirOlayi` taşınmaz: hedef kaydı "devredildi"
    #    görünmemeli.
    kayit = {k: v for k, v in kayit.items() if k != "devirOlayi"}
    kayit = {**kayit, "lastEvent": _TRANSFER_EVENT,
             "updatedAt": dt.datetime.now(dt.timezone.utc)}
    # Kaynağın CÜZDANI YOKSA dönem bilgisi devirle gelmez: aktif kaydı
    # işaretsiz hedefe yazmak tembel tazelemeyi tetikler ve o dönemin
    # hakkını yeniden verir. Ölçülen yol (2026-12-14): silinmiş A'ya
    # mağazadan iptal/ödeme sorunu olayı düşer, webhook A'ya aktif bir kayıt
    # yazar; A'nın cüzdanı silmeyle gitmiştir. Bu kayıt "kullanılabilir
    # kaynak" sayılıp kopyalanıyor, REST'e sorulmuyor ve B harcanmış dönemin
    # 100'ünü alıyordu — "sil → iptal → başka hesapta geri yükle" her turda.
    # REST yolunun kararı burada da geçerli: erişim açılır, hak o dönemi
    # başlatan bir sonraki olayla gelir. Kaynağın cüzdanı VARSA dokunulmaz:
    # dönem devirle taşındı; işareti geride kalmışsa (kaçmış yenileme)
    # kaynakta da alacağı hakkı hedef tembel tazelemeyle alır.
    # SIRA: cüzdan işareti abonelik kaydından ÖNCE (gerekçesi
    # `wallet.donem_isaretini_hak_vermeden_kur`'da); hata yutulmaz, 500 →
    # RevenueCat yeniden dener.
    tut = (not kaynakta_cuzdan_var and bool(kayit.get("active"))
           and kayit.get("expiresAt") is not None)
    # Aynı karar, X olmadan: cüzdansız kaynağın BİTİŞSİZ aktif kaydı buraya
    # yalnız REST kapalıyken gelir (yukarıdaki yönlendirme). Tutma yokken
    # hedefe düşen ilk iptal (X taşır) silinmiş kaynakta harcanmış dönemin
    # hakkını tembel tazelemeyle yeniden veriyordu (ölçüldü).
    tut_tarihsiz = (not kaynakta_cuzdan_var and bool(kayit.get("active"))
                    and kayit.get("expiresAt") is None)
    aktif = False
    for hedef in hedefler:
        # Hedefin kaydı yazımdan hemen önce okunur (`_rest_ile_devir`
        # emsali). Önde ya da kopyanın kapatacağı aktif kayıt EZİLMEZ
        # (`_kopya_gereksiz`); cüzdana da dokunulmaz — hedefin erişimini ve
        # o dönemin hakkını kendi olay yolu yönetti (REST yolunun aynı
        # kararı). Devir yine OLDU: zaman çizelgesi kaydı ve kaynak
        # kapanışı (`devirOlayi` dahil) aynen sürer; işaret "bu olayın
        # hedef işi tamamlandı" demek ve hedefin doğru hâli zaten yerinde.
        mevcut_anlik = _subscription_ref(client, hedef).get()
        mevcut = ((mevcut_anlik.to_dict() or {})
                  if getattr(mevcut_anlik, "exists", False) else None)
        atla = _kopya_gereksiz(mevcut, kayit)
        if atla is None:
            if tut:
                wallet.donem_isaretini_hak_vermeden_kur(client, hedef,
                                                        kayit["expiresAt"])
            elif tut_tarihsiz:
                wallet.donemi_bilinmeden_hakki_tut(client, hedef)
            _subscription_ref(client, hedef).set(kayit)
            _mirror_plan(client, hedef, kayit)
            aktif = aktif or bool(kayit.get("active"))
        else:
            aktif = aktif or bool((mevcut or {}).get("active"))
            logger.info("TRANSFER: hedefin mevcut kaydi korundu (%s); "
                        "kopya yazilmadi (olay=%s hedef=%s).", atla,
                        event_id, hedef)
        # Zaman çizelgesi (AD5): hedef başına ayrı doküman — TRANSFER'in
        # tek `event.id`'si var ama iki hedef aynı kaydı ezmemeli.
        _record_revenue_event(event, _TRANSFER_EVENT, hedef, monetary=False,
                              doc_id=f"{event.get('id')}-{hedef}")

    # 3) KAYNAKLAR en sonda: buraya gelindiyse erişim hedefte. Erişim iki
    #    kimlikte birden açık kalmamalı.
    _kaynaklari_kapat(client, var_olanlar, kaynaklar, event_id)

    logger.info("Abonelik devredildi: %s -> %s aktif=%s",
                kaynaklar, hedefler, aktif)
    return {"status": "ok", "event": _TRANSFER_EVENT, "active": aktif}


def _plan_from(record: dict[str, Any] | None,
               now: dt.datetime | None = None) -> str:
    """Abonelik kaydından panel planı: `plus` | `trial` | `free` (AD5).

    `active` ve süresi geçmemiş (`expiresAt` yok ya da gelecekte) kayıt
    deneme dönemindeyse `trial`, değilse `plus`; gerisi `free`. Sunucu
    taraflı 3 günlük deneme (`createdAt`) BURAYA GİRMEZ — o "yeni"
    rozetidir, mağaza denemesi değil.
    """
    record = record or {}
    if not record.get("active"):
        return "free"
    expires_at = record.get("expiresAt")
    if expires_at is not None:
        try:
            simdi = now or dt.datetime.now(dt.timezone.utc)
            if expires_at.timestamp() < simdi.timestamp():
                return "free"
        except AttributeError:
            pass
    return "trial" if record.get("isTrial") is True else "plus"


def _mirror_plan(client, uid: str, record: dict[str, Any] | None) -> None:
    """`users/{uid}.{plan, planAt, planProduct}` aynası — best-effort.

    `update()` BİLEREK (`set(merge)` değil): doküman yoksa yazım düşer ve
    bu doğru — anonim RevenueCat kimlikleri (`$RCAnonymousID:…`) için
    hayalet `users` dokümanı üretilmemeli. Panelin plan süzgeci ve
    kohort tablosu bu alandan okur; abonelik gerçeği `private/subscription`.
    """
    try:
        client.collection("users").document(uid).update({
            "plan": _plan_from(record),
            "planAt": dt.datetime.now(dt.timezone.utc),
            "planProduct": (record or {}).get("productId"),
        })
    except Exception as exc:
        logger.info("Plan aynası yazılamadı (%s): %s", uid, exc)


def _bump_revenue_totals(client, uid: str, environment: str,
                         event_type: str, price: float) -> None:
    """`users/{uid}/private/revenueTotals.{ENV:{grossUsd, refundsUsd,
    events}}` — yalnız PARASAL olaylarda, Increment ile (AD5).

    Kullanıcı 360 "toplam gelir"i artık revenueEvents'i taramadan buradan
    okur. `grossUsd` satışların toplamı, `refundsUsd` iadelerin MUTLAK
    toplamı; net = gross − refunds. Backfill (`--totals`) MUTLAK yazar.
    """
    from google.cloud import firestore as gcf
    tutar = abs(float(price or 0))
    alanlar: dict[str, Any] = {"events": gcf.Increment(1)}
    if event_type == "REFUND":
        alanlar["refundsUsd"] = gcf.Increment(tutar)
    else:
        alanlar["grossUsd"] = gcf.Increment(tutar)
    (client.collection("users").document(uid)
     .collection("private").document("revenueTotals")
     ).set({environment: alanlar}, merge=True)


def _record_revenue_event(event: dict[str, Any], event_type: str,
                          uid: str, *, monetary: bool = True,
                          doc_id: str | None = None,
                          ek: dict[str, Any] | None = None) -> None:
    """Olayi append-only gelir/abonelik defterine yazar (W3 → AD5).

    Abonelik dokumani ``set()`` ile ezildigi icin gecmis tutmuyor; para
    cinsinden gelirin TEK gercegi ``revenueEvents`` koleksiyonudur. Dokuman
    kimligi RevenueCat ``event.id`` — ayni olayin tekrari ayni dokumani ezer
    (ledger deseniyle ayni dogal idempotency, bkz. core/wallet.py).

    AD5: parasal OLMAYAN olaylar da (``monetary=False``, ``price=0``) aynı
    deftere girer — Kullanıcı 360 zaman çizelgesi ve churn sayımı
    buradan. ``environment`` her olayda; panel test alımlarını bununla
    ayırır. Parasal olay ayrıca ``private/revenueTotals``ı artırır.

    Yazim EN-IYI-CABA: gelir kaydi dusse bile abonelik/cuzdan islemeye devam
    eder — muhasebe kaydi ugruna kullanicinin erisimi kesilmez.

    ``ek``: olayın TAŞIMADIĞI ama başka bir yerden ölçülmüş alanlar (REST
    devrinde ürün, bitiş, ortam ve ``kaynak``). TRANSFER olayında ürün ve
    bitiş yok; kayıt yalnız olaydan kurulsaydı zaman çizelgesinde "neyin
    devredildiği" boş kalırdı.
    """
    event_id = str(event.get("id") or "")
    if not event_id:
        logger.warning("Gelir olayinda event.id yok; deftere yazilmadi: %s",
                       event_type)
        return
    client = firestore_client.get_client()
    if client is None:
        logger.warning("Gelir defteri yazilamadi (Firestore yok): %s", event_id)
        return
    environment = _environment(event)
    try:
        # Ortak atfi (W7): kod kullanmis kullanicinin geliri ortagina islenir.
        # Kod sistemi kurulana kadar dokuman yoktur ve alan null kalir.
        partner_id = None
        attribution = (client.collection("users").document(uid)
                       .collection("private").document("attribution").get())
        if getattr(attribution, "exists", False):
            partner_id = (attribution.to_dict() or {}).get("partnerId")

        fiyat = event.get("price") if monetary else 0
        govde: dict[str, Any] = {
            "uid": uid,
            "eventType": event_type,
            "productId": event.get("product_id"),
            "store": event.get("store"),
            # `price` RevenueCat'in USD normalize degeri; satin alinan para
            # birimindeki ham deger ayrica tasinir. REFUND'da isaret HAM
            # birakilir — yorum panelin isi (eventType zaten ayirt ediyor).
            "price": fiyat,
            "priceInPurchasedCurrency": (
                event.get("price_in_purchased_currency") if monetary else 0),
            "currency": event.get("currency"),
            "countryCode": event.get("country_code"),
            "isTrial": str(event.get("period_type") or "").upper() == "TRIAL",
            "partnerId": partner_id,
            "at": (_ms_to_datetime(event.get("event_timestamp_ms"))
                   or dt.datetime.now(dt.timezone.utc)),
            "recordedAt": dt.datetime.now(dt.timezone.utc),
            # AD5 alanları.
            "environment": environment,
            "monetary": bool(monetary),
            "periodType": (str(event.get("period_type")).upper()
                           if event.get("period_type") else None),
            "cancelReason": event.get("cancel_reason"),
            "expirationAt": _ms_to_datetime(event.get("expiration_at_ms")),
        }
        if ek:
            govde.update(ek)
        client.collection("revenueEvents").document(doc_id or event_id).set(
            govde)
    except Exception as exc:
        logger.warning("Gelir defteri yazilamadi (%s): %s", event_id, exc)
        return
    if monetary:
        try:
            _bump_revenue_totals(client, uid, environment, event_type,
                                 float(event.get("price") or 0))
        except Exception as exc:
            logger.warning("Gelir toplamı yazılamadı (%s): %s", uid, exc)

    _ortaklik_hakedisi(client, uid, event, event_type, environment,
                       partner_id, monetary, event_id)


def _ortaklik_hakedisi(client, uid: str, event: dict[str, Any],
                       event_type: str, environment: str,
                       partner_id: Any, monetary: bool,
                       event_id: str) -> None:
    """Ortaklık hakedişini açar ya da iptal eder (OP-turu).

    Gelir defterinin SONUNDA çalışır ve hiçbir şey fırlatmaz: para zaten
    alındı, ortaklık ikincil bir defterdir ve onun hatası webhook'u
    düşürmemeli.

    Ödül kuralı — beşi birden gerekir:
      1. `PRODUCTION` — SANDBOX/test alımı ödül üretmez (canlıda 1756
         sahte olay var; süzülmezse ortağa sahte gelirden para ödenir).
      2. Olay türü `INITIAL_PURCHASE` ya da `TRIAL_CONVERTED`. Yenileme
         ödül vermez; jeton paketleri zaten yalnız
         `NON_RENEWING_PURCHASE` olarak geldiği için bu küme onları
         kendiliğinden dışarıda bırakır — ürün listesi gerekmiyor.
      3. `monetary` — parasal olay.
      4. `isTrial` DEĞİL. Bu ayrı bir koşul çünkü `period_type=TRIAL` olan
         bir `INITIAL_PURCHASE` hem `monetary=True` hem `isTrial=True`
         gelir; yani tek başına `monetary` para geçtiğini KANITLAMAZ.
      5. Kullanıcının bir ortağa atfı var.

    İptal kuralında ise ürün listesi GEREKİYOR: iade türü (`REFUND`) paket
    de taşır ve sahip kararıyla (2026-11-09) kredi paketinin iadesi
    abonelik hakedişini düşürmez. Ürünlü karar
    `partner_service.hakedisi_dusurur_mu`da — olgunlaştırma da onu okur.
    """
    from services import partner_service

    try:
        if event_type in partner_service.VOID_EVENT_TYPES:
            if partner_service.hakedisi_dusurur_mu(event_type,
                                                   event.get("product_id")):
                partner_service.void_qualification(client, uid, event_type)
            return
        if not partner_id:
            return
        if environment != "PRODUCTION" or not monetary:
            return
        if event_type not in partner_service.REWARD_EVENT_TYPES:
            return
        if str(event.get("period_type") or "").upper() == "TRIAL":
            return
        partner_service.open_qualification(
            client, uid, str(partner_id),
            event_id=event_id,
            product_id=event.get("product_id"),
            purchased_at=(_ms_to_datetime(event.get("event_timestamp_ms"))
                          or dt.datetime.now(dt.timezone.utc)),
        )
    except Exception as exc:
        logger.warning("Ortaklik hakedisi islenemedi (%s): %s", uid, exc)


def _denetim_izi(action: str, uid: Any, params: dict[str, Any]) -> None:
    """Webhook'un elle bakılması gereken bir durumu panele bırakması.

    `adminAudit`'e `system` kaydı: log satırı kaybolur, bu kayıt panelin
    Sistem sekmesinde kalır. En-iyi-çaba — iz düşse de webhook'un asıl işi
    (para/abonelik) yapılmış olur, onu bir denetim kaydı uğruna 500'e
    çevirmek RevenueCat'e olayı yeniden yollatırdı.
    """
    try:
        client = firestore_client.get_client()
        if client is not None:
            client.collection("adminAudit").document().set({
                "adminUid": "system", "adminEmail": "webhook",
                "action": action, "targetUid": uid, "params": params,
                "at": dt.datetime.now(dt.timezone.utc)})
    except Exception:
        pass


def _rest_izi(iz_kimligi: str | None, eylem: str, hedef: str,
              event_id: str | None, neden: str, *,
              sayac: bool = False) -> None:
    """REST yedeğinin panel izi — olay+hedef başına TEK doküman.

    Sabit kimlik: RevenueCat aynı olayı en çok 5 kez daha yolluyor; rastgele
    kimlikle her deneme ayrı satır bırakırdı. Doküman hep SON sonucun adını
    (`action`) ve nedenini taşır; `sayac` geçici hatalarda deneme sayısını
    artırır (altı deneme de düşerse olay kaybolur ve geriye kalan TEK iz
    budur; kullanıcı en geç bir sonraki RENEWAL'da kendiliğinden düzelir).
    Olay kimliği yoksa sabit kimlik kurulamaz, genel ize düşer.
    En-iyi-çaba: iz uğruna webhook'un asıl işi 500'e çevrilmez.
    """
    params: dict[str, Any] = {"eventId": event_id, "neden": neden}
    if not iz_kimligi:
        _denetim_izi(eylem, hedef, params)
        return
    try:
        from google.cloud import firestore as gcf
        client = firestore_client.get_client()
        if client is None:
            return
        if sayac:
            params["deneme"] = gcf.Increment(1)
        client.collection("adminAudit").document(iz_kimligi).set({
            "adminUid": "system", "adminEmail": "webhook",
            "action": eylem, "targetUid": hedef, "params": params,
            "at": dt.datetime.now(dt.timezone.utc)}, merge=True)
    except Exception:
        pass


def _rest_izini_coz(iz_kimligi: str | None, sonuc: str) -> None:
    """Önceki denemelerin izi varsa adını "çözüldü"ye çevirir, SONUCU yazar.

    Çevrilmezse panelde, olay çoktan sonuçlanmışken "geçici hata" satırı
    kalırdı — ölçülen sonuç yanlış adla sunulurdu. Yalnız aktif sonuçta
    değil, RevenueCat'in de erişim vermediği "yok" sonucunda da çağrılır
    (ölçüldü: 503 sonra "yok" gelince iz "geçici" adıyla kalıyordu).
    İz yoksa YAZILMAZ: her başarılı devir panelde başıboş bir "çözüldü"
    satırı doğurmamalı.
    """
    if not iz_kimligi:
        return
    try:
        client = firestore_client.get_client()
        if client is None:
            return
        ref = client.collection("adminAudit").document(iz_kimligi)
        if getattr(ref.get(), "exists", False):
            ref.set({"action": _IZ_COZULDU, "params": {"sonuc": sonuc},
                     "at": dt.datetime.now(dt.timezone.utc)}, merge=True)
    except Exception:
        pass


@router.post("/revenuecat")
def revenuecat_webhook(
    payload: dict[str, Any],
    authorization: str | None = Header(default=None),
):
    """RevenueCat abonelik olaylarini kullanicinin gizli kaydina yazar.

    `async def` DEĞİL, bilerek: gövdede tek bir `await` yok, Firestore
    çağrıları eşzamanlı ve TRANSFER yedeği saniyeler sürebilen bir REST
    çağrısı yapıyor. `async def` içinde bunlar olay döngüsünü kilitler ve
    aynı örnekteki BÜTÜN istekler (sohbet dahil) bekler. Düz `def`'i FastAPI
    iş parçacığı havuzunda koşturur.

    BEDELİ: `async def` aynı örnekteki webhook'ları fiilen SIRAYA
    diziyordu; artık paralel koşabilirler. Örnekler arası paralellik
    zaten vardı (`--max-instances 3`), yani sınıf yeni değil ama pencere
    büyüdü: REST çağrısı sürerken aynı kimliğe işlenen bir olay bayat
    okumayla ezilebilirdi — `_rest_kaydi_gereksiz` yazımdan hemen önce
    kaydı yeniden okuyarak bunu kapatıyor (bekçi:
    `test_rest_okumasi_surerken_gelen_yenileme_ezilmez`).
    `wallet.reset_allowance`ın transaction'sız tam `set`i ile
    `credit_pack` arasındaki kayıp-güncelleme yarışı da aynı sınıftan;
    ayrı iş, kapatılmadı.
    """
    _verify_secret(authorization)

    event = payload.get("event") or {}
    event_type = str(event.get("type") or "").upper()
    uid = event.get("app_user_id")
    product_id = str(event.get("product_id") or "")

    # ---- TOKEN PAKETLERİ: abonelik borusundan ÖNCE ayrılır. ----
    #
    # Sıralama kritik ve iki doğrulanmış tuzağı kapatıyor:
    # 1. NON_RENEWING_PURCHASE "bilinen" kümede değildi — paket satışı
    #    sessizce yutulurdu.
    # 2. REFUND _DEACTIVATING_EVENTS içinde — paket iadesi aşağıdaki
    #    abonelik yazımına düşseydi kullanıcının AYRI ödediği ABONELİĞİNİ
    #    kapatırdı. Ürün kimliği paket listesindeyse abonelik dokümanına
    #    asla dokunulmaz.
    if product_id in wallet.TOKEN_PACKS:
        if not uid:
            raise HTTPException(status_code=400, detail="app_user_id eksik.")
        event_id = str(event.get("id") or "")
        if not event_id:
            # Kimliksiz olayda idempotency kurulamaz; RevenueCat yeniden
            # denesin diye 400 DEĞİL 500'e yakın davranmak yanlış — kimlik
            # yükün kalıcı özelliği, tekrar denemede de gelmez. Logla, geç.
            logger.warning("Paket olayında event.id yok; atlandı: %s", event_type)
            return {"status": "ignored", "event": event_type}
        islem_kimligi = str(event.get("transaction_id") or "") or None
        if event_type == "NON_RENEWING_PURCHASE":
            wallet.credit_pack(uid, product_id, event_id)
            _record_revenue_event(event, event_type, uid)
            return {"status": "ok", "event": event_type, "pack": product_id}
        # U16: paket iadesi RevenueCat'ten `CANCELLATION` olarak gelir
        # (`REFUND` diye bir tür yok; o dal yalnız takma ad). Bu dal eskiden
        # yalnız `REFUND`u tanıyordu ve gerçek iade aşağıda "beklenmeyen
        # olay" diye atılıyordu: kullanıcı parasını geri alıp krediyi
        # tutuyordu (al, harca, iade iste). Abonelik dalının aksine burada
        # `cancel_reason`a BAKILMAZ: yenilenmeyen satın almanın kapatılacak
        # bir yenilemesi yok, belgeye göre CANCELLATION onun için "iptal
        # edildi ya da iade edildi" demek — satın alma geri çevrildi. Sebep
        # yine gelir defterinde (`cancelReason`) kalır.
        if event_type in ("REFUND", "CANCELLATION"):
            wallet.debit_refund(uid, product_id, event_id,
                                transaction_id=islem_kimligi)
            # Defterde tür REFUND: panel ve kullanıcı toplamları yalnız bu
            # adı tanıyor. Ortaklık iade kapısı bu adı görür ama paket
            # ürününü BİLEREK saymaz — paket iadesi abonelik hakedişini
            # düşürmez (sahip kararı 2026-11-09,
            # `partner_service.hakedisi_dusurur_mu`). Belge iadenin fiyatını
            # NEGATİF veriyor; toplamlar `abs` alıyor, işaret ham kalır.
            _record_revenue_event(event, "REFUND", uid)
            return {"status": "ok", "event": event_type, "pack": product_id}
        if event_type == _REFUND_REVERSED_EVENT:
            sonuc = wallet.reverse_refund(uid, product_id, event_id,
                                          transaction_id=islem_kimligi)
            # Mağaza parayı kullanıcıdan yeniden aldı: kredi eşleşmese de
            # bu gelir gerçek. Fiyat belgenin örneğinde POZİTİF; tür REFUND
            # olmadığı için toplamlarda satış tarafına (`grossUsd`) girer ve
            # önceki REFUND kaydıyla birlikte neti düzeltir.
            _record_revenue_event(event, event_type, uid)
            if sonuc.get("yeni") and not sonuc.get("eslesti"):
                # Kredi YÜKLENMEDİ; elle ne yapılacağı cüzdanın `durum`una
                # bağlı ve kimi durumda birbirinin tersi (bkz.
                # `_GERI_ALMA_IZI`, `wallet.reverse_refund`). Panelin Sistem
                # sekmesinde elle işi söyleyen adla görünsün. Tanınmayan
                # durum (cüzdan sözleşmesi değişirse) eski genel ada düşer
                # — iz kaybolmaz.
                durum = sonuc.get("durum")
                logger.error("REFUND_REVERSED eşleşmedi (%s): uid=%s ürün=%s "
                             "işlem=%s — kredi yüklenmedi.",
                             durum, uid, product_id, islem_kimligi)
                _denetim_izi(
                    _GERI_ALMA_IZI.get(durum,
                                       "billing.refund_reversal_unmatched"),
                    uid,
                    {"productId": product_id, "eventId": event_id,
                     "transactionId": islem_kimligi, "durum": durum,
                     "iadeDusulen": sonuc.get("iadeDusulen")})
            return {"status": "ok", "event": event_type, "pack": product_id}
        logger.info("Paket ürününde beklenmeyen olay: %s", event_type)
        return {"status": "ignored", "event": event_type}

    # KT2/K-4: TOKEN_PACKS dışı kimlikle gelen NON_RENEWING_PURCHASE,
    # "para alındı ama jeton yüklenmedi" demektir (Play Console'da ürün
    # kimliği bir harf sapmış olabilir). Eskiden yalnız INFO loguna düşüp
    # kayboluyordu; artık ERROR + kalıcı denetim izi — panelin Sistem
    # sekmesinde görünür, kullanıcı şikâyet etmeden yakalanır.
    if event_type == "NON_RENEWING_PURCHASE":
        logger.error("BİLİNMEYEN paket kimliği: %r (uid=%s) — para alındı, "
                     "jeton YÜKLENMEDİ. Play/RevenueCat ürün kimliğini "
                     "wallet.TOKEN_PACKS ile karşılaştır.", product_id, uid)
        _denetim_izi("billing.unknown_pack", uid,
                     {"productId": product_id,
                      "eventId": str(event.get("id") or "")})
        return {"status": "ignored", "event": event_type}

    bilinen = (_ACTIVATING_EVENTS | _DEACTIVATING_EVENTS
               | _CANCELLATION_EVENTS
               | {_TRANSFER_EVENT, _REFUND_REVERSED_EVENT})
    # Bilmedigimiz olay tiplerinde mevcut durumu bozmadan onaylayip geciyoruz;
    # aksi halde RevenueCat tekrar tekrar denerdi.
    if event_type not in bilinen:
        logger.info("Islenmeyen RevenueCat olayi: %s", event_type)
        return {"status": "ignored", "event": event_type}

    # TRANSFER disindaki her olay tek bir kimlige yazilir. Bu kontrol Firestore
    # erisiminden ONCE yapilir: eksik kimlik istemci hatasidir (400), gecici
    # altyapi sorunu degil (500).
    if event_type != _TRANSFER_EVENT and not uid:
        raise HTTPException(status_code=400, detail="app_user_id eksik.")

    client = firestore_client.get_client()
    if client is None:
        # 500 donersek RevenueCat tekrar dener — gecici Firestore sorununda
        # istedigimiz davranis budur.
        raise HTTPException(status_code=500, detail="Firestore erisilemiyor.")

    if event_type == _TRANSFER_EVENT:
        return _handle_transfer(client, event)

    # U16: abonelik iadesi `CANCELLATION` + `CUSTOMER_SUPPORT` olarak gelir;
    # `REFUND` takma ad. İkisi de "iade" — aşağıdaki ürün kapısı ve gelir
    # defteri ikisine de aynı davranır.
    iade_iptali = _iade_iptali_mi(event)
    iade = event_type == "REFUND" or iade_iptali
    geri_alma = event_type == _REFUND_REVERSED_EVENT

    # Kayıtlı abonelik — iade ve geri almada İKİ iş için okunur: aşağıdaki
    # ürün kapısı ve `willRenew`in korunması. Okunamazsa bilinmiyor
    # sayılır: kapı açık kalır (eski davranış), `willRenew` yazılmaz.
    mevcut_kayit: dict[str, Any] | None = None
    if iade or geri_alma:
        try:
            mevcut = _subscription_ref(client, uid).get()
            mevcut_kayit = ((mevcut.to_dict() or {})
                            if getattr(mevcut, "exists", False) else None)
        except Exception:
            mevcut_kayit = None

    # KT2/K-4 ikizi: iade yalnız KAYITLI abonelik ürünüyle eşleşiyorsa
    # aboneliğe dokunabilir. Paket listesi dışında kalan yanlış bir ürün
    # kimliğinin iadesi, kullanıcının AYRI ödediği aboneliğini
    # söndürmemeli — gelir defterine negatif işlenir, abonelik durur.
    # Geri alma da aynı kapıdan geçer: başka bir ürünün geri alınan iadesi
    # bugünkü aboneliğin kaydını o ürünle EZMEMELİ.
    if (iade or geri_alma) and product_id:
        mevcut_urun = (mevcut_kayit or {}).get("productId")
        if mevcut_urun and product_id != mevcut_urun:
            logger.error("İade/geri alma ürünü %r kayıtlı abonelikle %r "
                         "eşleşmiyor; abonelik DOKUNULMADI (uid=%s).",
                         product_id, mevcut_urun, uid)
            _record_revenue_event(
                event, _REFUND_REVERSED_EVENT if geri_alma else "REFUND", uid)
            return {"status": "ignored", "event": event_type,
                    "reason": "urun-eslesmiyor"}

    expires_at = _ms_to_datetime(event.get("expiration_at_ms"))
    simdi = dt.datetime.now(dt.timezone.utc)
    son_kullanma_ileride = expires_at is not None and expires_at > simdi

    if geri_alma and not son_kullanma_ileride:
        # Geri almada erişim yalnız RevenueCat'in bildirdiği son kullanma
        # ileride ise açılır. Değilse kayda DOKUNULMAZ: geçmiş tarihle
        # `active=True` yazmak açılmayan bir erişimi açık gösterirdi,
        # `active=False` yazmak da iadeden sonra gelmiş bir yenilemeyi
        # söndürebilirdi. Belgenin "Refund Reversed" örneğinde son kullanma
        # olayın kendi anından ~39 sn ÖNCE (haftalık dönemin olağan sonu;
        # okundu 2026-11-09) — o örneğe göre bu dal istisna değil, olağan
        # yol. Gelir yine yazılır: mağaza parayı yeniden aldı.
        _record_revenue_event(event, _REFUND_REVERSED_EVENT, uid,
                              monetary=True)
        logger.info("REFUND_REVERSED: son kullanma yok/geçmiş, abonelik "
                    "kaydına dokunulmadı (uid=%s).", uid)
        return {"status": "ok", "event": event_type,
                "reason": "erisim-degismedi"}

    if geri_alma:
        active = True
    elif iade_iptali:
        # İadede erişim RevenueCat'in olayda bildirdiği son kullanmaya
        # bağlanır — tarih uydurulmaz, kısaltılmaz da. Belgenin "Refund"
        # örneğinde son kullanma iade anına ÇEKİLMİŞ gelir (aylık ürün,
        # satın almadan ~21,6 sa sonra, olayın kendi anından ~15 dk önce;
        # okundu 2026-11-09): olağan sonuç erişimin kapanmasıdır. İleri
        # bir tarih gelirse ona uyulur — bu dal yalnız savunma, kısaltmak
        # bizim uydurduğumuz bir tarih olurdu. Son kullanma YOKSA kapanır:
        # "yenilenmeyecek" yolundaki gibi açık yazılsaydı son kullanmasız
        # kayıt `get_subscription`ta hiç sönmezdi ve parasını geri alan
        # abone Plus'ı süresiz tutardı.
        active = son_kullanma_ileride
    else:
        active = event_type in (_ACTIVATING_EVENTS | _CANCELLATION_EVENTS)

    record = {
        "active": active,
        "productId": event.get("product_id"),
        "expiresAt": expires_at,
        "isTrial": str(event.get("period_type") or "").upper() == "TRIAL",
        "lastEvent": event_type,
        "store": event.get("store"),
        "updatedAt": simdi,
    }
    if iade or geri_alma:
        # İade ve geri alma otomatik yenileme hakkında bir şey SÖYLEMEZ:
        # belge `CUSTOMER_SUPPORT` için yenileme tercihinin kapandığı
        # anlamına gelmediğini açıkça yazıyor. Önceki değer korunur; yoksa
        # hiç yazılmaz (`status` ucu `will_renew=None` döner). Eskiden iade
        # `CANCELLATION` kümesinde olduğu için `False` yazılıyordu: yenilemesi
        # açık kalan abone "yenilenmeyecek" görünürdü.
        onceki_yenileme = (mevcut_kayit or {}).get("willRenew")
        if onceki_yenileme is not None:
            record["willRenew"] = onceki_yenileme
    else:
        record["willRenew"] = event_type not in _CANCELLATION_EVENTS

    _subscription_ref(client, uid).set(record)
    _mirror_plan(client, uid, record)

    # Parasal abonelik olaylari gelir defterine de islenir (W3); parasal
    # olmayanlar zaman çizelgesi için price=0 ile (AD5).
    #
    # İade CANCELLATION'ı parasal REFUND olarak girer (aynı `event.id`, tek
    # doküman). Parasal olmayan CANCELLATION diye yazılsaydı panel geliri
    # şişkin gösterir, ortaklık iade kapısı (`VOID_EVENT_TYPES`) da onu
    # görmezdi — iade edilmiş abonenin hakedişi ancak 15 günlük pencerede
    # ayrıca bir EXPIRATION gelirse düşerdi.
    #
    # Geri alma parasal ve kendi adıyla: tür REFUND olmadığı için
    # toplamlarda satış tarafına girer ve önceki iadeyle neti düzeltir.
    # Ortaklık hakedişi iadede `void`a düştüyse burada GERİ AÇILMAZ —
    # `_ortaklik_hakedisi` bu türü ne ödül ne iptal sayar. Açılıp
    # açılmayacağı ortak parası ve sahip kararı bekliyor.
    if iade_iptali:
        _record_revenue_event(event, "REFUND", uid, monetary=True)
    elif geri_alma:
        _record_revenue_event(event, _REFUND_REVERSED_EVENT, uid,
                              monetary=True)
    elif event_type in _REVENUE_EVENTS:
        _record_revenue_event(event, event_type, uid, monetary=True)
    elif event_type in _NON_MONETARY_EVENTS:
        _record_revenue_event(event, event_type, uid, monetary=False)

    # Yeni/yenilenen donem aylik token hakkini tazeler. Idempotent: ayni
    # donemin tekrarlanan webhook'u hakki iki kez veremez (isaret esitligi).
    #
    # K2 yedegi: webhook `expiration_at_ms` tasimadan gelirse eskiden
    # reset_allowance HIC yazmiyordu ve ilk alimda bakiye 0 gorunuyordu
    # (ic test bulgusu). Hak yine verilir — ama o is artik `reset_allowance`
    # icinde, cunku BURADA bir tarih UYDURMAK zararliydi.
    #
    # Eski hal "simdi + 35 gun" yaziyordu ve o tarih aylik bir donemin
    # gercek sonundan ILERIDE kaliyordu. Sonuc: bir sonraki GERCEK yenileme
    # (orn. 3 gun sonra, son kullanma = 1 ay sonrasi) uydurulan isaretin
    # GERISINDE kalinca `reset_allowance`in idempotency kapisi dusmuyor ve
    # kullanici o donemin hakkini HIC ALMIYOR. Yani yorumun kendi gerekcesi
    # ("bir sonraki RENEWAL gercek tarihi yazar") tam tersini uretiyordu.
    #
    # Artik None oldugu gibi geciliyor: hak verilir, isaret TASINMAZ.
    #
    # Olay türü ve kimliği de geçer: hak kararı dönem BAŞLATAN olay ile
    # dönem ORTASI olayı ayırıyor (bkz. `wallet.DONEM_BASLATAN_OLAYLAR`).
    if event_type in _ACTIVATING_EVENTS:
        wallet.reset_allowance(uid, expires_at, olay=event_type,
                               event_id=str(event.get("id") or "") or None,
                               urun=event.get("product_id"))

    logger.info("Abonelik guncellendi: uid=%s olay=%s aktif=%s", uid, event_type, active)
    return {"status": "ok", "event": event_type, "active": active}
