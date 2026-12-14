"""TRANSFER + RevenueCat REST yedeği (2026-12-13 olayı).

Ölçülen olay: Apple kimliği X'te sandbox Plus aboneliği aktifti, sahibi
Firebase hesabı A. A silindi (silme `private/subscription`ı ve cüzdanı
götürdü). Kullanıcı Apple ile Giriş'le ESKİ bir hesaba (B) girip satın al'a
bastı; App Store ikinci abonelik satmadı, RevenueCat mevcut aboneliği B'ye
devretti ve `TRANSFER (transferred_from=[A], transferred_to=[B])` gönderdi.
Webhook kaynak kaydını bulamadı, B'ye HİÇBİR ŞEY yazmadı; aynı işleyici
silinmiş A için `{active:false, lastEvent, updatedAt}` zombisini YARATTI.

Değişmezler:

* Kullanılabilir kaynak kaydı varsa REST hiç çağrılmaz, kayıt kopyalanır.
* Var olmayan kaynağa YAZILMAZ (zombi yok); yalnız devir izinden ibaret
  kaynak "kayıt" sayılmaz; kaynaklar hedeflerden SONRA kapatılır.
* Kaynak yoksa hedefin güncel yetkisi REST'ten okunur; aktifse ölçülmüş
  alanlarla yazılır, değilse hedefe dokunulmaz, tarih uydurulmaz.
* Geçici REST hatası 503 (RevenueCat yeniden dener), kalıcı hata 200 + iz.
* REST devri aylık hakkı VERMEZ (bedava hak musluğu); tembel tazeleme de.
* Gizli anahtar yalnız `Authorization` başlığında; logda, yanıtta, izde yok.
* Testte gerçek RevenueCat'e ASLA gidilmez (conftest `revenuecat_hermetik`).
"""
from __future__ import annotations

import datetime as dt
import inspect
import logging
import pathlib
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from core import config, revenuecat, wallet

try:
    from main import app
    _APP_IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - ortama bagli
    app = None
    _APP_IMPORT_ERROR = str(exc)

uygulama_gerekir = pytest.mark.skipif(
    _APP_IMPORT_ERROR is not None,
    reason=f"FastAPI uygulamasi ice aktarilamadi: {_APP_IMPORT_ERROR}",
)

_KOK = pathlib.Path(__file__).resolve().parents[2]

#: Testin gizli anahtarı. Ayırt edici bir dize: sızıntı taraması bunu arar.
ANAHTAR = "sk_GIZLI_test_anahtari_9f3c71"
PROJE = "projtest123"

_GELECEK_MS = 4102444800000          # 2100-01-01
_DAHA_GELECEK_MS = 4133980800000     # 2101-01-01
_GECMIS_MS = 1601336705000           # 2020-09-28
_GELECEK = dt.datetime(2100, 1, 1, tzinfo=dt.timezone.utc)
_DAHA_GELECEK = dt.datetime(2101, 1, 1, tzinfo=dt.timezone.utc)

_ABONELIK = "users/hedef/private/subscription"
_CUZDAN = "users/hedef/private/wallet"


# ---------------------------------------------------------------------------
# Sahte RevenueCat (ağa çıkmaz)
# ---------------------------------------------------------------------------

class _Yanit:
    def __init__(self, kod, govde=None, basliklar=None):
        self.status_code = kod
        self._govde = govde
        self.headers = basliklar or {}

    def json(self):
        if isinstance(self._govde, BaseException):
            raise self._govde
        return self._govde


class _SahteHttpx:
    """`revenuecat.httpx`in yerine: senaryolu yanıtlar, istek kaydı."""

    def __init__(self, yanitlar):
        self.yanitlar = list(yanitlar)
        self.istekler: list[dict] = []
        self.kurulumlar: list = []
        dis = self

        class Client:
            def __init__(self, *_a, timeout=None, **_k):
                dis.kurulumlar.append(timeout)

            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

            def get(self, url, headers=None, **kw):
                dis.istekler.append({"url": url,
                                     "headers": dict(headers or {}),
                                     "kw": kw})
                yanit = dis.yanitlar.pop(0)
                if isinstance(yanit, BaseException):
                    raise yanit
                return yanit

        self.Client = Client


_YOK = object()


def _abonelik(*, gives_access=True, store="app_store", status="active",
              bitis_ms=_GELECEK_MS, ends_at=None, yenileme="will_renew",
              ortam="sandbox", yetki="RhytoAI Pro",
              magaza_urun="rytho_plus_monthly", ic="prod1a2b",
              urunler=None):
    """v2 abonelik nesnesi. `urunler=_YOK`: yetkinin altında `products`
    HİÇ yok — belgede alan isteğe bağlı ("object or null") ve gerçek
    yanıtta gömülü gelip gelmediği ÖLÇÜLMEDİ; fikstür her zaman gömseydi
    o hâl hiç sınanmazdı."""
    if urunler is None:
        urunler = ([{"id": ic, "store_identifier": magaza_urun}]
                   if magaza_urun else [{"id": ic}])
    yetki_ogesi = {"id": "entl1", "lookup_key": yetki}
    if urunler is not _YOK:
        yetki_ogesi["products"] = {"items": urunler}
    abonelik = {
        "object": "subscription", "id": "sub1", "customer_id": "hedef",
        "product_id": ic, "gives_access": gives_access, "status": status,
        "store": store, "current_period_ends_at": bitis_ms,
        "ends_at": ends_at, "auto_renewal_status": yenileme,
        "entitlements": {"items": [yetki_ogesi]},
    }
    if ortam is not None:
        abonelik["environment"] = ortam
    return abonelik


def _liste(*abonelikler, next_page=None):
    return _Yanit(200, {"object": "list", "items": list(abonelikler),
                        "next_page": next_page})


# ---------------------------------------------------------------------------
# Fikstürler
# ---------------------------------------------------------------------------

@pytest.fixture()
def depo(monkeypatch):
    from _sahte_firestore import SahteFirestore
    monkeypatch.setattr(config, "REVENUECAT_WEBHOOK_SECRET", "anahtar")
    sahte = SahteFirestore({"users/hedef": {"displayName": "H"}})
    monkeypatch.setattr("core.firestore.get_client", lambda: sahte)
    return sahte


@pytest.fixture()
def rest(monkeypatch):
    """Anahtarı geri koyar ve `kur(*yanitlar)` ile sahte istemciyi takar."""
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", ANAHTAR)
    monkeypatch.setattr(config, "REVENUECAT_PROJECT_ID", PROJE)
    uykular: list[float] = []
    monkeypatch.setattr(revenuecat, "_uyu", uykular.append)

    def kur(*yanitlar):
        sahte = _SahteHttpx(yanitlar)
        sahte.uykular = uykular
        monkeypatch.setattr(revenuecat, "httpx", sahte)
        return sahte
    return kur


def _transfer(**ek):
    return {"type": "TRANSFER", "id": "tr1",
            "transferred_from": ["silinmis"], "transferred_to": ["hedef"],
            **ek}


def _gonder(govde, *, hata_firlat=True):
    with TestClient(app, raise_server_exceptions=hata_firlat) as client:
        return client.post("/api/v1/billing/revenuecat",
                           json={"event": govde},
                           headers={"Authorization": "anahtar"})


def _izler(depo, eylem=None):
    return [v for k, v in depo.docs.items()
            if k.startswith("adminAudit/")
            and (eylem is None or v.get("action") == eylem)]


# ---------------------------------------------------------------------------
# Bugünkü yol ve zombi
# ---------------------------------------------------------------------------

@uygulama_gerekir
def test_kaynak_kaydi_varken_rest_hic_cagrilmaz(depo, rest):
    sahte = rest()
    depo.docs["users/kaynak/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _GELECEK, "store": "APP_STORE"}
    yanit = _gonder(_transfer(transferred_from=["kaynak"]))
    assert yanit.status_code == 200
    assert sahte.kurulumlar == [] and sahte.istekler == []
    assert depo.docs[_ABONELIK]["active"] is True
    assert "kaynak" not in depo.docs[_ABONELIK]


@uygulama_gerekir
def test_kaynak_kaydi_pasifken_de_kopyalanir_rest_cagrilmaz(depo, rest):
    sahte = rest()
    depo.docs["users/kaynak/private/subscription"] = {
        "active": False, "lastEvent": "EXPIRATION",
        "productId": "rytho_plus_monthly",
        "expiresAt": dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)}
    _gonder(_transfer(transferred_from=["kaynak"]))
    assert sahte.istekler == []
    assert depo.docs[_ABONELIK]["active"] is False
    assert depo.docs[_ABONELIK]["productId"] == "rytho_plus_monthly"


@uygulama_gerekir
@pytest.mark.parametrize("rest_acik", [True, False], ids=["rest", "anahtarsiz"])
def test_silinmis_kaynaga_devir_izi_yazilmaz(depo, rest, rest_acik,
                                            monkeypatch):
    if rest_acik:
        rest(_liste(_abonelik()))
    else:
        monkeypatch.setattr(config, "REVENUECAT_API_KEY", None)
    assert _gonder(_transfer()).status_code == 200
    assert "users/silinmis/private/subscription" not in depo.docs, (
        "silinmis hesaba zombi abonelik dokumani yazildi")
    assert "users/silinmis/private/wallet" not in depo.docs


@uygulama_gerekir
def test_yalniz_devir_izinden_ibaret_kaynak_kayit_sayilmaz(depo, rest):
    """Üretimdeki A biçimi: olay yeniden geldiğinde bu iz "kaynak kaydı"
    sayılıp hedefe `active: False` kopyalanıyordu (ölçüldü)."""
    depo.docs["users/silinmis/private/subscription"] = {
        "active": False, "lastEvent": "TRANSFER",
        "updatedAt": dt.datetime(2026, 12, 13, 15, 19,
                                 tzinfo=dt.timezone.utc)}
    sahte = rest(_liste(_abonelik()))
    _gonder(_transfer(id="tr-yeni"))
    assert len(sahte.istekler) == 1
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs[_ABONELIK]["kaynak"] == "revenuecat-rest"


