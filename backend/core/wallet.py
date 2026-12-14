"""Token cüzdanı — abonelik hakkı + satın alınan paketler.

## Neden var

Abonelik tek başına "sınırsız sohbet" vaat ediyordu ve sohbet, kullanıcı
başına önbelleksiz LLM çağrısı olan TEK uçtur: öngörülemeyen yoğun kullanım
maliyeti doğrusal büyütür. Model değişti — abonelik aylık bir token hakkı
verir, dilenirse üstüne paket alınır:

* ``allowance`` — abonelikle gelen aylık hak. Dönem bitince YENİLENİR,
  DEVREDİLMEZ (kullanıcı kararı).
* ``purchased`` — satın alınan paket bakiyesi. Aya DEVREDER, hiç yanmaz.

Harcama sırası önce ``allowance`` sonra ``purchased``: yanacak olan önce
harcanır, kullanıcının parayla aldığı bakiye korunur.

## Neden transaction

Mevcut ``consume_quota`` get-then-set çalışır ve bu bilinçli bir
yumuşaklıktır (günlük 5 sohbet hakkında yarış penceresi kimseyi
ilgilendirmez). Cüzdan İSE para: iki eşzamanlı istek aynı bakiyeyi iki kez
harcayabilir ya da webhook yeniden denemesi aynı paketi iki kez
yükleyebilir. Harcama ve kredi Firestore transaction'ı içinde; kredi ayrıca
RevenueCat olay kimliğiyle deftere yazılıp idempotent kılınır.

## Sıfır bakiyede ne olur

402 döner — mevcut paywall borusunun aynısı — ama yanına
``X-Paywall-Reason: tokens`` başlığı eklenir. ``detail`` alanı istemcide
kullanıcıya gösterilen düz metindir (friendlyError sözleşmesi), ayrım oraya
gömülemez; istemci başlığa bakıp paywall yerine token mağazasını açar.

## Kademeli açılış

``RYTHO_TOKENS_ENFORCE=0`` iken harcama hesaplanır ve loglanır ama asla
reddedilmez. Eski mobil sürümler yayılana kadar üretim bu kipte çalışır;
bayrak açıldığında istemciler mağaza ekranını zaten biliyor olur.
"""
from __future__ import annotations

import datetime as dt
import logging
import os
from typing import Any, Callable

from fastapi import HTTPException

from core import firestore as firestore_client
# `entitlements` MODÜL olarak: `from ... import is_subscriber` ile kopyalanan
# ad, testlerin (ve olası çalışma zamanı yamalarının) `entitlements.X`
# üzerine yaptığı monkeypatch'i GÖRMEZ — bu dosyada bir kez yaşandı.
from core import entitlements
from core.entitlements import PAYWALL_STATUS
from core.i18n import DEFAULT as DEFAULT_LANG
from core.messages import text

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Ürün gerçeği — SUNUCUDA tutulur, istemciye güvenilmez
# ---------------------------------------------------------------------------

#: Özellik başına token bedeli. Fiyatlandırma LLM maliyetiyle hizalı:
#: sohbet tek kısa çağrı (1), derin raporlar uzun üretim (5). Önbellekten
#: servis edilen tekrar okumalar HİÇ düşmez (bkz. report_service).
TOKEN_COSTS: dict[str, int] = {
    "chat": 1,
    "iching": 2,
    "dyad": 3,
    "natal": 5,
    "bazi": 5,
    "synastry": 5,
    "face": 5,
    # Doğum Heksagramı (İ5): natal ile aynı sınıf — kişiye özel, 30 gün
    # önbellekli kalıcı üretim.
    "birth_hexagram": 5,
    # Yıl haritası (T1): natal sınıfı — SR yılı boyunca önbellekten.
    "solar_return": 5,
    # İç Takvim (T2): natal sınıfı — ay hassasiyetli 30 gün önbellek.
    "progressions": 5,
}

#: Abonelikle gelen aylık hak. **300'den 100'e indirildi** (K1, 2026-10-02).
#:
#: Eski gerekçe hakkı yalnız bir MALİYET tavanı sayıyordu ("300 token tamamı
#: sohbete gitse ~$0,45 LLM gideri") ve iki yönden kusurluydu. Birincisi o
#: sayı hiçbir güncel birim maliyetten türetilemiyor: 300 sohbet turu
#: ~$0,63'tür (300 × ~$0,0021, bkz. docs/maliyet-calismasi.md §1+§6f).
#: İkincisi ve önemlisi: 300 aynı zamanda bir **SATIŞ** tavanıydı ve bu hiç
#: ele alınmamıştı.
#:
#: Ölçüm (sahip, 1.17.0+45, iki gün yoğun gerçek kullanım): ~7 jeton/gün ≈
#: 210 jeton/ay — yani hakkın ALTINDA. Harcama önce `allowance`tan düştüğü
#: için (bkz. `_spend_txn`) parayla alınmış 1300 jetonluk `purchased`
#: bakiyeye SIRA HİÇ GELMEDİ; sahibin cümlesi "bu bitmez, paketler öylece
#: kalır" oldu. 100 ile aynı kullanım hızı hakkı ~14. günde bitirir
#: (100 ÷ 7), yani paket satın almak ANLAMLI hale gelir — değişen şey jeton
#: bedelleri değil, hakkın nerede bittiği.
#:
#: Maliyet tavanı kaybolmadı, DARALDI: 100 jetonun tamamı sohbete gitse
#: ~$0,21 (100 × ~$0,0021) — eski ~$0,63'ün üçte biri.
#:
#: ⚠️ K3 — değişim YALNIZ BİR SONRAKİ DÖNEMDEN geçerli; kimsenin elindeki
#: hak geri alınmaz. HARCAMA YOLUNDA bu kendiliğinden böyle: hem `get_wallet`
#: hem `_spend_txn` tazelemesi yalnız dönem işareti İLERİ gittiğinde yazar,
#: aynı dönemde ikinci kez tetiklenemez. Yani mevcut dönemde 300 almış hesap
#: dönem sonuna kadar 300'üyle kalır. Bu kapalı testteki gerçek alım yapmış
#: hesapları (sahibinki dahil) "jetonlarım gitti" şikâyetinden koruyan tek
#: şey ve sessizce bozulabileceği için bekçili:
#: test_wallet.py::test_K3_mevcut_donemde_eski_hak_GERI_ALINMAZ.
#:
#: ⚠️ AMA K3 GARANTİSİ TAM DEĞİL — bu cümle "hiçbir yol hakkı düşürmez"
#: diye okunmamalı. `reset_allowance` (webhook birincil yolu) dönem
#: işaretini DÖNEM ORTASINDA ileri taşıyan iki girdiyle çağrılabilir ve o
#: an elindeki hak tavana (artık 100) yazılır:
#:   1. `SUBSCRIPTION_EXTENDED` — `api/billing.py::_ACTIVATING_EVENTS`
#:      içinde ve işi tam olarak dönemi ortasında uzatmaktır.
#:   2. `expiration_at_ms` TAŞIMAYAN herhangi bir aktive eden olay
#:      (ör. `UNCANCELLATION`) — çağıran, bulunamayan tarih yerine
#:      "şimdi + 35 gün" koyuyor (K2 yedeği, aynı dosyada gerekçeli) ve o
#:      tarih aylık bir dönemin işaretinden HER ZAMAN ileridir.
#: 300 hakkı 287'ye düşmüş bir hesapta ikisi de 187 jetonu yer. 300 → 100
#: öncesi bu yol görünmezdi (tazeleme 300'ü yine 300 yapıyordu, hediye);
#: geçiş dönemi boyunca KAYIP üretir. Buradan kapatılamaz: `reset_allowance`
#: olay tipini görmüyor, yani onarım çağıranı da değiştirmek demek —
#: P4 paketinin dışında, bu yüzden ölçülüp YAZILDI, susulmadı.
#: (Düzeltme 2026-12-14: bu blok bayat. Kayıp yolu `reset_allowance`ın ve
#: iki tembel tazelemenin `max`ıyla kapandı — hak yalnız YUKARI çekilir —,
#: "şimdi + 35 gün" uydurması kaldırıldı ve `reset_allowance` artık olay
#: türünü alıyor (`DONEM_BASLATAN_OLAYLAR`). Kalan etki: dönem ortası olay
#: İLERİ bir bitişle gelirse hakkı 100'e TAMAMLAR, düşürmez.)
#: (İkinci düzeltme 2026-12-14: yukarıdaki "aynı dönemde ikinci kez
#: tetiklenemez" de son kullanmasız (K2) hakta doğru değildi — işaret
#: taşınmadığı için aynı dönemin ilk tarihli gözlemi hakkı yeniden
#: dolduruyordu. Kapı artık `_tembel_tazeleme_kapali_mi`.)
MONTHLY_TOKEN_ALLOWANCE = 100

#: RevenueCat consumable ürün kimliği -> token adedi. Webhook yalnızca bu
#: listedeki ürünleri paket sayar; liste dışı ürün kimliği abonelik borusuna
#: gider. İstemciden gelen hiçbir sayıya güvenilmez.
#:
#: 50/100/200 (sahip kararı 2026-10-14; eski 100/300/1000): "bu kadar kredi
#: kullanılamaz bile" — paket aylık haktan BÜYÜK olmamalı, hak bitince
#: ayın kalanını kapatan bir tamamlayıcı. Fiyat Play'de (₺80/₺140/₺250);
#: kod fiyatı bilmez. Kimlikler DEĞİŞMEZ: değişirse satın alma tanınmaz.
#: ⚠️ Adet DÜŞÜNCE sıra: önce Console fiyat/ad, sonra bu dağıtım — tersi
#: kullanıcıya eski fiyata az kredi verirdi.
TOKEN_PACKS: dict[str, int] = {
    "rytho_tokens_small": 50,
    "rytho_tokens_medium": 100,
    "rytho_tokens_large": 200,
}

#: Kuru çalışma bayrağı. 0 iken harcama loglanır ama reddedilmez.
TOKENS_ENFORCE: bool = os.getenv("RYTHO_TOKENS_ENFORCE", "0") == "1"

#: Deneme dönemi hoş geldin jetonu (OT6): yeni hesap ilk 3 gün Plus
#: kapılarını kullanır (core.entitlements.in_trial) ama jetonlu yüzeyler
#: (rapor 5, dyad 3, sohbet 1) bakiye ister — deneme "tüm özellikler"
#: vaadini ancak küçük bir başlangıç bakiyesiyle tutar. `credit_promo`
#: defteriyle hesap başına TEK SEFER yüklenir; deneme bitince kalan
#: bakiye kullanıcıda kalır (30 jeton ≈ $0,06 tavan maliyet).
TRIAL_PROMO_CODE = "TRIAL-WELCOME"
TRIAL_TOKENS = 30


def _wallet_ref(uid: str):
    client = firestore_client.get_client()
    if client is None:
        return None
    return (client.collection("users").document(uid)
            .collection("private").document("wallet"))


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _ts(value: Any) -> float:
    """Firestore zaman damgasını karşılaştırılabilir sayıya indirger."""
    try:
        return value.timestamp()
    except AttributeError:
        return 0.0


#: Hakkı BİLEREK verilmemiş dönemin sonu (bkz.
#: `donem_isaretini_hak_vermeden_kur`). Yalnız devirde yazılır — REST yedeği
#: ve kaynağında cüzdan olmayan kopya yolu kurar, cüzdan devri dönemiyle
#: birlikte hedefe taşır (`_DONEM_KARARI`) —, bir dönemin hakkı verildiği
#: an (dönem başlatan olay ya da ileri bitiş) None'a çekilir.
_TUTULAN_DONEM = "hakVerilmeyenDonemSonu"

#: Aynı dönemin iki gösterimi arasında kabul edilen sapma (sn). Dönem sonu
#: iki ayrı kaynaktan geliyor: REST `current_period_ends_at` ve webhook
#: `expiration_at_ms`. İkisinin aynı milisaniyeyi taşıdığı ÖLÇÜLMEDİ ve
#: kapı `>` olduğu için tek milisaniyelik fark bile "işaret ileri gitti"
#: sayılıp tembel tazelemeyi tetikliyordu (ölçülen: 1 sn sapmalı
#: CANCELLATION hakkı 0 → 100 yaptı).
#: Üst sınır en kısa gerçek dönemden: mağazaların test ortamında aylık
#: dönem dakikalar mertebesine iniyor (App Store sandbox ve Play test
#: hesabında 5 dk — mağaza belgesi, bu turda yeniden okunmadı). 60 sn
#: gerçek bir yeni dönemi asla yutmaz, gösterim sapmasını yutar.
_AYNI_DONEM_TOLERANSI_SN = 60.0


def _tutulan_donemde_mi(veri: dict[str, Any], bitis: Any) -> bool:
    """`bitis`, hakkı bilerek verilmemiş dönemin sonu mu (± tolerans)?

    Bu dönemde hak veren her yol (`get_wallet`/`_spend_txn` tembel
    tazelemesi, `reset_allowance`) buna bakar. Bakmasaydı REST devrinin
    "hak verme" kararı aynı döneme ait İLK olayla (iptal, geri açma, ürün
    değişimi) delinir ve "sil → yeni hesap → geri yükle" döngüsü yine +100
    olurdu — B kararının bedeli ödenir, koruduğu musluk açık kalırdı."""
    tutulan = veri.get(_TUTULAN_DONEM)
    if tutulan is None or bitis is None:
        return False
    return abs(_ts(bitis) - _ts(tutulan)) <= _AYNI_DONEM_TOLERANSI_SN


