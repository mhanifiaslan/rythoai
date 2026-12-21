"""Şikayet kuralını Firestore EMÜLATÖRÜNDE uygulamanın gerçek yazımıyla dener.

NEDEN var (sahip kararı E7 (3)(a), 2026-12-21): `infra/firestore.rules`
şikayet oluşturmayı beş alana kilitledi ve `createdAt`'i sunucu saatine
bağladı. Bekçiler (`backend/tests/test_sikayetler.py`) kuralın METNİNİ
okuyor; metnin gerçekten uygulamanın yazdığı belgeyi KABUL ettiğini hiçbir
şey ölçmüyordu. Kural uygulamanın belgesini reddederse kullanıcı yalnız
"gönderilemedi" görür ve şikayet hiç yazılmaz — panelde de iz kalmaz,
yani kusur ancak bu deneyle görünür.

Kabul denemesi `apps/mobile/lib/core/safety.dart` `submitReport`'un
yazdığını birebir taklit eder: `add()` (otomatik kimlik, yeni belge) ve
`createdAt` için `FieldValue.serverTimestamp()` — REST'te bu, belge
yokken (`currentDocument.exists = false`) yazılan bir `update` ile
`REQUEST_TIME` dönüşümüdür. Red denemeleri her biri TEK bir şeyi bozar;
biri kabul edilirse kuralın o kapısı çalışmıyordur.

Koşturma (dış ağa hiçbir istek gitmez, proje kimliği `demo-` önekli):

    firebase emulators:exec --only firestore --project demo-rytho "python -I tools/sikayet_kural_deneme.py"

ya da emülatör zaten açıksa `FIRESTORE_EMULATOR_HOST=127.0.0.1:8080`
ile doğrudan. Kural dosyası emülatöre `firebase.json`'dan
(`infra/firestore.rules`) yüklenir. Çıkış kodu 0 = bütün beklentiler
tuttu.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

_HOST = os.environ.get("FIRESTORE_EMULATOR_HOST", "")
# `demo-` önekli proje kimliği Firebase CLI'da çevrimdışı sayılır; yanlışlıkla
# gerçek projeye konuşma yolu yok. emulators:exec kimliği bu değişkene yazar.
_PROJE = os.environ.get("GCLOUD_PROJECT") or "demo-rytho"
_KOK = f"projects/{_PROJE}/databases/(default)/documents"


def _b64(veri: dict) -> str:
    ham = json.dumps(veri, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(ham).decode().rstrip("=")


def _jeton(uid: str) -> str:
    """İmzasız kimlik jetonu — emülatör imzayı denetlemez, `request.auth`
    yalnız bu yükten kurulur. Alanlar `@firebase/rules-unit-testing`in
    ürettiğiyle aynı; eksik alanla emülatör jetonu tanımayıp isteği
    kimliksiz sayabilir ve red denemeleri YANLIŞ sebeple geçer."""
    simdi = int(time.time())
    yuk = {
        "iss": f"https://securetoken.google.com/{_PROJE}",
        "aud": _PROJE, "iat": simdi, "exp": simdi + 3600,
        "auth_time": simdi, "sub": uid, "user_id": uid,
        "firebase": {"sign_in_provider": "custom", "identities": {}},
    }
    return f"{_b64({'alg': 'none', 'kid': 'fakekid', 'typ': 'JWT'})}.{_b64(yuk)}."


def _istek(yontem: str, yol: str, govde: dict | None, uid: str | None) -> int:
    url = f"http://{_HOST}/v1/{yol}"
    basliklar = {"Content-Type": "application/json"}
    if uid:
        basliklar["Authorization"] = f"Bearer {_jeton(uid)}"
    veri = json.dumps(govde).encode() if govde is not None else None
    istek = urllib.request.Request(url, data=veri, method=yontem,
                                   headers=basliklar)
    try:
        with urllib.request.urlopen(istek, timeout=10) as yanit:
            return yanit.status
    except urllib.error.HTTPError as hata:
        return hata.code


def _alan(deger) -> dict:
    if isinstance(deger, str):
        return {"stringValue": deger}
    if isinstance(deger, int):
        return {"integerValue": str(deger)}
    raise TypeError(deger)


def _sikayet_yaz(belge_id: str, alanlar: dict, uid: str | None,
                 sunucu_saati: bool = True) -> int:
    """`add()` + `serverTimestamp()`in REST karşılığı (bkz. modül başı)."""
    yazim: dict = {
        "update": {"name": f"{_KOK}/reports/{belge_id}",
                   "fields": {k: _alan(v) for k, v in alanlar.items()}},
        "currentDocument": {"exists": False},
    }
    if sunucu_saati:
        yazim["updateTransforms"] = [
            {"fieldPath": "createdAt", "setToServerValue": "REQUEST_TIME"}]
    return _istek("POST", f"{_KOK}:commit", {"writes": [yazim]}, uid)


def _uygulamanin_belgesi(uid: str) -> dict:
    # safety.dart submitReport: dört alan + sunucu saatli createdAt.
    # targetType bugün tek çağıranda 'user' (friends_screen.dart).
    return {"reporterId": uid, "targetType": "user",
            "targetId": "hedefKullanici123", "reason": "harassment"}


def main() -> int:
    if not _HOST:
        print("FIRESTORE_EMULATOR_HOST yok — emülatörsüz koşmaz "
              "(gerçek projeye yazmamak için bilerek).")
        return 2

    a = "denemeKullaniciA"
    denemeler: list[tuple[str, int, int]] = []

    def bekle(ad: str, beklenen: int, gelen: int) -> None:
        denemeler.append((ad, beklenen, gelen))

    bekle("uygulamanın gerçek yazımı KABUL", 200,
          _sikayet_yaz("kabul1", _uygulamanin_belgesi(a), a))

    fazla = dict(_uygulamanin_belgesi(a), status="resolved")
    bekle("altıncı alan (status) RED", 403, _sikayet_yaz("red1", fazla, a))

    istemci_saati = dict(_uygulamanin_belgesi(a), createdAt=1)
    bekle("istemci saatli createdAt RED", 403,
          _sikayet_yaz("red2", istemci_saati, a, sunucu_saati=False))

    baskasi = dict(_uygulamanin_belgesi(a), reporterId="baskaKullanici")
    bekle("başkası adına reporterId RED", 403,
          _sikayet_yaz("red3", baskasi, a))

    egik = dict(_uygulamanin_belgesi(a), targetId="kullanici/ic")
    bekle("hedef kimliğinde '/' RED", 403, _sikayet_yaz("red4", egik, a))

    uzun = dict(_uygulamanin_belgesi(a), targetId="x" * 129)
    bekle("129 karakterlik hedef kimliği RED", 403,
          _sikayet_yaz("red5", uzun, a))

    gonderi = dict(_uygulamanin_belgesi(a), targetType="post")
    bekle("targetType 'post' RED", 403, _sikayet_yaz("red6", gonderi, a))

    bekle("kimliksiz yazım RED", 403,
          _sikayet_yaz("red7", _uygulamanin_belgesi(a), None))

    bekle("şikayeti okuma RED", 403,
          _istek("GET", f"{_KOK}/reports/kabul1", None, a))

    bekle("reportReviews okuma RED", 403,
          _istek("GET", f"{_KOK}/reportReviews/kabul1", None, a))
    inceleme = {"writes": [{"update": {
        "name": f"{_KOK}/reportReviews/kabul1",
        "fields": {"status": _alan("resolved")}}}]}
    bekle("reportReviews yazma RED", 403,
          _istek("POST", f"{_KOK}:commit", inceleme, a))

    kusur = 0
    for ad, beklenen, gelen in denemeler:
        tuttu = beklenen == gelen
        kusur += not tuttu
        print(f"{'TUTTU ' if tuttu else 'TUTMADI'}  {ad}: "
              f"beklenen {beklenen}, gelen {gelen}")
    print(f"{len(denemeler) - kusur}/{len(denemeler)} beklenti tuttu.")
    return 1 if kusur else 0


if __name__ == "__main__":
    sys.exit(main())