@uygulama_gerekir
def test_devir_izi_ilk_siradaysa_ikinci_kaynagin_gercek_kaydini_golgelemez(
        depo, rest):
    sahte = rest()
    depo.docs["users/iz/private/subscription"] = {
        "active": False, "lastEvent": "TRANSFER"}
    depo.docs["users/gercek/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _GELECEK}
    _gonder(_transfer(transferred_from=["iz", "gercek"]))
    assert sahte.istekler == []
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs[_ABONELIK]["expiresAt"] == _GELECEK


@uygulama_gerekir
def test_hedef_yazimi_duserse_yeniden_denemede_abonelik_pasif_kopyalanmaz(
        depo, monkeypatch):
    """Eski sırada kaynak hedef yazılmadan kapatılıyordu: hedef yazımı
    düşüp 500 dönünce yeniden denemede hedefe KAPALI kayıt gidiyordu."""
    from _sahte_firestore import Dokuman
    gercek_set = Dokuman.set
    durum = {"patlat": True}

    def patlayan(self, veri, merge=False):
        if durum["patlat"] and self.path == _ABONELIK:
            raise RuntimeError("Firestore dustu")
        return gercek_set(self, veri, merge)

    monkeypatch.setattr(Dokuman, "set", patlayan)
    depo.docs["users/kaynak/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _GELECEK}
    ilk = _gonder(_transfer(transferred_from=["kaynak"]), hata_firlat=False)
    assert ilk.status_code == 500
    assert depo.docs["users/kaynak/private/subscription"]["active"] is True, (
        "kaynak hedef yazilmadan kapatildi")

    durum["patlat"] = False
    assert _gonder(_transfer(transferred_from=["kaynak"])).status_code == 200
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs["users/kaynak/private/subscription"]["active"] is False


@uygulama_gerekir
def test_ayni_devir_olayi_tekrar_gelince_hedef_kapanmaz(depo, rest):
    """RevenueCat "en az bir kez" teslim ediyor. İkinci teslimde kapatılmış
    kaynak hedefe kopyalanıp onu kapatmamalı ve REST'e de gidilmemeli."""
    sahte = rest()
    depo.docs["users/kaynak/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _GELECEK}
    _gonder(_transfer(transferred_from=["kaynak"]))
    ikinci = _gonder(_transfer(transferred_from=["kaynak"]))
    assert ikinci.json().get("reason") == "zaten-islendi"
    assert depo.docs[_ABONELIK]["active"] is True
    assert sahte.istekler == []


_ZOMBI = {"active": False, "lastEvent": "TRANSFER",
          "updatedAt": dt.datetime(2026, 12, 13, 15, 19,
                                   tzinfo=dt.timezone.utc)}


@uygulama_gerekir
@pytest.mark.parametrize("ilk", ["404", "401", "anahtarsiz", "bos-liste"])
def test_rest_yazamadigi_devirde_isaret_konmaz_yeniden_gonderim_rest_e_gider(
        depo, rest, monkeypatch, ilk):
    """Üretimdeki biçim: silinmiş A'nın zombisi duruyor. İlk teslim hedefe
    HİÇBİR şey yazamadan biterse kaynağa `devirOlayi` konuyordu ve proje
    kimliği/anahtar düzeltildikten sonra AYNI olayın yeniden gönderimi
    REST'e hiç gitmeden "zaten-islendi" diye kapanıyordu (ölçüldü: istek 0,
    hedef None). İşaret = "bu olayın hedef yazımı tamamlandı"."""
    depo.docs["users/silinmis/private/subscription"] = dict(_ZOMBI)
    ilk_yanit = {"404": _Yanit(404, {"type": "resource_missing"}),
                 "401": _Yanit(401, {}),
                 "bos-liste": _liste()}.get(ilk)
    if ilk == "anahtarsiz":
        monkeypatch.setattr(config, "REVENUECAT_API_KEY", None)
        assert _gonder(_transfer()).status_code == 200
        # Sahip sırrı bağladı (deploy betiğinin uyarısı): anahtar geri.
        monkeypatch.setattr(config, "REVENUECAT_API_KEY", ANAHTAR)
        sahte = rest(_liste(_abonelik()))
    else:
        sahte = rest(ilk_yanit, _liste(_abonelik()))
        assert _gonder(_transfer()).status_code == 200
    assert "devirOlayi" not in depo.docs[
        "users/silinmis/private/subscription"]
    istek_once = len(sahte.istekler)

    ikinci = _gonder(_transfer())
    assert ikinci.json().get("reason") != "zaten-islendi"
    assert len(sahte.istekler) == istek_once + 1
    assert depo.docs[_ABONELIK]["active"] is True
    # Artık tamamlandı: işaret konur, üçüncü teslim REST'e gitmez.
    assert depo.docs["users/silinmis/private/subscription"][
        "devirOlayi"] == "tr1"
    assert _gonder(_transfer()).json()["reason"] == "zaten-islendi"
    assert len(sahte.istekler) == istek_once + 1


@uygulama_gerekir
def test_rest_yolunda_var_olan_iz_kaynagina_devir_isareti_ve_kapanis(depo,
                                                                    rest):
    """REST yolu her hedefi yazınca var olan kaynağı kapatır ve işaretler;
    kapanış `merge` olduğu için kaynağın geçmiş alanları kalır."""
    depo.docs["users/silinmis/private/subscription"] = {
        **_ZOMBI, "productId": "rytho_plus_monthly",
        "expiresAt": dt.datetime(2026, 12, 14, tzinfo=dt.timezone.utc)}
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    kaynak = depo.docs["users/silinmis/private/subscription"]
    assert kaynak["devirOlayi"] == "tr1" and kaynak["active"] is False
    assert kaynak["productId"] == "rytho_plus_monthly"


@uygulama_gerekir
def test_onceki_devirle_kapatilmis_kaynak_gercek_kaydi_golgelemez(depo, rest):
    """Devir izi tanımı BİLEREK geniş: `active False + lastEvent TRANSFER`
    ürün ve bitiş taşısa da iz sayılır (sözleşmenin dar tanımından sapma).
    Önceki bir devirle `merge` kapatılmış kaynak ürün/bitişini KORUR; dar
    tanım onu "kayıt" sayıp ilk sırada seçer ve hedefe KAPALI kopyalayarak
    ödeyen kullanıcıyı kilitlerdi — ikinci kaynaktaki gerçek kayıt
    gölgelenirdi."""
    sahte = rest()
    depo.docs["users/eski/private/subscription"] = {
        "active": False, "lastEvent": "TRANSFER",
        "productId": "rytho_plus_monthly",
        "expiresAt": dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)}
    anonim = "$RCAnonymousID:gercek"
    depo.docs[f"users/{anonim}/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _GELECEK, "lastEvent": "INITIAL_PURCHASE"}
    _gonder(_transfer(transferred_from=["eski", anonim]))
    assert sahte.istekler == []
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs[_ABONELIK]["expiresAt"] == _GELECEK


@uygulama_gerekir
def test_urun_ve_bitis_tasiyan_devir_izi_kaynagi_rest_e_sorulur(depo, rest):
    """Tek kaynak ve o da önceki devirle kapatılmış (ürün + geçmiş bitiş):
    kopyalanmaz, hedefin güncel yetkisi REST'e sorulur."""
    depo.docs["users/eski/private/subscription"] = {
        "active": False, "lastEvent": "TRANSFER",
        "productId": "rytho_plus_monthly",
        "expiresAt": dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)}
    sahte = rest(_liste(_abonelik()))
    _gonder(_transfer(transferred_from=["eski"]))
    assert len(sahte.istekler) == 1
    assert depo.docs[_ABONELIK]["active"] is True


@uygulama_gerekir
def test_tekrar_teslimde_yarim_kalan_kaynak_kapanisi_tamamlanir(depo, rest):
    """İki kaynaktan birine işaret yazılıp öteki açık kalmışsa (kapanış
    yarıda düştü), tekrar teslim hedefe dokunmadan ötekini de kapatır."""
    sahte = rest()
    depo.docs["users/k1/private/subscription"] = {
        "active": False, "lastEvent": "TRANSFER", "devirOlayi": "tr1"}
    depo.docs["users/k2/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _GELECEK}
    depo.docs[_ABONELIK] = {"active": True, "expiresAt": _GELECEK}
    yanit = _gonder(_transfer(transferred_from=["k1", "k2"]))
    assert yanit.json()["reason"] == "zaten-islendi"
    assert depo.docs["users/k2/private/subscription"]["active"] is False
    assert depo.docs["users/k2/private/subscription"]["devirOlayi"] == "tr1"
    assert depo.docs[_ABONELIK] == {"active": True, "expiresAt": _GELECEK}
    assert sahte.istekler == []


# ---------------------------------------------------------------------------
# REST: aktif yetki
# ---------------------------------------------------------------------------

@uygulama_gerekir
def test_rest_aktif_app_store_yetkisi_hedefe_yazilir(depo, rest):
    rest(_liste(_abonelik()))
    yanit = _gonder(_transfer())
    assert yanit.status_code == 200 and yanit.json()["active"] is True
    kayit = depo.docs[_ABONELIK]
    assert kayit["active"] is True
    assert kayit["productId"] == "rytho_plus_monthly"
    assert kayit["expiresAt"] == _GELECEK
    assert kayit["isTrial"] is False
    assert kayit["willRenew"] is True
    assert kayit["store"] == "APP_STORE"
    assert kayit["lastEvent"] == "TRANSFER"
    assert kayit["kaynak"] == "revenuecat-rest"
    assert depo.docs["users/hedef"]["plan"] == "plus"
    olay = depo.docs["revenueEvents/tr1-hedef"]
    assert olay["eventType"] == "TRANSFER" and olay["monetary"] is False
    assert olay["kaynak"] == "revenuecat-rest"
    assert olay["productId"] == "rytho_plus_monthly"
    assert olay["expirationAt"] == _GELECEK
    assert olay["environment"] == "SANDBOX"


@uygulama_gerekir
def test_rest_aktif_play_yetkisi_hedefe_yazilir(depo, rest):
    rest(_liste(_abonelik(store="play_store", ortam="production")))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["store"] == "PLAY_STORE"
    assert depo.docs["revenueEvents/tr1-hedef"]["environment"] == "PRODUCTION"


@uygulama_gerekir
def test_rest_deneme_donemi_isTrial_olarak_yazilir(depo, rest):
    rest(_liste(_abonelik(status="trialing")))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["isTrial"] is True
    assert depo.docs["users/hedef"]["plan"] == "trial"


@uygulama_gerekir
@pytest.mark.parametrize("durum,yenileme,beklenen", [
    ("active", "will_not_renew", False),
    # SAVUNMA dalı: belgeye göre ödeme sorunlu aboneliğin dönem sonu
    # geçmişte (o hâl `erisim-var-bitis-gecmis`e düşer, bkz. yukarı); ileri
    # bitişle gelirse (ölçülmedi) "yenilenecek" sözü yazılmamalı.
    ("in_grace_period", "will_renew", False),
    ("in_billing_retry", "will_renew", False),
    ("active", "has_already_renewed", True),
    ("active", "will_change_product", True),
], ids=["iptal", "ek-sure-savunma", "odeme-yeniden-deneme-savunma",
        "yenilendi", "urun-degisecek"])
def test_rest_yenileme_bayragi_webhook_kuraliyla_ayni(depo, rest, durum,
                                                     yenileme, beklenen):
    rest(_liste(_abonelik(status=durum, yenileme=yenileme)))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["willRenew"] is beklenen


@uygulama_gerekir
def test_rest_bilinmeyen_yenileme_durumu_kayda_yazilmaz(depo, rest):
    rest(_liste(_abonelik(yenileme="will_pause")))
    _gonder(_transfer())
    assert "willRenew" not in depo.docs[_ABONELIK]


@uygulama_gerekir
def test_rest_yenilenmis_donemde_ends_at_esas_alinir(depo, rest):
    rest(_liste(_abonelik(yenileme="has_already_renewed",
                          ends_at=_DAHA_GELECEK_MS)))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["expiresAt"] == _DAHA_GELECEK


@uygulama_gerekir
def test_rest_birden_cok_aktif_abonelikte_en_gec_biten_secilir(depo, rest):
    rest(_liste(_abonelik(magaza_urun="rytho_plus_monthly"),
                _abonelik(magaza_urun="rytho_plus_yearly",
                          bitis_ms=_DAHA_GELECEK_MS, ic="prod-yil")))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["productId"] == "rytho_plus_yearly"
    assert depo.docs[_ABONELIK]["expiresAt"] == _DAHA_GELECEK


@uygulama_gerekir
def test_rest_ic_urun_kimligi_kayda_yazilmaz(depo, rest):
    """Mağaza kimliği yoksa iç `prod…` kimliği YAZILMAZ: yazılsaydı sonraki
    iade mağaza kimliğiyle gelip ürün kapısında yutulurdu."""
    rest(_liste(_abonelik(magaza_urun=None)))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs[_ABONELIK]["productId"] is None


@uygulama_gerekir
def test_rest_urunler_gomulmezse_productId_None_ve_uyari(depo, rest, caplog):
    """Belgede `products` isteğe bağlı; gerçek yanıtta gelip gelmediği
    ölçülmedi. Gelmezse ürün UYDURULMAZ (iç kimlik de yazılmaz), erişim
    yine açılır ve ilk canlı çağrının soruyu kapatması için alanın
    VARLIĞI (değeri değil) WARNING'e yazılır."""
    rest(_liste(_abonelik(urunler=_YOK)))
    with caplog.at_level(logging.WARNING):
        _gonder(_transfer())
    kayit = depo.docs[_ABONELIK]
    assert kayit["active"] is True and kayit["productId"] is None
    assert depo.docs["users/hedef"]["planProduct"] is None
    uyarilar = [k.getMessage() for k in caplog.records
                if k.levelno == logging.WARNING]
    assert any("products alani yok" in m for m in uyarilar), uyarilar


@uygulama_gerekir
def test_rest_urunler_gomulmezse_sonraki_iade_erisimi_kapatir(depo, rest):
    """None güvenli taraf: ürün kapısı (`mevcut_urun` boş) açık kalır,
    iade aboneliği kapatır."""
    rest(_liste(_abonelik(urunler=_YOK)))
    _gonder(_transfer())
    _gonder({"type": "CANCELLATION", "cancel_reason": "CUSTOMER_SUPPORT",
             "id": "iade1", "app_user_id": "hedef",
             "product_id": "rytho_plus_monthly", "store": "APP_STORE",
             "expiration_at_ms": _GECMIS_MS, "price": -4.99})
    assert depo.docs[_ABONELIK]["active"] is False


@uygulama_gerekir
def test_rest_coklu_urunlu_yetkide_aboneligin_kendi_urunu_yazilir(depo,
                                                                 rest):
    """Panelde 'RhytoAI Pro' yetkisine iki mağazanın ürünü bağlı. Eşleşme
    İÇ kimlikle yapılmazsa App Store aboneliğine listedeki ilk ürünün (Play)
    kimliği yazılır ve sonraki App Store iadesi ürün kapısında YUTULUR —
    erişim açık kalır."""
    urunler = [{"id": "prod-play",
                "store_identifier": "rytho_plus_monthly:taban"},
               {"id": "prod1a2b", "store_identifier": "rytho_plus_monthly"}]
    rest(_liste(_abonelik(urunler=urunler)))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["productId"] == "rytho_plus_monthly"
    _gonder({"type": "CANCELLATION", "cancel_reason": "CUSTOMER_SUPPORT",
             "id": "iade1", "app_user_id": "hedef",
             "product_id": "rytho_plus_monthly", "store": "APP_STORE",
             "expiration_at_ms": _GECMIS_MS, "price": -4.99})
    assert depo.docs[_ABONELIK]["active"] is False


@uygulama_gerekir
@pytest.mark.parametrize("bozuk", [
    {"entitlements": ["RhytoAI Pro"]},
    {"entitlements": {"items": "RhytoAI Pro"}},
], ids=["yetkiler-liste", "items-dize"])
def test_rest_beklenmeyen_yetki_yapisi_500_degil_iz(depo, rest, bozuk):
    """Şema sapması `.get` çağrısında AttributeError fırlatıp webhook'u
    500'e düşürüyordu (ölçüldü): beş yeniden deneme de düşer, olay iz
    bırakmadan kaybolur. Okunamayan yetki listesi yazılabilir yetki
    DEĞİLDİR: 200 + panel izi."""
    rest(_liste({**_abonelik(), **bozuk}))
    yanit = _gonder(_transfer(), hata_firlat=False)
    assert yanit.status_code == 200
    assert yanit.json()["active"] is False
    assert _ABONELIK not in depo.docs
    assert depo.docs["adminAudit/transfer-rest-tr1-hedef"]["action"] == (
        "billing.transfer_rest_yazilmadi")


@uygulama_gerekir
def test_rest_beklenmeyen_urun_yapisi_500_degil_urun_olculemedi(depo, rest):
    """Yetki okunuyor ama `products` liste gelmiş: erişim ölçülmüş, ürün
    ölçülmemiş — `products` hiç gömülmediği hâlle aynı sonuç (500 değil)."""
    bozuk = {"entitlements": {"items": [{
        "lookup_key": "RhytoAI Pro", "products": ["rytho_plus_monthly"]}]}}
    rest(_liste({**_abonelik(), **bozuk}))
    yanit = _gonder(_transfer(), hata_firlat=False)
    assert yanit.status_code == 200
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs[_ABONELIK]["productId"] is None


def test_rest_secim_istisnasi_bozuk_yanit_sayilir(rest, monkeypatch):
    """`_sec`in kendisi beklenmedik biçimde düşerse ikinci ağ: kalıcı
    `bozuk-yanit` (500 değil)."""
    rest(_liste(_abonelik()))

    def patlayan(*_a, **_k):
        raise KeyError("beklenmedik")

    monkeypatch.setattr(revenuecat, "_bitis", patlayan)
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert (sonuc.durum, sonuc.neden, sonuc.gecici) == (
        "okunamadi", "bozuk-yanit", False)


@uygulama_gerekir
def test_rest_kaydi_kaynagini_tasir_ve_sonraki_olay_onu_siler(depo, rest):
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["kaynak"] == "revenuecat-rest"
    _gonder({"type": "RENEWAL", "id": "yen1", "app_user_id": "hedef",
             "product_id": "rytho_plus_monthly", "store": "APP_STORE",
             "expiration_at_ms": _DAHA_GELECEK_MS, "price": 4.99})
    assert "kaynak" not in depo.docs[_ABONELIK]
    assert depo.docs[_ABONELIK]["expiresAt"] == _DAHA_GELECEK


@uygulama_gerekir
def test_rest_sonrasi_iade_urun_kapisindan_gecer(depo, rest):
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    _gonder({"type": "CANCELLATION", "cancel_reason": "CUSTOMER_SUPPORT",
             "id": "iade1", "app_user_id": "hedef",
             "product_id": "rytho_plus_monthly", "store": "APP_STORE",
             "expiration_at_ms": _GECMIS_MS, "price": -4.99})
    assert depo.docs[_ABONELIK]["active"] is False


# ---------------------------------------------------------------------------
# REST: yetki yok
# ---------------------------------------------------------------------------

_CELISKILI_DURUMLAR = [
    ([], "plus-yetkisi-yok"),
    ([_abonelik(yetki="baska_yetki")], "plus-yetkisi-yok"),
    # Ek süre: RevenueCat erişim veriyor ama dönem sonu geçmiş ve v2'de
    # ek sürenin bitişi yok (belge). "Süresi geçmiş" DEĞİL.
    ([_abonelik(status="in_grace_period", bitis_ms=_GECMIS_MS)],
     "erisim-var-bitis-gecmis"),
    ([_abonelik(bitis_ms=None)], "bitis-tarihi-yok"),
    ([_abonelik(store="promotional")], "magaza-kabul-edilmez"),
]
_CELISKILI_IDLER = ["bos", "baska-yetki", "ek-sure", "bitis-yok",
                    "promosyon"]
_TUTARLI_DURUMLAR = [
    ([_abonelik(gives_access=False, bitis_ms=_GECMIS_MS)], "suresi-gecmis"),
    ([_abonelik(gives_access=False)], "erisim-vermiyor"),
]
_TUTARLI_IDLER = ["suresi-gecmis", "erisim-yok"]


@uygulama_gerekir
@pytest.mark.parametrize("abonelikler,neden",
                         _CELISKILI_DURUMLAR + _TUTARLI_DURUMLAR,
                         ids=_CELISKILI_IDLER + _TUTARLI_IDLER)
def test_rest_yetki_yoksa_hedefe_kayit_yazilmaz_tarih_uydurulmaz(
        depo, rest, abonelikler, neden):
    rest(_liste(*abonelikler))
    yanit = _gonder(_transfer())
    assert yanit.status_code == 200
    assert yanit.json()["active"] is False
    assert yanit.json()["reason"] == neden
    assert _ABONELIK not in depo.docs
    assert "revenueEvents/tr1-hedef" not in depo.docs
    # Cüzdana yalnız TARİHSİZ tutma (musluk-3): ne hak ne tarih. Çelişkili
    # "yok"ta dönem bu hedefe gelebilir; tutarlı "yok"ta cüzdan doğmaz.
    if neden in revenuecat.CELISKILI_NEDENLER:
        assert set(depo.docs[_CUZDAN]) == {"hakVerilmeyenDonemTarihsiz",
                                           "updatedAt"}
    else:
        assert _CUZDAN not in depo.docs


@uygulama_gerekir
@pytest.mark.parametrize("abonelikler,neden", _CELISKILI_DURUMLAR,
                         ids=_CELISKILI_IDLER)
def test_rest_celiskili_yok_sessiz_kalmaz_uyari_ve_iz(depo, rest, caplog,
                                                      abonelikler, neden):
    """Olayın kendi sessizlik sınıfı: RevenueCat hedefi devrin alıcısı
    olarak andı, istemci erişimi görebilir, sunucu yazmadı. Eskiden boş
    liste yalnız INFO + 200'dü ve panelde iz yoktu (ölçüldü)."""
    rest(_liste(*abonelikler))
    with caplog.at_level(logging.INFO):
        _gonder(_transfer())
    assert any(k.levelno == logging.WARNING and neden in k.getMessage()
               for k in caplog.records)
    iz = depo.docs.get("adminAudit/transfer-rest-tr1-hedef")
    assert iz and iz["action"] == "billing.transfer_rest_yazilmadi"
    assert iz["params"]["neden"] == neden and iz["targetUid"] == "hedef"


@uygulama_gerekir
@pytest.mark.parametrize("abonelikler,neden", _TUTARLI_DURUMLAR,
                         ids=_TUTARLI_IDLER)
def test_rest_tutarli_yok_panel_izi_birakmaz(depo, rest, abonelikler, neden):
    """RevenueCat de erişim VERMİYOR: istemci ve sunucu tutarlı, olağan
    devir (süresi geçmiş aboneliğin başka hesaba geri yüklenmesi)."""
    rest(_liste(*abonelikler))
    _gonder(_transfer())
    assert _izler(depo) == []


@uygulama_gerekir
def test_rest_celiskili_neden_tutarli_olanin_sesini_bastirmaz(depo, rest):
    """Süresi geçmiş eski abonelik listede ÖNCE gelse de ek süredeki
    abonelik sessiz INFO'ya gömülmez."""
    rest(_liste(_abonelik(gives_access=False, bitis_ms=_GECMIS_MS),
                _abonelik(status="in_grace_period", bitis_ms=_GECMIS_MS)))
    yanit = _gonder(_transfer())
    assert yanit.json()["reason"] == "erisim-var-bitis-gecmis"
    assert _izler(depo, "billing.transfer_rest_yazilmadi")


@uygulama_gerekir
def test_rest_yetki_yoksa_hedefin_mevcut_kaydina_dokunulmaz(depo, rest):
    mevcut = {"active": True, "productId": "rytho_plus_monthly",
              "expiresAt": _GELECEK, "lastEvent": "RENEWAL"}
    depo.docs[_ABONELIK] = dict(mevcut)
    rest(_liste())
    _gonder(_transfer())
    assert depo.docs[_ABONELIK] == mevcut


@uygulama_gerekir
def test_rest_baska_yetki_gorulunce_anahtar_adlari_uyarilir(depo, rest,
                                                           caplog):
    """`lookup_key == panel kimliği` eşitliği belgede yazmıyor; ilk canlı
    çağrıda görünsün diye görülen anahtarlar WARNING'e yazılır."""
    rest(_liste(_abonelik(yetki="rytho_plus")))
    with caplog.at_level(logging.WARNING):
        _gonder(_transfer())
    assert any("rytho_plus" in k.getMessage() for k in caplog.records)


@uygulama_gerekir
def test_rest_musteri_yoksa_yetki_yok_sayilir_ve_uyarilir(depo, rest,
                                                         caplog):
    rest(_Yanit(404, {"type": "resource_missing"}))
    with caplog.at_level(logging.WARNING):
        yanit = _gonder(_transfer())
    assert yanit.status_code == 200 and yanit.json()["active"] is False
    assert _ABONELIK not in depo.docs
    assert any(k.levelno >= logging.WARNING and "404" in k.getMessage()
               for k in caplog.records)
    assert _izler(depo, "billing.transfer_rest_musteri_yok")


# ---------------------------------------------------------------------------
# Anahtar ve hatalar
# ---------------------------------------------------------------------------

@uygulama_gerekir
def test_rest_anahtari_yokken_bugunku_davranis_ve_acik_uyari(depo, caplog):
    """Pin anahtarı boşaltıyor: üretimin "yedek kapalı" dalı. Hedefe yazım
    yok, ama artık INFO değil WARNING + panel izi."""
    with caplog.at_level(logging.WARNING):
        yanit = _gonder(_transfer())
    assert yanit.status_code == 200
    assert yanit.json()["reason"] == "rest-anahtari-yok"
    assert _ABONELIK not in depo.docs
    assert any(k.levelno == logging.WARNING and "REST" in k.getMessage()
               for k in caplog.records)
    iz = _izler(depo, "billing.transfer_kaynak_yok")
    assert iz and iz[0]["targetUid"] == "hedef"
    assert iz[0]["params"]["eventId"] == "tr1"


@uygulama_gerekir
def test_rest_zaman_asiminda_503_ve_yeniden_deneme_cift_kredi_vermez(depo,
                                                                     rest):
    """Geçici hata 503 → RevenueCat aynı olayı yeniden yollar. İkinci
    geçişte cüzdan devri defter işaretiyle tekrar etmez, gelir kaydı tek."""
    anonim = "$RCAnonymousID:paketci"
    depo.docs[f"users/{anonim}/private/wallet"] = {"purchased": 50}
    depo.docs[_CUZDAN] = {"purchased": 30}
    rest(httpx.ConnectTimeout("zaman asimi"), _liste(_abonelik()))
    govde = _transfer(transferred_from=[anonim, "silinmis"])
    ilk = _gonder(govde)
    assert ilk.status_code == 503
    assert _ABONELIK not in depo.docs
    ikinci = _gonder(govde)
    assert ikinci.status_code == 200
    assert depo.docs[_CUZDAN]["purchased"] == 80
    assert depo.docs[_ABONELIK]["active"] is True
    assert [k for k in depo.docs if k.startswith("revenueEvents/")] == [
        "revenueEvents/tr1-hedef"]
    # Çok kaynaklı devirde cüzdan devri var olmayan kaynağı da sıfırlayıp
    # YARATIYORDU (ölçüldü): silinmiş hesaba cüzdan zombisi.
    assert "users/silinmis/private/wallet" not in depo.docs
    assert "users/silinmis/private/subscription" not in depo.docs


@uygulama_gerekir
@pytest.mark.parametrize("kod", [500, 503, 423])
def test_rest_sunucu_hatasinda_webhook_503_doner(depo, rest, kod):
    rest(_Yanit(kod, {}))
    assert _gonder(_transfer()).status_code == 503
    assert _ABONELIK not in depo.docs


@uygulama_gerekir
def test_rest_429_bir_kez_bekleyip_yeniden_dener(depo, rest):
    sahte = rest(_Yanit(429, {}, {"Retry-After": "1"}), _liste(_abonelik()))
    assert _gonder(_transfer()).status_code == 200
    assert sahte.uykular == [1.0]
    assert len(sahte.istekler) == 2
    assert depo.docs[_ABONELIK]["active"] is True


@uygulama_gerekir
def test_rest_429_surerse_webhook_503_doner(depo, rest):
    sahte = rest(_Yanit(429, {}, {"Retry-After": "1"}),
                 _Yanit(429, {}, {"Retry-After": "1"}))
    assert _gonder(_transfer()).status_code == 503
    assert len(sahte.istekler) == 2


@uygulama_gerekir
def test_rest_429_uzun_beklemede_istek_icinde_beklenmez(depo, rest):
    """20 sn beklemek bütçeye sığsa da webhook süresinin yarısını yerdi;
    RevenueCat'in dakikalar sonraki kendi yeniden denemesi kullanılır.
    (20 sn bilerek bütçenin İÇİNDE: dışında olsaydı bu testi bütçe
    kontrolü de yeşil tutardı ve 2 sn tavanı ölçülmemiş olurdu.)"""
    sahte = rest(_Yanit(429, {"backoff_ms": 20000}))
    assert _gonder(_transfer()).status_code == 503
    assert sahte.uykular == [] and len(sahte.istekler) == 1


@uygulama_gerekir
@pytest.mark.parametrize("yanit,neden", [
    (_Yanit(401, {}), "http-401"),
    (_Yanit(403, {}), "http-403"),
    (_Yanit(200, ValueError("json degil")), "bozuk-yanit"),
    (_Yanit(200, {"items": "liste-degil"}), "bozuk-yanit"),
], ids=["401", "403", "json-degil", "items-bozuk"])
def test_rest_kalici_hata_200_ve_denetim_izi_kayit_yazilmaz(depo, rest,
                                                           caplog, yanit,
                                                           neden):
    rest(yanit)
    with caplog.at_level(logging.ERROR):
        sonuc = _gonder(_transfer())
    assert sonuc.status_code == 200 and sonuc.json()["active"] is False
    assert _ABONELIK not in depo.docs
    assert any(k.levelno == logging.ERROR for k in caplog.records)
    iz = _izler(depo, "billing.transfer_rest_hatasi")
    assert iz and iz[0]["params"]["neden"] == neden


@uygulama_gerekir
def test_rest_gecici_hata_izi_olay_basina_tek_kayit(depo, rest):
    rest(_Yanit(500, {}), _Yanit(502, {}), _Yanit(503, {}),
         _liste(_abonelik()))
    for _ in range(3):
        assert _gonder(_transfer()).status_code == 503
    assert _gonder(_transfer()).status_code == 200
    izler = [k for k in depo.docs if k.startswith("adminAudit/")]
    assert izler == ["adminAudit/transfer-rest-tr1-hedef"]
    iz = depo.docs["adminAudit/transfer-rest-tr1-hedef"]
    assert iz["params"]["deneme"] == 3
    assert iz["action"] == "billing.transfer_rest_cozuldu"


@uygulama_gerekir
def test_rest_gecici_izi_sonra_tutarli_yok_gelince_cozuldu_olur(depo, rest):
    """Geçici iz yalnız aktif sonuçta çözülüyordu; 503 sonra "yok" gelince
    panelde sonuçlanmış olay "geçici hata" adıyla kalıyordu (ölçüldü)."""
    rest(_Yanit(503, {}),
         _liste(_abonelik(gives_access=False, bitis_ms=_GECMIS_MS)))
    assert _gonder(_transfer()).status_code == 503
    assert _gonder(_transfer()).status_code == 200
    iz = depo.docs["adminAudit/transfer-rest-tr1-hedef"]
    assert iz["action"] == "billing.transfer_rest_cozuldu"
    assert iz["params"]["sonuc"] == "yok/suresi-gecmis"
    assert iz["params"]["deneme"] == 1


@uygulama_gerekir
def test_rest_gecici_izi_sonra_kalici_hata_gelince_kalici_adini_alir(depo,
                                                                     rest):
    rest(_Yanit(503, {}), _Yanit(401, {}))
    _gonder(_transfer())
    _gonder(_transfer())
    izler = [k for k in depo.docs if k.startswith("adminAudit/")]
    assert izler == ["adminAudit/transfer-rest-tr1-hedef"]
    iz = depo.docs["adminAudit/transfer-rest-tr1-hedef"]
    assert iz["action"] == "billing.transfer_rest_hatasi"
    assert iz["params"]["neden"] == "http-401"


@uygulama_gerekir
def test_basarili_rest_devri_panele_iz_birakmaz(depo, rest):
    """`_rest_izini_coz` iz yokken YAZMAMALI: yoksa her başarılı devir
    panelde başıboş bir "çözüldü" satırı doğururdu."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert _izler(depo) == []


@uygulama_gerekir
@pytest.mark.parametrize("anahtar", [
    "﻿sk_utf16",           # PS 5.1 `>` ile yazılmış dosyanın BOM'u
    "sk_ic\nsatir_sonu",        # ortada satır sonu (`.strip()` geçirir)
    "sk_ic\x00nul",
], ids=["bom", "ortada-satir-sonu", "nul"])
def test_rest_anahtar_bicimi_bozuksa_aga_cikilmaz_kalici_iz(depo, rest,
                                                            monkeypatch,
                                                            anahtar):
    """Ölçüldü (gerçek httpx, yerel sunucu): ortadaki satır sonu h11'de
    `LocalProtocolError` veriyor ve o `TransportError` alt sınıfı olduğu
    için "geçici ağ hatası" sayılıyordu — her TRANSFER 503, ~80 dk yeniden
    deneme, kayıp ve panelde "geçici" adı. Kalıcı bir yapılandırma hatası
    doğru adıyla, ağa çıkmadan söylenmeli."""
    sahte = rest(_liste(_abonelik()))
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", anahtar)
    yanit = _gonder(_transfer())
    assert yanit.status_code == 200
    assert sahte.kurulumlar == [] and sahte.istekler == []
    iz = depo.docs["adminAudit/transfer-rest-tr1-hedef"]
    assert iz["action"] == "billing.transfer_rest_hatasi"
    assert iz["params"]["neden"] == "anahtar-bicimi"


@uygulama_gerekir
def test_rest_istek_kurulamazsa_kalici_sayilir_gecici_degil(depo, rest):
    rest(httpx.LocalProtocolError("Illegal header value"))
    yanit = _gonder(_transfer())
    assert yanit.status_code == 200
    iz = depo.docs["adminAudit/transfer-rest-tr1-hedef"]
    assert iz["action"] == "billing.transfer_rest_hatasi"
    assert iz["params"]["neden"] == "istek-kurulamadi"


@uygulama_gerekir
def test_rest_hata_yanit_govdesine_hata_ayrintisi_koymaz(depo, rest):
    rest(httpx.ConnectError(f"baglanti {ANAHTAR}"))
    yanit = _gonder(_transfer())
    assert yanit.status_code == 503
    assert yanit.json() == {"detail": "revenuecat_rest_unavailable"}


def test_webhook_olay_dongusunu_bloklamaz():
    """`async def` içinde eşzamanlı REST + Firestore çağrısı olay döngüsünü
    kilitler; düz `def` iş parçacığı havuzunda koşar."""
    from api import billing
    assert not inspect.iscoroutinefunction(billing.revenuecat_webhook)


def test_rest_istemci_zaman_asimi_webhook_butcesinin_altinda(rest):
    """RevenueCat 60 sn içinde yanıt görmezse bağlantıyı keser."""
    sahte = rest(_liste())
    revenuecat.guncel_plus_yetkisi("hedef")
    assert sahte.kurulumlar == [revenuecat._ZAMAN_ASIMI]
    zaman = revenuecat._ZAMAN_ASIMI
    assert revenuecat.ISTEK_TAVANI_SN == zaman.connect + zaman.write + zaman.read
    # Bütçe yeni isteği ancak bir istek süresi kalmışsa başlatıyor; son
    # istek bir istek süresi daha taşsa bile duvarın altında kalınmalı.
    assert (revenuecat.WEBHOOK_REST_BUTCESI_SN
            + revenuecat.ISTEK_TAVANI_SN) < 60


def test_rest_sure_butcesi_dolunca_yeni_istek_baslatilmaz(rest, monkeypatch):
    sahte = rest(_liste(next_page=(
        f"/v2/projects/{PROJE}/customers/hedef/subscriptions"
        "?starting_after=sub1")), _liste(_abonelik()))
    saat = iter([0.0, 0.0, 100.0, 100.0, 100.0])
    monkeypatch.setattr(revenuecat, "_saat", lambda: next(saat))
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert sonuc.durum == "okunamadi" and sonuc.gecici
    assert sonuc.neden == "sure-butcesi"
    assert len(sahte.istekler) == 1


def _saat_dizisi(monkeypatch, *degerler):
    """`revenuecat._saat` sırayla bu değerleri, sonra hep sonuncuyu döner."""
    kalan = list(degerler)

    def saat():
        return kalan.pop(0) if len(kalan) > 1 else kalan[0]

    monkeypatch.setattr(revenuecat, "_saat", saat)


@uygulama_gerekir
def test_rest_hedefler_tek_butceyi_paylasir(depo, rest, monkeypatch):
    """Her hedefe ayrı 40 sn verilseydi iki hedefli devir 60 sn duvarını
    aşar; RevenueCat bağlantıyı keser, 503 bile dönmez, iz yazılmaz.
    Saat: bütçe 0'da kurulur (son an 40), ilk hedef 0'da sorulur, ikinci
    hedefe sıra geldiğinde saat 35 — tek istek süresi (11 sn) sığmaz."""
    depo.docs["users/ikinci"] = {"displayName": "I"}
    sahte = rest(_liste(_abonelik()), _liste(_abonelik()))
    _saat_dizisi(monkeypatch, 0.0, 0.0, 35.0)
    yanit = _gonder(_transfer(transferred_to=["hedef", "ikinci"]))
    assert yanit.status_code == 503
    assert len(sahte.istekler) == 1
    iz = depo.docs["adminAudit/transfer-rest-tr1-ikinci"]
    assert iz["params"]["neden"] == "sure-butcesi"


def test_rest_429_backoff_ms_saniyeye_cevrilir(rest):
    sahte = rest(_Yanit(429, {"backoff_ms": 1500}), _liste(_abonelik()))
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert sonuc.durum == "aktif"
    assert sahte.uykular == [1.5]


def test_rest_429_beklemesi_butceye_sigmazsa_beklenmez(rest, monkeypatch):
    """2 sn tavanın İÇİNDE bir bekleme bile, kalan bütçeye (bekleme + bir
    istek süresi) sığmıyorsa istek içinde beklenmez: 503 ve RevenueCat'in
    kendi yeniden denemesi."""
    sahte = rest(_Yanit(429, {}, {"Retry-After": "2"}), _liste(_abonelik()))
    _saat_dizisi(monkeypatch, 0.0, 0.0, 30.0)
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert (sonuc.durum, sonuc.gecici) == ("okunamadi", True)
    assert sahte.uykular == [] and len(sahte.istekler) == 1


def test_rest_sonraki_sayfa_baska_adrese_isaret_ederse_izlenmez(rest):
    """`next_page` başka bir makineye işaret ederse izlenmez: o istek gizli
    anahtarı da oraya taşırdı."""
    sahte = rest(_liste(next_page="https://kotu.example/v2/x?starting_after=1"),
                 _liste(_abonelik()))
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert sonuc.durum == "okunamadi" and sonuc.neden == "bozuk-yanit"
    assert len(sahte.istekler) == 1


def test_rest_sayfali_yanit_birlestirilir(rest):
    sahte = rest(_liste(_abonelik(yetki="baska"), next_page=(
        f"/v2/projects/{PROJE}/customers/hedef/subscriptions"
        "?starting_after=sub1")), _liste(_abonelik()))
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert sonuc.durum == "aktif"
    assert sahte.istekler[1]["url"].endswith("?starting_after=sub1")


def test_rest_sayfa_tavani_okunamadi_sayilir_yok_degil(rest):
    """Okunmamış sayfada aktif abonelik olabilirdi: "yok" demek ölçülmeyeni
    söylemek olurdu."""
    sonraki = (f"/v2/projects/{PROJE}/customers/hedef/subscriptions"
               "?starting_after=x")
    rest(*[_liste(next_page=sonraki)
           for _ in range(revenuecat._SAYFA_TAVANI)])
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert sonuc.durum == "okunamadi" and sonuc.neden == "sayfa-tavani"


# ---------------------------------------------------------------------------
# Hedefler
# ---------------------------------------------------------------------------

@uygulama_gerekir
def test_rest_her_hedef_icin_ayri_sorgulanir(depo, rest):
    depo.docs["users/ikinci"] = {"displayName": "I"}
    sahte = rest(_liste(_abonelik()), _liste(_abonelik()))
    _gonder(_transfer(transferred_to=["hedef", "ikinci"]))
    assert [i["url"].split("/customers/")[1].split("/")[0]
            for i in sahte.istekler] == ["hedef", "ikinci"]
    assert depo.docs["users/ikinci/private/subscription"]["active"] is True


@uygulama_gerekir
def test_rest_bir_hedef_gecici_dusse_503_ve_tekrar_idempotent(depo, rest):
    depo.docs["users/ikinci"] = {"displayName": "I"}
    rest(_liste(_abonelik()), httpx.ReadTimeout("yavas"),
         _liste(_abonelik()), _liste(_abonelik()))
    govde = _transfer(transferred_to=["hedef", "ikinci"])
    assert _gonder(govde).status_code == 503
    assert _gonder(govde).status_code == 200
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs["users/ikinci/private/subscription"]["active"] is True
    assert sorted(k for k in depo.docs if k.startswith("revenueEvents/")) == [
        "revenueEvents/tr1-hedef", "revenueEvents/tr1-ikinci"]


@uygulama_gerekir
def test_anonim_hedef_icin_rest_cagrilmaz(depo, rest):
    sahte = rest()
    anonim = "$RCAnonymousID:abc"
    yanit = _gonder(_transfer(transferred_to=[anonim]))
    assert yanit.json()["reason"] == "anonim-hedef"
    assert sahte.kurulumlar == []
    assert f"users/{anonim}/private/subscription" not in depo.docs
    assert f"users/{anonim}/private/wallet" not in depo.docs


def test_rest_kimlik_yolda_kodlanir(rest):
    sahte = rest(_liste())
    revenuecat.guncel_plus_yetkisi("a/b$:c")
    url = sahte.istekler[0]["url"]
    assert url == (f"https://api.revenuecat.com/v2/projects/{PROJE}/"
                   "customers/a%2Fb%24%3Ac/subscriptions?limit=100")


# ---------------------------------------------------------------------------
# Cüzdan: REST devri aylık hakkı VERMEZ (sahip kararı)
# ---------------------------------------------------------------------------

@uygulama_gerekir
def test_rest_devri_hedefin_satin_alinmis_bakiyesine_dokunmaz(depo, rest):
    depo.docs[_CUZDAN] = {"purchased": 30}
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert depo.docs[_CUZDAN]["purchased"] == 30


class _Islem:
    """`_spend_txn`in istediği kadar transaction: yazımı dokümana geçirir."""

    def set(self, ref, veri):
        ref.set(veri)


@uygulama_gerekir
@pytest.mark.parametrize("cuzdan", [
    None,
    {"purchased": 0},
    {"allowance": 60, "purchased": 0,
     "allowanceExpiresAt": dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)},
], ids=["cuzdan-yok", "yalniz-deneme-bakiyesi-bitmis", "olu-donem-60"])
def test_rest_yolunda_tembel_tazeleme_hak_uretmez(depo, rest, cuzdan):
    """Ö3: REST kaydı yazıldığı an `get_wallet` ve `_spend_txn` hakkı
    kendiliğinden 100'e çekiyordu (ölçüldü). Hesap silme izi götürdüğü için
    her "sil → yeni hesap → geri yükle" döngüsü +100 olurdu."""
    if cuzdan is not None:
        depo.docs[_CUZDAN] = dict(cuzdan)
    rest(_liste(_abonelik()))
    _gonder(_transfer())

    assert wallet.get_wallet("hedef")["allowance"] == 0
    ref = depo.document(_CUZDAN)
    assert wallet._spend_txn(_Islem(), ref, "hedef", "natal", 5) is False
    assert depo.docs[_CUZDAN]["allowanceExpiresAt"] == _GELECEK


@uygulama_gerekir
def test_rest_devri_canli_donem_hakkini_azaltmaz(depo, rest):
    """Hak yalnız YUKARI çekilir kuralının öteki yüzü: canlı dönemin hakkı
    (işaret gelecekte) REST devrinde dokunulmadan kalır."""
    canli = dt.datetime(2099, 1, 1, tzinfo=dt.timezone.utc)
    depo.docs[_CUZDAN] = {"allowance": 40, "purchased": 5,
                          "allowanceExpiresAt": canli}
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert depo.docs[_CUZDAN]["allowance"] == 40
    assert depo.docs[_CUZDAN]["purchased"] == 5


@uygulama_gerekir
def test_rest_devri_isaret_zaten_ilerideyse_cuzdana_yazmaz(depo, rest):
    depo.docs[_CUZDAN] = {"allowance": 70, "allowanceExpiresAt": _GELECEK}
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert not [y for y in depo.yazimlar if y[1] == _CUZDAN]
    assert depo.docs[_CUZDAN]["allowance"] == 70


@uygulama_gerekir
def test_rest_sonrasi_bir_sonraki_yenilemede_hak_normal_gelir(depo, rest):
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    wallet.reset_allowance("hedef", _DAHA_GELECEK, olay="RENEWAL")
    assert depo.docs[_CUZDAN]["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE
    assert depo.docs[_CUZDAN]["allowanceExpiresAt"] == _DAHA_GELECEK


def _olay(tur, **ek):
    return {"type": tur, "id": f"{tur.lower()}-1", "app_user_id": "hedef",
            "product_id": "rytho_plus_monthly", "store": "APP_STORE", **ek}


@uygulama_gerekir
def test_rest_devrinden_sonra_bitissiz_geri_acma_hak_vermez(depo, rest):
    """Ölçüldü: REST devri hakkı tuttu, ardından aynı dönemde son
    kullanmasız UNCANCELLATION `reset_allowance`ın K2 dalında 0 → 100
    yaptı (cüzdanda K2 bayrağı yok). Hesap silme izi götürdüğü için
    "sil → yeni hesap → geri yükle → iptal/geri aç" her döngüde +100."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert _gonder(_olay("UNCANCELLATION")).status_code == 200
    cuzdan = depo.docs[_CUZDAN]
    assert int(cuzdan.get("allowance", 0) or 0) == 0
    assert not cuzdan.get("allowanceGrantedWithoutExpiry")
    assert wallet.get_wallet("hedef")["allowance"] == 0


@uygulama_gerekir
@pytest.mark.parametrize("olay", ["CANCELLATION", "UNCANCELLATION"])
def test_rest_devrinden_sonra_ayni_donemin_sapmali_bitisi_hak_vermez(
        depo, rest, olay):
    """REST `current_period_ends_at` ile webhook `expiration_at_ms`in aynı
    milisaniyeyi taşıdığı ölçülmedi. 1 sn sapma "işaret ileri gitti"
    sayılıyordu: CANCELLATION'da tembel tazeleme (ölçüldü 0 → 100),
    UNCANCELLATION'da `reset_allowance`."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    _gonder(_olay(olay, expiration_at_ms=_GELECEK_MS + 1000))
    assert wallet.get_wallet("hedef")["allowance"] == 0
    ref = depo.document(_CUZDAN)
    assert wallet._spend_txn(_Islem(), ref, "hedef", "natal", 5) is False
    assert int(depo.docs[_CUZDAN].get("allowance", 0) or 0) == 0


@uygulama_gerekir
def test_rest_devrinden_sonra_gercek_yenileme_hakki_verir_ve_tutulani_kaldirir(
        depo, rest):
    """Tutulan dönem kalıcı bir kilit DEĞİL: gerçek yeni dönem hakkı verir
    ve sonraki dönemlerin sapmasını yutmamak için alan temizlenir."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert depo.docs[_CUZDAN]["hakVerilmeyenDonemSonu"] == _GELECEK
    _gonder(_olay("RENEWAL", expiration_at_ms=_DAHA_GELECEK_MS))
    cuzdan = depo.docs[_CUZDAN]
    assert cuzdan["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE
    assert cuzdan["allowanceExpiresAt"] == _DAHA_GELECEK
    assert cuzdan.get("hakVerilmeyenDonemSonu") is None


@uygulama_gerekir
def test_rest_devrinden_sonra_tembel_tazeleme_yeni_donemde_hak_verir(depo,
                                                                    rest):
    """Webhook'un RENEWAL'ı kaçarsa (abonelik kaydı başka yoldan ileri
    gitti) tembel tazeleme yeni dönemin hakkını verir ve tutulanı siler."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    depo.docs[_ABONELIK] = {**depo.docs[_ABONELIK],
                            "expiresAt": _DAHA_GELECEK}
    ref = depo.document(_CUZDAN)
    assert wallet._spend_txn(_Islem(), ref, "hedef", "natal", 5) is True
    cuzdan = depo.docs[_CUZDAN]
    assert cuzdan["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE - 5
    assert cuzdan.get("hakVerilmeyenDonemSonu") is None


def test_harcama_k2_bayragini_silmez(monkeypatch):
    """Eski `_spend_txn` dört alanı TAM `set` ile yazıyordu: K2 bayrağı ilk
    harcamada gidiyor, ikinci son kullanmasız olay hakkı yeniden 100'e
    dolduruyordu — bayrağın önlemek için var olduğu musluk."""
    from _sahte_firestore import SahteFirestore
    from core import entitlements
    depo = SahteFirestore({"users/u/private/wallet": {
        "allowance": 100, "purchased": 0,
        "allowanceGrantedWithoutExpiry": True}})
    monkeypatch.setattr("core.firestore.get_client", lambda: depo)
    monkeypatch.setattr(entitlements, "get_subscription",
                        lambda _u: {"active": True, "expiresAt": None})
    ref = depo.document("users/u/private/wallet")
    assert wallet._spend_txn(_Islem(), ref, "u", "natal", 60) is True
    assert depo.docs["users/u/private/wallet"][
        "allowanceGrantedWithoutExpiry"] is True
    wallet.reset_allowance("u", None, olay="UNCANCELLATION")
    assert depo.docs["users/u/private/wallet"]["allowance"] == 40


def _arada_olay(monkeypatch, olay):
    """REST okuması bittikten SONRA, TRANSFER yazmadan ÖNCE aynı kimliğe
    bir olay işlenir: `def` webhook'un aynı örnekteki paralel koşusu."""
    asil = revenuecat.guncel_plus_yetkisi

    def arada(uid, **kw):
        sonuc = asil(uid, **kw)
        assert _gonder(olay).status_code == 200
        return sonuc

    monkeypatch.setattr(revenuecat, "guncel_plus_yetkisi", arada)


@uygulama_gerekir
def test_rest_okumasi_surerken_gelen_yenileme_ezilmez(depo, rest,
                                                     monkeypatch):
    """Webhook `def`: aynı örnekte paralel koşabiliyor. REST çağrısı
    sürerken işlenen RENEWAL (2101) TRANSFER'in `set()`iyle 2100'e ve
    `kaynak: revenuecat-rest`e eziliyordu (ölçüldü) — kullanıcı ödediği
    dönemin bir kısmında kilitli kalırdı."""
    rest(_liste(_abonelik()))
    _arada_olay(monkeypatch, _olay("RENEWAL", id="yenileme-arada",
                                   expiration_at_ms=_DAHA_GELECEK_MS))
    assert _gonder(_transfer()).status_code == 200
    kayit = depo.docs[_ABONELIK]
    assert kayit["expiresAt"] == _DAHA_GELECEK
    assert kayit.get("kaynak") is None
    assert kayit["lastEvent"] == "RENEWAL"
    # Devir yine zaman çizelgesine girer.
    assert "revenueEvents/tr1-hedef" in depo.docs


@uygulama_gerekir
def test_rest_okumasi_surerken_gelen_iade_ezilmez(depo, rest, monkeypatch):
    """Aynı yarışın erişimi KAPATAN yüzü: REST "aktif" dedikten sonra
    işlenen iade, bayat okumayla yeniden açılmamalı. Bu hâli yalnız
    "kayıt okumadan yeni" kapısı tutar (kayıt pasif, "olay kaydı güncel"
    kapısı ona bakmaz)."""
    rest(_liste(_abonelik()))
    _arada_olay(monkeypatch, {
        "type": "CANCELLATION", "cancel_reason": "CUSTOMER_SUPPORT",
        "id": "iade-arada", "app_user_id": "hedef",
        "product_id": "rytho_plus_monthly", "store": "APP_STORE",
        "expiration_at_ms": _GECMIS_MS, "price": -4.99})
    yanit = _gonder(_transfer())
    assert yanit.status_code == 200
    assert depo.docs[_ABONELIK]["active"] is False
    assert depo.docs[_ABONELIK].get("kaynak") is None
    assert yanit.json()["active"] is False


@uygulama_gerekir
def test_rest_olayla_dogrulanmis_guncel_kaydi_ezmez(depo, rest):
    """Hedefin olayla yazılmış aktif kaydı REST'inkinden geride değilse
    REST ona bir şey eklemez; ezmek ölçülmüş ürünü kaybettirebilir ve
    kaydı "henüz doğrulanmadı" diye etiketlerdi."""
    depo.docs[_ABONELIK] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _DAHA_GELECEK, "lastEvent": "INITIAL_PURCHASE",
        "updatedAt": dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)}
    onceki = dict(depo.docs[_ABONELIK])
    rest(_liste(_abonelik(urunler=_YOK)))
    yanit = _gonder(_transfer())
    assert yanit.json()["active"] is True
    assert depo.docs[_ABONELIK] == onceki
    assert _CUZDAN not in depo.docs


@uygulama_gerekir
def test_rest_kendi_eski_kaydini_gunceller(depo, rest):
    """Bekçinin öteki yüzü: önceki REST kaydı (`kaynak` dolu) ya da
    pasif kayıt yeni ölçümle güncellenir."""
    depo.docs[_ABONELIK] = {
        "active": True, "kaynak": "revenuecat-rest",
        "expiresAt": _DAHA_GELECEK,
        "updatedAt": dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)}
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["expiresAt"] == _GELECEK


@uygulama_gerekir
def test_rest_kaydi_users_dokumani_yokken_de_yazilir(depo, rest):
    """`users/{uid}`i istemci kuruyor; kurulumu bitmemiş yeni hesap da
    satın al/geri yükle'ye basabilir. Atlamak onu tam bu olayın sınıfında
    kilitli bırakırdı."""
    del depo.docs["users/hedef"]
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert depo.docs[_ABONELIK]["active"] is True


@uygulama_gerekir
def test_rest_paket_urunu_abonelik_sayilmaz(depo, rest):
    paket = next(iter(wallet.TOKEN_PACKS))
    rest(_liste(_abonelik(magaza_urun=paket)))
    yanit = _gonder(_transfer())
    assert yanit.json()["active"] is False
    assert _ABONELIK not in depo.docs


@uygulama_gerekir
def test_rest_ortam_olculmezse_olayinki_kalir(depo, rest):
    rest(_liste(_abonelik(ortam=None)))
    _gonder(_transfer(environment="SANDBOX"))
    assert depo.docs["revenueEvents/tr1-hedef"]["environment"] == "SANDBOX"


@uygulama_gerekir
def test_rest_devri_k2_bayrakli_canli_hakki_sifirlamaz(depo, rest):
    """Son kullanmasız verilmiş hak (bayrak True, işaret geçmişte) canlı
    olabilir: "ölü dönem" sayılıp sıfırlanmamalı."""
    depo.docs[_CUZDAN] = {
        "allowance": 100, "purchased": 0,
        "allowanceGrantedWithoutExpiry": True,
        "allowanceExpiresAt": dt.datetime(2020, 1, 1,
                                          tzinfo=dt.timezone.utc)}
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    assert depo.docs[_CUZDAN]["allowance"] == 100


@uygulama_gerekir
def test_cuzdan_isareti_abonelik_kaydindan_once_yazilir(depo, rest):
    """Sıra tersine olsaydı aradaki bir harcama hakkı tazeleyip işareti
    yazardı ve önlem "işaret zaten X" deyip musluğu açık bırakırdı."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    yollar = [y[1] for y in depo.yazimlar]
    assert yollar.index(_CUZDAN) < yollar.index(_ABONELIK)


# ---------------------------------------------------------------------------
# Dönem sınıfı: dönem BAŞLATAN olay ile dönem ORTASI olay ayrı (2026-12-14)
# ---------------------------------------------------------------------------

#: Literal BİLEREK: parametreler modül yüklenirken kurulur ve bekçiler
#: üretim kümesinden türeseydi küme boşalınca sessizce sıfır vaka koşardı.
#: Eşitliği `test_her_etkinlestiren_olay_bir_donem_sinifinda` tutar.
_DONEM_ORTASI = ["PRODUCT_CHANGE", "SUBSCRIPTION_EXTENDED", "UNCANCELLATION"]


def _harca(uid, adet):
    """Gerçek harcama gövdesi (tembel tazeleme dahil), sahte depoda."""
    from core import firestore as fs
    ref = fs.get_client().document(f"users/{uid}/private/wallet")
    return wallet._spend_txn(_Islem(), ref, uid, "natal", adet)


def _sil(uid):
    """GERÇEK hesap silme: `private/*` (abonelik, cüzdan, defter) gider."""
    from services import account_service
    account_service.delete_account(uid)


def test_her_etkinlestiren_olay_bir_donem_sinifinda():
    """`reset_allowance` hak kararını olayın SINIFINA göre veriyor. Yeni bir
    etkinleştiren olay sınıfsız eklenirse "olay bilinmiyor" dalına düşer ve
    sessizce eski davranışa döner; iki küme de ayrık olmalı."""
    from api import billing
    assert (wallet.DONEM_BASLATAN_OLAYLAR | wallet.DONEM_ORTASI_OLAYLAR
            == billing._ACTIVATING_EVENTS)
    assert not wallet.DONEM_BASLATAN_OLAYLAR & wallet.DONEM_ORTASI_OLAYLAR
    assert sorted(wallet.DONEM_ORTASI_OLAYLAR) == _DONEM_ORTASI


@uygulama_gerekir
def test_bitissiz_alim_bayragi_sonraki_yasam_dongusunu_yutmaz(depo, rest):
    """cuzdan-1 (ölçüldü): K2 bayrağı harcamada artık silinmiyor ama
    EXPIRATION da onu indirmiyordu. Aylar sonra gelen bitişsiz yeniden alım
    bayrak kapısında dönüyor, ödeyen abone 0 hakla kalıyor ve harcaması
    PARAYLA aldığı paketten düşüyordu (eski/yeni: 100/0)."""
    assert _gonder(_olay("INITIAL_PURCHASE", id="ilk-1")).status_code == 200
    assert _harca("hedef", 60) is True
    _gonder(_olay("EXPIRATION", id="bitti-1", expiration_at_ms=_GECMIS_MS))
    depo.docs[_CUZDAN]["purchased"] = 50          # pasifken paket aldı
    assert _harca("hedef", 5) is True             # paketten düşer
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-2"))  # yeniden abone, bitişsiz
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    assert _harca("hedef", 5) is True
    assert depo.docs[_CUZDAN]["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE - 5)
    assert depo.docs[_CUZDAN]["purchased"] == 45, "paketin parası yandı"


@uygulama_gerekir
@pytest.mark.parametrize("tur", ["INITIAL_PURCHASE", "RENEWAL",
                                 "TRIAL_CONVERTED"])
def test_bitissiz_donem_baslatan_olay_yeni_donemde_verir_tekrarda_vermez(
        depo, rest, tur):
    """Dönem başlatan bitişsiz olay bayrağa değil OLAY KİMLİĞİNE bakar:
    yeni kimlik yeni dönemdir (100), aynı kimliğin tekrar teslimi
    (RevenueCat en az bir kez yolluyor) harcanmış hakkı geri doldurmaz."""
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-1"))
    assert _harca("hedef", 60) is True
    _gonder(_olay(tur, id="sonraki-1"))
    assert depo.docs[_CUZDAN]["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE
    assert _harca("hedef", 60) is True
    _gonder(_olay(tur, id="sonraki-1"))           # tekrar teslim
    assert depo.docs[_CUZDAN]["allowance"] == 40
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-1"))  # en eski olay da
    assert depo.docs[_CUZDAN]["allowance"] == 40


@uygulama_gerekir
@pytest.mark.parametrize("tur", _DONEM_ORTASI)
def test_ayni_donemde_bitissiz_donem_ortasi_olay_hakki_doldurmaz(depo, rest,
                                                                tur):
    """Onarımın amaçlanan yüzü korunur: dönem ortası olay (kimliği yeni
    olsa da) aynı dönemin harcanmış hakkını geri doldurmaz."""
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-1"))
    assert _harca("hedef", 60) is True
    _gonder(_olay(tur, id="orta-1"))
    _gonder(_olay(tur, id="orta-2"))
    assert depo.docs[_CUZDAN]["allowance"] == 40
    assert wallet.get_wallet("hedef")["allowance"] == 40


@uygulama_gerekir
@pytest.mark.parametrize("tur,sapma_ms", [
    ("RENEWAL", 0), ("RENEWAL", 1000), ("RENEWAL", -1000),
    ("INITIAL_PURCHASE", 0), ("TRIAL_CONVERTED", 0)])
def test_rest_donemiyle_ayni_donem_baslatan_olay_hakki_verir(depo, rest, tur,
                                                             sapma_ms):
    """olay-yeniden-3 (ölçüldü): REST, henüz işlenmemiş bir yenilemenin
    dönemini (X) okursa X "tutulan dönem" oluyor ve hemen ardından gelen
    RENEWAL(B, X) işaret eşitliği kapısında dönüyordu — hak bir ay sonra
    geliyordu. B adına gelen dönem başlatan olay o dönemi B'nin ödediğini
    söyler: tutma kalkar, hak verilir; tekrar teslim yine vermez."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    olay = _olay(tur, id="yen-b", expiration_at_ms=_GELECEK_MS + sapma_ms)
    assert _gonder(olay).status_code == 200
    cuzdan = depo.docs[_CUZDAN]
    assert cuzdan["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE
    assert cuzdan.get("hakVerilmeyenDonemSonu") is None
    assert _harca("hedef", 30) is True
    _gonder(olay)                                  # tekrar teslim
    assert depo.docs[_CUZDAN]["allowance"] == 70
    assert wallet.get_wallet("hedef")["allowance"] == 70


@uygulama_gerekir
def test_rest_503_sonrasi_ayni_donem_yenilemesi_hakki_verir(depo, rest):
    """Ölçülen sıra: TRANSFER 503, yeniden denemede REST yeni dönemi (X)
    gösterir, sonra RENEWAL(B, X) gelir. Sonuç sıraya bağlı olmamalı."""
    rest(httpx.ConnectTimeout("zaman asimi"), _liste(_abonelik()))
    assert _gonder(_transfer()).status_code == 503
    assert _gonder(_transfer()).status_code == 200
    _gonder(_olay("RENEWAL", id="yen-b", expiration_at_ms=_GELECEK_MS))
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)


@uygulama_gerekir
@pytest.mark.parametrize("tur", _DONEM_ORTASI)
@pytest.mark.parametrize("sapma_ms", [0, 1000])
def test_rest_donemiyle_ayni_donem_ortasi_olay_hak_vermez(depo, rest, tur,
                                                          sapma_ms):
    """Tutmayı yalnız dönem BAŞLATAN olay kaldırır: geri açma, ürün
    değişimi, uzatma o dönemin içinde düşer — kaldırsalardı "sil → geri
    yükle → iptal/geri aç" döngüsü yine +100 olurdu."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    _gonder(_olay(tur, id="orta-b", expiration_at_ms=_GELECEK_MS + sapma_ms))
    assert int(depo.docs[_CUZDAN].get("allowance", 0) or 0) == 0
    assert depo.docs[_CUZDAN]["hakVerilmeyenDonemSonu"] == _GELECEK
    assert wallet.get_wallet("hedef")["allowance"] == 0


# ---------------------------------------------------------------------------
# Silinmiş hesaba gelen olay + kopya yolu (olay-yeniden-1/2, 2026-12-14)
# ---------------------------------------------------------------------------

@uygulama_gerekir
@pytest.mark.parametrize("tur", ["CANCELLATION", "BILLING_ISSUE",
                                 "UNCANCELLATION", "PRODUCT_CHANGE",
                                 "SUBSCRIPTION_EXTENDED"])
def test_sil_olay_geri_yukle_dongusu_ayni_donemin_hakkini_yeniden_vermez(
        depo, rest, tur):
    """olay-yeniden-1 (ölçüldü: her turda +100). Silme ekranı "hesabı
    silmek aboneliği durdurmaz" diyor; kullanıcı mağazadan iptal edince
    olay SİLİNMİŞ A'ya gelir ve webhook A'ya aktif bir kayıt yazar. Bu kayıt
    devirde "kullanılabilir kaynak" sayılıp kopyalanıyor, REST'e hiç
    sorulmuyor ve tutma kurulmuyordu: B'nin işaretsiz cüzdanı tembel
    tazelemeyle 100 alıyordu. Geri açma/ürün değişimi/uzatmada ise
    `reset_allowance` silinmiş A'ya 100 haklı cüzdan doğuruyor, devir onu
    B'ye taşıyordu."""
    sahte = rest()
    depo.docs["users/a"] = {"displayName": "A"}
    _gonder(_olay("RENEWAL", id="yen-a", app_user_id="a",
                  expiration_at_ms=_GELECEK_MS))
    assert _harca("a", wallet.MONTHLY_TOKEN_ALLOWANCE) is True
    _sil("a")
    ek = {"expiration_at_ms": _GELECEK_MS}

    _gonder(_olay(tur, id=f"{tur}-a", app_user_id="a", **ek))
    _gonder(_transfer(id="tr-ab", transferred_from=["a"]))
    assert depo.docs[_ABONELIK]["active"] is True, "erişim açılmalı"
    assert wallet.get_wallet("hedef")["allowance"] == 0
    assert _harca("hedef", 5) is False

    # Döngünün ikinci turu: B silinir, aynı olay ona gelir, C'ye devredilir.
    _sil("hedef")
    depo.docs["users/c"] = {"displayName": "C"}
    _gonder(_olay(tur, id=f"{tur}-b", **ek))
    _gonder(_transfer(id="tr-bc", transferred_from=["hedef"],
                      transferred_to=["c"]))
    assert wallet.get_wallet("c")["allowance"] == 0
    assert _harca("c", 5) is False
    assert sahte.istekler == [], "kopya yolu REST'e gitmemeli"


def _bitissiz_zombi_kur():
    """A abone, dönemin hakkını harcar, silinir; mağazadan iptal eder ve
    (son kullanma TAŞIMAYAN) geri açma yapar: A'da cüzdansız, bitişsiz,
    aktif bir kayıt kalır."""
    from core import firestore as fs
    fs.get_client().docs["users/a"] = {"displayName": "A"}
    _gonder(_olay("RENEWAL", id="yen-a", app_user_id="a",
                  expiration_at_ms=_GELECEK_MS))
    assert _harca("a", wallet.MONTHLY_TOKEN_ALLOWANCE) is True
    _sil("a")
    _gonder(_olay("CANCELLATION", id="ip-a", app_user_id="a",
                  expiration_at_ms=_GELECEK_MS))
    _gonder(_olay("UNCANCELLATION", id="ga-a", app_user_id="a"))


@uygulama_gerekir
def test_cuzdansiz_bitissiz_kaynak_kaydi_rest_ile_olculur(depo, rest):
    """Artık yol (ölçüldü 2026-12-14: 100): bitişsiz kayıtta tutma için X
    yoktu; kopya hedefe işaretsiz cüzdan bırakıyor, B'deki ilk iptal
    (X taşır) tembel tazelemeyle o dönemin hakkını yeniden veriyordu.
    Cüzdansız kaynağın bitişsiz kaydı REST'e sorulur, tutma X'le kurulur."""
    sahte = rest(_liste(_abonelik()))
    _bitissiz_zombi_kur()
    yanit = _gonder(_transfer(id="tr-ab", transferred_from=["a"]))
    assert yanit.json().get("kaynak") == "revenuecat-rest"
    assert len(sahte.istekler) == 1
    _gonder(_olay("CANCELLATION", id="ip-b", expiration_at_ms=_GELECEK_MS))
    assert wallet.get_wallet("hedef")["allowance"] == 0
    assert _harca("hedef", 5) is False


@uygulama_gerekir
def test_cuzdansiz_bitissiz_kaynak_rest_kapaliyken_kopyalanir(depo):
    """REST'siz kurulumda yönlendirme erişimi kesmemeli: REST yolu orada
    hedefe HİÇBİR şey yazmıyor. Kopya sürer, kullanıcı erişimi alır."""
    _bitissiz_zombi_kur()
    _gonder(_transfer(id="tr-ab", transferred_from=["a"]))
    assert depo.docs[_ABONELIK]["active"] is True


@uygulama_gerekir
@pytest.mark.parametrize("tur", _DONEM_ORTASI)
@pytest.mark.parametrize("bitissiz", [False, True])
def test_silinmis_hesaba_donem_ortasi_olay_cuzdan_dogurmaz(depo, rest, tur,
                                                          bitissiz):
    """olay-yeniden-2'nin cüzdan yarısı: cüzdanı olmayan hesaba dönem
    ORTASI olay düşmez — o dönemin başlatan olayı cüzdanı zaten kurardı.
    Cüzdanı yoksa hesap silinmiştir (ya da çok eski bir kayıttır, onu
    tembel tazeleme karşılar); doğan cüzdan silinmiş hesabın verisi olur
    ve devirle hakkı taşır."""
    depo.docs["users/a"] = {"displayName": "A"}
    _gonder(_olay("RENEWAL", id="yen-a", app_user_id="a",
                  expiration_at_ms=_GELECEK_MS))
    _sil("a")
    ek = {} if bitissiz else {"expiration_at_ms": _GELECEK_MS}
    assert _gonder(_olay(tur, id=f"{tur}-a", app_user_id="a",
                         **ek)).status_code == 200
    assert "users/a/private/wallet" not in depo.docs


@uygulama_gerekir
def test_cuzdansiz_canli_abonede_donem_ortasi_olay_gorunen_hakki_dusurmez(
        depo, rest):
    """Cüzdanı olmayan CANLI abone (`users/hedef` var): dönem ortası olay
    cüzdanı normal yoldaki gibi kurar. Bu bekçinin önceki hâli "cüzdan
    kazanmaz, tembel tazeleme gösterir" diye çivilenmişti ve gerekçe yanlış
    çıktı (gerileme-1): olay bitişsiz gelince kaydın bitişi silinir ve tembel
    tazeleme de susar — görünen hak 0'a iniyordu."""
    depo.docs[_ABONELIK] = {"active": True, "expiresAt": _GELECEK,
                            "productId": "rytho_plus_monthly"}
    _gonder(_olay("UNCANCELLATION", id="geri-1",
                  expiration_at_ms=_GELECEK_MS))
    assert depo.docs[_CUZDAN]["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE
    assert depo.docs[_CUZDAN]["allowanceExpiresAt"] == _GELECEK
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    assert _harca("hedef", 5) is True


@uygulama_gerekir
def test_kaynak_cuzdani_varken_kopya_yolu_donemi_tutmaz(depo, rest):
    """Kopya yolunda tutma YALNIZ hiçbir kaynakta cüzdan yokken kurulur.
    Kaynağın cüzdanı varsa dönem bilgisi devirle gelir; işareti geride
    kalmışsa (kaçmış yenileme) hedef o dönemin hakkını tembel tazelemeyle
    alır — kaynakta da alacaktı. Koşulsuz tutma onu silerdi."""
    anonim = "$RCAnonymousID:x"
    depo.docs[f"users/{anonim}/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": _GELECEK, "lastEvent": "RENEWAL"}
    depo.docs[f"users/{anonim}/private/wallet"] = {
        "allowance": 30, "purchased": 0,
        "allowanceExpiresAt": dt.datetime(2020, 1, 1,
                                          tzinfo=dt.timezone.utc)}
    rest()
    _gonder(_transfer(transferred_from=[anonim]))
    assert depo.docs[_CUZDAN].get("hakVerilmeyenDonemSonu") is None
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)


# ---------------------------------------------------------------------------
# Devir zinciri: dönemin hak kararı cüzdanla taşınır (akis-1, 2026-12-14)
# ---------------------------------------------------------------------------

_C_CUZDAN = "users/c/private/wallet"


def _rest_sonra_kopya_devri(depo, rest):
    """silinmis → hedef REST devri (X tutulur), sonra hedef → c KOPYA devri.
    Hedefin cüzdanı VAR, yani kopya yolu tutmayı yeniden kurmaz; tutma C'ye
    ancak cüzdan devriyle geçebilir."""
    rest(_liste(_abonelik()))
    _gonder(_transfer())
    depo.docs["users/c"] = {"displayName": "C"}
    _gonder(_transfer(id="tr-bc", transferred_from=["hedef"],
                      transferred_to=["c"]))


@uygulama_gerekir
@pytest.mark.parametrize("tur,ek", [
    ("UNCANCELLATION", {}),
    ("CANCELLATION", {"expiration_at_ms": _GELECEK_MS + 1000}),
], ids=["bitissiz-geri-acma", "sapmali-iptal"])
def test_rest_devri_sonrasi_kopya_devri_tutmayi_tasir(depo, rest, tur, ek):
    """Ölçüldü (iki olayda da C'nin hakkı 0 → 100): cüzdan devri yalnız
    hak + işaret + bakiye taşıyordu, `hakVerilmeyenDonemSonu` B'de
    kalıyordu. C'de bitişsiz geri açma `reset_allowance`ta, 1 sn sapmalı
    iptal tembel tazelemede REST devrinin tuttuğu dönemin hakkını yeniden
    verdi — "sil → geri yükle → başka hesaba devret" her halkada +100."""
    _rest_sonra_kopya_devri(depo, rest)
    _gonder(_olay(tur, id=f"{tur}-c", app_user_id="c", **ek))
    assert int(depo.docs[_C_CUZDAN].get("allowance", 0) or 0) == 0
    assert wallet.get_wallet("c")["allowance"] == 0
    assert _harca("c", 5) is False


@uygulama_gerekir
def test_kopya_devriyle_tasinan_tutma_donem_baslatan_olayla_kalkar(depo, rest):
    """Taşınan tutma kalıcı bir kilit DEĞİL: dönemin başlatan olayı C'ye
    gelirse o dönemi C ödedi ve hakkı verilir (ödenen dönemin hakkı
    verilmezse kullanıcı kaybı da kusurdur)."""
    _rest_sonra_kopya_devri(depo, rest)
    _gonder(_olay("RENEWAL", id="yen-c", app_user_id="c",
                  expiration_at_ms=_GELECEK_MS))
    assert wallet.get_wallet("c")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    assert depo.docs[_C_CUZDAN].get("hakVerilmeyenDonemSonu") is None


@uygulama_gerekir
def test_kopya_devri_k2_bayragini_tasir(depo, rest):
    """K2 bayrağı ("bu dönemde son kullanmasız verdim") dönem kararının
    öteki yarısı. B'nin dönem işareti ÖLÜ iken gelen bitişsiz geri açma
    hakkı K2 bayrağıyla verir; ikinci bitişsiz geri açma harcanmış hakkı
    (40) doldurmaz. Bayrak devirde düşseydi hedefin ilk bitişsiz geri
    açması aynı dönemde 40 → 100 yapardı.

    İşaret BİLEREK geçmişte: canlı işaret bitişsiz olayı kendisi durdurur
    (musluk-1 kapısı) ve K2 bayrağı hiç kurulmaz. Bu testin önceki hâli
    işareti 2100'e koyuyordu; B'de bayrak hiç doğmadığı için `_DONEM_KARARI`
    bayrağı taşımasa da yeşil kalıyordu (mutasyonla ölçüldü, 2026-12-14).
    Ön koşul bekçisi testin yeniden o boşluğa düşmesini keser."""
    rest()
    depo.docs["users/b"] = {"displayName": "B"}
    _gonder(_olay("RENEWAL", id="yen-b", app_user_id="b",
                  expiration_at_ms=_GECMIS_MS))
    _gonder(_olay("UNCANCELLATION", id="ga-b1", app_user_id="b"))
    assert depo.docs["users/b/private/wallet"].get(
        "allowanceGrantedWithoutExpiry") is True, (
        "on kosul: B'de K2 bayragi kurulmadi; test bayragin devrini sinamaz")
    assert _harca("b", 60) is True
    _gonder(_olay("UNCANCELLATION", id="ga-b2", app_user_id="b"))
    assert depo.docs["users/b/private/wallet"]["allowance"] == 40
    _gonder(_transfer(id="tr-bh", transferred_from=["b"]))
    _gonder(_olay("UNCANCELLATION", id="ga-h"))
    assert depo.docs[_CUZDAN]["allowance"] == 40
    assert wallet.get_wallet("hedef")["allowance"] == 40


@uygulama_gerekir
def test_devir_hedefin_kendi_donem_isaretlerini_indirmez(depo, rest):
    """Kaynakta karşılığı olmayan hedef işareti İNDİRİLMEZ (ölçüldü): hedefin
    bitişsiz verilmiş hakkı (K2, 40) işareti ölü bir kaynak cüzdanına
    yeniliyor ve bayrak da inseydi ilk bitişsiz geri açma 0 → 100 yapıyordu.

    Bilerek `== 0` DEĞİL `<= 40`: devirdeki 40 → 0 ayrı, önceden var olan
    bir kusur (`wallet._devir_govdesi` "bilinen kusur"); onu çivilemek
    kusuru korurdu. Değişmez yalnız şu: devir, aynı dönemin harcanmış
    hakkını geri dolduran bir yol açmaz."""
    rest()
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-h"))          # bitişsiz: K2
    assert _harca("hedef", 60) is True
    olu = dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)
    depo.docs["users/eski/private/wallet"] = {
        "allowance": 0, "purchased": 5, "allowanceExpiresAt": olu}
    depo.docs["users/eski/private/subscription"] = {
        "active": False, "lastEvent": "EXPIRATION", "expiresAt": olu}
    _gonder(_transfer(transferred_from=["eski"]))
    _gonder(_olay("UNCANCELLATION", id="ga-h"))
    assert depo.docs[_CUZDAN]["allowance"] <= 40
    assert wallet.get_wallet("hedef")["allowance"] <= 40
    assert depo.docs[_CUZDAN]["purchased"] == 5


