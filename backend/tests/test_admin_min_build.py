"""Zorunlu güncelleme anahtarı — admin uçları (PBZ).

Değişmezler:
- `/admin/min-build` GET/POST admin claim'siz 403.
- Negatif / 100000 üstü eşik 422; gerekçe (≥3 karakter) ZORUNLU.
- K9: `min_build > 0` ise `appBuild >= min_build` olan en az bir kullanıcı
  canlı görülmüş olmalı — yoksa 400 ve doküman DOKUNULMAZ. Yazım hatasıyla
  (350 yerine 35) herkesi kilitlemek böyle imkânsız.
- Sıfır (geri alma) her zaman kabul.
- Başarılı yazım: config/app {minBuild, reason, updatedBy, updatedAt} +
  denetim izi `config.min_build` + memo sıfırlanır → kapı AYNI süreçte
  hemen devreye girer.
- GET: {min_build, env_floor, doc, below_min_live, min_build_ios,
  below_min_live_ios}.
- U29: `platform: "ios"` → `minBuildIos` + kendi gerekçe/yazan/zaman
  alanları; K9 yalnız iOS'ta görülmüş sürümü kabul eder; varsayılan yazım
  ve izi U29 öncesiyle birebir aynı; kapalı küme dışı platform 422.
- U29 şüpheci turu: varsayılan K9 iOS kullanıcısını kanıt SAYMAZ;
  doğrulama yürütülemezse (dizin yok) 503 "doğrulanamadı" — 400
  "görülmedi" değil — ve eşik yine yazılmaz.

Çalıştırma:  .venv\\Scripts\\python.exe -m pytest tests/test_admin_min_build.py -q
"""
from __future__ import annotations

import datetime as dt
import itertools

import pytest
from fastapi.testclient import TestClient

from core import app_gate, config
from main import app

YOL = "/api/v1/admin/min-build"
KAPILI_YOL = "/api/v1/astrology/olmayan-uc"  # kapı geçerse 404, kilitliyse 426


# ---------------------------------------------------------------------------
# Bellek içi sahte Firestore — kullanılan yüzeyler:
# users: where(filter).limit(1).stream(), where(filter).count().get();
# `in` süzgeci U29'un iOS doğrulaması/sayımı için.
# config/app: document().get()/set(merge) · adminAudit: document().set()
# ---------------------------------------------------------------------------

class _Anlik:
    def __init__(self, doc_id, veri):
        self.id = doc_id
        self._veri = veri
        self.exists = veri is not None

    def to_dict(self):
        return dict(self._veri) if self._veri else None


class _Sorgu:
    def __init__(self, satirlar):
        self._satirlar = list(satirlar)

    def where(self, filter=None):
        alan, islem, deger = filter.field_path, filter.op_string, filter.value

        def uyar(v):
            x = v[1].get(alan)
            if x is None:  # alanı olmayan doküman eşitsizliğe girmez
                return False
            if islem == "in":
                return x in deger
            if islem == "==":
                return x == deger
            return {">=": lambda: x >= deger, "<": lambda: x < deger,
                    ">": lambda: x > deger}[islem]()
        return _Sorgu([v for v in self._satirlar if uyar(v)])

    def limit(self, n):
        return _Sorgu(self._satirlar[:n])

    def stream(self):
        return [_Anlik(d, v) for d, v in self._satirlar]

    def count(self):
        adet = len(self._satirlar)

        class _Sonuc:
            def get(self):
                class _Deger:
                    value = adet
                return [[_Deger()]]
        return _Sonuc()


class _Dokuman:
    def __init__(self, depo, yol):
        self._depo = depo
        self._yol = yol

    def get(self):
        return _Anlik(self._yol.rsplit("/", 1)[-1], self._depo.docs.get(self._yol))

    def set(self, veri, merge=False):
        mevcut = dict(self._depo.docs.get(self._yol) or {}) if merge else {}
        mevcut.update(veri)
        self._depo.docs[self._yol] = mevcut


