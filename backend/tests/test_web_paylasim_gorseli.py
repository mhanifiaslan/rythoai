r"""Paylaşım önizlemesi ve ana ekran ikonu — bağlantı kartı SESSİZ düşer.

NEDEN (WEB-04, 2026-12-20/21 site denetimi): hiçbir sayfada `og:image`,
`twitter:card` ya da `apple-touch-icon` yoktu; tek ikon SVG idi. `/i/`
(davet) ve `/r/` (ortak bağlantısı) WhatsApp/iMessage'da paylaşılmak için
var, ama önizleme kartları görselsiz düşüyordu. Bunu hiçbir şey kırmızı
göstermez: sayfa açılır, deploy yeşil, kart yalnız karşı tarafın ekranında
"boş" görünür.

Kapsam bir LİSTE değil bir DEĞİŞMEZ: `og:title` taşıyan her sayfa
paylaşılmak üzere kurulmuştur, o yüzden görseli, ölçüsü, dili ve ikonu da
tam olmak zorunda. Yarın eklenen bir paylaşım sayfası `og:title` yazıp
görseli unutursa burada kızarır. Search Console doğrulama dosyası `og:title`
taşımadığı için kendiliğinden dışarıda kalır (onun baytlarını
`test_web_seo` tutuyor).

Neden PNG, neden WebP DEĞİL
---------------------------
* `test_web_varlik_butcesi.test_her_webp_nin_ureticisi_ve_okuyucusu_var`
  diskteki her WebP'nin üretici aracın listesinde ve iki ana sayfadan
  birinin `<img>/<source>/preload`ında okunmasını istiyor; `<meta>` okuyucu
  sayılmıyor, yani WebP bir önizleme görseli o bekçiyi kırar.
* Önizleme çekicilerinin WebP'yi gösterip göstermediği ÖLÇÜLMEDİ (hosting
  deploy'u kilitli, canlı önizleme alınamıyor).
* JPEG de değil: `firebase.json`'daki `/assets/**/*.@(css|svg|png|webp|mp4)`
  önbellek kuralı `jpg` kapsamıyor; JPEG bir varlık hiçbir önbellek kararı
  almaz ve `test_web_hosting_basliklari` kızarır.

Neden mağazanın öne çıkan grafiği
---------------------------------
Görsel `store/play/feature-graphic-{tr,en}.png`'nin PİKSEL PİKSEL aynısı.
O grafik ekran yakalaması değil, `infra/magaza-gorselleri.py`'nin ÜRETTİĞİ
bir varlık (docs/store-launch.md "Mağaza görselleri"); sitedeki dosya onun
kopyası ve betik onu da kendisi yazıyor. Kopya kaynağıyla birlikte yenilenmez: marka değişip betik yeniden
koşulursa `store/play/` güncellenir, site eski kartı göstermeye devam
ederdi — bu bekçi o gün kızarır. Eşitlik BİREBİR, tolerans
yok: TR ile EN grafiğin ortalama piksel farkı yalnız 2,34/255 (iki dilde
yalnız alt satır farklı; 2026-12-21 açık zeminli tasarımda ölçüldü, aynı
günün ilk tasarımında 3,24, eskisinde 1,09), yani toleranslı bir karşılaştırma
TR sayfaya EN kartın konmasını ayırt edemezdi. Sayfanın dili `<html lang>`
ile okunur; `/i/` ve `/r/` gövdesini JS ile çevirse de önizleme
çekicisinin JS koşturduğuna dayanılmaz: statik HTML `lang="tr"` ve mevcut
`og:title`/`og:description`ları Türkçe, kart onlarla aynı dilde kalır.

Ölçü 1024×500 (≈2,05:1). Bir gün ayrı bir 1200×630 kart istenirse bu
bekçi bilerek kızarır: o bir sahip/marka kararıdır, sessiz bir değişiklik
değil. Çekicilerin bu oranı nasıl kırptığı ÖLÇÜLMEDİ.

`apple-touch-icon`
------------------
180×180 PNG, `store/play/app-icon-512.png`'den `sips -z 180 180` ile.
Kaynak zaten kare, saydamlıksız ve kenara kadar dolu; iOS köşe maskesini
kendisi uyguluyor. Köken kontrolü toleranslı (yeniden örnekleme farkı):
sips çıktısı ile Pillow LANCZOS küçültmesi arası 2,30/255; yanlış görsel
adayları 25 px kaymış ikon 31,1 / aynalanmış 47,0 / düz zemin 34,1 /
öne çıkan grafik 53,3 (ölçüldü 2026-12-21). Eşik 8 ikisinin arasında.

Yorumlar eşleşmeden ÖNCE atılır — bir şeyin YOKLUĞUNU arayan bekçi onu
ANLATAN yorumu görmemeli (CLAUDE.md §5). Kart etiketleri yalnız `<head>`
içinde sayılır: çekicilerin `<body>`'ye kaymış bir etiketi okuyup okumadığı
ÖLÇÜLMEDİ, o yüzden oraya kayan etiket "kart tam" saydırmaz, kızartır.
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import struct
import sys

import pytest

_KOK = pathlib.Path(__file__).resolve().parents[2]
_WEB = _KOK / "web"
_MAGAZA = _KOK / "store" / "play"


def _komsu(ad: str):
    """Kardeş test modülü — sabitler kopyalanmaz (test_web_yorum ile aynı yol)."""
    try:
        return __import__(ad)
    except ImportError:
        yol = pathlib.Path(__file__).with_name(f"{ad}.py")
        spec = importlib.util.spec_from_file_location(ad, yol)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[ad] = mod
        spec.loader.exec_module(mod)
        return mod


#: Kanonik kök, `test_web_seo._TABAN`'dan OKUNUR: iki kopya olsaydı ana
#: makine orada değiştiğinde bu bekçi eski ana makineyi istemeye devam
#: ederdi. Oradaki değer sonda eğik çizgi taşımıyor ("https://rytho.app");
#: `rstrip` ileride eklenirse de aynı kökü verir. `og:image` mutlak olmak
#: zorunda (Open Graph protokolü tam URL ister; göreli yolu hangi çekicinin
#: çözdüğü ölçülmedi).
_TABAN = _komsu("test_web_seo")._TABAN.rstrip("/")
_VARLIK_ONEKI = _TABAN + "/assets/"

#: `<html lang>` → `og:locale`. Sitede yalnız bu iki dil var; üçüncü bir
#: dil gelirse KeyError ile burada durur, sessizce geçmez.
_YEREL = {"tr": "tr_TR", "en": "en_US"}

#: Paylaşılmak üzere kurulduğu BİLİNEN sayfalar — tabandır, kapsam değil.
#: `og:title` arayan seçici bir gün bozulursa "sıfır sayfa, sıfır ihlal"
#: diye yeşil dönmesin.
_BILINEN = {"index.html", "en/index.html", "ortaklik.html",
            "en/partners.html", "i/index.html", "r/index.html"}

#: Önizleme çekicisinin okuyabildiği biçimler — dosyanın sihirli
#: baytlarından okunur, uzantıya güvenilmez.
_BICIM = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}

#: apple-touch-icon köken eşiği (0–255 ortalama mutlak fark) — docstring.
_IKON_ESIGI = 8.0


def _yorumsuz(metin: str) -> str:
    return re.sub(r"<!--.*?-->", " ", metin, flags=re.S)


def _bas(metin: str) -> str:
    """Yorumsuz belgenin `<head>` içi — kart etiketlerinin sayıldığı tek yer
    (modül başlığı)."""
    m = re.search(r"<head\b[^>]*>(.*?)</head>", _yorumsuz(metin), re.S | re.I)
    assert m, "sayfada <head> … </head> yok"
    return m.group(1)


def _kart_anahtari(anahtar: str) -> bool:
    return anahtar.startswith(("og:", "twitter:"))


def _nitelikler(govde: str) -> dict[str, str]:
    return dict(re.findall(r'([a-zA-Z:-]+)="([^"]*)"', govde))


def _metalar(metin: str) -> dict[str, list[str]]:
    """`property`/`name` → içerikler (liste: tekrar eden etiket görünsün)."""
    cikti: dict[str, list[str]] = {}
    for m in re.finditer(r"<meta\b([^>]*)>", _yorumsuz(metin)):
        n = _nitelikler(m.group(1))
        anahtar = n.get("property") or n.get("name")
        if anahtar and "content" in n:
            cikti.setdefault(anahtar, []).append(n["content"])
    return cikti


def _linkler(metin: str, rel: str) -> list[str]:
    return [n["href"] for m in re.finditer(r"<link\b([^>]*)>", _yorumsuz(metin))
            for n in [_nitelikler(m.group(1))]
            if n.get("rel") == rel and "href" in n]


def _dil(metin: str) -> str:
    m = re.search(r'<html\b[^>]*\blang="([^"]+)"', metin)
    assert m, "sayfada <html lang> yok"
    return m.group(1)


def _paylasim_sayfalari() -> dict[str, str]:
    """`og:title` taşıyan her sayfa: web'e göre yol → metin."""
    cikti = {}
    for p in sorted(_WEB.rglob("*.html")):
        metin = p.read_text(encoding="utf-8")
        if "og:title" in _metalar(metin):
            cikti[p.relative_to(_WEB).as_posix()] = metin
    return cikti


