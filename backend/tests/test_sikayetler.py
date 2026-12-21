"""Şikayet inceleme yüzeyi (U37) — sunucu yarısı ve panel bağı.

Uygulama kullanıcıya "Şikayetin ekibimiz tarafından incelenir" diyor
(`app_tr.arb` reportNote); bu turdan önce şikayetleri görmenin tek yolu
Firebase konsoluydu, dikkat zili saymıyordu ve istatistikteki
`reportsOpen` aslında TOPLAMDI.

Değişmezler:
- `reports/{rid}` istemcinin yazdığı kanıttır, panel ona YAZMAZ; durum,
  çözüm ve not `reportReviews/{rid}`te (istemciye kapalı — CANLI create
  kuralı alan kümesini kilitlemiyor, depodaki `hasOnly` ise yalnız
  dağıtımdan sonra yazılan belgeleri korur; durum orada olsaydı istemci
  kaydı "çözülmüş" yazabilirdi).
- "Açık" bir alan değil türetilir: inceleme kaydı olmayan şikayet AÇIKTIR.
  Mevcut belgelerin hiçbiri durum taşımıyor; `== 'open'` süzgeci onların
  hepsini kaçırırdı (bu dosyadaki ilk bekçi).
- Satırda e-posta YOK (asgari veri; kayıt hesap silmede de kalıyor).
- Silinmiş hesap "yok" (exists False), okunamayan hesap "bilinmiyor"
  (exists None), Firestore kimliği olamayan hedef "geçersiz" (`gecersiz`)
  — okuma hatası silinmiş hesap gibi, bozuk tek kimlik bütün sayfanın
  kartlarını düşürecek biçimde gösterilmez.
- Dikkat zili `openReports` (küme − çözülmüş); sayım düşerse 0 değil
  `openReportsUnmeasured`. Liste, zil ve istatistik AYNI kümeyi sayar:
  createdAt'ı zaman damgası olan şikayetler (`sikayet_sorgusu`).
- Kural: create tam beş alan (`safety.dart` `submitReport` ile birebir),
  `createdAt == request.time`, `targetId` '/' taşımaz ve ≤128. Her iki
  koleksiyona da TEK blok uyar (başka joker adıyla ikinci blok, `{r=**}`,
  genel ya da koleksiyon grubu eşleşmesi kilidi `||` gibi atlatırdı);
  `reports` bloğunda TEK create izni var, `reportReviews` bloğu `allow
  read, write: if false`.
- PATCH tek Firestore işleminde; not `ArrayUnion` ile eklenir, tavanlı.
  400 yalnız `SikayetDogrulamaHatasi`; işlem tamamlanamazsa (SDK'nın düz
  `ValueError`ı) 503 + Türkçe metin. Geçersiz hedef ize kullanıcı olarak
  (`targetUid`) yazılmaz.
"""
from __future__ import annotations

import datetime as dt
import logging
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import config
from core import firestore as firestore_client
from main import app
from services import admin_service, stats_service
import _kural_okuyucu as kural_okuyucu
from _sahte_firestore import SahteFirestore

_KOK = Path(__file__).resolve().parents[2]
_SIMDI = dt.datetime.now(dt.timezone.utc)


def _storage_foto(ad: str = "a.png") -> str:
    """Uygulamanın yazdığı biçimde bir Storage indirme bağlantısı —
    projenin KENDİ kovasında (`_foto_guvenli` başka kovayı reddeder)."""
    return (f"https://firebasestorage.googleapis.com/v0/b/"
            f"{config.STORAGE_BUCKET}/o/avatars%2F{ad}?alt=media&token=t")


def _sikayet(dakika: int, eden: str = "u1", hedef: str = "u2",
             sebep: str = "spam") -> dict:
    """Uygulamanın yazdığı belgenin TAM alan kümesi (`safety.dart`
    `submitReport`) — durum alanı yok, gerçekte de yok."""
    return {"reporterId": eden, "targetType": "user", "targetId": hedef,
            "reason": sebep,
            "createdAt": _SIMDI - dt.timedelta(minutes=dakika)}


@pytest.fixture()
def depo(monkeypatch):
    sahte = SahteFirestore({
        "users/u1": {"displayName": "Ayşe", "email": "ayse@ornek.com",
                     "username": "ayse"},
        "users/u2": {"displayName": "Can", "email": "can@ornek.com",
                     "username": "can", "photoUrl": _storage_foto()},
        "users/u3": {"displayName": "Deniz", "email": "deniz@ornek.com",
                     "photoUrl": "https://izleyici.ornek.com/piksel.gif",
                     "authDisabled": True},
    })
    monkeypatch.setattr(firestore_client, "get_client", lambda: sahte)
    return sahte


@pytest.fixture()
def admin(monkeypatch):
    """DEV admin, destek rolü — şikayet uçları destek için açık."""
    monkeypatch.setattr(config, "DEV_MODE", True)
    monkeypatch.setattr(config, "DEV_ADMIN", True)
    monkeypatch.setattr(config, "DEV_ADMIN_ROLE", "support")


@pytest.fixture()
def dolu(depo):
    for i in range(5):
        depo.docs[f"reports/r{i}"] = _sikayet(i)
    depo.docs["reports/r2b"] = _sikayet(2, eden="u3")          # aynı createdAt
    depo.docs["reports/rsil"] = _sikayet(6, eden="u1", hedef="silinmis")
    depo.docs["reportReviews/r1"] = {"status": "resolved",
                                     "resolution": "no_action",
                                     "notes": [{"text": "n"}]}
    return depo


def _izler(depo) -> list[dict]:
    return [v for k, v in depo.docs.items() if k.startswith("adminAudit/")]


# ---------------------------------------------------------------------------
# Liste
# ---------------------------------------------------------------------------

def test_incelemesiz_sikayet_acik_sayilir(dolu, admin):
    """Bekçi: hiçbir gerçek şikayet belgesi durum taşımıyor. Açık süzgeci
    inceleme kaydı OLMAYANLARI getirmeli; getirmeseydi varsayılan liste
    boş görünür ve sahip "şikayet yok" sanardı."""
    with TestClient(app) as client:
        yanit = client.get("/api/v1/admin/reports")
    assert yanit.status_code == 200, yanit.text
    kimlikler = [k["id"] for k in yanit.json()["items"]]
    assert kimlikler == ["r0", "r2b", "r2", "r3", "r4", "rsil"]   # r1 çözüldü
    assert all(k["status"] == "open" for k in yanit.json()["items"])


def test_cozulen_ve_tumu_suzgeci(dolu, admin):
    with TestClient(app) as client:
        cozulen = client.get("/api/v1/admin/reports?status=resolved").json()
        tumu = client.get("/api/v1/admin/reports?status=all").json()
        assert client.get("/api/v1/admin/reports?status=x").status_code == 422
        assert client.get("/api/v1/admin/reports?cursor=!!!").status_code == 400
    assert [k["id"] for k in cozulen["items"]] == ["r1"]
    assert cozulen["items"][0]["resolution"] == "no_action"
    assert cozulen["items"][0]["noteCount"] == 1
    assert len(tumu["items"]) == 7


def test_imlec_cakismasiz_ve_sirali(dolu, admin):
    """createdAt DESC, sonra kimlik DESC (r2b > r2); sayfalar çakışmaz."""
    with TestClient(app) as client:
        ilk = client.get("/api/v1/admin/reports?status=all&limit=3").json()
        assert [k["id"] for k in ilk["items"]] == ["r0", "r1", "r2b"]
        assert ilk["nextCursor"]
        ikinci = client.get("/api/v1/admin/reports?status=all&limit=3"
                            f"&cursor={ilk['nextCursor']}").json()
        assert [k["id"] for k in ikinci["items"]] == ["r2", "r3", "r4"]
        ucuncu = client.get("/api/v1/admin/reports?status=all&limit=3"
                            f"&cursor={ikinci['nextCursor']}").json()
    assert [k["id"] for k in ucuncu["items"]] == ["rsil"]
    assert ucuncu["nextCursor"] is None
    assert ucuncu["scanCapped"] is False


def test_bellekte_suzgec_imleci_son_gosterilenden(dolu, admin):
    """Açık süzgecinde r1 (çözülmüş) atlanır; ikinci sayfa r2b'yi tekrar
    etmez ve r2'den başlar."""
    with TestClient(app) as client:
        ilk = client.get("/api/v1/admin/reports?limit=2").json()
        assert [k["id"] for k in ilk["items"]] == ["r0", "r2b"]
        ikinci = client.get("/api/v1/admin/reports?limit=2"
                            f"&cursor={ilk['nextCursor']}").json()
    assert [k["id"] for k in ikinci["items"]] == ["r2", "r3"]