class _Koleksiyon(_Sorgu):
    def __init__(self, depo, ad):
        super().__init__([(y.split("/", 1)[1], v)
                          for y, v in depo.docs.items()
                          if y.startswith(ad + "/") and y.count("/") == 1])
        self._depo = depo
        self._ad = ad

    def document(self, doc_id=None):
        if doc_id is None:
            doc_id = f"oto{next(self._depo.sayac)}"
        return _Dokuman(self._depo, f"{self._ad}/{doc_id}")


class SahteFirestore:
    def __init__(self, docs=None):
        self.docs = dict(docs or {})
        self.sayac = itertools.count(1)

    def collection(self, ad):
        return _Koleksiyon(self, ad)

    def izler(self):
        return [v for k, v in self.docs.items() if k.startswith("adminAudit/")]


@pytest.fixture()
def depo(monkeypatch):
    """Admin claim açık (DEV_ADMIN), env tabanı 0, memo temiz.

    `core.firestore.get_client` TEK yerden patch'lenir; app_gate ve
    api.admin (denetim izi) aynı modül nesnesini kullanıyor."""
    sahte = SahteFirestore()
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: sahte)
    monkeypatch.setattr(config, "DEV_MODE", True)
    monkeypatch.setattr(config, "DEV_ADMIN", True)
    monkeypatch.setattr(config, "MIN_APP_BUILD", 0)
    app_gate.reset_memo()
    yield sahte
    app_gate.reset_memo()


# Kota kovası Authorization özetine bağlı; her test kendi başlığını verir.
# Bozuk Bearer DEV_MODE'da dev-user'a düşer, DEV_ADMIN onu admin yapar.
def _baslik(ad: str, **ek: str) -> dict:
    return {"Authorization": f"Bearer esik-testi-{ad}", **ek}


def test_claim_sart(depo, monkeypatch):
    monkeypatch.setattr(config, "DEV_ADMIN", False)
    with TestClient(app) as client:
        okuma = client.get(YOL, headers=_baslik("claim-get"))
        yazma = client.post(YOL, json={"min_build": 0, "reason": "deneme"},
                            headers=_baslik("claim-post"))
    assert okuma.status_code == 403
    assert yazma.status_code == 403
    assert "config/app" not in depo.docs


@pytest.mark.parametrize("govde", [
    {"min_build": -1, "reason": "geçerli gerekçe"},
    {"min_build": 100001, "reason": "geçerli gerekçe"},
    {"min_build": 0},                       # gerekçe yok
    {"min_build": 0, "reason": "ab"},       # gerekçe kısa
    {"reason": "geçerli gerekçe"},          # eşik yok
])
def test_sema_422(depo, govde):
    with TestClient(app) as client:
        yanit = client.post(YOL, json=govde, headers=_baslik("sema"))
    assert yanit.status_code == 422, govde
    assert "config/app" not in depo.docs
    assert depo.izler() == []


def test_ustunde_kullanici_yoksa_400(depo):
    """K9: 34 görülmüş, 35 hiç görülmemiş → 35 yazılamaz."""
    depo.docs["users/u1"] = {"appBuild": 34}
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 35,
                                       "reason": "1.15.0+35 mağazada"},
                            headers=_baslik("yok"))
    assert yanit.status_code == 400
    assert "cihazda" in yanit.json()["detail"]
    assert "config/app" not in depo.docs
    assert depo.izler() == []
    assert app_gate.current_min_build() == 0


def test_alani_olmayan_kullanici_esigi_dogrulamaz(depo):
    """≤34 istemciler alanı hiç taşımaz; onlar 'görülmüş' sayılamaz."""
    depo.docs["users/u1"] = {"displayName": "eski"}
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 1, "reason": "deneme x"},
                            headers=_baslik("alansiz"))
    assert yanit.status_code == 400


def test_sifir_her_zaman_kabul(depo):
    """Geri alma kilidin önkoşuluna bağlanamaz — kullanıcı hiç yokken de."""
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 0, "reason": "geri alma"},
                            headers=_baslik("sifir"))
    assert yanit.status_code == 200
    assert depo.docs["config/app"]["minBuild"] == 0
    assert [i["action"] for i in depo.izler()] == ["config.min_build"]


