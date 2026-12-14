"""Webhook'un token paketi dallanması (Revize R1).

En kritik değişmez: **paket iadesi aboneliğe dokunamaz.** REFUND,
`_DEACTIVATING_EVENTS` kümesinde; ürün ayrımı olmasaydı 1,99$'lık paket
iadesi kullanıcının AYRI ödediği aboneliğini kapatırdı. Bu dosyadaki
testler o ayrımı ve NON_RENEWING_PURCHASE yolunu tutuyor.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from core import config, wallet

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


@pytest.fixture()
def sahte(monkeypatch):
    """Webhook sırrı + cüzdan çağrılarının kaydı + abonelik yazım kaydı."""
    monkeypatch.setattr(config, "REVENUECAT_WEBHOOK_SECRET", "anahtar")

    kayit = {"credit": [], "refund": [], "subscription_set": [],
             "audit": [], "mevcut_urun": None,
             # AD5: merge yazımları (private/revenueTotals) ayrı kovada —
             # abonelik kaydı her zaman düz `set(record)` ile yazılır.
             "merge": [],
             # U16: iade geri alma çağrıları ve sahte cüzdanın döneceği sonuç.
             "reversal": [], "reversal_islem": [],
             "reversal_sonuc": {"yeni": True, "eslesti": True,
                                "yuklenen": 50},
             "refund_islem": []}

    monkeypatch.setattr(
        "api.billing.wallet.credit_pack",
        lambda uid, pid, eid: kayit["credit"].append((uid, pid, eid)) or True)

    def _iade(uid, pid, eid, *, transaction_id=None):
        kayit["refund"].append((uid, pid, eid))
        kayit["refund_islem"].append(transaction_id)
        return True

    def _geri_alma(uid, pid, eid, *, transaction_id=None):
        kayit["reversal"].append((uid, pid, eid))
        kayit["reversal_islem"].append(transaction_id)
        return dict(kayit["reversal_sonuc"])

    monkeypatch.setattr("api.billing.wallet.debit_refund", _iade)
    monkeypatch.setattr("api.billing.wallet.reverse_refund", _geri_alma)
    monkeypatch.setattr(
        "api.billing.wallet.reset_allowance",
        # `olay` ZORUNLU (cagiranin sozlesmesi): billing onu gecmeyi
        # unutursa sahte de TypeError verir, yani bu dosya da kizarir.
        lambda uid, exp, *, olay, **k: None)
    monkeypatch.setattr(
        "api.billing.wallet.transfer_wallet", lambda c, s, t: None)

    class SahteKoleksiyon:
        def __init__(self, ad):
            self.ad = ad

        def document(self, _=None):
            return self

        def collection(self, _):
            return self

        def get(self):
            urun = kayit.get("mevcut_urun")

            class _Anlik:
                exists = urun is not None

                def to_dict(self):
                    return {"productId": urun}
            return _Anlik()

        def set(self, data, merge=False):
            # Koleksiyona göre ayrık kayıt: gelir defteri yazımları
            # abonelik yazımlarıyla karışmasın (fixture'a get() gelince
            # attribution okuması artık düşmüyor ve revenue yazımı
            # gerçekten buraya ulaşıyor).
            if self.ad == "adminAudit":
                kayit["audit"].append(data)
            elif self.ad == "revenueEvents":
                kayit.setdefault("revenue", []).append(data)
            elif merge:
                kayit["merge"].append(data)
            else:
                kayit["subscription_set"].append(data)

    class SahteClient:
        def collection(self, ad):
            return SahteKoleksiyon(ad)

    monkeypatch.setattr("api.billing.firestore_client.get_client",
                        lambda: SahteClient())
    return kayit


def _gonder(client, event):
    return client.post("/api/v1/billing/revenuecat", json={"event": event},
                       headers={"Authorization": "anahtar"})


@uygulama_gerekir
def test_paket_satisi_cuzdana_yuklenir(sahte):
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "NON_RENEWING_PURCHASE", "app_user_id": "u",
            "product_id": "rytho_tokens_small", "id": "evt-1"})

    assert yanit.status_code == 200
    assert sahte["credit"] == [("u", "rytho_tokens_small", "evt-1")]
    # Paket olayı abonelik dokümanına YAZMAZ.
    assert sahte["subscription_set"] == []


@uygulama_gerekir
def test_paket_iadesi_aboneligi_kapatamaz(sahte):
    """REFUND _DEACTIVATING_EVENTS içinde; ürün ayrımı olmasaydı bu istek
    `active: False` yazardı."""
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "REFUND", "app_user_id": "u",
            "product_id": "rytho_tokens_large", "id": "evt-2"})

    assert yanit.status_code == 200
    assert sahte["refund"] == [("u", "rytho_tokens_large", "evt-2")]
    assert sahte["subscription_set"] == []  # abonelik dokunulmadı


@uygulama_gerekir
def test_abonelik_iadesi_hala_kapatir(sahte):
    """Ayrım yalnızca paket ürünlerine: abonelik iadesi eski davranışını
    korur — erişim kesilir."""
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "REFUND", "app_user_id": "u",
            "product_id": "rytho_plus_monthly", "id": "evt-3"})

    assert yanit.status_code == 200
    assert sahte["refund"] == []
    assert len(sahte["subscription_set"]) == 1
    assert sahte["subscription_set"][0]["active"] is False


@uygulama_gerekir
def test_kimliksiz_paket_olayi_atlanir(sahte):
    """event.id yoksa idempotency kurulamaz; kredi yazılmaz, 200 dönülür
    (kimlik yükün kalıcı özelliği — yeniden denemede de gelmez)."""
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "NON_RENEWING_PURCHASE", "app_user_id": "u",
            "product_id": "rytho_tokens_small"})

    assert yanit.status_code == 200
    assert sahte["credit"] == []


@uygulama_gerekir
def test_pakette_bilinmeyen_olay_yutulur(sahte):
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "TEST_EVENT", "app_user_id": "u",
            "product_id": "rytho_tokens_small", "id": "evt-4"})

    assert yanit.status_code == 200
    assert sahte["credit"] == []
    assert sahte["refund"] == []


@uygulama_gerekir
def test_bilinmeyen_paket_kimligi_iz_birakir(sahte):
    """KT2/K-4: Play'de ürün kimliği bir harf sapsa "para alındı, jeton
    yok" olur — eskiden yalnız INFO loguna düşüp kayboluyordu. Artık
    adminAudit'e system kaydı düşer, kredi yazılmaz, abonelik dokunulmaz."""
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "NON_RENEWING_PURCHASE", "app_user_id": "u",
            "product_id": "rytho_tokens_100", "id": "evt-yanlis"})

    assert yanit.status_code == 200
    assert yanit.json()["status"] == "ignored"
    assert sahte["credit"] == []
    assert sahte["subscription_set"] == []
    assert len(sahte["audit"]) == 1
    assert sahte["audit"][0]["action"] == "billing.unknown_pack"
    assert sahte["audit"][0]["params"]["productId"] == "rytho_tokens_100"


