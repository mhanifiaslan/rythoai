"""Engelleme UYGULANIYOR mu? (U17, App Store Guideline 1.2)

Kusur: "Engelle" `users/{uid}/blocked/{hedef}` kaydını yazıyordu ama o
kaydı OKUYAN hiçbir şey yoktu. Engellenen kişi yeni arkadaşlık isteği
atabiliyor, alıcıya davet push'u düşüyordu; inceleyici bunu engellemenin
işlemediği diye okur. Üç kapı sabitleniyor:

1. firestore.rules — friends create'in İKİ dalı da engel kaydına bakar:
   counterpart (`incoming`) alıcının listesine — engellenen davet atamaz;
   sahip (`outgoing`) gönderenin listesine `existsAfter` ile — engelleyen
   de engellediğine davet atamaz, meğer engeli aynı batch'te silsin.
   Kabulün iki dalı ve tepki (nudges) yazımı da engel kaydına bakar.
   Emülatör koşum düzeneği yok; test_face_consent'teki gibi statik bekçi:
   yorumlar (`//` ve `/* */`) atılır — bekçi kuralı ANLATAN ya da yoruma
   alınmış korumayı görüp geçmesin — ve koruma ilgili dalın İÇİNDE aranır.
   Dal, koleksiyona uyan TEK bloğun o işlemi veren TEK izninden okunur
   (`_kural_okuyucu`): izinler VEYA'landığı için ikinci izin ya da ikinci
   blok kapıyı atlatırdı.
2. /notify/invite ve /notify/reaction — alıcı göndereni engellediyse push
   atlanır; yanıt engeli ELE VERMEZ (FCM düşüşüyle aynı gövde).
3. /contacts/match — engelleyenin kartı engellenene dönmez.

Çalıştırma:
    .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_engelleme.py
"""
from __future__ import annotations

import json
import logging
import pathlib
import re
import types

import pytest
from fastapi.testclient import TestClient

from core import config
from services import notification_service as ns
from services import profile_service, push_service

import _kural_okuyucu as kural_okuyucu
from _sahte_firestore import SahteFirestore

try:
    from main import app
    _APP_IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - ortama bağlı
    app = None
    _APP_IMPORT_ERROR = str(exc)

uygulama_gerekir = pytest.mark.skipif(
    _APP_IMPORT_ERROR is not None,
    reason=f"FastAPI uygulaması içe aktarılamadı: {_APP_IMPORT_ERROR}",
)

_KOK = pathlib.Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------
# 1. Kurallar (statik)
# --------------------------------------------------------------------------

def _kurallar_yorumsuz() -> str:
    """Kural dosyası, `//` yorumları atılmış ve boşlukları teke inmiş.

    Dosyada `//` yalnız yorum açar (yollar tek eğik çizgili). Yorum
    atılmazsa korumayı ANLATAN bir yorum satırı, koruma silinse bile
    bekçiyi geçirirdi.
    """
    metin = (_KOK / "infra" / "firestore.rules").read_text(encoding="utf-8")
    # İki yorum türü TEK geçişte, soldan sağa: hangisi önce açılıyorsa o
    # yorumdur. Sırayla silmek iki yönde de delikti — önce `//` silinseydi
    # blok yoruma alınmış korumalı dal bekçiyi geçirirdi; önce `/* */`
    # silinince de bir `//` yorumunun içindeki `/*` ondan sonraki CANLI
    # kodu `*/`a kadar bekçiden saklıyordu (inceleme ölçtü).
    metin = re.sub(r"//[^\n]*|/\*.*?\*/", " ", metin, flags=re.S)
    return " ".join(metin.split())


def _dize_sayisi(ifade: str, deger: str) -> int:
    """`deger` dize literalinin TIRNAK TÜRÜNDEN bağımsız sayısı — korumasız
    ikinci dal çift tırnakla yazılsa da sayılsın."""
    return len(re.findall(rf"[\"']{re.escape(deger)}[\"']", ifade))