def test_yazar_audit_ve_kapi_hemen_devreye_girer(depo):
    depo.docs["users/u1"] = {"appBuild": 34}
    depo.docs["users/u2"] = {"appBuild": 35}
    with TestClient(app) as client:
        # Yazımdan önce kapı kapalı: başlıksız da geçer.
        assert client.get(KAPILI_YOL,
                          headers=_baslik("once")).status_code == 404

        yanit = client.post(YOL, json={"min_build": 35,
                                       "reason": "1.15.0+35 mağazada"},
                            headers=_baslik("yaz"))
        assert yanit.status_code == 200
        govde = yanit.json()
        assert govde["min_build"] == 35
        assert govde["below_min_live"] == 1

        # Memo sıfırlandı: aynı süreçte bir sonraki istek kilitli.
        eski = client.get(KAPILI_YOL,
                          headers=_baslik("sonra-eski", **{"X-App-Build": "34"}))
        yeni = client.get(KAPILI_YOL,
                          headers=_baslik("sonra-yeni", **{"X-App-Build": "35"}))
    assert eski.status_code == 426
    assert yeni.status_code == 404

    dokuman = depo.docs["config/app"]
    assert dokuman["minBuild"] == 35
    assert dokuman["reason"] == "1.15.0+35 mağazada"
    assert dokuman["updatedBy"] == "dev-user"
    assert isinstance(dokuman["updatedAt"], dt.datetime)

    izler = depo.izler()
    assert len(izler) == 1
    assert izler[0]["action"] == "config.min_build"
    assert izler[0]["adminUid"] == "dev-user"
    assert izler[0]["params"] == {"min_build": 35,
                                  "reason": "1.15.0+35 mağazada"}


def test_get_durum(depo, monkeypatch):
    monkeypatch.setattr(config, "MIN_APP_BUILD", 10)
    depo.docs["config/app"] = {"minBuild": 35, "reason": "x", "updatedBy": "a"}
    depo.docs["users/u1"] = {"appBuild": 34}
    depo.docs["users/u2"] = {"appBuild": 35}
    depo.docs["users/u3"] = {"appBuild": 36}
    depo.docs["users/u4"] = {"displayName": "alansız"}
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("durum"))
    assert yanit.status_code == 200
    govde = yanit.json()
    assert govde["min_build"] == 35
    assert govde["env_floor"] == 10
    assert govde["doc"]["minBuild"] == 35
    assert govde["doc"]["reason"] == "x"
    # Alanı olmayan u4 sayılmaz — o adminStats builds.unknown'da.
    assert govde["below_min_live"] == 1


def test_get_esik_kapaliyken(depo):
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("kapali"))
    govde = yanit.json()
    assert govde["min_build"] == 0
    assert govde["doc"] is None
    assert govde["below_min_live"] == 0


def test_env_tabani_dokumandan_buyukse_o_gecerli(depo, monkeypatch):
    """Panel 0 yazsa da env tabanı 40 → etkin eşik 40; yanıt ikisini ayırır."""
    monkeypatch.setattr(config, "MIN_APP_BUILD", 40)
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 0, "reason": "geri alma"},
                            headers=_baslik("taban"))
    govde = yanit.json()
    assert govde["min_build"] == 40
    assert govde["env_floor"] == 40
    assert govde["doc"]["minBuild"] == 0


def test_firestore_yokken_500(depo, monkeypatch):
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: None)
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 0, "reason": "geri alma"},
                            headers=_baslik("fs-yok"))
    assert yanit.status_code == 500


# ---------------------------------------------------------------------------
# U29: iOS eşiği aynı uçtan, ayrı alana
# ---------------------------------------------------------------------------

