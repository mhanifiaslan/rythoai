"""Panel diyalogları ekran ve rota değişince kapanır — kaynak + davranış bekçisi.

NEDEN bekçi: diyalog (yan panel, modal, onay, palet) <body>'ye takılı ve
açıkken body'nin öteki çocuklarını inert yapıyor (`bilesenler.js`
`inertGuncelle`). Yönlendirici yalnız #icerik'i, ekran değişimi (`app.js`
`goster`) yalnız `hidden`ı çeviriyor; yani diyalog KENDİLİĞİNDEN kapanmaz.
Ölçülen kusur (U37 sınama turu, gerçek tarayıcıda, HEAD hâli): geri
bildirim panelindeki 360 bağlantısından sonra panel yeni sayfanın üstünde
açık ve sayfa inert kaldı, geri tuşuyla dönünce İKİNCİ bir panel açıldı.
Onarım merkezde: `rota()` her çizimde `b.diyaloglariKapat()` çağırıyor,
`goster` uygulama dışı ekrana geçerken de. Sınayıcı `rota()`daki satırı
bellekte silince panel dosyalarını okuyan 14 test dosyası 354/354 yeşil
kaldı — bu dosya o boşluk için.

Üç şey tutuluyor:

* `rota()` eski bağlamı öldürdükten (`++rotaSayaci`,
  `rotaDenetleyici.abort()`) SONRA ve yeni görünümü çağırmadan ÖNCE
  diyalogları kapatıyor. Bağlam canlıyken kapatsaydı panelin `onKapat`ı
  adresi — artık yeni rotanın adresini — eski görünümün süzgeciyle
  ezerdi; görünümden sonra kapatsaydı yeni görünümün `#/…/{id}` ile açtığı
  paneli kapatırdı. `aktif()` ikisine de baktığı için davranışça biri
  yetiyor; kaynak bekçisi `rota()` yorumunun yazdığı sırayı, ikisini de,
  tutuyor (davranış testi yalnız "o an ölü" olduğunu ölçer).
* `goster` uygulama dışı ekrana (giriş, "bulunamadı") geçerken diyalogları
  kapatıyor ve üç ekranın `hidden`ını kimliğiyle (`$('giris').hidden = …`)
  `goster`den başka yer yazmıyor — öyle bir yazım bu kapıyı atlayan ikinci
  bir ekran değişimi olurdu.
* Görünümlerde (`gorunumler/*.js`) adres yazan her `onKapat` gövdesi
  yazımı `if (!baglam || baglam.aktif())` kapısına bağlıyor — rota
  değişiminde kapanan panel ölü bağlamı görür ve yeni adrese yazmaz.
  Bugün iki tane: şikayetler ve geri bildirim `panelAc`.

Sınır: adres yazımı yalnız `urlYaz`, `rotaYaz`, `location`, `history`
adlarıyla tanınır; başka adlı bir yardımcının içinden yazan `onKapat`
görülmez. `onKapat` yalnız nesne literalinde `onKapat: function (…) {…}`
biçimiyle bulunur. Kaynak bekçisi ekran geçişini yalnız
`$('<ekran>').hidden =` yazımından tanır; değişkenle (`$(ad).hidden`),
takma adla (`kabuk.hidden`), `document.getElementById(…).hidden`,
`setAttribute`/`removeAttribute('hidden')` ya da `toggleAttribute`
ile yapılan geçiş ona görünmez; davranış testi
yalnız koşturduğu dört geçişi (rota, oturum düşmesi, 401, çıkış düğmesi)
görür. Davranış testi `bilesenler.js`i değil `app.js`i koşturur:
`b.diyaloglariKapat` orada sahte; diyaloğun gerçekten kapandığını değil,
kapatmanın NE ZAMAN ve hangi bağlam durumunda istendiğini ölçer.

Yorumlar eşleşmeden ÖNCE atılır (CLAUDE.md §5): `rota()` ve iki `onKapat`
kendi gerekçe yorumlarında `diyaloglariKapat`, `baglam.aktif()` ve
`urlYaz(null)` diyor; atılmasa kod satırı silinse bile bekçi yeşil kalırdı.
Davranış testi `node` ister, yoksa atlanır; kaynak bekçileri her makinede
koşar.

Çalıştırma:  .venv/bin/python -m pytest tests/test_panel_diyalog.py -q
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

_PANEL = Path(__file__).resolve().parents[2] / "web" / "rytho-admin"
_APP = _PANEL / "app.js"
_GORUNUMLER = _PANEL / "gorunumler"
_NODE = shutil.which("node")
_EKRANLAR = ("giris", "uygulama", "bulunamadi")


# ---------------------------------------------------------------------------
# Yorumsuz JS dizgeci
# ---------------------------------------------------------------------------

_JS_AD = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*|[0-9]+(?:[.][0-9]+)?")
# `/` bunlardan sonra düzenli ifade başlatır, öteki her şeyden sonra bölme.
# app.js düzenli ifade literali taşıyor (`/^#\/?/`); onu bölme sanan dizgeç
# içindeki `/` ve tırnaklarla şaşar, yorum ya da dize sınırını kaydırırdı.
_REGEX_ONCESI_IM = set("(,=:[!&|?{};+-*%<>~^}")
_REGEX_ONCESI_AD = {"return", "typeof", "instanceof", "in", "of", "new", "delete",
                    "void", "throw", "case", "do", "else", "yield", "await"}


def _js_dizgec(kaynak: str) -> list[tuple[str, str]]:
    """(tür, değer): "ad" | "dize" | "regex" | "im". Yorumlar ATILIR; dize ve
    düzenli ifade içindeki `//` yorum sayılmaz. İçinde `${…}` taşıyan şablon
    dizesi tanınmaz — o gün test düşer, sessizce yanlış bölmez."""
    cikti: list[tuple[str, str]] = []
    i, n = 0, len(kaynak)
    while i < n:
        c = kaynak[i]
        if c.isspace():
            i += 1
        elif kaynak.startswith("//", i):
            son = kaynak.find("\n", i)
            i = n if son < 0 else son
        elif kaynak.startswith("/*", i):
            son = kaynak.find("*/", i + 2)
            assert son >= 0, "kapanmayan yorum"
            i = son + 2
        elif c in "'\"`":
            j = i + 1
            while j < n and kaynak[j] != c:
                if kaynak[j] == "\\":
                    j += 2
                    continue
                assert not (c == "`" and kaynak.startswith("${", j)), \
                    "şablon dizesinde `${…}` — dizgeç tanımaz"
                assert c == "`" or kaynak[j] != "\n", "kapanmayan dize"
                j += 1
            assert j < n, "kapanmayan dize"
            cikti.append(("dize", kaynak[i + 1:j]))
            i = j + 1
        elif c == "/" and (not cikti or (cikti[-1][0] == "im" and cikti[-1][1] in _REGEX_ONCESI_IM)
                           or (cikti[-1][0] == "ad" and cikti[-1][1] in _REGEX_ONCESI_AD)):
            j, sinif = i + 1, False
            while j < n:
                d = kaynak[j]
                assert d != "\n", "kapanmayan düzenli ifade"
                if d == "\\":
                    j += 2
                    continue
                if sinif:
                    sinif = d != "]"
                elif d == "[":
                    sinif = True
                elif d == "/":
                    break
                j += 1
            j += 1
            while j < n and (kaynak[j].isalnum() or kaynak[j] == "_"):
                j += 1
            cikti.append(("regex", kaynak[i:j]))
            i = j
        else:
            m = _JS_AD.match(kaynak, i)
            if m:
                cikti.append(("ad", m.group()))
                i = m.end()
            else:
                cikti.append(("im", c))
                i += 1
    return cikti


def _dz(parca: str) -> list[tuple[str, str]]:
    """Aranan kalıp JS olarak yazılır ve aynı dizgeçten geçer."""
    return _js_dizgec(parca)


def _yerler(dizgeler: list, kalip: list) -> list[int]:
    return [i for i in range(len(dizgeler) - len(kalip) + 1)
            if dizgeler[i:i + len(kalip)] == kalip]


def _kapanis(dizgeler: list, acilis: int) -> int:
    """`acilis`teki `(`/`{`/`[` ile eşleşen kapanışın konumu."""
    derinlik = 0
    for k in range(acilis, len(dizgeler)):
        tur, deger = dizgeler[k]
        if tur == "im" and deger in "([{":
            derinlik += 1
        elif tur == "im" and deger in ")]}":
            derinlik -= 1
            if derinlik == 0:
                return k
    raise AssertionError("parantez kapanmıyor")


def _govde_araligi(dizgeler: list, imza: int) -> tuple[int, int]:
    """`imza` parametre listesinin `(`ında; dönen (gövde başı, gövde sonu)
    süslü parantezlerin İÇİ."""
    kapat = _kapanis(dizgeler, imza)
    assert dizgeler[kapat + 1] == ("im", "{"), "fonksiyon gövdesi bulunamadı"
    return kapat + 2, _kapanis(dizgeler, kapat + 1)


def _fonksiyon_araligi(dizgeler: list, ad: str) -> tuple[int, int]:
    yer = _yerler(dizgeler, _dz(f"function {ad}("))
    assert len(yer) == 1, f"`function {ad}(` {len(yer)} kez"
    return _govde_araligi(dizgeler, yer[0] + 2)


def _app() -> list[tuple[str, str]]:
    return _js_dizgec(_APP.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Kaynak bekçileri (node'suz)
# ---------------------------------------------------------------------------

_KAPAT = _dz("b.diyaloglariKapat();")


def test_rota_eski_baglami_iptal_edip_diyaloglari_kapatir():
    """`rota()` diyalogları tam bir kez kapatır; eski bağlamın iptali
    (`rotaDenetleyici.abort()`) ve sayacın artışı ondan ÖNCE, yeni görünümün
    çağrısı SONRA gelir (gerekçe modül başında)."""
    d = _app()
    bas, son = _fonksiyon_araligi(d, "rota")
    govde = d[bas:son]
    kapat = _yerler(govde, _KAPAT)
    assert len(kapat) == 1, f"rota(): `b.diyaloglariKapat();` {len(kapat)} kez"
    iptal = _yerler(govde, _dz("rotaDenetleyici.abort()"))
    sayac = _yerler(govde, _dz("++rotaSayaci"))
    gorunum = _yerler(govde, _dz("RY.gorunumler[r.ad]("))
    assert iptal and max(iptal) < kapat[0], "rota(): eski bağlam diyaloglar kapanmadan ÖNCE iptal edilmeli"
    assert sayac and max(sayac) < kapat[0], "rota(): rota sayacı diyaloglar kapanmadan ÖNCE artmalı"
    assert gorunum and min(gorunum) > kapat[0], "rota(): diyaloglar yeni görünüm çağrılmadan ÖNCE kapanmalı"


def test_uygulama_disi_ekran_diyaloglari_kapatir():
    """`goster` diyalogları kapatır ve üç ekranın `hidden`ını kimliğiyle
    yalnız o yazar. `$('giris').hidden = …` gibi ikinci bir yazım `goster`i
    — ve kapatmayı — atlayan bir ekran değişimi olurdu. Sınır (modül
    başında): değişkenle ya da takma adla yapılan yazım görülmez."""
    d = _app()
    bas, son = _fonksiyon_araligi(d, "goster")
    assert _yerler(d[bas:son], _KAPAT), "goster: `b.diyaloglariKapat();` yok"
    disarida = []
    for ekran in _EKRANLAR:
        for k in _yerler(d, _dz(f"$('{ekran}').hidden =")):
            atama = d[k + 7] != ("im", "=")  # `===`/`==` okumadır, yazım değil
            if atama and not bas <= k < son:
                disarida.append(ekran)
    assert not disarida, f"ekranı goster dışında çeviren yazım: {disarida}"


_KAPI = _dz("if (!baglam || baglam.aktif())")
_ADRES = {("ad", "urlYaz"), ("ad", "rotaYaz"), ("ad", "location"), ("ad", "history")}


def _onkapat_govdeleri(dizgeler: list) -> list[list[tuple[str, str]]]:
    return [dizgeler[slice(*_govde_araligi(dizgeler, k + 3))]
            for k in _yerler(dizgeler, _dz("onKapat: function ("))]


def test_adres_yazan_onkapat_baglam_kapisi_tasir():
    """Görünümlerde adres yazan her `onKapat` gövdesi, her yazımı
    `if (!baglam || baglam.aktif())` kapısının hemen arkasına koyar
    (`RY.rotaYaz` için `RY.` öneki kapıyla çağrı arasında olabilir)."""
    kapisiz, kapili = [], {}
    for yol in sorted(_GORUNUMLER.glob("*.js")):
        for govde in _onkapat_govdeleri(_js_dizgec(yol.read_text(encoding="utf-8"))):
            yazimlar = [k for k, t in enumerate(govde) if t in _ADRES]
            for k in yazimlar:
                onek = govde[:k]
                if onek[-2:] == [("ad", "RY"), ("im", ".")]:
                    onek = onek[:-2]
                if onek[-len(_KAPI):] != _KAPI:
                    kapisiz.append(f"{yol.name}: {' '.join(v for _, v in govde[max(k - 3, 0):k + 3])}")
            if yazimlar:
                kapili[yol.name] = kapili.get(yol.name, 0) + 1
    assert not kapisiz, f"bağlam kapısı olmadan adres yazan onKapat: {kapisiz}"
    # Durum bekçisi: bilinen iki panel gerçekten bulundu — `onKapat`
    # biçimi değişip hiçbiri bulunmasa bekçi hiçbir şey sınamadan geçerdi.
    assert kapili.get("sikayetler.js", 0) >= 1 and kapili.get("geribildirim.js", 0) >= 1, kapili


# ---------------------------------------------------------------------------
# Davranış — node varsa app.js gerçekten koşturulur
# ---------------------------------------------------------------------------

# Tarayıcının app.js'in dokunduğu kadarı. `b.diyaloglariKapat` sahte:
# çağrıldığı an görünümlere verilmiş bağlamların `aktif()`ini ve görünen
# ekranı kaydeder. Ağ istekleri hiç dönmeyen söz döndürür.
_DUZENEK = r"""
var kayit = [], baglamlar = [], pencereDinleyici = {}, elemanlar = {};
function Eleman(id) {
  var sinif = {};
  this.id = id || ''; this.hidden = true; this.textContent = ''; this.innerHTML = '';
  this.dataset = {}; this.style = { setProperty: function () {} };
  this._oz = {}; this._dinle = {};
  this.classList = {
    add: function (s) { sinif[s] = true; }, remove: function (s) { delete sinif[s]; },
    contains: function (s) { return !!sinif[s]; },
    toggle: function (s, v) { if (v === undefined) v = !sinif[s]; if (v) sinif[s] = true; else delete sinif[s]; return v; }
  };
}
Eleman.prototype.addEventListener = function (t, f) { (this._dinle[t] = this._dinle[t] || []).push(f); };
Eleman.prototype.setAttribute = function (k, v) { this._oz[k] = String(v); };
Eleman.prototype.getAttribute = function (k) { return k in this._oz ? this._oz[k] : null; };
Eleman.prototype.hasAttribute = function (k) { return k in this._oz; };
Eleman.prototype.removeAttribute = function (k) { delete this._oz[k]; };
Eleman.prototype.querySelector = function () { return new Eleman(); };
Eleman.prototype.querySelectorAll = function () { return []; };
['insertAdjacentHTML', 'replaceChildren', 'appendChild', 'focus'].forEach(function (m) {
  Eleman.prototype[m] = function () {};
});
var document = {
  title: '', body: new Eleman('body'), activeElement: null,
  getElementById: function (id) { return elemanlar[id] || (elemanlar[id] = new Eleman(id)); },
  querySelectorAll: function () { return []; },
  createElement: function () { return new Eleman(); },
  addEventListener: function () {}, contains: function () { return true; }, dispatchEvent: function () {}
};
var location = { hash: '#/sikayetler/r1' };
var history = { replaceState: function (s, t, u) { location.hash = u; } };
var localStorage = { getItem: function () { return null; }, setItem: function () {} };
function setInterval() { return 0; }
function clearInterval() {}
function bekleyen() { return new Promise(function () {}); }
function ekran() {
  return ['giris', 'uygulama', 'bulunamadi'].filter(function (id) { return !document.getElementById(id).hidden; });
}
var authDinleyici = null;
var auth = {
  onAuthStateChanged: function (f) { authDinleyici = f; },
  getRedirectResult: function () { return Promise.resolve(); },
  signOut: function () { return Promise.resolve(); }
};
function RY_authKur() { return auth; }
var window = {
  matchMedia: function () { return { matches: false, addEventListener: function () {} }; },
  addEventListener: function (t, f) { (pencereDinleyici[t] = pencereDinleyici[t] || []).push(f); },
  scrollTo: function () {}
};
window.RY = {
  b: {
    diyaloglariKapat: function () {
      kayit.push({ aktif: baglamlar.map(function (x) { return x.aktif(); }), ekran: ekran() });
    },
    rolAdi: String, basHarfler: function () { return ''; }, iskelet: function () { return ''; },
    sayfaBaslik: function () { return ''; }, hataDurum: function () { return ''; },
    kivilcimlariCiz: function () {}, canlandir: function () {}, e: String, sayi: String,
    toast: function () {}
  },
  ikon: function () { return ''; }, get: bekleyen, saglik: bekleyen, sorgu: bekleyen,
  hataMetni: function () { return ''; }, sozluk: { dikkat: function () { return null; } },
  gorunumler: {}
};
['genel', 'sikayetler', 'kullanicilar'].forEach(function (ad) {
  window.RY.gorunumler[ad] = function (kap, args, params, baglam) { baglamlar.push(baglam); };
});
"""

_SENARYO = r"""
function bekle() { return new Promise(function (r) { setTimeout(r, 0); }); }
function al() { var k = kayit; kayit = []; return k; }
(async function () {
  var s = {};
  authDinleyici({ email: 'a@b.c', displayName: 'A', getIdTokenResult: function () {
    return Promise.resolve({ claims: { admin: true, role: 'owner' } }); } });
  await bekle();
  al();
  s.girisEkrani = ekran(); s.ilkBaglam = baglamlar.length;
  location.hash = '#/kullanicilar/u1';
  pencereDinleyici.hashchange.forEach(function (f) { f(); });
  s.rota = al();
  await bekle();
  s.rotaSonrasiBaglam = baglamlar.length;
  authDinleyici(null);
  s.oturum = al(); s.oturumEkrani = ekran();
  window.RY.yetkisiz();
  s.yetkisiz = al(); s.yetkisizEkrani = ekran();
  document.getElementById('cikis')._dinle.click.forEach(function (f) { f(); });
  await bekle();
  s.cikis = al(); s.cikisEkrani = ekran();
  process.stdout.write(JSON.stringify(s));
})();
"""


@pytest.mark.skipif(_NODE is None, reason="node kurulu değil")
def test_diyalog_kapanisi_davranis():
    """app.js sahte bir tarayıcıda koşturulur: giriş → `#/sikayetler/r1` →
    `#/kullanicilar/u1` → oturum düşer → 401 → çıkış düğmesi."""
    betik = _DUZENEK + _APP.read_text(encoding="utf-8") + _SENARYO
    # Betik stdin'den: komut satırı kod sayfasına (Windows cp1254) takılmasın.
    sonuc = subprocess.run([_NODE], input=betik, capture_output=True, encoding="utf-8",
                           timeout=60, check=True)
    s = json.loads(sonuc.stdout)
    # Düzenek kuruldu: giriş uygulamayı açtı, ilk görünüm bağlamını aldı.
    assert s["girisEkrani"] == ["uygulama"] and s["ilkBaglam"] == 1, s
    # Rota değişimi: tek kapatma, eski bağlam o an ÖLÜ, yeni görünüm henüz
    # çağrılmamış (bağlam sayısı hâlâ 1); sonra yeni görünüm çağrıldı.
    assert s["rota"] == [{"aktif": [False], "ekran": ["uygulama"]}], s["rota"]
    assert s["rotaSonrasiBaglam"] == 2, s
    # Uygulama dışı üç geçişin üçünde de tek kapatma ve doğru ekran.
    for adim, ekran_adi in (("oturum", "giris"), ("yetkisiz", "bulunamadi"), ("cikis", "giris")):
        assert len(s[adim]) == 1, (adim, s[adim])
        assert s[adim + "Ekrani"] == [ekran_adi], (adim, s[adim + "Ekrani"])