@uygulama_gerekir
def test_yanlis_kimlikli_iade_abonelige_dokunmaz(sahte):
    """KT2/K-4 ikizi: kayıtlı abonelik ürünüyle EŞLEŞMEYEN bir REFUND
    aboneliği söndüremez (paket listesi dışı yanlış kimlik senaryosu)."""
    sahte["mevcut_urun"] = "rytho_plus_monthly"
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "REFUND", "app_user_id": "u",
            "product_id": "rytho_tokens_100", "id": "evt-yanlis-iade"})

    assert yanit.status_code == 200
    assert yanit.json()["status"] == "ignored"
    assert sahte["subscription_set"] == []


@uygulama_gerekir
def test_eslesen_abonelik_iadesi_kapatir(sahte):
    """Emniyet daraltması gerçek iadeyi engellemez: ürün kayıtla
    eşleşiyorsa erişim eskisi gibi kesilir."""
    sahte["mevcut_urun"] = "rytho_plus_monthly"
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "REFUND", "app_user_id": "u",
            "product_id": "rytho_plus_monthly", "id": "evt-gercek-iade"})

    assert yanit.status_code == 200
    assert len(sahte["subscription_set"]) == 1
    assert sahte["subscription_set"][0]["active"] is False


def test_paket_listesi_sunucu_gercegi():
    """İstemciden gelen hiçbir sayıya güvenilmez; adetler burada."""
    assert set(wallet.TOKEN_PACKS) == {
        "rytho_tokens_small", "rytho_tokens_medium", "rytho_tokens_large"}
    assert all(v > 0 for v in wallet.TOKEN_PACKS.values())


