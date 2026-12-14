"""Gelir defteri (W3): revenueEvents append-only koleksiyonu.

Değişmezler:
- Parasal olaylar (INITIAL_PURCHASE, RENEWAL, TRIAL_CONVERTED,
  NON_RENEWING_PURCHASE, REFUND, REFUND_REVERSED) `monetary=True` ile;
  parasal olmayanlar (TRIAL_STARTED, CANCELLATION, …) `monetary=False,
  price=0` ile yazılır (AD5). İade CANCELLATION'ı (`CUSTOMER_SUPPORT`)
  parasal REFUND olarak girer (U16).
- `environment` her olayda (varsayılan PRODUCTION); parasal olay
  `private/revenueTotals.{ENV}`i Increment ile artırır; abonelik yazımı
  `users/{uid}.plan` aynasını günceller.
- Doküman kimliği event.id — aynı olayın tekrarı ikinci kayıt üretmez.
- Atıf dokümanı varsa partnerId damgalanır; yoksa null.
- Defter yazımı düşse bile webhook 200 döner (en-iyi-çaba).
"""
from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from core import config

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
    """Yol farkında sahte Firestore: revenueEvents ve attribution ayrışır."""
    monkeypatch.setattr(config, "REVENUECAT_WEBHOOK_SECRET", "anahtar")
    for ad in ("credit_pack", "debit_refund"):
        monkeypatch.setattr(f"api.billing.wallet.{ad}",
                            lambda *a, **k: True)
    monkeypatch.setattr("api.billing.wallet.reset_allowance",
                        lambda uid, exp, *, olay, **k: None)

    kayit = {"revenue": {}, "attribution": None}

    class SahteDoc:
        def __init__(self, yol):
            self.yol = yol

        def collection(self, ad):
            return SahteKoleksiyon(self.yol + [ad])

        def set(self, data, merge=False):
            if self.yol[0] == "revenueEvents":
                kayit["revenue"][self.yol[1]] = data
            # abonelik yazımları bu testte umursanmaz

        def get(self):
            class Anlik:
                exists = kayit["attribution"] is not None

                @staticmethod
                def to_dict():
                    return kayit["attribution"]
            return Anlik()

    class SahteKoleksiyon:
        def __init__(self, yol):
            self.yol = yol

        def document(self, ad):
            return SahteDoc(self.yol + [ad])

    class SahteClient:
        def collection(self, ad):
            return SahteKoleksiyon([ad])

    monkeypatch.setattr("api.billing.firestore_client.get_client",
                        lambda: SahteClient())
    return kayit


def _gonder(client, event):
    return client.post("/api/v1/billing/revenuecat", json={"event": event},
                       headers={"Authorization": "anahtar"})


_SATIS = {
    "type": "INITIAL_PURCHASE", "app_user_id": "u", "id": "evt-g1",
    "product_id": "rytho_plus_monthly", "store": "PLAY_STORE",
    "price": 4.99, "price_in_purchased_currency": 169.99,
    "currency": "TRY", "country_code": "TR",
    "event_timestamp_ms": 1754300000000,
}


@uygulama_gerekir
def test_abonelik_satisi_deftere_yazilir(sahte):
    with TestClient(app) as client:
        assert _gonder(client, _SATIS).status_code == 200

    kayit = sahte["revenue"]["evt-g1"]
    assert kayit["uid"] == "u"
    assert kayit["eventType"] == "INITIAL_PURCHASE"
    assert kayit["price"] == 4.99
    assert kayit["currency"] == "TRY"
    assert kayit["countryCode"] == "TR"
    assert kayit["partnerId"] is None  # atıf yok — null


@uygulama_gerekir
def test_ayni_olay_tek_dokuman(sahte):
    """Doküman kimliği event.id: tekrar aynı dokümanı ezer, ikinci kayıt yok."""
    with TestClient(app) as client:
        _gonder(client, _SATIS)
        _gonder(client, _SATIS)
    assert len(sahte["revenue"]) == 1