# ---------------------------------------------------------------------------
# Dördüncü denetim turu (2026-12-14): gerileme-1, musluk-1/2/3/6
#
# Buradaki tarihler GERÇEK saate göre kurulur: K2 (bitişsiz) hakkın veriliş
# anı `wallet._now()`, aynı dönemin bitişi ondan ~bir ay sonra. Sabit 2100
# kullanmak "aynı dönem" sorusunu hiç sormazdı.
# ---------------------------------------------------------------------------

def _ms(an: dt.datetime) -> int:
    return int(an.timestamp() * 1000)


def _gun_sonra(gun: float) -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=gun)


def _cuzdan_yazimi_duser(monkeypatch, yol=_CUZDAN):
    """`yol`a İLK yazım düşer, sonrakiler geçer. `reset_allowance` bu
    hatayı yutar ve webhook 200 döner: RevenueCat olayı yeniden denemez."""
    from _sahte_firestore import Dokuman
    gercek = Dokuman.set
    durum = {"kalan": 1}

    def patlayan(self, veri, merge=False):
        if self.path == yol and durum["kalan"]:
            durum["kalan"] -= 1
            raise RuntimeError("Firestore dustu")
        return gercek(self, veri, merge)

    monkeypatch.setattr(Dokuman, "set", patlayan)


