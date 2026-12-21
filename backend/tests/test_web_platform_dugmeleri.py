r"""Mağaza düğmeleri ve süs glifleri — iki küçük sayfanın platform sözleşmesi.

NEDEN (ölçüldü 2026-12-20, kaynaktan):

* `/auth/action` şifre yenileme başarısında Play düğmesini HER platformda
  açıyordu. Play ne iPhone'a ne iPad'e kurabilir; şifresini orada yenileyen
  TestFlight kullanıcısının gördüğü tek düğme kuramayacağı bir mağazaydı.
* `/r/` mağaza bağlantısı Android dışında da (masaüstü, App Store kimliği
  yokken iPhone) Play'e gidiyor ama etiketi genel "Uygulamayı indir"di:
  düğme hedefini söylemiyordu.
* İki sayfanın süs glifleri (`.glyph`, `.big-glyph`) ekran okuyucuya
  "hilal ay", "bağlantı" diye okunuyordu; davet ve 404 sayfası aynı süsü
  zaten `aria-hidden` ile taşıyordu.

Bekçiler bir YAZIMI değil DEĞİŞMEZİ tutuyor, iki katmanda
(`test_panel_defter` deseni):

* Kaynak bekçileri HER makinede koşar, node istemez. PP8'in çekirdeği
  (Play düğmesi Apple mobilde görünmez) burada da tutulur: sayfanın kendi
  algılayıcısı ve kapı ifadesi küçük bir JS ifade değerlendiricisiyle
  cihaz cihaz HESAPLANIR. Değerlendiricinin okuyamadığı yazım (tanınmayan
  görünürlük yolu, desteklenmeyen ifade) KIRMIZI verir — bekçi susmaz.
* Davranış testleri sayfanın betiğini sahte bir DOM ve sahte bir Firebase
  ile uçtan uca KOŞTURUR (node): kipe göre akış, sekme başlığı, `/r/`
  etiketleri yalnız bunlarda görülür. node yoksa atlanırlar. Hosting'i
  dağıtan Windows makinesinde node'un kurulu olduğu ÖLÇÜLMEDİ; çekirdek
  değişmezin kaynak bekçisine de bağlanmasının sebebi bu.

Ağ YOK: Firebase, `sendBeacon` ve `fetch` sahtedir; sayfa hiçbir isteği
dışarı atamaz.

Çalıştırma:
    .venv/bin/python -m pytest tests/test_web_platform_dugmeleri.py -q
"""
from __future__ import annotations

import html.parser
import importlib.util
import itertools
import json
import pathlib
import re
import shutil
import subprocess
import sys
import unicodedata
from urllib.parse import urlparse

import pytest

_KOK = pathlib.Path(__file__).resolve().parents[2]
_WEB = _KOK / "web"
_AUTH = _WEB / "auth" / "action" / "index.html"
_R = _WEB / "r" / "index.html"

_NODE = shutil.which("node")
_NODE_YOK = pytest.mark.skipif(_NODE is None, reason="node kurulu değil")


def _honesty():
    """`test_honesty` modülü — yayındaki sayfa listesi oradan alınır,
    kopyalanmaz (tamlığını `test_yayindaki_her_sayfa_listede` kanıtlıyor)."""
    try:
        import test_honesty
        return test_honesty
    except ImportError:
        yol = pathlib.Path(__file__).with_name("test_honesty.py")
        spec = importlib.util.spec_from_file_location("test_honesty", yol)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["test_honesty"] = mod
        spec.loader.exec_module(mod)
        return mod


def _yorumsuz_html(metin: str) -> str:
    """Bir şeyin YOKLUĞUNU arayan bekçi, onu ANLATAN yorumu görmemeli
    (bu depoda iki kez patladı)."""
    return re.sub(r"<!--.*?-->", " ", metin, flags=re.S)


def _satir_ici_betik(metin: str) -> str:
    """Sayfanın TEK satır içi `<script>` bloğu (src'li olanlar ve yoruma
    alınmış blok sayılmaz)."""
    bloklar = re.findall(r"<script>(.*?)</script>", _yorumsuz_html(metin), re.S)
    assert len(bloklar) == 1, f"{len(bloklar)} satır içi betik bulundu"
    return bloklar[0]