#: Hakkı BİLEREK verilmemiş ama BİTİŞİ BİLİNMEYEN dönem (True/yok).
#: `_TUTULAN_DONEM`in tarihsiz ikizi: devir hedefe dönemi taşıyamadığında
#: yazılır — REST anahtarsız, müşteri tanınmıyor, çelişkili "yok", kalıcı
#: ya da geçici hata, REST'siz kurulumda cüzdansız kaynağın bitişsiz kaydı.
#: Yokken (ölçüldü 2026-12-14, dört REST dalında da) hedefe ne kayıt ne
#: tutma yazılıyordu; hedefe düşen ilk tarihli olay kaydı X ile yazıyor ve
#: cüzdansız hedefte tembel tazeleme silinmiş kaynağın HARCANMIŞ dönemini
#: yeniden veriyordu (dönem toplamı 200). REST sırları deploy betiğinde
#: isteğe bağlı olduğu için anahtarsız kurulum bu yolu varsayılan olarak
#: açık tutuyordu. Tarih UYDURULMAZ: bitiş bilinmiyor, bu yüzden "hangi
#: dönem" sorusu sorulmaz — tutma, bu hesaba gelen bir sonraki dönem
#: BAŞLATAN olaya (ya da REST'in ölçtüğü X'le tarihli tutmaya) kadar her
#: dönem ortası hak yolunu kapatır.
_TUTULAN_TARIHSIZ = "hakVerilmeyenDonemTarihsiz"

#: Son kullanmasız (K2) verilmiş hakkın künyesi: verildiği an, veren olay,
#: o an duran işaret ve ürünün dönem tavanı. K2 bayrağı tek başına "bu
#: dönemde verdim" der ama HANGİ dönem olduğunu söylemez; bu yüzden aynı
#: dönemin ilk tarihli gözlemi "işaret ileri gitti" sayılıp hakkı yeniden
#: dolduruyordu (musluk-2, ölçüldü: 40 → 100, gecikmiş RENEWAL'la da).
#: Künye o soruyu tarihsiz cevaplar: bitiş, hakkın verildiği dönemin
#: mümkün en geç sonundan ileride mi (`_k2_donemi_mi`).
_K2_KUNYE = "hakBitissizVerilis"

#: Bir dönemin olabilecek en uzun süresi (sn): aylık en çok 31 gün, yıllık
#: 366. Ölçüt "dönem sonu ≤ dayanak + tavan" ve dayanak dönem BAŞINDAN
#: önce olamaz; tavanın altında kalan her bitiş o dönemin kendisidir.
_AYLIK_DONEM_TAVANI_SN = 31 * 86400.0
_YILLIK_DONEM_TAVANI_SN = 366 * 86400.0


def _donem_tavani_sn(urun: Any) -> float:
    """Ürün kimliğinden dönem tavanı. Yıllık tanımı panelin gelir sayımıyla
    aynı (`services/stats_service.py`: kimlikte "yearly"/"annual"); ürün
    bilinmiyorsa aylık — tek satılan Plus ürünü aylık."""
    kimlik = str(urun or "").lower()
    if "yearly" in kimlik or "annual" in kimlik:
        return _YILLIK_DONEM_TAVANI_SN
    return _AYLIK_DONEM_TAVANI_SN


def _k2_donemi_mi(veri: dict[str, Any], bitis: Any, *,
                  donem_basi: bool) -> bool:
    """`bitis`, hakkı son kullanmasız (K2) verilmiş dönemin sonu mu?

    True ise o dönemin hakkı zaten verildi: tembel tazeleme ve tarihli
    olay onu ikinci kez vermez (musluk-2). Dayanak:

    * K2'yi dönem BAŞLATAN olay verdiyse dönem o an başladı → dayanak
      veriliş anı. Ardından gelen dönem başlatan olay ise HER ZAMAN başka
      dönemdir: mağaza test ortamında aylık dönem dakikalardır ve "bir ay
      içinde mi" sorusu oradaki her yenilemeyi yutardı.
    * K2'yi dönem ORTASI olay verdiyse dönemin başı bilinmez. O an duran
      işaret bir dönem içindeyse K2 onun hemen ardındaki dönemi verdi
      (kaçmış yenileme) → dayanak o işaret; tohum 119'da gecikmiş
      RENEWAL(X1 + ~1 ay) tam bununla durur. İşaret yoksa ya da eskiyse
      dönem başlatan olaya "aynı dönem" DENMEZ: K2'nin hangi dönemi
      karşıladığı bilinmiyor ve yanlış "aynı" ödenmiş bir dönemin hakkını
      yutardı (değişmez: her ödenen dönemin hakkı verilir); bedeli, bu dar
      hâlde (cüzdansız + bitişsiz olay + gecikmiş yenileme) bir dönemin
      ikinci kez verilebilmesi. Öteki gözlemlerde dayanak veriliş anı.
      Bilinen sınır: dakikalık test dönemlerinde işaret dayanaklı karar,
      K2'den sonraki İLK dönem başlatan olayı (başka dönem olsa da) "aynı"
      sayar ve o tek olayın hakkını yutar; K2 o olayla tarihli işarete
      döner, sonrakiler olağan yoldan karar bulur. Üretimde aylık dönemde
      yanılma payı yok (X1 + 31 gün ile X1 + 2 dönem ayrık).

    Künyesiz eski bayrak (bu turdan önce yazılmış) eski davranışı alır:
    "aynı dönem" diyemeyiz, yani karar tarihten okunur.
    """
    if not veri.get("allowanceGrantedWithoutExpiry") or bitis is None:
        return False
    kunye = veri.get(_K2_KUNYE)
    if not isinstance(kunye, dict) or kunye.get("an") is None:
        return False
    tavan = (float(kunye.get("donemSn") or _AYLIK_DONEM_TAVANI_SN)
             + _AYNI_DONEM_TOLERANSI_SN)
    if kunye.get("olay") in DONEM_BASLATAN_OLAYLAR:
        if donem_basi:
            return False
        dayanak = kunye["an"]
    else:
        onceki = kunye.get("oncekiIsaret")
        if onceki is not None and _ts(kunye["an"]) - _ts(onceki) <= tavan:
            dayanak = onceki
        elif donem_basi:
            return False
        else:
            dayanak = kunye["an"]
    return _ts(bitis) - _ts(dayanak) <= tavan


def _tembel_tazeleme_kapali_mi(veri: dict[str, Any], bitis: Any) -> bool:
    """Tembel tazelemeyi (`get_wallet`, `_spend_txn`) durduran üç karar:
    REST'in tuttuğu dönem, bitişi bilinmeden tutulan dönem ve son
    kullanmasız hakkı zaten verilmiş dönem. İki yol aynı kapıyı paylaşır;
    biri unutulsaydı görünüm ile harcama ayrışırdı."""
    return (_tutulan_donemde_mi(veri, bitis)
            or bool(veri.get(_TUTULAN_TARIHSIZ))
            or _k2_donemi_mi(veri, bitis, donem_basi=False))


# ---------------------------------------------------------------------------
# Okuma
# ---------------------------------------------------------------------------

def get_wallet(uid: str) -> dict[str, Any]:
    """Cüzdanın istemciye gösterilecek hâli; tembel sıfırlama YANSITILIR
    ama yazılmaz (yazma yalnızca harcama/kredi anında, transaction içinde).
    """
    ref = _wallet_ref(uid)
    data: dict[str, Any] = {}
    # Okuma GERÇEKTEN düştü mü? "Depo yok" (ref None, yerel/test) ile "depo
    # cevap vermedi" aynı şey DEĞİL ve ayrımı burada kaybetmek para turunda
    # bir yalan üretiyordu: istisna yutuluyor, `data` boş kalıyor ve uç
    # {allowance: 0, purchased: 0} + HTTP 200 dönüyordu. İstemci bunu BAŞARILI
    # yanıt sayıp "0" çiziyor, yani 1300 jetonu olan kullanıcı bakiyesinin
    # bittiğini sanıp mağazaya gidiyordu. İstemcideki `WalletStatus.bilinmiyor`
    # tam bu yalanı önlemek için eklenmişti ama yalnız TAŞIMA hatasında
    # tetikleniyor; geçerli bir 200 onu devre dışı bırakıyor.
    okundu = True
    if ref is not None:
        try:
            snapshot = ref.get()
            data = (snapshot.to_dict() or {}) if snapshot.exists else {}
        except Exception as exc:
            logger.warning("Cüzdan okunamadı (%s): %s", uid, exc)
            okundu = False

    allowance = int(data.get("allowance", 0))
    marker = data.get("allowanceExpiresAt")

    sub = entitlements.get_subscription(uid)
    sub_expires = sub.get("expiresAt")
    if (sub.get("active") and _ts(sub_expires) > _ts(marker)
            and not _tembel_tazeleme_kapali_mi(data, sub_expires)):
        # Yeni dönem başlamış, webhook resetini kaçırmışız: görünümde tam
        # hakkı göster. Kalıcı yazım ilk harcamada yapılır.
        #
        # ⚠️ `max` ŞART, düz atama DEĞİL. "İşaret ileri gitti" ile "yeni dönem
        # başladı" aynı şey değil: SUBSCRIPTION_EXTENDED, UNCANCELLATION ve
        # PRODUCT_CHANGE dönemin ORTASINDA kaydın bitişini ileri taşıyabiliyor.
        # Düz atama o anda elde kalan hakkı tavana indirirdi: 287 → 100.
        # 300 → 100 geçişinden ÖNCE bu yol görünmezdi (300'ü yine 300
        # yapıyordu, hediye); tavan düştüğü an KAYIP üretir ve bu, K3
        # kararının önlemek için var olduğu tek şikâyetin ta kendisidir.
        # Tazeleme hakkı yalnız YUKARI çeker.
        # (Düzeltme 2026-12-14: burada billing'in tarihsiz olaya "şimdi + 35
        # gün" koyduğu yazıyordu; o uydurma kaldırılmıştı, gerekçe bayattı.)
        allowance = max(allowance, MONTHLY_TOKEN_ALLOWANCE)
        marker = sub_expires
    elif (sub.get("active") and _ts(sub_expires) > _ts(marker)
          and _k2_donemi_mi(data, sub_expires, donem_basi=False)):
        # Son kullanmasız verilen hakkın dönemi X'te bitiyor: hak verildi,
        # yenilenme anı ölçülmüş X (görünüm; yazım `_spend_txn`te).
        marker = sub_expires

    return {
        "allowance": allowance if sub.get("active") else 0,
        "purchased": int(data.get("purchased", 0)),
        # ⚠️ K3 geçiş dönemi: `allowance` bu alandan BÜYÜK olabilir (önceki
        # dönemde 300 yazılmış hak, yeni tavan 100). Hak geri alınmadığı için
        # bu doğru veridir ve bir dönem sürer. Sayıyı burada tavana kırpmak
        # kullanıcının GERÇEKTEN sahip olduğu hakkı eksik göstermek olurdu;
        # "X / Y" biçiminde çizen yüzeyler o dönem boyunca "287 / 100" gösterir.
        "monthly_allowance": MONTHLY_TOKEN_ALLOWANCE,
        "allowance_resets_at": marker,
        "costs": dict(TOKEN_COSTS),
        # Paket adetleri de SUNUCU gerçeğidir: istemci bunları kendi sabitinden
        # (token_store_screen.dart `kPackDisplayAmounts`) çiziyordu, yani
        # ekrandaki "300 kredi" ile webhook'un yüklediği sayı iki ayrı yerde
        # yazılıydı ve biri değişince öteki sessizce yalan söylerdi. Aboneliğe
        # bağlı DEĞİL (monthly_allowance gibi): abone olmayan da mağaza
        # ekranını görüyor ve orada hangi paketin kaç kredi olduğu yazıyor.
        "packs": dict(TOKEN_PACKS),
        # Yanıt katmanı bunu okur ve okunamadıysa 200 DÖNMEZ (bkz. yukarıdaki
        # gerekçe). Harcama yolundaki `charge_metered` fail-open davranışı
        # bilinçli olarak DEĞİŞMİYOR: o yolda bir okuma hatası kullanıcıyı
        # hizmetten mahrum etmesin diye geçirgen; yalan yalnız KULLANICIYA
        # SAYI GÖSTEREN uçta zararlı.
        "okundu": okundu,
    }


# ---------------------------------------------------------------------------
# Harcama
# ---------------------------------------------------------------------------

