"""Panelin Kullanıcı 360 cüzdan defteri (U16 şüpheci turu) — kaynak bekçisi.

NEDEN bekçi: U16 cüzdan defterine üç yeni şey yazdı ve panel üçünü de
yanlış gösteriyordu.

* `refund_reversal` (iade geri alındı, kredi GERİ geldi) `DEFTER`
  haritasında yoktu: satır ham tür adıyla ve İŞARETSİZ basılıyordu, yani
  cüzdana giren kredi yön taşımıyordu.
* `refund_link` bir hareket değil, iadeyi mağaza işlemine bağlayan iç
  işaret (`wallet.debit_refund`). Süzülmezse aynı iade 360'ta iki kez
  görünür — ikincisi tanınmayan türle.
* İade satırının `amount`ı PAKET ADEDİ; fiilen düşülen `debited`. Kullanıcı
  krediyi harcamışken gelen iade kelepçelenir (100'lük paketin iadesi 30
  düşmüş olabilir); adedi basmak düşmemiş krediyi düşmüş gösterir.
* (U16 son tur) Eşleşmeyen geri almanın notu cüzdan durumunu HAM adıyla
  basıyordu; `dusulmus_iade_yok` ölçülenden ("bu kimliği taşıyan iade
  kaydı yok") fazlasını söylüyor. Not artık webhook iziyle aynı dili
  kullanıyor.
* (U16 kapanış) Sistem sekmesi aynı durumu webhook izinin `durum`
  parametresinde HÂLÂ ham basıyordu. Sebep metni artık tek kopya:
  `sozluk.js` `GERI_ALMA_DURUMU` / `geriAlmaSebebi`; 360 notu ve denetim
  izi ayrıntısı (`parametreDegeri('durum', …)`) ikisi de oradan okur.

Panel bağımsız vanilla JS ve tarayıcıda koşan testi yok; davranış testi
`node` varsa üç yardımcıyı gerçekten çalıştırır, yoksa atlanır (Windows
makinesinde node kurulu olmayabilir). Kaynak bekçileri her makinede koşar.

Yorumlar eşleşmeden ÖNCE atılır (CLAUDE.md §5): yardımcıları ANLATAN yorum
bloğu `refund_link` ve `debited` diyor; atılmazsa kod satırı silinse bile
bekçi yeşil kalırdı.

Çalıştırma:  .venv/bin/python -m pytest tests/test_panel_defter.py -q
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

_PANEL = Path(__file__).resolve().parents[2] / "web" / "rytho-admin"
_KULLANICILAR = _PANEL / "gorunumler" / "kullanicilar.js"
_SOZLUK = _PANEL / "sozluk.js"
_SISTEM = _PANEL / "gorunumler" / "sistem.js"


def _yorumsuz(kaynak: str) -> str:
    """`/* */` ve `//` yorumlarını atar; dize içindeki `//` korunur.

    test_panel_ios_esigi'deki yürüyüşün aynısı (depo deseni: her bekçi
    kendi kopyasını taşıyor). Karakter karakter yürür: düzenli ifade dize
    sınırını bilmez ve `'https://…'` gibi bir dizeyi yorum sanırdı.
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


def _kod(yol: Path = _KULLANICILAR) -> str:
    return _yorumsuz(yol.read_text(encoding="utf-8"))


def _fonksiyon(kod: str, ad: str) -> str:
    """Modül düzeyindeki (iki boşluk girintili) fonksiyonun tam metni."""
    bas = kod.index(f"  function {ad}(")
    son = kod.index("\n  }\n", bas) + len("\n  }\n")
    return kod[bas:son]


def _defter_haritasi(kod: str) -> str:
    bas = kod.index("  var DEFTER = {")
    return kod[bas:kod.index("};", bas) + 2]


def _sebep_haritasi(kod: str) -> str:
    """Sebep haritası `sozluk.js`te (tek kopya) — `kod` o dosyanın
    yorumsuz metni olmalı."""
    bas = kod.index("  var GERI_ALMA_DURUMU = {")
    return kod[bas:kod.index("};", bas) + 2]


# ---------------------------------------------------------------------------
# Kaynak bekçileri — her makinede
# ---------------------------------------------------------------------------

def test_defter_haritasi_iade_geri_almayi_arti_kredi_tanir():
    harita = _defter_haritasi(_kod())
    assert re.search(r"refund_reversal:\s*\[\s*'altin'\s*,\s*'\+'\s*,",
                     harita), harita


