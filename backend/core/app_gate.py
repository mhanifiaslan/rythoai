"""Zorunlu güncelleme kapısı — sunucu zorlaması + sıcak anahtar (PBZ-turu).

Neden sunucuda: eşik 34 sürümdür yalnız İSTEMCİDE duruyordu
(`/api/v1/config/app` soğuk açılışta bir kez okunur, her hatada açık) ve
sunucu eski sürümün her isteğini kabul ediyordu; açık oturum günlerce eski
sürümde kalabiliyordu. Artık `/api/v1/` altındaki her istek `X-App-Build`
başlığıyla eşiğe vurulur; küçükse 426 döner ve istemci güncelleme
ekranına kilitlenir.

Neden sıcak anahtar: `RYTHO_MIN_BUILD` her deploy'da `--set-env-vars` ile
sıfırlanıyordu ve elle `gcloud`'la verilen değer sessizce siliniyordu. Eşik
artık Firestore `config/app.minBuild` dokümanında yaşar (panel → Sistem
yazar); env yalnız isteğe bağlı TABAN — etkin eşik ikisinin büyüğüdür.

Değişmezler:

1. **Eşik okuması hiç fırlatmaz.** Firestore yok / doküman bozuk → env
   tabanı. Kapının kendisi isteği düşüremez.
2. **Memo süreç içi sözlük, `core/cache.py` DEĞİL** (K8): cache modülü
   kalıcı katmana da yazıyor; bir Firestore okumasını okuma+yazma yapardı.
3. **Başlık yoksa build = 0** (K7): amaç açık oturumu da kilitlemek; ≤34
   istemciler zaten başlık göndermiyor, "başlıksız muaf" zorlamayı boşa
   çıkarırdı.
4. **Eşik > 0 ancak o sürümü O PLATFORMDA canlı görmüş bir kullanıcı
   varsa** (K9): yazım hatasıyla (350 yerine 35) herkesi kilitlemek
   imkânsız — operatörün kendi cihazı şartı sağlar. Doğrulanamazsa
   (sorgu/dizin) eşik yine yazılmaz ama sebep "görülmedi" diye
   söylenmez. Sürüm aynası (`users/{uid}.appBuild`)
   `core.auth.get_current_user` içinde sunucu tarafından yazılır (K10).
5. **Sürüm aynası doküman YARATMAZ** (B9): `update` kullanır, `set` değil.
   Silinmiş bir hesabın jetonu bir saate kadar geçerli kaldığı için
   yaratan bir yazım silinen kullanıcıyı diriltiyordu; gerekçe
   `remember_build` içinde.
6. **Eşik PLATFORM BAŞINA** (U29): `X-Device-Platform` küçük harfe
   indirilip `ios` ise `config/app.minBuildIos`, başka HER şey (başlıksız
   istek, `android`, tanınmayan değer) bugünkü `minBuild` + env tabanı.
   Tek sayıyken Android kendi temposunda çıkıp eşiği yükselttiği an
   incelemedeki ve canlıdaki her iOS paketi 426 alıyordu — App Store'da
   daha yeni paket yokken. Gerekçe `platform_anahtari` içinde.
"""
from __future__ import annotations

import datetime as dt
import logging
import time
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from core import config, firestore as firestore_client
from core.i18n import resolve_language
from core.messages import text

logger = logging.getLogger(__name__)

#: İstemcinin gönderdiği versionCode başlığı (pubspec `+N`).
HEADER = "x-app-build"

#: İstemcinin platform başlığı (`device_session.dart` `kDevicePlatformHeader`;
#: değeri Flutter'ın `defaultTargetPlatform.name`'i — "iOS", "android").
#: Kimlikli istekler `apiProvider`'dan, açılış okuması (`fetchMinBuild`)
#: 1.20.0+54'ten beri kendi çıplak `Dio`'sundan taşır.
PLATFORM_HEADER = "x-device-platform"

#: Eşik anahtarları (`current_min_build`, `count_below`...).
PLATFORM_IOS = "ios"
PLATFORM_VARSAYILAN = "varsayilan"

