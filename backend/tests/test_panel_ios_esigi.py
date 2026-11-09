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

U29 şüpheci turu ekleri: iOS formu yalnız sunucu iOS eşiğini tanıyorsa
kurulur ve yanıtta iOS alanı yoksa "yazıldı" denmez (eski sunucu `platform`u
atıp ANDROID eşiğini yazar); denetim izindeki "· iOS" başlığı; dikkat
zilinin "ölçülemedi" kalemi sayı yerine "—" basar.

Çalıştırma:  .venv/bin/python -m pytest tests/test_panel_ios_esigi.py -q
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from api.admin import MinBuildRequest

_PANEL = Path(__file__).resolve().parents[2] / "web" / "rytho-admin"
_SISTEM = _PANEL / "gorunumler" / "sistem.js"
_GENEL = _PANEL / "gorunumler" / "genel.js"
_APP = _PANEL / "app.js"
_SOZLUK = _PANEL / "sozluk.js"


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


def _kod(yol: Path = _SISTEM) -> str:
    return _yorumsuz(yol.read_text(encoding="utf-8"))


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


# ---------------------------------------------------------------------------
# U29 şüpheci turu
# ---------------------------------------------------------------------------

def test_ios_formu_yalniz_sunucu_ios_esigini_taniyorsa_kurulur():
    """Panel ve sunucu ayrı yayılıyor. U29 öncesi sunucu gövdedeki
    `platform`u SESSİZCE atar (pydantic varsayılanı, ölçüldü) ve aynı
    istekle ANDROID eşiğini yazar: iOS formundan yazılan 55, Play'de 55
    yokken her Android kullanıcısını kilitlerdi. Tanıma işareti GET
    yanıtındaki `min_build_ios`; yanıt yoksa (mb null) da kurulmaz."""
    kod = _kod()
    assert "var iosBilinir = !!mb && mb.min_build_ios != null;" in kod
    assert kod.count("esikFormu(kap, mb, builds, true)") == 1
    assert re.search(
        r"if \(iosBilinir\) \{\s*kap\.querySelector\('#esik-form-ios'\)"
        r"\.appendChild\(esikFormu\(kap, mb, builds, true\)\.el\);\s*"
        r"\} else \{", kod), (
        "iOS formu iosBilinir kapısının arkasında değil — eski sunucuda "
        "iOS formu Android eşiğini yazar")
    assert "eşiğini tanımıyor — önce backend" in kod, (
        "sunucu iOS eşiğini tanımıyorken dipnot yok")


def test_ios_yazim_yaniti_ios_alani_tasimiyorsa_basari_denmez():
    """Form kurulduktan sonra sunucu geri alınmış ya da trafik eski
    revizyona bölünmüş olabilir: yanıtta `min_build_ios` yoksa yazım büyük
    olasılıkla Android eşiğine gitti. Toast başarı DEĞİL hata der."""
    form = _esik_formu(_kod())
    eslesme = re.search(
        r"if \(iosMu && \(!res \|\| res\.min_build_ios == null\)\) \{"
        r"(?P<hata>[^}]*)\} else \{(?P<basari>[^}]*)\}", form)
    assert eslesme, "iOS yanıt denetimi yok"
    assert "'hata'" in eslesme["hata"]
    assert "'basari'" not in eslesme["hata"]
    assert "'basari'" in eslesme["basari"]
    assert form.count("'basari'") == 1, (
        "başarı toastı denetimin dışında ikinci bir yerde")


def test_denetim_izi_ios_esigi_basligi_platformu_soyler():
    """iOS ve Android eşiği AYNI eylemle (`config.min_build`) yazılır;
    ayırt edici tek şey parametredeki `platform`. Başlık onu söylemezse
    Genel'deki son işlemlerde iOS yazımı Android eşiği gibi okunur."""
    kod = _kod(_GENEL)
    assert re.search(
        r"if \(a === 'config\.min_build' && p\.platform\) baslik \+= "
        r"' · ' \+ S\(\)\.platformAdi\(p\.platform\);", kod), (
        "denetim izinde iOS eşiği başlığı platformu söylemiyor")


def test_dikkat_zili_olculemeyen_kalemi_sayi_yerine_tire_basar():
    """`belowMinUnmeasured` sunucudan `sayi: 1` + `olculemedi` ile gelir;
    o 1 kullanıcı sayısı DEĞİL. Zil de Genel de "—" basmalı, sözlükte de
    kalemin Türkçe adı olmalı (yoksa ham anahtar ekrana çıkar)."""
    sozluk = _kod(_SOZLUK)
    assert re.search(r"belowMinUnmeasured: \{ etiket: '[^']*ölçülemedi", sozluk)
    app_kod = _kod(_APP)
    assert "olculemedi: m.olculemedi === true" in app_kod
    assert "b.e(m.olculemedi ? '—' : b.sayi(m.sayi))" in app_kod
    assert app_kod.count("b.sayi(m.sayi)") == 1
    genel = _kod(_GENEL)
    assert ("function dikkatSayisi(b, m) { return m.olculemedi ? '—' : "
            "b.sayi(m.sayi); }") in genel
    assert genel.count("b.sayi(m.sayi)") == 1
    assert "b.sayi(ilk.sayi)" not in genel
    assert genel.count("dikkatSayisi(b, ") == 3   # tanım + liste + bant
    assert genel.count("olculemedi: m.olculemedi === true") == 2


def test_dipnot_kayitsiz_platformu_android_kaniti_sayar_der():
    """Varsayılan (Android) K9 platformu kaydedilmemiş profili kanıt sayar
    — bilerek (U29'a kadar sürüm aynası platform yazmıyordu). O dönemde
    iOS'ta açılan bir sürüm de platformsuz yazılmış olabilir; dipnot
    yalnız "iOS dışında bir cihazda" deseydi operatör Android eşiğinin
    yalnız Android'de görülen sürümle doğrulandığını sanardı. Sunucunun
    400 metniyle aynı cümle (test_admin_min_build)."""
    assert ("platformu kaydedilmemiş profiller ' + b.e(android) + "
            "' kanıtı sayılır") in _kod()