def test_tarama_tavani_sessizce_kesmez(depo, admin, monkeypatch):
    """Tavan aşılınca sayfa eksik dolabilir ama `nextCursor` + `scanCapped`
    döner — "şikayet yok" denmez."""
    monkeypatch.setattr(admin_service, "SIKAYET_TARAMA_TAVANI", 3)
    monkeypatch.setattr(admin_service, "_SIKAYET_PARTI", 3)
    for i in range(6):
        depo.docs[f"reports/c{i}"] = _sikayet(i)
        depo.docs[f"reportReviews/c{i}"] = {"status": "resolved"}
    depo.docs["reports/z"] = _sikayet(9)                      # tek açık, en eski
    with TestClient(app) as client:
        ilk = client.get("/api/v1/admin/reports").json()
        assert ilk["items"] == []
        assert ilk["scanCapped"] is True and ilk["nextCursor"]
        ikinci = client.get(f"/api/v1/admin/reports?cursor={ilk['nextCursor']}").json()
        assert ikinci["items"] == [] and ikinci["nextCursor"]
        ucuncu = client.get(f"/api/v1/admin/reports?cursor={ikinci['nextCursor']}").json()
    assert [k["id"] for k in ucuncu["items"]] == ["z"]
    assert ucuncu["nextCursor"] is None


def test_satir_alan_kumesi_eposta_tasimaz(dolu, admin):
    """Asgari veri: şikayet eden ve hedefin e-postası satırda YOK. Kayıt
    hesap silmede de kalıyor; moderasyon e-posta gerektirmiyor."""
    with TestClient(app) as client:
        govde = client.get("/api/v1/admin/reports").json()
    satir = govde["items"][0]
    assert set(satir) == {"id", "createdAt", "reason", "targetType", "status",
                          "resolution", "resolvedAt", "updatedAt",
                          "noteCount", "reporter", "target"}
    assert set(satir["reporter"]) == {"uid", "displayName", "username",
                                      "exists", "gecersiz"}
    assert set(satir["target"]) == {"uid", "displayName", "username",
                                    "exists", "gecersiz", "authDisabled",
                                    "photoUrl", "hasPhoto"}
    assert satir["reporter"] == {"uid": "u1", "displayName": "Ayşe",
                                 "username": "ayse", "exists": True,
                                 "gecersiz": False}
    assert "notes" not in satir
    assert "ornek.com" not in repr(govde)           # hiçbir e-posta sızmadı


def test_silinmis_hesap_ve_okunamayan_hesap_ayri(dolu, admin, monkeypatch):
    with TestClient(app) as client:
        satirlar = {k["id"]: k for k in
                    client.get("/api/v1/admin/reports").json()["items"]}
    assert satirlar["rsil"]["target"]["exists"] is False
    assert satirlar["rsil"]["target"]["uid"] == "silinmis"

    def dusen_okuma(refs):
        raise RuntimeError("users okunamadı")
    asil = dolu.get_all
    monkeypatch.setattr(dolu, "get_all", lambda refs: (
        dusen_okuma(refs) if refs and "users/" in refs[0].path else asil(refs)))
    with TestClient(app) as client:
        satir = client.get("/api/v1/admin/reports").json()["items"][0]
    assert satir["target"]["exists"] is None       # "silinmiş" DEĞİL
    assert satir["reporter"]["exists"] is None


def test_inceleme_okunamazsa_500_sessiz_acik_degil(dolu, admin, monkeypatch):
    """İnceleme okunamazsa her şikayet açık görünürdü; çözülmüşler listeye
    sessizce geri dolmasın — hata dönsün."""
    asil = dolu.get_all

    def secici(refs):
        if refs and "reportReviews/" in refs[0].path:
            raise RuntimeError("inceleme okunamadı")
        return asil(refs)
    monkeypatch.setattr(dolu, "get_all", secici)
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/reports").status_code == 500


def test_bilinmeyen_sebep_ham_doner_ve_foto_beyaz_liste(dolu, admin):
    dolu.docs["reports/rham"] = _sikayet(0, hedef="u3",
                                         sebep="<b>Uygunsuz içerik</b>")
    with TestClient(app) as client:
        satirlar = {k["id"]: k for k in
                    client.get("/api/v1/admin/reports").json()["items"]}
    assert satirlar["rham"]["reason"] == "<b>Uygunsuz içerik</b>"   # panel kaçışlar
    # Bilinmeyen ana makinedeki fotoğraf panelde açılmaz (izleme pikseli).
    assert satirlar["rham"]["target"]["photoUrl"] is None
    assert satirlar["rham"]["target"]["hasPhoto"] is True
    assert satirlar["rham"]["target"]["authDisabled"] is True
    assert satirlar["r0"]["target"]["photoUrl"].startswith(
        "https://firebasestorage.googleapis.com/")


_TB = chr(92)          # ters bölü — kaynakta kaçış katmanına güvenilmez
_KOVA_YOLU = f"/v0/b/{config.STORAGE_BUCKET}/o/avatars%2Fa.png"


@pytest.mark.parametrize("url,beklenen", [
    (f"https://firebasestorage.googleapis.com{_KOVA_YOLU}", True),
    ("https://lh3.googleusercontent.com/a/b", True),
    (f"http://firebasestorage.googleapis.com{_KOVA_YOLU}", False),  # https değil
    ("https://firebasestorage.googleapis.com.kotu.com/a", False),   # sonek
    ("https://kotu.com/@firebasestorage.googleapis.com/a", False),
    # Ölçülen atlatma: Python userinfo'yu '@'dan ayırıp ana makineyi Google
    # sanıyordu; tarayıcı ters bölüyü yol ayracı sayıp kotu.com'a gidiyor.
    (f"https://kotu.com{_TB}@firebasestorage.googleapis.com{_KOVA_YOLU}", False),
    (f"https://kotu.com{_TB}@lh3.googleusercontent.com/a", False),
    (f"https://lh3.googleusercontent.com/a{_TB}b", False),          # yolda da
    # userinfo ve port — uygulamanın yazdığı adreslerde hiçbiri yok.
    (f"https://kullanici@firebasestorage.googleapis.com{_KOVA_YOLU}", False),
    ("https://a:b@lh3.googleusercontent.com/a", False),
    ("https://lh3.googleusercontent.com:443/a", False),
    ("https://lh3.googleusercontent.com:8443/a", False),
    ("https://lh3.googleusercontent.com:abc/a", False),             # bozuk port
    # Büyük harfli ana makine: netloc ile hostname ayrışır.
    (f"https://FIREBASESTORAGE.googleapis.com{_KOVA_YOLU}", False),
    ("https://Lh3.googleusercontent.com/a", False),
    # Başka projenin kovası, ve kova adını önek olarak taşıyan sahte kova.
    ("https://firebasestorage.googleapis.com/v0/b/baska.appspot.com/o/p.gif", False),
    (f"https://firebasestorage.googleapis.com/v0/b/{config.STORAGE_BUCKET}x/o/p", False),
    ("https://firebasestorage.googleapis.com/p.gif", False),
    # Nokta parçası: tarayıcı yolu çözer ve kova önekinden çıkar.
    (f"https://firebasestorage.googleapis.com/v0/b/{config.STORAGE_BUCKET}/o/../../baska/o/p", False),
    (f"https://firebasestorage.googleapis.com/v0/b/{config.STORAGE_BUCKET}/o/%2e%2E/%2e./baska/o/p", False),
    ("https://lh3.googleusercontent.com/./a", False),
    # Boşluk, kontrol karakteri, ASCII dışı (tarayıcı siler/IDNA eşler).
    ("https://lh3.googleusercontent.com/a b", False),
    ("https://lh3.googleusercontent.com/a" + chr(9) + "b", False),
    ("https://lh3.googleusercontent.com/" + chr(0xE4), False),
    ("https://lh3.googleusercontent.com" + chr(0xFF0E) + "kotu.com/a", False),
    ("https:lh3.googleusercontent.com/a", False),                   # // yok
    ("javascript:alert(1)", False),
    ("", False), (None, False), (42, False),
])
def test_foto_guvenli(url, beklenen):
    assert (admin_service._foto_guvenli(url) is not None) is beklenen


def test_foto_guvenli_adresi_parcalardan_kurar():
    """Dönen adres girdinin kendisi değil, ayrıştırılmış parçalardan
    kurulan adres: geçerli bağlantı birebir aynı kalır, parça (#) düşer."""
    gecerli = _storage_foto()
    assert admin_service._foto_guvenli(gecerli) == gecerli
    assert (admin_service._foto_guvenli("https://lh3.googleusercontent.com/a=s96-c#x")
            == "https://lh3.googleusercontent.com/a=s96-c")


# ---------------------------------------------------------------------------
# Ayrıntı + PATCH
# ---------------------------------------------------------------------------

def test_detay_notlar_ve_sayimlar_404(dolu, admin):
    with TestClient(app) as client:
        kayit = client.get("/api/v1/admin/reports/r1").json()["item"]
        assert client.get("/api/v1/admin/reports/yok").status_code == 404
    assert kayit["notes"] == [{"text": "n"}]
    assert kayit["status"] == "resolved"
    assert kayit["targetReportCount"] == 6          # u2 hakkında 6 şikayet
    assert kayit["reporterReportCount"] == 6        # u1'in gönderdikleri