def _ifade(kurallar: str, koleksiyon: str, izin: str) -> str:
    """`users/{uid}/<koleksiyon>` belgelerine uyan TEK bloktaki, `izin`i
    veren TEK `allow` ifadesinin koşulu.

    Eskiden bloktaki İLK `allow <izin>:` okunuyordu. Firestore'da aynı
    belgeye uyan izinler VEYA'lanır: bloğa eklenen ikinci bir `allow
    create` / `allow write`, ya da aynı koleksiyona uyan ikinci bir blok
    (`users/{uid}` altında başka joker adıyla, `match /{document=**}`,
    belgeler düzeyinde `/users/{u}/friends/{f}`), aşağıdaki engel
    kapılarını tek bir `||` gibi atlatırdı. Eski bekçi bunlarda yeşil
    kaldı (kopyada ölçüldü 2026-12-21: friends'e ikinci `allow create`,
    nudges'a `allow write`, belgeler düzeyinde `/users/{u}/friends/{f}`,
    `users/{uid}` altında `{document=**}`). Okuyucu `_kural_okuyucu`: dize
    farkında, `write`ı create/update/delete diye açar, bloktaki işlevleri
    (`counterpart()`) izin saymaz."""
    blok = kural_okuyucu.koleksiyonun_tek_blogu(kurallar,
                                                ["users", None, koleksiyon])
    verenler = [kosul for islemler, kosul in
                kural_okuyucu.izinler(blok["govde"], fonksiyon_serbest=True)
                if izin in kural_okuyucu.acik_islemler(islemler)]
    assert len(verenler) == 1, (
        f"{koleksiyon} bloğunda {izin} izni veren {len(verenler)} ifade var")
    return verenler[0]


_ENGEL_KORUMASI = re.compile(
    r"\(\s*counterpart\(\)\s*&&\s*request\.resource\.data\.status\s*==\s*"
    r"[\"']incoming[\"']\s*&&\s*!exists\(/databases/\$\(database\)/documents/users/"
    r"\$\(uid\)/blocked/\$\(request\.auth\.uid\)\)\s*\)")


def test_kural_engellenen_gelen_davet_kenari_kuramaz():
    """Koruma counterpart dalının İÇİNDE, doğru yönde olmalı.

    Yol `users/{uid}/friends/{otherUid}`: `uid` davetin ALICISI,
    `request.auth.uid` gönderen. `blocked/$(uid)` ile ters yazılsa kural
    derlenir ama alıcının değil GÖNDERENİN listesine bakar — engelleyen
    kişi davet atamaz, engellenen atmaya devam eder.
    """
    create = _ifade(_kurallar_yorumsuz(), "friends", "create")
    assert _ENGEL_KORUMASI.search(create), (
        "friends create'in 'incoming' dalında engel kapısı yok ya da yönü "
        "ters: engellenen kişi yeni davet kenarı kurabilir (U17).\n" + create)
    # 'incoming' yazabilen TEK dal korumalı dal olmalı; korumasız ikinci
    # bir `|| (counterpart() && ... 'incoming')` kapıyı delerdi.
    assert _dize_sayisi(create, "incoming") == 1, create


_ENGELLEYEN_KORUMASI = re.compile(
    r"\(\s*isOwner\(uid\)\s*&&\s*request\.resource\.data\.status\s*==\s*"
    r"[\"']outgoing[\"']\s*&&\s*!existsAfter\(/databases/\$\(database\)/documents/"
    r"users/\$\(uid\)/blocked/\$\(otherUid\)\)\s*\)")


