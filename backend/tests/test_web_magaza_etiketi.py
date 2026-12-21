r"""Google Play'e giden her bağlantı Google Play'i ADIYLA anar — site geneli bekçi.

NEDEN (ölçüldü 2026-12-20, kaynaktan): ana sayfanın başlık ve altbilgi
düğmeleri, ortaklık sayfalarının altbilgisi ve `/r/` sayfası genel
"Uygulamayı indir" / "Get the app" diyordu ama yalnız Play'e gidiyordu;
aynı sayfada kahraman alanı ve mobil menü "Google Play'den indir" diyordu.
Altbilgi düğmesi telefonda da görünür (`rytho.css` yalnız başlıktakini
dar ekranda gizliyor). iPhone'da "indir"e dokunan kişi uygulamayı
kuramayacağını Play'in web sayfasında öğreniyordu: düğme hedefini
söylemiyordu.

Değişmez: `web/` altındaki HER HTML sayfasında `play.google.com`a giden
her `<a>`

* görünür metni boş değilse o metin "Google Play"i anar — JS koşmadan
  önce ve hiç koşmazsa ziyaretçinin gördüğü bu. Görünür metin genelken
  `aria-label` yetmez: gören kullanıcı yine hedefi bilmez ve erişilebilir
  ad görünür etiketi içermez (WCAG 2.5.3);
* görünür metni boşsa adını ya `aria-label`dan ya da sayfa betiğinden
  alır, ve betiğin o bağlantıya yazdığı HER etiket (sözlükteki her dil)
  bir mağazayı adıyla anar. Betik etiketlerinde "App Store" da kabul:
  `/r/` aynı düğmeyi iPhone dalında App Store'a çevirip etiketini birlikte
  yazıyor ve kaynak taraması hangi etiketin hangi adresle gittiğini
  bilemez — o eşleşme ancak sayfa koşturularak ölçülür. Burada tutulan,
  hiçbir etiketin GENEL kalmaması;
* betik bağlantıya (kimliğiyle) tanınmayan bir yoldan dokunursa — öğeyi
  bir işleve verir, kimliği dizide taşır, `append`/`+=` ile yazar — bekçi
  "çözülemedi" der ve KIRMIZI verir: okuyamadığı yazımı temiz saymaz.
  Kimliksiz seçiciyle (`querySelector('a.x')`) erişimi görmez.

Liste ELLE yazılmıyor: yeni bir sayfaya Play bağlantısı eklendiği gün
kendiliğinden kapsama girer.

Çalıştırma:
    .venv/bin/python -m pytest tests/test_web_magaza_etiketi.py -q
"""
from __future__ import annotations

import html as _html
import pathlib
import re

import pytest

_KOK = pathlib.Path(__file__).resolve().parents[2]
_WEB = _KOK / "web"

_PLAY = "Google Play"
_MAGAZALAR = ("Google Play", "App Store")


def _yorumsuz_html(metin: str) -> str:
    """HTML yorumları eşleşmeden ÖNCE atılır: bir düğmeyi ANLATAN yorum
    (`<!-- Tek mağaza düğmesi … -->`) bağlantı sayılmasın."""
    return re.sub(r"<!--.*?-->", " ", metin, flags=re.S)


def _js_yorumsuz(js: str) -> str:
    """Satır yorumları YALNIZ satır başından (dizedeki `https://` kesilmesin),
    sonra blok yorumları — `test_web_seo._r_sayfasi_kodu` ile aynı sıra."""
    js = re.sub(r"(?m)^[ \t]*//.*$", "", js)
    return re.sub(r"/\*.*?\*/", "", js, flags=re.S)


def _nitelik(nitelikler: str, ad: str) -> str | None:
    m = re.search(r"(?<![\w-])" + ad + r"""\s*=\s*(?:"([^"]*)"|'([^']*)')""",
                  nitelikler)
    return None if not m else _html.unescape(m.group(1) if m.group(1) is not None
                                             else m.group(2))


def _gorunur_metin(ic: str) -> str:
    """Etiketler atılır, `<img alt>` ad sayılır (rozet görseli için)."""
    altlar = " ".join(re.findall(r"""<img\b[^>]*\balt\s*=\s*"([^"]*)\"""", ic))
    duz = re.sub(r"<[^>]+>", " ", ic)
    return re.sub(r"\s+", " ", _html.unescape(duz + " " + altlar)).strip()


def _play_baglantilari(sayfa: str) -> list[dict]:
    sonuc = []
    for m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", _yorumsuz_html(sayfa), re.S):
        nit, ic = m.group(1), m.group(2)
        href = _nitelik(nit, "href") or ""
        if not re.match(r"https?://play\.google\.com/", href):
            continue
        sonuc.append({"id": _nitelik(nit, "id"), "aria": _nitelik(nit, "aria-label"),
                      "metin": _gorunur_metin(ic), "ham": m.group(0)[:90]})
    return sonuc