def _spend_txn(transaction, ref, uid: str, feature: str, cost: int) -> bool:
    """Transaction gövdesi: oku, gerekirse dönemi tazele, düş, yaz.

    Başarılı düşüm deftere de yazılır (type=debit): "kim, neye, kaç jeton"
    sorusunun kalıcı cevabı. Defter bakiye MUTASYONUNU aynalar — kuru
    çalışma bayrağından bağımsızdır, çünkü ENFORCE=0'da da bakiye düşer
    (bayrak yalnız yetersiz-bakiye reddini bastırır). Yazım transaction
    tamponunda biriktiği için retry çift kayıt üretemez: her deneme
    gövdeyi (ve ledger_ref'i) sıfırdan kurar, tampon yalnız başarılı
    commit'te işlenir.
    """
    snapshot = ref.get(transaction=transaction)
    data = (snapshot.to_dict() or {}) if snapshot.exists else {}

    allowance = int(data.get("allowance", 0))
    marker = data.get("allowanceExpiresAt")

    # Tembel dönem tazeleme: webhook RENEWAL'i kaçırdıysa bile kullanıcı
    # yeni dönemde hakkını alır. `get_subscription` transaction dışı bir
    # okuma ama tek yönlü: yalnızca İLERİ tarihli döneme tazeler.
    # (Düzeltme 2026-12-14: burada "aynı dönemde ikinci kez tetiklenemez,
    # işaret eşitlenince koşul düşer" yazıyordu. İşaret, hakkı veren yol
    # onu taşıdıysa eşitlenir; son kullanmasız (K2) hak işareti TAŞIMAZ ve
    # aynı dönemin ilk tarihli gözlemi buradan hakkı yeniden dolduruyordu —
    # ölçüldü 40 → 100. Kapı artık `_tembel_tazeleme_kapali_mi`.)
    sub = entitlements.get_subscription(uid)
    yeni_donem = False
    k2_donemi_tarihlendi = False
    if sub.get("active"):
        ileri = _ts(sub.get("expiresAt")) > _ts(marker)
        if ileri and not _tembel_tazeleme_kapali_mi(data,
                                                    sub.get("expiresAt")):
            # `max`: işaretin ileri gitmesi dönemin bittiğini kanıtlamaz —
            # gerekçe get_wallet'taki ikiziyle aynı. Burası YAZAN yol olduğu
            # için düz atama kaybı kalıcı hâle getirirdi.
            allowance = max(allowance, MONTHLY_TOKEN_ALLOWANCE)
            marker = sub.get("expiresAt")
            yeni_donem = True
        elif ileri and _k2_donemi_mi(data, sub.get("expiresAt"),
                                     donem_basi=False):
            # Son kullanmasız hakkın dönemi artık ölçülü (X): K2 tarihli
            # işarete dönüşür, hak DEĞİŞMEZ. Sonraki bitişsiz dönem ortası
            # olay canlı işarete takılır, X'ten ileri bitiş yeni dönemdir.
            marker = sub.get("expiresAt")
            k2_donemi_tarihlendi = True
    else:
        # Abonelik yoksa dönem de yok: sönmüş dönemden kalan hak HARCANAMAZ.
        # Yalnızca satın alınmış bakiye geçerlidir; o zaten devrediyor.
        allowance = 0

    purchased = int(data.get("purchased", 0))
    if allowance + purchased < cost:
        return False

    # Önce yanacak olan: dönem sonunda sıfırlanan allowance.
    dusen = min(allowance, cost)
    allowance -= dusen
    purchased -= cost - dusen

    # `{**data, ...}`: öteki yazanlarla (credit_pack, debit_refund…) aynı.
    # Eski hâli yalnız dört alanı TAM `set` ile yazıyordu ve her harcama
    # dönem bayraklarını SİLİYORDU: K2'nin "bu dönemde son kullanmasız
    # verdim" bayrağı ilk harcamada gidiyor, ikinci son kullanmasız olay
    # hakkı yeniden 100'e dolduruyordu — bayrağın önlemek için var olduğu
    # musluk, tam önlemesi gereken senaryoda (hak harcanmışken) açıktı
    # (ölçüldü; bekçi `test_harcama_k2_bayragini_silmez`).
    govde: dict[str, Any] = {
        **data,
        "allowance": allowance,
        "allowanceExpiresAt": marker,
        "purchased": purchased,
        "updatedAt": _now(),
    }
    if yeni_donem or k2_donemi_tarihlendi:
        # Gerçek bitişli yeni dönem: önceki dönemin bayrakları anlamsız
        # (`reset_allowance`ın gerçek-bitiş dalının ikizi). Kalsalardı yeni
        # dönemin son kullanmasız olayı ya da sapmalı bitişi yutulurdu.
        # K2 dönemi tarihlendiğinde de bayrak ve künye görevini işarete
        # devreder. Yalnız VAR olan bayrak indirilir: hiç taşımamış cüzdana
        # alan eklenmez.
        if data.get("allowanceGrantedWithoutExpiry"):
            govde["allowanceGrantedWithoutExpiry"] = False
        if data.get(_K2_KUNYE) is not None:
            govde[_K2_KUNYE] = None
        if yeni_donem and data.get(_TUTULAN_DONEM) is not None:
            govde[_TUTULAN_DONEM] = None
    transaction.set(ref, govde)
    ledger_ref = ref.collection("ledger").document()
    transaction.set(ledger_ref, {
        "type": "debit",
        "feature": feature,
        "amount": cost,
        "allowancePart": dusen,
        "purchasedPart": cost - dusen,
        "at": _now(),
    })
    return True


def spend(uid: str, feature: str, *, lang: str = DEFAULT_LANG) -> None:
    """Özelliğin bedelini düşer; bakiye yetmezse 402 (tokens) fırlatır.

    Firestore erişilemezse İSTEK DÜŞÜRÜLMEZ (fail-open) — mevcut kota
    katmanının duruşuyla tutarlı: altyapı sorunu kullanıcının suçu değil.
    """
    cost = TOKEN_COSTS.get(feature)
    if not cost:
        return

    ref = _wallet_ref(uid)
    if ref is None:
        logger.warning("Cüzdan yok (Firestore kapalı); %s bedava geçti.", feature)
        return

    try:
        from google.cloud import firestore as gcf

        client = firestore_client.get_client()
        transaction = client.transaction()

        @gcf.transactional
        def _run(txn):
            return _spend_txn(txn, ref, uid, feature, cost)

        yeterli = _run(transaction)
    except Exception as exc:
        logger.warning("Token düşümü yapılamadı (%s/%s): %s", uid, feature, exc)
        return

    if yeterli:
        return

    if not TOKENS_ENFORCE:
        # Kuru çalışma: reddedilecek isteği logla ama geçir. Bayrak
        # açılmadan önce üretimdeki gerçek etkiyi buradan ölçeriz.
        logger.info("TOKENS kuru-çalışma: %s/%s reddedilecekti.", uid, feature)
        return

    raise HTTPException(
        status_code=PAYWALL_STATUS,
        detail=text("tokens.empty", lang),
        headers={"X-Paywall-Reason": "tokens"},
    )


def refund_spend(uid: str, feature: str) -> bool:
    """LLM üretemediyse bedeli iade eder — kullanıcı almadığı şeye ödemez.

    İade ``purchased``'a yazılır: hangi kovadan düştüğünü geri izlemek
    transaction dışında güvenilmez ve kullanıcı LEHİNE yanılmak doğrudur
    (purchased devrettiği için iade asla yanmaz).

    DÖNÜŞ: bakiye artışı GERÇEKTEN yazıldıysa ``True``.

    ⚠️ Bu dönüş bir süs değil: istemci artık kullanıcıya "harcanan jetonun
    iade edildi" CÜMLESİNİ kuruyor (gz-2). Eskiden çağıran taraf yalnız
    "iade geri çağrısı geçildi mi" bilgisine bakıyordu, yani iade yazımı
    düşüp `logger.warning` ile yutulduğunda ekranda YİNE "iade edildi"
    yazıyordu — ödemiş kullanıcıya verilen yalan bir söz. Defterin
    düşmesi ``True``'yu bozmaz: iade YAPILDI, yalnız izi eksik kaldı.
    """
    cost = TOKEN_COSTS.get(feature)
    if not cost:
        return False
    ref = _wallet_ref(uid)
    if ref is None:
        return False
    try:
        from google.cloud import firestore as gcf
        ref.set({"purchased": gcf.Increment(cost), "updatedAt": _now()},
                merge=True)
    except Exception as exc:
        logger.warning("Token iadesi yapılamadı (%s/%s): %s", uid, feature, exc)
        return False
    try:
        # İade defteri: bakiye artışının izi. Ayrı try — defter düşerse
        # iade YAPILDI, yalnız iz eksik kalır; log bunu doğru söylemeli.
        ref.collection("ledger").document().set({
            "type": "spend_refund", "feature": feature,
            "amount": cost, "at": _now(),
        })
    except Exception as exc:
        logger.warning("İade defteri yazılamadı (%s/%s): %s", uid, feature, exc)
    # Defter düşse de iade YAPILDI: kullanıcının bakiyesi arttı.
    return True


def spender(uid: str, feature: str, *, lang: str = DEFAULT_LANG) -> Callable[[], None]:
    """`_cached_generate`'e verilecek harcama geri çağrısı üretir."""
    def _spend() -> None:
        spend(uid, feature, lang=lang)
    return _spend


# ---------------------------------------------------------------------------
# Ücretsiz katman + cüzdan birleşik kapısı (sohbet / iching)
# ---------------------------------------------------------------------------

def quota_detail(feature: str, free_limit: int, lang: str) -> str:
    """Dolu günlük kota 402'sinin ``detail`` metni — yer tutucular TEK yerden.

    `quota.chat` artık "sınırsız" demiyor, SAYI söylüyor: aylık hak ve mesaj
    bedeli (ozellikler.md "İddia edilemeyecekler" — "Sınırsız AI" yasak).
    Sayılar şablona elle yazılmaz, buradan gider; `messages.py` bu modülü
    içe ALAMAZ (döngü: wallet messages'ı alıyor), o yüzden doldurma
    çağıran tarafta. Üç çağıran var (sohbet, önbellekli iching, dead-code
    `entitlements.enforce_daily_quota`) ve `str.format` eksik anahtarda
    KeyError atar — yani bir yer tutucu eklenip bir çağıranda unutulursa
    kullanıcı tam kotası dolduğu anda 500 görür. Fazla anahtar zararsızdır
    (`format` yok sayar), bu yüzden küme her özellik için AYNI ve geniş.
    """
    return text(f"quota.{feature}", lang, fallback="quota.default",
                limit=free_limit,
                allowance=MONTHLY_TOKEN_ALLOWANCE,
                chat_cost=TOKEN_COSTS["chat"],
                cost=TOKEN_COSTS.get(feature, 0))


def charge_metered(user, feature: str, free_limit: int,
                   *, lang: str = DEFAULT_LANG) -> bool:
    """Günlük ücretsiz hak + cüzdanı tek kapıda birleştirir (ÖNBELLEKSİZ
    uçlar için — sohbet). Dönen değer: cüzdandan token düştü mü (iade
    kararı için; ücretsiz kotadan geçen istekte iade edilecek şey yok).

    Sıra: abone cüzdanından harcar (aylık hak bunun için var); ücretsiz
    kullanıcı önce günlük hakkını yer, bitince satın alınmış paketi varsa
    ondan harcar (paket almak için abonelik ŞART DEĞİL — bilinçli karar),
    o da yoksa mevcut kota metniyle 402.
    """
    from core.entitlements import consume_quota  # döngüsel import kırıcı

    # KT2: yalnız GERÇEK mağaza abonesi (ya da FORCE_PLUS test kipi)
    # doğrudan cüzdandan harcar — aylık hak (MONTHLY_TOKEN_ALLOWANCE) bunun
    # için var.
    # Sunucu denemesindeki (in_trial) kullanıcı ESKİDEN buraya düşüyordu
    # ve günlük ücretsiz hakkını KAYBEDİYORDU: 30 karşılama jetonu bir
    # rapor turunda bitince, denemenin kalan günlerinde ücretsiz
    # kullanıcıdan bile kısıtlı kalıyordu. Deneme artık ücretsiz hakkın
    # ÜSTÜNE jeton verir, yerine değil.
    if entitlements.FORCE_PLUS or entitlements.get_subscription(
            user.uid).get("active"):
        spend(user.uid, feature, lang=lang)
        return True

    if consume_quota(user.uid, feature, free_limit):
        return False

    # Günlük hak bitti; bakiye (deneme jetonu ya da paket) kurtarabilir.
    wallet_state = get_wallet(user.uid)
    if wallet_state.get("purchased", 0) >= TOKEN_COSTS.get(feature, 0):
        spend(user.uid, feature, lang=lang)
        return True

    raise HTTPException(
        status_code=PAYWALL_STATUS,
        detail=quota_detail(feature, free_limit, lang),
    )


def metered_callbacks(user, feature: str, free_limit: int,
                      *, lang: str = DEFAULT_LANG,
                      ) -> tuple[Callable[[], None] | None,
                                 Callable[[], bool] | None]:
    """ÖNBELLEKLİ ölçülü uçlar (iching) için harcama geri çağrıları.

    `charge_metered`'dan farkı: burada hiçbir şey HEMEN harcanmaz — dönen
    ``spend`` geri çağrısı `_cached_generate` içinde yalnızca önbellek
    kaçırıldığında çalışır. Peşin harcasaydık abone, saatlik önbellekteki
    aynı çekilişe ikinci bakışında da ödeme yapardı.

    Ücretsiz günlük hak İSE peşin düşer (bugünkü davranış): "günde 1 çekiliş"
    ritüel sınırıdır, üretim maliyeti sınırı değil.
    """
    from core.entitlements import consume_quota  # döngüsel import kırıcı

    def _spend() -> None:
        spend(user.uid, feature, lang=lang)

    def _refund() -> bool:
        # Dönüş TAŞINIR: `_cached_generate` bununla "jetonun iade edildi"
        # cümlesini kuruyor (gz-2). Yutarsak iching yolunda bayrak her
        # zaman False olur ve iade edilen jeton kullanıcıya SÖYLENMEZ.
        return refund_spend(user.uid, feature)

    # KT2: charge_metered ile aynı ayrım — deneme kullanıcısı günlük
    # ücretsiz hakkını korur (gerekçe yukarıda).
    if entitlements.FORCE_PLUS or entitlements.get_subscription(
            user.uid).get("active"):
        return _spend, _refund

    if consume_quota(user.uid, feature, free_limit):
        return None, None

    wallet_state = get_wallet(user.uid)
    if wallet_state.get("purchased", 0) >= TOKEN_COSTS.get(feature, 0):
        return _spend, _refund

    raise HTTPException(
        status_code=PAYWALL_STATUS,
        detail=quota_detail(feature, free_limit, lang),
    )