@uygulama_gerekir
@pytest.mark.parametrize("tur", _DONEM_ORTASI)
def test_ilk_hak_yazimi_duserse_bitissiz_donem_ortasi_olay_hakki_verir(
        depo, rest, monkeypatch, tur):
    """gerileme-1 (E43, ölçüldü: önceki tur 100, bu turun ilk hâli 0 ve
    harcamalar 402). İlk alımın cüzdan yazımı düştü (hata yutuldu, 200);
    hesap CANLI (`users/hedef` var) ama cüzdanı yok. Bitişsiz dönem ortası
    olay aboneliğin `expiresAt`ını None yapıyor, yani tembel tazeleme de
    tetiklenmiyor. "Cüzdan yoksa hesap silinmiştir" gerekçesi bu hâlde
    yanlıştı: silinme sinyali `users/{uid}`in yokluğu."""
    rest()
    x = _gun_sonra(30)
    _cuzdan_yazimi_duser(monkeypatch)
    assert _gonder(_olay("INITIAL_PURCHASE", id="ilk-1",
                         expiration_at_ms=_ms(x))).status_code == 200
    assert _CUZDAN not in depo.docs
    _gonder(_olay("CANCELLATION", id="ip-1", expiration_at_ms=_ms(x)))
    _gonder(_olay(tur, id="orta-1"))                         # bitişsiz
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    assert _harca("hedef", 60) is True
    # Bir sonraki dönemi başlatan olay o dönemin hakkını yine verir.
    _gonder(_olay("RENEWAL", id="yen-1",
                  expiration_at_ms=_ms(x + dt.timedelta(days=30))))
    assert depo.docs[_CUZDAN]["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE


@uygulama_gerekir
@pytest.mark.parametrize("tur", _DONEM_ORTASI)
def test_cuzdansiz_eski_abonede_bitissiz_donem_ortasi_olay_hakki_sifirlamaz(
        depo, rest, tur):
    """gerileme-1 (E21/E23/R2241): cüzdan öncesinden kalmış canlı abone.
    Tembel tazeleme hakkı gösteriyordu; bitişsiz dönem ortası olay kaydın
    bitişini silince görünen hak 0'a iniyor, harcama 402 alıyordu."""
    rest()
    depo.docs[_ABONELIK] = {"active": True, "expiresAt": _gun_sonra(20),
                            "productId": "rytho_plus_monthly"}
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    _gonder(_olay(tur, id="orta-1"))                         # bitişsiz
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    assert _harca("hedef", 5) is True


@uygulama_gerekir
@pytest.mark.parametrize("tur", _DONEM_ORTASI)
def test_tarihli_verilmis_donemde_bitissiz_donem_ortasi_olay_hakki_doldurmaz(
        depo, rest, tur):
    """musluk-1 (ölçüldü 40 → 100; HEAD'de de vardı). Dönemin hakkını onu
    başlatan TARİHLİ olay verdi, işaret canlı. Otomatik yenilemeyi kapat/aç
    (bitişsiz UNCANCELLATION) K2 dalına düşüp harcanmış hakkı dolduruyordu:
    K2 bayrağı yalnız bitişsiz verilmiş dönemde vardır, bu dönemde yok."""
    rest()
    x = _gun_sonra(30)
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-1", expiration_at_ms=_ms(x)))
    assert _harca("hedef", 60) is True
    _gonder(_olay("CANCELLATION", id="ip-1", expiration_at_ms=_ms(x)))
    _gonder(_olay(tur, id="orta-1"))                         # bitişsiz
    assert depo.docs[_CUZDAN]["allowance"] == 40
    assert wallet.get_wallet("hedef")["allowance"] == 40


@uygulama_gerekir
def test_isareti_olmus_cuzdanda_bitissiz_donem_ortasi_olay_hakki_verir(depo,
                                                                     rest):
    """musluk-1 onarımının sınırı: K2 yedeği CANLI işarette susar, ÖLÜ
    işarette değil. İşaret geçmişteyse süren dönemin hakkı hiçbir tarihli
    yoldan verilmemiş demektir (verilseydi işaret o dönemin sonu olurdu);
    bitişsiz olay kaydın bitişini silince tembel tazeleme de gelmez."""
    rest()
    depo.docs[_CUZDAN] = {"allowance": 3, "purchased": 0,
                          "allowanceExpiresAt": _gun_sonra(-2)}
    _gonder(_olay("UNCANCELLATION", id="ga-1"))
    assert depo.docs[_CUZDAN]["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE


@uygulama_gerekir
@pytest.mark.parametrize("tur", ["CANCELLATION", "BILLING_ISSUE",
                                 "PRODUCT_CHANGE", "UNCANCELLATION",
                                 "SUBSCRIPTION_EXTENDED"])
def test_bitissiz_alimdan_sonra_ayni_donemin_ilk_bitisi_hakki_doldurmaz(
        depo, rest, tur):
    """musluk-2 (ölçüldü 40 → 100, F12'de tek dönemde 220). Bitişsiz alım
    (K2: hak 100, işaret yok) → harca → aynı dönemin İLK tarihli gözlemi
    tembel tazelemede (ya da `reset_allowance`ın tarihli dalında) "işaret
    ileri gitti" sayılıp hakkı dolduruyordu. Otomatik yenilemeyi kapatmak
    (CANCELLATION) bunu her bitişsiz alımlı aboneye açıyordu."""
    rest()
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-1"))           # bitişsiz: K2
    assert _harca("hedef", 60) is True
    _gonder(_olay(tur, id="olay-1", expiration_at_ms=_ms(_gun_sonra(30))))
    assert wallet.get_wallet("hedef")["allowance"] == 40
    assert _harca("hedef", 40) is True
    assert _harca("hedef", 5) is False
    _gonder(_olay("UNCANCELLATION", id="ga-1"))              # bitişsiz
    assert wallet.get_wallet("hedef")["allowance"] == 0


@uygulama_gerekir
def test_bitissiz_alimdan_sonra_kacmis_yenilemenin_bitisi_hakki_verir(
        depo, rest, monkeypatch):
    """musluk-2 onarımının öteki yüzü: K2'den SONRAKİ dönemin bitişi yeni
    dönemdir. Yenilemenin cüzdan yazımı düşmüş (yutuldu), abonelik kaydı
    ise yeni bitişi taşıyor: tembel tazeleme o dönemin hakkını vermeli."""
    rest()
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-1"))           # bitişsiz: K2
    assert _harca("hedef", 60) is True
    _cuzdan_yazimi_duser(monkeypatch)
    _gonder(_olay("RENEWAL", id="yen-1",
                  expiration_at_ms=_ms(_gun_sonra(60))))
    assert depo.docs[_CUZDAN]["allowance"] == 40              # yazım düştü
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    assert _harca("hedef", 5) is True
    assert depo.docs[_CUZDAN]["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE - 5)


@uygulama_gerekir
def test_bitissiz_alimdan_sonra_kisa_donemli_yenileme_hakki_verir(depo, rest):
    """Mağaza test ortamında aylık dönem dakikalardır. K2'yi bitişsiz dönem
    BAŞLATAN olay verdiyse sonraki dönem başlatan olay başka bir dönemdir:
    "bir ay içinde mi" sorusu ona sorulmaz, yoksa test ortamındaki her
    yenileme yutulurdu."""
    rest()
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-1"))           # bitişsiz: K2
    assert _harca("hedef", 60) is True
    _gonder(_olay("RENEWAL", id="yen-1",
                  expiration_at_ms=_ms(_gun_sonra(10 / 1440))))
    assert depo.docs[_CUZDAN]["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE


@uygulama_gerekir
@pytest.mark.parametrize("ileri_gun,beklenen", [(30, 40), (60, 100)],
                         ids=["gecikmis-yenileme", "kayip-yenileme"])
def test_bitissiz_donem_ortasi_hakkindan_sonra_yenileme_donemi_iki_kez_vermez(
        depo, rest, ileri_gun, beklenen):
    """musluk-2'nin gecikmiş-RENEWAL varyantı (tohum 119). Önceki dönem X1'de
    bitti; yeni dönemin RENEWAL'ı gecikirken bitişsiz SUBSCRIPTION_EXTENDED
    K2 ile o dönemin hakkını verdi; ardından gecikmiş RENEWAL(X1 + ~1 ay)
    aynı dönem için yine dolduruyordu. Yenileme X1'den iki dönem sonraysa
    (aradaki yenileme kayboldu) K2 o kayıp dönemi karşılamıştır ve bu yeni
    bir dönemdir: hak verilir."""
    rest()
    x1 = _gun_sonra(-1)
    depo.docs[_CUZDAN] = {"allowance": 7, "purchased": 0,
                          "allowanceExpiresAt": x1}
    _gonder(_olay("SUBSCRIPTION_EXTENDED", id="uz-1"))       # bitişsiz: K2
    assert depo.docs[_CUZDAN]["allowance"] == wallet.MONTHLY_TOKEN_ALLOWANCE
    assert _harca("hedef", 60) is True
    _gonder(_olay("RENEWAL", id="yen-1",
                  expiration_at_ms=_ms(x1 + dt.timedelta(days=ileri_gun))))
    assert depo.docs[_CUZDAN]["allowance"] == beklenen
    assert wallet.get_wallet("hedef")["allowance"] == beklenen


def _a_doneminin_hakkini_harcar_ve_silinir():
    """A abone (dönem X = 2100), dönemin hakkını harcar, hesabını siler."""
    from core import firestore as fs
    fs.get_client().docs["users/a"] = {"displayName": "A"}
    _gonder(_olay("RENEWAL", id="yen-a", app_user_id="a",
                  expiration_at_ms=_GELECEK_MS))
    assert _harca("a", wallet.MONTHLY_TOKEN_ALLOWANCE) is True
    _sil("a")


@uygulama_gerekir
@pytest.mark.parametrize("dal", ["anahtarsiz", "musteri-yok", "bos-liste",
                                 "kalici"])
@pytest.mark.parametrize("tur,ek", [
    ("CANCELLATION", {"expiration_at_ms": _GELECEK_MS}),
    ("UNCANCELLATION", {"expiration_at_ms": _GELECEK_MS}),
    ("UNCANCELLATION", {}),
], ids=["iptal", "geri-acma", "bitissiz-geri-acma"])
def test_rest_yazamadigi_devirden_sonra_olay_harcanmis_donemi_vermez(
        depo, rest, monkeypatch, dal, tur, ek):
    """musluk-3 (ölçüldü: dört dalda da B=100, dönem toplamı 200). REST X'i
    veremediğinde B'ye ne kayıt ne tutma yazılıyordu; B'ye düşen ilk tarihli
    olay kaydı X ile yazıyor, cüzdansız B'de tembel tazeleme harcanmış
    dönemin 100'ünü gösteriyordu. REST sırları deploy betiğinde İSTEĞE
    BAĞLI: anahtarsız kurulum bu musluğu varsayılan olarak açık tutuyordu.
    Hak o dönemi başlatan bir sonraki olayla gelir (REST-aktif dalın
    kararı)."""
    if dal == "anahtarsiz":
        monkeypatch.setattr(config, "REVENUECAT_API_KEY", None)
    else:
        rest({"musteri-yok": _Yanit(404, {"type": "resource_missing"}),
              "bos-liste": _liste(),
              "kalici": _Yanit(401, {})}[dal])
    _a_doneminin_hakkini_harcar_ve_silinir()
    assert _gonder(_transfer(id="tr-ab",
                             transferred_from=["a"])).status_code == 200
    _gonder(_olay(tur, id=f"{tur}-b", **ek))
    assert wallet.get_wallet("hedef")["allowance"] == 0
    assert _harca("hedef", 5) is False
    _gonder(_olay("RENEWAL", id="yen-b", expiration_at_ms=_DAHA_GELECEK_MS))
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)


@uygulama_gerekir
def test_tarihsiz_tutma_bitissiz_donem_baslatan_olayla_kalkar(depo,
                                                           monkeypatch):
    """Tarihsiz tutmanın öteki yüzü: hedefin KENDİ başlattığı dönem (bitişsiz
    alım) hakkını verir ve tutmayı kaldırır. Kalsaydı o dönemden sonraki her
    dönem ortası yol ve kaçmış bir yenilemenin tembel tazelemesi de bir
    sonraki dönem başlatan olaya kadar kapalı kalırdı."""
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", None)
    _a_doneminin_hakkini_harcar_ve_silinir()
    _gonder(_transfer(id="tr-ab", transferred_from=["a"]))
    assert depo.docs[_CUZDAN]["hakVerilmeyenDonemTarihsiz"] is True
    _gonder(_olay("INITIAL_PURCHASE", id="ilk-b"))           # bitişsiz
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)
    assert not depo.docs[_CUZDAN].get("hakVerilmeyenDonemTarihsiz")


@uygulama_gerekir
def test_rest_503_penceresinde_gelen_olay_harcanmis_donemi_vermez(depo, rest):
    """musluk-3'ün 503 varyantı (ölçüldü: B 100'ü harcadı). TRANSFER 503
    dönerken B'ye CANCELLATION düşüyor; yeniden denemede REST aktif dese de
    B'nin kaydı "olay-kaydi-guncel" sayılıp tutma atlanıyordu."""
    rest(httpx.ConnectTimeout("zaman asimi"), _liste(_abonelik()))
    _a_doneminin_hakkini_harcar_ve_silinir()
    govde = _transfer(id="tr-ab", transferred_from=["a"])
    assert _gonder(govde).status_code == 503
    _gonder(_olay("CANCELLATION", id="ip-b", expiration_at_ms=_GELECEK_MS))
    assert wallet.get_wallet("hedef")["allowance"] == 0
    assert _harca("hedef", 5) is False
    assert _gonder(govde).status_code == 200
    assert depo.docs[_CUZDAN]["hakVerilmeyenDonemSonu"] == _GELECEK
    assert wallet.get_wallet("hedef")["allowance"] == 0
    _gonder(_olay("RENEWAL", id="yen-b", expiration_at_ms=_DAHA_GELECEK_MS))
    assert wallet.get_wallet("hedef")["allowance"] == (
        wallet.MONTHLY_TOKEN_ALLOWANCE)


@uygulama_gerekir
def test_cuzdansiz_bitissiz_kaynak_rest_kapaliyken_sonraki_olay_donemi_vermez(
        depo):
    """musluk-3'ün kopya yolundaki ikizi: REST'siz kurulumda cüzdansız
    kaynağın BİTİŞSİZ kaydı kopyalanıyor (erişim açık kalsın diye) ama
    tutma için X yok; B'ye düşen ilk iptal (X taşır) harcanmış dönemin
    hakkını yeniden veriyordu."""
    _bitissiz_zombi_kur()
    _gonder(_transfer(id="tr-ab", transferred_from=["a"]))
    assert depo.docs[_ABONELIK]["active"] is True
    _gonder(_olay("CANCELLATION", id="ip-b", expiration_at_ms=_GELECEK_MS))
    assert wallet.get_wallet("hedef")["allowance"] == 0
    assert _harca("hedef", 5) is False


@uygulama_gerekir
def test_rest_yazamadigi_devirden_sonra_baska_hesaba_devir_tutmayi_tasir(
        depo, monkeypatch):
    """Devir zinciri: hedefin cüzdanında para varsa C'ye cüzdan devriyle
    gidilir ve kopya yolu tutmayı yeniden kurmaz (kaynakta cüzdan VAR).
    Tarihsiz tutma devirle taşınmazsa C'de ilk iptal harcanmış dönemi
    yeniden verir — "sil → geri yükle → başka hesaba devret" halkası."""
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", None)
    _a_doneminin_hakkini_harcar_ve_silinir()
    _gonder(_transfer(id="tr-ab", transferred_from=["a"]))
    depo.docs[_CUZDAN] = {**depo.docs.get(_CUZDAN, {}), "purchased": 30}
    _gonder(_olay("CANCELLATION", id="ip-b", expiration_at_ms=_GELECEK_MS))
    depo.docs["users/c"] = {"displayName": "C"}
    _gonder(_transfer(id="tr-bc", transferred_from=["hedef"],
                      transferred_to=["c"]))
    _gonder(_olay("CANCELLATION", id="ip-c", app_user_id="c",
                  expiration_at_ms=_GELECEK_MS))
    assert wallet.get_wallet("c")["allowance"] == 0
    assert _harca("c", 5) is True                            # paketten
    assert depo.docs[_C_CUZDAN]["purchased"] == 25
    assert int(depo.docs[_C_CUZDAN].get("allowance", 0) or 0) == 0


@uygulama_gerekir
def test_rest_yazamadigi_devir_canli_donemi_bilinen_hedefe_tutma_yazmaz(
        depo, monkeypatch):
    """Tarihsiz tutmanın sınırı: hedefin canlı dönemi biliniyorsa (işaret
    gelecekte) o dönemin hakkı zaten verildi ya da tutuldu; tarihsiz tutma
    ona bir şey eklemez, yalnız hedefin kendi tembel yolunu kapatırdı."""
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", None)
    depo.docs[_CUZDAN] = {"allowance": 40, "purchased": 0,
                          "allowanceExpiresAt": _GELECEK}
    _gonder(_transfer())
    assert "hakVerilmeyenDonemTarihsiz" not in depo.docs[_CUZDAN]
    assert depo.docs[_CUZDAN]["allowance"] == 40


@uygulama_gerekir
def test_503_sonrasi_tekrar_devir_arada_kaynaga_yuklenen_parayi_silmez(depo,
                                                                     rest):
    """musluk-6 (ölçüldü: satın alınmış bakiye 150 → 50). Cüzdan devri
    REST'in 503'ünden ÖNCE tamamlanıyor; yeniden denemede hedef defterden
    atlanıyor ama okunan kaynak YİNE sıfırlanıyordu — arada kaynağa düşen
    paket (gecikmiş NON_RENEWING_PURCHASE) yok oluyordu."""
    rest(httpx.ConnectTimeout("zaman asimi"), _liste(_abonelik()))
    depo.docs["users/a"] = {"displayName": "A"}
    depo.docs["users/a/private/wallet"] = {"purchased": 50}
    govde = _transfer(id="tr-ab", transferred_from=["a"])
    assert _gonder(govde).status_code == 503
    assert depo.docs[_CUZDAN]["purchased"] == 50
    a_cuzdan = depo.docs["users/a/private/wallet"]
    depo.docs["users/a/private/wallet"] = {
        **a_cuzdan, "purchased": int(a_cuzdan.get("purchased", 0)) + 100}
    assert _gonder(govde).status_code == 200
    assert depo.docs["users/a/private/wallet"]["purchased"] == 100
    assert depo.docs[_CUZDAN]["purchased"] == 50


# ---------------------------------------------------------------------------
# Kopya yolu: hedefin kaydı ve kaynak önceliği (akis-2/3, 2026-12-14)
# ---------------------------------------------------------------------------

_HEDEF_AKTIF_2101 = {"active": True, "productId": "rytho_plus_monthly",
                     "expiresAt": _DAHA_GELECEK, "lastEvent": "RENEWAL"}


@uygulama_gerekir
@pytest.mark.parametrize("kaynak", [
    {"active": False, "lastEvent": "EXPIRATION",
     "productId": "rytho_plus_monthly",
     "expiresAt": dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)},
    {"active": True, "lastEvent": "RENEWAL",
     "productId": "rytho_plus_monthly", "expiresAt": _GELECEK},
    {"active": False, "lastEvent": "REFUND",
     "productId": "rytho_plus_monthly",
     "expiresAt": dt.datetime(2102, 1, 1, tzinfo=dt.timezone.utc)},
], ids=["pasif-2020-kilitlerdi", "aktif-2100-kisaltirdi",
        "pasif-ileri-bitis"])
def test_kopya_hedefin_aktif_kaydini_ezmez(depo, rest, kaynak):
    """Ölçüldü: kopya hedefe körlemesine `set()` yazıyordu — hedef aktif
    2101 iken pasif 2020 kaynak hedefi KİLİTLEDİ, aktif 2100 kaynak 2101'i
    2100'e KISALTTI. Üçüncü hâl sözleşmeden geniş kural: pasif kopya,
    bitişi ileride olsa da erişim taşımaz, hedefin erişimini kapatmaz.
    Devir yine olur: zaman çizelgesi kaydı ve kaynak kapanışı sürer."""
    sahte = rest()
    depo.docs["users/kaynak/private/subscription"] = dict(kaynak)
    depo.docs[_ABONELIK] = dict(_HEDEF_AKTIF_2101)
    yanit = _gonder(_transfer(transferred_from=["kaynak"]))
    assert yanit.status_code == 200 and yanit.json()["active"] is True
    assert depo.docs[_ABONELIK] == _HEDEF_AKTIF_2101
    assert "revenueEvents/tr1-hedef" in depo.docs
    kapanan = depo.docs["users/kaynak/private/subscription"]
    assert kapanan["active"] is False and kapanan["devirOlayi"] == "tr1"
    assert sahte.istekler == []


@uygulama_gerekir
def test_kopya_geride_kalan_aktif_hedefi_uzatir(depo, rest):
    """Kapının öteki yüzü: hedef aktif ama kopyanın bitişi İLERİDE —
    kopya yazılır. "Hedef aktifse hiç yazma" daraltması bunu yutardı."""
    rest()
    depo.docs["users/kaynak/private/subscription"] = dict(_HEDEF_AKTIF_2101)
    depo.docs[_ABONELIK] = {"active": True, "productId": "rytho_plus_monthly",
                            "expiresAt": _GELECEK, "lastEvent": "RENEWAL"}
    _gonder(_transfer(transferred_from=["kaynak"]))
    assert depo.docs[_ABONELIK]["expiresAt"] == _DAHA_GELECEK
    assert depo.docs[_ABONELIK]["lastEvent"] == "TRANSFER"


@uygulama_gerekir
@pytest.mark.parametrize("sira", [["eski", "canli"], ["canli", "eski"]])
def test_coklu_kaynakta_aktif_kayit_kazanir(depo, rest, sira):
    """Ölçüldü: "iz olmayan İLK kayıt kazanır" kuralında `[eski, canli]`
    sırası hedefe süresi geçmiş kaydı kopyaladı, aktif kaynak kapatılıp
    işaretlendi — ödeyen kullanıcı `transferred_from` sırası yüzünden
    kilitlendi."""
    sahte = rest()
    depo.docs["users/eski/private/subscription"] = {
        "active": False, "lastEvent": "EXPIRATION",
        "productId": "rytho_plus_monthly",
        "expiresAt": dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)}
    depo.docs["users/canli/private/subscription"] = {
        "active": True, "lastEvent": "RENEWAL",
        "productId": "rytho_plus_monthly", "expiresAt": _GELECEK}
    yanit = _gonder(_transfer(transferred_from=sira))
    assert yanit.json()["active"] is True
    assert depo.docs[_ABONELIK]["active"] is True
    assert depo.docs[_ABONELIK]["expiresAt"] == _GELECEK
    assert sahte.istekler == []