def _tek(metalar: dict[str, list[str]], anahtar: str, yol: str) -> str:
    degerler = metalar.get(anahtar, [])
    assert len(degerler) == 1, (
        f"{yol}: {anahtar} {len(degerler)} kez var — tam bir kez olmalı "
        f"(paylaşım kartı onu okur; yoksa kart görselsiz/eksik düşer, iki "
        f"tane varsa hangisinin seçildiği çekiciye kalır)")
    return degerler[0]


def _url_dosyasi(url: str) -> pathlib.Path:
    assert url.startswith(_TABAN + "/"), f"{url!r} kanonik kökte değil"
    yol = url[len(_TABAN):].split("?", 1)[0].split("#", 1)[0]
    return _WEB / yol.lstrip("/")


def _olcu(veri: bytes) -> tuple[int, int]:
    """(genişlik, yükseklik) — dosyanın kendi başlığından, Pillow'suz.

    PNG: IHDR her zaman ilk parça (imza + 4 bayt uzunluk + "IHDR").
    JPEG: ilk SOFn işaretine kadar parçalar atlanır.
    """
    if veri.startswith(_BICIM["image/png"]):
        assert veri[12:16] == b"IHDR", "PNG'nin ilk parçası IHDR değil"
        return struct.unpack(">II", veri[16:24])
    if veri.startswith(_BICIM["image/jpeg"]):
        i = 2
        while i < len(veri):
            isaret = veri[i + 1]
            uzunluk = struct.unpack(">H", veri[i + 2:i + 4])[0]
            if isaret in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                          0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                y, g = struct.unpack(">HH", veri[i + 5:i + 9])
                return g, y
            i += 2 + uzunluk
    raise AssertionError("ne PNG ne JPEG — önizleme çekicisi okuyamayabilir")