def test_patch_cozer_not_ekler_kanita_dokunmaz_iz_yazar(dolu, admin):
    kanit = dict(dolu.docs["reports/r0"])
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r0",
                             json={"status": "resolved",
                                   "resolution": "account_disabled",
                                   "note": "  360'tan kapatıldı  "})
    assert yanit.status_code == 200, yanit.text
    assert dolu.docs["reports/r0"] == kanit           # kanıt olduğu gibi
    inc = dolu.docs["reportReviews/r0"]
    assert inc["status"] == "resolved"
    assert inc["resolution"] == "account_disabled"
    assert inc["resolvedBy"] == "dev-user"
    assert isinstance(inc["resolvedAt"], dt.datetime)
    assert inc["notes"][0]["text"] == "360'tan kapatıldı"
    assert inc["targetId"] == "u2"
    govde = yanit.json()["item"]
    assert govde["status"] == "resolved" and govde["noteCount"] == 1

    izler = _izler(dolu)
    assert len(izler) == 1
    iz = izler[0]
    assert iz["action"] == "report.update"
    assert iz["targetUid"] == "u2"
    assert iz["params"] == {"rid": "r0", "status": "resolved",
                            "resolution": "account_disabled",
                            "hasNote": True}
    assert "kapatıldı" not in repr(iz)               # not metni ize girmez


def test_yeniden_acmak_cozumu_siler(dolu, admin):
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r1",
                             json={"status": "open"})
    assert yanit.status_code == 200
    inc = dolu.docs["reportReviews/r1"]
    assert inc["status"] == "open"
    assert inc["resolution"] is None and inc["resolvedAt"] is None
    assert inc["notes"] == [{"text": "n"}]           # notlar durur


def test_acik_kayda_cozum_400(dolu, admin):
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r0",
                             json={"resolution": "no_action"})
    assert yanit.status_code == 400
    assert "reportReviews/r0" not in dolu.docs
    assert _izler(dolu) == []


@pytest.mark.parametrize("govde,kod", [
    ({}, 400),
    ({"note": "   "}, 400),
    ({"status": "closed"}, 422),
    ({"resolution": "name_reset"}, 422),            # olmayan eylem kodu YOK
    ({"note": "x" * 301}, 422),
])
def test_patch_kotu_govde(dolu, admin, govde, kod):
    with TestClient(app) as client:
        assert client.patch("/api/v1/admin/reports/r0",
                            json=govde).status_code == kod
    assert _izler(dolu) == []


def test_patch_yok_404_iz_yok(dolu, admin):
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/yok",
                             json={"status": "resolved"})
    assert yanit.status_code == 404
    assert "reportReviews/yok" not in dolu.docs
    assert _izler(dolu) == []


def test_admin_olmayan_403(dolu, monkeypatch):
    monkeypatch.setattr(config, "DEV_MODE", True)
    monkeypatch.setattr(config, "DEV_ADMIN", False)
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/reports").status_code == 403
        assert client.get("/api/v1/admin/reports/r0").status_code == 403
        assert client.patch("/api/v1/admin/reports/r0",
                            json={"status": "resolved"}).status_code == 403
    assert "reportReviews/r0" not in dolu.docs


# ---------------------------------------------------------------------------
# Sayım: zil + istatistik
# ---------------------------------------------------------------------------

def test_acik_sayi_toplam_eksi_cozulen(dolu):
    assert stats_service.acik_sikayet_sayisi(dolu) == 6
    dolu.docs["reportReviews/r0"] = {"status": "resolved"}
    dolu.docs["reportReviews/r2"] = {"status": "open"}      # yeniden açılmış
    assert stats_service.acik_sikayet_sayisi(dolu) == 5
    # Konsoldan silinmiş şikayetin artık incelemesi sayıyı eksiye itmez.
    for i in range(10):
        dolu.docs[f"reportReviews/yetim{i}"] = {"status": "resolved"}
    assert stats_service.acik_sikayet_sayisi(dolu) == 0


def test_zil_acik_sikayet_ve_sozluk_etiketi(dolu, monkeypatch):
    from core import app_gate
    monkeypatch.setattr(app_gate, "current_min_build",
                        lambda platform=None: 0)
    kalemler = {k["tur"]: k for k in admin_service.attention()}
    kalem = kalemler["openReports"]
    assert kalem["sayi"] == 6
    assert kalem["rota"] == "#/sikayetler"
    assert kalem["seviye"] == "uyari"
    # Eski (canlı) panelin sözlüğünde bu kalem yok; sunucu etiketi yeni
    # paneldekiyle AYNI olmalı, açıklama konsoldaki yeri söylemeli.
    sozluk = (_KOK / "web" / "rytho-admin" / "sozluk.js").read_text(encoding="utf-8")
    eslesme = re.search(r"openReports: \{ etiket: '([^']+)'", sozluk)
    assert eslesme and kalem["label"] == eslesme.group(1)
    assert "reports" in kalem["detail"]


def test_zil_sifirda_kalem_yok(depo, monkeypatch):
    from core import app_gate
    monkeypatch.setattr(app_gate, "current_min_build",
                        lambda platform=None: 0)
    turler = {k["tur"] for k in admin_service.attention()}
    assert "openReports" not in turler and "openReportsUnmeasured" not in turler


def test_zil_olculemeyen_sayim_sifir_degil(dolu, monkeypatch):
    from core import app_gate
    monkeypatch.setattr(app_gate, "current_min_build",
                        lambda platform=None: 0)
    monkeypatch.setattr(stats_service, "acik_sikayet_sayisi", lambda c: -1)
    kalemler = {k["tur"]: k for k in admin_service.attention()}
    assert "openReports" not in kalemler
    kalem = kalemler["openReportsUnmeasured"]
    assert kalem["olculemedi"] is True and kalem["sayi"] > 0
    sozluk = (_KOK / "web" / "rytho-admin" / "sozluk.js").read_text(encoding="utf-8")
    eslesme = re.search(r"openReportsUnmeasured: \{ etiket: '([^']+)'", sozluk)
    assert eslesme and kalem["label"] == eslesme.group(1)


def test_istatistik_toplam_ve_acik_ayri(dolu, monkeypatch):
    """`reportsOpen` eskiden süzgeçsiz sayımdı (adı yanlış). Toplam artık
    `reportsTotal`; açık = toplam − çözülmüş."""
    monkeypatch.setattr("services.stats_service.firestore_client.get_client",
                        lambda: dolu)
    from core import app_gate
    app_gate.reset_memo()
    try:
        d = stats_service.collect()
    finally:
        app_gate.reset_memo()
    assert d["social"]["reportsTotal"] == 7
    assert d["social"]["reportsOpen"] == 6


# ---------------------------------------------------------------------------
# Panel kaynağı
# ---------------------------------------------------------------------------