def _betik(sayfa: str) -> str:
    return "\n".join(_js_yorumsuz(b) for b in
                     re.findall(r"<script>(.*?)</script>", _yorumsuz_html(sayfa), re.S))


_DIZE = r"""(?:'((?:\\.|[^'\\])*)'|"((?:\\.|[^"\\])*)")"""


def _dize(m: re.Match, ilk: int) -> str:
    deger = m.group(ilk) if m.group(ilk) is not None else m.group(ilk + 1)
    return re.sub(r"\\(.)", r"\1", deger)


_DIZE_LITERALI = re.compile(r"""'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`""")

#: Etiket YAZAN üyeler: ifadesi çözülüp etiket listesine girer.
_ETIKET_YAZIMI = (
    re.compile(r"\s*\.\s*(?:textContent|innerText|innerHTML)\s*=(?!=)\s*([^;\n]+)"),
    re.compile(r"""\s*\.\s*setAttribute\(\s*['"]aria-label['"]\s*,\s*([^)]+)\)"""),
)
#: Etikete DOKUNMAYAN üyeler. Liste kapalı: adı değiştirebilen her şey
#: (`+=`, `append`, `insertAdjacentHTML`, `aria-labelledby`, `title`,
#: öğenin bir işleve verilmesi…) burada yok ve "çözülemedi" sayılır.
_ZARARSIZ = re.compile(r"""\s*\.\s*(?:
      (?:set|remove)Attribute\(\s*(['"])(?!aria-|title\1)[\w-]+\1
    | (?:get|has)Attribute\(
    | (?:textContent|innerText|innerHTML)\b(?!\s*\+?=(?!=))
    | (?:hidden|href)\s*=(?!=)
    | (?:classList|style|dataset)\b
    | (?:add|remove)EventListener\(
    | (?:focus|blur|click|scrollIntoView)\(
)""", re.X)


def _betik_etiketleri(betik: str, kimlik: str) -> list[str] | None:
    """Betiğin `#kimlik` öğesine yazdığı etiketler; tanınmayan bir yol
    varsa None ("çözülemedi").

    Öğeye erişim: `getElementById('x')`, `querySelector('#x')`, `el('x')`
    gibi yardımcılar ve bunlara bağlanan `var/let/const` takma adları.
    Öğeye her başvuru TANINAN bir üyeyle devam etmeli: etiket yazımı
    (`.textContent/.innerText/.innerHTML = …`, `setAttribute('aria-label', …)`)
    ya da `_ZARARSIZ`taki kapalı listeden biri. Öğe bir işleve verilir
    (`yaz(el('x'), t.indir)`), takma ad başka bir şeye geçer ya da kimlik
    dizesi erişim dışında geçerse (`['x'].forEach(…)`) yazım görünmez olur
    — o hâl None döner, sessiz yeşil değil. Yazılan ifade bir dize ya da
    `T.anahtar` biçimi olmalı; ikincisinde sayfadaki her `anahtar: '…'`
    değeri (her dil) döner.

    Tutmadığı: kimliksiz seçiciyle (`querySelector('a.magaza')`) yapılan
    erişim — kaynak taraması öğeyi kimliğinden tanır.
    """
    dizeler = [m.span() for m in _DIZE_LITERALI.finditer(betik)]

    def dizede(i: int) -> bool:
        return any(b < i < s for b, s in dizeler)

    erisim = re.compile(r"(?<![\w$.])(?:document\s*\.\s*)?[\w$]+\(\s*(['\"])#?"
                        + re.escape(kimlik) + r"\1\s*\)")
    erisimler = [m for m in erisim.finditer(betik) if not dizede(m.start())]
    for b, s in dizeler:
        icerik = re.sub(r"\\(.)", r"\1", betik[b + 1:s - 1])
        if icerik in (kimlik, "#" + kimlik) \
                and not any(m.start() < b < m.end() for m in erisimler):
            return None  # kimlik dizesi erişim dışında: öğe başka yoldan alınıyor

    baslar, adlar = [], set()
    for m in erisimler:
        tanim = re.search(r"(?:var|let|const)\s+([\w$]+)\s*=\s*$", betik[:m.start()])
        if tanim:
            adlar.add(tanim.group(1))  # takma adın tanımı, başvuru değil
        else:
            baslar.append(m.end())
    for ad in adlar:
        for m in re.finditer(r"(?<![\w$.])" + re.escape(ad) + r"(?![\w$])", betik):
            once, kalan = betik[:m.start()], betik[m.end():]
            if dizede(m.start()) or re.search(r"(?:var|let|const)\s+$", once):
                continue
            if re.search(r"[{,]\s*$", once) and re.match(r"\s*:", kalan):
                continue  # nesne anahtarı (`{ store: '…' }`), öğe değil
            baslar.append(m.end())

    ifadeler = []
    for son in baslar:
        kalan = betik[son:]
        yazim = next((d.match(kalan) for d in _ETIKET_YAZIMI if d.match(kalan)), None)
        if yazim:
            ifadeler.append(yazim.group(1).strip())
        elif not _ZARARSIZ.match(kalan):
            return None
    etiketler: list[str] = []
    for ifade in ifadeler:
        dz = re.fullmatch(_DIZE, ifade)
        anahtar = re.fullmatch(r"[\w$]+\.([\w$]+)", ifade)
        if dz:
            etiketler.append(_dize(dz, 1))
        elif anahtar:
            degerler = [_dize(m, 1) for m in re.finditer(
                r"(?<![\w$.])" + re.escape(anahtar.group(1)) + r"\s*:\s*" + _DIZE, betik)]
            if not degerler:
                return None
            etiketler += degerler
        else:
            return None
    return etiketler