@uygulama_gerekir
@pytest.mark.parametrize("sira", [["k1", "k2"], ["k2", "k1"]])
def test_coklu_aktif_kaynakta_en_gec_biten_kazanir(depo, rest, sira):
    rest()
    depo.docs["users/k1/private/subscription"] = {
        "active": True, "lastEvent": "RENEWAL",
        "productId": "rytho_plus_monthly", "expiresAt": _GELECEK}
    depo.docs["users/k2/private/subscription"] = dict(_HEDEF_AKTIF_2101)
    _gonder(_transfer(transferred_from=sira))
    assert depo.docs[_ABONELIK]["expiresAt"] == _DAHA_GELECEK


# ---------------------------------------------------------------------------
# Gizlilik
# ---------------------------------------------------------------------------

@uygulama_gerekir
@pytest.mark.parametrize("yanit", [
    httpx.ConnectTimeout(f"zaman asimi Bearer {ANAHTAR}"),
    RuntimeError(f"beklenmeyen {ANAHTAR}"),
    _Yanit(500, {"message": ANAHTAR}),
    _Yanit(401, {"message": ANAHTAR}),
    _Yanit(200, ValueError(ANAHTAR)),
], ids=["zaman-asimi", "beklenmeyen", "500", "401", "bozuk"])
def test_rest_anahtari_loga_yanita_ve_ize_sizmaz(depo, rest, caplog, yanit):
    rest(yanit)
    with caplog.at_level(logging.DEBUG):
        sonuc = _gonder(_transfer(), hata_firlat=False)
    assert ANAHTAR not in sonuc.text
    for kayit in caplog.records:
        assert ANAHTAR not in kayit.getMessage(), kayit.getMessage()
        assert ANAHTAR not in str(kayit.exc_text or "")
    assert ANAHTAR not in repr(depo.docs)