def _yorumsuz_js(kaynak: str) -> str:
    """Bir şeyin YOKLUĞUNU arayan bekçi onu anlatan yorumu görmemeli."""
    kaynak = re.sub(r"/\*.*?\*/", "", kaynak, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", kaynak)


def test_sebep_kumesi_uygulamayla_ayni():
    """Panelin sebep sözlüğü uygulamanın yazdığı kodlarla birebir: yeni bir
    sebep eklenir de sözlüğe girmezse panel onu "kayıtlı değer" diye ham
    gösterir; ters yönde sözlükte ölü anahtar kalır."""
    dart = (_KOK / "apps" / "mobile" / "lib" / "core" / "safety.dart").read_text(encoding="utf-8")
    blok = re.search(r"kReportReasons = \[(.*?)\];", dart, re.S)
    assert blok
    uygulama = set(re.findall(r"'([a-z_]+)'", blok.group(1)))
    sozluk = (_KOK / "web" / "rytho-admin" / "sozluk.js").read_text(encoding="utf-8")
    harita = re.search(r"var SIKAYET_SEBEP = \{(.*?)\};", sozluk, re.S)
    assert harita
    panel = set(re.findall(r"^\s*([a-z_]+):", harita.group(1), re.M))
    assert uygulama == panel == {"spam", "harassment", "inappropriate", "other"}


def test_cozum_ve_durum_kumeleri_sunucuyla_ayni():
    sozluk = (_KOK / "web" / "rytho-admin" / "sozluk.js").read_text(encoding="utf-8")
    cozum = re.search(r"var SIKAYET_COZUM = \{(.*?)\};", sozluk, re.S)
    durum = re.search(r"var SIKAYET_DURUM = \{(.*?)\};", sozluk, re.S)
    assert cozum and durum
    assert set(re.findall(r"([a-z_]+):", cozum.group(1))) == set(admin_service.SIKAYET_COZUMLERI)
    assert set(re.findall(r"([a-z_]+):", durum.group(1))) == set(admin_service.SIKAYET_DURUMLARI)


def test_panel_rota_menu_betik_ve_gorunum_ayni():
    """Bir görünüm dört yerde bağlanıyor (ROTALAR, menü, betik etiketi,
    kayıt); biri unutulursa sayfa ya açılmaz ya menüde görünmez. Küme
    eşitliği bütün görünümler için."""
    panel = _KOK / "web" / "rytho-admin"
    app_js = (panel / "app.js").read_text(encoding="utf-8")
    blok = re.search(r"var ROTALAR = \[(.*?)\];", app_js, re.S)
    assert blok
    rotalar = set(re.findall(r"ad: '([a-z]+)'", blok.group(1)))
    html = (panel / "index.html").read_text(encoding="utf-8")
    nav = re.search(r'<nav class="yan-nav".*?</nav>', html, re.S)
    assert nav
    menu = set(re.findall(r'href="#/([a-z]+)"', nav.group(0)))
    betik = set(re.findall(r'/rytho-admin/gorunumler/([a-z]+)\.js', html))
    kayit = set()
    for js in (panel / "gorunumler").glob("*.js"):
        kayit |= set(re.findall(r"RY\.gorunumler\.([a-z]+) =",
                                _yorumsuz_js(js.read_text(encoding="utf-8"))))
    assert "sikayetler" in rotalar
    assert rotalar == menu == kayit, (rotalar, menu, kayit)
    assert betik == {p.stem for p in (panel / "gorunumler").glob("*.js")}


def test_panel_sikayet_gorunumu_eposta_gostermez():
    """Satırda e-posta zaten yok; görünüm de onu okumaya çalışmamalı (biri
    sunucuya eklerse panel kendiliğinden basmasın)."""
    js = _yorumsuz_js((_KOK / "web" / "rytho-admin" / "gorunumler"
                       / "sikayetler.js").read_text(encoding="utf-8"))
    # Not yazanın e-postası (yönetici) tek izinli kullanım.
    assert re.findall(r"\.email\b", js) == []
    assert re.findall(r"\badminEmail\b", js) == ["adminEmail"]


# ---------------------------------------------------------------------------
# Bozuk createdAt — liste, zil ve istatistik AYNI küme
# ---------------------------------------------------------------------------

def _gercek_basvuru():
    """Gerçek SDK'nın DocumentReference'ı (ağsız kurulur): değiştirilmiş
    bir istemcinin createdAt'a yazabileceği, JSON'a çevrilemeyen tür."""
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore

    istemci = firestore.Client(project="sahte",
                               credentials=AnonymousCredentials())
    return istemci.collection("users").document("u1")


def _bozuk_ekle(depo) -> list[str]:
    """Canlı create kuralı createdAt'a bakmıyor: zaman damgası olmayan her
    tür yazılabiliyor. Bayt ve başvuru tür sırasında zaman damgasının
    ÜSTÜNDE — DESC sıralamada listenin başına çıkarlar."""
    turler = {"bayt": bytes([0xFF]), "dizge": "2026-12-20", "sayi": 17,
              "null": None, "harita": {"x": 1},
              "basvuru": _gercek_basvuru()}
    for ad, deger in turler.items():
        belge = _sikayet(0)
        belge["createdAt"] = deger
        depo.docs[f"reports/bozuk_{ad}"] = belge
    eksik = _sikayet(0)
    del eksik["createdAt"]
    depo.docs["reports/bozuk_eksik"] = eksik
    return [f"bozuk_{ad}" for ad in turler] + ["bozuk_eksik"]


def test_bozuk_createdat_listeyi_dusurmez_ve_listeye_girmez(dolu, admin):
    """Eskiden bayt createdAt'lı tek bir şikayet her açılışta 500 veriyordu
    (FastAPI baytı UTF-8 diye çözmeye çalışır) ve dizge createdAt imlece
    girip sonraki sayfayı 400'e çeviriyordu. Küme artık zaman damgası
    olanlar: bozuk belge ne listede ne imleçte."""
    _bozuk_ekle(dolu)
    with TestClient(app) as client:
        acik = client.get("/api/v1/admin/reports")
        assert acik.status_code == 200, acik.text
        assert [k["id"] for k in acik.json()["items"]] == [
            "r0", "r2b", "r2", "r3", "r4", "rsil"]
        gorulen, imlec = [], None
        while True:
            adres = "/api/v1/admin/reports?status=all&limit=2"
            yanit = client.get(adres + (f"&cursor={imlec}" if imlec else ""))
            assert yanit.status_code == 200, yanit.text
            gorulen += [k["id"] for k in yanit.json()["items"]]
            imlec = yanit.json()["nextCursor"]
            if not imlec:
                break
    assert gorulen == ["r0", "r1", "r2b", "r2", "r3", "r4", "rsil"]


def test_bozuk_createdat_zili_ve_istatistigi_sisirmez(dolu, monkeypatch):
    """Alanı olmayan belge `order_by` yüzünden listeye girmiyor ama
    süzgeçsiz `count()` onu sayıyordu: zil "N açık" der, liste boş kalır,
    kayıt çözülemez. Zil, istatistik ve liste aynı kümeden sayar."""
    _bozuk_ekle(dolu)
    assert stats_service.acik_sikayet_sayisi(dolu) == 6
    monkeypatch.setattr("services.stats_service.firestore_client.get_client",
                        lambda: dolu)
    from core import app_gate
    app_gate.reset_memo()
    try:
        d = stats_service.collect()
    finally:
        app_gate.reset_memo()
    assert d["social"]["reportsTotal"] == 7
    assert d["social"]["reportsOpen"] == 6


@pytest.mark.parametrize("ad", ["bayt", "basvuru", "dizge", "eksik"])
def test_bozuk_createdat_ayrinti_200_ve_zaman_yok(dolu, admin, ad):
    """Ayrıntı belgeyi kimliğiyle okur, küme süzgecinden geçmez: createdAt
    yalnız zaman damgasıysa döner, yoksa None — ham değer yanıtı 500'e
    düşürürdü."""
    _bozuk_ekle(dolu)
    with TestClient(app) as client:
        yanit = client.get(f"/api/v1/admin/reports/bozuk_{ad}")
    assert yanit.status_code == 200, yanit.text
    assert yanit.json()["item"]["createdAt"] is None


def test_imlec_yalniz_zaman_damgasindan_kurulur():
    from _sahte_firestore import Anlik

    iyi = Anlik(None, "reports/a", {"createdAt": _SIMDI})
    assert admin_service._sikayet_imleci(iyi) == [_SIMDI, "a"]
    kotu = Anlik(None, "reports/b", {"createdAt": "2026-12-20"})
    with pytest.raises(RuntimeError):
        admin_service._sikayet_imleci(kotu)


@pytest.mark.parametrize("kimlik", ["a/b", "__x__", "..", "", 7])
def test_kurcalanmis_imlec_kimligi_400(dolu, admin, kimlik):
    """`__name__` imleci SDK'da belge başvurusuna çevrilir; '/' taşıyan
    kimlik orada ValueError fırlatıp 500 olurdu."""
    from core import cursor as cursor_codec

    imlec = cursor_codec.encode([_SIMDI, kimlik])
    with TestClient(app) as client:
        assert client.get(f"/api/v1/admin/reports?cursor={imlec}").status_code == 400


def _ham_imlec(json_metni: str) -> str:
    import base64

    return base64.urlsafe_b64encode(json_metni.encode()).decode().rstrip("=")


@pytest.mark.parametrize("zaman", ["1e300", "-1e300", "1e20", "Infinity",
                                   "NaN", "null", "[1]", "{}", '"abc"'])
def test_imlec_zaman_degeri_cevrilemezse_valueerror_ve_400(dolu, admin, zaman):
    """`{"$ts": …}` datetime'a çevrilemiyorsa `decode` ValueError vermeli:
    uçlar yalnız ValueError'ı 400'e çeviriyor. Eskiden taşan değer
    (`1e300`, `Infinity`) OverflowError, `null`/liste TypeError ile
    kaçıyordu ve kurcalanmış imleç 500 alıyordu (çürütme turu)."""
    from core import cursor as cursor_codec

    imlec = _ham_imlec('[{"$ts":' + zaman + '},"r0"]')
    with pytest.raises(ValueError):
        cursor_codec.decode(imlec)
    with TestClient(app) as client:
        assert client.get(f"/api/v1/admin/reports?cursor={imlec}").status_code == 400


# ---------------------------------------------------------------------------
# Sahte Firestore: tz'siz datetime
# ---------------------------------------------------------------------------

def test_sahte_tz_siz_zamani_suzgecte_de_utc_sayar():
    """Gerçek SDK tz'siz datetime'ı UTC zaman damgası olarak yazar ve
    süzgeç değerini de öyle kodlar (`_sahte_firestore._zaman_utc`). Sahtenin
    sıralaması bunu zaten yapıyordu, aralık süzgeci ise tz'siz değeri
    Python'un `TypeError`ı yüzünden sessizce düşürüyordu: tz'siz createdAt
    yazan bir test belgesi şikayet kümesinden sahtede düşer, gerçekte
    düşmezdi (çürütme turunda ölçüldü).

    Sahtenin eşitlediği dört süzgeç yolunun dördü de burada: aralık
    (`sikayet_sorgusu`'nun `>=`'i), `==`, `in` (liste ÖĞELERİ) ve
    `array_contains` (belgedeki dizinin öğeleri). Son ikisi bir tur
    eşitlenmiş ama tutulmamıştı (çürütme turu: ikisinin eşitlemesi
    kaldırılınca takım yeşil kaldı)."""
    an = dt.datetime(2026, 12, 20, 10)
    an_utc = an.replace(tzinfo=dt.timezone.utc)
    sahte = SahteFirestore({
        "reports/naif": {"createdAt": an, "zamanlar": [an]},
        "reports/utc": {"createdAt": an_utc, "zamanlar": [an_utc]},
    })
    kume = [a.id for a in stats_service.sikayet_sorgusu(sahte)
            .order_by("createdAt").stream()]
    assert sorted(kume) == ["naif", "utc"]
    from google.cloud.firestore_v1.base_query import FieldFilter

    def suz(alan, islem, deger):
        return sorted(a.id for a in sahte.collection("reports").where(
            filter=FieldFilter(alan, islem, deger)).stream())
    for deger in (an, an_utc):
        assert suz("createdAt", "==", deger) == ["naif", "utc"]
        assert suz("createdAt", "in", [deger]) == ["naif", "utc"]
        assert suz("zamanlar", "array_contains", deger) == ["naif", "utc"]


# ---------------------------------------------------------------------------
# Geçersiz hedef kimliği
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("kimlik,gecerli", [
    ("u1", True), ("Xy7Pq0aBcDeFgHiJkLmNoPqRsTu1", True),
    ("ü", True), ("a.b", True), ("___", True), ("__x", True),
    ("a" * 1500, True),
    ("", False), (".", False), ("..", False), ("a/b", False),
    ("u9/blocked/u2", False), ("__x__", False), ("____", False),
    ("a" * 1501, False), ("ü" * 751, False),           # 1502 bayt
    (chr(0xD800), False),                               # UTF-8 değil
    (None, False), (42, False),
])
def test_belge_kimligi_gecerli(kimlik, gecerli):
    assert admin_service._belge_kimligi_gecerli(kimlik) is gecerli


def test_bolu_tasiyan_hedef_yalniz_kendi_satirinda_gecersiz(dolu, admin):
    """Gerçek SDK `document('x/y')`de ValueError fırlatır; eskiden bu toplu
    okumanın try'ında yutuluyordu ve SAYFADAKİ HERKES "okunamadı"
    görünüyordu. Sahte artık aynı hatayı veriyor."""
    belge = _sikayet(0, hedef="x/y")
    belge["createdAt"] = _SIMDI + dt.timedelta(minutes=1)
    dolu.docs["reports/rbol"] = belge
    with TestClient(app) as client:
        yanit = client.get("/api/v1/admin/reports")
    assert yanit.status_code == 200, yanit.text
    satirlar = {k["id"]: k for k in yanit.json()["items"]}
    hedef = satirlar["rbol"]["target"]
    assert hedef["gecersiz"] is True and hedef["exists"] is None
    assert hedef["uid"] == "x/y" and hedef["displayName"] is None
    assert satirlar["rbol"]["reporter"]["exists"] is True     # eden okundu
    assert satirlar["r0"]["target"] == {
        "uid": "u2", "displayName": "Can", "username": "can",
        "exists": True, "gecersiz": False, "authDisabled": False,
        "photoUrl": _storage_foto(), "hasPhoto": True}


def test_alt_koleksiyona_cozulen_hedef_karti_sahteleyemez(dolu, admin):
    """`targetId = 'u9/blocked/u2'` gerçek SDK'da GEÇERLİ bir başvurudur
    (`users/u9/blocked/u2`) ve o belgeyi u9 kendisi yazar (engel kuralında
    alan kısıtı yok). Kimlik süzülmeseydi ve sonuç `id` ('u2') ile
    eşlenseydi u9'un uydurduğu ad u2'nin gerçek kartının üstüne yazılırdı."""
    dolu.docs["users/u9"] = {"displayName": "Saldırgan"}
    dolu.docs["users/u9/blocked/u2"] = {"displayName": "SAHTE",
                                        "username": "sahte"}
    belge = _sikayet(0, eden="u9", hedef="u9/blocked/u2")
    belge["createdAt"] = _SIMDI + dt.timedelta(minutes=1)
    dolu.docs["reports/rsahte"] = belge
    with TestClient(app) as client:
        satirlar = client.get("/api/v1/admin/reports").json()["items"]
    assert "SAHTE" not in repr(satirlar)
    for satir in satirlar:
        if satir["target"]["uid"] == "u2":
            assert satir["target"]["displayName"] == "Can"
    sahte = next(s for s in satirlar if s["id"] == "rsahte")
    assert sahte["target"]["gecersiz"] is True


def test_kisi_sonucu_istenen_yolla_eslenir(depo, monkeypatch):
    """Anlık görüntünün `id`si yolun SON parçası; başka yoldaki bir belge
    aynı kimliği taşıyabilir. Eşleme istenen yol (`users/<uid>`) ile."""
    from _sahte_firestore import Anlik

    monkeypatch.setattr(depo, "get_all", lambda refs: [
        Anlik(depo, "users/u9/blocked/u2", {"displayName": "SAHTE"})])
    assert admin_service._sikayet_kisileri(depo, ["u2"]) == {}


def test_gecersiz_hedef_ayrintisi_sayimsiz_ve_kisaltilmis(dolu, admin):
    uzun = "x/" + "y" * 5000
    dolu.docs["reports/ruzun"] = _sikayet(0, hedef=uzun)
    with TestClient(app) as client:
        yanit = client.get("/api/v1/admin/reports/ruzun")
    assert yanit.status_code == 200, yanit.text
    kayit = yanit.json()["item"]
    assert kayit["target"]["gecersiz"] is True
    assert kayit["target"]["uid"] == uzun[:128]
    assert kayit["targetReportCount"] == -1            # panel "—"
    assert kayit["reporterReportCount"] == 7           # u1'in gönderdikleri


def test_gecersiz_kimlik_firestorea_hic_gitmez(monkeypatch):
    """Sahte, sunucunun ayrılmış kimlik reddini (`__.*__`, '.', '..')
    taklit etmiyor — ölçülmedi; o yüzden kapının kendisi ölçülür: geçersiz
    kimlikle istemci HİÇ kurulmaz."""
    def dokunma():
        raise AssertionError("geçersiz kimlikle Firestore'a gidildi")
    monkeypatch.setattr(admin_service, "_client", dokunma)
    assert admin_service.reports_get("__x__") is None
    assert admin_service.reports_get("a/b") is None
    assert admin_service.reports_update("..", status="resolved",
                                        admin_uid="a") is None


@pytest.mark.parametrize("rid", ["__x__", "____"])
def test_gecersiz_sikayet_kimligi_404_yazimsiz(dolu, admin, rid):
    with TestClient(app) as client:
        assert client.get(f"/api/v1/admin/reports/{rid}").status_code == 404
        assert client.patch(f"/api/v1/admin/reports/{rid}",
                            json={"status": "resolved"}).status_code == 404
    assert not any(k.startswith("reportReviews/_") for k in dolu.docs)
    assert _izler(dolu) == []


# ---------------------------------------------------------------------------
# PATCH: tek işlem, ArrayUnion, not tavanı
# ---------------------------------------------------------------------------

def test_patch_okuma_ve_yazim_tek_islemde(dolu, admin):
    """Şikayet ve inceleme İŞLEMİN İÇİNDE okunur, yazım commit'le gider.
    Sahte işlem gerçek `firestore.transactional` süsleyicisiyle koşuyor
    (kimliğe indirilmedi): sayaçlar ancak işlem gerçekten açılıp
    commit edilirse artar."""
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r0",
                             json={"status": "resolved"})
    assert yanit.status_code == 200, yanit.text
    assert dolu.islem_okumalari == 2
    assert dolu.islem_commitleri == 1
    assert dolu.islem_yazimlari == ["reportReviews/r0"]   # işlemden geçti
    assert dolu.docs["reportReviews/r0"]["status"] == "resolved"