# ---------------------------------------------------------------------------
# (1) Kapsam tabanı
# ---------------------------------------------------------------------------

def test_paylasim_sayfasi_secicisi_kor_degil():
    bulunan = set(_paylasim_sayfalari())
    assert _BILINEN <= bulunan, (
        f"og:title seçicisi bilinen paylaşım sayfalarını bulamadı: "
        f"{sorted(_BILINEN - bulunan)} — seçici mi bozuldu, sayfa mı taşındı?")
    assert "googleb6af2cb19834337d.html" not in bulunan


# ---------------------------------------------------------------------------
# (2) og:title taşıyan her sayfa tam bir kart taşır
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("yol", sorted(_paylasim_sayfalari()))
def test_paylasim_karti_tam_ve_olcusu_dosyayla_ayni(yol: str):
    metin = _paylasim_sayfalari()[yol]
    m = _metalar(_bas(metin))

    # Kart etiketi head DIŞINDA olmamalı: seçici og:title'ı belgenin
    # tamamında arıyor, kart ise yalnız head'de sayılıyor — aradaki fark
    # body'ye kaymış etikettir.
    tum = _metalar(metin)
    kayan = sorted(k for k, v in tum.items()
                   if _kart_anahtari(k) and v != m.get(k))
    assert not kayan, f"{yol}: kart etiketi <head> dışında: {kayan}"
    assert (len(_linkler(metin, "apple-touch-icon"))
            == len(_linkler(_bas(metin), "apple-touch-icon"))), (
        f"{yol}: apple-touch-icon bağlantısı <head> dışında")
    _tek(m, "og:title", yol)

    url = _tek(m, "og:image", yol)
    assert url.startswith(_VARLIK_ONEKI), (
        f"{yol}: og:image {url!r} — mutlak ve kanonik ana makinede, "
        f"/assets/ altında olmalı")
    dosya = _url_dosyasi(url)
    assert dosya.is_file(), f"{yol}: og:image {url!r} web/ altında yok — kart 404 alır"
    veri = dosya.read_bytes()

    tur = _tek(m, "og:image:type", yol)
    assert tur in _BICIM, f"{yol}: og:image:type {tur!r} PNG/JPEG değil"
    assert veri.startswith(_BICIM[tur]), (
        f"{yol}: og:image:type {tur!r} ama dosya o biçimde değil")

    genislik, yukseklik = _olcu(veri)
    assert (_tek(m, "og:image:width", yol), _tek(m, "og:image:height", yol)) == (
        str(genislik), str(yukseklik)), (
        f"{yol}: og:image:width/height dosyanın gerçek ölçüsü "
        f"{genislik}×{yukseklik} ile tutmuyor — çekici kartı yanlış oranla kurar")

    tavan = _komsu("test_web_varlik_butcesi")._TEK_GORSEL_TAVAN
    assert len(veri) <= tavan, (
        f"{yol}: önizleme görseli {len(veri):,} B > {tavan:,} B — sitenin "
        f"tek görsel tavanı onun için de geçerli")

    assert _tek(m, "og:image:alt", yol).strip(), f"{yol}: og:image:alt boş"
    assert _tek(m, "og:site_name", yol) == "Rytho"
    assert _tek(m, "og:locale", yol) == _YEREL[_dil(metin)], (
        f"{yol}: og:locale <html lang={_dil(metin)!r}> ile tutmuyor")
    assert _tek(m, "twitter:card", yol) == "summary_large_image"

    ikonlar = _linkler(_bas(metin), "apple-touch-icon")
    assert len(ikonlar) == 1, f"{yol}: {len(ikonlar)} apple-touch-icon bağlantısı"
    assert ikonlar[0].startswith("/assets/") and (
        _WEB / ikonlar[0].lstrip("/")).is_file(), (
        f"{yol}: apple-touch-icon {ikonlar[0]!r} web/ altında yok")