@uygulama_gerekir
def test_deneme_baslangici_parasal_degil(sahte):
    """TRIAL_STARTED'da para el değiştirmez — AD5 ile kayıt yine düşer ama
    `monetary=False, price=0`: zaman çizelgesinde görünür, gelire girmez."""
    with TestClient(app) as client:
        _gonder(client, {**_SATIS, "type": "TRIAL_STARTED", "id": "evt-g2",
                         "period_type": "TRIAL"})
    kayit = sahte["revenue"]["evt-g2"]
    assert kayit["monetary"] is False
    assert kayit["price"] == 0
    assert kayit["priceInPurchasedCurrency"] == 0
    assert kayit["periodType"] == "TRIAL"
    assert kayit["isTrial"] is True


@uygulama_gerekir
def test_paket_satisi_da_gelir_olayidir(sahte):
    with TestClient(app) as client:
        _gonder(client, {
            "type": "NON_RENEWING_PURCHASE", "app_user_id": "u",
            "id": "evt-g3", "product_id": "rytho_tokens_small",
            "price": 1.99, "currency": "USD"})
    assert sahte["revenue"]["evt-g3"]["eventType"] == "NON_RENEWING_PURCHASE"
    assert sahte["revenue"]["evt-g3"]["productId"] == "rytho_tokens_small"


@uygulama_gerekir
def test_abonelik_iadesi_hem_kapatir_hem_deftere_gecer(sahte):
    with TestClient(app) as client:
        _gonder(client, {**_SATIS, "type": "REFUND", "id": "evt-g4"})
    assert sahte["revenue"]["evt-g4"]["eventType"] == "REFUND"


@uygulama_gerekir
def test_atif_varsa_partner_damgalanir(sahte):
    """W7 öncülü: private/attribution dokümanı varsa partnerId işlenir."""
    sahte["attribution"] = {"code": "ORTAK10", "partnerId": "p-1"}
    with TestClient(app) as client:
        _gonder(client, {**_SATIS, "id": "evt-g5"})
    assert sahte["revenue"]["evt-g5"]["partnerId"] == "p-1"


@uygulama_gerekir
def test_kimliksiz_olay_defteri_atlar_ama_200(sahte):
    with TestClient(app) as client:
        yanit = _gonder(client, {k: v for k, v in _SATIS.items() if k != "id"})
    assert yanit.status_code == 200
    assert sahte["revenue"] == {}


# ---------------------------------------------------------------------------
# AD5: ortam, parasal olmayan olaylar, transfer, toplamlar, plan aynası —
# yol-farkında paylaşımlı sahte ile (private/revenueTotals + users/{uid})
# ---------------------------------------------------------------------------

@pytest.fixture()
def depo(monkeypatch):
    from _sahte_firestore import SahteFirestore
    monkeypatch.setattr(config, "REVENUECAT_WEBHOOK_SECRET", "anahtar")
    for ad in ("credit_pack", "debit_refund"):
        monkeypatch.setattr(f"api.billing.wallet.{ad}", lambda *a, **k: True)
    # U16: cüzdan tarafı test_wallet'ta; burada yalnız gelir defteri.
    monkeypatch.setattr(
        "api.billing.wallet.reverse_refund",
        lambda *a, **k: {"yeni": True, "eslesti": True, "yuklenen": 0})
    monkeypatch.setattr("api.billing.wallet.reset_allowance",
                        lambda uid, exp, *, olay, **k: None)
    # `event_id` anahtar sozcugu: devrin tekrar korumasi artik deftere bagli
    # (bkz. core/wallet.transfer_wallet). Sahte onu KABUL ETMELI, yoksa
    # gercek imza degisikligi burada TypeError'a donusur.
    monkeypatch.setattr("api.billing.wallet.transfer_wallet",
                        lambda c, s, t, **k: None)
    sahte = SahteFirestore({"users/u": {"displayName": "U"},
                            "users/hedef": {"displayName": "H"}})
    monkeypatch.setattr("api.billing.firestore_client.get_client",
                        lambda: sahte)
    return sahte