def test_kural_engelleyen_engelledigine_davet_atamaz():
    """İkinci yön (U17 incelemesi): A, B'yi engelledikten sonra B'ye davet
    atabiliyordu. Kabul ve tepki kapıları bugün B'nin kabulünü ve dürtmesini
    ayrıca kesiyor; ama bu kapı olmasaydı B'nin listesinde KABUL EDİLEMEYEN
    sarkık bir davet kalır ve /notify/invite B'ye push atardı (sunucu
    yalnız ALICININ listesine bakıyor — B, A'yı engellememiş).

    Burada `uid` davetin GÖNDERENİ (sahip dalı), yani gönderenin kendi
    listesine bakılır. `exists` DEĞİL `existsAfter` olmalı: istemci "engeli
    kaldır + davet et"i tek batch'te yazıyor ve batch kuralları `exists`
    ile yazım ÖNCESİ durumu görür — `exists` yazılsa kural derlenir ama
    meşru engel kaldırma daveti de düşerdi.
    """
    create = _ifade(_kurallar_yorumsuz(), "friends", "create")
    assert _ENGELLEYEN_KORUMASI.search(create), (
        "friends create'in 'outgoing' dalında engelleyen kapısı yok, yönü "
        "ters ya da existsAfter değil (U17).\n" + create)
    # 'outgoing' yazabilen TEK dal korumalı dal olmalı.
    assert _dize_sayisi(create, "outgoing") == 1, create


_SAHIP_KABULU = re.compile(
    r"\(\s*isOwner\(uid\)\s*&&\s*request\.resource\.data\.status\s*==\s*"
    r"[\"']accepted[\"']\s*&&\s*resource\.data\.status\s*==\s*[\"']incoming[\"']"
    r"\s*&&\s*!exists\(/databases/\$\(database\)/documents/users/\$\(uid\)/"
    r"blocked/\$\(otherUid\)\)\s*\)")
_KARSI_KABULU = re.compile(
    r"\(\s*counterpart\(\)\s*&&\s*request\.resource\.data\.status\s*==\s*"
    r"[\"']accepted[\"']\s*&&\s*resource\.data\.status\s*==\s*[\"']outgoing[\"']"
    r"\s*&&\s*!exists\(/databases/\$\(database\)/documents/users/\$\(uid\)/"
    r"blocked/\$\(request\.auth\.uid\)\)\s*\)")


def test_kural_kabul_engel_dururken_yapilamaz():
    """Kural dağıtımından ÖNCE kurulmuş bekleyen davet, dağıtımdan sonra
    engel dururken kabul edilebiliyordu ("engel + accepted").

    Kabul batch'i iki kenarı birlikte yazar; iki dal iki yönü kapsar.
    Sahip dalında yazan `uid` (davetin alıcısı) — kendi listesinde
    göndereni (`otherUid`) aramalı. Karşı taraf dalında yazılan ağacın
    sahibi `uid` (daveti gönderen) — kendi listesinde yazanı
    (`request.auth.uid`) aramalı. İkisinden biri ters yazılsa kural
    derlenir ama engelleyenin değil engellenenin listesine bakar.
    """
    update = _ifade(_kurallar_yorumsuz(), "friends", "update")
    assert _SAHIP_KABULU.search(update), update
    assert _KARSI_KABULU.search(update), update
    # 'accepted' yazabilen iki dal da korumalı; korumasız üçüncüsü yok.
    assert _dize_sayisi(update, "accepted") == 2, update


def test_kural_durtme_kabul_edilmis_arkadaslik_istiyor():
    """Tepkinin ilk hattı: create alıcının ağacında `accepted` kenar ister.
    Bu şartın koruduğu şey arkadaş OLMAYAN herkesin herkese tepki
    yazamaması (H2); engelleneni ayrıca engel kapısı tutuyor
    (`test_kural_engellenen_tepki_yazamaz`)."""
    create = _ifade(_kurallar_yorumsuz(), "nudges", "create")
    assert ("get(/databases/$(database)/documents/users/$(uid)/friends/"
            "$(request.auth.uid)).data.status == 'accepted'") in create, create


def test_kural_engellenen_tepki_yazamaz():
    """İkinci hat (U17 incelemesi): kural dağıtımından önce kurulmuş
    "engel + accepted" hâlinde `accepted` şartı tutuyor; tepki yazımı engel
    kaydına ayrıca bakmalı. `uid` tepkinin ALICISI, yazan
    `request.auth.uid` — alıcının listesinde yazan aranır."""
    create = _ifade(_kurallar_yorumsuz(), "nudges", "create")
    assert ("!exists(/databases/$(database)/documents/users/$(uid)/blocked/"
            "$(request.auth.uid))") in create, create
    # Kapı bir `&&` zincirinin halkası; `||` girerse koşulun yanında
    # durur ama hiçbir şeyi kesmez (`... || !exists(...)`).
    assert "||" not in create, create


