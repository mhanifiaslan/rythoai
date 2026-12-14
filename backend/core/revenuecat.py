"""RevenueCat REST okuyucusu: bir kimliğin GÜNCEL Plus yetkisi (TRANSFER yedeği).

## Neden var

TRANSFER olayı ürün ve bitiş TAŞIMAZ (belgedeki örnek olayın bütün
anahtarları: app_id, event_timestamp_ms, id, store, transferred_from,
transferred_to, type, environment). Webhook bu yüzden kaydı kaynak kimliğin
dokümanından kopyalıyor. Kaynak doküman yoksa hedefe hiçbir şey
yazılmıyordu ve bu üretimde ölçüldü (2026-12-13): A hesabı silindi,
`private/subscription` silmeyle gitti; kullanıcı eski B hesabına girip
satın al'a bastı, App Store ikinci abonelik satmadı, RevenueCat mevcut
aboneliği B'ye devretti. İstemci (SDK) yetkiyi aktif gördüğü için "alındı"
dedi, sunucu ücretli alanları kilitli tuttu. O anda "hangi ürün, ne zamana
kadar" sorusunun tek ölçülmüş cevabı RevenueCat'in kendisi.

## Neden v2 ve bu uç

`GET /v2/projects/{proje}/customers/{kimlik}/subscriptions`:

* GET müşteri YARATMAZ. v1 `GET /subscribers` belgede "Get or Create";
  silinmiş ya da var olmayan bir uid için RevenueCat'te müşteri doğururdu.
  Bu yedek tam da hesap silme sonrasında koştuğu için o yan etki burada en
  olası yerde olurdu.
* Anahtar en dar izinle açılabiliyor (`customer_information:subscriptions:
  read`). v1 gizli anahtarı için daraltma belgelenmemiş ve kimlik doğrulama
  belgesine göre müşteri silebiliyor, yetki verebiliyor.
* Erişimi `gives_access` doğrudan söylüyor (belge erişimin `status`tan
  çıkarılmamasını yazıyor). `environment` süzgeci VERİLMİYOR: TestFlight
  aboneliği sandbox'tır ve webhook yolu da sandbox olayını kabul ediyor.

## Sözleşme

Tek işlev, üç sonuç: `aktif` (yazılabilir, her alanı ölçülmüş), `yok`
(RevenueCat Plus erişimi vermiyor), `okunamadi` (bilinmiyor; `gecici` ise
çağıran webhook 503 dönüp RevenueCat'in kendi yeniden denemesini kullanır).

Anahtar ya da proje kimliği yoksa ağa ÇIKILMAZ. Anahtar yalnız
`Authorization` başlığında gider: adreste, logda, istisna metninde, sonuçta
yer almaz — hata yalnız sınıf adı ve HTTP koduyla anılır. Yanıt gövdesi
loglanmaz ve saklanmaz (gizli anahtarla gelen yanıt müşteri özniteliklerini
taşıyabilir).
"""
from __future__ import annotations

import datetime as dt
import logging
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

from core import config

logger = logging.getLogger(__name__)

#: İstemcinin `kPlusEntitlement` varsayılanıyla AYNI değer
#: (apps/mobile/lib/core/subscription.dart). İstemci satın almayı bu yetkiye
#: bakarak "alındı" diyor; sunucu başka bir şeye bakarsa ikisi yine ayrışır
#: ve bu, onarılan olayın ta kendisi olurdu. v2 nesnesinde `id` RevenueCat'in
#: iç kimliği (`entl…`); paneldeki kimliğin karşılığı olarak `lookup_key`
#: okunuyor. Bu eşitlik belgede açıkça YAZMIYOR — ilk canlı çağrıda
#: doğrulanacak. Eşleşmezse sonuç `yok/plus-yetkisi-yok` olur (erişim
#: açılmaz, bugünkü hâl) ve görülen anahtarlar WARNING satırına yazılır.
PLUS_YETKI_KIMLIGI = "RhytoAI Pro"

_TABAN = "https://api.revenuecat.com"

