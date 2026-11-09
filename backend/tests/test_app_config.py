"""Açılış yapılandırması ucu (F3 → PBZ zorunlu güncelleme kapısı).

Uç kimliksizdir (giriş ekranından önce çağrılır) ve FAIL-OPEN sözleşmesiyle
yaşar: eşik okuması fırlatırsa 0 döner, kimse BU UÇ yüzünden kilitlenmez.
Asıl zorlama artık sunucuda (core/app_gate, 426).

Eşik kaynağı `app_gate.current_min_build()` = max(env, config/app.minBuild),
60 s memo. Testler o kaynağı patch'ler ve memo'yu sıfırlar —
`config.MIN_APP_BUILD`'i tek başına patch'lemek yetmez (uç env'i doğrudan
okumuyor; eski test sessizce anlamsızlaşırdı).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core import app_gate, config
from core.config import _int_env
from main import app


class _Anlik:
    def __init__(self, veri):
        self._veri = veri
        self.exists = veri is not None

    def to_dict(self):
        return dict(self._veri) if self._veri else {}


class _SahteFirestore:
    """Yalnız config/app dokümanı."""

    def __init__(self, dokuman):
        self._dokuman = dokuman

    def collection(self, ad):
        return self

    def document(self, ad):
        return self

    def get(self):
        return _Anlik(self._dokuman)


@pytest.fixture(autouse=True)
def hermetik(monkeypatch):
    """Firestore YOK, env 0 — makinede ADC varsa gerçek doküman okunurdu
    (RD-turu dersi). Her test kaynağı kendi kurar."""
    app_gate.reset_memo()
    monkeypatch.setattr(app_gate.firestore_client, "get_client", lambda: None)
    monkeypatch.setattr(config, "MIN_APP_BUILD", 0)
    yield
    app_gate.reset_memo()


def test_varsayilan_sifir_kimse_engellenmez():
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app")
    assert yanit.status_code == 200
    assert yanit.json()["data"]["min_build"] == 0


def test_esik_env_tabanini_yansitir(monkeypatch):
    monkeypatch.setattr(config, "MIN_APP_BUILD", 7)
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app")
    assert yanit.json()["data"]["min_build"] == 7


def test_esik_dokumandan_gelir(monkeypatch):
    """Sıcak anahtar: panelin yazdığı config/app.minBuild env'siz de görünür."""
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _SahteFirestore({"minBuild": 42}))
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app")
    assert yanit.json()["data"]["min_build"] == 42


def test_kimlik_istemez():
    """Authorization başlıksız 200 — kapı giriş ekranından önce çalışır."""
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app")
    assert yanit.status_code == 200


def test_kilitli_istemci_de_esigi_okur(monkeypatch):
    """Kapıdan muaf: eski build bile eşiği öğrenebilmeli (426 değil 200)."""
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _SahteFirestore({"minBuild": 35}))
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app",
                           headers={"X-App-Build": "34"})
    assert yanit.status_code == 200
    assert yanit.json()["data"]["min_build"] == 35


def test_no_store():
    """Ara önbellekler eşiği bayatlatmasın."""
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app")
    assert yanit.headers["Cache-Control"] == "no-store"


def test_kota_muaf():
    """Kimliksiz uç NAT arkasında tek IP kovasını paylaşır; 429 istemcide
    'eşik okunamadı' sayılırdı. Genel kota 60/dk — 70 istek de 429 vermez."""
    with TestClient(app) as client:
        for i in range(70):
            yanit = client.get("/api/v1/config/app")
            assert yanit.status_code == 200, f"{i}. istekte {yanit.status_code}"


def test_okuma_firlatirsa_sifir_fail_open(monkeypatch):
    """Sözleşme: app_gate patlasa bile uç 0 döner, kimse kilitlenmez.

    `patla` her imzayı kabul eder: uç U29'dan beri platformu argüman
    olarak geçiyor; sıfır argümanlı sahte TypeError'la da yeşil kalırdı
    ve test anlattığı şeyi değil imza uyuşmazlığını ölçerdi."""
    def patla(*_a, **_k):
        raise RuntimeError("beklenmeyen")

    monkeypatch.setattr(app_gate, "current_min_build", patla)
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app")
    assert yanit.status_code == 200
    assert yanit.json()["data"]["min_build"] == 0


def test_bozuk_env_varsayilana_duser(monkeypatch):
    monkeypatch.setenv("RYTHO_TEST_INT", "abc")
    assert _int_env("RYTHO_TEST_INT", 0) == 0
    monkeypatch.setenv("RYTHO_TEST_INT", "42")
    assert _int_env("RYTHO_TEST_INT", 0) == 42
    monkeypatch.delenv("RYTHO_TEST_INT")
    assert _int_env("RYTHO_TEST_INT", 5) == 5


# ---------------------------------------------------------------------------
# U29: platform başına eşik — uç İSTEYEN platformun eşiğini döner
# ---------------------------------------------------------------------------

_IKI_ESIK = {"minBuild": 60, "minBuildIos": 54}


@pytest.mark.parametrize("platform", ["iOS", "ios", "IOS", " ios "])
def test_ios_basligi_ios_esigini_okur(monkeypatch, platform):
    """iOS istemcinin açılış okuması Android eşiğini OKUMAMALI: okusaydı
    istemci onu `minBuildSeen`e yazar ve sunucu serbest bıraksa bile
    kendini kilitlerdi. Büyük/küçük harf duyarsız (istemci "iOS" yolluyor)."""
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _SahteFirestore(dict(_IKI_ESIK)))
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app",
                           headers={"X-Device-Platform": platform})
    assert yanit.json()["data"]["min_build"] == 54


@pytest.mark.parametrize("baslik", [
    {}, {"X-Device-Platform": "android"}, {"X-Device-Platform": "Android"},
    {"X-Device-Platform": "web"}, {"X-Device-Platform": ""},
])
def test_android_ve_basliksiz_okuma_degismez(monkeypatch, baslik):
    """Android güvenliği: başlıksız (≤53 istemcilerin açılış okuması),
    `android` ve tanınmayan değer U29 öncesindeki eşiği okur — iOS eşiği
    ne kadar farklı olursa olsun."""
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _SahteFirestore(dict(_IKI_ESIK)))
    with TestClient(app) as client:
        yanit = client.get("/api/v1/config/app", headers=baslik)
    assert yanit.json()["data"]["min_build"] == 60


def test_ios_esigi_yazilmamissa_sifir_ve_env_tabani_iosa_uygulanmaz(
        monkeypatch):
    """`minBuildIos` yok → iOS kapısı KAPALI (0). Env tabanı tek sayı ve
    tarihsel olarak Android versionCode'u; iOS'a uygulansaydı U29'un
    bağlaşımı env üzerinden geri gelirdi."""
    monkeypatch.setattr(config, "MIN_APP_BUILD", 70)
    monkeypatch.setattr(app_gate.firestore_client, "get_client",
                        lambda: _SahteFirestore({"minBuild": 60}))
    with TestClient(app) as client:
        ios = client.get("/api/v1/config/app",
                         headers={"X-Device-Platform": "iOS"})
        android = client.get("/api/v1/config/app",
                             headers={"X-Device-Platform": "android"})
    assert ios.json()["data"]["min_build"] == 0
    assert android.json()["data"]["min_build"] == 70