# ---------------------------------------------------------------------------
# (3) Köken: görsel mağazanın güncel grafiği, sayfanın dilinde
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("yol", sorted(_paylasim_sayfalari()))
def test_onizleme_gorseli_sayfanin_dilindeki_magaza_grafigi(yol: str):
    from PIL import Image

    metin = _paylasim_sayfalari()[yol]
    dil = _dil(metin)
    kaynak = _MAGAZA / f"feature-graphic-{dil}.png"
    site = _url_dosyasi(_tek(_metalar(_bas(metin)), "og:image", yol))
    with Image.open(kaynak) as k, Image.open(site) as s:
        ayni = (k.size == s.size
                and k.convert("RGB").tobytes() == s.convert("RGB").tobytes())
    assert ayni, (
        f"{yol} (lang={dil}): og:image {site.relative_to(_KOK)} "
        f"{kaynak.relative_to(_KOK)} ile piksel piksel aynı değil — mağaza "
        f"grafiği yenilendi ve site kopyası bayat kaldı, ya da sayfaya öbür "
        f"dilin kartı kondu")


# ---------------------------------------------------------------------------
# (4) apple-touch-icon: 180×180 ve uygulamanın ikonu
# ---------------------------------------------------------------------------

def _ikon_dosyalari() -> list[str]:
    return sorted({h for metin in _paylasim_sayfalari().values()
                   for h in _linkler(_bas(metin), "apple-touch-icon")})


