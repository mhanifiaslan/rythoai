"""Kullanıcı listesi sorgu katmanı (AD4): arama aynası + süzgeç modu + imleç.

Değişmezler:
- Arama Türkçe normalize edilir ("İST" → "ist"): ayna alanında önek.
- İmleç sürekliliği: sayfalar çakışmaz, birleşimi tam listedir (iki mod).
- `activeSince` sıralamayı lastSeenDaily'ye, `belowBuild` appBuild'e
  ZORLAR; belowBuild başka süzgeçle YASAK; bilinmeyen sort/alan ValueError.
- `disabled` yalnız true süzer; alanı olmayan eski doküman "devre dışı
  değil"e düşmez ama süzgeçsiz listede görünür.
- Satırda fcmToken ASLA; limit 100'e kırpılır.
- `onboardingCompleted` satırda HER ZAMAN bool: alan hiç yazılmamışken ham
  `null` gidiyordu ve panelin `=== false` rozeti sessizce düşüyordu.
"""
from __future__ import annotations

import datetime as dt

import pytest

from _sahte_firestore import SahteFirestore
from services import admin_service, search_mirror

_SIMDI = dt.datetime.now(dt.timezone.utc)


def _kullanici(i: int, **ek):
    veri = {"displayName": f"Kişi {i}", "email": f"k{i}@ornek.com",
            "username": f"kisi{i}", "createdAt": _SIMDI - dt.timedelta(days=i),
            "lastSeenDaily": (_SIMDI - dt.timedelta(days=i)).date().isoformat(),
            "streakCount": i, "language": "tr", "platform": "android",
            "plan": "free", "appBuild": 30 + i, "fcmToken": f"GIZLI-{i}"}
    veri.update(ek)
    veri.update(search_mirror.compute(veri))
    return veri


@pytest.fixture()
def depo(monkeypatch):
    sahte = SahteFirestore()
    for i in range(1, 8):
        sahte.docs[f"users/u{i}"] = _kullanici(i)
    sahte.docs["users/u2"].update({"plan": "plus"})
    sahte.docs["users/u3"].update({"plan": "plus", "language": "en",
                                   "authDisabled": True})
    sahte.docs["users/u4"].update({"authDisabled": False})
    # Türkçe I tuzağı: "İstanbul" nameLower "istanbul", "Işık" → "ışık".
    sahte.docs["users/u5"].update({"displayName": "İstanbul Yılmaz"})
    sahte.docs["users/u5"].update(search_mirror.compute(sahte.docs["users/u5"]))
    sahte.docs["users/u6"].update({"displayName": "Işık Kaya"})
    sahte.docs["users/u6"].update(search_mirror.compute(sahte.docs["users/u6"]))
    monkeypatch.setattr(
        "services.admin_service.firestore_client.get_client", lambda: sahte)
    return sahte


def _tum_sayfalar(**params):
    uidler, imlec, tur = [], None, 0
    while True:
        sonuc = admin_service.list_users(cursor=imlec, **params)
        uidler.extend(s["uid"] for s in sonuc["users"])
        imlec = sonuc["nextCursor"]
        tur += 1
        if not imlec:
            return uidler, tur


# --- arama modu -------------------------------------------------------------

def test_arama_turkce_normalize(depo):
    assert [s["uid"] for s in admin_service.list_users(q="İST")["users"]] == ["u5"]
    assert [s["uid"] for s in admin_service.list_users(q="ıŞı")["users"]] == ["u6"]
    # I → ı: "Isik" ile "Işık" bulunmaz (noktasız I tutarlı); "ışık" bulunur.
    assert admin_service.list_users(q="isik")["users"] == []


def test_arama_alanlari_ve_mod(depo):
    eposta = admin_service.list_users(q="K3@", alan="eposta")
    assert eposta["mode"] == "search"
    assert [s["uid"] for s in eposta["users"]] == ["u3"]
    kadi = admin_service.list_users(q="kisi", alan="kullanici", limit=100)
    assert len(kadi["users"]) == 7
    with pytest.raises(ValueError):
        admin_service.list_users(q="x", alan="telefon")


def test_arama_esitlikler_sayfa_icinde(depo):
    sonuc = admin_service.list_users(q="kisi", alan="kullanici", plan="plus")
    assert sorted(s["uid"] for s in sonuc["users"]) == ["u2", "u3"]
    sonuc = admin_service.list_users(q="kisi", alan="kullanici", disabled=True)
    assert [s["uid"] for s in sonuc["users"]] == ["u3"]


def test_arama_imlec_surekliligi(depo):
    uidler, tur = _tum_sayfalar(q="kisi", alan="kullanici", limit=3)
    assert tur == 3
    assert len(uidler) == len(set(uidler)) == 7
    assert uidler == sorted(uidler)  # order_by(usernameLower) artan


# --- süzgeç modu -----------------------------------------------------------

def test_suzgec_esitlikleri(depo):
    plus = admin_service.list_users(plan="plus")
    assert plus["mode"] == "filter"
    assert [s["uid"] for s in plus["users"]] == ["u2", "u3"]  # createdAt desc
    en = admin_service.list_users(language="en")
    assert [s["uid"] for s in en["users"]] == ["u3"]
    devre_disi = admin_service.list_users(disabled=True)
    assert [s["uid"] for s in devre_disi["users"]] == ["u3"]
    # disabled=False süzgeç DEĞİLDİR: alanı olmayanlar da listede.
    assert len(admin_service.list_users(disabled=False)["users"]) == 7