@uygulama_gerekir
def test_expiration_olmayan_aktivasyonda_hak_yine_verilir(monkeypatch, sahte):
    """K2: webhook `expiration_at_ms` tasimasa da aylik hak yazilir.

    Eski davranis: expires None -> reset_allowance hic yazmiyordu ve ilk
    alimda bakiye 0 gorunuyordu.

    Bir tur boyunca cozum "simdi + 35 gun" UYDURMAKTI ve gerekcesi "bir
    sonraki RENEWAL gercek tarihi yazar" diye yaziliydi. Gerekce TERSINI
    uretiyordu: uydurulan isaret gercek donem sonundan ILERIDE kaldigi icin
    bir sonraki yenilemenin tarihi ondan GERIDE kaliyor, idempotency kapisi
    dusmuyor ve kullanici o donemin hakkini HIC ALMIYOR.
    Artik None oldugu gibi geciliyor; hakki `reset_allowance` isareti
    TASIMADAN veriyor (bkz. test_K2_son_kullanma_YOKSA_isaret_UYDURULMAZ)."""
    cagrilar = []
    monkeypatch.setattr(
        "api.billing.wallet.reset_allowance",
        lambda uid, exp, *, olay, **k: cagrilar.append((uid, exp, olay)))

    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "INITIAL_PURCHASE", "app_user_id": "u-k2",
            "product_id": "rytho_plus_monthly", "id": "evt-k2"})
        # expiration_at_ms YOK.

    assert yanit.status_code == 200
    assert len(cagrilar) == 1
    uid, exp, olay = cagrilar[0]
    assert uid == "u-k2"
    assert olay == "INITIAL_PURCHASE"
    # Tarih UYDURULMAZ: None oldugu gibi gecer. Hakkin gercekten verildigi
    # cuzdan katmaninda olculuyor (test_wallet.py), cunku burada
    # reset_allowance yamali.
    assert exp is None, "son kullanma uyduruldu: sonraki yenileme yutulur"


# ---------------------------------------------------------------------------
# U16 — iade RevenueCat'ten `CANCELLATION` olarak gelir, `REFUND` olarak DEĞİL
#
# Yükler RevenueCat'in belgesindeki örnek olaylara yakın kuruldu
# (docs/integrations/webhooks/sample-events, "Refund"): `type`
# CANCELLATION, `cancel_reason` CUSTOMER_SUPPORT, fiyat NEGATİF,
# `transaction_id` dolu. Belgenin olay listesinde `REFUND` diye bir tür yok.
# ---------------------------------------------------------------------------

def _paket_iadesi(**ek):
    return {"type": "CANCELLATION", "cancel_reason": "CUSTOMER_SUPPORT",
            "app_user_id": "u", "product_id": "rytho_tokens_medium",
            "id": "evt-iade-1", "store": "APP_STORE",
            "transaction_id": "2000000123456789", "period_type": "NORMAL",
            "price": -2.99, "price_in_purchased_currency": -139.99,
            "currency": "TRY", "expiration_at_ms": None, **ek}