def _engel_izinleri() -> list[tuple[frozenset[str], str]]:
    """`users/{uid}/blocked` koleksiyonuna uyan TEK bloğun izinleri."""
    blok = kural_okuyucu.koleksiyonun_tek_blogu(_kurallar_yorumsuz(),
                                                ["users", None, "blocked"])
    return kural_okuyucu.izinler(blok["govde"])


def test_kural_engel_kaydi_yeniden_yazilabilir():
    """İstemci engeli kenar silimiyle tek batch'te yazar. Zaten engelli
    birine `set` motor için update'tir; update kapalıyken batch'in tamamı
    düşer ve arkadaşlık kenarları da silinmezdi. Sahip kendi listesini
    okuyabilmeli (Engellenenler ekranı) ve silebilmeli (engeli kaldır)."""
    sahibe_acik: set[str] = set()
    for islemler, kosul in _engel_izinleri():
        if kosul == "isOwner(uid)":
            sahibe_acik |= kural_okuyucu.acik_islemler(islemler)
    assert {"get", "list", "create", "update", "delete"} <= sahibe_acik


def test_kural_engel_kaydina_yalniz_sahibi_erisir():
    """Engel kaydını yalnız sahibi okur ve yazar. Başkası yazabilseydi
    A'nın listesine B'yi koyup B'nin A'ya davetini ve tepkisini keser,
    /notify uçlarında B'nin push'unu düşürürdü (`has_blocked`);
    okuyabilseydi kimin kimi engellediği görünürdü.

    Eski bekçi bloğun İLK `isOwner(uid)` ile BAŞLAYAN allow'unu okuyordu.
    Aynı belgeye uyan izinler VEYA'landığı için bloğa eklenen ikinci bir
    `allow write: if signedIn()`, ek bir `allow read: if signedIn()`,
    `isOwner(uid) || signedIn()` ya da koleksiyona uyan ikinci bir blok
    (`users/{uid}` altında başka joker adıyla `match /blocked/{x}` ya da
    `match /{document=**}`, belgeler düzeyinde `/users/{u}/blocked/{t}`)
    kilidi açar — eski bekçi bunların altısında da yeşil kaldı (kopyada
    ölçüldü 2026-12-21). Şimdi: koleksiyona TEK blok uyar
    (`_engel_izinleri`), blokta TEK yazma izni var ve bloktaki her iznin
    koşulu tam olarak `isOwner(uid)`. Koşul yazımı değişirse (aynı anlamda
    bile) bu test kırmızı olur ve bilerek güncellenir."""
    izinler = _engel_izinleri()
    yazanlar = [i for i, _ in izinler if i & kural_okuyucu.YAZMA]
    assert len(yazanlar) == 1, izinler
    assert {kosul for _, kosul in izinler} == {"isOwner(uid)"}, izinler


# --------------------------------------------------------------------------
# 2. has_blocked
# --------------------------------------------------------------------------

def _depoya_bagla(monkeypatch, depo: SahteFirestore) -> None:
    """Yalnız profile_service sahte depodan okusun; uygulamanın geri
    kalanı (kapı, kimlik aynası) conftest pininde — Firestore yok."""
    monkeypatch.setattr(profile_service, "_user_doc",
                        lambda uid: depo.collection("users").document(uid))


def test_has_blocked_kaydi_okur(monkeypatch):
    depo = SahteFirestore({"users/alici/blocked/gonderen": {"at": 1}})
    _depoya_bagla(monkeypatch, depo)

    assert profile_service.has_blocked("alici", "gonderen") is True
    # Yön önemli: alıcının listesi gönderenin listesi değil.
    assert profile_service.has_blocked("gonderen", "alici") is False
    assert profile_service.has_blocked("alici", "baskasi") is False