def test_patch_dogrulama_hatasi_islemi_geri_alir(dolu, admin):
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r0",
                             json={"resolution": "other", "note": "x"})
    assert yanit.status_code == 400
    assert dolu.islem_commitleri == 0
    assert "reportReviews/r0" not in dolu.docs


def _islem_kur(dolu, monkeypatch, *, begin=None, commit=None, deneme=1):
    """`client.transaction()` yerine hatası ayarlanmış bir `SahteIslem`;
    gerçek `transactional` süsleyicisi aynen koşar (deneme döngüsü, geri
    alma ve hata sarmalama SDK'nın kendi kodu)."""
    import _sahte_firestore as sf

    kurulan = []

    class Islem(sf.SahteIslem):
        def __init__(self, depo):
            super().__init__(depo)
            self._max_attempts = deneme
            self.commit_denemesi = 0

        def _begin(self, retry_id=None):
            if begin is not None:
                raise begin
            super()._begin(retry_id)

        def _commit(self):
            self.commit_denemesi += 1
            if commit is not None:
                raise commit
            return super()._commit()

    def transaction(**_):
        kurulan.append(Islem(dolu))
        return kurulan[-1]
    monkeypatch.setattr(dolu, "transaction", transaction)
    return kurulan


def _panel_turkce_harf_sinifi() -> str:
    """Panelin "bu ayrıntı Türkçe, olduğu gibi göster" şartı
    (`web/assets/ry-api.js` `TURKCE_HARF`), kaynağından okunmuş karakter
    sınıfı — sınıf orada değişirse bekçi de onu izler."""
    js = (_KOK / "web" / "assets" / "ry-api.js").read_text(encoding="utf-8")
    eslesme = re.search(r"var TURKCE_HARF = /(\[[^\]/]+\])/;", js)
    assert eslesme, "ry-api.js'te TURKCE_HARF bulunamadı"
    return eslesme.group(1)