#: Profildeki `users/{uid}.platform` yazımı. Alanın TEK yazanı sürüm aynası
#: (`remember_build`), `appBuild` ile AYNI `update`'te; `core/device._claim`
#: U29 son turundan beri profile yazmıyor (gerekçe orada: çift ayrı
#: yazılınca bozulabiliyordu).
#:
#: Bugünkü değerin KAYNAĞI: aynı isteğin `X-Device-Platform` başlığı —
#: `core/auth.get_current_user` onu, `X-App-Build` de varsa,
#: `remember_build`'e geçirir; başlık burada boşlukları atılıp küçük harfe
#: indirilir ve bu sözlükten geçer. Yazılan, istemcinin gönderdiği ham dizge
#: DEĞİL, sözlüğün sabit değeridir ("IOS" gelse de "iOS" yazılır).
#:
#: Sabit değerler ("iOS", "android") resmî istemcinin gönderdiği yazımla
#: AYNI seçildi: mobil istemci başlığı (ve `/device/claim` gövdesini)
#: `defaultTargetPlatform.name`'den dolduruyor (`device_session.dart`
#: `devicePlatform`, koddan okundu). U29'dan önce alanı yalnız `_claim`
#: yazıyordu, normalizasyonsuz ve ham — açık devirde gövdenin `platform`'u,
#: ilk sahiplenme ve otomatik devralmada (`enforce_single_device`) yine
#: `X-Device-Platform` başlığı; yani o dönemin resmî istemci kayıtları da
#: bu yazımda (üretimdeki kayıtlar SAYILMADI). adminStats platform kırılımı
#: ham değere göre sayıyor: kanonik "ios" yazmak, o kayıtların "iOS"uyla tek
#: platformu iki satıra bölerdi. Listede olmayan değer YAZILMAZ: başlık
#: istemcinin denetiminde, profil dokümanına keyfî dizge girmesin.
_AYNA_PLATFORM = {"ios": "iOS", "android": "android"}

#: iOS eşiğinin doğrulaması ve sayımı `platform in` ile bu yazımları süzer:
#: `_claim` U29 şüpheci turuna kadar istemcinin gönderdiği ham değeri
#: yazıyordu (gövde ya da başlık; istemcinin denetiminde) — resmî istemci
#: "iOS" yollasa da eski kayıtlarda başka harf hâlleri dışlanamaz.
IOS_AYNA_DEGERLERI = ("iOS", "ios", "IOS")

#: Varsayılan (Android) K9 doğrulamasının bellekte süzdüğü örneklem boyu —
#: `build_seen_at_or_above` gerekçesi. Sahibin nadir ve açık bir işlemi
#: başına en çok bu kadar doküman okuması.
K9_ORNEKLEM = 20

#: Eşik memo'sunun ömrü: panelden yazılan değer en geç bu kadar sürede
#: her instance'a ulaşır; istek başına Firestore okuması yok.
MEMO_TTL = 60

#: Sürüm aynası memo'su: aynı uid + aynı build bu süre içinde yeniden
#: yazılmaz. Sürüm değişirse (güncelleme) hemen yazılır.
BUILD_MEMO_TTL = 24 * 3600

#: Kapıdan MUAF önekler. `/api/v1/` dışındaki yollar (`/health`,
#: `/health/rag`, `/docs`) zaten dokunulmaz — panel onları çağırıyor.
#: * config/  : eşiğin kendisi buradan okunur; kilitli istemci de ulaşmalı.
#: * admin/   : panel tarayıcıdan gelir, versionCode'u yok.
#: * billing/revenuecat, notify/run, maintenance/ : RevenueCat ve Cloud
#:   Scheduler — başlık göndermeyen makine istemcileri.
#: * partners/ : ortaklık uçlarının HİÇBİRİNİ uygulama çağırmıyor —
#:   üçü de `x-app-build` göndermeyen istemcilerden geliyor. ÖLÇÜLDÜ
#:   (2026-09-28, `grep -rn "partners/" apps/mobile/lib --include=*.dart`
#:   → SIFIR sonuç; uygulamanın ortaklıkla tek teması
#:   `/billing/redeem-code`, o da bu önekte değil):
#:     - `partners/click`  → tarayıcı (`web/r/index.html`)
#:     - `partners/me`     → tarayıcı (`web/ortak/ortak.js`)
#:     - `partners/mature` → Cloud Scheduler; `create-scheduler.ps1`
#:       yalnız `Authorization` başlığı yolluyor (satır 178/186).
#:
#:   ⚠️ Bu önek bir tur boyunca YANLIŞ gerekçeyle dışarıda tutuldu
#:   ("uygulamanın ve zamanlayıcının uçlarıdır, kapının arkasında
#:   KALMALI") ve o gerekçe iki sessiz ölümü çiviliyordu. Eşik > 0
#:   yazıldığı an:
#:     - ortak panosu TAMAMEN ölür: `/me` 426 döner, `ortak.js` bunu ne
#:       403 ne 5xx gördüğü için KALICI hata bandına düşer ve ortağa
#:       "uygulamanı güncelle" der — oysa ortağın uygulaması yok.
#:     - gecelik `rytho-partner-mature` işi her gece 426 alır;
#:       `pending` hakedişler 15 gün dolsa da `qualified` olmaz ve
#:       ORTAKLARA PARA ÖDENMEZ. Zamanlayıcıda yeniden deneme yok, hata
#:       yalnız Cloud Scheduler günlüğünde durur.
#:   Kapının amacı eski UYGULAMAYI kilitlemek; tarayıcıyı ve makine
#:   istemcisini kilitlemek amacın dışında.
EXEMPT_PREFIXES = (
    "/api/v1/config/",
    "/api/v1/admin/",
    "/api/v1/billing/revenuecat",
    "/api/v1/notify/run",
    "/api/v1/maintenance/",
    "/api/v1/partners/",
)