# ---------------------------------------------------------------------------
# Kredi — RevenueCat webhook'undan
# ---------------------------------------------------------------------------

def credit_pack(uid: str, product_id: str, event_id: str) -> bool:
    """Paket satın alımını cüzdana yükler. Olay kimliğiyle idempotent:
    webhook yeniden denemesi aynı paketi İKİ KEZ yükleyemez.
    """
    amount = TOKEN_PACKS.get(product_id)
    if not amount:
        return False
    ref = _wallet_ref(uid)
    if ref is None:
        # Yükleme kaybolmasın: hata fırlat ki webhook 500 görüp yeniden
        # denesin. Harcamadaki fail-open BURADA YANLIŞ olurdu — orada
        # kaybedilen tek istek, burada kullanıcının parası.
        raise RuntimeError("Firestore erisilemiyor; kredi ertelendi.")

    ledger_ref = ref.collection("ledger").document(str(event_id))

    from google.cloud import firestore as gcf

    client = firestore_client.get_client()
    transaction = client.transaction()

    @gcf.transactional
    def _run(txn) -> bool:
        if ledger_ref.get(transaction=txn).exists:
            return False  # zaten işlendi
        snapshot = ref.get(transaction=txn)
        data = (snapshot.to_dict() or {}) if snapshot.exists else {}
        txn.set(ref, {**data,
                      "purchased": int(data.get("purchased", 0)) + amount,
                      "updatedAt": _now()})
        txn.set(ledger_ref, {"type": "credit", "productId": product_id,
                             "amount": amount, "at": _now()})
        return True

    islendi = _run(transaction)
    if islendi:
        logger.info("Token paketi yüklendi: uid=%s ürün=%s +%d", uid, product_id, amount)
    else:
        logger.info("Token kredisi zaten işlenmiş (idempotent): %s", event_id)
    return True


def credit_promo(uid: str, code: str, amount: int) -> bool:
    """Ortak kodu bonusunu cüzdana yükler (W7) — credit_pack'in varyantı.

    Defter kimliği ``promo-{KOD}``: aynı kullanıcı aynı kodu iki kez
    yükleyemez (uid başına idempotent; kod zaten attribution'la tek sefer
    ama savunma iki katmanlı). ``False`` = zaten işlenmişti.
    """
    if amount <= 0:
        return False
    ref = _wallet_ref(uid)
    if ref is None:
        raise RuntimeError("Firestore erisilemiyor; promo ertelendi.")

    ledger_ref = ref.collection("ledger").document(f"promo-{code}")

    from google.cloud import firestore as gcf

    client = firestore_client.get_client()
    transaction = client.transaction()

    @gcf.transactional
    def _run(txn) -> bool:
        if ledger_ref.get(transaction=txn).exists:
            return False
        snapshot = ref.get(transaction=txn)
        data = (snapshot.to_dict() or {}) if snapshot.exists else {}
        txn.set(ref, {**data,
                      "purchased": int(data.get("purchased", 0)) + amount,
                      "updatedAt": _now()})
        txn.set(ledger_ref, {"type": "promo", "code": code,
                             "amount": amount, "at": _now()})
        return True

    islendi = _run(transaction)
    logger.info("Promo %s: uid=%s kod=%s +%d",
                "yüklendi" if islendi else "zaten işlenmiş", uid, code, amount)
    return islendi


def ensure_trial_tokens(uid: str) -> None:
    """Deneme jetonu TEMBEL TELAFİSİ (KT2).

    30'luk karşılama jetonu normalde onboarding'in `/account/consent`
    çağrısında yüklenir — ama o çağrı iki katmanda da sessizce
    yutuluyordu ve tek ağ hıçkırığı denemeyi jetonsuz bırakıyordu.
    Cüzdan her okunduğunda: kullanıcı denemede VE defterde karşılama
    kaydı yoksa, kredi tamamlanır (credit_promo zaten defterle
    idempotent — çift yükleme imkânsız). Varlık kontrolü ucuz bir
    okuma; kayıt varsa transaction hiç kurulmaz.
    """
    try:
        if not entitlements.in_trial(uid):
            return
        ref = _wallet_ref(uid)
        if ref is None:
            return
        kayit = (ref.collection("ledger")
                 .document(f"promo-{TRIAL_PROMO_CODE}").get())
        if getattr(kayit, "exists", False):
            return
        if credit_promo(uid, TRIAL_PROMO_CODE, TRIAL_TOKENS):
            logger.info("Deneme jetonu tembel telafiyle yüklendi: %s", uid)
    except Exception as exc:
        logger.warning("Deneme telafisi yapılamadı (%s): %s", uid, exc)


def credit_admin(uid: str, amount: int, reason: str, admin_uid: str) -> bool:
    """Panelden elle kredi (AP-turu) — credit_promo'nun denetimli varyantı.

    Gerekçe ZORUNLU (uç Pydantic'te de zorlar): "neden verildi" sorusunun
    cevabı defterde durur. Bilinçli olarak İDEMPOTENT DEĞİL — her elle
    kredi ayrı bir olaydır; çift tıklama koruması panelde (buton kilidi +
    onay). Firestore yoksa hata fırlatılır: para kaybolmaz, admin hatayı
    görür (credit_pack duruşu).
    """
    if amount <= 0:
        return False
    ref = _wallet_ref(uid)
    if ref is None:
        raise RuntimeError("Firestore erisilemiyor; kredi verilemedi.")

    import uuid

    ledger_ref = ref.collection("ledger").document(f"admin-{uuid.uuid4().hex}")

    from google.cloud import firestore as gcf

    client = firestore_client.get_client()
    transaction = client.transaction()

    @gcf.transactional
    def _run(txn) -> None:
        snapshot = ref.get(transaction=txn)
        data = (snapshot.to_dict() or {}) if snapshot.exists else {}
        txn.set(ref, {**data,
                      "purchased": int(data.get("purchased", 0)) + amount,
                      "updatedAt": _now()})
        txn.set(ledger_ref, {"type": "admin", "amount": amount,
                             "reason": reason, "adminUid": admin_uid,
                             "at": _now()})

    _run(transaction)
    logger.info("Admin kredisi: uid=%s +%d (%s)", uid, amount, admin_uid)
    return True


def _iade_baglantisi_kimligi(transaction_id: str) -> str:
    """İadeyi mağaza işlemine bağlayan defter dokümanının kimliği.

    `/` Firestore'da yol ayırıcıdır; işlem kimliği dışarıdan (mağazadan)
    geliyor ve onu taşısaydı yazım cüzdanın defteri yerine başka bir yola
    düşerdi.
    """
    return "iade-islem-" + str(transaction_id).replace("/", "_")


def debit_refund(uid: str, product_id: str, event_id: str, *,
                 transaction_id: str | None = None) -> bool:
    """Paket iadesini bakiyeden düşer (0'da kelepçe), defterle idempotent.

    ``transaction_id`` verilirse FİİLEN düşülen miktar mağaza işlemine
    bağlanır (``ledger/iade-islem-{işlem}``). Sebebi `reverse_refund`:
    iade geri alındığında yüklenecek olan paket adedi değil bu düşümdür ve
    geri alma olayının kimliği iadeninkinden farklıdır (RevenueCat her
    olaya ayrı kimlik verir), yani iadeyi geri alma olayından bulmanın yolu
    mağaza işlem kimliği. ⚠️ RevenueCat belgesi iade ile geri almanın AYNI
    ``transaction_id``'yi taşıdığını açıkça yazmıyor (alan "mağazanın işlem
    kimliği" diye tanımlı); uyuşmazsa geri alma eşleşmez ve görünür kalır
    (bkz. reverse_refund), sessizce kredi uydurulmaz.
    """
    amount = TOKEN_PACKS.get(product_id)
    if not amount:
        return False
    ref = _wallet_ref(uid)
    if ref is None:
        raise RuntimeError("Firestore erisilemiyor; iade ertelendi.")

    ledger_ref = ref.collection("ledger").document(f"refund-{event_id}")
    baglanti_ref = (ref.collection("ledger").document(
        _iade_baglantisi_kimligi(transaction_id)) if transaction_id else None)

    from google.cloud import firestore as gcf

    client = firestore_client.get_client()
    transaction = client.transaction()

    @gcf.transactional
    def _run(txn) -> None:
        if ledger_ref.get(transaction=txn).exists:
            return
        snapshot = ref.get(transaction=txn)
        data = (snapshot.to_dict() or {}) if snapshot.exists else {}
        # Kelepçe: kullanıcı bakiyeyi harcadıysa eksiye düşürmeyiz; mağaza
        # iade kararını verdi, biz borç defteri tutmayız.
        eski = int(data.get("purchased", 0))
        yeni = max(eski - amount, 0)
        dusulen = max(eski - yeni, 0)
        txn.set(ref, {**data, "purchased": yeni, "updatedAt": _now()})
        txn.set(ledger_ref, {"type": "refund", "productId": product_id,
                             "amount": amount, "debited": dusulen,
                             "transactionId": transaction_id, "at": _now()})
        if baglanti_ref is not None:
            txn.set(baglanti_ref, {"type": "refund_link",
                                   "refundEventId": str(event_id),
                                   "productId": product_id,
                                   "debited": dusulen, "reversed": False,
                                   "at": _now()})

    _run(transaction)
    logger.info("Token paketi iadesi işlendi: uid=%s ürün=%s", uid, product_id)
    return True


#: `reverse_refund`'ın sonuç durumu (``durum``). Eşleşmeyen geri almada
#: elle yapılacak iş durumdan duruma farklı, kimi zaman TERS yönde — kimi
#: "kredi elle gerekebilir", `zaten_geri_alindi` ise "verme, çift olur".
#: Webhook durumları denetim izi adlarına çevirir (`api/billing.
#: _GERI_ALMA_IZI`) ve elle işi farklı iki durum aynı adı TAŞIMAZ. Tek ortak
#: ad `urun_farkli` + `baglanti_yok`: ikisinde de iade bu kimlikle düşülmüş
#: ama bu geri almaya bağlanamamış, elle karar ``iadeDusulen`` ile — iş aynı
#: yönde. (Önceki turda `zaten_geri_alindi` de o ada katılıyordu ve
#: denetim izinin EYLEM ADI çift kredi riskini "elle kredi gerekebilir"
#: hâlinden ayıramıyordu; ayrım yalnız izin ham `durum` parametresindeydi.)
GERI_ALMA_ESLESTI = "eslesti"
GERI_ALMA_ISLEM_KIMLIGI_YOK = "islem_kimligi_yok"
GERI_ALMA_DUSULMUS_IADE_YOK = "dusulmus_iade_yok"
GERI_ALMA_ZATEN_GERI_ALINDI = "zaten_geri_alindi"
GERI_ALMA_URUN_FARKLI = "urun_farkli"
GERI_ALMA_BAGLANTI_YOK = "baglanti_yok"
GERI_ALMA_OLCULEMEDI = "olculemedi"