def test_active_since_siralamayi_zorlar(depo):
    tarih = (_SIMDI - dt.timedelta(days=3)).date().isoformat()
    sonuc = admin_service.list_users(active_since=tarih, sort="streakCount")
    assert [s["uid"] for s in sonuc["users"]] == ["u1", "u2", "u3"]
    # lastSeenDaily DESC: u1 en yeni.
    assert sonuc["users"][0]["lastSeenDaily"] > sonuc["users"][-1]["lastSeenDaily"]


def test_below_build_zorlama_ve_yasak(depo):
    sonuc = admin_service.list_users(below_build=34)
    assert [s["uid"] for s in sonuc["users"]] == ["u3", "u2", "u1"]  # appBuild DESC
    with pytest.raises(ValueError):
        admin_service.list_users(below_build=34, plan="plus")
    with pytest.raises(ValueError):
        admin_service.list_users(below_build=34, disabled=True)
    with pytest.raises(ValueError):
        admin_service.list_users(sort="email")


def test_suzgec_imlec_surekliligi(depo):
    uidler, tur = _tum_sayfalar(sort="streakCount", limit=2)
    assert tur == 4
    assert uidler == ["u7", "u6", "u5", "u4", "u3", "u2", "u1"]
    uidler, _ = _tum_sayfalar(plan="plus", sort="createdAt", limit=1)
    assert uidler == ["u2", "u3"]


def test_bozuk_imlec_ve_limit(depo):
    with pytest.raises(ValueError):
        admin_service.list_users(cursor="bozuk!!")
    sonuc = admin_service.list_users(limit=999)
    assert len(sonuc["users"]) == 7  # 100'e kırpıldı, 7 var
    assert admin_service.LIST_LIMIT_MAX == 100


def test_satirda_jeton_yok(depo):
    for sonuc in (admin_service.list_users(),
                  admin_service.list_users(q="kisi", alan="kullanici")):
        duz = str(sonuc)
        assert "GIZLI" not in duz
        assert all("fcmToken" not in s and "hasPush" in s
                   and "authDisabled" in s for s in sonuc["users"])


def test_onboarding_yarim_satirda_false_doner(depo):
    """Panel rozeti `onboardingCompleted === false` arıyor (kullanicilar.js
    liste + 360). Alan yalnız onboarding'in SON adımında yazıldığı için akışı
    yarım bırakan kullanıcıda HİÇ yok ve satıra ham `null` gidiyordu: rozet
    sessizce yanmıyordu — oysa "kim takıldı" sorusunun cevabı tam o
    kullanıcı."""
    # Fikstür alanı hiç yazmıyor: "onboarding'i yarım bırakmış" durum bu.
    assert "onboardingCompleted" not in depo.docs["users/u1"]
    depo.docs["users/u2"]["onboardingCompleted"] = True
    satirlar = {s["uid"]: s for s in admin_service.list_users()["users"]}
    assert satirlar["u1"]["onboardingCompleted"] is False
    assert satirlar["u2"]["onboardingCompleted"] is True
    # Arama modu aynı satır kurucudan geçer.
    arama = admin_service.list_users(q="kisi1", alan="kullanici")["users"]
    assert [s["onboardingCompleted"] for s in arama] == [False]


# --- platform süzgeci: panelin `ios`u profildeki `iOS`u bulur ----------------

def test_ios_suzgeci_profildeki_iOS_yazimini_bulur(depo):
    """Panel `platform=ios` yolluyor; profilde istemcinin yazımı `iOS`
    duruyor (sürüm aynası yazar), U29 şüpheci turundan önceki `_claim`
    kayıtlarında ham `ios` olabilir. Tam eşitlik iOS süzgecini HER ZAMAN
    boş döndürüyordu.
    Süzgeç modu `in` ile iki yazımı da kapsar; Android eskisi gibi."""
    depo.docs["users/u2"].update({"platform": "iOS"})
    depo.docs["users/u4"].update({"platform": "ios"})
    ios = admin_service.list_users(platform="ios", limit=100)
    assert ios["mode"] == "filter"
    assert [s["uid"] for s in ios["users"]] == ["u2", "u4"]
    android = admin_service.list_users(platform="android", limit=100)
    assert [s["uid"] for s in android["users"]] == ["u1", "u3", "u5", "u6",
                                                    "u7"]
    # İmleçle sayfalama da iki yazımı birlikte yürür.
    uidler, _ = _tum_sayfalar(platform="ios", limit=1)
    assert uidler == ["u2", "u4"]


def test_ios_suzgeci_arama_modunda_da_iki_yazimi_kapsar(depo):
    depo.docs["users/u2"].update({"platform": "iOS"})
    depo.docs["users/u4"].update({"platform": "ios"})
    sonuc = admin_service.list_users(q="kisi", alan="kullanici",
                                     platform="ios", limit=100)
    assert sonuc["mode"] == "search"
    assert sorted(s["uid"] for s in sonuc["users"]) == ["u2", "u4"]