@pytest.mark.parametrize("durum", ["cakisma", "baslatilamadi"])
def test_patch_islem_tamamlanamazsa_503_turkce_yazimsiz(dolu, admin,
                                                      monkeypatch, durum):
    """SDK işlem tamamlanamayınca da `ValueError` fırlatıyor: çakışmada
    (`Aborted`) denemeler tükenince "Failed to commit transaction in 5
    attempts.", işlem hiç başlatılamazsa (BeginTransaction düştü) geri alma
    kimliksiz kaldığı için "…cannot be rolled back" — ikisi de SDK 2.32.0
    `Transaction`ıyla ölçüldü. Uç eskiden her `ValueError`ı 400 sayıyordu:
    yanıt İngilizce SDK metniyle dönüyor, panel de onu göstermeyip 400'ün
    genel metnini ("İstek geçersiz — girdiyi kontrol edip tekrar dene.")
    basıyordu — geçici bir çakışma yöneticinin girdisi yanlışmış gibi.
    Şimdi 503 + Türkçe metin; kayıt ve iz yazılmaz, istek aynen yeniden
    denenebilir. Panelin ayrıntıyı göstermesinin şartı da burada ölçülür:
    `ry-api.js` `hataMetni` ayrıntıyı yalnız `TURKCE_HARF` sınıfından bir
    harf taşıyorsa basar, yoksa 503'ün genel cümlesine düşer — Türkçe harfi
    olmayan bir metne geçilseydi bu test eskiden yeşil kalıyordu (çürütme
    turu)."""
    from google.api_core import exceptions as gex

    if durum == "cakisma":
        kurulan = _islem_kur(dolu, monkeypatch, deneme=5,
                             commit=gex.Aborted("contention"))
    else:
        kurulan = _islem_kur(dolu, monkeypatch,
                             begin=gex.ServiceUnavailable("begin"))
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r0",
                             json={"status": "resolved", "note": "x"})
    assert yanit.status_code == 503, yanit.text
    detay = yanit.json()["detail"]
    assert "yeniden dene" in detay and "transaction" not in detay.lower()
    assert re.search(_panel_turkce_harf_sinifi(), detay), (
        "panel bu ayrıntıyı göstermez (Türkçe harf yok): " + detay)
    if durum == "cakisma":
        assert kurulan[0].commit_denemesi == 5         # SDK yeniden denedi
    assert "reportReviews/r0" not in dolu.docs
    assert dolu.islem_commitleri == 0
    assert _izler(dolu) == []


@pytest.mark.parametrize("durum,kok", [("baslatilamadi", "PermissionDenied"),
                                       ("cakisma", "Aborted")])
def test_patch_503_logu_kok_nedeni_tasir(dolu, admin, monkeypatch, caplog,
                                         durum, kok):
    """Dıştaki ValueError yalnız SDK'nın sarmalayıcısı ("…cannot be rolled
    back" / "Failed to commit…"); asıl hata `__context__` ya da
    `__cause__`te (`admin._kok_neden`). Log eskiden yalnız sarmalayıcının
    repr'ini basıyordu, exc_info da yoktu: `PermissionDenied` gibi bir
    neden hiçbir yerde görünmüyordu (çürütme turu, gerçek SDK 2.32.0 ile).

    Bugünkü sınır da burada açık: kalıcı bir neden (`PermissionDenied`) de
    503 + "birazdan yeniden dene" alıyor — uç ayrım yapmıyor (bkz.
    `report_patch` yorumu); ayrım eklenirse bu 503 bilerek değişir."""
    from google.api_core import exceptions as gex

    if durum == "cakisma":
        _islem_kur(dolu, monkeypatch, deneme=2,
                   commit=gex.Aborted("contention"))
    else:
        _islem_kur(dolu, monkeypatch, begin=gex.PermissionDenied("izin yok"))
    with caplog.at_level(logging.WARNING, logger="api.admin"):
        with TestClient(app) as client:
            yanit = client.patch("/api/v1/admin/reports/r0",
                                 json={"status": "resolved"})
    assert yanit.status_code == 503, yanit.text
    satirlar = [k for k in caplog.records
                if k.getMessage().startswith("report.update işlemi")]
    assert len(satirlar) == 1, [k.getMessage() for k in caplog.records]
    assert f"kök neden: {kok}(" in satirlar[0].getMessage()
    assert satirlar[0].exc_info is not None


def test_dogrulama_hatasi_ayri_tur_ve_400(dolu, admin):
    """400 YALNIZ `SikayetDogrulamaHatasi`ndan gelir; tür düz `ValueError`a
    dönerse bir üstteki 503 yolu doğrulama hatalarını da yutar (ya da
    tersine, işlem hatası yine 400 olur)."""
    assert issubclass(admin_service.SikayetDogrulamaHatasi, ValueError)
    with pytest.raises(admin_service.SikayetDogrulamaHatasi):
        admin_service.reports_update("r0", resolution="other", admin_uid="a")
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r0",
                             json={"resolution": "other"})
    assert yanit.status_code == 400
    assert yanit.json()["detail"] == "Çözüm yalnız çözülmüş şikayete yazılır."


def test_gecersiz_hedef_ize_kullanici_olarak_yazilmaz(dolu, admin):
    """Geçersiz hedef kartta "geçersiz kayıt" olarak bağlantısız çiziliyor,
    ama iz eskiden onun kırpılmış dizgesini `targetUid`e yazıyordu; Genel
    ve Sistem her `targetUid`'i Kullanıcı 360 bağlantısına çeviriyor ve o
    bağlantı 404'tü (çürütme turunda ölçüldü). Şikayet `params.rid`de."""
    dolu.docs["reports/ralt"] = _sikayet(0, hedef="u2/blocked/u9")
    with TestClient(app) as client:
        assert client.patch("/api/v1/admin/reports/ralt",
                            json={"status": "resolved"}).status_code == 200
    iz = _izler(dolu)
    assert len(iz) == 1
    assert iz[0]["targetUid"] is None and iz[0]["params"]["rid"] == "ralt"


def test_araya_giren_not_ezilmez(dolu, admin, monkeypatch):
    """Öteki yöneticinin notu bu isteğin okumasından SONRA, yazımından ÖNCE
    düşer. Eskiden dizi bellekte `eski + [yeni]` diye kurulup `merge` ile
    yazılıyordu: merge diziyi bütünüyle ezdiği için araya giren not
    kayboluyordu. `ArrayUnion` sona ekler.

    Sınır: gerçek Firestore bu çakışmada işlemi yeniden dener, sahte
    denemez (tek iş parçacıklı). Bekçi yalnız notun diziyi EZMEDİĞİNİ
    ölçer — yeniden deneme olmasa da not kaybolmaz."""
    import _sahte_firestore as sf

    asil = sf.Dokuman.get
    araya_girdi = []

    def get(self, transaction=None):
        anlik = asil(self, transaction=transaction)
        if self.path == "reportReviews/r1" and transaction is not None \
                and not araya_girdi:
            araya_girdi.append(True)
            kayit = dict(dolu.docs["reportReviews/r1"])
            kayit["notes"] = list(kayit["notes"]) + [{"text": "öteki"}]
            dolu.docs["reportReviews/r1"] = kayit
        return anlik
    monkeypatch.setattr(sf.Dokuman, "get", get)
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/r1",
                             json={"note": "benim"})
    assert yanit.status_code == 200, yanit.text
    assert araya_girdi
    assert [n["text"] for n in dolu.docs["reportReviews/r1"]["notes"]] == [
        "n", "öteki", "benim"]


def test_not_tavani_400_ve_durum_yine_yazilir(dolu, admin):
    """Notlar tek dizide; belge 1 MiB'ı aşamaz. Tavanda not 400 alır (eski
    notlar silinmez), durum değişikliği ise not taşımadığı için geçer."""
    tavan = admin_service.SIKAYET_NOT_TAVANI
    assert tavan == 200
    dolu.docs["reportReviews/r0"] = {"status": "open", "notes": [
        {"text": f"n{i}"} for i in range(tavan - 1)]}
    with TestClient(app) as client:
        assert client.patch("/api/v1/admin/reports/r0",
                            json={"note": "son"}).status_code == 200
        assert len(dolu.docs["reportReviews/r0"]["notes"]) == tavan
        dolu.islem_commitleri = 0
        yanit = client.patch("/api/v1/admin/reports/r0",
                             json={"note": "fazla", "status": "resolved"})
        assert yanit.status_code == 400
        assert "sınırı" in yanit.json()["detail"]
        assert dolu.islem_commitleri == 0
        assert dolu.docs["reportReviews/r0"]["status"] == "open"
        assert client.patch("/api/v1/admin/reports/r0",
                            json={"status": "resolved"}).status_code == 200
    kayit = dolu.docs["reportReviews/r0"]
    assert len(kayit["notes"]) == tavan and kayit["status"] == "resolved"