def reverse_refund(uid: str, product_id: str, event_id: str, *,
                   transaction_id: str | None = None) -> dict[str, Any]:
    """Geri alınan iade (``REFUND_REVERSED``): iadede düşülen krediyi
    geri yükler. Defter kimliği ``reversal-{event_id}`` — satın almanın
    (`credit_pack`: çıplak olay kimliği) ve iadenin (``refund-…``)
    kayıtlarıyla çakışmaz; aynı olayın tekrarı ikinci kez yüklemez.

    Yüklenen, PAKET ADEDİ DEĞİL iadede FİİLEN düşülen miktardır. İade,
    kullanıcı krediyi harcamışken geldiyse kelepçe yüzünden az ya da hiç
    düşülmemişti; mağaza parayı yeniden aldığında adedi yüklemek, kullanıcının
    zaten kullandığı krediyi ona bir kez daha vermek olurdu.

    Eşleşme YALNIZ ``ledger/iade-islem-{işlem}`` bağlantısıyla kurulur.
    Eşleşmeyen her durumda HİÇBİR ŞEY yüklenmez — ama sebep ve elle
    yapılacak iş durumdan duruma farklı, ``durum`` bunu taşır:

    * ``islem_kimligi_yok`` — geri alma olayında işlem kimliği yok. Hangi
      iadenin geri alındığı bu defterde ARANAMAZ; iadenin düşülüp
      düşülmediği ÖLÇÜLEMEDİ — "düşülmedi, kredi zaten kullanıcıda" demek
      de "düşüldü" demek de uydurma olurdu. Neyin geri yükleneceği
      bilinmediği için yüklenmez; elle bakılır.
    * ``dusulmus_iade_yok`` — ölçülen yalnız şu: bu işlem kimliğini taşıyan
      ``refund-*`` kaydı YOK (webhook izi
      ``billing.refund_reversal_no_debit_for_txn``). İadenin hiç
      düşülmediği ölçülmedi. Bir olasılık, iadenin bu kod canlıya çıkmadan
      gelip "beklenmeyen olay" diye atılmasıdır — o zaman kredi zaten
      kullanıcıda ve yüklemek bedava paket olur. Öteki: iade başka bir
      kimlikle (ya da kimliksiz) düşüldü — RevenueCat belgesi iade ile geri
      almanın aynı ``transaction_id``'yi taşıdığını yazmıyor — ve kullanıcı
      parayı yeniden ödediği hâlde kredisiz kaldı; o zaman kredi ELLE
      verilir. Hangisi olduğu buradan bilinemez; ayırmak için kullanıcının
      ``refund-*`` kayıtlarına bakılır.
    * ``zaten_geri_alindi`` — iade bu kimlikle düşülmüş ve bağlantısı
      başka bir geri alma olayıyla ZATEN geri yüklenmiş. Yeniden yüklemek
      çift kredi olur — elle de VERİLMEZ.
    * ``urun_farkli`` / ``baglanti_yok`` — iade bu kimlikle DÜŞÜLMÜŞ ama
      bu geri almaya bağlanamadı: bağlı iade başka bir ürünündü; ya da
      ``refund-*`` kaydı var ama bağlantı dokümanı yok (``debit_refund``
      ikisini aynı transaction'da yazar — bu ancak elle değiştirilmiş
      veride olur). Elle karar ``iadeDusulen`` ile verilir.
    * ``olculemedi`` — bağlantı yok ve ``refund-*`` araması DÜŞTÜ: bu
      kimlikle düşüm olup olmadığı ölçülemedi. Arama yalnız durumu ayırmak
      için yapılır (krediyi ve bakiyeyi değiştirmez); düşmesi webhook'u
      düşürmez, durum bu adla yazılır ve elle bakılır. Bedeli, bilerek
      kabul edilen: eski yolda arama düşünce webhook 500 dönüyordu ve
      RevenueCat olayı YENİDEN deniyordu — geçici bir arızada sonraki
      deneme durumu ölçebilirdi (ama düşen denemede gelir kaydı
      yazılmıyordu). Bu yolda ``reversal-{olay}`` kaydı ``olculemedi`` ile
      yazılır ve webhook 200 döner; aynı olayın herhangi bir tekrarı o
      kaydı okuyup döner. Yani geçici bir arıza da KALICI bir
      ``olculemedi`` bırakır, kendiliğinden düzelmez — elle bakış onu
      ``refund-*`` kayıtlarından ayırır.

    Dönüş: ``{"yeni": bu çağrı mı işledi, "eslesti", "yuklenen": eklenen
    kredi, "durum", "iadeDusulen": bu kimlikle düşülmüş kredi (bilinmiyorsa
    None)}``. Tekrarlanan olayda (``yeni=False``) ilk işlemin kaydından
    okunur.
    """
    ref = _wallet_ref(uid)
    if ref is None:
        # credit_pack duruşu: 500 görüp yeniden denensin, kredi kaybolmasın.
        raise RuntimeError("Firestore erisilemiyor; iade geri alma ertelendi.")

    ledger_ref = ref.collection("ledger").document(f"reversal-{event_id}")
    baglanti_ref = (ref.collection("ledger").document(
        _iade_baglantisi_kimligi(transaction_id)) if transaction_id else None)

    from google.cloud import firestore as gcf

    client = firestore_client.get_client()
    transaction = client.transaction()

    @gcf.transactional
    def _run(txn) -> dict[str, Any]:
        onceki = ledger_ref.get(transaction=txn)
        if onceki.exists:
            kayit = onceki.to_dict() or {}
            return {"yeni": False, "eslesti": bool(kayit.get("matched")),
                    "yuklenen": int(kayit.get("amount", 0) or 0),
                    "durum": kayit.get("durum"), "iadeDusulen": None}
        baglanti = (baglanti_ref.get(transaction=txn)
                    if baglanti_ref is not None else None)
        bag = ((baglanti.to_dict() or {})
               if baglanti is not None and baglanti.exists else None)
        eslesti = (bag is not None and not bag.get("reversed")
                   and bag.get("productId") == product_id)
        yuklenen = max(int(bag.get("debited", 0) or 0), 0) if eslesti else 0
        # Durum OKUMALARI yazımlardan önce: Firestore transaction'ı yazımdan
        # sonra okumaya izin vermez.
        iade_dusulen: int | None = None
        if eslesti:
            durum = GERI_ALMA_ESLESTI
            iade_dusulen = yuklenen
        elif not transaction_id:
            durum = GERI_ALMA_ISLEM_KIMLIGI_YOK
        elif bag is not None:
            # Bağlantı yalnız `debit_refund` bu kimlikle bir iadeyi
            # işlediğinde doğar: varlığı, iadenin bu defterde işlendiğinin
            # kanıtı (düşülen 0 da olabilir — kelepçe).
            durum = (GERI_ALMA_ZATEN_GERI_ALINDI if bag.get("reversed")
                     else GERI_ALMA_URUN_FARKLI)
            iade_dusulen = max(int(bag.get("debited", 0) or 0), 0)
        else:
            # Bağlantı yok; iadenin kendi kaydı bu kimliği taşıyor mu?
            # Bağlantıya güvenip burada durmak, bağlantısı kaybolmuş bir
            # düşümü "hiç düşülmedi" diye yazardı.
            from google.cloud.firestore_v1.base_query import FieldFilter
            try:
                iadeler = [
                    (k.to_dict() or {}) for k in (
                        ref.collection("ledger")
                        .where(filter=FieldFilter("transactionId", "==",
                                                  transaction_id))
                        .stream(transaction=txn))]
            except Exception as exc:
                # Bu arama YALNIZ teşhis: eşleşme zaten yok, kredi
                # yüklenmeyecek; sonuç yalnız `durum`u ayırır. Düşmesi
                # eskiden istisnayı webhook'a taşıyıp 500 döndürüyordu ve
                # gelir kaydı (webhook'ta bu çağrıdan SONRA) o denemede
                # yazılmıyordu; RevenueCat olayı yeniden deniyordu. Kapı
                # yalnız aramanın istisnasını tutar; aynı arıza commit'i
                # de düşürürse webhook yine 500 döner. Commit geçerse kayıt
                # `olculemedi` ile KALICI olur — geçici arıza da; bedel
                # docstring'de.
                logger.warning("İade araması düştü (uid=%s işlem=%s): %s",
                               uid, transaction_id, exc)
                iadeler = None
            # Aynı `transactionId`yi geri alma kayıtları (`reversal-*`) da
            # taşır: eşleşmemiş eski bir geri almayı iade saymak "iade
            # düşülmüş, bağlantısı yok" yazardı.
            if iadeler is not None:
                iadeler = [k for k in iadeler if k.get("type") == "refund"]
            if iadeler is None:
                durum = GERI_ALMA_OLCULEMEDI
            elif iadeler:
                durum = GERI_ALMA_BAGLANTI_YOK
                iade_dusulen = sum(max(int(k.get("debited", 0) or 0), 0)
                                   for k in iadeler)
            else:
                durum = GERI_ALMA_DUSULMUS_IADE_YOK
        if eslesti:
            snapshot = ref.get(transaction=txn)
            data = (snapshot.to_dict() or {}) if snapshot.exists else {}
            txn.set(ref, {**data,
                          "purchased": int(data.get("purchased", 0)) + yuklenen,
                          "updatedAt": _now()})
            # Aynı iade iki ayrı geri alma olayıyla iki kez geri yüklenmesin.
            txn.set(baglanti_ref, {**bag, "reversed": True,
                                   "reversedBy": str(event_id),
                                   "reversedAt": _now()})
        txn.set(ledger_ref, {"type": "refund_reversal",
                             "productId": product_id, "amount": yuklenen,
                             "matched": eslesti, "durum": durum,
                             "transactionId": transaction_id, "at": _now()})
        return {"yeni": True, "eslesti": eslesti, "yuklenen": yuklenen,
                "durum": durum, "iadeDusulen": iade_dusulen}

    sonuc = _run(transaction)
    logger.info("İade geri alma: uid=%s ürün=%s sonuç=%s",
                uid, product_id, sonuc)
    return sonuc


#: Yeni bir ödeme ya da deneme DÖNEMİ başlatan olaylar. Bu olay hesaba
#: geldiyse o dönemi bu hesap başlattı/ödedi; dönemin hakkı ona aittir.
#: "Bu dönemde verdim" ve "bu dönemi bilerek tuttum" işaretleri (K2
#: bayrağı, `hakVerilmeyenDonemSonu`) bu olayları DURDURMAZ — durdursalardı
#: (ölçüldü 2026-12-14) önceki yaşam döngüsünden kalan bayrak, aylar sonra
#: bitişsiz gelen yeniden alımı yutuyor, ödeyen abonenin harcaması parayla
#: aldığı paketten düşüyordu; REST'in önceden okuduğu yenilemenin kendi
#: RENEWAL'ı da hak vermiyordu. Bitişsiz gelenlerin idempotency'si olay
#: kimliğiyle kurulur (`ledger/hak-{event_id}`).
DONEM_BASLATAN_OLAYLAR = frozenset({
    "INITIAL_PURCHASE", "RENEWAL", "TRIAL_STARTED", "TRIAL_CONVERTED"})

#: Süren dönemin ORTASINDA düşen etkinleştirici olaylar. Dönemin hakkını o
#: dönemi başlatan olay zaten verdi; bunlar hak verirse yalnız şu iki
#: yoldan verir ve dönemin dört kararına (K2 bayrağı/künyesi, tarihli ve
#: tarihsiz tutma) takılır:
#:   * tarihli: işaretten İLERİ bir bitiş (dönem uzadı ya da kaçmış bir
#:     yenilemenin dönemi) — K2 hakkının kendi dönemi değilse;
#:   * bitişsiz (K2 yedeği): yalnız işaret CANLI DEĞİLSE. Canlı işaret o
#:     dönemin hakkının tarihli yoldan verildiğini (ya da tutulduğunu)
#:     söyler; eskiden bitişsiz geri açma K2 dalına düşüp harcanmış hakkı
#:     dolduruyordu (musluk-1, ölçüldü 40 → 100).
#: (Düzeltme 2026-12-14: burada "yalnız İLERİ bir bitişle tazeler" yazıyordu;
#: bitişsiz dal hiç anılmıyordu ve tam oradan doluyordu.)
#:
#: Silinmiş hesaba hiçbir şey yazmaz — doğan cüzdan hem silinmiş hesabın
#: verisi olurdu hem devirle o dönemin harcanmış hakkını yeni hesaba
#: yeniden taşırdı (ölçüldü: "sil → iptal/geri aç → başka hesapta geri
#: yükle" her turda +100). Silinmenin işareti `users/{uid}`in YOKLUĞU
#: (`account_service.delete_account` onu siler), cüzdanın yokluğu DEĞİL.
#: (Düzeltme 2026-12-14: önceki tur "cüzdan yoksa hesap silinmiştir" diyordu.
#: Yanlış çıktı (gerileme-1, ölçüldü 100 → 0): ilk alımın cüzdan yazımı
#: düşmüş canlı abone ve cüzdan öncesinden kalma abone de cüzdansız; bitişsiz
#: olay kaydın bitişini silince tembel tazeleme de susuyor, harcamalar 402
#: alıyordu.)
DONEM_ORTASI_OLAYLAR = frozenset({
    "UNCANCELLATION", "PRODUCT_CHANGE", "SUBSCRIPTION_EXTENDED"})


def _hesap_var_mi(uid: str) -> bool:
    """`users/{uid}` duruyor mu? Hesap silme onu siler; okunamazsa False
    (yazmamak güvenli taraf: dönemi başlatan bir sonraki olay hakkı verir,
    silinmiş hesaba doğan cüzdan ise geri alınamaz bir devir musluğudur)."""
    client = firestore_client.get_client()
    if client is None:
        return False
    try:
        return bool(getattr(client.collection("users").document(uid).get(),
                            "exists", False))
    except Exception as exc:
        logger.warning("Hesap varlığı okunamadı (%s): %s", uid, exc)
        return False


