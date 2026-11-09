"""Zorunlu güncelleme kapısı (PBZ): sunucu zorlaması + sıcak anahtar.

Değişmezler:
- `/api/v1/` altında `X-App-Build < eşik` → 426; eşit/yeni geçer.
- Başlık YOK → build 0 → eşik > 0 iken 426 (K7); eşik 0 → herkes geçer.
- Muaf önekler ve `/api/v1/` dışı yollar başlıksız da geçer; OPTIONS geçer.
- Eşik = max(env, `config/app.minBuild`); Firestore yok/bozuk → env;
  okuma HİÇ fırlatmaz.
- 60 s süreç içi memo — `core/cache` DEĞİL (K8).
- 426 gövdesi: `code` + yerelleştirilmiş `detail` + `min_build` (K6).
- 426'lar kotaya tabi (RateLimit, AppGate'in dışında).
- Hermetiklik pini (tests/conftest.py): Firestore sahtelenmemişken eşik 0.
- `remember_build` HİÇ fırlatmaz — ayna best-effort, kimliği düşüremez.
- U29: eşik PLATFORM BAŞINA. `X-Device-Platform: ios` (harf duyarsız) →
  `config/app.minBuildIos` (yoksa 0, env tabanı uygulanmaz); başlıksız,
  `android` ve tanınmayan değer → U29 öncesinin birebir aynısı. Sürüm
  aynası platformu da yazar; iOS doğrulaması/sayımı ona göre süzer ve
  bileşik dizin yokken KAPALI başarısız olur.

Çalıştırma:  .venv\\Scripts\\python.exe -m pytest tests/test_app_gate.py -q
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core import app_gate, cache, config
from core.messages import text
from main import app

#: Kapı yönlendirme ÖNCESİ koşar: var olmayan uç geçerse 404, kilitliyse 426.
YOL = "/api/v1/astrology/olmayan-uc"


# ---------------------------------------------------------------------------
# Bellek içi sahte Firestore — app_gate'in kullandığı yüzey:
# collection().document().get()/set()
# ---------------------------------------------------------------------------

class _Anlik:
    def __init__(self, veri):
        self._veri = veri

    @property
    def exists(self):
        return self._veri is not None

    def to_dict(self):
        return dict(self._veri) if self._veri else {}


class NotFound(Exception):
    """Firestore'un var olmayan dokümana `update` yazımına verdiği yanıt.

    Sınıf ADI gerçeğiyle (`google.api_core.exceptions.NotFound`) birebir:
    `app_gate._DOKUMAN_YOK` sembole değil ADA bakıyor, bu sahte de o
    sözleşmeyi sınıyor.
    """


class _Dokuman:
    def __init__(self, depo, yol):
        self._depo = depo
        self._yol = yol

    def get(self):
        self._depo.okuma += 1
        return _Anlik(self._depo.docs.get(self._yol))

    def set(self, veri, merge=False):
        mevcut = dict(self._depo.docs.get(self._yol) or {}) if merge else {}
        mevcut.update(veri)
        self._depo.docs[self._yol] = mevcut

    def update(self, veri):
        """Gerçek Firestore gibi: doküman YOKSA yazmaz, NotFound fırlatır.

        Bu sadakat B9'un bekçisi — `set` semantiğiyle taklit edilse
        dirilme testte görünmez olurdu.
        """
        if self._yol not in self._depo.docs:
            raise NotFound(f"Doküman yok: {self._yol}")
        mevcut = dict(self._depo.docs[self._yol])
        mevcut.update(veri)
        self._depo.docs[self._yol] = mevcut


class _Koleksiyon:
    def __init__(self, depo, ad):
        self._depo = depo
        self._ad = ad

    def document(self, ad):
        return _Dokuman(self._depo, f"{self._ad}/{ad}")


class SahteFirestore:
    def __init__(self, docs=None):
        self.docs = dict(docs or {})
        self.okuma = 0

    def collection(self, ad):
        return _Koleksiyon(self, ad)


class _BozukFirestore:
    """İstemci var ama her erişim patlıyor (ağ/izin)."""

    def collection(self, ad):
        raise RuntimeError("Firestore düştü")


@pytest.fixture(autouse=True)
def temiz_memo():
    app_gate.reset_memo()
    yield
    app_gate.reset_memo()


@pytest.fixture()
def esik(monkeypatch):
    """config/app.minBuild = 35, env tabanı 0."""
    depo = SahteFirestore({"config/app": {"minBuild": 35}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    monkeypatch.setattr(config, "MIN_APP_BUILD", 0)
    return depo


# Kota anahtarı Authorization başlığının özeti; her test KENDİ başlığını
# verir ki kovalar ayrılsın (test_hardening deseni).
def _baslik(ad: str, build: int | str | None = None, **ek: str) -> dict:
    h = {"Authorization": f"Bearer kapi-testi-{ad}"}
    if build is not None:
        h["X-App-Build"] = str(build)
    h.update(ek)
    return h


# ---------------------------------------------------------------------------
# Kapı
# ---------------------------------------------------------------------------

def test_eski_build_426(esik):
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("eski", 34))
    assert yanit.status_code == 426


def test_esit_ve_yeni_build_gecer(esik):
    with TestClient(app) as client:
        esit = client.get(YOL, headers=_baslik("esit", 35))
        yeni = client.get(YOL, headers=_baslik("yeni", 36))
    assert esit.status_code == 404, "eşit build kapıdan geçmeli"
    assert yeni.status_code == 404


def test_basliksiz_istek_esik_acikken_426(esik):
    """K7: başlık yoksa build 0 sayılır — açık oturumdaki ≤34 da kilitlenir."""
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("basliksiz"))
    assert yanit.status_code == 426


def test_basliksiz_istek_esik_sifirken_gecer(esik):
    esik.docs["config/app"] = {"minBuild": 0}
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("sifir"))
    assert yanit.status_code == 404


@pytest.mark.parametrize("bozuk", ["abc", "-3", "35abc", "", "35.0"])
def test_bozuk_baslik_sifir_sayilir(esik, bozuk):
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("bozuk-" + bozuk, bozuk))
    assert yanit.status_code == 426, bozuk


@pytest.mark.parametrize("yol", [
    "/api/v1/config/app",           # eşiğin kendisi — kilitli istemci de okur
    "/api/v1/admin/stats",          # panel (tarayıcı, versionCode yok)
    "/api/v1/billing/revenuecat",   # RevenueCat webhook
    "/api/v1/notify/run",           # Cloud Scheduler
    "/api/v1/maintenance/cleanup",  # Cloud Scheduler
    "/health",                      # /api/v1/ dışı — panel çağırıyor
    "/healthz",
    "/",
])
def test_muaf_yollar_basliksiz_gecer(esik, yol):
    with TestClient(app) as client:
        muaf = client.get(yol, headers=_baslik("muaf-" + yol))
        kontrol = client.get(YOL, headers=_baslik("muaf-kontrol-" + yol))
    assert muaf.status_code != 426, yol
    # Pozitif kontrol: aynı koşulda muaf olmayan yol kilitli.
    assert kontrol.status_code == 426


def test_options_preflight_gecer(esik):
    """Preflight en içteki CORS'a ulaşmalı; kapı OPTIONS'a bakmaz."""
    with TestClient(app) as client:
        yanit = client.options(YOL, headers={
            "Origin": "http://localhost",
            "Access-Control-Request-Method": "GET",
        })
    assert yanit.status_code == 200
    assert "access-control-allow-origin" in yanit.headers


def test_426_kotaya_tabi(esik):
    """Sıra: RateLimit → AppGate. 426'lar kotayı yer; kapı dışarıda olsaydı
    kimliksiz sel sonsuz 426 alırdı ve kota hiç işlemezdi."""
    with TestClient(app) as client:
        for _ in range(60):
            yanit = client.get(YOL, headers=_baslik("kota", 1))
            assert yanit.status_code == 426
        yanit = client.get(YOL, headers=_baslik("kota", 1))
    assert yanit.status_code == 429


# ---------------------------------------------------------------------------
# Eşik kaynağı: env tabanı + doküman
# ---------------------------------------------------------------------------

def test_dokuman_env_tabanini_gecer(esik, monkeypatch):
    monkeypatch.setattr(config, "MIN_APP_BUILD", 10)
    assert app_gate.current_min_build() == 35
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("dok-env", 20))
    assert yanit.status_code == 426


def test_env_dokumani_gecer(esik, monkeypatch):
    """Env yalnız TABAN: dokümandan büyükse o geçerli (panel 0 yazsa da)."""
    monkeypatch.setattr(config, "MIN_APP_BUILD", 40)
    assert app_gate.current_min_build() == 40
    with TestClient(app) as client:
        kilit = client.get(YOL, headers=_baslik("env-dok-a", 35))
        gecer = client.get(YOL, headers=_baslik("env-dok-b", 40))
    assert kilit.status_code == 426
    assert gecer.status_code == 404


def test_firestore_yokken_env(monkeypatch):
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: None)
    monkeypatch.setattr(config, "MIN_APP_BUILD", 7)
    assert app_gate.current_min_build() == 7


def test_firestore_dusunce_env_ve_firlatmaz(monkeypatch):
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _BozukFirestore())
    monkeypatch.setattr(config, "MIN_APP_BUILD", 7)
    assert app_gate.current_min_build() == 7
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("dusen", 7))
    assert yanit.status_code == 404, "kapı Firestore düştü diye isteği düşüremez"


@pytest.mark.parametrize("dokuman", [
    {"minBuild": "abc"}, {"minBuild": -5}, {"minBuild": None}, {},
    {"minBuild": "35.0"}, {"minBuild": True},
])
def test_bozuk_dokuman_yok_sayilir(monkeypatch, dokuman):
    depo = SahteFirestore({"config/app": dokuman})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    monkeypatch.setattr(config, "MIN_APP_BUILD", 3)
    assert app_gate.current_min_build() == 3, dokuman


def test_parse_build():
    assert app_gate.parse_build(None) == 0
    assert app_gate.parse_build("35") == 35
    assert app_gate.parse_build(" 35 ") == 35
    assert app_gate.parse_build(35) == 35
    assert app_gate.parse_build("-1") == 0
    assert app_gate.parse_build("x") == 0
    assert app_gate.parse_build(True) == 0


# ---------------------------------------------------------------------------
# Memo
# ---------------------------------------------------------------------------

def test_memo_60_saniye(esik, monkeypatch):
    saat = [1000.0]
    monkeypatch.setattr(app_gate, "_now", lambda: saat[0])

    assert app_gate.current_min_build() == 35
    assert esik.okuma == 1
    esik.docs["config/app"] = {"minBuild": 50}

    for _ in range(5):
        assert app_gate.current_min_build() == 35
    assert esik.okuma == 1, "memo varken Firestore'a gidilmemeli"

    saat[0] += 59
    assert app_gate.current_min_build() == 35
    saat[0] += 2
    assert app_gate.current_min_build() == 50
    assert esik.okuma == 2


def test_memo_reset_yeni_degeri_hemen_gorur(esik):
    assert app_gate.current_min_build() == 35
    esik.docs["config/app"] = {"minBuild": 36}
    app_gate.reset_memo()
    assert app_gate.current_min_build() == 36


def test_memo_hata_yolunda_da_kurulur(monkeypatch):
    """Düşen Firestore her istekte yeniden yoklanmaz."""
    sayac = {"n": 0}

    def dusen():
        sayac["n"] += 1
        raise RuntimeError("Firestore düştü")

    class _Depo:
        def collection(self, ad):
            dusen()

    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: _Depo())
    monkeypatch.setattr(config, "MIN_APP_BUILD", 0)
    for _ in range(5):
        assert app_gate.current_min_build() == 0
    assert sayac["n"] == 1


def test_memo_core_cache_kullanmaz(esik, monkeypatch):
    """K8: core/cache kalıcı katmana da yazar — bir okuma okuma+yazma olurdu."""
    def yasak(*a, **k):
        raise AssertionError("app_gate core.cache'e dokunmamalı")

    monkeypatch.setattr(cache, "get", yasak)
    monkeypatch.setattr(cache, "set", yasak)
    assert app_gate.current_min_build() == 35
    assert app_gate.current_min_build() == 35


# ---------------------------------------------------------------------------
# 426 gövdesi
# ---------------------------------------------------------------------------

def test_426_govdesi_dil_ve_min_build(esik):
    with TestClient(app) as client:
        en = client.get(YOL, headers=_baslik("govde-en", 34,
                                             **{"Accept-Language": "en-GB"}))
        tr = client.get(YOL, headers=_baslik("govde-tr", 34))
    for yanit in (en, tr):
        assert yanit.status_code == 426
        govde = yanit.json()
        assert govde["status"] == "error"
        assert govde["code"] == "update_required"
        assert govde["min_build"] == 35
    assert en.json()["detail"] == text("update_required", "en")
    assert tr.json()["detail"] == text("update_required", "tr")
    # K6: ≤34 istemci detail'i olduğu gibi basıyor — ham kod orada olmamalı.
    assert "update_required" not in tr.json()["detail"]


# ---------------------------------------------------------------------------
# Hermetiklik pini (tests/conftest.py)
# ---------------------------------------------------------------------------

def test_pin_get_client_URETIME_ULASMAZ():
    """conftest `firestore_hermetik`: `get_client` varsayilan olarak None.

    ⚠️ Bu bekci bir VARSAYIMLA degil KANITLA kondu. 2026-09-18'de uretim
    `rhytoai` projesinde `users/dev-user` dokumani bulundu ve icinde o gun
    yazilmis bir `termsConsent` vardi; `dev-user` DEV_MODE'un uid'i ve
    `RYTHO_DEV_MODE` varsayilani "1". Yani bir kosu gercek Firestore'a
    ULASMISTI. Pin konduktan sonra tam takimin suresi 214 sn'den 83 sn'ye
    dustu -- sizinti hem gercekti hem yayginmis.

    `kapi_hermetik` yalniz ESIK OKUMASINI koruyordu; bu pin `get_client`in
    KENDISINI kapatiyor.
    """
    from core import firestore as fc

    assert fc.get_client() is None, (
        "test Firestore istemcisi aliyor: ADC'li makinede bu URETIM "
        "projesidir ve yazim gercek veriye gider")


def test_pin_firestore_sahtelenmemisken_esik_sifir(monkeypatch):
    """conftest `kapi_hermetik`: `get_client` gerçek kurucuyken doküman
    OKUNMAZ, eşik 0. Üretimde `config/app.minBuild` = 40 yazılsa bile
    ADC'li makinede kapıyı düşünmeyen başlıksız istekler geçmeli — yoksa
    panelden eşik yazıldığı an paketin tamamı 426 ile düşerdi. "Gerçek
    doküman 40 der" durumu `read_doc` seviyesinde kurulur (istemci
    dokunulmaz kalır): pin olmasa okuma yolu 40 döner, test kızarır."""
    okumalar = {"n": 0}

    def dokuman_40():
        okumalar["n"] += 1
        return {"minBuild": 40}

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(app_gate, "read_doc", dokuman_40)
        assert app_gate.current_min_build() == 0
        assert okumalar["n"] == 0, "pin varken doküman hiç okunmamalı"
        with TestClient(app) as client:
            yanit = client.get(YOL, headers=_baslik("pin-basliksiz"))
        assert yanit.status_code == 404

    # Çıkış yolu: istemci sahtelenince pin kalkar, aynı doküman kilitler —
    # kapı testleri gerçek mantığı böyle çalıştırır.
    app_gate.reset_memo()
    depo = SahteFirestore({"config/app": {"minBuild": 40}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.current_min_build() == 40
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_baslik("pin-kontrol"))
    assert yanit.status_code == 426


# ---------------------------------------------------------------------------
# Sürüm aynası: remember_build hiç fırlatmaz
# ---------------------------------------------------------------------------

def test_remember_build_yazim_dusunce_firlatmaz_memo_kurmaz(monkeypatch):
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _BozukFirestore())
    assert app_gate.remember_build("u1", 35) is None
    assert not app_gate.build_remembered("u1", 35), \
        "düşen yazım memo kurmamalı; sonraki istek yeniden dener"

    depo = SahteFirestore({"users/u1": {"language": "tr"}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.remember_build("u1", 35) is None
    assert depo.docs["users/u1"] == {"language": "tr", "appBuild": 35}
    assert app_gate.build_remembered("u1", 35)


# ---------------------------------------------------------------------------
# B9: ayna silinmiş hesabı DİRİLTMEZ (ölçüldü 2026-09-18, üretimde)
# ---------------------------------------------------------------------------

def test_remember_build_dokuman_yoksa_YARATMAZ(monkeypatch):
    """Bulgu B9'un çekirdeği.

    `delete_account` `users/{uid}`'yi siliyor ama kimlik jetonu bir saate
    kadar geçerli kalıyor. O pencerede gelen tek kimlikli istek buradan
    geçiyor; yazım `set(merge=True)` olduğu sürece dokümanı
    `{appBuild: N}` iskeletiyle GERİ getiriyordu — üretimde ölçülen yetim
    dokümanların dördü tam böyleydi.
    """
    depo = SahteFirestore()
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.remember_build("silinmis-uid", 46) is None
    assert depo.docs == {}, "silinmiş hesap aynayla dirildi"


def test_remember_build_dokuman_yoksa_memo_kurmaz_sonra_yazar(monkeypatch):
    """Yeni kullanıcı SESSİZCE kaybolmamalı.

    `users/{uid}` oturum açılışında istemcide doğuyor; ilk kimlikli istek
    o doğumun önüne geçebilir. Ayna o istekte yazmaz ama memo da KURMAZ —
    doküman doğduktan sonraki ilk istek yazar. Bu iki koşul birlikte
    olmasa düzeltme sessiz bir gerilemeye dönerdi: 24 saat boyunca hiçbir
    yazım denenmez ve panelin sürüm kırılımı yeni kullanıcıyı hiç görmez.
    """
    depo = SahteFirestore()
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    app_gate.remember_build("yeni", 46)
    assert not app_gate.build_remembered("yeni", 46)

    # İstemci dokümanı doğurdu (language_sync._firestoreWrite).
    depo.docs["users/yeni"] = {"language": "tr"}
    app_gate.remember_build("yeni", 46)
    assert depo.docs["users/yeni"]["appBuild"] == 46
    assert app_gate.build_remembered("yeni", 46)


def test_remember_build_memo_budamasi_dusse_de_firlatmaz(monkeypatch):
    """Havuzda eşzamanlı koşar: budama sırasında başka bir iş parçacığı
    sözlüğü değiştirir ("dictionary changed size during iteration") ya da
    `reset_memo()` temizler. Sızarsa core/auth'un genel except'i geçerli
    token'ı 401'e çevirir. Sözlüğün `items()`'ı patlatılır; yazım yapılmış
    olmalı, çağrı None dönmeli."""
    class _KaypakMemo(dict):
        def items(self):
            raise RuntimeError("dictionary changed size during iteration")

    depo = SahteFirestore({"users/u1": {}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    monkeypatch.setattr(app_gate, "_BUILD_MEMO_PRUNE_AT", 1)
    monkeypatch.setattr(app_gate, "_build_memo",
                        _KaypakMemo({"u0": (35, 0.0)}))
    assert app_gate.remember_build("u1", 35) is None
    assert depo.docs["users/u1"] == {"appBuild": 35}


def test_remember_build_budama_suresi_dolanlari_atar(monkeypatch):
    """Budama anlık kopya üzerinde döner: süresi dolan atılır, taze kalır."""
    saat = [1000.0]
    monkeypatch.setattr(app_gate, "_now", lambda: saat[0])
    # Dokümanlar VAR: ayna artık `update` kullanıyor ve yoksa yazmaz (B9).
    depo = SahteFirestore({"users/eski": {}, "users/taze": {},
                           "users/yeni": {}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    monkeypatch.setattr(app_gate, "_BUILD_MEMO_PRUNE_AT", 2)

    app_gate.remember_build("eski", 35)
    saat[0] += app_gate.BUILD_MEMO_TTL + 1
    app_gate.remember_build("taze", 35)
    app_gate.remember_build("yeni", 35)      # boy 2 → budama
    assert set(app_gate._build_memo) == {"taze", "yeni"}
    assert app_gate.build_remembered("taze", 35)
    assert app_gate.build_remembered("yeni", 35)


# ---------------------------------------------------------------------------
# Altyapı bekçileri: rules + deploy betiği (test_face_consent deseni)
# ---------------------------------------------------------------------------

def _repo_dosyasi(*parcalar: str) -> str:
    from pathlib import Path
    return (Path(__file__).resolve().parent.parent.parent
            .joinpath(*parcalar)).read_text(encoding="utf-8")


def test_rules_appbuild_listede_ve_degismez():
    """K10: `appBuild` sunucu yazımlı ama `hasOnly` listesinde OLMALI —
    yoksa 35'in ilk kimlikli isteğinden sonra istemcinin TÜM profil
    yazımları permission-denied ile düşer (platform/faceConsent vakası;
    motor merge'de SONUÇ dokümana bakar). Ve DEĞİŞMEZ olmalı — yoksa
    istemci sürümünü sahteler, K9 doğrulaması ve "eşiğin altında" sayımı
    istemcinin insafına kalır."""
    kurallar = _repo_dosyasi("infra", "firestore.rules")
    bas = kurallar.index("match /users/{uid}")
    liste_son = kurallar.index("]);", bas)
    assert "'appBuild'" in kurallar[bas:liste_son], (
        "appBuild hasOnly listesinde değil; sunucu aynayı yazınca "
        "istemcinin merge yazımları düşer.")
    # AD-turu: `appBuildDegismedi()` sunucu yazımlı alanların ortak
    # bekçisi `sunucuAlanlariDegismedi()` içine genelleşti — değişmez aynı.
    assert "function sunucuAlanlariDegismedi()" in kurallar, (
        "değişmezlik yardımcısı yok.")
    assert "sunucuAlaniDegismedi('appBuild')" in kurallar, (
        "appBuild ortak bekçide listelenmiyor.")
    kural_son = kurallar.index("allow delete", bas)
    assert "sunucuAlanlariDegismedi()" in kurallar[bas:kural_son], (
        "yardımcı tanımlı ama users/{uid} kuralında çağrılmıyor.")
    assert ("request.resource.data[alan] == resource.data[alan]"
            in kurallar), "değişmezlik eşitlik ile kurulmamış."


def _kurallar_yorumsuz() -> str:
    """Kural dosyası, yorumları atılmış ve boşlukları teke inmiş.

    test_engelleme'deki tek geçişin aynısı (depo deseni: her bekçi kendi
    kopyasını taşır). Yorum atılmazsa korumayı ANLATAN yorum — bu dosyada
    `sunucuAlaniDegismedi('platform')` yorumda da geçebilir — koruma
    silinse bile bekçiyi geçirirdi (CLAUDE.md §5).
    """
    import re
    metin = _repo_dosyasi("infra", "firestore.rules")
    metin = re.sub(r"//[^\n]*|/\*.*?\*/", " ", metin, flags=re.S)
    return " ".join(metin.split())


@pytest.mark.parametrize("baslik", ["iOS", "android"])
def test_rules_surum_aynasinin_her_alani_sunucu_alani_platform_dahil(
        monkeypatch, baslik):
    """`platform` sunucu alanı: sürüm aynası (`remember_build`) onu
    `appBuild` ile ÇİFT yazıyor ve K9 doğrulaması + "eşiğin altında"
    sayımı çifti okuyor. Alan `hasOnly` listesindeydi ama
    `sunucuAlanlariDegismedi()`de YOKTU: kimlikli kullanıcı kendi
    profilindeki platformu SDK ile değiştirebiliyordu — iOS'ta gördüğü
    sürümü "android" yazıp Android eşiğinin K9 kanıtı yapabilir, ya da iOS
    sayımına girip çıkabilirdi. `appBuild` aynı sebeple değişmezdi; çiftin
    yarısı korunuyordu.

    Alan listesi elle sayılmaz, aynanın GERÇEK yazımından okunur: aynaya
    yeni bir alan eklenip kurala girmezse bu test kızarır."""
    import re
    depo = SahteFirestore({"users/u1": {}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    app_gate.remember_build("u1", 54, baslik)
    yazilan = set(depo.docs["users/u1"])
    # Tanık: ayna platformu gerçekten yazıyor — boş küme bekçiyi kör
    # bırakırdı.
    assert {"appBuild", "platform"} <= yazilan

    kurallar = _kurallar_yorumsuz()
    bas = kurallar.index("function sunucuAlanlariDegismedi()")
    govde = kurallar[kurallar.index("{", bas) + 1:kurallar.index("}", bas)]
    degismez = set(re.findall(
        r"sunucuAlaniDegismedi\(\s*['\"](\w+)['\"]\s*\)", govde))
    assert yazilan - degismez == set(), (
        "sürüm aynasının yazdığı alan istemciye açık: "
        f"{sorted(yazilan - degismez)}")

    kullanici = kurallar.index("match /users/{uid}")
    liste_bas = kurallar.index("hasOnly([", kullanici)
    liste = kurallar[liste_bas:kurallar.index("])", liste_bas)]
    for alan in yazilan:
        # Listede olmazsa istemcinin merge yazımları düşer (KT1).
        assert re.search(rf"['\"]{alan}['\"]", liste), alan
    kural = kurallar[kullanici:kurallar.index("allow delete", kullanici)]
    assert "sunucuAlanlariDegismedi()" in kural


def test_rules_sunucu_alanlari_yalniz_VE_ile_baglanir():
    """Ad bekçisi bağlacı görmüyordu: `&& sunucuAlaniDegismedi('platform')`
    `||` yapılınca kural dosyasını okuyan yedi test dosyası yeşil kaldı,
    oysa öncelik yüzünden zincir `appBuild değişmedi || (…)` olur ve
    appBuild'e dokunmayan her yazımda plan, authDisabled, platform dahil
    bütün sunucu alanları istemciye açılır (doğrulayıcı emülatörde ölçtü,
    2026-11-09). Gövdeden çağrılar atılınca geriye yalnız `return`, `&&`
    ve `;` kalmalı — `||`, `!` ya da `true` sızması kızarır."""
    import re
    kurallar = _kurallar_yorumsuz()
    bas = kurallar.index("function sunucuAlanlariDegismedi()")
    govde = kurallar[kurallar.index("{", bas) + 1:kurallar.index("}", bas)]
    cagrilar = re.findall(
        r"sunucuAlaniDegismedi\(\s*['\"]\w+['\"]\s*\)", govde)
    # Tanık: çağrılar gerçekten bulundu — boş liste bekçiyi kör bırakırdı.
    assert len(cagrilar) >= 9, cagrilar
    kalan = re.sub(
        r"sunucuAlaniDegismedi\(\s*['\"]\w+['\"]\s*\)", "", govde)
    kalan = re.sub(r"\s+", " ", kalan).strip()
    assert kalan == "return " + " ".join(["&&"] * (len(cagrilar) - 1)) + " ;", (
        f"sunucu alanı zincirinde && dışında bağlaç: {kalan!r}")


def test_deploy_betigi_min_build_envini_yazmaz():
    """Sıcak anahtarın varlık sebebi: `--set-env-vars` içindeki
    `RYTHO_MIN_BUILD=0` her deploy'da elle verilen eşiği sessizce
    sıfırlıyordu (34 sürümdür kapı hiç kurulmadı). Betik env'i HİÇ
    tanımlamamalı — env yalnız isteğe bağlı taban, anahtar config/app."""
    betik = _repo_dosyasi("infra", "deploy-backend.ps1")
    ayar = [s for s in betik.splitlines()
            if "--set-env-vars" in s and not s.lstrip().startswith("#")]
    assert ayar, "deploy betiğinde --set-env-vars satırı bulunamadı"
    for satir in ayar:
        assert "RYTHO_MIN_BUILD" not in satir, satir


# ---------------------------------------------------------------------------
# U29: platform başına eşik
# ---------------------------------------------------------------------------

def _platformlu(ad: str, build, platform: str | None) -> dict:
    ek = {} if platform is None else {"X-Device-Platform": platform}
    return _baslik(ad, build, **ek)


@pytest.fixture()
def iki_esik(monkeypatch):
    """Android (varsayılan) 60, iOS 54 — Android'in önde çıktığı hâl (B8:
    iki platform aynı numara uzayında)."""
    depo = SahteFirestore({"config/app": {"minBuild": 60, "minBuildIos": 54}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    monkeypatch.setattr(config, "MIN_APP_BUILD", 0)
    return depo


def test_ios_kendi_esigiyle_gecer_android_esigi_onu_kilitlemez(iki_esik):
    """U29'un kendisi: Android eşiği 60'a çıktığında iOS 54 kilitlenmemeli
    — App Store'da daha yeni iOS paketi yokken."""
    with TestClient(app) as client:
        ios_54 = client.get(YOL, headers=_platformlu("ios54", 54, "iOS"))
        ios_53 = client.get(YOL, headers=_platformlu("ios53", 53, "iOS"))
    assert ios_54.status_code == 404
    assert ios_53.status_code == 426
    assert ios_53.json()["min_build"] == 54, (
        "426 gövdesi PLATFORMUN eşiğini taşımalı — istemci onu cihaza "
        "yazıyor; Android eşiğini yazsaydı çevrimdışı açılışta kilitlenirdi")