#: Eşik memo'su: ({anahtar: değer}, monotonic son kullanma). None = hiç
#: okunmadı. İki platformun eşiği AYNI doküman okumasından gelir ve birlikte
#: memolanır — platform başına ayrı okuma, iki istemci türü gören her
#: instance'ta Firestore okumasını ikiye katlardı.
_memo: tuple[dict[str, int], float] | None = None

#: Sürüm aynası memo'su: uid -> (build, ayna platformu | None, monotonic
#: son kullanma).
_build_memo: dict[str, tuple[int, str | None, float]] = {}

#: Ayna memo'su bu boyu aşınca süresi dolanlar atılır (bellek büyümesi).
_BUILD_MEMO_PRUNE_AT = 5000

#: Testlerin zamanı ilerletebilmesi için dolaylı saat.
_now = time.monotonic


def parse_build(raw: Any) -> int:
    """Başlık/doküman değerini versionCode'a indirger.

    None, boş, bozuk ("abc", "35.0") ya da negatif → 0. Sıfır "bilinmiyor"
    demektir ve eşik > 0 iken kilitlenir (K7).
    """
    if raw is None or isinstance(raw, bool):
        return 0
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        return 0
    return value if value > 0 else 0


def platform_anahtari(raw: Any) -> str:
    """Platform başlığını eşik anahtarına indirger (U29).

    Yalnız `ios` (büyük/küçük harf ve boşluk duyarsız — istemci "iOS"
    yolluyor) iOS eşiğine gider; başlıksız istek, `android` ve tanınmayan
    HER değer varsayılana. Neden "iOS değilse varsayılan" ve "Android
    değilse iOS" değil: U29'dan önce her istemci bu yoldaydı. Bilinmeyen
    değeri iOS eşiğine (çoğunlukla 0) göndermek, başlık göndermeyen eski
    Android istemcinin kilidini sessizce açardı (K7: başlıksız da kilitlenir).
    Başlık istemcinin denetiminde ve "iOS" diyerek Android eşiğini atlamak
    mümkün — kapı bir güvenlik sınırı değil, eski UYGULAMAYI güncellemeye
    zorlayan bir kapı; yayımlanmış eski paket başlığını değiştiremez.
    """
    if isinstance(raw, str) and raw.strip().lower() == PLATFORM_IOS:
        return PLATFORM_IOS
    return PLATFORM_VARSAYILAN


def ayna_platformu(raw: Any) -> str | None:
    """Profilin `platform` alanına yazılacak değer; tanınmayan/başlıksız →
    None (yazılmaz). Alanı yazan tek yol sürüm aynası (`remember_build`);
    memo kıyası ve panel süzgecinin açılımı da aynı sözlükten okur."""
    if not isinstance(raw, str):
        return None
    return _AYNA_PLATFORM.get(raw.strip().lower())


def ios_kaydi_mi(deger: Any) -> bool:
    """Profildeki `platform` değeri iOS mu — `_ios_suzgeci`'nin `in`
    kümesinin BİREBİR aynısı. Bellekte süzen yol (K9 örneklemi) sorguyla
    aynı kümeyi kullanmazsa örneklem ile sayım yolu aynı kullanıcıyı iki
    ayrı platforma koyabilirdi."""
    return isinstance(deger, str) and deger in IOS_AYNA_DEGERLERI