#: Kabul edilen mağazalar. Webhook'un abonelik yolu yalnız mağaza
#: olaylarıyla yazıyor; promosyon/Stripe/Amazon yetkisi bu üründe satılmıyor
#: ve yedek yolun onları "abonelik" diye yazması, kimsenin ölçmediği bir
#: erişim kaynağı açmak olurdu.
_KABUL_MAGAZALAR = frozenset({"app_store", "play_store"})

#: Ödeme sorunu durumları. Webhook yolu BILLING_ISSUE'da `willRenew=False`
#: yazıyor; aynı gerçek REST'ten okununca aynı söz yazılmalı. SAVUNMA:
#: belgeye göre ek süredeki aboneliğin dönem sonu GEÇMİŞTE, yani o hâl
#: `_sec`te "erisim-var-bitis-gecmis" olarak düşer ve buraya ulaşmaz. Dal,
#: ödeme sorunlu bir aboneliğin ileri bir bitişle gelmesi hâlinde (ölçülmedi)
#: "yenilenecek" sözünü yazmamak için duruyor.
_ODEME_SORUNU = frozenset({"in_grace_period", "in_billing_retry"})

#: Yenileme durumu -> `willRenew`. Listede olmayan değerler
#: (`will_pause`, `requires_price_increase_consent`, ileride eklenecekler)
#: BİLİNMİYOR sayılır ve kayda hiç yazılmaz — webhook'un iade dalındaki
#: "bilinmeyeni yazma" emsali. `has_already_renewed` ve
#: `will_change_product` yenileme sürüyor demek; `will_not_renew` belgeye
#: göre "dönem sonunda bitecek".
_YENILEME = {
    "will_renew": True,
    "has_already_renewed": True,
    "will_change_product": True,
    "will_not_renew": False,
}

#: Webhook 60 sn içinde 200 görmezse RevenueCat bağlantıyı keser ve olayı
#: başarısız sayar. Zaman aşımı bu yüzden KISA ve sabit; uzun bir bekleme
#: 503 bile dönemeden kesilir ve hata izi hiç yazılmaz.
_ZAMAN_ASIMI = httpx.Timeout(connect=3.0, read=5.0, write=3.0, pool=3.0)

#: Tek isteğin olağan üst süresi (bağlan + yaz + oku). Yeni istek ancak bu
#: kadar süre kalmışsa başlatılır. Kesin tavan DEĞİL: httpx'in okuma zaman
#: aşımı parça başına işliyor, damla damla gelen bir yanıt bunu aşabilir —
#: bütçe ile 60 sn duvarı arasındaki pay (en az bir istek süresi) bunun için.
ISTEK_TAVANI_SN = _ZAMAN_ASIMI.connect + _ZAMAN_ASIMI.write + _ZAMAN_ASIMI.read

#: Bir TRANSFER işleminin REST'e ayırdığı TOPLAM süre (bütün hedefler,
#: bütün sayfalar, 429 beklemesi dahil). 60 sn duvarının altında kalan pay
#: Firestore yazımlarına ve yanıta bırakılıyor.
WEBHOOK_REST_BUTCESI_SN = 40.0

#: Sayfa tavanı. Bir müşterinin 100'den fazla aboneliği pratikte yok; tavan
#: yalnız bozuk bir `next_page` döngüsünü kesmek için. Tavana çarpılırsa
#: sonuç "yok" DEĞİL `okunamadi` olur: okunmamış sayfada aktif abonelik
#: olabilirdi.
_SAYFA_TAVANI = 3

#: 429'da istek içinde YALNIZ BİR yeniden deneme ve en çok bu kadar bekleme.
#: Daha uzun `Retry-After` webhook bütçesini yer; o hâlde 503 dönülür ve
#: RevenueCat'in dakikalar sonraki kendi denemesi kullanılır.
_429_BEKLEME_TAVANI_SN = 2.0

#: Ağ hataları İÇE AKTARMA ANINDA bağlanır: conftest pini modülün `httpx`
#: niteliğini sahte bir nesneyle değiştiriyor ve `except httpx.X` o sahtede
#: nitelik arayıp asıl hatanın yerine AttributeError fırlatırdı.
_GECICI_AG_HATALARI: tuple[type[BaseException], ...] = (httpx.TransportError,)