@pytest.mark.parametrize("platform", [
    None, "android", "Android", "ANDROID", "web", "macOS", "", "   ",
])
def test_android_ve_basliksiz_davranisi_degismez(iki_esik, platform):
    """Android güvenliği (U29 kaydı): başlıksız, `android` ve tanınmayan
    her değer U29 öncesindeki eşiğe tabi — iOS eşiğinin düşük olması
    onlara kapı AÇMAZ. Başlıksız istek (≤35 istemciler) K7 gereği yine
    kilitlenir."""
    with TestClient(app) as client:
        alti = client.get(YOL, headers=_platformlu(f"a59-{platform}", 59,
                                                    platform))
        esit = client.get(YOL, headers=_platformlu(f"a60-{platform}", 60,
                                                    platform))
        surumsuz = client.get(YOL, headers=_platformlu(f"a0-{platform}",
                                                        None, platform))
    assert alti.status_code == 426, platform
    assert alti.json()["min_build"] == 60
    assert esit.status_code == 404, platform
    assert surumsuz.status_code == 426, platform


@pytest.mark.parametrize("platform", ["iOS", "ios", "IOS", " ios "])
def test_platform_basligi_harf_ve_bosluk_duyarsiz(iki_esik, platform):
    """İstemci `defaultTargetPlatform.name` ("iOS") yolluyor; başka yazım
    da iOS sayılır."""
    with TestClient(app) as client:
        yanit = client.get(YOL, headers=_platformlu("harf-" + platform, 54,
                                                     platform))
    assert yanit.status_code == 404
    assert app_gate.current_min_build(platform) == 54