def platform_yazimlari(deger: Any) -> tuple[str, ...]:
    """Panelin platform süzgeci değerini, profilde o platformu taşıyan
    yazımların HEPSİNE açar.

    Panel `ios` yolluyor, profilde ise istemcinin yazımı `iOS` duruyor
    (sürüm aynası onu yazar; U29 şüpheci turuna kadar profile yazan
    `_claim` ham değeri yazıyordu, başka harf hâlleri dışlanamaz). Tam eşitlik
    iOS süzgecini HER ZAMAN boş döndürüyordu — kullanıcı listesinde de CSV
    dışa aktarımında da. `ios` (harf/boşluk duyarsız) → `IOS_AYNA_DEGERLERI`;
    `android` → ("android",); tanınmayan değer olduğu gibi tek yazım (elle
    yazılmış bir adres değeri eskisi gibi tam eşitlikle süzülür).
    """
    if platform_anahtari(deger) == PLATFORM_IOS:
        return IOS_AYNA_DEGERLERI
    ayna = ayna_platformu(deger)
    if ayna is not None:
        return (ayna,)
    return (str(deger),)


def reset_memo() -> None:
    """Her iki memo'yu sıfırlar — panel yazımı sonrası ve testlerde."""
    global _memo
    _memo = None
    _build_memo.clear()


# --------------------------------------------------------------------------
# Eşik: env tabanı + config/app dokümanı
# --------------------------------------------------------------------------

def read_doc() -> dict[str, Any] | None:
    """`config/app` dokümanı olduğu gibi (panel "son yazım" için).

    Firestore yoksa ya da doküman yoksa None. Fırlatabilir — çağıranlar
    (`_doc_min_build`, admin GET) kendi savunmasını kurar.
    """
    client = firestore_client.get_client()
    if client is None:
        return None
    anlik = client.collection("config").document("app").get()
    if not getattr(anlik, "exists", False):
        return None
    return anlik.to_dict() or {}


def _doc_esikler() -> dict[str, int]:
    """Dokümandaki iki eşik; her hata ikisini de 0'a düşürür (varsayılanda
    env tabanı geçerli kalır, iOS kapısı kapalı kalır)."""
    try:
        veri = read_doc() or {}
        return {PLATFORM_VARSAYILAN: parse_build(veri.get("minBuild")),
                PLATFORM_IOS: parse_build(veri.get("minBuildIos"))}
    except Exception as exc:
        logger.warning("config/app okunamadı; env tabanı geçerli: %s", exc)
        return {PLATFORM_VARSAYILAN: 0, PLATFORM_IOS: 0}


def _memo_hit(platform: Any = None) -> int | None:
    """Memo tazeyse platformun eşiği, değilse None — olay döngüsünde
    bloklamadan."""
    if _memo is not None and _now() < _memo[1]:
        return _memo[0].get(platform_anahtari(platform), 0)
    return None


def current_min_build(platform: Any = None) -> int:
    """Platformun etkin eşiği. ASLA fırlatmaz.

    * Varsayılan (başlıksız, `android`, tanınmayan) = max(env
      `RYTHO_MIN_BUILD`, `config/app.minBuild`) — U29 öncesinin birebir aynısı.
    * `ios` = `config/app.minBuildIos`; alan yoksa 0 = kapı KAPALI. Env
      tabanı iOS'a UYGULANMAZ: o tek sayı tarihsel olarak Android
      versionCode'u; iOS'a da uygulansaydı U29'un bağlaşımı (Android
      kararı → iOS kilidi) env üzerinden geri gelirdi.

    60 s süreç içi memo: hata yolunda da memo yazılır ki düşen Firestore
    her istekte yeniden yoklanmasın.
    """
    global _memo
    memo = _memo_hit(platform)
    if memo is not None:
        return memo
    dokuman = _doc_esikler()
    esikler = {
        PLATFORM_VARSAYILAN: max(parse_build(config.MIN_APP_BUILD),
                                 dokuman.get(PLATFORM_VARSAYILAN, 0)),
        PLATFORM_IOS: dokuman.get(PLATFORM_IOS, 0),
    }
    _memo = (esikler, _now() + MEMO_TTL)
    return esikler[platform_anahtari(platform)]