def reset_allowance(uid: str, expires_at: dt.datetime | None, *,
                    olay: str, event_id: str | None = None,
                    urun: str | None = None) -> None:
    """Yeni abonelik dönemi: aylık hakkı tazeler (webhook birincil yol,
    ``spend`` içindeki tembel tazeleme yedek).

    İşaret karşılaştırması idempotent kılar: aynı dönemin tekrarlanan
    webhook'u hakkı İKİ KEZ vermez.

    ``expires_at`` None gelebilir: her aktive eden olay son kullanma taşımıyor
    (ölçüldü: UNCANCELLATION ve bazı INITIAL_PURCHASE olayları). O hâlde hak
    YİNE VERİLİR ama dönem İŞARETİ TAŞINMAZ — gerekçesi aşağıda.

    ``olay`` ZORUNLU: RevenueCat olay türü, karar sınıfına göre verilir
    (`DONEM_BASLATAN_OLAYLAR` / `DONEM_ORTASI_OLAYLAR`). Eskiden isteğe
    bağlıydı ve olaysız çağrı bu ayrımdan önceki davranışı alıyordu —
    cüzdanı olmayan hesaba cüzdan doğuruyor, bitişsiz dönem başlatan olayı
    önceki yaşam döngüsünün bayrağına takıyordu (ölçüldü 2026-12-14: olaysız
    bitişsiz çağrı cüzdansız hesaba 100 haklı cüzdan yazdı). Üretimdeki tek
    çağıran (`api/billing.py`) olayı zaten geçiyordu; kapı, ileride olaysız
    ya da sınıfsız bir çağrının o yolu sessizce geri açmasını keser.
    Sınıfsız tür `ValueError` — `try`ın DIŞINDA, yutulmaz: iki kümenin
    birleşimi `_ACTIVATING_EVENTS`e eşit tutuluyor
    (`test_her_etkinlestiren_olay_bir_donem_sinifinda`), yani bu ancak bir
    programlama hatasıdır ve sessiz yanlış karardan gürültülü hata iyidir.

    ``event_id``: bitişsiz dönem başlatan olayın idempotency anahtarı; yoksa
    o olay da bayrağa takılır (tekrar teslimi ayırt edecek başka bir şey
    yok).

    ``urun``: olayın ürün kimliği; yalnız K2 künyesinin dönem tavanı için
    (`_donem_tavani_sn`). Yoksa aylık sayılır.
    """
    if olay not in DONEM_BASLATAN_OLAYLAR | DONEM_ORTASI_OLAYLAR:
        raise ValueError(f"reset_allowance: sınıfsız olay türü {olay!r}")
    ref = _wallet_ref(uid)
    if ref is None:
        return
    donem_basi = olay in DONEM_BASLATAN_OLAYLAR
    try:
        snapshot = ref.get()
        data = (snapshot.to_dict() or {}) if snapshot.exists else {}
        if (not donem_basi and not snapshot.exists
                and not _hesap_var_mi(uid)):
            # Silinmiş hesap: gerekçe `DONEM_ORTASI_OLAYLAR`ta. Cüzdanın
            # yokluğu tek başına silinme DEĞİL — canlı hesap aşağıdaki olağan
            # yoldan cüzdanını kurar.
            logger.info("Dönem ortası olay (%s) silinmiş hesaba yazılmadı "
                        "(uid=%s).", olay, uid)
            return
        # Yalnız VAR olan karar indirilir: hiç taşımamış cüzdana alan
        # eklenmez (`_spend_txn`in aynı kuralı).
        tarihsizi_kaldir = ({_TUTULAN_TARIHSIZ: None}
                            if data.get(_TUTULAN_TARIHSIZ) else {})
        kunyeyi_kaldir = ({_K2_KUNYE: None}
                          if data.get(_K2_KUNYE) is not None else {})
        if expires_at is None:
            # K2 yedeği: son kullanma yoksa bakiye 0 görünmesin diye hak
            # yazılır (iç test bulgusu). AMA İŞARET UYDURULMAZ.
            #
            # Eskiden çağıran taraf "şimdi + 35 gün" uyduruyordu ve bu, gerçek
            # dönem sonundan İLERİ bir işaret bırakıyordu. Sonucu ölçülmedi
            # ama yolu kesin: bir sonraki GERÇEK yenileme (örn. 3 gün sonra,
            # son kullanma = 1 ay sonrası) uydurulan işaretten GERİDE kalırsa
            # aşağıdaki kapı düşmez ve kullanıcı o dönemin hakkını HİÇ ALMAZ.
            # Yani "bir sonraki RENEWAL gerçek tarihi yazar" gerekçesi tam
            # tersini yapıyordu — uydurma işaret o yenilemeyi YUTUYORDU.
            #
            # İdempotency AYRI BİR BAYRAKLA kurulur, tarihle DEĞİL.
            #
            # "Hak tavanın altındaysa doldur" kuralı yetmez: dönemin ortasında
            # 40 jetona inmiş bir kullanıcıya ikinci bir UNCANCELLATION
            # geldiğinde hakkı 100'e geri doldururdu — bedava hak musluğu.
            # İşaret de taşımadığımız için "bu dönemde verdim mi" sorusunu
            # tarihten okuyamıyoruz; o yüzden soruyu doğrudan yazıyoruz.
            # Bayrak, gerçek son kullanma geldiğinde aşağıdaki dalda silinir;
            # dönem BAŞLATAN olay ise ona hiç bakmaz (bkz.
            # `DONEM_BASLATAN_OLAYLAR`).
            hak_defteri = (ref.collection("ledger").document(f"hak-{event_id}")
                           if donem_basi and event_id else None)
            if hak_defteri is not None:
                # Dönem başlatan bitişsiz olay: "bu dönemde verdim mi"
                # sorusu tarihten de bayraktan da okunamaz (bayrak ÖNCEKİ
                # yaşam döngüsünden kalmış olabilir); olayın KENDİSİ dönemi
                # adlandırıyor. Yalnız aynı olayın tekrar teslimi durur.
                if getattr(hak_defteri.get(), "exists", False):
                    return
            else:
                if data.get("allowanceGrantedWithoutExpiry"):
                    return
                if _ts(data.get("allowanceExpiresAt")) > _ts(_now()):
                    # İşaret CANLI: bu dönemin hakkı tarihli yoldan verildi
                    # (ya da tutuldu). K2 bayrağı yalnız bitişsiz verilmiş
                    # dönemde var; bu dönemde yok diye "henüz verilmedi"
                    # demek harcanmış hakkı doldururdu (musluk-1). ÖLÜ
                    # işarette yedek sürer: süren dönemin hakkı hiçbir
                    # tarihli yoldan gelmemiş (gelseydi işaret onun sonu
                    # olurdu) ve bitişsiz olay kaydın bitişini sildiği için
                    # tembel tazeleme de gelmez.
                    logger.info("Son kullanmasız olay hak vermedi: dönemin "
                                "işareti canlı (uid=%s).", uid)
                    return
                if data.get(_TUTULAN_TARIHSIZ):
                    logger.info("Son kullanmasız olay hak vermedi: dönem "
                                "devirde tarihsiz tutulmuştu (uid=%s).", uid)
                    return
                if _ts(data.get(_TUTULAN_DONEM)) > _ts(_now()):
                    # Hakkı BİLEREK verilmemiş dönem hâlâ sürüyor (REST
                    # devri). Tarihsiz dönem ortası olay o dönemin içinde
                    # değil diye kanıtlanamaz; verilseydi "sil → yeni hesap
                    # → geri yükle → iptal/geri aç" her döngüde +100 olurdu
                    # (ölçüldü). Hak bir sonraki dönem başlatan olayla gelir.
                    logger.info("Son kullanmasız olay hak vermedi: dönemin "
                                "hakkı REST devrinde tutulmuştu (uid=%s).",
                                uid)
                    return
            eski_hak = int(data.get("allowance", 0) or 0)
            simdi = _now()
            govde: dict[str, Any] = {
                **data,
                "allowance": max(eski_hak, MONTHLY_TOKEN_ALLOWANCE),
                "allowanceGrantedWithoutExpiry": True,
                # Hangi dönemin hakkı verildi? Bkz. `_K2_KUNYE`.
                _K2_KUNYE: {"an": simdi, "olay": olay,
                            "oncekiIsaret": data.get("allowanceExpiresAt"),
                            "donemSn": _donem_tavani_sn(urun)},
                "updatedAt": simdi}
            if hak_defteri is not None:
                # Bu hesap yeni bir dönem başlattı: tutulan dönemin kararı
                # (tarihli ya da tarihsiz) bitti (bkz. aşağıdaki bitişli
                # ikizi).
                if data.get(_TUTULAN_DONEM) is not None:
                    govde[_TUTULAN_DONEM] = None
                govde.update(tarihsizi_kaldir)
            ref.set(govde)
            if hak_defteri is not None:
                # Cüzdandan SONRA: arada düşerse en kötüsü tekrar teslimde
                # `max` — harcanmamış hakkı değiştirmez. Önce yazılsaydı
                # düşen cüzdan yazımı hakkı kalıcı olarak kaybettirirdi.
                hak_defteri.set({
                    "type": "allowance", "olay": olay,
                    "amount": govde["allowance"] - eski_hak, "at": _now()})
            logger.info("Aylık hak son kullanma OLMADAN verildi: uid=%s", uid)
            return
        if donem_basi and _tutulan_donemde_mi(data, expires_at):
            # REST devri X'i tuttu ve X'in dönem başlatan olayı BU hesaba
            # geldi: X'i bu hesap ödedi. REST yeni dönemi kendi webhook'undan
            # ÖNCE gösterebilir (çıkarım: devir 503'le gecikirken ya da
            # RENEWAL ile TRANSFER aynı anda gelirken); o sırayla gelen
            # RENEWAL(B, X) eskiden aşağıdaki işaret eşitliği kapısında
            # dönüyor, hak bir dönem sonra geliyordu (sahte REST'le ölçüldü,
            # 2026-12-14). A'ya ait bir yenilemenin yeniden teslimi
            # `app_user_id=A` taşır, buraya düşmez (çıkarım: RevenueCat
            # yükünün yeniden denemede değişmediği ölçülmedi). Tekrar teslim
            # idempotent: tutma kalktıktan sonra işaret eşitliği kapısı
            # durdurur.
            isaret = data.get("allowanceExpiresAt")
            ref.set({**data,
                     "allowance": max(int(data.get("allowance", 0) or 0),
                                      MONTHLY_TOKEN_ALLOWANCE),
                     # İşaret yalnız İLERİ: sapma geriye düşerse X kalır.
                     "allowanceExpiresAt": (expires_at
                                            if _ts(expires_at) > _ts(isaret)
                                            else isaret),
                     "allowanceGrantedWithoutExpiry": False,
                     **kunyeyi_kaldir,
                     _TUTULAN_DONEM: None,
                     **tarihsizi_kaldir,
                     "updatedAt": _now()})
            logger.info("Tutulan dönemin başlatan olayı geldi, hak verildi: "
                        "uid=%s olay=%s", uid, olay)
            return
        if _ts(expires_at) <= _ts(data.get("allowanceExpiresAt")):
            return
        if _tutulan_donemde_mi(data, expires_at):
            # Aynı dönemin sapmalı gösterimi (bkz. `_AYNI_DONEM_TOLERANSI_SN`):
            # yeni dönem değil, hakkı tutulan dönem.
            logger.info("Olayın bitişi hakkı tutulan dönemle aynı; hak "
                        "verilmedi (uid=%s).", uid)
            return
        if not donem_basi and data.get(_TUTULAN_TARIHSIZ):
            # Devir dönemi taşıyamadı (bkz. `_TUTULAN_TARIHSIZ`): bu X
            # silinmiş kaynakta harcanmış dönemin sonu olabilir ve
            # olmadığı kanıtlanamaz. Hak o dönemi başlatan olayla gelir.
            logger.info("Dönem ortası olay hak vermedi: dönem devirde "
                        "tarihsiz tutulmuştu (uid=%s olay=%s).", uid, olay)
            return
        if _k2_donemi_mi(data, expires_at, donem_basi=donem_basi):
            # X, hakkı son kullanmasız verilmiş dönemin sonu (musluk-2;
            # dönem başlatan olayda: tohum 119'un gecikmiş RENEWAL'ı). Hak
            # DEĞİŞMEZ; K2 tarihli işarete dönüşür, böylece aynı dönemin
            # sonraki olayı işaret eşitliğinde, X'ten ileri bitiş ise olağan
            # yoldan karar bulur.
            ref.set({**data, "allowanceExpiresAt": expires_at,
                     "allowanceGrantedWithoutExpiry": False,
                     _K2_KUNYE: None, "updatedAt": _now()})
            logger.info("Olayın bitişi son kullanmasız hakkı verilmiş "
                        "dönemin sonu; hak yeniden verilmedi (uid=%s "
                        "olay=%s).", uid, olay)
            return
        tutulani_kaldir = ({_TUTULAN_DONEM: None}
                           if data.get(_TUTULAN_DONEM) is not None else {})
        if donem_basi:
            tutulani_kaldir.update(tarihsizi_kaldir)
        # `max`: webhook'un BİRİNCİL yolu burası ve `_ACTIVATING_EVENTS`
        # yalnız dönem başlarında gelmiyor — SUBSCRIPTION_EXTENDED,
        # UNCANCELLATION ve PRODUCT_CHANGE dönem ORTASINDA düşebiliyor.
        # Düz atama o an elinde 287 hakkı olan kullanıcıyı 100'e indiriyordu
        # (ölçüldü; 300 → 100 geçişi bu yolu görünür yaptı). Hak geri
        # alınmaz: tazeleme yalnız YUKARI çeker (K3).
        ref.set({**data,
                 "allowance": max(int(data.get("allowance", 0) or 0),
                                  MONTHLY_TOKEN_ALLOWANCE),
                 "allowanceExpiresAt": expires_at,
                 # Gerçek son kullanma geldi: "son kullanmasız verdim" bayrağı
                 # artık anlamsız ve DURMASI zararlı olurdu — kalsaydı bir
                 # sonraki son kullanmasız olay sessizce yutulurdu.
                 "allowanceGrantedWithoutExpiry": False,
                 **kunyeyi_kaldir,
                 # Gerçek yeni dönemin hakkı verildi: tutulan dönem kapandı.
                 **tutulani_kaldir,
                 "updatedAt": _now()})
        logger.info("Aylık token hakkı tazelendi: uid=%s", uid)
    except Exception as exc:
        logger.warning("Hak tazelenemedi (%s): %s", uid, exc)