def test_ios_esigi_yoksa_ios_kapisi_kapali_env_tabani_uygulanmaz(
        monkeypatch):
    """`minBuildIos` yazılmamış → iOS kapısı KAPALI. Env tabanı iOS'a
    uygulanmaz; uygulansaydı tek bir Android sayısı yine iOS'u kilitlerdi."""
    depo = SahteFirestore({"config/app": {"minBuild": 60}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    monkeypatch.setattr(config, "MIN_APP_BUILD", 70)
    with TestClient(app) as client:
        ios = client.get(YOL, headers=_platformlu("ios-env", 1, "iOS"))
        android = client.get(YOL, headers=_platformlu("and-env", 69,
                                                       "android"))
    assert ios.status_code == 404
    assert android.status_code == 426
    assert android.json()["min_build"] == 70


def test_iki_esik_tek_okumada_memolanir(iki_esik, monkeypatch):
    """İki platformun eşiği AYNI doküman okumasından: platform başına ayrı
    okuma her instance'ta Firestore okumasını ikiye katlardı."""
    saat = [1000.0]
    monkeypatch.setattr(app_gate, "_now", lambda: saat[0])
    assert app_gate.current_min_build() == 60
    assert app_gate.current_min_build("iOS") == 54
    assert app_gate.current_min_build("android") == 60
    assert iki_esik.okuma == 1
    iki_esik.docs["config/app"] = {"minBuild": 61, "minBuildIos": 55}
    saat[0] += app_gate.MEMO_TTL + 1
    assert app_gate.current_min_build("iOS") == 55
    assert app_gate.current_min_build() == 61
    assert iki_esik.okuma == 2


@pytest.mark.parametrize("dokuman", [
    {"minBuildIos": "abc"}, {"minBuildIos": -5}, {"minBuildIos": None},
    {"minBuildIos": True}, {"minBuildIos": "54.0"},
])
def test_bozuk_ios_esigi_kapali_sayilir(monkeypatch, dokuman):
    depo = SahteFirestore({"config/app": dokuman})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.current_min_build("iOS") == 0, dokuman


def test_firestore_dusunce_ios_kapisi_kapali(monkeypatch):
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _BozukFirestore())
    monkeypatch.setattr(config, "MIN_APP_BUILD", 7)
    assert app_gate.current_min_build("iOS") == 0
    assert app_gate.current_min_build() == 7


@pytest.mark.parametrize("yol", [
    "/api/v1/config/app", "/api/v1/admin/stats", "/api/v1/partners/click",
    "/api/v1/partners/me", "/api/v1/partners/mature",
    "/api/v1/billing/revenuecat", "/api/v1/notify/run",
    "/api/v1/maintenance/cleanup",
])
@pytest.mark.parametrize("platform", [None, "iOS", "android"])
def test_muaf_onekler_her_platformda_muaf(iki_esik, yol, platform):
    """Muafiyet platformdan ÖNCE: ortak panosu ve zamanlayıcı (partners/),
    eşiğin kendisi (config/) hiçbir platform başlığıyla 426 almaz —
    CLAUDE.md: partners/ muaf kalmazsa ortaklara para ödenmez."""
    with TestClient(app) as client:
        yanit = client.get(yol, headers=_platformlu(
            f"muaf-{yol}-{platform}", None, platform))
        kontrol = client.get(YOL, headers=_platformlu(
            f"muaf-kontrol-{yol}-{platform}", None, platform))
    assert yanit.status_code != 426, (yol, platform)
    # Pozitif kontrol: aynı platformda kapı gerçekten kurulu.
    assert kontrol.status_code == 426, (yol, platform)


def test_hermetik_pin_ios_esigini_de_sifirlar(monkeypatch):
    """conftest `kapi_hermetik`: Firestore sahtelenmemişken iOS eşiği de
    OKUNMAZ. Pin yalnız varsayılanı sıfırlasaydı, üretimde `minBuildIos`
    yazıldığı an iOS başlıklı her test ADC'li makinede 426 alırdı."""
    okumalar = {"n": 0}

    def dokuman():
        okumalar["n"] += 1
        return {"minBuild": 40, "minBuildIos": 40}

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(app_gate, "read_doc", dokuman)
        assert app_gate.current_min_build("iOS") == 0
        assert app_gate.current_min_build() == 0
        assert okumalar["n"] == 0


# ---------------------------------------------------------------------------
# U29: sürüm aynası platformu da yazar
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("baslik,beklenen", [
    ("iOS", "iOS"), ("ios", "iOS"), ("IOS", "iOS"), (" iOS ", "iOS"),
    ("android", "android"), ("Android", "android"),
])
def test_ayna_platformu_istemcinin_yazimiyla_yazar(monkeypatch, baslik,
                                                    beklenen):
    """Yazılan, gelen dizge değil sözlüğün sabiti ("ios" de "iOS" olur) ve
    sabit resmî istemcinin yazımıyla AYNI: U29'dan önce profile yalnız
    `device._claim` yazıyordu, normalizasyonsuz, ve mobil istemci "iOS"
    yolluyor (`device_session.dart`, koddan okundu — üretimdeki kayıtlar
    sayılmadı); adminStats platform kırılımı ham değere göre sayıyor —
    kanonik "ios" yazmak tek platformu iki satıra bölerdi. `_claim` artık
    profile hiç yazmıyor (test_device)."""
    depo = SahteFirestore({"users/u1": {"language": "tr"}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    app_gate.remember_build("u1", 54, baslik)
    assert depo.docs["users/u1"] == {"language": "tr", "appBuild": 54,
                                     "platform": beklenen}


@pytest.mark.parametrize("baslik", [None, "", "web", "macOS", "x" * 500])
def test_ayna_taninmayan_platformu_yazmaz(monkeypatch, baslik):
    """Başlık istemcinin denetiminde: tanınmayan değer profil dokümanına
    GİRMEZ; sürüm yine yazılır."""
    depo = SahteFirestore({"users/u1": {}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    app_gate.remember_build("u1", 54, baslik)
    assert depo.docs["users/u1"] == {"appBuild": 54}


def test_ayna_platform_degisince_yeniden_yazar_platformsuz_istek_ezmez(
        monkeypatch):
    """Aynı sürümle platform değişirse (Android 54 → iPad 54) yeniden
    yazılır — yoksa iOS doğrulaması 24 saat o iOS cihazı görmezdi.
    Platformsuz istek bilinen platformu ezmek için yazım yapmaz."""
    yazimlar = []
    depo = SahteFirestore({"users/u1": {}})
    gercek = depo.collection

    class _Izleyen:
        def __init__(self, ad):
            self._k = gercek(ad)

        def document(self, ad):
            d = self._k.document(ad)
            asil = d.update

            def update(veri):
                yazimlar.append(dict(veri))
                return asil(veri)
            d.update = update
            return d

    monkeypatch.setattr(depo, "collection", _Izleyen)
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)

    app_gate.remember_build("u1", 54, "android")
    app_gate.remember_build("u1", 54, "android")
    app_gate.remember_build("u1", 54, None)       # platformsuz: yazmaz
    app_gate.remember_build("u1", 54, "iOS")      # platform değişti: yazar
    app_gate.remember_build("u1", 54, "ios")      # aynı platform: yazmaz
    assert yazimlar == [{"appBuild": 54, "platform": "android"},
                        {"appBuild": 54, "platform": "iOS"}]
    assert depo.docs["users/u1"]["platform"] == "iOS"
    assert app_gate.build_remembered("u1", 54, "iOS")
    assert app_gate.build_remembered("u1", 54)
    assert not app_gate.build_remembered("u1", 54, "android")


def test_ayna_platformsuz_surum_yazimi_memodaki_platformu_unutmaz(
        monkeypatch):
    """Sürüm değişip platform bilinmezse yalnız appBuild yazılır; dokümanda
    platform duruyor, memo da onu korumalı — yoksa bir sonraki iOS isteği
    gereksiz bir yazım daha yapardı."""
    depo = SahteFirestore({"users/u1": {}})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    app_gate.remember_build("u1", 54, "iOS")
    app_gate.remember_build("u1", 55, None)
    assert depo.docs["users/u1"] == {"appBuild": 55, "platform": "iOS"}
    assert app_gate.build_remembered("u1", 55, "iOS")


# ---------------------------------------------------------------------------
# U29: K9 doğrulaması ve "eşiğin altında" sayımı platforma göre
# ---------------------------------------------------------------------------

class FailedPrecondition(Exception):
    """`google.api_core.exceptions.FailedPrecondition`'ın adaşı: bileşik
    dizin yokken ya da derlenirken Firestore'un verdiği yanıt."""


class _PatlayanSorgu:
    """Yürütüldüğü an (stream / count().get()) dizin hatası verir —
    gerçek Firestore da hatayı sorgu kurulurken değil çalışırken verir."""

    def where(self, *a, **k):
        return self

    def limit(self, n):
        return self

    def stream(self):
        raise FailedPrecondition("The query requires an index.")

    def count(self):
        class _Toplam:
            def get(self_inner):
                raise FailedPrecondition("The query requires an index.")
        return _Toplam()


class _DizinsizFirestore:
    """iOS bileşik dizini (platform, appBuild) YOK: `platform in` süzgeci
    taşıyan her sorgu yürütülünce düşer; geri kalanı gerçek sahte."""

    def __init__(self, docs):
        from _sahte_firestore import SahteFirestore as _Ortak
        self._ic = _Ortak(docs)

    def collection(self, ad):
        ic = self._ic.collection(ad)
        dis = self

        class _Kol:
            def where(self_inner, *a, filter=None, **k):
                if (filter is not None and filter.field_path == "platform"
                        and filter.op_string == "in"):
                    return _PatlayanSorgu()
                return ic.where(*a, filter=filter, **k)

            def document(self_inner, d):
                return ic.document(d)
        return _Kol()


def _kullanicilar(depo_sinifi=None, **kullanicilar):
    from _sahte_firestore import SahteFirestore as _Ortak
    docs = {f"users/{uid}": veri for uid, veri in kullanicilar.items()}
    return (depo_sinifi or _Ortak)(docs)


def test_k9_ios_yalniz_ios_kullanicisini_sayar(monkeypatch):
    """Android'de 60 görülmüş, iOS'ta görülmemiş: iOS eşiğine 60 YAZILAMAZ.
    Platformsuz sorgu geçerdi ve her iOS kullanıcısı kilitlenirdi."""
    depo = _kullanicilar(a={"appBuild": 60, "platform": "android"},
                         b={"appBuild": 54, "platform": "iOS"})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.build_seen_at_or_above(60) is True       # varsayılan
    assert app_gate.build_seen_at_or_above(60, "ios") is False
    assert app_gate.build_seen_at_or_above(54, "iOS") is True
    # Eski kayıtlarda `_claim`in ham yazımı: küçük harfli de iOS sayılır.
    depo.docs["users/c"] = {"appBuild": 61, "platform": "ios"}
    assert app_gate.build_seen_at_or_above(61, "ios") is True


def test_sayim_ios_ayri_varsayilan_iosu_saymaz(monkeypatch):
    """Varsayılan sayı iOS kullanıcısını SAYMAZ: o Android eşiğine tabi
    değil; sayılsaydı panel onu "güncelleme ekranına yönlenir" diye
    gösterirdi. Platformu bilinmeyen kullanıcı varsayılanda kalır."""
    depo = _kullanicilar(
        a={"appBuild": 50, "platform": "android"},
        b={"appBuild": 50, "platform": "iOS"},
        c={"appBuild": 50, "platform": "ios"},
        d={"appBuild": 50},                       # platform bilinmiyor
        e={"appBuild": 70, "platform": "iOS"},
        f={"displayName": "≤34"},                 # sürümü bilinmiyor
    )
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.count_below(60) == 2           # a + d
    assert app_gate.count_below(60, "iOS") == 2    # b + c
    assert app_gate.count_below(80, "ios") == 3    # b + c + e


def test_dizin_yokken_ios_dogrulanamadi_android_dogrulamasi_calisir(
        monkeypatch):
    """Bileşik dizin (infra/firestore.indexes.json) dağıtılmamış ya da
    derleniyor: iOS doğrulaması None — "görülmedi" (False) DEĞİL,
    "doğrulanamadı"; uç bunu 503'e çevirir ve eşik yine yazılmaz. iOS
    sayımı None; varsayılan sayım da None — iOS'u çıkaramayan sayı
    söylenmez. Varsayılan K9 örneklemi dizine bağlı DEĞİL: eşiğin
    üstünde iOS dışında biri varsa da, yalnız (örneklemden az) iOS
    kullanıcısı varsa da sonuç dizinsiz bulunur."""
    depo = _kullanicilar(_DizinsizFirestore,
                         a={"appBuild": 60, "platform": "iOS"},
                         b={"appBuild": 61, "platform": "android"})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.build_seen_at_or_above(60, "iOS") is None
    assert app_gate.count_below(70, "iOS") is None
    assert app_gate.count_below(70) is None
    assert app_gate.build_seen_at_or_above(60) is True     # b
    assert app_gate.build_seen_at_or_above(62) is False    # kimse yok
    depo = _kullanicilar(_DizinsizFirestore,
                         a={"appBuild": 60, "platform": "iOS"})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.build_seen_at_or_above(60) is False    # yalnız iOS


def test_firestore_yokken_dogrulama_dogrulanamadi_der(monkeypatch):
    """İstemci yok = ölçülmedi; "görülmedi" demek operatörü yanlış işe
    (cihazda yeniden açmaya) yollardı."""
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: None)
    assert app_gate.build_seen_at_or_above(55) is None
    assert app_gate.build_seen_at_or_above(55, "ios") is None


def test_k9_varsayilan_ios_kullanicisini_kanit_saymaz(monkeypatch):
    """U29'un ters yönü: iPad'de 55 açıldı, Play'de 55 yok. iOS kullanıcısı
    varsayılan (Android) eşiğe kanıt sayılsaydı Android eşiği 55'e
    yazılabilir ve her Android kullanıcısı mağazada olmayan pakete
    kilitlenirdi. Platformu bilinmeyen kullanıcı varsayılana tabi (kapıda
    başlıksız istek varsayılana düşüyor) → kanıt sayılır."""
    depo = _kullanicilar(i={"appBuild": 55, "platform": "iOS"},
                         j={"appBuild": 56, "platform": "ios"},
                         a={"appBuild": 54, "platform": "android"})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.build_seen_at_or_above(55) is False
    assert app_gate.build_seen_at_or_above(55, "ios") is True
    assert app_gate.build_seen_at_or_above(54) is True       # a
    depo.docs["users/b"] = {"appBuild": 55}                   # bilinmiyor
    assert app_gate.build_seen_at_or_above(55) is True
    depo.docs["users/b"] = {"appBuild": 55, "platform": "android"}
    assert app_gate.build_seen_at_or_above(55) is True


def _ios_orneklemi(build: int = 55) -> dict:
    """Eşiğin hemen üstünde örneklemi TAMAMEN dolduran iOS kullanıcıları
    (`K9_ORNEKLEM` kadar; appBuild sırasında en önde)."""
    return {f"i{n:03d}": {"appBuild": build, "platform": "iOS"}
            for n in range(app_gate.K9_ORNEKLEM)}


def test_k9_varsayilan_orneklem_hep_ios_ise_sayima_gecer(monkeypatch):
    """Örneklemin tamamı iOS: örneklemin ötesinde iOS olmayan biri olabilir
    — karar sayımla (toplam − iOS) verilir, "görülmedi" diye
    kestirilmez."""
    depo = _kullanicilar(**_ios_orneklemi(), z={"appBuild": 60})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.build_seen_at_or_above(55) is True
    del depo.docs["users/z"]
    assert app_gate.build_seen_at_or_above(55) is False


def test_k9_varsayilan_orneklem_hep_ios_ve_dizin_yoksa_dogrulanamadi(
        monkeypatch):
    """Sayıma geçilmesi gereken tek durumda dizin yoksa None — örneklemin
    dışındaki kullanıcı görülmeden "görülmedi" denmez."""
    depo = _kullanicilar(_DizinsizFirestore, **_ios_orneklemi(),
                         z={"appBuild": 60})
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: depo)
    assert app_gate.build_seen_at_or_above(55) is None


def test_ios_surum_dizini_tanimli():
    """U29: iOS eşiğinin K9 doğrulaması ve sayımı `platform in [..]` +
    `appBuild` eşitsizliği — (platform ASC, appBuild ASC) bileşik dizini
    olmadan üretimde FailedPrecondition verir ve app_gate KAPALI başarısız
    olur: iOS eşiği hiç yükseltilemez, sayım "—". Hata yalnız panelin dizin
    yoklamasında görünür; tanım depodan düşerse bir sonraki
    `firebase deploy --only firestore:indexes` dizini SİLER."""
    import json

    tanimlar = json.loads(_repo_dosyasi("infra", "firestore.indexes.json"))
    alanlar = [
        [(a["fieldPath"], a.get("order")) for a in d["fields"]]
        for d in tanimlar["indexes"]
        if d["collectionGroup"] == "users" and d["queryScope"] == "COLLECTION"
    ]
    assert [("platform", "ASCENDING"), ("appBuild", "ASCENDING")] in alanlar