@uygulama_gerekir
def test_rest_yanit_govdesi_loga_yazilmaz(depo, rest, caplog):
    ozel = "ozel-musteri-ozniteligi-7d1"
    abonelik = {**_abonelik(), "subscriber_attributes": {"$email": ozel}}
    rest(_liste(abonelik))
    with caplog.at_level(logging.DEBUG):
        _gonder(_transfer())
    assert not [k for k in caplog.records if ozel in k.getMessage()]
    assert ozel not in repr(depo.docs)


def test_rest_anahtari_yalniz_authorization_basliginda_gider(rest):
    sahte = rest(_liste())
    revenuecat.guncel_plus_yetkisi("hedef")
    istek = sahte.istekler[0]
    assert istek["headers"]["Authorization"] == f"Bearer {ANAHTAR}"
    assert ANAHTAR not in istek["url"]
    assert ANAHTAR not in repr(istek["kw"])
    assert [b for b, d in istek["headers"].items() if ANAHTAR in d] == [
        "Authorization"]


def test_rest_anahtar_sonundaki_satir_sonu_basliga_girmez(rest, monkeypatch):
    """Secret Manager'a dosyadan yüklenen değer satır sonu taşıyabilir;
    başlığa öyle girse httpx isteği hiç kurmaz."""
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", ANAHTAR + "\n")
    sahte = rest(_liste())
    revenuecat.guncel_plus_yetkisi("hedef")
    assert sahte.istekler[0]["headers"]["Authorization"] == f"Bearer {ANAHTAR}"