def donem_isaretini_hak_vermeden_kur(client, uid: str,
                                     bitis: dt.datetime) -> bool:
    """REST'ten kurulan abonelikte dönem işaretini GERÇEK bitişe çeker,
    aylık hakkı VERMEZ. Yazım olduysa True.

    ## Neden var (ölçüldü, 2026-12-13)

    TRANSFER yedeği hedefe `{active: True, expiresAt: X}` yazdığı an tembel
    tazeleme (`get_wallet` görünümü ve `_spend_txn`in yazan yolu) "işaret
    X'in gerisinde" görüp hakkı KENDİLİĞİNDEN 100'e çekiyordu — kodda hiçbir
    "ver" satırı olmadan. Üç hâl ölçüldü (cüzdan yok / yalnız 30 deneme
    jetonu / ölü dönemden 60 hak): üçünde de görünen 100. Yedek yalnız
    kaynak kaydı YOKKEN koşar ve en olası sebebi hesap silme (aynı karar
    kopya yolunda kaynakta CÜZDAN yokken de uygulanır — silinmiş hesaba
    mağaza olayının yazdığı kayıt; bkz. `api/billing._handle_transfer`): silme
    `private/*`ı, yani harcanmış hakkın izini ve işareti de götürüyor. O
    hâlde "sil → yeni hesap → geri yükle" döngüsü aynı dönemde her seferinde
    +100 verirdi — bedava hak musluğu. Sahip kararı (2026-12-13): yedek
    ERİŞİMİ açar, aylık hakkı bu hesaba gelen bir sonraki
    dönem başlatan olay verir (`reset_allowance`: X'ten ileri bir bitiş ya
    da X'in kendi başlatan olayı — `DONEM_BASLATAN_OLAYLAR`).

    ## Neden bu kadar dar

    * İşaret yalnız İLERİ çekilir: hedefin işareti zaten X ya da ilerisiyse
      (ör. canlı kaynaktan cüzdan devriyle X gelmişse) hiçbir şey yazılmaz.
    * Tarih UYDURULMAZ: X, RevenueCat'in ölçtüğü dönem sonu.
    * Hak yalnız ÖLÜ dönemden kalmışsa sıfırlanır (işaret geçmişte ve "son
      kullanmasız verildi" bayrağı yok). İşaret X'e taşınınca o eski hak
      yeniden harcanabilir hâle gelirdi; bugün abonelik yokken `_spend_txn`
      onu zaten 0 sayıyor, yani sıfırlamak canlı bir hakkı azaltmak DEĞİL.
      Canlı olabilecek hak (işaret gelecekte, işaret yok, bayrak var)
      olduğu gibi kalır: tazeleme kuralı "yalnız yukarı" ve bu işlev hiçbir
      hakkı yukarı da çekmez.
    * Yazım `merge` ve yalnız değişen alanlarla: `purchased` (kullanıcının
      parası) ve eşzamanlı bir harcamanın düşürdüğü hak EZİLMEZ.

    ## Kararın dönem boyunca tutması: `hakVerilmeyenDonemSonu`

    İşareti X'e çekmek tek başına yetmiyordu (ölçüldü): aynı döneme ait
    sonraki ilk olay kararı deliyordu — son kullanmasız UNCANCELLATION
    `reset_allowance`ın K2 dalında hakkı 100'e çıkardı (cüzdanda K2 bayrağı
    yok), X'ten 1 sn ileri bitişli bir CANCELLATION da tembel tazelemeyi
    tetikledi. X bu yüzden ayrıca YAZILIR ve hak veren her yol ona bakar
    (`_tutulan_donemde_mi`); gerçek bir yeni dönemin hakkı verildiğinde
    alan None'a çekilir.

    Hata YUTULMAZ: çağıran bunu abonelik kaydından ÖNCE çağırır ve
    fırlatırsa webhook 500 görüp yeniden dener. Sıra tersine olsaydı ikisi
    arasındaki bir harcama hakkı tazeleyip X'i yazardı ve bu işlev "işaret
    zaten X" deyip musluğu açık bırakırdı.
    """
    ref = (client.collection("users").document(uid)
           .collection("private").document("wallet"))
    anlik = ref.get()
    veri = (anlik.to_dict() or {}) if anlik.exists else {}
    isaret = veri.get("allowanceExpiresAt")
    if _ts(isaret) >= _ts(bitis):
        if veri.get(_TUTULAN_TARIHSIZ):
            # Dönem artık ölçülü ve işaret onu kapsıyor: tarihsiz tutmanın
            # sorduğu soru cevaplandı. Kalsaydı X'ten ileri bir dönemin
            # tembel tazelemesini de dönem başlatan olaya kadar kapatırdı.
            ref.set({_TUTULAN_TARIHSIZ: None, "updatedAt": _now()},
                    merge=True)
            return True
        return False
    govde: dict[str, Any] = {"allowanceExpiresAt": bitis,
                             _TUTULAN_DONEM: bitis, "updatedAt": _now()}
    if veri.get(_TUTULAN_TARIHSIZ):
        # Tarihsiz tutma yerini ölçülmüş X'e bırakır (bkz. üstteki ikizi).
        govde[_TUTULAN_TARIHSIZ] = None
    if _olu_donem_hakki_var_mi(veri):
        govde["allowance"] = 0
    ref.set(govde, merge=True)
    logger.info("Dönem işareti hak verilmeden kuruldu (REST devri): uid=%s "
                "ölü dönem hakkı sıfırlandı=%s", uid, "allowance" in govde)
    return True


def _olu_donem_hakki_var_mi(veri: dict[str, Any]) -> bool:
    """Cüzdandaki hak SÖNMÜŞ bir dönemden mi kalmış (işaret geçmişte, K2
    bayrağı yok) ve sıfırdan farklı mı? Devir tutması aboneliği yeniden
    açtığında bu hak harcanabilir hâle gelirdi; bugün abonelik yokken
    `_spend_txn` onu zaten 0 sayıyor, yani sıfırlamak canlı bir hakkı
    azaltmak DEĞİL. İşaretsiz ya da K2'li hak canlı olabilir: dokunulmaz."""
    isaret = veri.get("allowanceExpiresAt")
    return (isaret is not None and _ts(isaret) <= _ts(_now())
            and not veri.get("allowanceGrantedWithoutExpiry")
            and int(veri.get("allowance", 0) or 0) != 0)


def donemi_bilinmeden_hakki_tut(client, uid: str) -> bool:
    """Devir hedefe dönemi (X) taşıyamadığında dönem ortası hak yollarını
    kapatır; aylık hakkı VERMEZ, tarih UYDURMAZ. Yazım olduysa True.

    Gerekçe `_TUTULAN_TARIHSIZ`ta (musluk-3). Karar
    `donem_isaretini_hak_vermeden_kur`unkiyle aynı (sahip kararı
    2026-12-13: devir erişimi açar, hak bu hesaba gelen bir sonraki dönem
    başlatan olayla gelir); yalnız X bilinmiyor.

    * Hedefin işareti CANLIYSA yazılmaz: hedefin süren dönemi biliniyor
      ve hakkı verildi ya da tutuldu; tarihsiz tutma ona bir şey eklemez,
      yalnız hedefin kendi tembel yolunu kapatırdı.
    * Ölü dönemden kalan hak sıfırlanır (`_olu_donem_hakki_var_mi`): devir
      aboneliği yeniden açınca o eski hak harcanabilir hâle gelirdi.
    * Yazım `merge`: `purchased` (kullanıcının parası) EZİLMEZ.
    * Hata YUTULMAZ: çağıran fırlatırsa webhook 5xx döner ve RevenueCat
      yeniden dener; yutulsaydı musluk sessizce açık kalırdı.
    """
    ref = (client.collection("users").document(uid)
           .collection("private").document("wallet"))
    anlik = ref.get()
    veri = (anlik.to_dict() or {}) if getattr(anlik, "exists", False) else {}
    if _ts(veri.get("allowanceExpiresAt")) > _ts(_now()):
        return False
    if veri.get(_TUTULAN_TARIHSIZ):
        return False
    govde: dict[str, Any] = {_TUTULAN_TARIHSIZ: True, "updatedAt": _now()}
    if _olu_donem_hakki_var_mi(veri):
        govde["allowance"] = 0
    ref.set(govde, merge=True)
    logger.info("Dönem bilinmeden hak tutuldu (devir): uid=%s ölü dönem "
                "hakkı sıfırlandı=%s", uid, "allowance" in govde)
    return True


#: Devirde taşınan alanlar. Tüm dokümanı körlemesine kopyalamak yasak:
#: kaynakta cüzdan dışı bir şey varsa (bozuk yazım, ileride eklenen alan)
#: hedefte ne olduğu belirsiz bir doküman doğar.
_WALLET_FIELDS = ("allowance", "allowanceExpiresAt", "purchased")

#: Dönemin HAK KARARINI taşıyan işaretler. Hakla birlikte ve YALNIZ onun
#: dönemi kazandığında taşınırlar (bkz. `_devir_govdesi`). Taşınmasalardı
#: (ölçüldü 2026-12-14): REST devriyle hakkı tutulmuş B'den C'ye kopya
#: devri işareti ve hakkı (0) taşıyor, tutmayı BIRAKIYORDU; C'de bitişsiz
#: UNCANCELLATION `reset_allowance`ta, 1 sn sapmalı CANCELLATION tembel
#: tazelemede aynı dönemin hakkını (100) yeniden veriyordu — "sil → geri
#: yükle → başka hesaba devret" her halkada +100. K2 bayrağı aynı sınıftan:
#: B'de "bu dönemde son kullanmasız verdim" diyen bayrak C'ye geçmezse C'nin
#: ilk bitişsiz dönem ortası olayı harcanmış hakkı geri doldurur. K2
#: künyesi bayrakla birlikte gider: künyesiz bayrak "hangi dönem" sorusunu
#: cevaplayamaz (`_k2_donemi_mi`).
_DONEM_KARARI: tuple[str, ...] = (_TUTULAN_DONEM,
                                  "allowanceGrantedWithoutExpiry",
                                  _K2_KUNYE)

#: Kaynak cüzdanın "bu devir olayı beni zaten boşalttı" defteri (son
#: `_DEVIR_CIKIS_SAKLANAN` olay kimliği). Tekrar koruması yalnız HEDEF
#: defterindeydi (`ledger/transfer-{id}`): REST'in 503'ünden sonra aynı
#: olay yeniden geldiğinde hedef atlanıyor ama okunan kaynak YİNE
#: sıfırlanıyordu — iki deneme arasında kaynağa düşen paket (gecikmiş
#: NON_RENEWING_PURCHASE) hiçbir hedefe gitmeden siliniyordu (musluk-6,
#: ölçüldü 150 → 50). Alan, sıfırlamayla AYNI yazımda konur: biri olup
#: öteki olmayamaz.
_DEVIR_CIKISLARI = "devirCikisOlaylari"
_DEVIR_CIKIS_SAKLANAN = 10


def _devir_govdesi(anlik, kaynak: dict[str, Any]) -> dict[str, Any]:
    """Devirde hedefe yazılacak gövde: satın alınan bakiye TOPLANIR.

    Eski hâli ``{**kayit}`` + ``merge=True`` idi ve merge ALAN düzeyinde
    birleştirir: hedefte 300 kredi varken kaynaktan 100 gelince hedef 100'e
    DÜŞÜYORDU — yok olan 300 kredi parayla alınmıştı.

    ``allowance`` PARA DEĞİL, aylık haktır ve devretmez; iki dönemden İLERİ
    tarihli olanı geçerli sayılır (dönem sonunda yanacak olanı toplamak
    uydurma bakiye üretirdi). Bu kural devri aynı zamanda tekrara dayanıklı
    kılar: olay kimliği GEÇİLMEYEN çağrıda defter koruması yoktur, ama
    kaynak ilk geçişte sıfırlandığı için toplama 0 ekler ve dönem işareti
    eşitlendiği için hak ikinci kez yazılmaz. (Kimlikli çağrının iki uçlu
    defteri `transfer_wallet`ta; burada "olay kimliğiyle koruma YOKTUR"
    yazıyordu, hedef defteri eklendiğinden beri bayattı.)

    Kaynağın dönemi kazandığında o dönemin hak kararı (`_DONEM_KARARI`)
    da gelir. Hedefin KENDİ işaretleri ise kaynakta karşılığı olmasa da
    İNDİRİLMEZ: indirmek bir hak yolu açar, tutmak açmaz. Ölçüldü
    (2026-12-14): hedefin bitişsiz verilmiş canlı hakkı (K2, 40) işareti
    geçmişte kalmış bir kaynak cüzdanına yeniliyor (40 → 0 — ayrı, önceden
    var olan kusur, bkz. aşağıdaki "bilinen kusur"); bayrak da indirilseydi ilk
    bitişsiz geri açma aynı dönemde 0 → 100 yapıyordu. İki işaret yalnız
    dönem ORTASI bitişsiz olayı ve kendi dönemiyle (± tolerans) eşleşen
    bitişi durdurur; dönemin hakkını getiren yollar — olay kimlikli dönem
    başlatan olay, işaretten ileri bitiş — onlara takılmaz
    (`reset_allowance`), yani kalan bir işaret ödenmiş dönemi yutmaz.

    Bilinen daraltma: kaynakta ``allowance`` var ama ``allowanceExpiresAt``
    YOKSA hak artık taşınmaz (``_ts(None)`` iki tarafta da 0). Eski
    körlemesine merge taşıyordu; dar bir eski-veri hâli, bilinçli kabul.

    Bilinen kusur (ölçüldü 2026-12-14, bu turda ONARILMADI): "ileri işaret
    kazanır" kuralı işaretin CANLI olup olmadığına bakmıyor. Hedefin hakkı
    bitişsiz verilmişse (K2, işaret yok ya da eski) işareti geçmişte kalmış
    bir kaynak bile "ileri" sayılır ve hedefin canlı hakkını kaynağın ölü
    hakkıyla ezer (40 → 0). Kural "hak yalnız YUKARI çekilir"le çelişiyor;
    hangi dönemin canlı olduğu K2 hâlinde işaretten okunamadığı için onarım
    ayrı bir karar.
    """
    mevcut = (anlik.to_dict() or {}) if getattr(anlik, "exists", False) else {}
    govde: dict[str, Any] = {
        "purchased": (int(mevcut.get("purchased", 0) or 0)
                      + int(kaynak.get("purchased", 0) or 0)),
        "updatedAt": _now(),
    }
    if _ts(kaynak.get("allowanceExpiresAt")) > _ts(
            mevcut.get("allowanceExpiresAt")):
        govde["allowance"] = int(kaynak.get("allowance", 0) or 0)
        govde["allowanceExpiresAt"] = kaynak.get("allowanceExpiresAt")
        for alan in _DONEM_KARARI:
            if kaynak.get(alan):
                govde[alan] = kaynak[alan]
    if kaynak.get(_TUTULAN_TARIHSIZ):
        # Tarihsiz tutma bir işarete bağlı DEĞİL, yani "dönemi kazanan
        # kaynak" kuralıyla taşınamaz; herhangi bir kaynakta varsa hedefe
        # geçer. Geçmeseydi "sil → REST'siz geri yükle → paketli hesaptan
        # başka hesaba devret" halkasında C'nin ilk iptali harcanmış dönemi
        # yeniden veriyordu (kopya yolu kaynakta cüzdan gördüğü için tutmayı
        # kendisi kurmaz). Tutma eklemek bir hak yolu açmaz, kapatır.
        govde[_TUTULAN_TARIHSIZ] = True
    return govde