def test_defterin_iki_gosterimi_de_suzgecten_gecer():
    """360'ta defteri basan İKİ yer var (zaman çizelgesi + Cüzdan defteri
    tablosu). Ham `d.ledger` yalnız süzgecin içinde okunmalı; üçüncü bir
    gösterim ham listeyi okursa `refund_link` geri gelir."""
    kod = _kod()
    suzgec = _fonksiyon(kod, "defterSatirlari")
    assert re.search(r"k\.type\s*!==\s*'refund_link'", suzgec), suzgec
    disarisi = kod.replace(suzgec, "")
    assert not re.search(r"\.ledger\b", disarisi), \
        "defter süzgeçsiz okunuyor"
    assert len(re.findall(r"defterSatirlari\(d\)", disarisi)) == 2


def test_kredi_sayisi_tek_yardimcidan_okunur():
    """İade satırında `amount` adet, `debited` düşülen. Kredi sayısını
    basan her yer `defterMiktari`ndan geçmeli; ham `k.amount` yalnız iki
    yardımcının içinde kalır."""
    kod = _kod()
    miktar = _fonksiyon(kod, "defterMiktari")
    assert re.search(
        r"k\.type\s*===\s*'refund'\s*&&\s*k\.debited\s*!=\s*null\s*\)\s*"
        r"return\s+Number\(k\.debited\)", miktar), miktar
    disarisi = kod.replace(miktar, "").replace(
        _fonksiyon(kod, "defterNotu"), "")
    assert not re.search(r"\bk\.amount\b", disarisi), \
        "defter satırının ham adedi yardımcı dışında basılıyor"
    # Zaman çizelgesi ve tablo hücresi (biçim + sıralama değeri).
    assert len(re.findall(r"defterMiktari\b", disarisi)) >= 3


def test_geri_alma_sebebi_her_cuzdan_durumunu_tanir():
    """Eşleşmeyen geri almanın notu durumu ÖLÇÜLENİN diliyle söyler; ham ad
    (`dusulmus_iade_yok` = "düşülmüş iade yok") ölçülenden fazlasını
    söylüyordu. Cüzdana yeni bir `GERI_ALMA_*` durumu eklenip haritaya
    girmezse ham adıyla basılır — bu bekçi onu yakalar. Durumlar
    modülden okunur, elle sayılmaz."""
    from core import wallet
    harita = _sebep_haritasi(_kod(_SOZLUK))
    anahtarlar = set(re.findall(r"^\s*(\w+)\s*:", harita, re.M))
    durumlar = {deger for ad, deger in vars(wallet).items()
                if ad.startswith("GERI_ALMA_") and isinstance(deger, str)}
    assert durumlar - {wallet.GERI_ALMA_ESLESTI} == anahtarlar


def test_geri_alma_sebebi_TEK_kopya_iki_gosterim_de_sozlukten():
    """360 defter notu ve Sistem sekmesindeki webhook izi aynı durumu
    basıyor. Harita bir dönem yalnız 360'ta yaşadı ve Sistem ham adı
    basıyordu (`dusulmus_iade_yok` — "düşülmüş iade yok", ölçülmemiş
    anlam). İkinci bir kopya ayrışır: 360 haritayı yerelde tutamaz, notu
    sözlüğün `geriAlmaSebebi`nden okur; sözlük `durum` parametresini
    adıyla ve değerini aynı yardımcıdan basar."""
    kullanicilar = _kod()
    assert "GERI_ALMA_" not in kullanicilar, \
        "360 sebep haritasının yerel kopyasını taşıyor"
    for durum in ("dusulmus_iade_yok", "olculemedi", "zaten_geri_alindi"):
        assert durum not in kullanicilar, durum
    assert re.search(r"S\(\)\.geriAlmaSebebi\(\s*k\.durum\s*\)",
                     _fonksiyon(kullanicilar, "defterNotu"))
    sozluk = _kod(_SOZLUK)
    parametre = sozluk[sozluk.index("  var PARAMETRE = {"):]
    parametre = parametre[:parametre.index("};")]
    assert re.search(r"\bdurum\s*:\s*'[^']+'", parametre), \
        "PARAMETRE'de `durum` adı yok"
    assert re.search(r"anahtar\s*===\s*'durum'\s*\)\s*return\s+"
                     r"geriAlmaSebebi\(",
                     _fonksiyon(sozluk, "parametreDegeri"))
    # Sistem'in denetim izi ayrıntısı değeri sözlükten geçirir (ham basmaz).
    assert "S().parametreDegeri(a, params[a])" in _kod(_SISTEM)