@uygulama_gerekir
def test_ortam_alani_ve_toplamlar(depo):
    with TestClient(app) as client:
        _gonder(client, {**_SATIS, "id": "p1"})                     # ortamsız → PRODUCTION
        _gonder(client, {**_SATIS, "id": "s1", "environment": "sandbox",
                         "type": "RENEWAL", "price": 2.0})
        _gonder(client, {**_SATIS, "id": "s2", "environment": "SANDBOX",
                         "type": "REFUND", "price": 2.0})
    assert depo.docs["revenueEvents/p1"]["environment"] == "PRODUCTION"
    assert depo.docs["revenueEvents/s1"]["environment"] == "SANDBOX"
    t = depo.docs["users/u/private/revenueTotals"]
    assert t["PRODUCTION"] == {"grossUsd": 4.99, "events": 1}
    assert t["SANDBOX"] == {"grossUsd": 2.0, "refundsUsd": 2.0, "events": 2}


@uygulama_gerekir
def test_parasal_olmayan_olay_deftere_girer_toplama_girmez(depo):
    with TestClient(app) as client:
        _gonder(client, {**_SATIS, "type": "CANCELLATION", "id": "c1",
                         "cancel_reason": "UNSUBSCRIBE",
                         "expiration_at_ms": 4102444800000})
        _gonder(client, {**_SATIS, "type": "BILLING_ISSUE", "id": "b1"})
    c = depo.docs["revenueEvents/c1"]
    assert c["monetary"] is False and c["price"] == 0
    assert c["cancelReason"] == "UNSUBSCRIBE"
    assert c["expirationAt"].year == 2100
    assert depo.docs["revenueEvents/b1"]["eventType"] == "BILLING_ISSUE"
    assert "users/u/private/revenueTotals" not in depo.docs
    # Abonelik "yenilenmeyecek ama açık": plan aynası hâlâ plus.
    assert depo.docs["users/u"]["plan"] == "plus"
    assert depo.docs["users/u"]["planProduct"] == "rytho_plus_monthly"


@uygulama_gerekir
def test_plan_aynasi_free_trial_plus(depo):
    with TestClient(app) as client:
        _gonder(client, {**_SATIS, "type": "TRIAL_STARTED", "id": "t1",
                         "period_type": "TRIAL",
                         "expiration_at_ms": 4102444800000})
        assert depo.docs["users/u"]["plan"] == "trial"
        _gonder(client, {**_SATIS, "type": "TRIAL_CONVERTED", "id": "t2",
                         "expiration_at_ms": 4102444800000})
        assert depo.docs["users/u"]["plan"] == "plus"
        _gonder(client, {**_SATIS, "type": "EXPIRATION", "id": "x1"})
        assert depo.docs["users/u"]["plan"] == "free"
        assert depo.docs["users/u"]["planAt"]
        # Anonim kimlik: users dokümanı yok → hayalet doküman ÜRETİLMEZ.
        _gonder(client, {**_SATIS, "app_user_id": "$RCAnonymousID:zzz", "id": "a1"})
    assert "users/$RCAnonymousID:zzz" not in depo.docs
    assert depo.docs["revenueEvents/a1"]["uid"] == "$RCAnonymousID:zzz"