def test_ios_esigi_kendi_alanina_yazar_android_alanina_dokunmaz(depo):
    depo.docs["config/app"] = {"minBuild": 60, "reason": "android 60",
                               "updatedBy": "a"}
    depo.docs["users/i1"] = {"appBuild": 54, "platform": "iOS"}
    depo.docs["users/a1"] = {"appBuild": 60, "platform": "android"}
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 54, "platform": "ios",
                                       "reason": "iOS 54 App Store'da"},
                            headers=_baslik("ios-yaz"))
        assert yanit.status_code == 200, yanit.text
        govde = yanit.json()
        # Memo sıfırlandı: aynı süreçte iOS 53 kilitli, Android 53'ü
        # Android eşiği (60) kilitliyor, iOS 54 geçiyor.
        ios_53 = client.get(KAPILI_YOL, headers=_baslik(
            "ios53", **{"X-App-Build": "53", "X-Device-Platform": "iOS"}))
        ios_54 = client.get(KAPILI_YOL, headers=_baslik(
            "ios54", **{"X-App-Build": "54", "X-Device-Platform": "iOS"}))
    assert govde["min_build_ios"] == 54
    assert govde["min_build"] == 60
    assert ios_53.status_code == 426
    assert ios_54.status_code == 404

    dokuman = depo.docs["config/app"]
    assert dokuman["minBuildIos"] == 54
    assert dokuman["minBuildIosReason"] == "iOS 54 App Store'da"
    assert dokuman["minBuildIosUpdatedBy"] == "dev-user"
    assert isinstance(dokuman["minBuildIosUpdatedAt"], dt.datetime)
    # Android "son yazım" satırı iOS gerekçesini göstermemeli.
    assert dokuman["minBuild"] == 60
    assert dokuman["reason"] == "android 60"
    assert dokuman["updatedBy"] == "a"

    izler = depo.izler()
    assert [i["action"] for i in izler] == ["config.min_build"]
    assert izler[0]["params"] == {"min_build": 54, "platform": "ios",
                                  "reason": "iOS 54 App Store'da"}


def test_ios_k9_android_kullanicisiyla_gecmez(depo):
    """Android'de 60 görülmüş, iOS'ta görülmemiş: iOS eşiğine 60 yazmak
    her iOS kullanıcısını kilitlerdi (B8: aynı numara uzayı). 400 ve
    doküman dokunulmaz."""
    depo.docs["users/a1"] = {"appBuild": 60, "platform": "android"}
    depo.docs["users/i1"] = {"appBuild": 54, "platform": "iOS"}
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 60, "platform": "ios",
                                       "reason": "yanlış platform"},
                            headers=_baslik("ios-k9"))
    assert yanit.status_code == 400
    assert "iOS" in yanit.json()["detail"]
    assert "config/app" not in depo.docs
    assert depo.izler() == []
    assert app_gate.current_min_build("iOS") == 0


def test_ios_sifir_her_zaman_kabul(depo):
    """Geri alma kilidin önkoşuluna bağlanamaz — iOS kullanıcısı yokken de."""
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 0, "platform": "ios",
                                       "reason": "geri alma"},
                            headers=_baslik("ios-sifir"))
    assert yanit.status_code == 200
    assert depo.docs["config/app"]["minBuildIos"] == 0
    assert "minBuild" not in depo.docs["config/app"]


@pytest.mark.parametrize("platform", ["iso", "iOS", "IOS", "web", "", 5])
def test_kapali_kume_disi_platform_422(depo, platform):
    """Serbest dizge olsaydı "iso" sessizce varsayılana düşer ve operatör
    iOS sandığı eşiği ANDROID'e yazardı."""
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 0, "platform": platform,
                                       "reason": "geri alma"},
                            headers=_baslik(f"pf-{platform}"))
    assert yanit.status_code == 422, platform
    assert "config/app" not in depo.docs


def test_android_platformu_varsayilan_yolla_ayni(depo):
    """`platform: "android"` U29 öncesindeki yazımın aynısı: `minBuild` +
    ortak gerekçe alanları, iz parametreleri platformsuz."""
    depo.docs["users/u1"] = {"appBuild": 35, "platform": "android"}
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 35, "platform": "android",
                                       "reason": "1.15.0+35 mağazada"},
                            headers=_baslik("android-acik"))
    assert yanit.status_code == 200
    dokuman = depo.docs["config/app"]
    assert dokuman["minBuild"] == 35
    assert dokuman["reason"] == "1.15.0+35 mağazada"
    assert "minBuildIos" not in dokuman
    assert depo.izler()[0]["params"] == {"min_build": 35,
                                         "reason": "1.15.0+35 mağazada"}