# ---------------------------------------------------------------------------
# Pin (conftest `revenuecat_hermetik`) ve beyanlar
# ---------------------------------------------------------------------------

def test_pin_anahtari_bosaltir_ve_ag_cagrisi_yapilmaz():
    """Varsayılan testte anahtar yok: modül istemci KURMADAN döner. Pinin
    httpx ayağı kurulumda fırlatır; kurulsaydı neden "beklenmeyen-hata"
    olurdu, "anahtar-yok" değil."""
    assert not config.REVENUECAT_API_KEY
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert (sonuc.durum, sonuc.neden) == ("okunamadi", "anahtar-yok")


def _gercek_istemci_kaydedicisi(monkeypatch):
    ulasilan: list[str] = []

    def kaydedici(*_a, **_k):
        ulasilan.append("httpx.Client")
        raise AssertionError("pin yok: bu istemci RevenueCat'e gidecekti")

    monkeypatch.setattr(httpx, "Client", kaydedici)
    return ulasilan


@uygulama_gerekir
def test_pin_sahtelenmemis_transfer_revenuecat_e_ulasmaz(depo, monkeypatch):
    """Beyan ölçülür: `.env`ten gelmiş gibi anahtar ve proje kimliği GERİ
    konur ama istemci sahtelenmez — gerçek `httpx.Client`a ulaşılmamalı."""
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", ANAHTAR)
    monkeypatch.setattr(config, "REVENUECAT_PROJECT_ID", PROJE)
    ulasilan = _gercek_istemci_kaydedicisi(monkeypatch)
    yanit = _gonder(_transfer())
    assert ulasilan == [], "pin delik: gercek HTTP istemcisine ulasildi"
    assert yanit.status_code == 200
    assert _ABONELIK not in depo.docs