def test_has_blocked_okuma_duserse_engelli_sayar(monkeypatch):
    """Yanlış 'engelli değil' engelleyene engellediğinden push düşürür;
    yanlış 'engelli' yalnız bir bildirimi kaçırtır."""
    class _Dusen:
        def collection(self, ad):
            raise RuntimeError("firestore yok")

    monkeypatch.setattr(profile_service, "_user_doc", lambda uid: _Dusen())
    assert profile_service.has_blocked("alici", "gonderen") is True


def test_has_blocked_firestore_yoksa_engel_yok():
    # conftest pini: get_client None. Davet kenarı da okunamaz, uç
    # zaten 403'te durur — burada True dönmek hiçbir şeyi korumazdı.
    assert profile_service.has_blocked("alici", "gonderen") is False


# --------------------------------------------------------------------------
# 3. /notify/invite
# --------------------------------------------------------------------------

def _davet_deposu(engel_yolu: str | None) -> SahteFirestore:
    """Gerçek bir davet: alıcının ağacında `incoming` kenar var (kural
    dağıtılmadan önce kurulabilen durum)."""
    ortak = {"fcmToken": "token-1", "onboardingCompleted": True,
             "timezone": "Europe/Istanbul", "language": "tr",
             "quietFrom": 0, "quietTo": 0}
    docs = {
        "users/alici": {**ortak, "displayName": "Alici"},
        "users/dev-user": {**ortak, "displayName": "Gonderen"},
        "users/alici/friends/dev-user": {"status": "incoming"},
        "users/dev-user/friends/alici": {"status": "outgoing"},
    }
    if engel_yolu:
        docs[engel_yolu] = {"at": 1}
    return SahteFirestore(docs)


def _davet_gonder(monkeypatch, depo: SahteFirestore,
                  yol: str = "/api/v1/notify/invite",
                  govde: dict | None = None,
                  teslim: bool = True,
                  atla: str | None = None,
                  zaten: bool = False) -> tuple[dict, list]:
    """Sıradan eş hâller — engel yanıtının ayırt edilemezliğini ölçmek için:
    `teslim=False` FCM mesajı teslim edemiyor (`sent=0`); `atla` alıcı
    tarafında `can_send_event`in sıradan atlaması (ör. "sessiz-saat");
    `zaten=True` çift başına günlük tekrar koruması dolu."""
    _depoya_bagla(monkeypatch, depo)
    monkeypatch.setattr(config, "DEV_MODE", True)
    monkeypatch.setattr(ns, "already_sent", lambda uid, tur, gun: zaten)
    if atla is not None:
        monkeypatch.setattr(ns, "can_send_event",
                            lambda profil, tur, now_utc=None: (False, atla))
    isaretlenen: list = []
    monkeypatch.setattr(ns, "mark_sent",
                        lambda uid, tur, gun: isaretlenen.append(uid))
    giden: list = []

    def sahte_send(mesajlar):
        giden.extend(mesajlar)
        gitti = len(mesajlar) if teslim else 0
        return types.SimpleNamespace(sent=gitti, failed=len(mesajlar) - gitti,
                                     pruned=[])

    monkeypatch.setattr(push_service, "send", sahte_send)
    with TestClient(app) as client:
        yanit = client.post(yol,
                            json=govde or {"friend_uid": "alici"},
                            headers={"Authorization": "Bearer test"})
    assert yanit.status_code == 200, yanit.text
    return yanit.json(), giden + isaretlenen


@uygulama_gerekir
def test_davet_pushu_engelleyene_gitmez(monkeypatch):
    govde, iz = _davet_gonder(
        monkeypatch, _davet_deposu("users/alici/blocked/dev-user"))
    assert govde == {"status": "ok", "sent": 0}
    assert iz == [], "push gönderildi ya da tekrar koruması işaretlendi"