@uygulama_gerekir
@pytest.mark.parametrize("magaza,islem,sebep", [
    ("APP_STORE", "2000000123456789", "CUSTOMER_SUPPORT"),
    # Android: Play iadesi de aynı yoldan ve aynı şekille geliyor.
    ("PLAY_STORE", "GPA.3312-4567-8901-23456", "CUSTOMER_SUPPORT"),
    # Belgeye göre UNKNOWN = "Apple sebep bildirmedi". Yenilenmeyen
    # satın almada kapatılacak yenileme yok; iptal = satın alma geri döndü.
    ("APP_STORE", "2000000123456790", "UNKNOWN"),
])
def test_U16_paket_iadesi_CANCELLATION_ile_krediyi_duser(sahte, magaza,
                                                       islem, sebep):
    """Eskiden bu olay "Paket ürününde beklenmeyen olay" diye atılıyordu:
    kullanıcı parasını geri alıp krediyi tutuyordu (bedava kredi yolu)."""
    with TestClient(app) as client:
        yanit = _gonder(client, _paket_iadesi(
            store=magaza, transaction_id=islem, cancel_reason=sebep))

    assert yanit.status_code == 200
    assert yanit.json()["status"] == "ok"
    assert sahte["refund"] == [("u", "rytho_tokens_medium", "evt-iade-1")]
    # İşlem kimliği cüzdana geçer: geri alma (REFUND_REVERSED) iadeyi
    # yalnız bununla bulabilir.
    assert sahte["refund_islem"] == [islem]
    # Paket iadesi aboneliğe DOKUNMAZ (Revize R1 değişmezi).
    assert sahte["subscription_set"] == []
    # Gelir defterine PARASAL iade olarak, panelin tanıdığı adla.
    assert len(sahte["revenue"]) == 1
    defter = sahte["revenue"][0]
    assert defter["eventType"] == "REFUND"
    assert defter["monetary"] is True
    assert defter["price"] == -2.99
    assert defter["cancelReason"] == sebep


@uygulama_gerekir
def test_U16_ayni_paket_iadesinin_tekrari_ayni_olay_kimligini_tasir(sahte):
    """Belgeye göre yeniden denemeler AYNI `id`yi taşır; cüzdanın defteri
    (`refund-{id}`) çift düşümü bu kimlikle engeller (test_wallet'ta
    ölçülüyor). Webhook kimliği değiştirirse o kapı işe yaramaz."""
    with TestClient(app) as client:
        _gonder(client, _paket_iadesi())
        _gonder(client, _paket_iadesi())

    assert sahte["refund"] == [("u", "rytho_tokens_medium", "evt-iade-1")] * 2


@uygulama_gerekir
def test_U16_REFUND_takma_adi_hala_iade(sahte):
    with TestClient(app) as client:
        _gonder(client, _paket_iadesi(type="REFUND", cancel_reason=None))

    assert sahte["refund"] == [("u", "rytho_tokens_medium", "evt-iade-1")]
    assert sahte["revenue"][0]["eventType"] == "REFUND"


def _geri_alma_olayi(**ek):
    return {"type": "REFUND_REVERSED", "app_user_id": "u",
            "product_id": "rytho_tokens_medium", "id": "evt-geri-1",
            "store": "APP_STORE", "transaction_id": "2000000123456789",
            "period_type": "NORMAL", "price": 2.99,
            "price_in_purchased_currency": 139.99, "currency": "TRY", **ek}


@uygulama_gerekir
def test_U16_REFUND_REVERSED_krediyi_geri_yukler(sahte):
    """Eskiden bu olay da "beklenmeyen olay" diye atılıyordu."""
    with TestClient(app) as client:
        yanit = _gonder(client, _geri_alma_olayi())

    assert yanit.status_code == 200
    assert yanit.json()["status"] == "ok"
    assert sahte["reversal"] == [("u", "rytho_tokens_medium", "evt-geri-1")]
    assert sahte["reversal_islem"] == ["2000000123456789"]
    assert sahte["refund"] == []
    assert sahte["subscription_set"] == []
    # Gelir: parasal, kendi adıyla (REFUND değil — satış tarafına girer).
    assert sahte["revenue"][0]["eventType"] == "REFUND_REVERSED"
    assert sahte["revenue"][0]["monetary"] is True
    # Eşleşen geri almada denetim izi YOK: elle yapılacak bir şey kalmadı.
    assert sahte["audit"] == []