def set_min_build(value: int, reason: str, admin_uid: str,
                  platform: Any = None) -> None:
    """Platformun eşiğini `config/app` dokümanına yazar ve memo'yu sıfırlar.

    iOS eşiği kendi alanlarına (`minBuildIos` + `minBuildIosReason/
    UpdatedBy/UpdatedAt`) yazılır: ortak `reason/updatedBy/updatedAt`'e
    yazsaydı panelin Android "son yazım" satırı iOS gerekçesini Android
    eşiğinin yanında gösterirdi.

    ⚠️ İŞLETME KURALI: iOS eşiği, App Store'da CANLI ve ONAYLI en yeni iOS
    paketinin sürüm numarasının ÜSTÜNE çıkarılmaz. Çıkarılırsa her iOS
    kullanıcısı ve incelemedeki paket güncelleme ekranına kilitlenir ve
    mağazada inecek daha yeni paket yoktur (App Review'da 2.1 reddi). Bu
    kural koddan ölçülemez — sunucu mağazanın onay durumunu bilmiyor; K9
    doğrulaması yalnız "o sürüm bir iOS cihazda görülmüş mü"ye bakar ve
    TestFlight/geliştirme paketi de bu şartı sağlar.

    Firestore yoksa RuntimeError — eşik yazılamadıysa "yazıldı" denmez.
    """
    client = firestore_client.get_client()
    if client is None:
        raise RuntimeError("Firestore erişilemiyor; eşik yazılamadı.")
    simdi = dt.datetime.now(dt.timezone.utc)
    if platform_anahtari(platform) == PLATFORM_IOS:
        alan = "minBuildIos"
        veri = {alan: int(value), "minBuildIosReason": reason,
                "minBuildIosUpdatedBy": admin_uid,
                "minBuildIosUpdatedAt": simdi}
    else:
        alan = "minBuild"
        veri = {alan: int(value), "reason": reason, "updatedBy": admin_uid,
                "updatedAt": simdi}
    client.collection("config").document("app").set(veri, merge=True)
    reset_memo()
    logger.info("config/app.%s = %d (%s): %s", alan, value, admin_uid, reason)


# --------------------------------------------------------------------------
# Sürüm aynası: users/{uid}.appBuild (+ platform, U29)
# --------------------------------------------------------------------------

def _ios_suzgeci(sorgu):
    """`platform in IOS_AYNA_DEGERLERI` süzgeci.

    `appBuild` eşitsizliğiyle birlikte (platform ASC, appBuild ASC) bileşik
    dizinini ister (`infra/firestore.indexes.json`). Dizin yoksa ya da
    derleniyorsa Firestore `FailedPrecondition` fırlatır; iki çağıran da
    onu yakalayıp "ölçülemedi" (None) döner — doğrulama da sayım da.
    """
    from google.cloud.firestore_v1.base_query import FieldFilter

    return sorgu.where(filter=FieldFilter("platform", "in",
                                          list(IOS_AYNA_DEGERLERI)))


def _sayim(sorgu) -> int:
    """count() aggregation sonucu (`stats_service._count` deseni)."""
    return int(sorgu.count().get()[0][0].value)