def test_gecersiz_hedef_incelemeye_kopyalanmaz(dolu, admin):
    """Canlı kural `targetId`e boy sınırı koymuyor: kural öncesi bir
    şikayetin kimliği belgeyi dolduracak boyda olabilir ve incelemeye
    olduğu gibi kopyalansaydı inceleme belgesi 1 MiB'ı aşıp o şikayet hiç
    işaretlenemezdi. Geçersiz kimlik kopyalanmaz; geçerli olan kopyalanır
    (bir üstteki PATCH testi: `targetId == 'u2'`)."""
    uzun = "x/" + "y" * 5000
    dolu.docs["reports/ruzun"] = _sikayet(0, hedef=uzun)
    with TestClient(app) as client:
        yanit = client.patch("/api/v1/admin/reports/ruzun",
                             json={"status": "resolved"})
    assert yanit.status_code == 200, yanit.text
    inc = dolu.docs["reportReviews/ruzun"]
    assert inc["status"] == "resolved"
    assert inc["targetId"] is None
    assert "y" * 200 not in repr(inc)
    assert dolu.docs["reports/ruzun"]["targetId"] == uzun     # kanıt durur


def test_dizin_yoklamasi_sikayet_sorgusunu_tasir(dolu, monkeypatch):
    """Şikayet listesinin bileşik dizin istemediği (aralık + sıralama aynı
    alanda) canlıda ölçülmedi; Sistem → Veritabanı dizinleri satırı ölçer. Yoklama listenin KENDİ sorgusunu
    koşmalı (`sikayet_sorgusu` + createdAt DESC): ayrı yazılmış bir kopya
    liste değişince ayrışır ve yanlış sorguyu "hazır" gösterirdi."""
    cagri = []
    asil = stats_service.sikayet_sorgusu

    def izli(client):
        cagri.append(client)
        return asil(client)
    monkeypatch.setattr(stats_service, "sikayet_sorgusu", izli)
    yoklamalar = {y["name"]: y for y in admin_service._index_probes(dolu)}
    sikayet = [ad for ad in yoklamalar if ad.startswith("reports(")]
    assert sikayet == ["reports(createdAt >= taban, createdAt DESC)"]
    assert yoklamalar[sikayet[0]]["ok"] is True
    assert cagri == [dolu]


# ---------------------------------------------------------------------------
# Kural bekçisi: reports create
# ---------------------------------------------------------------------------

_RAPOR_ALANLARI = {"reporterId", "targetType", "targetId", "reason",
                   "createdAt"}


def _yorumsuz_kurallar() -> str:
    """İki yorum türü TEK geçişte (test_engelleme ile aynı gerekçe): kuralı
    ANLATAN ya da yoruma alınmış koruma bekçiyi geçirmesin."""
    metin = (_KOK / "infra" / "firestore.rules").read_text(encoding="utf-8")
    metin = re.sub(r"//[^\n]*|/\*.*?\*/", " ", metin, flags=re.S)
    return " ".join(metin.split())


def _koleksiyon_blogu(kurallar: str, ad: str) -> dict:
    """Belgeler düzeyindeki `ad` koleksiyonuna (ve alt yollarına) uyan TEK
    blok — joker adı ne olursa olsun (`_kural_okuyucu.dokunan_bloklar`).
    Firestore'da aynı belgeye uyan bloklar VEYA'lanır: `match
    /reports/{belge}` ya da `match /reports/{r=**}` gibi ikinci bir blok,
    belgeler düzeyinde `match /{document=**}` ya da `/{path=**}/<ad>/{r}`
    koleksiyon grubu eşleşmesi, `/databases/...` düzeyinde ikinci bir
    eşleşme — hepsi bu kilidi açar ve hepsi burada sayılır. Yalnız yolu
    birebir `/reports/{reportId}` olanı okuyan eski bekçi başka joker adlı
    ikinci blokta (iki koleksiyonda da) ve `{r=**}`te yeşil kalmıştı
    (çürütme turu). Tek blok da beklenen biçimde olmalı: tekli joker, alt
    yol yok."""
    blok = kural_okuyucu.koleksiyonun_tek_blogu(kurallar, [ad])
    assert re.fullmatch(rf"/databases/\{{database\}}/documents/{ad}/"
                        r"\{[A-Za-z_][A-Za-z0-9_]*\}", blok["tam_yol"]), (
        f"{ad} bloğunun yolu beklenen biçimde değil: {blok['tam_yol']}")
    return blok


def _rapor_create_ifadesi(kurallar: str) -> str:
    """reports bloğundaki TEK create izninin koşulu (bkz. blok bekçisi)."""
    izinler = kural_okuyucu.izinler(_koleksiyon_blogu(kurallar, "reports")["govde"])
    yazanlar = [(k, c) for k, c in izinler if k & {"create", "write"}]
    assert len(yazanlar) == 1, f"reports'ta {len(yazanlar)} create izni var"
    return yazanlar[0][1]


def _has_only_kumesi(ifade: str) -> set[str]:
    blok = re.search(r"request\.resource\.data\.keys\(\)\.hasOnly\(\[(.*?)\]\)",
                     ifade)
    assert blok, "reports create kuralında keys().hasOnly([...]) yok"
    return set(re.findall(r"[\"']([^\"']+)[\"']", blok.group(1)))


def _dart_rapor_alanlari(dart: str) -> tuple[set[str], str]:
    """`submitReport`un `reports` koleksiyonuna yazdığı haritanın anahtar
    kümesi ve haritanın kendisi."""
    govde = dart[dart.index("Future<void> submitReport("):]
    harita = re.search(r"collection\('reports'\)\.add\(\{(.*?)\}\);", govde,
                       re.S)
    assert harita, "submitReport içinde reports.add({...}) bulunamadı"
    return set(re.findall(r"'([A-Za-z]+)'\s*:", harita.group(1))), harita.group(1)


def test_rapor_create_kurali_bes_alan_sunucu_zamani_ve_hedef_kimligi():
    """Değiştirilmiş istemci (a) createdAt'a bayt/dizge yazıp listeyi
    500'e, imleci 400'e düşürebiliyordu, (b) '/' taşıyan targetId ile
    başka bir yola çözülen ya da toplu okumayı düşüren kimlik yazabiliyordu,
    (c) ek alanlar (`status`...) taşıyabiliyordu. Kural tam bir VE zinciri
    olmalı: tek bir `||` bütün korumayı atlatır."""
    ifade = _rapor_create_ifadesi(_yorumsuz_kurallar())
    assert "||" not in ifade
    assert _has_only_kumesi(ifade) == _RAPOR_ALANLARI
    assert "request.resource.data.createdAt == request.time" in ifade
    assert "request.resource.data.targetId.matches('[^/]+')" in ifade
    assert "request.resource.data.targetId.size() <= 128" in ifade
    assert "request.resource.data.reporterId == request.auth.uid" in ifade


def test_uygulamanin_yazdigi_alanlar_kuralla_birebir():
    """`hasOnly` kümesi uygulamanın yazdığı kümeyle AYNI olmalı: mobil yeni
    bir alan eklerse kural o yazımı reddeder ve yayın paketinde "Şikayet
    et" sessizce "gönderilemedi"ye döner (derleme ve testler yeşil kalır).
    createdAt `== request.time` ancak sunucu zamanıyla tutar."""
    dart = (_KOK / "apps" / "mobile" / "lib" / "core"
            / "safety.dart").read_text(encoding="utf-8")
    alanlar, harita = _dart_rapor_alanlari(dart)
    assert alanlar == _RAPOR_ALANLARI
    assert re.search(r"'createdAt'\s*:\s*FieldValue\.serverTimestamp\(\)",
                     harita)
    assert _has_only_kumesi(_rapor_create_ifadesi(_yorumsuz_kurallar())) == alanlar


def test_rapor_blogunda_tek_yazma_izni_ve_geri_kalan_kapali():
    """Firestore'da aynı belgeye uyan izinler VEYA'lanır: bloğa eklenen
    ikinci bir `allow create` / `allow write` tek bir `||` ile aynı işi
    görür — beş alan kilidini, `createdAt == request.time` şartını ve '/'
    yasağını birlikte atlatır. Yalnız ilk `allow create`ı okuyan eski
    bekçi bunu görmüyordu (çürütme turu: iki mutasyon yeşil kaldı). Blok
    TAM olarak iki ifadeden oluşmalı: yalnız `create` taşıyan VE zinciri
    ve okuma/güncelleme/silme kapalı — oraya eklenen her izin de (ayrı bir
    `allow get` gibi) kırmızı, çünkü şikayet edenin kimliği başkasına
    açılırdı."""
    izinler = kural_okuyucu.izinler(
        _koleksiyon_blogu(_yorumsuz_kurallar(), "reports")["govde"])
    yazanlar = [k for k, _ in izinler if k & {"create", "write"}]
    assert yazanlar == [frozenset({"create"})]
    assert [(k, c) for k, c in izinler if "create" not in k] == [
        (frozenset({"read", "update", "delete"}), "false")]


@pytest.mark.parametrize("ad", ["reports", "reportReviews"])
def test_koleksiyona_tek_blok_uyar(ad):
    """İki koleksiyonun her birine uyan TAM bir blok var (`_koleksiyon_blogu`
    neyin sayıldığını yazıyor). Blok içeriğini öbür kural testleri tutuyor;
    bu test sayımı adıyla görünür kılar — ikinci bir blok eklendiğinde
    düşenler arasında yalnız create kuralı testleri değil, adı sayımı
    söyleyen bir test de olsun."""
    _koleksiyon_blogu(_yorumsuz_kurallar(), ad)