# ---------------------------------------------------------------------------
# Davranış — node varsa yardımcılar gerçekten koşturulur
# ---------------------------------------------------------------------------

_NODE = shutil.which("node")


@pytest.mark.skipif(_NODE is None, reason="node kurulu değil")
def test_yardimcilar_davranis():
    kod = _kod()
    betik = "\n".join([
        # Sözlük tarayıcıdaki gibi `window.RY`'ye kurulur; 360'ın `S()`
        # yardımcısı (kullanicilar.js) oradan okur.
        "var window = {};",
        _SOZLUK.read_text(encoding="utf-8"),
        "var RY = window.RY;",
        "function S() { return RY.sozluk; }",
        _defter_haritasi(kod),
        _fonksiyon(kod, "defterSatirlari"),
        _fonksiyon(kod, "defterMiktari"),
        _fonksiyon(kod, "defterNotu"),
        "var d = {ledger: ["
        " {id: 'refund-e1', type: 'refund', amount: 100, debited: 30},"
        " {id: 'iade-islem-T', type: 'refund_link', debited: 30},"
        " {id: 'refund-eski', type: 'refund', amount: 50},"
        " {id: 'reversal-e2', type: 'refund_reversal', amount: 30,"
        "  matched: true},"
        " {id: 'reversal-e3', type: 'refund_reversal', amount: 0,"
        "  matched: false, durum: 'dusulmus_iade_yok'},"
        " {id: 'reversal-e4', type: 'refund_reversal', amount: 0,"
        "  matched: false, durum: 'olculemedi'},"
        " {id: 'reversal-e5', type: 'refund_reversal', amount: 0,"
        "  matched: false, durum: 'yeni_durum'},"
        " {id: 'reversal-e6', type: 'refund_reversal', amount: 0,"
        "  matched: false, durum: 'toString'}]};",
        "var satirlar = defterSatirlari(d);",
        "console.log(JSON.stringify({",
        " kimlikler: satirlar.map(function (k) { return k.id; }),",
        " miktar: satirlar.map(defterMiktari),",
        " not: satirlar.map(defterNotu),",
        " isaret: DEFTER.refund_reversal[1],",
        # Sistem sekmesi: webhook izinin `durum` parametresi.
        " izAdi: S().parametreAdi('durum'),",
        " izDegeri: ['dusulmus_iade_yok', 'olculemedi', 'zaten_geri_alindi',"
        "   'yeni_durum', 'toString'].map(function (d) {"
        "     return S().parametreDegeri('durum', d); })}));",
    ])
    cikti = subprocess.run([_NODE, "-e", betik], capture_output=True,
                           text=True, timeout=30, check=True).stdout
    sonuc = json.loads(cikti)

    assert sonuc["kimlikler"] == ["refund-e1", "refund-eski", "reversal-e2",
                                  "reversal-e3", "reversal-e4", "reversal-e5",
                                  "reversal-e6"]
    # Fiilen düşülen 30; `debited` taşımayan eski satırda elde yalnız adet.
    assert sonuc["miktar"] == [30, 50, 30, 0, 0, 0, 0]
    assert sonuc["not"] == [
        "paket adedi 100", "", "",
        # Ölçülen: bu kimliği taşıyan iade kaydı yok — "düşülmedi" değil.
        "eşleşmedi, kredi yüklenmedi (bu işlem kimliğiyle iade kaydı yok)",
        "eşleşmedi, kredi yüklenmedi (iade kaydı aranamadı)",
        # Tanınmayan durum ham adıyla — iz kaybolmaz.
        "eşleşmedi, kredi yüklenmedi (yeni_durum)",
        # Nesne prototipindeki ad haritadan okunmaz (fonksiyon metni basılmaz).
        "eşleşmedi, kredi yüklenmedi (toString)"]
    assert sonuc["isaret"] == "+"
    # Denetim izi: ad Türkçe, değer 360 notuyla AYNI metin (tek kopya).
    assert sonuc["izAdi"] == "Eşleşmeme sebebi"
    assert sonuc["izDegeri"] == [
        "bu işlem kimliğiyle iade kaydı yok", "iade kaydı aranamadı",
        "bu iade zaten geri yüklenmiş", "yeni_durum", "toString"]