def build_seen_at_or_above(value: int, platform: Any = None) -> bool | None:
    """`appBuild >= value` olan ve O PLATFORMUN eşiğine tabi en az bir
    kullanıcı görülmüş mü (K9).

    Üç sonuç: True görüldü · False görülmedi (sorgu yürüdü, kanıt yok) ·
    None DOĞRULANAMADI (Firestore yok ya da sorgu düştü — bileşik dizin
    yok/derleniyor dahil). None False'a ÇEVRİLMEZ: eskiden çevriliyordu ve
    operatör "önce yeni sürümü cihazda aç" okuyordu — sürüm cihazda
    açılmışken, sorun dizindeyken. Çağıran None'da da eşiği YAZMAZ
    (kapalı başarısızlık), yalnız sebebi doğru söyler.

    * iOS: sürüm aynasında platformu iOS olan kullanıcı. Platformsuz sorgu
      iOS'u korumazdı: Android ve iOS aynı numara uzayını paylaşıyor (B8:
      ikisi de 54); Android'de 60 görülmüşken iOS eşiğine yazılan 60
      doğrulamayı geçer ve her iOS kullanıcısını kilitlerdi. Bileşik dizin
      ŞART.
    * Varsayılan (Android): platformu iOS OLMAYAN kullanıcı — `android`,
      iOS kümesi dışında herhangi bir değer ya da platform alanı hiç
      olmayan profil. **Platformu kaydedilmemiş profiller Android kanıtı
      sayılır** (bilerek): U29'a kadar sürüm aynası platform yazmıyordu;
      alanı yalnız `device._claim` yazıyordu — ücretli abonenin cihaz
      kaydında (ilk sahiplenme ya da devir), platform biliniyorsa; alan
      sonra hiç silinmiyordu. Yani o dönemde cihaz kaydı (ücretli
      abonelikte) hiç yazılmamış hesapların profilleri platformsuzdu —
      aboneliği sonra biten hesaplarda alan durur (koddan; üretim
      sayılmadı) — ve sürüm aynası yeniden yazana kadar öyle kalır; kapıda da
      başlıksız/tanınmayan istek varsayılan eşiğe düşüyor. iOS kullanıcısı
      kanıt DEĞİL: U29'un ters yönü — iPad'de 55 açılınca, Play'de 55
      yokken Android eşiği 55'e yazılabiliyordu ve her Android kullanıcısı
      mağazada olmayan pakete kilitlenirdi. Kaydedilmemişi de kapsayan bir
      sorgu yok (`not-in` alanı olmayan dokümanı dışlar), o yüzden süzme
      bellekte:

      1. `appBuild >= value` sorgusu (tek alan dizini, otomatik) en çok
         `K9_ORNEKLEM` kayıt döndürür.
      2. Aralarında `ios_kaydi_mi` False olan biri varsa → True.
      3. Yoksa ve dönen kayıt `K9_ORNEKLEM`'den AZSA → False: o sürümün
         üstündeki herkes okundu, hepsi iOS.
      4. Yoksa (örneklem DOLU ve tamamı iOS) sayım: toplam − iOS
         (`_ios_suzgeci`, bileşik dizin) > 0.

      Varsayılan yolda None: istemci yok ya da gövde fırlattı — örneklem
      sorgusu ya da 4. adımın sayımlarından biri düştü (iOS sayımında
      bileşik dizin yok/derleniyor). Yani
      dizin yokken varsayılan doğrulama YALNIZ 4. adımda None verir;
      eşiğin üstünde `K9_ORNEKLEM` kadar iOS kullanıcısı olması tek başına
      yetmez, örneklemde iOS olmayan biri dönerse sonuç 2. adımda True.
    """
    anahtar = platform_anahtari(platform)
    try:
        client = firestore_client.get_client()
        if client is None:
            return None
        from google.cloud.firestore_v1.base_query import FieldFilter

        users = client.collection("users")
        ustu = FieldFilter("appBuild", ">=", int(value))
        if anahtar == PLATFORM_IOS:
            sonuc = _ios_suzgeci(users).where(filter=ustu).limit(1).stream()
            return any(True for _ in sonuc)
        orneklem = list(users.where(filter=ustu).limit(K9_ORNEKLEM).stream())
        if any(not ios_kaydi_mi((anlik.to_dict() or {}).get("platform"))
               for anlik in orneklem):
            return True
        if len(orneklem) < K9_ORNEKLEM:
            return False
        toplam = _sayim(users.where(filter=ustu))
        ios = _sayim(_ios_suzgeci(users).where(filter=ustu))
        return toplam - ios > 0
    except Exception as exc:
        logger.warning("appBuild >= %s (%s) doğrulanamadı: %s", value,
                       anahtar, exc)
        return None


def count_below(value: int, platform: Any = None) -> int | None:
    """Platformun eşiğine TABİ olup `appBuild < value` olan kullanıcı
    sayısı — count() aggregation.

    * iOS: sürüm aynasında platformu iOS olanlar.
    * Varsayılan: tüm `appBuild < value` EKSİ iOS'takiler. Çıkarma şart:
      iOS kullanıcısı Android eşiğine tabi değil; sayılsaydı panel onları
      "güncelleme ekranına yönlenir" diye gösterirdi (ölçülen, yanlış adla
      sunulmaz). Platformu bilinmeyen (alan yok) kullanıcı varsayılanda
      kalır — kapıda da başlıksız istek varsayılana düşüyor.

    Alanı olmayan (başlık göndermeyen ≤34) kullanıcılar eşitsizliğe
    GİRMEZ; onlar adminStats `builds.unknown` altında. Sayımlardan BİRİ
    düşerse None (panel "—", dikkat zili "ölçülemedi" kalemi): iOS dizini
    yokken varsayılan sayı da ayrılamaz ve ayrılamayan sayı söylenmez.
    """
    try:
        client = firestore_client.get_client()
        if client is None:
            return None
        from google.cloud.firestore_v1.base_query import FieldFilter

        def _say(sorgu) -> int:
            return _sayim(sorgu.where(
                filter=FieldFilter("appBuild", "<", int(value))))

        users = client.collection("users")
        ios = _say(_ios_suzgeci(users))
        if platform_anahtari(platform) == PLATFORM_IOS:
            return ios
        return _say(users) - ios
    except Exception as exc:
        logger.warning("appBuild < %s (%s) sayımı düştü: %s", value,
                       platform_anahtari(platform), exc)
        return None