def test_inceleme_blogu_istemciye_kapali():
    """Moderasyon durumu `reportReviews`te; istemci onu okuyabilir ya da
    yazabilirse kaydı kendisi "çözülmüş" gösterir — `reports`un kanıt
    kalmasının bütün anlamı bu bloğa dayanıyor. Koleksiyona uyan tek blok
    (`_koleksiyon_blogu`: başka joker adıyla ikinci blok, `{r=**}`, genel
    ya da koleksiyon grubu eşleşmesi de sayılır) TAM olarak `allow read,
    write: if false` taşımalı."""
    blok = _koleksiyon_blogu(_yorumsuz_kurallar(), "reportReviews")
    assert kural_okuyucu.izinler(blok["govde"]) == [
        (frozenset({"read", "write"}), "false")]


# ---------------------------------------------------------------------------
# Dikkat zili: iOS eşiği ayrı kalem (PANEL-5)
# ---------------------------------------------------------------------------

def _sozluk_etiketi(anahtar: str) -> str | None:
    sozluk = (_KOK / "web" / "rytho-admin" / "sozluk.js").read_text(encoding="utf-8")
    eslesme = re.search(rf"\b{anahtar}: \{{ etiket: '([^']+)'", sozluk)
    return eslesme.group(1) if eslesme else None


def _esikler(android: int, ios: int):
    from core import app_gate

    def current_min_build(platform=None):
        return ios if app_gate.platform_anahtari(platform) == app_gate.PLATFORM_IOS else android
    return current_min_build


def test_zil_ios_esigi_ayri_kalem(depo, monkeypatch):
    from core import app_gate

    cagrilar = []

    def count_below(esik, platform=None):
        cagrilar.append((esik, app_gate.platform_anahtari(platform)))
        return 3 if app_gate.platform_anahtari(platform) == app_gate.PLATFORM_IOS else 7
    monkeypatch.setattr(app_gate, "current_min_build", _esikler(54, 55))
    monkeypatch.setattr(app_gate, "count_below", count_below)
    kalemler = {k["tur"]: k for k in admin_service.attention()}
    assert kalemler["belowMin"]["sayi"] == 7
    ios = kalemler["belowMinIos"]
    assert (ios["sayi"], ios["rota"], ios["seviye"]) == (3, "#/sistem", "bilgi")
    assert (55, app_gate.PLATFORM_IOS) in cagrilar
    assert (54, app_gate.PLATFORM_VARSAYILAN) in cagrilar


def test_zil_ios_esigi_kapaliyken_ios_sayilmaz(depo, monkeypatch):
    from core import app_gate

    cagrilar = []
    monkeypatch.setattr(app_gate, "current_min_build", _esikler(54, 0))
    monkeypatch.setattr(app_gate, "count_below",
                        lambda esik, platform=None: cagrilar.append(platform) or 5)
    turler = {k["tur"] for k in admin_service.attention()}
    assert "belowMinIos" not in turler and "belowMinIosUnmeasured" not in turler
    assert cagrilar == [None]                  # yalnız varsayılan sayıldı


def test_zil_ios_sayimi_olculemeyince_sifir_degil(depo, monkeypatch):
    from core import app_gate

    monkeypatch.setattr(app_gate, "current_min_build", _esikler(0, 55))
    monkeypatch.setattr(app_gate, "count_below",
                        lambda esik, platform=None: None)
    kalemler = {k["tur"]: k for k in admin_service.attention()}
    assert "belowMinIos" not in kalemler
    kalem = kalemler["belowMinIosUnmeasured"]
    assert kalem["olculemedi"] is True and kalem["sayi"] > 0
    assert kalem["seviye"] == "uyari"
    assert "1 kullanıcı sayısı değil" in kalem["detail"]


def test_zil_ios_dizini_yokken_iki_esik_kalemi_olculemedi(depo, monkeypatch):
    """GERÇEK davranış (gerçek `app_gate`, sahte Firestore): iOS süzgecinin
    bileşik dizini yokken Firestore `FailedPrecondition` verir,
    `count_below` onu yutup None döner — istisna `attention()`a hiç
    ulaşmaz. Varsayılan sayı toplamdan iOS'u ÇIKARARAK bulunduğu için o da
    None olur: iki kalem birlikte "ölçülemedi"dir, Android kalemi iOS
    dizininden bağımsız DEĞİL. (Eski yorum "iOS düşerse Android kalır"
    diyordu; bu durumda kalmıyor.)"""
    from google.api_core import exceptions as gex

    import _sahte_firestore as sf
    from core import app_gate

    depo.docs.update({
        "config/app": {"minBuild": 54, "minBuildIos": 55},
        "users/a1": {"appBuild": 50, "platform": "android"},
        "users/i1": {"appBuild": 50, "platform": "iOS"},
    })
    asil = sf.Sorgu.where

    def where(self, *args, filter=None):
        if filter is not None and (filter.field_path, filter.op_string) == (
                "platform", "in"):
            raise gex.FailedPrecondition("The query requires an index.")
        return asil(self, *args, filter=filter)
    monkeypatch.setattr(sf.Sorgu, "where", where)
    app_gate.reset_memo()
    try:
        assert app_gate.count_below(54) is None
        assert app_gate.count_below(55, app_gate.PLATFORM_IOS) is None
        turler = {k["tur"] for k in admin_service.attention()}
    finally:
        app_gate.reset_memo()
    assert {"belowMinUnmeasured", "belowMinIosUnmeasured"} <= turler
    assert not turler & {"belowMin", "belowMinIos"}


def test_zil_ios_kalemi_firlatsa_android_kalemi_kalir(depo, monkeypatch):
    """SÖZLEŞME DIŞI durum, taklitle: bugün `count_below` fırlatmaz (bir
    üstteki test gerçek davranışı ölçer). Bu bekçi yalnız `attention()`ın
    "her kalem kendi try'ında" kuralını iOS kalemi için tutar: sayım bir
    gün fırlatır hâle gelirse zil Android kalemini onunla birlikte
    kaybetmesin."""
    from core import app_gate

    def count_below(esik, platform=None):
        if app_gate.platform_anahtari(platform) == app_gate.PLATFORM_IOS:
            raise RuntimeError("iOS sayımı fırlattı")
        return 4
    monkeypatch.setattr(app_gate, "current_min_build", _esikler(54, 55))
    monkeypatch.setattr(app_gate, "count_below", count_below)
    kalemler = {k["tur"]: k for k in admin_service.attention()}
    assert kalemler["belowMin"]["sayi"] == 4
    assert "belowMinIos" not in kalemler


def test_zil_esik_sayimlari_platformu_ayirir(depo):
    """Uçtan uca (gerçek `app_gate`, sahte Firestore): varsayılan sayım iOS
    kullanıcısını DIŞLAR, platformsuz profili İÇERİR — `belowMin`
    "Android ve platform bildirmeyenler"dir; iOS'taki eşik altı ayrı
    kalemde."""
    from core import app_gate

    depo.docs.update({
        "config/app": {"minBuild": 54, "minBuildIos": 55},
        "users/a1": {"appBuild": 50, "platform": "android"},
        "users/a2": {"appBuild": 50},                       # platformsuz
        "users/a3": {"appBuild": 60, "platform": "android"},
        # 54 Android eşiğinde değil ama iOS eşiğinin (55) altında: iOS
        # sayımı platformsuz yapılsaydı bu kullanıcı oraya sızardı.
        "users/a4": {"appBuild": 54, "platform": "android"},
        "users/i1": {"appBuild": 50, "platform": "iOS"},
        "users/i2": {"appBuild": 54, "platform": "iOS"},
        "users/i3": {"appBuild": 60, "platform": "iOS"},
    })
    app_gate.reset_memo()
    try:
        kalemler = {k["tur"]: k for k in admin_service.attention()}
    finally:
        app_gate.reset_memo()
    assert kalemler["belowMin"]["sayi"] == 2                # a1 + a2
    assert kalemler["belowMinIos"]["sayi"] == 2             # i1 + i2


@pytest.mark.parametrize("tur,android,ios,sayim", [
    ("belowMin", 54, 0, 7),
    ("belowMinIos", 0, 55, 3),
    ("belowMinIosUnmeasured", 0, 55, None),
])
def test_zil_esik_etiketleri_sozlukle_ayni(depo, monkeypatch, tur, android,
                                          ios, sayim):
    """Canlı panelin sözlüğünde iOS anahtarları yok: o panel sunucunun
    `label`/`detail`'ını basar. `label` yeni paneldeki sözlük etiketiyle
    AYNI olmalı — iki kopya ayrışırsa eski ve yeni panel aynı kalemi iki
    adla gösterir. `belowMin` etiketi de "Android"e daraldı: sayım iOS'u
    dışlıyor (bir üstteki test)."""
    from core import app_gate

    monkeypatch.setattr(app_gate, "current_min_build", _esikler(android, ios))
    monkeypatch.setattr(app_gate, "count_below",
                        lambda esik, platform=None: sayim)
    kalem = {k["tur"]: k for k in admin_service.attention()}[tur]
    etiket = _sozluk_etiketi(tur)
    assert etiket, f"sözlükte {tur} etiketi yok"
    assert kalem["label"] == etiket