@pytest.mark.parametrize("href", _ikon_dosyalari())
def test_apple_touch_icon_180_ve_magaza_ikonundan(href: str):
    from PIL import Image, ImageChops, ImageStat

    veri = (_WEB / href.lstrip("/")).read_bytes()
    assert veri.startswith(_BICIM["image/png"]), f"{href} PNG değil"
    assert _olcu(veri) == (180, 180), (
        f"{href} {_olcu(veri)} — 180×180 iPhone'un @3x ana ekran ikonu "
        f"ölçüsü; başka ölçüyü iOS kendisi yeniden ölçekler")

    with Image.open(_MAGAZA / "app-icon-512.png") as k, \
            Image.open(_WEB / href.lstrip("/")) as s:
        beklenen = k.convert("RGB").resize((180, 180), Image.LANCZOS)
        fark = ImageChops.difference(beklenen, s.convert("RGB"))
        ortalama = sum(ImageStat.Stat(fark).mean) / 3
    assert ortalama <= _IKON_ESIGI, (
        f"{href}: store/play/app-icon-512.png'nin küçültülmüşünden "
        f"{ortalama:.1f}/255 uzak (eşik {_IKON_ESIGI}) — uygulama ikonu "
        f"değişti ve site kopyası bayat, ya da yanlış görsel kondu")


# ---------------------------------------------------------------------------
# Bekçinin DIŞI
# ---------------------------------------------------------------------------

def test_bekcinin_DISI_var():
    """Seçici yorumdaki etiketi görmez, çok satırlı etiketi görür, tekrar
    eden etiketi iki kez sayar; head kesiti body'ye kaymış etiketi dışarıda
    bırakır; ölçü okuyucu iki biçimi de doğru okur."""
    belge = ('<html><head>\n<meta property="og:title" content="a">\n'
             '<!-- </head> -->\n'
             '<link rel="apple-touch-icon" href="/x.png">\n</head>\n'
             '<body><meta name="twitter:card" content="b">'
             '<link rel="apple-touch-icon" href="/z.png"></body></html>')
    assert _metalar(_bas(belge)) == {"og:title": ["a"]}
    assert _linkler(_bas(belge), "apple-touch-icon") == ["/x.png"]
    assert _metalar(belge)["twitter:card"] == ["b"]

    ornek = ('<!-- <meta property="og:image" content="x"> -->\n'
             '<meta property="og:title" content="a">\n'
             '<meta property="og:description"\n      content="b">\n'
             '<meta content="c" property="og:image">\n'
             '<meta name="twitter:card" content="d">\n'
             '<meta name="twitter:card" content="e">\n'
             '<link rel="apple-touch-icon" href="/x.png">\n'
             '<link rel="icon" href="/y.svg">')
    m = _metalar(ornek)
    assert m == {"og:title": ["a"], "og:description": ["b"],
                 "og:image": ["c"], "twitter:card": ["d", "e"]}
    assert _linkler(ornek, "apple-touch-icon") == ["/x.png"]

    png = (_BICIM["image/png"] + b"\x00\x00\x00\x0dIHDR"
           + struct.pack(">II", 1024, 500) + b"\x08\x02\x00\x00\x00")
    assert _olcu(png) == (1024, 500)
    # APP0 parçası atlanır, SOF0'ın (yükseklik, genişlik) sırası çevrilir.
    jpeg = (b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", 4) + b"\x00\x00"
            + b"\xff\xc0" + struct.pack(">HBHH", 11, 8, 630, 1200) + b"\x00" * 6)
    assert _olcu(jpeg) == (1200, 630)
    with pytest.raises(AssertionError):
        _olcu(b"RIFF\x00\x00\x00\x00WEBPVP8 ")