@uygulama_gerekir
def test_davet_pushu_engel_yoksa_gider(monkeypatch):
    """Yukarıdaki testin eşi: aynı depo, engel kaydı yok → push gider.
    Böylece atlamanın sebebinin engel olduğu (sessiz saat, tercih ya da
    token değil) ölçülüyor."""
    govde, iz = _davet_gonder(monkeypatch, _davet_deposu(None))
    assert govde == {"status": "ok", "sent": 1}
    assert len(iz) == 2  # bir mesaj + bir tekrar koruması işareti


@uygulama_gerekir
def test_davet_pushu_gonderenin_kendi_engeline_bakmaz(monkeypatch):
    """Yön: GÖNDERENİN listesindeki alıcı pushu kesmez — o davetin
    sahibinin kendi kararı. Argümanlar ters çevrilirse bu test düşer —
    `sent: 1` şart, çünkü engelli yanıtı da `status: ok` (bkz.
    `test_engel_yaniti_engeli_ele_vermez`)."""
    govde, _ = _davet_gonder(
        monkeypatch, _davet_deposu("users/dev-user/blocked/alici"))
    assert govde == {"status": "ok", "sent": 1}


# --------------------------------------------------------------------------
# 4. /notify/reaction
# --------------------------------------------------------------------------

def _arkadas_deposu(engel_yolu: str | None) -> SahteFirestore:
    """KABUL EDİLMİŞ arkadaşlık + (isteğe bağlı) engel kaydı BİRLİKTE.

    Kural dağıtılmadan önce gerçekten oluşabilen hâl: eski pakette
    engelleyen davet kapısı yoktu; engellediğini yeniden davet edip
    arkadaş olan kullanıcının engel kaydı yerinde kalır.
    """
    depo = _davet_deposu(engel_yolu)
    depo.collection("users").document("alici").collection(
        "friends").document("dev-user").set({"status": "accepted"})
    depo.collection("users").document("dev-user").collection(
        "friends").document("alici").set({"status": "accepted"})
    return depo


_TEPKI = {"friend_uid": "alici", "reaction": "hug"}


@uygulama_gerekir
def test_tepki_pushu_engelleyene_gitmez(monkeypatch):
    govde, iz = _davet_gonder(
        monkeypatch, _arkadas_deposu("users/alici/blocked/dev-user"),
        yol="/api/v1/notify/reaction", govde=_TEPKI)
    assert govde == {"status": "ok", "sent": 0}
    assert iz == [], "push gönderildi ya da tekrar koruması işaretlendi"


@uygulama_gerekir
def test_tepki_pushu_engel_yoksa_gider(monkeypatch):
    """Eş test: aynı arkadaşlık, engel kaydı yok → push gider."""
    govde, iz = _davet_gonder(monkeypatch, _arkadas_deposu(None),
                              yol="/api/v1/notify/reaction", govde=_TEPKI)
    assert govde == {"status": "ok", "sent": 1}
    assert len(iz) == 2


@uygulama_gerekir
def test_tepki_pushu_gonderenin_kendi_engeline_bakmaz(monkeypatch):
    govde, _ = _davet_gonder(
        monkeypatch, _arkadas_deposu("users/dev-user/blocked/alici"),
        yol="/api/v1/notify/reaction", govde=_TEPKI)
    assert govde == {"status": "ok", "sent": 1}


@uygulama_gerekir
@pytest.mark.parametrize("yol, depo_kur, istek", [
    ("/api/v1/notify/invite", _davet_deposu, None),
    ("/api/v1/notify/reaction", _arkadas_deposu, _TEPKI),
])
def test_engel_yaniti_engeli_ele_vermez(monkeypatch, caplog, yol, depo_kur,
                                        istek):
    """Yanıtı alan ENGELLENEN göndericinin kendisi. `{"reason": "engelli"}`
    dönseydi "engellendiği ona bildirilmez" sözü protokol düzeyinde
    bozulurdu. Gövde, engel YOKKEN FCM'in mesajı teslim edemediği sıradan
    hâlle BİREBİR aynı olmalı; "engelli" ayrımı yalnız sunucu günlüğünde."""
    with caplog.at_level(logging.INFO):
        engelli, iz = _davet_gonder(
            monkeypatch, depo_kur("users/alici/blocked/dev-user"),
            yol=yol, govde=istek)
    assert iz == [], "engelliye push gitti ya da tekrar koruması işaretlendi"
    sirada, _ = _davet_gonder(monkeypatch, depo_kur(None), yol=yol,
                              govde=istek, teslim=False)
    assert engelli == sirada, (engelli, sirada)
    assert "engel" not in json.dumps(engelli)
    assert "engelli" in caplog.text, "ayrım sunucu günlüğünde de yok"