@uygulama_gerekir
@pytest.mark.parametrize("durum,ad,dusulen", [
    # Aranamadı: iadenin düşülüp düşülmediği ölçülemedi.
    (wallet.GERI_ALMA_ISLEM_KIMLIGI_YOK,
     "billing.refund_reversal_untraceable", None),
    # Ölçülen: bu işlem kimliğini taşıyan `refund-*` kaydı yok. Kredi
    # kullanıcıda olabilir ya da iade başka kimlikle düşülüp kullanıcı
    # kredisiz kalmış olabilir — ad "düşülmedi" demez.
    (wallet.GERI_ALMA_DUSULMUS_IADE_YOK,
     "billing.refund_reversal_no_debit_for_txn", None),
    # Bu kimliğin iadesi başka bir geri almayla ZATEN yüklendi: elle kredi
    # çift kredi — kendi adı var, "elle kredi gerekebilir" hâllerine
    # karışmaz.
    (wallet.GERI_ALMA_ZATEN_GERI_ALINDI,
     "billing.refund_reversal_already_reversed", 100),
    # İade bu kimlikle düşülmüş ama bağlanamadı; elle iş aynı yönde (kredi
    # gerekebilir) — iki alt sebep tek ad, sebep `durum` parametresinde.
    (wallet.GERI_ALMA_URUN_FARKLI, "billing.refund_reversal_unlinked", 30),
    (wallet.GERI_ALMA_BAGLANTI_YOK, "billing.refund_reversal_unlinked", 0),
    # `refund-*` araması düştü: bu kimlikle düşüm olup olmadığı ölçülemedi.
    (wallet.GERI_ALMA_OLCULEMEDI,
     "billing.refund_reversal_lookup_failed", None),
])
def test_U16_eslesmeyen_REFUND_REVERSED_durumuna_gore_iz_birakir(
        sahte, durum, ad, dusulen):
    """Kredi yüklenmediyse bu sessiz kalmamalı — ama elle yapılacak iş
    duruma göre ZIT: `zaten_geri_alindi`de elle kredi çift kredi,
    `dusulmus_iade_yok`ta belki tek doğru cevap. Eskiden hepsi tek
    `unmatched` adıyla yazılıyordu."""
    sahte["reversal_sonuc"] = {"yeni": True, "eslesti": False, "yuklenen": 0,
                               "durum": durum, "iadeDusulen": dusulen}
    with TestClient(app) as client:
        yanit = _gonder(client, _geri_alma_olayi())

    assert yanit.status_code == 200
    assert len(sahte["audit"]) == 1
    iz = sahte["audit"][0]
    assert iz["action"] == ad
    assert iz["targetUid"] == "u"
    assert iz["params"]["transactionId"] == "2000000123456789"
    assert iz["params"]["eventId"] == "evt-geri-1"
    assert iz["params"]["durum"] == durum
    assert iz["params"]["iadeDusulen"] == dusulen
    # Kredi eşleşmese de mağaza parayı yeniden aldı: gelir her durumda yazılır.
    assert [k["eventType"] for k in sahte["revenue"]] == ["REFUND_REVERSED"]


def test_U16_eslesmeme_iz_adlari_birbirinden_AYRI():
    """Elle işi farklı iki durum aynı adla yazılırsa panel hangisi olduğunu
    söyleyemez. En pahalı karışma: `zaten_geri_alindi`de elle kredi ÇİFT
    kredi, `baglanti_yok`/`urun_farkli`da elle kredi gerekebilir — bir tur
    boyunca üçü tek `unlinked` adını taşıdı."""
    from api import billing
    adlar = billing._GERI_ALMA_IZI
    zaten = adlar[wallet.GERI_ALMA_ZATEN_GERI_ALINDI]
    assert adlar[wallet.GERI_ALMA_BAGLANTI_YOK] != zaten
    assert adlar[wallet.GERI_ALMA_URUN_FARKLI] != zaten
    assert len({adlar[wallet.GERI_ALMA_ISLEM_KIMLIGI_YOK],
                adlar[wallet.GERI_ALMA_DUSULMUS_IADE_YOK],
                zaten,
                adlar[wallet.GERI_ALMA_BAGLANTI_YOK],
                adlar[wallet.GERI_ALMA_OLCULEMEDI]}) == 5
    # Eşleşen durum hiçbir iz adına çevrilmez.
    assert wallet.GERI_ALMA_ESLESTI not in adlar