def _ihlaller(sayfa: str) -> list[str]:
    """Sayfanın Play bağlantılarındaki ihlaller (boşsa temiz)."""
    betik = _betik(sayfa)
    sorun = []
    for b in _play_baglantilari(sayfa):
        # Betik etiketi statik metin DOLUYKEN de bakılır: `/r/` statik
        # metni betik koşunca üzerine yazıyordu — statik metni düzeltip
        # betiği unutan onarım yeşil kalmasın.
        etiketler = _betik_etiketleri(betik, b["id"]) if b["id"] else []
        cozulemedi = etiketler is None
        if cozulemedi:
            sorun.append(f"betiğin yazdığı etiket ifadesi çözülemedi (#{b['id']}) — "
                         f"bekçi kör kalmasın, ifadeyi `T.anahtar` ya da dize yaz: {b['ham']}")
            etiketler = []
        genel = [e for e in etiketler if not any(m in e for m in _MAGAZALAR)]
        if genel:
            sorun.append(f"betik #{b['id']}'ye mağazayı anmayan etiket yazıyor: {genel}")
        if b["aria"] is not None and _PLAY not in b["aria"]:
            sorun.append(f"aria-label {b['aria']!r} Google Play'i anmıyor: {b['ham']}")
        if b["metin"]:
            if _PLAY not in b["metin"]:
                sorun.append(f"görünür metin {b['metin']!r} Google Play'i anmıyor "
                             f"(aria-label görünür etiketin yerine geçmez): {b['ham']}")
        elif not (b["aria"] or etiketler or cozulemedi):
            sorun.append(f"boş bağlantının adı yok (aria-label de, betik etiketi de "
                         f"bulunamadı): {b['ham']}")
    return sorun


def _play_sayfalari() -> list[str]:
    return sorted(y.relative_to(_KOK).as_posix() for y in _WEB.rglob("*.html")
                  if _play_baglantilari(y.read_text(encoding="utf-8")))


_PLAY_SAYFALARI = _play_sayfalari()


def test_tarama_play_baglantilarini_buluyor():
    """Taban: dört ana sayfa ve ikisinin altbilgisi kapsamda. Yoksa "ihlal
    yok" tarama hiçbir bağlantı bulamadığı için de doğru çıkabilir."""
    for yol in ("web/index.html", "web/en/index.html",
                "web/ortaklik.html", "web/en/partners.html"):
        assert yol in _PLAY_SAYFALARI, f"{yol}: Play bağlantısı bulunamadı — bekçi kör"
    toplam = sum(len(_play_baglantilari((_KOK / y).read_text(encoding="utf-8")))
                 for y in _PLAY_SAYFALARI)
    assert toplam >= 10, f"site genelinde yalnız {toplam} Play bağlantısı bulundu"


@pytest.mark.parametrize("yol", _PLAY_SAYFALARI)
def test_play_baglantisi_google_play_i_adiyla_anar(yol: str):
    sorun = _ihlaller((_KOK / yol).read_text(encoding="utf-8"))
    assert not sorun, (
        f"{yol}: Play'e giden bağlantı hedefini söylemiyor — iPhone'daki "
        "ziyaretçi kuramayacağını mağaza sayfasında öğrenir:\n  " + "\n  ".join(sorun))