def build_remembered(uid: str, build: int, platform: Any = None) -> bool:
    """Aynı uid + aynı build (+ aynı platform) memo'da taze mi —
    Firestore'a gitmeden.

    Platformu bilinmeyen istek (başlıksız) memo'daki platformla çelişmez:
    bilinen platformu "bilinmiyor"la ezmek için yazım yapılmaz.
    """
    kayit = _build_memo.get(uid)
    if kayit is None or kayit[0] != build or _now() >= kayit[2]:
        return False
    ayna = ayna_platformu(platform)
    return ayna is None or kayit[1] == ayna


#: `users/{uid}` YOKKEN yazımı reddeden Firestore hatasının sınıf ADI
#: (`google.api_core.exceptions.NotFound`). Sınıfa ADIYLA bakılıyor,
#: sembolle değil — `push_service._olu_token` ve
#: `partner_service._kullanici_yok_mu` ile aynı desen ve aynı iki gerekçe:
#: `google.api_core` bu modülün içe aktarma yüzeyinde yok, ve sahte
#: istemcilerin tam o sınıfı fırlatmasını şart koşmak testleri kitaplığın
#: iç yapısına bağlardı.
_DOKUMAN_YOK = "NotFound"


def remember_build(uid: str, build: int, platform: Any = None) -> None:
    """`users/{uid}.appBuild` (+ `platform`) aynasını yazar — best-effort,
    hiç fırlatmaz.

    uid başına 24 saatte bir (sürüm ve platform değişmediyse). Başlıksız
    istek (build 0) yazmaz: "bilinmiyor" dürüstçe bilinmiyor kalır. Yazım
    düşerse memo KURULMAZ ki bir sonraki istek yeniden denesin.

    `platform` (U29) sürümle AYNI yazımda gider ki iOS eşiğinin K9
    doğrulaması ve sayımı "iOS'ta şu sürüm" sorusunu sorabilsin. Alan
    önceden yalnız `core/device._claim`'den, yani yalnız ÜCRETLİ abonenin
    cihaz devrinde yazılıyordu: ücretsiz kullanıcının platformu hiç
    bilinmiyordu ve platforma göre süzen bir sorgu onları görmezdi. Alan
    `firestore.rules` `hasOnly` listesinde zaten var (AP4) — yeni alan
    değil, kural değişikliği gerektirmez. Tanınmayan platform yazılmaz
    (`ayna_platformu`); aynı hesabı iki platformda kullanan kişide alan
    "son yazılan platform"dur.

    U29 son turundan beri alanın TEK yazanı burası: `_claim` profile
    yazmıyor. Çift (`appBuild`, `platform`) yalnız bu tek `update`'te
    birlikte gider; ikinci bir yazan, memo'su instance başına olduğu için
    bu yazım atlandığında platformu tek başına değiştirip çifti
    bozabiliyordu (senaryo `core/device._claim` içinde).

    ⚠️ **`update`, `set(merge=True)` DEĞİL** (bulgu B9, ölçüldü
    2026-09-18). Firestore'da `set(merge=True)` doküman yoksa onu YARATIR.
    `delete_account` `users/{uid}`'yi siliyor ama Firebase kimlik jetonu
    bir saate kadar geçerli kalıyor; o pencerede gelen tek kimlikli istek
    (uçuşta kalmış bir çağrı, yeniden deneme, hâlâ oturumu açık ikinci bir
    cihaz) buradan geçip dokümanı `{appBuild: N}` iskeletiyle GERİ
    getiriyordu. Üretimde ölçülen iz tam bu: 19 `users` dokümanının
    yalnız 12'sinin Auth karşılığı vardı ve yetimlerin dördünde
    BAŞKA HİÇBİR ALAN olmadan `appBuild: 41` duruyordu. Sonucu: panelin
    kullanıcı sayısı şişiyor ve hukuk metninin "hesabını silersen her şey
    silinir" sözü yalan oluyordu. `update` var olmayan dokümana yazmaz —
    dirilme artık yapısal olarak imkânsız, bir kontrol listesine bağlı
    değil.

    Ayna doküman YARATMAK ZORUNDA DEĞİL: `users/{uid}`'yi oturum
    açılışında istemci doğuruyor (`language_sync._firestoreWrite`,
    `fireImmediately` dinleyicisi) ve sunucu tarafında onboarding onayı
    (`consent_service.grant_terms_consent`) da aynı dokümana yazıyor. Yeni
    kullanıcının ilk isteği o doğumun ÖNÜNE geçebilir; o istekte ayna
    yazılmaz, **memo da kurulmaz** ve bir sonraki istek yazar — gecikme
    saniyelerle sınırlı, kalıcı kayıp yok. Bu yüzden "doküman yok" UYARI
    değil `debug`: her yeni kullanıcı için bir kez düşen bir uyarı,
    ileride gerçek bir yazım arızasını arayan kişiyi yanlış ize sokardı.

    Gövdenin TAMAMI koruma altında: havuzda eşzamanlı koşar, budama
    döngüsü sırasında başka bir iş parçacığı sözlüğü değiştirebilir ya da
    `reset_memo()` temizleyebilir. Buradan sızan her hata `core/auth`'un
    genel except'inde geçerli token'ı 401'e çevirir — ayna hiçbir koşulda
    kimliği düşüremez.
    """
    try:
        if not uid or build <= 0 or build_remembered(uid, build, platform):
            return
        client = firestore_client.get_client()
        if client is None:
            return
        ayna = ayna_platformu(platform)
        veri: dict[str, Any] = {"appBuild": int(build)}
        if ayna is not None:
            veri["platform"] = ayna
        try:
            client.collection("users").document(uid).update(veri)
        except Exception as exc:
            if type(exc).__name__ == _DOKUMAN_YOK:
                logger.debug(
                    "Sürüm aynası atlandı (%s): users dokümanı yok — "
                    "silinmiş hesap ya da henüz doğmamış yeni kullanıcı.",
                    uid)
            else:
                logger.warning("Sürüm aynası yazılamadı (%s): %s", uid, exc)
            return
        if len(_build_memo) >= _BUILD_MEMO_PRUNE_AT:
            simdi = _now()
            # Anlık kopya üzerinde: canlı sözlükte dönerken boyu değişirse
            # "dictionary changed size during iteration" fırlar.
            for anahtar, kayit in list(_build_memo.items()):
                if kayit[2] <= simdi:
                    _build_memo.pop(anahtar, None)
        # Platformsuz yazım yalnız appBuild'e dokundu; dokümandaki platform
        # duruyor, memo da onu unutmamalı.
        onceki = _build_memo.get(uid)
        if ayna is None and onceki is not None:
            ayna = onceki[1]
        _build_memo[uid] = (build, ayna, _now() + BUILD_MEMO_TTL)
    except Exception as exc:
        logger.warning("Sürüm aynası yazılamadı (%s): %s", uid, exc)