@uygulama_gerekir
def test_pin_olcumunun_DISI_var(depo, monkeypatch):
    """Üstteki yokluk iddiası kör mü? Pinin httpx ayağı sökülünce aynı
    ölçüm kaydediciye ULAŞMALI — ulaşmıyorsa bekçi başka bir şeyi ölçüyor."""
    monkeypatch.setattr(config, "REVENUECAT_API_KEY", ANAHTAR)
    monkeypatch.setattr(config, "REVENUECAT_PROJECT_ID", PROJE)
    monkeypatch.setattr(revenuecat, "httpx", httpx)
    ulasilan = _gercek_istemci_kaydedicisi(monkeypatch)
    _gonder(_transfer())
    assert ulasilan == ["httpx.Client"]


def _yorumsuz(metin: str) -> str:
    """Python yorumlarını atar: YOKLUK arayan bekçi onu ANLATAN yoruma
    takılmamalı (CLAUDE.md §5)."""
    return "\n".join(s.split("#", 1)[0] for s in metin.splitlines())


def test_dogrudan_http_yapan_her_modulun_pini_var():
    """conftest `horizons_hermetik` beyanı ("dogrudan HTTP yapan IKI yer")
    ölçülür ve her birinin `httpx` pini aranır. Yeni bir istemci eklenip
    pinlenmezse burası kızarır (CLAUDE.md §5: her dış istemciye ayrı pin)."""
    backend = _KOK / "backend"
    desen = re.compile(r"^\s*(import httpx|from httpx |import requests|"
                       r"from requests |import aiohttp|import urllib\.request|"
                       r"from urllib\.request )", re.M)
    bulunan = set()
    for klasor in ("api", "services", "core"):
        for dosya in (backend / klasor).rglob("*.py"):
            if desen.search(_yorumsuz(dosya.read_text(encoding="utf-8"))):
                bulunan.add(dosya.relative_to(backend).as_posix())
    assert bulunan == {"services/sky_service.py", "core/revenuecat.py"}, (
        f"dogrudan HTTP yapan moduller degisti: {sorted(bulunan)} — "
        "conftest'e pin ekle ve horizons_hermetik beyanini guncelle")
    conftest = _yorumsuz((backend / "tests" / "conftest.py").read_text(
        encoding="utf-8"))
    for yol in bulunan:
        ad = pathlib.PurePosixPath(yol).stem
        assert f'monkeypatch.setattr({ad}, "httpx"' in conftest, ad


def _deploy_kodu() -> str:
    betik = (_KOK / "infra" / "deploy-backend.ps1").read_text(
        encoding="utf-8")
    return "\n".join(s for s in betik.splitlines()
                     if not s.lstrip().startswith("#"))


def _ps_listesi(kod: str, ad: str) -> set[str]:
    liste = re.search(r"\$" + ad + r"\s*=\s*@\(([^)]*)\)", kod)
    assert liste, f"deploy betiginde ${ad} listesi yok"
    return set(re.findall(r'"([A-Z_]+)"', liste.group(1)))


def test_deploy_betigi_revenuecat_rest_sirlarini_baglar_ve_once_denetler():
    """Zorunlu üç sır ve isteğe bağlı iki REST sırrı ayrı listelerde; sır
    ön kontrolü Cloud Build'den ÖNCE ve iki listeden koşar; bağ YALNIZ
    var olan sırlardan kurulur."""
    kod = _deploy_kodu()
    assert _ps_listesi(kod, "ZORUNLU_SIRLAR") == {
        "GEMINI_API_KEY", "REVENUECAT_WEBHOOK_SECRET",
        "NOTIFY_SCHEDULER_SECRET"}
    assert _ps_listesi(kod, "ISTEGE_BAGLI_SIRLAR") == {
        "REVENUECAT_API_KEY", "REVENUECAT_PROJECT_ID"}
    assert '"--set-secrets", $sirBaglari' in kod
    assert "$sirBaglari = ($bagliSirlar | ForEach-Object" in kod
    kontrol = kod.index(
        "foreach ($sir in ($ZORUNLU_SIRLAR + $ISTEGE_BAGLI_SIRLAR))")
    derleme = kod.index('"builds", "submit"')
    assert kontrol < derleme, (
        "sir on kontrolu imaj derlemesinden SONRA — eksik sir derlemeyi "
        "bosa harcatir")
    assert kontrol < kod.index("$sirBaglari = ")


def test_deploy_betigi_eksik_rest_sirrinda_durmaz_uyarir():
    """REST sırları zorunlu olsaydı sahip onları açana kadar HER deploy
    (ilgisiz bir acil düzeltme dahil) dururdu. Eksik isteğe bağlı sır
    UYARI + sahip adımları; zorunlu eksik ve OKUNAMAYAN sır (hangisi
    olursa olsun) durdurur."""
    kod = _deploy_kodu()
    blok = kod[kod.index("if ($eksikIstegeBagli.Count -gt 0) {"):
               kod.index("$sirBaglari = ")]
    assert "throw" not in blok
    assert "Write-Warning" in blok
    siniflama = kod[kod.index("foreach ($sir in ($ZORUNLU_SIRLAR"):
                    kod.index("if ($okunamayanSirlar.Count -gt 0) {")]
    assert re.search(
        r"elseif \(\$ZORUNLU_SIRLAR -contains \$sir\) \{\s*"
        r"\$eksikZorunlu \+= \$sir\s*\} else \{\s*"
        r"\$eksikIstegeBagli \+= \$sir", siniflama), (
        "eksik sir siniflamasi degisti: istege bagli sir zorunlu sayilirsa "
        "her deploy durur")
    assert "Read-Host" in blok, "ASCII/satir sonsuz yazma yolu yok"
    zorunlu = kod[kod.index("if ($eksikZorunlu.Count -gt 0) {"):
                  kod.index("if ($eksikIstegeBagli.Count -gt 0) {")]
    assert "throw" in zorunlu
    okunamayan = kod[kod.index("if ($okunamayanSirlar.Count -gt 0) {"):
                     kod.index("if ($eksikZorunlu.Count -gt 0) {")]
    assert "throw" in okunamayan


def test_deploy_betigi_sir_durumunu_stderr_karistirmadan_okur():
    """`2>&1` stdout ile stderr'i birleştiriyordu: gcloud'un herhangi bir
    stderr uyarısı "ENABLED" eşitliğini bozup VAR olan sırrı "eksik"
    gösterirdi. NOT_FOUND ayrımı stderr DOSYASINDAN okunur."""
    kod = _deploy_kodu()
    fonk = kod[kod.index("function Get-SirDurumu"):
               kod.index('Write-Host "On kontrol: Secret Manager sirlari..."')]
    assert "2>&1" not in fonk
    assert "2> $hataDosyasi" in fonk
    assert '"$hata" -match "NOT_FOUND"' in fonk
    assert "finally" in fonk, "ErrorActionPreference geri yuklenmiyor"


def test_deploy_betigi_eklemeleri_ascii():
    """PS 5.1 BOM'suz UTF-8'i ANSI (cp1254) okur; ASCII dışı bayt betikte
    mojibake olur. Sır bloğu ASCII kalmalı."""
    betik = (_KOK / "infra" / "deploy-backend.ps1").read_text(
        encoding="utf-8")
    blok = betik[betik.index("$ZORUNLU_SIRLAR = @("):
                 betik.index('Write-Host "1/2 Cloud Build')]
    assert blok.isascii()