#: İsteği HİÇ kuramayan hatalar. İkisi de `TransportError` alt sınıfı, yani
#: ayrı yakalanmasalar "geçici ağ hatası" sayılırdı: her TRANSFER 503 döner,
#: RevenueCat ~80 dk yeniden dener, olay kaybolur ve panelde "geçici" yazan
#: bir iz kalırdı — kalıcı bir yapılandırma hatası yanlış adla sunulurdu.
#: Ölçüldü (gerçek httpx, yerel sunucu): anahtarın ortasındaki satır sonu
#: h11'de `LocalProtocolError` veriyor.
_KALICI_AG_HATALARI: tuple[type[BaseException], ...] = (
    httpx.LocalProtocolError, httpx.UnsupportedProtocol)

#: Abonelik kimliği belli olduğu hâlde hedefe YAZILAMAYAN ve RevenueCat'in
#: kendi görüşünün (istemcinin "alındı" demesinin) erişim VEREBİLECEĞİ
#: hâller. Çağıran bunlarda sessiz kalmaz (WARNING + panel izi): olayın
#: kendisi tam bu sınıftı — sunucu kilitli tutarken INFO satırı kimseye
#: görünmedi. Ötekiler ("suresi-gecmis", "erisim-vermiyor") RevenueCat'in
#: de erişim VERMEDİĞİ tutarlı hâllerdir.
CELISKILI_NEDENLER = frozenset({
    "plus-yetkisi-yok",          # boş liste ya da lookup_key uyuşmuyor
    "musteri-yok",               # 404: yanlış proje kimliği ya da gecikme
    "erisim-var-bitis-gecmis",   # ek süre: erişim var, bitişi bilinmiyor
    "bitis-tarihi-yok",          # erişim var, bitiş hiç yok
    "magaza-kabul-edilmez",      # promosyon/başka mağaza erişimi
})

#: Testlerin saati ve uykuyu değiştirebildiği dikişler.
_saat = time.monotonic
_uyu = time.sleep


@dataclass(frozen=True)
class PlusYetkisi:
    """REST'in bir kimlik için söylediği. `durum`: aktif | yok | okunamadi.

    `aktif` iken `bitis` HER ZAMAN dolu ve gelecekte: bitişi olmayan bir
    yetki aktif sayılmaz (tarih uydurulmaz, süresiz erişim yazılmaz).
    `yenilenecek` None ise bilinmiyor demek ve kayda yazılmamalı.
    """

    durum: str
    neden: str | None = None
    gecici: bool = False
    urun: str | None = None
    bitis: dt.datetime | None = None
    magaza: str | None = None
    yenilenecek: bool | None = None
    deneme: bool = False
    sandbox: bool | None = None


def _anahtar() -> str:
    # Secret Manager'a dosyadan yüklenen değer sondaki satır sonunu
    # taşıyabilir; başlığa öyle girerse httpx isteği hiç kurmaz.
    return (config.REVENUECAT_API_KEY or "").strip()


def _proje() -> str:
    return (config.REVENUECAT_PROJECT_ID or "").strip()


def yapilandirildi() -> bool:
    """Anahtar VE proje kimliği tanımlı mı? Değilse REST yedeği kapalı.

    Biçim burada SORULMAZ: tanımlı ama bozuk bir anahtar "yedek kapalı"
    sessizliğine değil, `guncel_plus_yetkisi`nin kalıcı hata dalına
    (panel izi) düşmeli."""
    return bool(_anahtar() and _proje())


def _bicim_gecerli(deger: str) -> bool:
    """Başlığa/yola girecek değer yazdırılabilir ASCII ve boşluksuz mu?

    Sırrı Windows PowerShell 5.1'de `>`/`Out-File` ile dosyaya yazmak
    varsayılan olarak UTF-16 + BOM üretir; değer NUL ve BOM baytlarıyla
    gelir. Ortadaki satır sonu da `.strip()`ten geçer. İkisi de ağda
    "geçici" görünen bir hata verirdi (bkz. `_KALICI_AG_HATALARI`); ağa
    çıkmadan reddetmek kalıcı ve doğru adlı bir sonuç üretir."""
    return deger.isascii() and deger.isprintable() and not any(
        c.isspace() for c in deger)