def test_get_ios_alanlari_ve_varsayilan_sayi_iosu_saymaz(depo):
    depo.docs["config/app"] = {"minBuild": 60, "minBuildIos": 54}
    depo.docs["users/a1"] = {"appBuild": 50, "platform": "android"}
    depo.docs["users/a2"] = {"appBuild": 50}             # platform bilinmiyor
    depo.docs["users/i1"] = {"appBuild": 50, "platform": "iOS"}
    depo.docs["users/i2"] = {"appBuild": 54, "platform": "iOS"}
    with TestClient(app) as client:
        govde = client.get(YOL, headers=_baslik("get-ios")).json()
    assert govde["min_build"] == 60
    assert govde["min_build_ios"] == 54
    assert govde["below_min_live"] == 2        # a1 + a2; i1 iOS eşiğinde
    assert govde["below_min_live_ios"] == 1    # i1


def test_get_ios_esigi_kapaliyken_sayim_yok(depo):
    with TestClient(app) as client:
        govde = client.get(YOL, headers=_baslik("get-ios-kapali")).json()
    assert govde["min_build_ios"] == 0
    assert govde["below_min_live_ios"] == 0


# ---------------------------------------------------------------------------
# U29 şüpheci turu: varsayılan K9 iOS'u saymaz · doğrulanamayan 503
# ---------------------------------------------------------------------------

def test_android_k9_ios_kullanicisiyla_gecmez(depo):
    """U29'un ters yönü: iPad'de 55 açıldı, Play'de 55 yok. iOS kullanıcısı
    Android eşiğine kanıt sayılsaydı 55 yazılır ve her Android kullanıcısı
    mağazada olmayan pakete kilitlenirdi. 400, doküman dokunulmaz; aynı
    sürüm iOS eşiğine yazılabilir."""
    depo.docs["users/i1"] = {"appBuild": 55, "platform": "iOS"}
    depo.docs["users/a1"] = {"appBuild": 54, "platform": "android"}
    with TestClient(app) as client:
        android = client.post(YOL, json={"min_build": 55,
                                         "reason": "iPad'de görüldü"},
                              headers=_baslik("ters-android"))
        assert android.status_code == 400
        assert "Android cihazda" in android.json()["detail"]
        assert "config/app" not in depo.docs
        assert depo.izler() == []
        ios = client.post(YOL, json={"min_build": 55, "platform": "ios",
                                     "reason": "iPad'de görüldü"},
                          headers=_baslik("ters-ios"))
    assert ios.status_code == 200
    dokuman = depo.docs["config/app"]
    assert dokuman["minBuildIos"] == 55
    assert "minBuild" not in dokuman


def test_android_k9_platformu_kaydedilmemis_profili_kanit_sayar_ve_soyler(
        depo):
    """U29'a kadar sürüm aynası platform yazmıyordu; alanı yalnız
    `device._claim` ücretli abonenin cihaz kaydında (ilk sahiplenme ya da
    devir) yazıyordu ve alan sonra silinmiyordu. Cihaz kaydı (ücretli
    abonelikte) hiç yazılmamış hesapların o dönemki profilleri platformsuz
    (koddan; üretim sayılmadı) ve varsayılan (Android) K9'da kanıt SAYILIR — bilerek
    (kapıda da başlıksız istek varsayılan eşiğe düşüyor). Ama o dönemde
    bir iOS cihazda açılan sürüm de platformsuz yazılmış olabilir; operatör
    "iOS dışında biri görüldü"nün bunu kapsadığını bilmeli. Davranış
    kalır, 400 metni kuralı açıkça söyler."""
    kural = "platformu kaydedilmemiş profiller Android kanıtı sayılır"
    depo.docs["users/i1"] = {"appBuild": 56, "platform": "iOS"}
    with TestClient(app) as client:
        red = client.post(YOL, json={"min_build": 56,
                                     "reason": "kural testi"},
                          headers=_baslik("kayitsiz-red"))
        assert red.status_code == 400
        assert kural in red.json()["detail"]
        assert "config/app" not in depo.docs
        depo.docs["users/u1"] = {"appBuild": 56}     # platform alanı yok
        kabul = client.post(YOL, json={"min_build": 56,
                                       "reason": "kural testi"},
                            headers=_baslik("kayitsiz-kabul"))
    assert kabul.status_code == 200, kabul.text
    assert depo.docs["config/app"]["minBuild"] == 56