class _Etiketci(html.parser.HTMLParser):
    """Nitelikleri tarayıcının okuduğu gibi okur: çift, tek tırnaklı ya da
    tırnaksız (`class='glyph'` de `class=glyph` de aynı sınıf). Yalnız çift
    tırnağı tanıyan bir okuyucu, nitelik başka tırnakla yazıldığı gün
    öğeyi görmez ve bekçi sessizce yeşil kalırdı."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.kayitlar: list[list] = []
        self._acik: list | None = None

    def handle_starttag(self, ad, nitelikler):
        d = {k: (v if v is not None else "") for k, v in nitelikler}
        self._acik = [ad, d, "", "hidden" in d]
        self.kayitlar.append(self._acik)

    def handle_endtag(self, ad):
        self._acik = None

    def handle_data(self, veri):
        if self._acik is not None:
            self._acik[2] += veri


def _etiketler(metin: str):
    """(ad, nitelikler, ilk metin parçası, `hidden` niteliği var mı)."""
    okuyucu = _Etiketci()
    okuyucu.feed(metin)
    okuyucu.close()
    for ad, nit, ilk, gizli in okuyucu.kayitlar:
        yield ad, nit, ilk.strip(), gizli


def _baslangic_durumu(metin: str) -> dict:
    """id'li her öğenin HTML'deki sınıfları, nitelikleri ve metni — sahte
    DOM sayfanın KENDİ başlangıç hâliyle kurulsun (ör. `store-link`in
    `hidden` sınıfıyla doğması da sınanan davranışın parçası)."""
    durum = {}
    for _ad, nit, ilk_metin, gizli in _etiketler(metin):
        if "id" not in nit:
            continue
        durum[nit["id"]] = {
            "siniflar": nit.get("class", "").split(),
            "nitelikler": {k: v for k, v in nit.items()
                           if k not in ("id", "class")},
            "metin": ilk_metin,
            "gizli": gizli,
        }
    return durum


# ---------------------------------------------------------------------------
# Süs glifleri ekran okuyucudan gizli
# ---------------------------------------------------------------------------

#: Kapanış etiketi olmayan öğeler — yığına girmez, ama üst öğeyi "alt
#: öğeli" yapar (`<a>▶<img alt=…></a>`in adı görseldedir, sembolde değil).
_BOS_OGELER = frozenset({"area", "base", "br", "col", "embed", "hr", "img",
                         "input", "link", "meta", "source", "track", "wbr"})


def _yalniz_sembol(metin: str) -> bool:
    """Boşluk dışındaki her karakter harf de rakam da değil (Unicode L/N
    dışı): ✦ ☾ 🌙 🔗 · ▶. Sınıf adına bakılmıyor — süsü süs yapan adı
    değil, ekran okuyucunun okuyacağı içerik."""
    dolu = [c for c in metin if not c.isspace()]
    return bool(dolu) and not any(
        unicodedata.category(c)[0] in "LN" for c in dolu)


class _GlifTarayici(html.parser.HTMLParser):
    """Metni yalnız sembolden oluşan YAPRAK öğeleri toplar ve ekran
    okuyucuya kapalı mı (kendisi ya da bir atası `aria-hidden="true"`)
    ya da açıkça adlandırılmış mı, onu kaydeder."""

    _ADLANABILIR = frozenset({"a", "button", "summary"})

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._yigin: list[dict] = []
        self.glifler: list[dict] = []

    def handle_starttag(self, ad, nitelikler):
        if self._yigin:
            self._yigin[-1]["alt_ogeli"] = True
        if ad in _BOS_OGELER:
            return
        d = {k: (v if v is not None else "") for k, v in nitelikler}
        ata_gizli = bool(self._yigin) and self._yigin[-1]["gizli"]
        self._yigin.append({
            "ad": ad, "nit": d, "metin": "", "alt_ogeli": False,
            "gizli": ata_gizli or d.get("aria-hidden") == "true"})

    def handle_startendtag(self, ad, nitelikler):
        if self._yigin:
            self._yigin[-1]["alt_ogeli"] = True

    def handle_data(self, veri):
        if self._yigin:
            self._yigin[-1]["metin"] += veri

    def handle_endtag(self, ad):
        for i in range(len(self._yigin) - 1, -1, -1):
            if self._yigin[i]["ad"] == ad:
                while len(self._yigin) > i:
                    self._kapat(self._yigin.pop())
                return

    def close(self):
        super().close()
        while self._yigin:
            self._kapat(self._yigin.pop())

    def _kapat(self, o: dict):
        if (o["ad"] in ("script", "style", "title") or o["alt_ogeli"]
                or not _yalniz_sembol(o["metin"])):
            return
        nit = o["nit"]
        # aria-label ancak adı okunan bir rolde işe yarar: sıradan bir
        # `<span aria-label>` çoğu ekran okuyucuda yine sembolü okutur.
        adli = bool(nit.get("aria-label", "").strip()) and (
            nit.get("role") == "img" or o["ad"] in self._ADLANABILIR)
        self.glifler.append({**o, "adli": adli})


def _adsiz_sus_glifleri(metin: str) -> list[str]:
    tarayici = _GlifTarayici()
    tarayici.feed(metin)
    tarayici.close()
    return [f"<{g['ad']} class=\"{g['nit'].get('class', '')}\">"
            f"{g['metin'].strip()}"
            for g in tarayici.glifler if not (g["gizli"] or g["adli"])]


@pytest.mark.parametrize("yol", _honesty().TestPazarlamaDili._SAYFALAR)
def test_sus_glifi_ekran_okuyucudan_gizli(yol: str):
    """Değişmez: metni YALNIZ sembolden oluşan (harf de rakam da taşımayan)
    yaprak öğe ekran okuyucuya kapalıdır — kendisi ya da bir atası
    `aria-hidden="true"` taşır — ya da `role="img"`/etkileşimli öğede
    `aria-label` ile adlandırılmıştır. Böyle bir öğe süstür: anlamı yanındaki
    başlık ya da marka metni taşır; açık kalırsa VoiceOver/TalkBack "hilal
    ay", "bağlantı", "dört köşeli yıldız" gibi anlamsız bir sembol adı okur.

    Öğe sınıfa göre değil İÇERİĞE göre bulunur (404'ün `.yildiz`ı da,
    `.glyph` de, ileride adı ne olursa olsun) ve nitelik tırnağı önemsizdir.
    Kapsam dışı: aynı metin düğümünde sözcüğün yanında duran sembol
    (`✦ Rytho`), alt öğeli kaplar ve betiğin sonradan yazdığı metin.
    Bir glif bir gün TEK BAŞINA bilgi taşırsa çözüm bu testi gevşetmek
    değil, ona `role="img"` ve bir `aria-label` vermek."""
    ihlal = _adsiz_sus_glifleri((_KOK / yol).read_text(encoding="utf-8"))
    assert not ihlal, (
        f"{yol}: ekran okuyucuya açık süs glifi (aria-hidden=\"true\" "
        "ya da role=\"img\" + aria-label yok):\n  " + "\n  ".join(ihlal))


def test_glif_bekcisinin_DISI_var():
    """Bu test olmasa "ihlal yok" iki sebeple doğru çıkabilirdi: sayfalar
    temiz olduğu için, ya da ayrıştırıcı hiçbir glifi bulamadığı için.
    Kalanlar: sınıf adı ne olursa olsun, tırnak ne olursa olsun, varlık
    referansıyla yazılmış sembol. Geçenler: kendisi ya da atası gizli,
    rolle adlandırılmış, harf/rakam taşıyan, alt öğeli, yorumdaki."""
    ornek = ('<div class="glyph">&#9790;</div>'
             "<div class='yildiz'>✦</div>"
             '<span class=avatar>🌙</span>'
             '<!-- <div class="glyph">✦</div> -->'
             '<div class="glyph" aria-hidden="true">✦</div>'
             '<p aria-hidden="true"><span>🔗</span></p>'
             '<span role="img" aria-label="Ay">☾</span>'
             '<span aria-label="Ay">☽</span>'
             '<div class="glyph">R</div><p>3</p>'
             '<a href="/">✦ <b>Rytho</b></a>'
             '<a href="/"><img src="r.png" alt="Rytho"> </a>')
    assert _adsiz_sus_glifleri(ornek) == [
        '<div class="glyph">☾', '<div class="yildiz">✦',
        '<span class="avatar">🌙', '<span class="">☽']


# ---------------------------------------------------------------------------
# Play'e giden bağlantı Play'i adıyla anar (JS'siz başlangıç hâli)
# ---------------------------------------------------------------------------

def _magazayi_aniyor(adres: str, etiket: str) -> bool:
    """Etiket, bağlantının gittiği mağazayı ADIYLA anıyor mu. Tanınmayan
    bir hedef BİLEREK yanlış: yeni bir mağaza eklenince bekçi ona da bir
    ad kuralı ister."""
    host = urlparse(adres or "").hostname
    if host == "play.google.com":
        return "Google Play" in etiket
    if host == "apps.apple.com":
        return "App Store" in etiket
    return False


@pytest.mark.parametrize("yol", [_AUTH, _R], ids=["auth-action", "r"])
def test_play_e_giden_statik_baglanti_ya_adini_tasir_ya_gizli_dogar(yol):
    """JS koşmadan önceki (ya da hiç koşmazsa) hâl. `/r/`de düğme görünür
    doğuyor, yani statik metni de mağazayı anmalı; `/auth/action`da metin
    JS'ten geliyor, o yüzden düğme gizli doğmalı — yoksa boş bir düğme
    görünür."""
    play = [(nit, ilk, gizli) for ad, nit, ilk, gizli in _etiketler(
        yol.read_text(encoding="utf-8"))
        if ad == "a" and urlparse(nit.get("href", "")).hostname
        == "play.google.com"]
    assert play, f"{yol}: Play bağlantısı bulunamadı (bekçi kör kalırdı)"
    for nit, ilk, gizli in play:
        gizli_dogar = gizli or "hidden" in nit.get("class", "").split()
        assert gizli_dogar or _magazayi_aniyor(nit["href"], ilk), (
            f"{yol}: Play'e giden görünür bağlantının etiketi {ilk!r} — "
            "hedef mağaza adıyla anılmalı")


# ---------------------------------------------------------------------------
# Sahte DOM — iki sayfanın betiği de bununla koşturulur
# ---------------------------------------------------------------------------

_DOM = r"""
function kur(BASLANGIC) {
  var elemanlar = {};
  function eleman(id) {
    if (elemanlar[id]) return elemanlar[id];
    var b = BASLANGIC[id] ||
      { siniflar: [], nitelikler: {}, metin: '', gizli: false };
    var siniflar = {};
    b.siniflar.forEach(function (c) { siniflar[c] = true; });
    var dinleyiciler = {};
    var e = {
      id: id, textContent: b.metin, value: '', type: 'password',
      disabled: false, hidden: b.gizli, style: {},
      nitelikler: Object.assign({}, b.nitelikler),
      classList: {
        toggle: function (c, zorla) {
          var acik = zorla === undefined ? !siniflar[c] : !!zorla;
          if (acik) siniflar[c] = true; else delete siniflar[c];
          return acik;
        },
        add: function () {
          Array.prototype.forEach.call(arguments,
            function (c) { siniflar[c] = true; });
        },
        remove: function () {
          Array.prototype.forEach.call(arguments,
            function (c) { delete siniflar[c]; });
        },
        contains: function (c) { return !!siniflar[c]; }
      },
      addEventListener: function (ad, f) {
        (dinleyiciler[ad] = dinleyiciler[ad] || []).push(f);
      },
      tetikle: function (ad, olay) {
        (dinleyiciler[ad] || []).forEach(function (f) { f(olay || {}); });
      },
      appendChild: function (c) { e.textContent += c.textContent || ''; },
      getAttribute: function (a) { return e.nitelikler[a]; },
      setAttribute: function (a, v) { e.nitelikler[a] = String(v); },
      focus: function () {}
    };
    elemanlar[id] = e;
    return e;
  }
  var belge = {
    title: '', documentElement: { lang: '' },
    getElementById: eleman,
    querySelectorAll: function () { return []; },
    createElement: function () { return { textContent: '' }; },
    createTextNode: function (s) { return { textContent: s }; }
  };
  // Sayfalardaki iki saklama yolu: `.hidden { display: none }` sınıfı ve
  // `hidden` niteliği.
  function gorunur(id) {
    var e = eleman(id);
    return !e.classList.contains('hidden') && !e.hidden;
  }
  return { belge: belge, eleman: eleman, gorunur: gorunur };
}
"""


def _node_kos(program: str):
    # stdin'den: Windows'ta komut satırı ~32K ile sınırlı ve betik + sahte
    # DOM ona yaklaşıyor. encoding açık: Windows'un varsayılanı cp1254.
    cikti = subprocess.run(
        [_NODE, "-"], input=program, capture_output=True,
        encoding="utf-8", timeout=60)
    assert cikti.returncode == 0, cikti.stderr
    return json.loads(cikti.stdout)


# Gerçek tarayıcıların gönderdiği biçimler. Apple mobil = Play'in kuramadığı
# cihaz; iPadOS 13+ Safari masaüstü UA'sı gönderdiği için onu platform ve
# dokunma noktası ayırır.
_UA_IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 "
              "Mobile/15E148 Safari/604.1")
_UA_IPHONE_CHROME = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS "
                     "X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
                     "CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1")
_UA_IPOD = ("Mozilla/5.0 (iPod touch; CPU iPhone OS 15_8 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.6 "
            "Mobile/15E148 Safari/604.1")
_UA_IPAD_ESKI = ("Mozilla/5.0 (iPad; CPU OS 12_5_7 like Mac OS X) "
                 "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/12.1.2 "
                 "Mobile/15E148 Safari/604.1")
_UA_MAC = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
           "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 "
           "Safari/605.1.15")
_UA_ANDROID = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")
_UA_WINDOWS = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
               "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 "
               "Safari/537.36")

#: ad -> (userAgent, platform, maxTouchPoints, Apple mobil mi)
_CIHAZLAR = {
    "iphone_safari": (_UA_IPHONE, "iPhone", 5, True),
    "iphone_chrome": (_UA_IPHONE_CHROME, "iPhone", 5, True),
    "ipod": (_UA_IPOD, "iPod", 5, True),
    "ipad_eski_ua": (_UA_IPAD_ESKI, "iPad", 5, True),
    "ipados_masaustu_ua": (_UA_MAC, "MacIntel", 5, True),
    "mac_safari": (_UA_MAC, "MacIntel", 0, False),
    "android_chrome": (_UA_ANDROID, "Linux armv81", 5, False),
    "windows_dokunmatik": (_UA_WINDOWS, "Win32", 10, False),
}

_DILLER = ("tr-TR", "en-US")


# ---------------------------------------------------------------------------
# Küçük JS ifade değerlendiricisi — node'suz kaynak bekçisi bununla HESAPLAR
# ---------------------------------------------------------------------------
#
# Kapsam bilerek dar: Play kapısını kuran türden ifadeler (`!`, `&&`, `||`,
# karşılaştırma, düzenli ifade `.test()`, birkaç dize yöntemi, `var`
# tanımları ve tek `return`lü `function`lar). Okuyamadığı her şeyde
# `_Cozulemez` fırlatır ve bu İHLAL sayılır: değerlendiricinin bilmediği bir
# yazım bekçiyi kör bırakmaz, kırmızı yapar.

class _Cozulemez(Exception):
    """Kaynak bekçisinin okuyamadığı yazım — sessizce geçmek yerine ihlal."""


_JS_SIMGE = re.compile(r"""\s*(?:
    (?P<regex>/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*)
  | (?P<sayi>\d+(?:\.\d+)?)
  | (?P<dize>'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*")
  | (?P<ad>[A-Za-z_$][\w$]*)
  | (?P<isl>===|!==|==|!=|>=|<=|&&|\|\||[!<>().,])
)""", re.X)


def _simgeler(ifade: str) -> list[tuple[str, str]]:
    sonuc, i = [], 0
    while ifade[i:].strip():
        m = _JS_SIMGE.match(ifade, i)
        if not m:
            raise _Cozulemez(f"tanınmayan yazım: {ifade[i:i + 40]!r}")
        sonuc.append((m.lastgroup, m.group(m.lastgroup)))
        i = m.end()
    return sonuc


def _js_dize(ic: str) -> str:
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(
        m.group(1), m.group(1)), ic)


class _Ayristirici:
    """JS öncelik sırasıyla: `||` < `&&` < eşitlik < ilişki < `!` < üye/çağrı."""

    _ESITLIK = ("===", "!==", "==", "!=")
    _ILISKI = (">=", "<=", ">", "<")
    _SABITLER = {"true": True, "false": False, "null": None,
                 "undefined": None}

    def __init__(self, ifade: str):
        self.s = _simgeler(ifade)
        self.i = 0

    def _bak(self):
        return self.s[self.i] if self.i < len(self.s) else (None, None)

    def _al(self, beklenen: str | None = None):
        tur, deger = self._bak()
        if tur is None or (beklenen is not None and deger != beklenen):
            raise _Cozulemez(f"beklenen {beklenen!r}, bulunan {deger!r}")
        self.i += 1
        return tur, deger

    def tum(self):
        d = self._veya()
        if self.i != len(self.s):
            raise _Cozulemez(f"ifade sonunda artık: {self._bak()[1]!r}")
        return d

    def _veya(self):
        d = self._ve()
        while self._bak() == ("isl", "||"):
            self._al()
            d = ("veya", d, self._ve())
        return d

    def _ve(self):
        d = self._esitlik()
        while self._bak() == ("isl", "&&"):
            self._al()
            d = ("ve", d, self._esitlik())
        return d

    def _esitlik(self):
        d = self._iliski()
        while self._bak()[0] == "isl" and self._bak()[1] in self._ESITLIK:
            d = ("kars", self._al()[1], d, self._iliski())
        return d

    def _iliski(self):
        d = self._tekli()
        while self._bak()[0] == "isl" and self._bak()[1] in self._ILISKI:
            d = ("kars", self._al()[1], d, self._tekli())
        return d

    def _tekli(self):
        if self._bak() == ("isl", "!"):
            self._al()
            return ("degil", self._tekli())
        return self._sonek()

    def _sonek(self):
        d = self._birincil()
        while True:
            if self._bak() == ("isl", "."):
                self._al()
                tur, ad = self._al()
                if tur != "ad":
                    raise _Cozulemez(f"`.` sonrası ad değil: {ad!r}")
                d = ("uye", d, ad)
            elif self._bak() == ("isl", "("):
                self._al()
                argumanlar = []
                if self._bak() != ("isl", ")"):
                    argumanlar.append(self._veya())
                    while self._bak() == ("isl", ","):
                        self._al()
                        argumanlar.append(self._veya())
                self._al(")")
                d = ("cagri", d, argumanlar)
            else:
                return d

    def _birincil(self):
        tur, deger = self._al()
        if (tur, deger) == ("isl", "("):
            d = self._veya()
            self._al(")")
            return d
        if tur == "sayi":
            return ("sabit", float(deger))
        if tur == "dize":
            return ("sabit", _js_dize(deger[1:-1]))
        if tur == "regex":
            son = deger.rindex("/")
            return ("regex", deger[1:son], deger[son + 1:])
        if tur == "ad":
            if deger in self._SABITLER:
                return ("sabit", self._SABITLER[deger])
            return ("ad", deger)
        raise _Cozulemez(f"beklenmeyen {deger!r}")


class _JsRegex:
    def __init__(self, govde: str, bayraklar: str):
        bayrak = 0
        for b in bayraklar:
            if b == "i":
                bayrak |= re.I
            elif b not in "gu":
                raise _Cozulemez(f"düzenli ifade bayrağı `{b}` desteklenmiyor")
        try:
            self.desen = re.compile(govde, bayrak)
        except re.error as hata:
            raise _Cozulemez(f"düzenli ifade okunamadı: /{govde}/ ({hata})")


def _dogru(d) -> bool:
    """JS doğruluğu: false, 0, '', null/undefined yanlış."""
    return not (d is None or d is False or d == ""
                or (type(d) is float and d == 0))


def _js_esit(a, b) -> bool:
    return (a is None and b is None) or (type(a) is type(b) and a == b)


def _karsilastir(op: str, a, b) -> bool:
    if op in ("===", "=="):
        return _js_esit(a, b)
    if op in ("!==", "!="):
        return not _js_esit(a, b)
    if a is None or b is None:
        return False  # undefined > 1 JS'te yanlış (NaN)
    if not (type(a) is type(b) and type(a) in (float, str)):
        raise _Cozulemez(f"karşılaştırma türü desteklenmiyor: {a!r} {op} {b!r}")
    return {">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[op]


def _kapanis(kaynak: str, ac: int) -> int:
    """`kaynak[ac]`teki parantezin eşi; dize içleri sayılmaz (`T` sözlüğünde
    '{email}' gibi süslü parantezli metin var)."""
    acan = kaynak[ac]
    kapayan = {"(": ")", "{": "}", "[": "]"}[acan]
    derin, i, tirnak = 0, ac, None
    while i < len(kaynak):
        c = kaynak[i]
        if tirnak:
            if c == "\\":
                i += 2
                continue
            if c == tirnak:
                tirnak = None
        elif c in "'\"`":
            tirnak = c
        elif c == acan:
            derin += 1
        elif c == kapayan:
            derin -= 1
            if derin == 0:
                return i
        i += 1
    raise _Cozulemez(f"kapanmayan {acan!r}")


def _ifade_sonu(kaynak: str, bas: int) -> str:
    """`bas`tan başlayan ifadenin metni: derinlik 0'daki `;`ya da
    kapsayan parantezin kapanışına kadar."""
    derin, i, tirnak = 0, bas, None
    while i < len(kaynak):
        c = kaynak[i]
        if tirnak:
            if c == "\\":
                i += 2
                continue
            if c == tirnak:
                tirnak = None
        elif c in "'\"`":
            tirnak = c
        elif c in "([{":
            derin += 1
        elif c in ")]}":
            if derin == 0:
                break
            derin -= 1
        elif c == ";" and derin == 0:
            break
        i += 1
    return kaynak[bas:i].strip()


def _dize_araliklari(kaynak: str) -> list[tuple[int, int]]:
    """Dize literallerinin (tırnaklar dahil) aralıkları. Bir takma ad dize
    İÇİNDE geçebilir ("Rytho servers never store it.") — o bir erişim değil."""
    araliklar, i, bas, tirnak = [], 0, 0, None
    while i < len(kaynak):
        c = kaynak[i]
        if tirnak:
            if c == "\\":
                i += 2
                continue
            if c == tirnak:
                araliklar.append((bas, i + 1))
                tirnak = None
        elif c in "'\"`":
            tirnak, bas = c, i
        i += 1
    return araliklar


def _js_yorumsuz(js: str) -> str:
    """Satır yorumları YALNIZ satır başından (dizedeki `https://` ya da
    düzenli ifade kesilmesin), sonra blok yorumları. Yorum atılmazsa
    kapıyı ANLATAN satır (`// Play düğmesi … store-link`) erişim sayılırdı."""
    js = re.sub(r"(?m)^[ \t]*//.*$", "", js)
    return re.sub(r"/\*.*?\*/", "", js, flags=re.S)


class _Betik:
    """Değerlendiricinin gördüğü betik: `function AD(…) {…}` bildirimleri
    ve `var/let/const AD = …` tanımları. Bir ad birden çok kez atanıyorsa
    değeri kaynaktan bilinemez — `_Cozulemez`."""

    def __init__(self, kaynak: str):
        self.kaynak = kaynak
        self.navigator: dict = {}
        self._yigin: set[str] = set()
        self.fonksiyonlar: dict[str, list] = {}
        for m in re.finditer(r"function\s+([\w$]+)\s*\(([^)]*)\)\s*\{", kaynak):
            son = _kapanis(kaynak, m.end() - 1)
            self.fonksiyonlar.setdefault(m.group(1), []).append(
                ([p.strip() for p in m.group(2).split(",") if p.strip()],
                 kaynak[m.end():son]))
        self.degiskenler: dict[str, list[str]] = {}
        for m in re.finditer(r"(?<![\w$.])(?:var|let|const)\s+([\w$]+)\s*=(?![=>])",
                             kaynak):
            self.degiskenler.setdefault(m.group(1), []).append(
                _ifade_sonu(kaynak, m.end()))

    def _atama_sayisi(self, ad: str) -> int:
        a = re.escape(ad)
        return len(re.findall(
            r"(?<![\w$.])" + a + r"\s*(?:[-+*/%|&]?=(?![=>])|\+\+|--)"
            r"|(?:\+\+|--)\s*" + a + r"(?![\w$])", self.kaynak))

    def ad(self, ad: str, yerel: dict):
        if ad in yerel:
            return yerel[ad]
        if ad == "navigator":
            return self.navigator
        if ad == "window":
            return {"navigator": self.navigator}
        tanimlar = self.degiskenler.get(ad)
        if not tanimlar:
            raise _Cozulemez(f"`{ad}` tanımı bulunamadı")
        if len(tanimlar) != 1 or self._atama_sayisi(ad) != 1:
            raise _Cozulemez(f"`{ad}` birden çok kez atanıyor — değeri "
                             "kaynaktan bilinemez")
        if ad in self._yigin:
            raise _Cozulemez(f"`{ad}` kendine dayanıyor")
        self._yigin.add(ad)
        try:
            return self.deger(_Ayristirici(tanimlar[0]).tum(), yerel)
        finally:
            self._yigin.discard(ad)

    def deger(self, d, yerel: dict):
        tur = d[0]
        if tur == "sabit":
            return d[1]
        if tur == "regex":
            return _JsRegex(d[1], d[2])
        if tur == "ad":
            return self.ad(d[1], yerel)
        if tur == "degil":
            return not _dogru(self.deger(d[1], yerel))
        if tur == "ve":
            a = self.deger(d[1], yerel)
            return self.deger(d[2], yerel) if _dogru(a) else a
        if tur == "veya":
            a = self.deger(d[1], yerel)
            return a if _dogru(a) else self.deger(d[2], yerel)
        if tur == "kars":
            return _karsilastir(d[1], self.deger(d[2], yerel),
                                self.deger(d[3], yerel))
        if tur == "uye":
            nesne = self.deger(d[1], yerel)
            if isinstance(nesne, dict):
                return nesne.get(d[2])
            if isinstance(nesne, str) and d[2] == "length":
                return float(len(nesne))
            raise _Cozulemez(f"`.{d[2]}` okunamıyor")
        if tur == "cagri":
            return self._cagir(d[1], [self.deger(a, yerel) for a in d[2]],
                               yerel)
        raise _Cozulemez(f"düğüm türü {tur}")

    def _cagir(self, cagrilan, argumanlar: list, yerel: dict):
        if cagrilan[0] == "uye":
            nesne, yontem = self.deger(cagrilan[1], yerel), cagrilan[2]
            if isinstance(nesne, _JsRegex) and yontem == "test" \
                    and len(argumanlar) == 1:
                metin = argumanlar[0]
                metin = "undefined" if metin is None else str(metin)
                return nesne.desen.search(metin) is not None
            if isinstance(nesne, str):
                if yontem in ("toLowerCase", "toUpperCase") and not argumanlar:
                    return nesne.lower() if yontem == "toLowerCase" \
                        else nesne.upper()
                if len(argumanlar) == 1 and isinstance(argumanlar[0], str):
                    a = argumanlar[0]
                    if yontem == "indexOf":
                        return float(nesne.find(a))
                    if yontem == "includes":
                        return a in nesne
                    if yontem == "startsWith":
                        return nesne.startswith(a)
                    if yontem == "endsWith":
                        return nesne.endswith(a)
            raise _Cozulemez(f"`.{yontem}()` desteklenmiyor")
        if cagrilan[0] == "ad":
            tanimlar = self.fonksiyonlar.get(cagrilan[1])
            if not tanimlar or len(tanimlar) != 1:
                raise _Cozulemez(f"`{cagrilan[1]}` işlevi tek ve bildirimli değil")
            parametreler, govde = tanimlar[0]
            m = re.fullmatch(r"\s*return\s+(.+?);?\s*", govde, re.S)
            if not m:
                raise _Cozulemez(f"`{cagrilan[1]}` gövdesi tek `return` değil")
            bagli = dict(zip(parametreler,
                             argumanlar + [None] * len(parametreler)))
            return self.deger(_Ayristirici(m.group(1)).tum(), bagli)
        raise _Cozulemez("çağrı çözülemedi")

    def kapsayan_parametreler(self, konum: int) -> list[str]:
        """`konum`u içeren en içteki işlevin parametreleri — bekçi onları
        her doğruluk değeriyle dener (`done(…, withStore)` her çağrı)."""
        en_ic, parametreler = None, []
        for m in re.finditer(r"function\s*[\w$]*\s*\(([^)]*)\)\s*\{",
                             self.kaynak):
            son = _kapanis(self.kaynak, m.end() - 1)
            if m.end() <= konum < son and (en_ic is None or m.end() > en_ic):
                en_ic = m.end()
                parametreler = [p.strip() for p in m.group(1).split(",")
                                if p.strip()]
        return parametreler


# ---------------------------------------------------------------------------
# /auth/action — Play'in Apple kapısı, node'suz KAYNAK bekçisi
# ---------------------------------------------------------------------------

def _gorunurluk_yazimlari(betik: str, kimlik: str) -> list[tuple[str, str, int]]:
    """`#kimlik`in görünürlüğünü değiştirebilen her yazım: (tür, gizli-
    ifadesi, konum). Tür `kosullu` (ifade `hidden` değerini verir) ya da
    `ac` (koşulsuz açar). Erişim `document.getElementById('kimlik')` ve
    ona bağlanan `var/let/const` takma adları. Etiket yazımı, `href`,
    `aria-label`, `getAttribute` ve `classList.add('hidden')` (kapatır)
    zararsız; öğeye TANINMAYAN herhangi bir dokunuş (başka bir işleve
    geçirmek, `className`, `style`, `querySelector('#…')`…) `_Cozulemez`."""
    erisim = (r"document\s*\.\s*getElementById\(\s*['\"]" + re.escape(kimlik)
              + r"['\"]\s*\)")
    tanim = r"(?:var|let|const)\s+([\w$]+)\s*=\s*"
    adlar = re.findall(tanim + erisim, betik)
    erisimler = [m.span() for m in re.finditer(erisim, betik)]
    for m in re.finditer(r"['\"`]#?" + re.escape(kimlik) + r"['\"`]", betik):
        if not any(b <= m.start() and m.end() <= s for b, s in erisimler):
            raise _Cozulemez(f"`{kimlik}`e tanınmayan yoldan erişiliyor: "
                             f"{betik[max(0, m.start() - 30):m.end() + 10]!r}")
    hedef = re.compile(r"(?<![\w$.])(?:" + "|".join(
        [erisim] + [re.escape(a) for a in adlar]) + r")(?![\w$])")
    dizeler = _dize_araliklari(betik)
    yazimlar = []
    for m in hedef.finditer(betik):
        if any(b < m.start() < s for b, s in dizeler):
            continue  # dize içindeki sözcük, erişim değil
        once, kalan = betik[:m.start()], betik[m.end():]
        if re.search(tanim + r"$", once) or re.search(
                r"(?:var|let|const)\s+$", once):
            continue  # takma adın tanımı
        if re.search(r"[{,]\s*$", once) and re.match(r"\s*:", kalan):
            continue  # nesne anahtarı (`T = { store: '…' }`), öğe değil
        if re.match(r"\s*\.\s*(?:textContent|innerText)\s*=(?!=)", kalan) \
                or re.match(r"""\s*\.\s*setAttribute\(\s*['"](?:href|aria-label)['"]""",
                            kalan) \
                or re.match(r"\s*\.\s*getAttribute\(", kalan) \
                or re.match(r"""\s*\.\s*classList\s*\.\s*add\(\s*['"]hidden['"]\s*\)""",
                            kalan):
            continue
        if re.match(r"""\s*\.\s*classList\s*\.\s*remove\(\s*['"]hidden['"]\s*\)""",
                    kalan):
            yazimlar.append(("ac", "", m.start()))
            continue
        ac = re.match(r"""\s*\.\s*classList\s*\.\s*toggle(\()\s*['"]hidden['"]\s*,""",
                      kalan)
        if ac:
            parantez = m.end() + ac.start(1)
            ifade = betik[m.end() + ac.end():_kapanis(betik, parantez)].strip()
            yazimlar.append(("kosullu", ifade, m.start()))
            continue
        atama = re.match(r"\s*\.\s*hidden\s*=(?![=>])", kalan)
        if atama:
            yazimlar.append(("kosullu", _ifade_sonu(betik, m.end() + atama.end()),
                             m.start()))
            continue
        raise _Cozulemez(f"`{kimlik}`in görünürlüğü tanınmayan yoldan "
                         f"değişebilir: {betik[m.start():m.end() + 50]!r}")
    return yazimlar


def _play_kapisi_ihlalleri(betik: str, kimlik: str) -> list[str]:
    """Değişmez: `#kimlik`i açabilen her yazım, Apple mobil sayılan HER
    cihazda, kapsayan işlevin HER parametre değerinde gizli bırakır; Apple
    dışındaki her cihazda en az bir yazım en az bir değerde açar."""
    betik = _js_yorumsuz(betik)
    try:
        b = _Betik(betik)
        yazimlar = _gorunurluk_yazimlari(betik, kimlik)
    except _Cozulemez as hata:
        return [f"çözülemedi: {hata}"]
    if not yazimlar:
        return [f"çözülemedi: `{kimlik}`i açan yazım bulunamadı — bekçi kör kalırdı"]
    ihlal = []
    for cihaz, (ua, platform, dokunma, apple) in _CIHAZLAR.items():
        b.navigator = {"userAgent": ua, "platform": platform,
                       "maxTouchPoints": float(dokunma), "language": "tr-TR"}
        acilir = False
        for tur, ifade, konum in yazimlar:
            if tur == "ac":
                gizliler = [False]
            else:
                parametreler = b.kapsayan_parametreler(konum)
                try:
                    agac = _Ayristirici(ifade).tum()
                    gizliler = [_dogru(b.deger(agac, dict(zip(parametreler, d))))
                                for d in itertools.product(
                                    (True, False), repeat=len(parametreler))]
                except _Cozulemez as hata:
                    return [f"çözülemedi: {hata}"]
            if apple and not all(gizliler):
                ihlal.append(f"{cihaz}: Play düğmesi açılabiliyor "
                             f"({ifade or 'koşulsuz açılış'})")
            acilir = acilir or not all(gizliler)
        if not apple and not acilir:
            ihlal.append(f"{cihaz}: Play düğmesi hiçbir çağrıda açılmıyor")
    return ihlal


def test_kaynakta_play_dugmesi_apple_mobilde_hicbir_cagrida_acilmaz():
    """PP8'in çekirdeği, node'suz (her makinede koşar). Değişmez: Play'e
    giden bağlantı GİZLİ doğar ve onu açabilen her yazım, Apple mobil
    sayılan sekiz cihaz tablosundaki her cihazda (iPhone Safari/Chrome,
    iPod, eski iPad UA, iPadOS masaüstü UA) kapsayan işlevin her parametre
    değerinde gizli bırakır; Android, Windows ve dokunmasız Mac'te en az
    bir değerde açar. Algılayıcı ve kapı ifadesi değerlendiriciyle
    HESAPLANIR — başka biçimde yazılmış doğru kapı yeşil kalır, okunamayan
    yazım kırmızı verir.

    Tutmadığı: `done()`un hangi kipte hangi değerle çağrıldığı ve DOM akışı
    — onlar node'lu `test_sifre_yenilenince_…` testinde."""
    metin = _AUTH.read_text(encoding="utf-8")
    play = [(nit, gizli) for ad, nit, _, gizli in _etiketler(metin)
            if ad == "a"
            and urlparse(nit.get("href", "")).hostname == "play.google.com"]
    assert play, "/auth/action: Play bağlantısı bulunamadı (bekçi kör kalırdı)"
    ihlal = []
    for nit, gizli in play:
        if not (gizli or "hidden" in nit.get("class", "").split()):
            ihlal.append(f"#{nit.get('id', '?')} görünür doğuyor — betik "
                         "koşmadan Apple'da da görünür")
        if "id" not in nit:
            ihlal.append("kimliksiz Play bağlantısı — betik onu kapıya bağlayamaz")
            continue
        ihlal += _play_kapisi_ihlalleri(_satir_ici_betik(metin), nit["id"])
    assert not ihlal, "\n".join(ihlal)


_KAPI_SATIRI = "store.classList.toggle('hidden', !(withStore && playGosterilir));\n"
_KAPI_ORNEGI = r"""
    var T = { store: "Google Play'den indir" };
    function appleMobil(ua, platform, dokunmaNoktasi) {
      return /iPhone|iPad|iPod/.test(ua) ||
        (platform === 'MacIntel' && dokunmaNoktasi > 1);
    }
    var playGosterilir = !appleMobil(navigator.userAgent || '',
      navigator.platform || '', navigator.maxTouchPoints || 0);
    function done(title, body, withStore) {
      // document.getElementById('s').classList.remove('hidden') — yorum
      var store = document.getElementById('s');
      store.textContent = T.store;
      """ + _KAPI_SATIRI + r"""    }
"""


def test_kaynak_kapi_bekcisinin_DISI_var():
    """Değerlendirici ve erişim taraması bilinen girdilerle sınanır: doğru
    kapı ve BAŞKA biçimde yazılmış doğru kapı geçer, yorumdaki açılış
    sayılmaz; sökülen kapı, düşen iPad/iPadOS dalı, herkesi Apple sayan
    algılayıcı, koşulsuz açılış ve okunamayan yazımlar kalır."""
    def ihlal(yerine=None, ek=""):
        betik = _KAPI_ORNEGI
        if yerine:
            assert betik.count(yerine[0]) == 1, yerine[0]
            betik = betik.replace(*yerine)
        if ek:
            betik = betik.replace(_KAPI_SATIRI, _KAPI_SATIRI + ek)
        return _play_kapisi_ihlalleri(betik, "s")

    def cihazlar(sonuc):
        return sorted({s.split(":")[0] for s in sonuc})

    assert ihlal() == []
    baska_bicim = (r"""
    var apple = /iP(?:hone|ad|od)/.test(navigator.userAgent) ||
      navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1;
    function done(a, b, magazali) {
      var el = document.getElementById('s');
      el.hidden = apple || !magazali;
    }
""")
    assert _play_kapisi_ihlalleri(baska_bicim, "s") == []

    apple = sorted(c for c, v in _CIHAZLAR.items() if v[3])
    assert cihazlar(ihlal(("!(withStore && playGosterilir)", "!withStore"))) == apple
    assert cihazlar(ihlal(("/iPhone|iPad|iPod/", "/iPhone|iPod/"))) == ["ipad_eski_ua"]
    assert cihazlar(ihlal(("(platform === 'MacIntel' && dokunmaNoktasi > 1)",
                           "false"))) == ["ipados_masaustu_ua"]
    assert cihazlar(ihlal(("/iPhone|iPad|iPod/.test(ua)", "true"))) == sorted(
        c for c, v in _CIHAZLAR.items() if not v[3])
    assert cihazlar(ihlal(ek="      store.classList.remove('hidden');\n")) == apple
    for okunamaz in ("      store.className = 'buton';\n",
                     "      goster(store);\n",
                     "      document.querySelector('#s').hidden = false;\n",
                     "      playGosterilir = true;\n"):
        sonuc = ihlal(ek=okunamaz)
        assert len(sonuc) == 1 and sonuc[0].startswith("çözülemedi"), (okunamaz, sonuc)
    sonuc = ihlal(("/iPhone|iPad|iPod/.test(ua)", "/iPhone|iPad|iPod/.exec(ua)"))
    assert len(sonuc) == 1 and sonuc[0].startswith("çözülemedi"), sonuc
    sonuc = _play_kapisi_ihlalleri("var x = 1;", "s")
    assert len(sonuc) == 1 and "bulunamadı" in sonuc[0], sonuc


# ---------------------------------------------------------------------------
# /auth/action — Play yalnız Apple mobil DIŞINDA (node'lu davranış testi)
# ---------------------------------------------------------------------------

_AUTH_KOSUCU = _DOM + r"""
var SENARYOLAR = @@SENARYOLAR@@;
var BASLANGIC = @@BASLANGIC@@;
function sayfayiKos(document, navigator, window, firebase) {
@@SAYFA@@
;return T;
}
function bekle() { return new Promise(function (r) { setTimeout(r, 0); }); }
async function kos(o) {
  var dom = kur(BASLANGIC);
  var kimlik = {
    verifyPasswordResetCode: function () {
      return Promise.resolve('kisi@ornek.test');
    },
    confirmPasswordReset: function () { return Promise.resolve(); },
    applyActionCode: function () { return Promise.resolve(); }
  };
  var T = sayfayiKos(dom.belge,
    { userAgent: o.ua, platform: o.platform, maxTouchPoints: o.dokunma,
      language: o.dil },
    { location: { search: o.arama } },
    { auth: function () { return kimlik; } });
  await bekle();
  if (o.gonder) {
    var p1 = dom.eleman('pw1'), p2 = dom.eleman('pw2');
    p1.value = p2.value = 'yildiz-2026';
    p1.tetikle('input');
    dom.eleman('reset-form').tetikle('submit',
      { preventDefault: function () {} });
    await bekle();
  }
  var magaza = dom.eleman('store-link');
  return {
    durum: ['state-loading', 'state-form', 'state-done', 'state-invalid']
      .filter(dom.gorunur),
    playGorunur: dom.gorunur('state-done') && dom.gorunur('store-link'),
    playAdresi: magaza.getAttribute('href'),
    playMetni: magaza.textContent,
    govde: dom.eleman('done-body').textContent,
    baslik: dom.belge.title,
    T: T
  };
}
(async function () {
  var sonuclar = [];
  for (var i = 0; i < SENARYOLAR.length; i++) {
    sonuclar.push(await kos(SENARYOLAR[i]));
  }
  console.log(JSON.stringify(sonuclar));
})().catch(function (h) { console.error((h && h.stack) || h); process.exit(1); });
"""


def _auth_kos(senaryolar: list[dict]) -> list[dict]:
    metin = _AUTH.read_text(encoding="utf-8")
    program = (_AUTH_KOSUCU
               .replace("@@SENARYOLAR@@", json.dumps(senaryolar))
               .replace("@@BASLANGIC@@", json.dumps(_baslangic_durumu(metin)))
               .replace("@@SAYFA@@", _satir_ici_betik(metin)))
    return _node_kos(program)


def _cihaz_senaryosu(cihaz: str, dil: str, arama: str, gonder: bool) -> dict:
    ua, platform, dokunma, _ = _CIHAZLAR[cihaz]
    return {"ua": ua, "platform": platform, "dokunma": dokunma, "dil": dil,
            "arama": arama, "gonder": gonder, "ad": f"{cihaz}/{dil}"}


@_NODE_YOK
def test_sifre_yenilenince_play_yalniz_apple_mobil_DISINDA_gorunur():
    """Değişmez: başarılı şifre yenilemede Play düğmesi görünür ⇔ cihaz
    Apple mobil DEĞİL. Görünürse etiketi Play'i adıyla anar. Apple mobilde
    yerine bir şey gelmez; mesaj (aynı doneBody, sözlükten TR+EN) kişiyi
    uygulamaya yönlendirir.

    Akış uçtan uca: bağlantı doğrulanır, form kurulur, kurala uyan şifre
    yazılır, gönderilir — `done(...)` sayfanın kendi yolundan çağrılır."""
    senaryolar = [_cihaz_senaryosu(c, d, "?mode=resetPassword&oobCode=k",
                                   True)
                  for c in _CIHAZLAR for d in _DILLER]
    hatalar = []
    for s, r in zip(senaryolar, _auth_kos(senaryolar)):
        apple = _CIHAZLAR[s["ad"].split("/")[0]][3]
        if r["durum"] != ["state-done"]:
            hatalar.append(f"{s['ad']}: başarı kartı açılmadı ({r['durum']})")
            continue
        if r["playGorunur"] is apple:
            hatalar.append(
                f"{s['ad']}: Play düğmesi "
                f"{'GÖRÜNÜYOR (Play bu cihaza kuramaz)' if apple else 'gizli'}")
        if r["playGorunur"] and not _magazayi_aniyor(
                r["playAdresi"], r["playMetni"]):
            hatalar.append(f"{s['ad']}: etiket {r['playMetni']!r} hedefi "
                           f"({r['playAdresi']}) adıyla anmıyor")
        # Mesaj sözlükten gelir ve uygulamayı anar — Apple mobilde
        # düğmesiz kalan tek yönlendirme bu cümle.
        uygulama = "uygulama" if s["dil"].startswith("tr") else "app"
        if r["govde"] != r["T"]["doneBody"] or uygulama not in r["govde"]:
            hatalar.append(f"{s['ad']}: başarı metni {r['govde']!r}")
    assert not hatalar, "\n".join(hatalar)


@_NODE_YOK
def test_e_posta_kiplerinde_play_hicbir_cihazda_yok():
    """E-posta doğrulama ve geri almada mağaza önerisi hiç yoktu; Apple
    kapısı eklenirken bu dal genişlemedi."""
    senaryolar = [_cihaz_senaryosu(c, "tr-TR", f"?mode={kip}&oobCode=k",
                                   False)
                  for c in ("android_chrome", "windows_dokunmatik",
                            "iphone_safari")
                  for kip in ("verifyEmail", "recoverEmail")]
    for s, r in zip(senaryolar, _auth_kos(senaryolar)):
        assert r["durum"] == ["state-done"], s["ad"]
        assert r["playGorunur"] is False, f"{s['ad']} {s['arama']}"


@_NODE_YOK
@pytest.mark.parametrize("dil", _DILLER)
def test_sekme_basligi_yapilan_islemi_adlandirir(dil: str):
    """Üç kip aynı sayfayı paylaşıyor; tek başlık e-postasını doğrulayana
    da "Şifre yenileme" diyordu. Değişmez: dört durumun (üç kip + kipsiz
    bağlantı) başlıkları birbirinden ayrı ve boş değil; kipsiz bağlantı
    HTML'in kendi `<title>`ındaki genel başlıkla aynı dilde aynı metni
    taşır (JS'siz başlık ile JS'li başlık ayrışmasın)."""
    durumlar = {
        "resetPassword": ("?mode=resetPassword&oobCode=k", True),
        "verifyEmail": ("?mode=verifyEmail&oobCode=k", False),
        "recoverEmail": ("?mode=recoverEmail&oobCode=k", False),
        "kipsiz": ("", False),
        # Nesne prototipindeki ad bir kip sayılmaz; genel başlıkta kalır.
        "tanimsiz": ("?mode=constructor&oobCode=k", False),
    }
    senaryolar = [_cihaz_senaryosu("android_chrome", dil, a, g)
                  for a, g in durumlar.values()]
    basliklar = dict(zip(durumlar, (r["baslik"] for r in
                                    _auth_kos(senaryolar))))
    kip_basliklari = [basliklar[k] for k in
                      ("resetPassword", "verifyEmail", "recoverEmail",
                       "kipsiz")]
    assert all(kip_basliklari), basliklar
    assert len(set(kip_basliklari)) == 4, basliklar
    assert basliklar["tanimsiz"] == basliklar["kipsiz"], basliklar
    if dil.startswith("tr"):
        statik = re.search(r"<title>([^<]*)</title>",
                           _AUTH.read_text(encoding="utf-8"))
        assert statik and statik.group(1) == basliklar["kipsiz"], basliklar


# ---------------------------------------------------------------------------
# /r/ — mağaza etiketi gittiği mağazayı adıyla anar
# ---------------------------------------------------------------------------

_R_KOSUCU = _DOM + r"""
var SENARYOLAR = @@SENARYOLAR@@;
var BASLANGIC = @@BASLANGIC@@;
function sayfayiKos(document, navigator, location, sessionStorage, fetch,
                    Blob) {
@@SAYFA@@
}
var sonuclar = SENARYOLAR.map(function (o) {
  var dom = kur(BASLANGIC);
  var yonlendirilen = null;
  sayfayiKos(dom.belge,
    { userAgent: o.ua, platform: o.platform, maxTouchPoints: o.dokunma,
      language: o.dil, sendBeacon: function () { return true; } },
    { pathname: o.yol, search: '', hostname: 'rytho.app',
      replace: function (u) { yonlendirilen = u; } },
    { getItem: function () { return null; }, setItem: function () {} },
    function () { return Promise.resolve(); },
    function () {});
  var m = dom.eleman('magaza');
  return { adres: m.getAttribute('href'), etiket: m.textContent,
           gorunur: dom.gorunur('magaza'), yonlendirilen: yonlendirilen };
});
console.log(JSON.stringify(sonuclar));
"""


@_NODE_YOK
@pytest.mark.parametrize("appstore_kimligi", ["", "1234567890"],
                         ids=["appstore-yok", "appstore-var"])
def test_ortak_sayfasi_magaza_etiketi_gittigi_magazayi_adiyla_anar(
        appstore_kimligi: str):
    """Değişmez: her cihazda, her dilde, geçerli ve geçersiz kodda mağaza
    düğmesinin etiketi `href`inin gittiği mağazayı ADIYLA anar. Bugün
    (kimlik boş) iPhone da Play dalına düşüyor; kimlik dolduğu gün iPhone
    App Store'a döner ve etiket onu anmalı — iki hâl de koşturulur."""
    metin = _R.read_text(encoding="utf-8")
    betik = _satir_ici_betik(metin)
    if appstore_kimligi:
        eski = "var APPSTORE_ID = '';"
        assert betik.count(eski) == 1, "APPSTORE_ID sabiti bulunamadı"
        betik = betik.replace(eski,
                              f"var APPSTORE_ID = '{appstore_kimligi}';")
    senaryolar = []
    for cihaz, (ua, platform, dokunma, _) in _CIHAZLAR.items():
        for dil in _DILLER:
            for kod in ("ORTAK10", "x"):
                senaryolar.append({
                    "ua": ua, "platform": platform, "dokunma": dokunma,
                    "dil": dil, "yol": f"/r/{kod}",
                    "ad": f"{cihaz}/{dil}/{kod}"})
    program = (_R_KOSUCU
               .replace("@@SENARYOLAR@@", json.dumps(senaryolar))
               .replace("@@BASLANGIC@@", json.dumps(_baslangic_durumu(metin)))
               .replace("@@SAYFA@@", betik))
    hatalar = [f"{s['ad']}: {r['etiket']!r} -> {r['adres']}"
               for s, r in zip(senaryolar, _node_kos(program))
               if not (r["gorunur"]
                       and _magazayi_aniyor(r["adres"], r["etiket"]))]
    assert not hatalar, (
        "mağaza düğmesinin etiketi gittiği mağazayı adıyla anmıyor:\n  "
        + "\n  ".join(hatalar))