def _ms_tarih(deger: Any) -> dt.datetime | None:
    if deger is None or isinstance(deger, bool):
        return None
    try:
        return dt.datetime.fromtimestamp(int(deger) / 1000, tz=dt.timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _ogeler(kap: Any) -> list[dict[str, Any]]:
    """`{"items": [...]}` kabının sözlük öğeleri; başka her şekil boş.

    Şema sapması (kabın liste ya da dize gelmesi) `.get` çağrısında
    AttributeError fırlatıp webhook'u 500'e düşürüyordu (ölçüldü): RevenueCat
    5 kez yeniden dener, hepsi düşer, olay iz bırakmadan kaybolur."""
    if not isinstance(kap, dict):
        return []
    ogeler = kap.get("items")
    if not isinstance(ogeler, list):
        return []
    return [o for o in ogeler if isinstance(o, dict)]


def _yetki_anahtarlari(abonelik: dict[str, Any]) -> set[str]:
    return {str(y.get("lookup_key"))
            for y in _ogeler(abonelik.get("entitlements"))
            if y.get("lookup_key")}


def _urunler_gomulu_mu(abonelik: dict[str, Any]) -> bool:
    return any(_ogeler(y.get("products"))
               for y in _ogeler(abonelik.get("entitlements")))


def _magaza_urun_kimligi(abonelik: dict[str, Any]) -> str | None:
    """Mağazanın ürün kimliği (webhook'un `product_id` biçimi).

    `product_id` RevenueCat'in İÇ kimliği (`prod…`). Onu kayda yazmak iade
    kapısını bozardı: sonraki iade olayı mağaza kimliğiyle gelir, kayıttaki
    iç kimlikle eşleşmez ve `urun-eslesmiyor` dalı iadeyi YUTAR — erişim
    açık kalır. Mağaza kimliği bulunamazsa None döner; iç kimliğe düşülmez.

    Mağaza kimliği yalnız yetkinin altına GÖMÜLÜ `products` listesinden
    okunabiliyor ve belgede o alan isteğe bağlı ("object or null"); gerçek
    yanıtta gelip gelmediği ÖLÇÜLMEDİ. Gelmezse None döner ve `_sec` bunu
    WARNING'le söyler. None güvenli taraf: iade kapısı (`mevcut_urun` boş)
    AÇIK kalır, yani sonraki iade erişimi kapatır. Ürünü ayrı bir
    `products/{id}` çağrısıyla okumak anahtara yeni bir izin
    (`project_configuration:products:read`) ister — sahip kararı.

    Yetkiye birden çok ürün bağlı (App Store + Play aynı "RhytoAI Pro"
    yetkisinde): eşleşme İÇ kimlikle yapılır. Eşleşme koşulu düşseydi App
    Store aboneliğine listedeki İLK ürünün (ör. Play'in) kimliği yazılır ve
    sonraki App Store iadesi ürün kapısında yutulurdu.
    """
    ic = abonelik.get("product_id")
    if not ic:
        return None
    for yetki in _ogeler(abonelik.get("entitlements")):
        for urun in _ogeler(yetki.get("products")):
            if urun.get("id") == ic and urun.get("store_identifier"):
                return str(urun["store_identifier"])
    return None


def _bitis(abonelik: dict[str, Any]) -> dt.datetime | None:
    """Erişimin ölçülmüş sonu: `current_period_ends_at` ile `ends_at`ın
    geç olanı. Belgeye göre ikisi yalnız `has_already_renewed` iken ayrışır
    ve o zaman `ends_at` yenilenmiş dönemin sonudur — ödenmiş erişim.
    İkisi de yoksa None; yerine bir tarih KONMAZ."""
    tarihler = [t for t in (_ms_tarih(abonelik.get("current_period_ends_at")),
                            _ms_tarih(abonelik.get("ends_at"))) if t]
    return max(tarihler) if tarihler else None


def _bekleme(yanit: Any) -> float | None:
    """429 yanıtının istediği bekleme (sn): `Retry-After` ya da gövdedeki
    `backoff_ms`. Okunamazsa None — o hâlde istek içinde beklenmez."""
    try:
        baslik = (yanit.headers or {}).get("Retry-After")
        if baslik is not None:
            return max(0.0, float(baslik))
    except (TypeError, ValueError, AttributeError):
        pass
    try:
        govde = yanit.json()
        if isinstance(govde, dict) and govde.get("backoff_ms") is not None:
            return max(0.0, float(govde["backoff_ms"]) / 1000)
    except Exception:
        pass
    return None


def _getir(istemci: Any, url: str, basliklar: dict[str, str],
           son_an: float) -> dict[str, Any] | PlusYetkisi:
    """Tek sayfa. Gövde sözlüğü ya da (hata/yok) sonucu döner."""
    for deneme in (1, 2):
        if _saat() + ISTEK_TAVANI_SN > son_an:
            return PlusYetkisi("okunamadi", "sure-butcesi", gecici=True)
        yanit = istemci.get(url, headers=basliklar)
        kod = int(yanit.status_code)
        if kod == 200:
            try:
                govde = yanit.json()
            except Exception:
                return PlusYetkisi("okunamadi", "bozuk-yanit")
            if not isinstance(govde, dict):
                return PlusYetkisi("okunamadi", "bozuk-yanit")
            return govde
        if kod == 404:
            # Belgede v2 GET eksik müşteride 404 `resource_missing`. Yanlış
            # proje kimliği de AYNI kodu verir; çağıran bu yüzden uyarır.
            return PlusYetkisi("yok", "musteri-yok")
        if kod == 429 and deneme == 1:
            bekle = _bekleme(yanit)
            if (bekle is not None and bekle <= _429_BEKLEME_TAVANI_SN
                    and _saat() + bekle + ISTEK_TAVANI_SN <= son_an):
                _uyu(bekle)
                continue
        if kod in (423, 429) or kod >= 500:
            # 423 eşzamanlı değişiklik, 429 oran, 5xx sunucu: hepsi belgede
            # "backoff sonra yeniden dene". Webhook 503 dönerek RevenueCat'in
            # kendi yeniden denemesine bırakır.
            return PlusYetkisi("okunamadi", f"http-{kod}", gecici=True)
        # 400/401/403 ve beklenmeyen kodlar kalıcı: anahtar iptal edilmiş,
        # izin eksik ya da istek bozuk. Yeniden denemek düzeltmez.
        return PlusYetkisi("okunamadi", f"http-{kod}")
    return PlusYetkisi("okunamadi", "http-429", gecici=True)


def _sec(uid: str, abonelikler: list[Any]) -> PlusYetkisi:
    """Plus yetkisi veren, mağazası kabul edilen, bitişi ileride olan
    abonelikler arasından EN GEÇ biteni seçer.

    Ret gerekçesi birden çoksa `CELISKILI_NEDENLER`den biri ÖNCE döner: bir
    süresi geçmiş eski abonelik, yanındaki ek süredeki aboneliğin sesini
    bastırmamalı (biri sessiz INFO, öteki panel izi)."""
    from core.wallet import TOKEN_PACKS  # tembel: cüzdan modülü ağırdır

    simdi = dt.datetime.now(dt.timezone.utc)
    adaylar: list[tuple[dt.datetime, dict[str, Any], str, str | None]] = []
    retler: list[str] = []
    gorulen: set[str] = set()
    for abonelik in abonelikler:
        if not isinstance(abonelik, dict):
            continue
        anahtarlar = _yetki_anahtarlari(abonelik)
        gorulen |= anahtarlar
        if PLUS_YETKI_KIMLIGI not in anahtarlar:
            continue
        bitis = _bitis(abonelik)
        if abonelik.get("gives_access") is not True:
            # RevenueCat de erişim VERMİYOR: istemciyle sunucu tutarlı.
            retler.append("suresi-gecmis" if bitis is not None
                          and bitis <= simdi else "erisim-vermiyor")
            continue
        magaza = str(abonelik.get("store") or "").lower()
        if magaza not in _KABUL_MAGAZALAR:
            retler.append("magaza-kabul-edilmez")
            continue
        if bitis is None:
            retler.append("bitis-tarihi-yok")
            continue
        if bitis <= simdi:
            # Erişim VAR ama dönem sonu geçmiş: belgeye göre ek süre
            # (`in_grace_period`: "past its regular expiry date … still in an
            # access-granting grace period") ve v2 nesnesinde ek sürenin
            # bitişi YOK. Geçmiş tarihle yazmak erişimi açmaz, uydurma bir
            # bitiş yazmak yasak; yazılmaz ama "süresi geçmiş" diye de
            # anılmaz — RevenueCat erişim veriyor, istemci "alındı" der.
            retler.append("erisim-var-bitis-gecmis")
            continue
        urun = _magaza_urun_kimligi(abonelik)
        if urun in TOKEN_PACKS:
            # Paket abonelik değildir; abonelik dokümanına asla girmez
            # (webhook'taki paket dalının ikizi).
            continue
        adaylar.append((bitis, abonelik, magaza, urun))

    if not adaylar:
        celiskili = [r for r in retler if r in CELISKILI_NEDENLER]
        if celiskili or retler:
            return PlusYetkisi("yok", (celiskili or retler)[0])
        if gorulen:
            # Ölçülmemiş eşitliğin (lookup_key == panel kimliği) ilk canlı
            # çağrıda görünür olması için: anahtar adları gizli değildir.
            logger.warning("RevenueCat REST: uid=%s icin %r yetkisi yok; "
                           "gorulen yetki anahtarlari=%s", uid,
                           PLUS_YETKI_KIMLIGI, sorted(gorulen))
        return PlusYetkisi("yok", "plus-yetkisi-yok")

    bitis, abonelik, magaza, urun = max(adaylar, key=lambda a: a[0])
    if urun is None:
        # Ölçülmeyen ürün kayda None girer (iç kimlik ASLA). `products`
        # alanının gerçek yanıtta gelip gelmediği ölçülmedi: değeri değil
        # varlığı yazılır ki ilk canlı çağrı soruyu kapatsın.
        logger.warning("RevenueCat REST: uid=%s secilen abonelikte magaza "
                       "urun kimligi olculemedi (products alani %s); kayda "
                       "productId=None yazilacak.", uid,
                       "var" if _urunler_gomulu_mu(abonelik) else "yok")
    durum = str(abonelik.get("status") or "").lower()
    if durum in _ODEME_SORUNU:
        yenilenecek: bool | None = False
    else:
        yenilenecek = _YENILEME.get(
            str(abonelik.get("auto_renewal_status") or "").lower())
    ortam = str(abonelik.get("environment") or "").lower()
    return PlusYetkisi(
        "aktif",
        urun=urun,
        bitis=bitis,
        # Webhook `APP_STORE`/`PLAY_STORE` gönderiyor ve kayıtlar o biçimde;
        # küçük harf yazılsaydı panelin mağaza kovaları ikiye bölünürdü.
        magaza=magaza.upper(),
        yenilenecek=yenilenecek,
        deneme=durum == "trialing",
        sandbox=(ortam == "sandbox") if ortam else None,
    )


def guncel_plus_yetkisi(uid: str, *,
                        son_an: float | None = None) -> PlusYetkisi:
    """`uid`nin (RevenueCat `app_user_id`) GÜNCEL Plus yetkisi.

    `son_an` monoton saatte bütçenin bittiği an; verilmezse
    `WEBHOOK_REST_BUTCESI_SN`. Birden çok hedefli bir TRANSFER aynı son anı
    paylaşır — her hedefe ayrı bütçe verilseydi toplam 60 sn'yi aşabilirdi.
    """
    anahtar, proje = _anahtar(), _proje()
    if not anahtar or not proje:
        return PlusYetkisi("okunamadi", "anahtar-yok")
    if not (_bicim_gecerli(anahtar) and _bicim_gecerli(proje)):
        # Değer loga GİRMEZ (anahtarın kendisi); yalnız neden.
        logger.error("RevenueCat REST: anahtar ya da proje kimligi bicim "
                     "disi (ASCII olmayan bayt ya da bosluk); istek "
                     "kurulmadi. Sirri ASCII ve satir sonsuz yeniden yaz.")
        return PlusYetkisi("okunamadi", "anahtar-bicimi")
    if son_an is None:
        son_an = _saat() + WEBHOOK_REST_BUTCESI_SN

    # Kimlik YOL PARÇASI olarak kodlanır: `$RCAnonymousID:` `$` ve `:`
    # taşıyor, kodlanmazsa yol başka bir kaynağa işaret edebilir.
    yol = (f"/v2/projects/{quote(proje, safe='')}/customers/"
           f"{quote(uid, safe='')}/subscriptions")
    basliklar = {"Authorization": f"Bearer {anahtar}",
                 "Accept": "application/json"}
    abonelikler: list[Any] = []
    try:
        with httpx.Client(timeout=_ZAMAN_ASIMI) as istemci:
            sonraki: Any = f"{yol}?limit=100"
            for _ in range(_SAYFA_TAVANI):
                sonuc = _getir(istemci, _TABAN + sonraki, basliklar, son_an)
                if isinstance(sonuc, PlusYetkisi):
                    # Neden çağıranın logunda olay kimliğiyle birlikte
                    # yazılır; burada ikinci kez yazmak satırı çiftlerdi.
                    return sonuc
                ogeler = sonuc.get("items")
                if not isinstance(ogeler, list):
                    return PlusYetkisi("okunamadi", "bozuk-yanit")
                abonelikler.extend(ogeler)
                sonraki = sonuc.get("next_page")
                if not sonraki:
                    break
                # Sonraki sayfa YALNIZ aynı kaynağın devamı olabilir. Yanıt
                # başka bir ana makineye ya da yola işaret ederse izlenmez:
                # o istek gizli anahtarı da oraya taşırdı.
                if not (isinstance(sonraki, str)
                        and sonraki.startswith(yol + "?")):
                    return PlusYetkisi("okunamadi", "bozuk-yanit")
            else:
                return PlusYetkisi("okunamadi", "sayfa-tavani")
    except _KALICI_AG_HATALARI as exc:
        # `_GECICI_AG_HATALARI`ndan ÖNCE: ikisi aynı kalıtım ağacında.
        logger.error("RevenueCat REST istegi kurulamadi: uid=%s hata=%s",
                     uid, type(exc).__name__)
        return PlusYetkisi("okunamadi", "istek-kurulamadi")
    except _GECICI_AG_HATALARI as exc:
        # Yalnız sınıf adı: istisna metni adresi (uid) ve kitaplığa göre
        # başka ayrıntıyı taşıyabilir; anahtar hiçbir koşulda loga girmez.
        logger.warning("RevenueCat REST erisilemedi: uid=%s hata=%s",
                       uid, type(exc).__name__)
        return PlusYetkisi("okunamadi", "ag-hatasi", gecici=True)
    except Exception as exc:
        logger.error("RevenueCat REST beklenmeyen hata: uid=%s hata=%s",
                     uid, type(exc).__name__)
        return PlusYetkisi("okunamadi", "beklenmeyen-hata")
    try:
        return _sec(uid, abonelikler)
    except Exception as exc:
        # `_ogeler` bilinen sapmaları zaten süzüyor; burası ikinci ağ.
        # Yakalanmasaydı webhook 500 döner, beş yeniden deneme de düşer ve
        # olay panelde iz bırakmadan kaybolurdu. Kalıcı: aynı yanıt yine
        # aynı şekilde gelir.
        logger.error("RevenueCat REST yaniti beklenmeyen sekilde: uid=%s "
                     "hata=%s", uid, type(exc).__name__)
        return PlusYetkisi("okunamadi", "bozuk-yanit")