def test_bekcinin_DISI_var():
    """Geçenler: adlı düğme, ▶'li kısa biçim, rozet görseli, aria-label'lı
    boş bağlantı, sözlükten adlanan boş bağlantı (takma adla ve App Store
    dalıyla), yorumdaki bağlantı. Kalanlar: genel metin, aria-label'la
    örtülmüş genel metin, genel sözlük değeri, adsız boş bağlantı,
    çözülemeyen ifade."""
    p = 'href="https://play.google.com/store/apps/details?id=ai.rytho"'
    temiz = (f'<a class="buton" {p}>Google Play\'den indir</a>\n'
             f'<a {p}>▶ Google Play</a>\n'
             f'<a {p}><img src="r.png" alt="Get it on Google Play"></a>\n'
             f'<a {p} aria-label="Google Play\'den indir"></a>\n'
             f'<a id="s" {p}></a>\n<a id="m" {p}></a>\n'
             f'<!-- <a {p}>Uygulamayı indir</a> -->\n'
             "<script>\n// el('m').textContent = 'Uygulamayı indir';\n"
             "var T = { tr: { store: \"Google Play'den indir\", play: 'Google Play\\'den indir',"
             " ios: 'App Store’dan indir' }, en: { store: 'Get it on Google Play',"
             " play: 'Get it on Google Play', ios: 'Get it on the App Store' } }.tr;\n"
             "var s = document.getElementById('s'); s.textContent = T.store;\n"
             "el('m').textContent = T.play;\nel('m').textContent = T.ios;\n</script>")
    assert _ihlaller(temiz) == []
    assert len(_play_baglantilari(temiz)) == 6

    kirli = (f'<a {p}>Uygulamayı indir</a>\n'
             f'<a {p} aria-label="Google Play\'den indir">Get the app</a>\n'
             f'<a id="g" {p}></a>\n<a {p}></a>\n<a id="c" {p}></a>\n'
             f'<a id="u" {p}>Google Play\'den indir</a>\n'
             f'<a {p} aria-label="İndir"></a>\n'
             "<script>var t = { tr: { indir: 'Uygulamayı indir' },"
             " en: { indir: 'Get the app' } }.tr;\n"
             "el('g').textContent = t.indir;\n"
             "document.getElementById('c').textContent = etiket();\n"
             "el('u').textContent = t.indir;\n</script>")
    sorun = _ihlaller(kirli)
    assert len(sorun) == 7, sorun
    assert "Uygulamayı indir" in sorun[0] and "Get the app" in sorun[1]
    assert "['Uygulamayı indir', 'Get the app']" in sorun[2]
    assert "adı yok" in sorun[3] and "çözülemedi" in sorun[4]
    # Statik metni doğru, betiği genel: `/r/`nin eski hâli.
    assert "#u" in sorun[5] and "'İndir'" in sorun[6]


def test_taninmayan_yazim_cozulemedi_der():
    """Öğeye tanınmayan yoldan dokunan betik sessiz yeşil kalmaz: öğeyi bir
    işleve veren, takma adı işleve veren, kimliği dizi içinde taşıyan,
    `append`/`+=`/`aria-labelledby` ile adı değiştiren yazım "çözülemedi"
    der. Tanınan zararsız üyeler (href, hidden, classList, style, olay
    dinleyici) ve takma adın dize içinde ya da nesne anahtarı olarak
    geçmesi çözümü bozmaz."""
    p = 'href="https://play.google.com/store/apps/details?id=ai.rytho"'
    sozluk = "var t = { indir: 'Uygulamayı indir', store: 'Google Play' };\n"

    def sonuc(betik):
        return _ihlaller(f'<a id="y" {p}></a>\n<script>{sozluk}{betik}</script>')

    taninmayan = [
        "yaz(el('y'), t.indir);",
        "var y = el('y'); yaz(y, t.indir);",
        "['y'].forEach(function (k) { el(k).textContent = 'Uygulamayı indir'; });",
        "el('y').append('Uygulamayı indir');",
        "el('y').textContent += ' indir';",
        "el('y').setAttribute('aria-labelledby', 'z');",
        "el('y').insertAdjacentHTML('beforeend', t.indir);",
        "var y = document.querySelector('#y'); y.title = t.indir;",
    ]
    for betik in taninmayan:
        sorun = sonuc(betik)
        assert len(sorun) == 1 and "çözülemedi" in sorun[0], (betik, sorun)

    temiz = ("var y = document.getElementById('y');\n"
             "y.setAttribute('href', u); y.hidden = false; y.classList.add('x');\n"
             "y.style.display = ''; y.addEventListener('click', f);\n"
             "var s = 'y bir harf'; var o = { y: 1 };\n"
             "if (y.textContent === '') y.textContent = t.store;")
    assert _ihlaller(f'<a id="y" {p}></a>\n<script>{sozluk}{temiz}</script>') == []
    # Aynı temiz betik genel etiketle: çözülür ve genel diye kalır.
    sorun = sonuc(temiz.replace("t.store", "t.indir"))
    assert len(sorun) == 1 and "anmayan etiket" in sorun[0], sorun
