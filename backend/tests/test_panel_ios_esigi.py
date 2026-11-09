"""Panelin iOS zorunlu güncelleme eşiği (U29) — kaynak bekçisi.

NEDEN bekçi: panel bağımsız vanilla JS ve tarayıcıda koşan bir testi yok;
`/admin/min-build` ucunun iOS yolu ise yalnız gövdedeki `platform: "ios"`
ile seçiliyor. O alan düşerse iOS formu SESSİZCE Android eşiğini yazar:
sunucu 200 döner, toast "iOS eşiği yazıldı" der ve her Android kullanıcısı
kilitlenir (Android ve iOS aynı numara uzayında, B8). Tersi de aynı ağırlıkta:
Android formu `platform` taşırsa U29 öncesindeki tek yol değişmiş olur.

Yorumlar eşleşmeden ÖNCE atılır (CLAUDE.md §5): kuralı ANLATAN yorum bloğu
aynı dosyada `platform: 'ios'` diyor; atılmazsa kod satırı silinse bile
bekçi yeşil kalırdı.

Çalıştırma:  .venv/bin/python -m pytest tests/test_panel_ios_esigi.py -q
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from api.admin import MinBuildRequest

_SISTEM = (Path(__file__).resolve().parents[2]
           / "web" / "rytho-admin" / "gorunumler" / "sistem.js")


def _yorumsuz(kaynak: str) -> str:
    """`/* */` ve `//` yorumlarını atar; dize içindeki `//` (URL) korunur.

    Karakter karakter yürür: düzenli ifade dize sınırını bilmez ve
    `'https://…'` gibi bir dizeyi yorum sanıp satırın yarısını keserdi.
    """
    cikti: list[str] = []
    i, n = 0, len(kaynak)
    tirnak: str | None = None
    while i < n:
        c = kaynak[i]
        if tirnak:
            cikti.append(c)
            if c == "\\" and i + 1 < n:
                cikti.append(kaynak[i + 1])
                i += 2
                continue
            if c == tirnak:
                tirnak = None
            i += 1
            continue
        if c in "'\"`":
            tirnak = c
            cikti.append(c)
            i += 1
            continue
        if kaynak.startswith("/*", i):
            son = kaynak.find("*/", i + 2)
            i = n if son < 0 else son + 2
            cikti.append(" ")
            continue
        if kaynak.startswith("//", i):
            son = kaynak.find("\n", i)
            i = n if son < 0 else son
            continue
        cikti.append(c)
        i += 1
    return "".join(cikti)


def _kod() -> str:
    return _yorumsuz(_SISTEM.read_text(encoding="utf-8"))


def _esik_formu(kod: str) -> str:
    """`esikFormu` gövdesi: bir sonraki MODÜL düzeyindeki (iki boşluk
    girintili) fonksiyona kadar — içteki `function (v)` geri çağrıları
    bölmeyi kesmesin."""
    bas = kod.index("  function esikFormu(")
    son = kod.index("\n  function ", bas + 1)
    return kod[bas:son]


def test_yorum_ayiklayicisi_dizedeki_url_yi_korur_yorumu_atar():
    """Ayıklayıcının kendi DIŞI: yorumdaki işaret görünmez, dizedeki kalır."""
    ornek = ("var a = 'https://x/y'; // platform: 'ios'\n"
             "/* govde.platform = 'ios' */ var b = 1;")
    temiz = _yorumsuz(ornek)
    assert "'https://x/y'" in temiz
    assert "platform" not in temiz


def test_ios_formu_platformu_govdeye_koyar():
    form = _esik_formu(_kod())
    assert re.search(r"if \(iosMu\) govde\.platform = 'ios';", form), (
        "iOS formu gövdeye platform: 'ios' koymuyor — sunucu varsayılan "
        "(Android) eşiği yazar ve her Android kullanıcısı kilitlenir.")
    assert "RY.post('/api/v1/admin/min-build', govde)" in form


def test_android_formu_u29_oncesi_govdeyi_yollar():
    """Varsayılan form U29 öncesindeki gövdeyi BİREBİR yollar: platform
    alanı yalnız iOS koşuluna bağlı eklenir."""
    form = _esik_formu(_kod())
    assert "var govde = { min_build: yeni, reason: d.reason };" in form
    assert form.count("govde.platform") == 1, (
        "platform alanı koşulsuz ya da ikinci bir yerden ekleniyor")


def test_panel_ios_alanlarini_okur_ve_iki_form_kurar():
    kod = _kod()
    for alan in ("min_build_ios", "below_min_live_ios", "byBuildIos",
                 "minBuildIosReason"):
        assert alan in kod, f"panel {alan} alanını okumuyor"
    assert "esikFormu(kap, mb, builds, false)" in kod
    assert "esikFormu(kap, mb, builds, true)" in kod


def test_isletme_kurali_ekranda_ve_onayda():
    """Sunucu "App Store'da onaylı en yeni iOS paketi" kuralını ÖLÇEMEZ
    (K9 TestFlight paketini de 'görülmüş' sayar); kural operatörün önünde
    durmalı — formun yanında ve onay penceresinde."""
    kod = _kod()
    assert "paketinin üstüne çıkarılmaz" in kod, "dipnotta kural yok"
    form = _esik_formu(kod)
    assert "canlı ve onaylı değilse" in form, "onay penceresinde kural yok"


def test_panelin_yolladigi_platform_sunucunun_kapali_kumesinde():
    """Sözleşme: panelin 'ios'u sunucunun kapalı kümesinde; küme dışı
    değer 422 (operatör iOS sandığı eşiği Android'e yazmasın)."""
    assert MinBuildRequest(min_build=0, reason="abc", platform="ios").platform \
        == "ios"
    with pytest.raises(ValidationError):
        MinBuildRequest(min_build=0, reason="abc", platform="iso")
