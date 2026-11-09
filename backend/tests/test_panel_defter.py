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

_KULLANICILAR = (Path(__file__).resolve().parents[2]
                 / "web" / "rytho-admin" / "gorunumler" / "kullanicilar.js")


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


def _kod() -> str:
    return _yorumsuz(_KULLANICILAR.read_text(encoding="utf-8"))


def _fonksiyon(kod: str, ad: str) -> str:
    """Modül düzeyindeki (iki boşluk girintili) fonksiyonun tam metni."""
    bas = kod.index(f"  function {ad}(")
    son = kod.index("\n  }\n", bas) + len("\n  }\n")
    return kod[bas:son]


def _defter_haritasi(kod: str) -> str:
    bas = kod.index("  var DEFTER = {")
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


# ---------------------------------------------------------------------------
# Davranış — node varsa yardımcılar gerçekten koşturulur
# ---------------------------------------------------------------------------

_NODE = shutil.which("node")


@pytest.mark.skipif(_NODE is None, reason="node kurulu değil")
def test_yardimcilar_davranis():
    kod = _kod()
    betik = "\n".join([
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
        "  matched: false, durum: 'dusulmus_iade_yok'}]};",
        "var satirlar = defterSatirlari(d);",
        "console.log(JSON.stringify({",
        " kimlikler: satirlar.map(function (k) { return k.id; }),",
        " miktar: satirlar.map(defterMiktari),",
        " not: satirlar.map(defterNotu),",
        " isaret: DEFTER.refund_reversal[1]}));",
    ])
    cikti = subprocess.run([_NODE, "-e", betik], capture_output=True,
                           text=True, timeout=30, check=True).stdout
    sonuc = json.loads(cikti)

    assert sonuc["kimlikler"] == ["refund-e1", "refund-eski", "reversal-e2",
                                  "reversal-e3"]
    # Fiilen düşülen 30; `debited` taşımayan eski satırda elde yalnız adet.
    assert sonuc["miktar"] == [30, 50, 30, 0]
    assert sonuc["not"] == ["paket adedi 100", "", "",
                            "eşleşmedi, kredi yüklenmedi "
                            "(dusulmus_iade_yok)"]
    assert sonuc["isaret"] == "+"