def transfer_wallet(client, sources: list[str], targets: list[str],
                    *, event_id: str | None = None) -> bool:
    """TRANSFER olayında cüzdanı da taşır — satın alınmış bakiye kullanıcının
    parasıdır, kimlik değişiminde kaybolamaz.

    Döner: kaynaklardan en az birinde cüzdan bulunduysa True. Çağıran
    (`api/billing._handle_transfer`) bunu kopya yolunda kullanır: hiçbir
    kaynakta cüzdan yoksa dönem bilgisi devirle GELMEZ ve kopyalanan aktif
    kayıt hedefin işaretsiz cüzdanında tembel tazelemeyi tetikler — silinmiş
    hesaba yazılmış kayıttan kopyada bu, aynı dönemin hakkını yeniden
    vermek demekti (ölçüldü 2026-12-14).

    Yalnızca [_WALLET_FIELDS], dönemi kazanan kaynağın hak kararı
    ([_DONEM_KARARI]) ve herhangi bir kaynaktaki tarihsiz tutma
    ([_TUTULAN_TARIHSIZ]) taşınır; kaynakların HİÇBİRİNDE [_WALLET_FIELDS]
    alanlarından biri yoksa hedefe HİÇ yazılmaz: cüzdanı olmayan bir
    kimlikten devir, hedefin mevcut cüzdanını sıfırlamamalı.

    Hedefe yazım OKU-TOPLA-YAZ'dır ([_devir_govdesi]): ``purchased``
    toplanır, ``allowance``ta ileri tarihli dönem kazanır ve o dönemin
    hak kararı da hedefe geçer.

    Transaction KULLANILMIYOR ve gerekçe "tek yazan webhook işleyicisi"
    DEĞİL — o ifade yanlıştı: bu dokümana sıradan API istekleri de yazıyor
    ([_spend_txn] her harcamada ``purchased``ı düşürüyor, [credit_pack] ve
    [refund_spend] de yazıyor). Gerçek gerekçe: oku-topla-yaz'ın açtığı yarış
    penceresine düşmek için hedefin, kimliğin devredildiği milisaniyelerde
    ikinci bir cihazda harcama yapması gerekir; TRANSFER nadir bir olay ve bu
    kesişim bilinçli kabul edildi. Kapatılacaksa `client.transaction()` ile
    ayrı bir iş.

    Çok HEDEFLİ TRANSFER'de her hedef kaynakların TAM toplamını alır, yani
    kredi hedef sayısı kadar çoğalır (eski kod da böyleydi; artık hedefin
    mevcut bakiyesinin ÜSTÜNE eklendiği için adı konuyor). Pratikte RevenueCat
    tek hedef gönderiyor.

    Çağıran taraf bu fonksiyonu abonelik kaydının VARLIĞINDAN bağımsız
    çağırmak zorundadır (bkz. api/billing.py `_handle_transfer`) — paket almak
    için abonelik şart değil, yani abonelik kaydı olmayan bir kimliğin de
    bakiyesi olabilir.

    SIRA: önce HEDEFLER yazılır, kaynaklar EN SONDA sıfırlanır — ve hedef
    yazımındaki hata YUTULMAZ, fırlatılır.

    ⚠️ Tersi ölçüldü ve kalıcı kredi kaybı üretiyordu. Eski sırada kaynaklar
    ÖNCE sıfırlanıyor, hedefe yazım ``except Exception: logger.warning`` ile
    yutuluyor, webhook 200 dönüyor ve RevenueCat bir daha DENEMİYORDU. Geçici
    bir Firestore hatasında: 1. geçişte kaynaklar 0'landı ve hedef yazılamadı;
    Firestore düzelince tekrar gelen olay hedefe 350 değil **0** yazdı —
    350 kredi kalıcı olarak yok. [credit_pack] tam bu yüzden fırlatıyor ve
    gerekçesi orada yazılı: "orada kaybedilen tek istek, burada kullanıcının
    parası." Devir de kullanıcının parasıdır.

    TEKRAR KORUMASI artık kaynağın sıfır olmasına DEĞİL DEFTERE bağlı:
    ``event_id`` verildiğinde hedefin ``ledger/transfer-{event_id}`` işareti
    aranır ve varsa o hedef atlanır. Sıra tersine döndüğü için "kaynak zaten
    sıfır, tekrar 0 ekler" güvencesi ortadan kalkıyordu; defter onun yerini
    alıyor. ``event_id`` YOKSA (eski çağıran) koruma da yok — o hâlde tekrar
    çift kredi verebilir, bu yüzden çağıran olay kimliğini GEÇMELİ.

    Koruma İKİ uçlu: hedef defteri hedefi, kaynağın ``devirCikisOlaylari``
    alanı kaynağı korur. Yalnız hedef korunduğunda (ölçüldü 2026-12-14)
    503 sonrası yeniden denemede kaynak YİNE sıfırlanıyor, iki deneme
    arasında kaynağa yüklenen kredi hiçbir hedefe gitmeden siliniyordu.
    Kaynak işareti sıfırlamayla aynı yazımda konduğu için "sıfırlandı ama
    işaretlenmedi" hâli yok; sıfırlama düşerse işaret de yoktur ve tekrar
    kaynağı yeniden okur (hedef defterden atlanır, kaynak bu kez boşalır).

    Bilinen sınır (AP-turu): ledger alt koleksiyonu TAŞINMAZ — kredi
    geçmişi eski uid'de kalır, hedefte idempotency işaretleri sıfırlanır.
    Devir nadir bir olaydır; defter birleştirme ayrı bir iş.
    """
    def _ref(uid: str):
        return (client.collection("users").document(uid)
                .collection("private").document("wallet"))

    # BÜTÜN kaynaklar TOPLANIR. Eski hâli "ilk var olan kaynak kazanır"dı
    # (``if snapshot.exists and kayit is None``) ama döngü HER kaynağı
    # sıfırlıyordu: ikinci kaynağın bakiyesi hiçbir yere gitmeden yok
    # oluyordu. Ölçüldü: a=100, b=250, hedef=0 → hedef 100, 250 kredi
    # buharlaştı. Sıcak yol, çünkü RevenueCat'in ``transferred_from`` alanı
    # LİSTEDİR (anonim kimlik + eski uid birlikte gelebilir).
    toplam = 0
    hak: dict[str, Any] = {}
    cuzdan_bulundu = False
    # Sıfırlanacaklar = OKUNUP toplama giren kaynaklar. Eskiden 2. adım
    # `sources`un TAMAMINI sıfırlıyordu ve iki ayrı kusur doğuyordu
    # (ölçüldü): (1) var olmayan kaynağa `set(merge=True)` yazmak onu
    # YARATIYORDU — `[anonim (cüzdanlı), silinmis]` devrinde silinmiş
    # hesaba `users/silinmis/private/wallet` zombisi; (2) okunamayan
    # kaynağın parası toplamaya girmediği hâlde sıfırlanıyor, yani
    # devredilmeden SİLİNİYORDU.
    okunanlar: list[str] = []
    onceki_cikislar: dict[str, list[Any]] = {}
    tarihsiz_tut = False
    for kaynak in sources:
        try:
            snapshot = _ref(kaynak).get()
            if not snapshot.exists:
                continue
            ham = snapshot.to_dict() or {}
            cikislar = list(ham.get(_DEVIR_CIKISLARI) or [])
            if event_id and event_id in cikislar:
                # Bu olay bu kaynağı zaten boşalttı (bkz. `_DEVIR_CIKISLARI`):
                # şimdiki bakiye bu devrin parçası değil, dokunulmaz. Cüzdan
                # ilk geçişte VARDI — çağıranın kopya kararı
                # (`kaynakta_cuzdan_var`) iki geçişte aynı kalsın.
                cuzdan_bulundu = True
                continue
            if any(k in ham for k in _WALLET_FIELDS):
                cuzdan_bulundu = True
            tarihsiz_tut = tarihsiz_tut or bool(ham.get(_TUTULAN_TARIHSIZ))
            onceki_cikislar[kaynak] = cikislar
            toplam += int(ham.get("purchased", 0) or 0)
            if _ts(ham.get("allowanceExpiresAt")) > _ts(
                    hak.get("allowanceExpiresAt")):
                # Dönemi kazanan kaynağın hak KARARI da onunla gelir (bkz.
                # `_DONEM_KARARI`); başka kaynağın işaretiyle karışmaz.
                hak = {"allowance": int(ham.get("allowance", 0) or 0),
                       "allowanceExpiresAt": ham.get("allowanceExpiresAt"),
                       **{alan: ham.get(alan) for alan in _DONEM_KARARI}}
            okunanlar.append(kaynak)
        except Exception as exc:
            # Okunamayan kaynak ATLANIR: bir kaynağın erişilemez olması
            # diğerlerinin parasını rehin almamalı.
            logger.warning("Cüzdan devri (kaynak %s) okunamadı: %s",
                           kaynak, exc)

    if not cuzdan_bulundu:
        return False
    kayit = {**hak, "purchased": toplam,
             **({_TUTULAN_TARIHSIZ: True} if tarihsiz_tut else {})}

    # 1) HEDEFLER. Buradaki hata YUTULMAZ — fırlatırsa webhook 500 görür ve
    #    RevenueCat yeniden dener. Kaynaklar henüz sıfırlanmadığı için o
    #    tekrar parayı bulur.
    for hedef in targets:
        hedef_ref = _ref(hedef)
        defter = (hedef_ref.collection("ledger")
                  .document(f"transfer-{event_id}") if event_id else None)
        if defter is not None and getattr(defter.get(), "exists", False):
            # Bu olay bu hedefe zaten işlendi: tekrar çift kredi vermez.
            continue
        # OKU-TOPLA-YAZ: `merge=True` ALAN düzeyinde birleştirdiği için düz
        # yazım hedefin bakiyesini EZİYORDU (bkz. _devir_govdesi). Hedef
        # okuması döngünün İÇİNDE: her hedef kendi bakiyesiyle toplanır.
        hedef_ref.set(_devir_govdesi(hedef_ref.get(), kayit), merge=True)
        if defter is not None:
            defter.set({"type": "transfer", "from": list(sources),
                        "amount": int(kayit.get("purchased", 0) or 0),
                        "at": _now()})

    # 2) KAYNAKLAR en sonda. Buraya gelindiyse para hedefte. Yalnız
    #    okunanlar: bkz. `okunanlar`ın gerekçesi.
    for kaynak in okunanlar:
        govde: dict[str, Any] = {"allowance": 0, "purchased": 0,
                                 "updatedAt": _now()}
        if event_id:
            govde[_DEVIR_CIKISLARI] = (
                onceki_cikislar.get(kaynak, []) + [event_id]
            )[-_DEVIR_CIKIS_SAKLANAN:]
        try:
            _ref(kaynak).set(govde, merge=True)
        except Exception as exc:
            # Sıfırlama düşerse para hedefte DURUYOR; en kötüsü kaynakta da
            # görünmeye devam etmesi. Defter işareti tekrarı zaten kesiyor.
            logger.warning("Cüzdan devri (kaynak %s) sıfırlanamadı: %s",
                           kaynak, exc)
    return True