class FailedPrecondition(Exception):
    """`google.api_core.exceptions.FailedPrecondition`'ın adaşı: bileşik
    dizin yokken ya da derlenirken Firestore'un verdiği yanıt."""


class _PatlayanSorgu:
    """Yürütüldüğü an dizin hatası verir (gerçek Firestore da hatayı
    sorgu kurulurken değil çalışırken verir)."""

    def where(self, filter=None):
        return self

    def limit(self, n):
        return self

    def stream(self):
        raise FailedPrecondition("The query requires an index.")

    def count(self):
        class _Sonuc:
            def get(self_inner):
                raise FailedPrecondition("The query requires an index.")
        return _Sonuc()


def _dizinsiz(depo, monkeypatch):
    """users koleksiyonunda `platform in` süzgeci taşıyan her sorgu düşer
    — (platform, appBuild) bileşik dizini yok."""
    asil = SahteFirestore.collection

    class _Kol:
        def __init__(self, ic):
            self._ic = ic

        def where(self, filter=None):
            if filter.field_path == "platform" and filter.op_string == "in":
                return _PatlayanSorgu()
            return self._ic.where(filter=filter)

        def document(self, doc_id=None):
            return self._ic.document(doc_id)

    monkeypatch.setattr(
        depo, "collection",
        lambda ad: _Kol(asil(depo, ad)) if ad == "users" else asil(depo, ad))


@pytest.mark.parametrize("platform", ["ios", None])
def test_dogrulanamayinca_503_ve_esik_yazilmaz(depo, monkeypatch, platform):
    """Sorgu düştü (dizin yok/derleniyor): eskiden False → 400 "eşiğin
    üstünde kimse görülmedi — önce cihazda aç" deniyordu; sürüm cihazda
    açıkken operatör yanlış işe yollanıyordu. Şimdi 503 + dizin ipucu;
    eşik YİNE yazılmaz, iz düşmez (kapalı başarısızlık korunur).
    Varsayılan yolda dizine yalnız örneklemin tamamı iOS iken gidilir —
    bu kurulum tam o durum."""
    for n in range(app_gate.K9_ORNEKLEM):
        depo.docs[f"users/i{n:03d}"] = {"appBuild": 55, "platform": "iOS"}
    depo.docs["users/z"] = {"appBuild": 60}
    _dizinsiz(depo, monkeypatch)
    govde = {"min_build": 55, "reason": "dizin testi"}
    if platform:
        govde["platform"] = platform
    with TestClient(app) as client:
        yanit = client.post(YOL, json=govde,
                            headers=_baslik(f"dizinsiz-{platform}"))
    assert yanit.status_code == 503, yanit.text
    detay = yanit.json()["detail"]
    assert "doğrulanamadı" in detay
    assert "Veritabanı dizinleri" in detay
    assert "görülmedi" not in detay
    assert "config/app" not in depo.docs
    assert depo.izler() == []
    app_gate.reset_memo()
    assert app_gate.current_min_build() == 0
    assert app_gate.current_min_build("ios") == 0


def test_dizin_yokken_varsayilan_dogrulama_orneklemle_yazar(depo,
                                                           monkeypatch):
    """Dizin bağımlılığı en azda: eşiğin üstünde iOS dışında biri örneklemde
    görülüyorsa Android eşiği dizinsiz de yazılır."""
    depo.docs["users/a1"] = {"appBuild": 55, "platform": "android"}
    depo.docs["users/i1"] = {"appBuild": 56, "platform": "iOS"}
    _dizinsiz(depo, monkeypatch)
    with TestClient(app) as client:
        yanit = client.post(YOL, json={"min_build": 55,
                                       "reason": "Play'de 55"},
                            headers=_baslik("dizinsiz-yazar"))
    assert yanit.status_code == 200, yanit.text
    assert depo.docs["config/app"]["minBuild"] == 55
    # Sayım dizine bağlı: ölçülemedi → None (panelde "—"), 0 DEĞİL.
    assert yanit.json()["below_min_live"] is None