@uygulama_gerekir
def test_transfer_hedef_basina_kayit_ve_plan(depo):
    depo.docs["users/$RCAnonymousID:abc/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "expiresAt": dt.datetime(2100, 1, 1, tzinfo=dt.timezone.utc)}
    depo.docs["users/$RCAnonymousID:abc"] = {"plan": "plus"}
    with TestClient(app) as client:
        yanit = _gonder(client, {
            "type": "TRANSFER", "id": "tr1",
            "transferred_from": ["$RCAnonymousID:abc"],
            "transferred_to": ["hedef"]})
    assert yanit.status_code == 200
    k = depo.docs["revenueEvents/tr1-hedef"]
    assert k["uid"] == "hedef" and k["eventType"] == "TRANSFER"
    assert k["monetary"] is False
    assert depo.docs["users/hedef"]["plan"] == "plus"
    assert depo.docs["users/$RCAnonymousID:abc"]["plan"] == "free"


# ---------------------------------------------------------------------------
# U16: abonelik iadesi RevenueCat'ten `CANCELLATION` + `CUSTOMER_SUPPORT`
# olarak gelir (belgedeki "Refund" örneği; fiyat NEGATİF). `REFUND` diye
# bir olay türü yok — eski dallar yalnız takma ad.
# ---------------------------------------------------------------------------

_GECMIS_MS = 1601336705000          # belgedeki iade örneğinin son kullanması
_GELECEK_MS = 4102444800000         # 2100-01-01


def _abonelik_iadesi(**ek):
    return {**_SATIS, "type": "CANCELLATION",
            "cancel_reason": "CUSTOMER_SUPPORT", "id": "iade-1",
            "price": -4.99, "price_in_purchased_currency": -239.99,
            "store": "APP_STORE", **ek}


@uygulama_gerekir
@pytest.mark.parametrize("son_kullanma", [_GECMIS_MS, None],
                         ids=["gecmiste", "yok"])
def test_U16_abonelik_iadesi_parasal_REFUND_ve_erisim_kapanir(depo,
                                                             son_kullanma):
    with TestClient(app) as client:
        yanit = _gonder(client, _abonelik_iadesi(
            expiration_at_ms=son_kullanma))

    assert yanit.status_code == 200
    assert yanit.json()["active"] is False
    kayit = depo.docs["revenueEvents/iade-1"]
    assert kayit["eventType"] == "REFUND"
    assert kayit["monetary"] is True
    assert kayit["price"] == -4.99       # işaret ham kalır
    assert kayit["cancelReason"] == "CUSTOMER_SUPPORT"
    # Toplamlar iadeyi MUTLAK değerle iade kovasına yazar, satışa değil.
    toplam = depo.docs["users/u/private/revenueTotals"]["PRODUCTION"]
    assert toplam == {"refundsUsd": 4.99, "events": 1}
    abonelik = depo.docs["users/u/private/subscription"]
    assert abonelik["active"] is False
    assert depo.docs["users/u"]["plan"] == "free"


@uygulama_gerekir
def test_U16_abonelik_iadesi_son_kullanma_ileride_ise_erisim_surer(depo):
    """İadede erişim RevenueCat'in bildirdiği son kullanmaya bağlanır —
    tarih uydurulmaz, kısaltılmaz. Belgenin iade örneğinde son kullanma iade
    anına çekilmiş (geçmişte) gelir; bu ileri tarih dalı yalnız savunma:
    RevenueCat ileri bir tarih bildirirse ona uyulur. Gelir yine iade
    olarak girer."""
    with TestClient(app) as client:
        yanit = _gonder(client, _abonelik_iadesi(expiration_at_ms=_GELECEK_MS))

    assert yanit.json()["active"] is True
    assert depo.docs["users/u/private/subscription"]["active"] is True
    assert depo.docs["revenueEvents/iade-1"]["eventType"] == "REFUND"


@uygulama_gerekir
@pytest.mark.parametrize("sebep", ["customer_support", "Customer_Support"])
def test_U16_kucuk_harfli_CUSTOMER_SUPPORT_da_iadedir(depo, sebep):
    """`cancel_reason` büyük harfe çevrilerek karşılaştırılıyor. Çevrim
    düşerse küçük harfli iade "yenilenmeyecek ama açık" sıradan iptale
    kayar: gelir şişkin kalır, parasını geri alan abone Plus'ı tutar."""
    with TestClient(app) as client:
        yanit = _gonder(client, _abonelik_iadesi(
            cancel_reason=sebep, expiration_at_ms=_GECMIS_MS))

    assert yanit.json()["active"] is False
    kayit = depo.docs["revenueEvents/iade-1"]
    assert kayit["eventType"] == "REFUND"
    assert kayit["monetary"] is True
    assert depo.docs["users/u/private/subscription"]["active"] is False


@uygulama_gerekir
@pytest.mark.parametrize("onceki", [True, False])
def test_U16_abonelik_iadesi_willRenew_ZORLAMAZ_oncekini_korur(depo, onceki):
    """Belge: `CUSTOMER_SUPPORT` yenileme tercihinin kapandığı anlamına
    GELMEZ. İade yenilemeyi bilmez — önceki değer neyse o kalır. Eskiden
    `False` yazılıyordu: yenilemesi açık abone "yenilenmeyecek" görünürdü."""
    depo.docs["users/u/private/subscription"] = {
        "active": True, "productId": "rytho_plus_monthly",
        "willRenew": onceki}
    with TestClient(app) as client:
        _gonder(client, _abonelik_iadesi(expiration_at_ms=_GECMIS_MS))

    abonelik = depo.docs["users/u/private/subscription"]
    assert abonelik["active"] is False
    assert abonelik["willRenew"] is onceki


@uygulama_gerekir
def test_U16_abonelik_iadesi_onceki_kayit_yoksa_willRenew_YAZMAZ(depo):
    """Önceki değer yoksa yenileme bilinmiyor: alan yazılmaz, `status` ucu
    `will_renew=None` döner. `False` yazmak ölçülmemiş bir şeyi söylemek."""
    with TestClient(app) as client:
        _gonder(client, _abonelik_iadesi(expiration_at_ms=_GECMIS_MS))

    assert "willRenew" not in depo.docs["users/u/private/subscription"]


@uygulama_gerekir
@pytest.mark.parametrize("onceki", [True, False, None],
                         ids=["acik", "kapali", "kayit-yok"])
def test_U16_REFUND_takma_adi_da_willRenew_ZORLAMAZ(depo, onceki):
    """`REFUND` takma adı da iadedir ve yenileme hakkında bir şey söylemez.
    Koruma `iade` bayrağına bağlı, `CANCELLATION`a değil: yalnız
    `CUSTOMER_SUPPORT`a bağlansaydı takma ad "yenilenecek" (`True`)
    yazardı — kapalı yenileme açık, bilinmeyen yenileme ölçülmüş görünürdü."""
    if onceki is not None:
        depo.docs["users/u/private/subscription"] = {
            "active": True, "productId": "rytho_plus_monthly",
            "willRenew": onceki}
    with TestClient(app) as client:
        yanit = _gonder(client, {**_SATIS, "type": "REFUND",
                                 "id": "iade-takma",
                                 "expiration_at_ms": _GECMIS_MS})

    assert yanit.json()["active"] is False
    abonelik = depo.docs["users/u/private/subscription"]
    if onceki is None:
        assert "willRenew" not in abonelik
    else:
        assert abonelik["willRenew"] is onceki
    assert depo.docs["revenueEvents/iade-takma"]["eventType"] == "REFUND"


@uygulama_gerekir
def test_paket_iadesi_bekleyen_abonelik_hakedisini_DUSURMEZ(depo):
    """Sahip kararı (2026-11-09), uçtan uca: paket iadesi webhook'ta
    deftere `REFUND` adıyla girer ve ortaklık kapısına ulaşır; kapı ürünü
    süzüp abonelik hakedişine dokunmaz. Gelir yine iade kovasında."""
    depo.docs["users/u/private/attribution"] = {"partnerId": "p-1"}
    depo.docs["partnerQualifications/u"] = {"status": "pending",
                                            "partnerId": "p-1"}
    with TestClient(app) as client:
        _gonder(client, {"type": "CANCELLATION",
                         "cancel_reason": "CUSTOMER_SUPPORT",
                         "app_user_id": "u", "id": "paket-iade-2",
                         "product_id": "rytho_tokens_small",
                         "transaction_id": "GPA.1-2-4", "store": "PLAY_STORE",
                         "price": -1.99})

    assert depo.docs["revenueEvents/paket-iade-2"]["eventType"] == "REFUND"
    assert depo.docs["revenueEvents/paket-iade-2"]["partnerId"] == "p-1"
    hakedis = depo.docs["partnerQualifications/u"]
    assert hakedis["status"] == "pending"
    assert "voidReason" not in hakedis


# ---------------------------------------------------------------------------
# U16 şüpheci turu: abonelikte REFUND_REVERSED. Belgenin örneği haftalık
# abonelik, son kullanma olayın kendi anından ~39 sn önce (dönemin olağan
# sonu) — yani geçmiş tarihli geri alma sıradan yoldur.
# ---------------------------------------------------------------------------

def _abonelik_geri_almasi(**ek):
    return {**_SATIS, "type": "REFUND_REVERSED", "id": "geri-abone-1",
            "price": 4.99, "price_in_purchased_currency": 239.99,
            "store": "APP_STORE", **ek}


@uygulama_gerekir
def test_U16_abonelik_geri_almasi_gelire_satis_olarak_girer_erisimi_acar(depo):
    """Mağaza parayı yeniden aldı ve son kullanma ileride: gelir parasal
    (satış kovası, önceki iadeyle neti düzeltir), erişim açılır. Eskiden
    "bilinmeyen olay" diye onaylanıp geçiliyordu — gelir iade olarak
    kalıyor, erişim kapalı kalıyordu."""
    with TestClient(app) as client:
        _gonder(client, _abonelik_iadesi(expiration_at_ms=_GECMIS_MS))
        assert depo.docs["users/u/private/subscription"]["active"] is False
        yanit = _gonder(client, _abonelik_geri_almasi(
            expiration_at_ms=_GELECEK_MS))

    assert yanit.status_code == 200
    assert yanit.json()["active"] is True
    kayit = depo.docs["revenueEvents/geri-abone-1"]
    assert kayit["eventType"] == "REFUND_REVERSED"
    assert kayit["monetary"] is True
    toplam = depo.docs["users/u/private/revenueTotals"]["PRODUCTION"]
    assert toplam == {"refundsUsd": 4.99, "grossUsd": 4.99, "events": 2}
    abonelik = depo.docs["users/u/private/subscription"]
    assert abonelik["active"] is True
    assert abonelik["expiresAt"].year == 2100
    assert abonelik["lastEvent"] == "REFUND_REVERSED"
    assert depo.docs["users/u"]["plan"] == "plus"


@uygulama_gerekir
@pytest.mark.parametrize("son_kullanma", [_GECMIS_MS, None],
                         ids=["gecmiste", "yok"])
def test_U16_abonelik_geri_almasi_son_kullanma_ileride_DEGILSE_dokunmaz(
        depo, son_kullanma):
    """Erişim yalnız ileri tarihte açılır; değilse kayda dokunulmaz —
    geçmiş tarihle açık yazmak da kapalı yazmak da uydurma olurdu. Gelir
    yine yazılır."""
    onceki = {"active": False, "productId": "rytho_plus_monthly",
              "lastEvent": "CANCELLATION", "willRenew": True}
    depo.docs["users/u/private/subscription"] = dict(onceki)
    with TestClient(app) as client:
        yanit = _gonder(client, _abonelik_geri_almasi(
            expiration_at_ms=son_kullanma))

    assert yanit.status_code == 200
    assert yanit.json()["status"] == "ok"
    assert depo.docs["users/u/private/subscription"] == onceki
    assert depo.docs["revenueEvents/geri-abone-1"]["eventType"] == (
        "REFUND_REVERSED")
    toplam = depo.docs["users/u/private/revenueTotals"]["PRODUCTION"]
    assert toplam == {"grossUsd": 4.99, "events": 1}


@uygulama_gerekir
@pytest.mark.parametrize("onceki", [True, False])
def test_U16_abonelik_geri_almasi_willRenew_KORUR(depo, onceki):
    """Geri alma da yenileme hakkında bir şey söylemez; iki yönde de
    önceki değer kalır."""
    depo.docs["users/u/private/subscription"] = {
        "active": False, "productId": "rytho_plus_monthly",
        "willRenew": onceki}
    with TestClient(app) as client:
        _gonder(client, _abonelik_geri_almasi(expiration_at_ms=_GELECEK_MS))

    assert depo.docs["users/u/private/subscription"]["willRenew"] is onceki


@uygulama_gerekir
def test_U16_abonelik_geri_almasi_tekrari_tek_defter_kaydi(depo):
    with TestClient(app) as client:
        _gonder(client, _abonelik_geri_almasi(expiration_at_ms=_GELECEK_MS))
        _gonder(client, _abonelik_geri_almasi(expiration_at_ms=_GELECEK_MS))

    kayitlar = [k for k in depo.docs if k.startswith("revenueEvents/")]
    assert kayitlar == ["revenueEvents/geri-abone-1"]


@uygulama_gerekir
def test_U16_baska_urunun_geri_almasi_abonelige_DOKUNMAZ(depo):
    """KT2/K-4 ikizi geri almada da: başka ürünün geri alınan iadesi
    bugünkü aboneliğin kaydını o ürünle ezmemeli."""
    onceki = {"active": True, "productId": "rytho_plus_yearly",
              "willRenew": True}
    depo.docs["users/u/private/subscription"] = dict(onceki)
    with TestClient(app) as client:
        yanit = _gonder(client, _abonelik_geri_almasi(
            expiration_at_ms=_GELECEK_MS))

    assert yanit.json()["status"] == "ignored"
    assert depo.docs["users/u/private/subscription"] == onceki
    assert depo.docs["revenueEvents/geri-abone-1"]["eventType"] == (
        "REFUND_REVERSED")


@uygulama_gerekir
def test_U16_geri_alma_dusmus_ortak_hakedisini_GERI_ACMAZ(depo):
    """Ortaklık hakedişinin `void`ını geri açmak ortak parası ve sahip
    kararı bekliyor. Bu test kararı değil, karar verilene dek hiçbir şeyin
    sessizce geri açılmadığını tutar."""
    depo.docs["users/u/private/attribution"] = {"partnerId": "p-1"}
    depo.docs["partnerQualifications/u"] = {"status": "pending",
                                            "partnerId": "p-1"}
    with TestClient(app) as client:
        _gonder(client, _abonelik_iadesi(expiration_at_ms=_GECMIS_MS))
        _gonder(client, _abonelik_geri_almasi(expiration_at_ms=_GELECEK_MS))

    hakedis = depo.docs["partnerQualifications/u"]
    assert hakedis["status"] == "void"
    assert hakedis["voidReason"] == "REFUND"


@uygulama_gerekir
def test_U16_iade_tekrari_tek_defter_kaydi(depo):
    """Belgeye göre yeniden deneme aynı `id`yi taşır: defter dokümanı
    ezilir, ikinci kayıt doğmaz. (`revenueTotals`'ın Increment'i tekrarda
    iki kez artıyor — AD5'ten beri bütün parasal olaylarda böyle, U16'nın
    dışı; bu test onu çivilemez.)"""
    with TestClient(app) as client:
        _gonder(client, _abonelik_iadesi(expiration_at_ms=_GECMIS_MS))
        _gonder(client, _abonelik_iadesi(expiration_at_ms=_GECMIS_MS))

    iadeler = [k for k in depo.docs if k.startswith("revenueEvents/")]
    assert iadeler == ["revenueEvents/iade-1"]


@uygulama_gerekir
@pytest.mark.parametrize("sebep", ["UNSUBSCRIBE", "BILLING_ERROR",
                                   "PRICE_INCREASE", None])
def test_U16_siradan_iptal_DAVRANISINI_korur(depo, sebep):
    """İade OLMAYAN iptal "yenilenmeyecek ama açık" kalır — son kullanma
    taşımasa bile (bugünkü davranış). Bu test, iade dalının bütün
    CANCELLATION'ları yutmasına karşı bekçi."""
    with TestClient(app) as client:
        yanit = _gonder(client, {**_SATIS, "type": "CANCELLATION",
                                 "id": "iptal-1", "cancel_reason": sebep,
                                 "price": 0.0})

    assert yanit.json()["active"] is True
    abonelik = depo.docs["users/u/private/subscription"]
    assert abonelik["active"] is True
    assert abonelik["willRenew"] is False
    kayit = depo.docs["revenueEvents/iptal-1"]
    assert kayit["eventType"] == "CANCELLATION"
    assert kayit["monetary"] is False
    assert "users/u/private/revenueTotals" not in depo.docs
    assert depo.docs["users/u"]["plan"] == "plus"


@uygulama_gerekir
def test_U16_abonelik_iadesi_bekleyen_ortak_hakedisini_dusurur(depo):
    """Ortaklık iade kapısı tür + ürün kapısıdır
    (`partner_service.hakedisi_dusurur_mu`): tür olarak iadede yalnız
    REFUND adını tanır, ürün olarak kredi paketini saymaz. Abonelik iadesi
    parasal olmayan CANCELLATION diye yazılsaydı tür kapısından geçmez ve
    iade edilmiş abonenin hakedişi beklemede kalırdı."""
    depo.docs["users/u/private/attribution"] = {"partnerId": "p-1"}
    depo.docs["partnerQualifications/u"] = {"status": "pending",
                                            "partnerId": "p-1"}
    with TestClient(app) as client:
        _gonder(client, _abonelik_iadesi(expiration_at_ms=_GECMIS_MS))

    hakedis = depo.docs["partnerQualifications/u"]
    assert hakedis["status"] == "void"
    assert hakedis["voidReason"] == "REFUND"


@uygulama_gerekir
def test_U16_paket_iadesi_toplamda_iade_kovasina_girer(depo):
    with TestClient(app) as client:
        _gonder(client, {"type": "CANCELLATION",
                         "cancel_reason": "CUSTOMER_SUPPORT",
                         "app_user_id": "u", "id": "paket-iade-1",
                         "product_id": "rytho_tokens_small",
                         "transaction_id": "GPA.1-2-3", "store": "PLAY_STORE",
                         "price": -1.99})

    assert depo.docs["revenueEvents/paket-iade-1"]["eventType"] == "REFUND"
    toplam = depo.docs["users/u/private/revenueTotals"]["PRODUCTION"]
    assert toplam == {"refundsUsd": 1.99, "events": 1}
    # Paket iadesi abonelik kaydı yazmaz.
    assert "users/u/private/subscription" not in depo.docs


@uygulama_gerekir
def test_U16_paket_iade_geri_almasi_satis_kovasina_girer(depo):
    """REFUND_REVERSED'te mağaza parayı yeniden aldı: fiyat belgenin
    örneğinde POZİTİF, tür REFUND değil — önceki iadeyle neti düzeltir."""
    with TestClient(app) as client:
        _gonder(client, {"type": "REFUND_REVERSED", "app_user_id": "u",
                         "id": "geri-1", "product_id": "rytho_tokens_small",
                         "transaction_id": "200000001", "store": "APP_STORE",
                         "price": 1.99})

    kayit = depo.docs["revenueEvents/geri-1"]
    assert kayit["eventType"] == "REFUND_REVERSED"
    assert kayit["monetary"] is True
    toplam = depo.docs["users/u/private/revenueTotals"]["PRODUCTION"]
    assert toplam == {"grossUsd": 1.99, "events": 1}


def test_plan_from_kurallari():
    from api import billing
    gelecek = dt.datetime(2100, 1, 1, tzinfo=dt.timezone.utc)
    gecmis = dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)
    assert billing._plan_from(None) == "free"
    assert billing._plan_from({"active": False}) == "free"
    assert billing._plan_from({"active": True, "expiresAt": gecmis}) == "free"
    assert billing._plan_from({"active": True, "expiresAt": gelecek}) == "plus"
    assert billing._plan_from({"active": True, "expiresAt": gelecek,
                               "isTrial": True}) == "trial"
    assert billing._plan_from({"active": True}) == "plus"   # bitişsiz kayıt