@uygulama_gerekir
@pytest.mark.parametrize("yol, depo_kur, istek", [
    ("/api/v1/notify/invite", _davet_deposu, None),
    ("/api/v1/notify/reaction", _arkadas_deposu, _TEPKI),
])
@pytest.mark.parametrize("hal", [
    {"atla": "sessiz-saat"},  # varsayılan sessiz saat 22-08
    {"atla": "token-yok"},
    {"zaten": True},
])
def test_engel_yan_kanal_yok_sirasi_atlamalarda(monkeypatch, yol, depo_kur,
                                               istek, hal):
    """Yan kanal: engel kapısı sıradan atlamaların ÖNÜNDE dursaydı, sıradan
    yol gece `skipped/sessiz-saat` dönerken engelli yol `ok/sent:0` dönerdi
    — engel tek çağrıyla ayırt edilirdi. Kapı gönderimden hemen önce
    durduğu için her sıradan atlamada iki yolun gövdesi birebir aynı."""
    engelli, iz = _davet_gonder(
        monkeypatch, depo_kur("users/alici/blocked/dev-user"),
        yol=yol, govde=istek, **hal)
    sirada, _ = _davet_gonder(monkeypatch, depo_kur(None), yol=yol,
                              govde=istek, **hal)
    assert engelli == sirada, (engelli, sirada)
    assert iz == []


# --------------------------------------------------------------------------
# 5. /contacts/match
# --------------------------------------------------------------------------

def _rehber_deposu(monkeypatch, ek: dict) -> None:
    docs = {
        "users/dev-user": {"contactMatch": True},
        "phoneHashes/h-deniz": {"uid": "u-deniz"},
        "users/u-deniz": {"contactMatch": True},
        "publicProfiles/u-deniz": {"displayName": "Deniz",
                                   "username": "deniz"},
        **ek,
    }
    depo = SahteFirestore(docs)
    monkeypatch.setattr("api.contacts.firestore_client.get_client",
                        lambda: depo)
    monkeypatch.setattr(config, "DEV_MODE", True)


def _eslesmeler() -> list:
    with TestClient(app) as client:
        yanit = client.post("/api/v1/contacts/match",
                            json={"hashes": ["h-deniz"]},
                            headers={"Authorization": "Bearer test"})
    assert yanit.status_code == 200, yanit.text
    return yanit.json()["matches"]


@uygulama_gerekir
def test_rehber_engelleyenin_kartini_engellenene_gostermez(monkeypatch):
    _rehber_deposu(monkeypatch, {"users/u-deniz/blocked/dev-user": {"at": 1}})
    assert _eslesmeler() == []


@uygulama_gerekir
def test_rehber_engel_yoksa_kart_doner(monkeypatch):
    _rehber_deposu(monkeypatch, {})
    assert [k["uid"] for k in _eslesmeler()] == ["u-deniz"]


@uygulama_gerekir
def test_rehber_cagiranin_kendi_engeli_karti_gizlemez(monkeypatch):
    """Koruma engelleyen içindir; engelleyenin kendi rehberinde kişi
    görünmeye devam eder (gizlense istemci onu 'uygulamada yok' sanıp
    davet önerirdi)."""
    _rehber_deposu(monkeypatch, {"users/dev-user/blocked/u-deniz": {"at": 1}})
    assert [k["uid"] for k in _eslesmeler()] == ["u-deniz"]