def test_U16_her_eslesmeme_durumunun_kendi_iz_adi_var():
    """Cüzdana yeni bir `GERI_ALMA_*` durumu eklenip haritaya girmezse iz
    genel `unmatched` adına düşer ve panel elle işi söyleyemez. Durumlar
    modülden okunur — elle sayılan liste yeni durumu kaçırırdı."""
    from api import billing
    durumlar = {deger for ad, deger in vars(wallet).items()
                if ad.startswith("GERI_ALMA_") and isinstance(deger, str)}
    assert wallet.GERI_ALMA_OLCULEMEDI in durumlar
    assert durumlar - {wallet.GERI_ALMA_ESLESTI} == set(billing._GERI_ALMA_IZI)


@uygulama_gerekir
def test_U16_taninmayan_durum_genel_iz_adina_duser(sahte):
    """Cüzdan sözleşmesi değişip tanınmayan bir durum dönerse iz kaybolmaz."""
    sahte["reversal_sonuc"] = {"yeni": True, "eslesti": False, "yuklenen": 0}
    with TestClient(app) as client:
        _gonder(client, _geri_alma_olayi())

    assert [i["action"] for i in sahte["audit"]] == [
        "billing.refund_reversal_unmatched"]


@uygulama_gerekir
def test_U16_tekrarlanan_eslesmeyen_geri_alma_izi_cogaltmaz(sahte):
    """Cüzdan olayı zaten işlediyse (`yeni=False`) ikinci iz yazılmaz."""
    sahte["reversal_sonuc"] = {"yeni": False, "eslesti": False, "yuklenen": 0}
    with TestClient(app) as client:
        _gonder(client, _geri_alma_olayi())

    assert sahte["audit"] == []


@uygulama_gerekir
def test_U16_abonelik_iadesi_CANCELLATION_ile_kapanir(sahte):
    """Abonelik iadesi de CANCELLATION + CUSTOMER_SUPPORT. Son kullanma
    geçmişte: erişim kapanır, kayıt "yenilenmeyecek ama açık" OLMAZ."""
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "CANCELLATION", "cancel_reason": "CUSTOMER_SUPPORT",
            "app_user_id": "u", "product_id": "rytho_plus_monthly",
            "id": "evt-abonelik-iade", "price": -4.99,
            "expiration_at_ms": 1601336705000})

    assert yanit.status_code == 200
    assert sahte["refund"] == []  # abonelik iadesi cüzdana dokunmaz
    assert len(sahte["subscription_set"]) == 1
    assert sahte["subscription_set"][0]["active"] is False


@uygulama_gerekir
def test_U16_yanlis_kimlikli_CANCELLATION_iadesi_abonelige_dokunmaz(sahte):
    """KT2/K-4 ikizi artık iadenin GERÇEK şeklinde de çalışıyor: kayıtlı
    abonelikle eşleşmeyen ürünün iadesi aboneliği söndürmez."""
    sahte["mevcut_urun"] = "rytho_plus_monthly"
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "CANCELLATION", "cancel_reason": "CUSTOMER_SUPPORT",
            "app_user_id": "u", "product_id": "rytho_tokens_100",
            "id": "evt-yanlis-iptal-iade", "price": -1.99})

    assert yanit.status_code == 200
    assert yanit.json()["status"] == "ignored"
    assert sahte["subscription_set"] == []
    assert sahte["revenue"][0]["eventType"] == "REFUND"