# --------------------------------------------------------------------------
# Middleware
# --------------------------------------------------------------------------

class AppGateMiddleware(BaseHTTPMiddleware):
    """`/api/v1/` altında `X-App-Build < platformun eşiği` → 426.

    Sıra: OPTIONS → geç (preflight en içteki CORS'a ulaşmalı; ratelimit
    deseni); `/api/v1/` ile BAŞLAMIYORSA → geç (panel `/health`,
    `/health/rag`); muaf önek → geç; build < eşik → 426. Eşik
    `X-Device-Platform`'a göre seçilir (`platform_anahtari`); başlıksız
    istek varsayılan eşiğe düşer.

    426 gövdesi (K6): `detail` yerelleştirilmiş İNSAN metni — ≤34
    istemciler `friendlyError` ile onu olduğu gibi basıyor; makine kodu
    ayrı `code` alanında.
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if (request.method == "OPTIONS"
                or not path.startswith("/api/v1/")
                or path.startswith(EXEMPT_PREFIXES)):
            return await call_next(request)

        platform = request.headers.get(PLATFORM_HEADER)
        min_build = _memo_hit(platform)
        if min_build is None:
            # Memo miss: Firestore okuması bloklar; olay döngüsü durmasın
            # (core/auth doktrini).
            min_build = await run_in_threadpool(current_min_build, platform)
        if min_build <= 0:
            return await call_next(request)

        build = parse_build(request.headers.get(HEADER))
        if build < min_build:
            lang = resolve_language(request.headers.get("accept-language"))
            return JSONResponse(
                status_code=426,
                content={
                    "status": "error",
                    "code": "update_required",
                    "detail": text("update_required", lang),
                    "min_build": min_build,
                },
            )
        return await call_next(request)
