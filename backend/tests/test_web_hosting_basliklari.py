r"""Hosting yanıt başlıkları — `firebase.json` `hosting.headers` sözleşmesi.

Hepsi SESSİZ bozulur: başlık eksikse ya da iki kural çakışıyorsa deploy
yeşil, sayfa açılıyor; fark ancak `curl -I` ile ya da kötü gün geldiğinde
görülür. Hosting deploy'u kilitli olduğu için (Android yayın günü) burada
kanıtlanan şey KONFİGÜRASYONDUR, canlı yanıt değil — canlı ölçüm aşağıdaki
"deploy sonrası" listesinde.

Çerçeve yasağı (HOST-01)
------------------------
Yönetim paneli (/rytho-admin/), ortak panosu (/affiliate/) ve hesap işlemi
sayfası (/auth/) yazan eylem taşıyor; başka bir sitenin iframe'ine
konamazlar. Üçüne `X-Frame-Options: DENY` + YALNIZ `frame-ancestors 'none'`
taşıyan bir `Content-Security-Policy` yazıldı: CSP yönergesi standart olan,
XFO onu okumayan eski tarayıcılar için. Üçünün de çerçevelenmeye ihtiyacı
yok (2026-12-20'de arandı): `web/` içinde `iframe` hiç geçmiyor, hesap
işlemi sayfası Firebase e-postasındaki bağlantıdan üst düzey gezinmeyle
açılıyor, mobil uygulamada WebView paketi yok (pubspec'te yalnız
`url_launcher`).

BİLEREK YAPILMAYANLAR — her biri bir girişi ya da sayfanın bir parçasını
bozabilir:

* **XFO / frame-ancestors `**` kaynağına yazılmaz.** Panel ve pano Google
  girişini `signInWithPopup` ile yapıyor ve Firebase Auth SDK'sı bu akışta
  `https://<authDomain>/__/auth/iframe` yardımcısını sayfanın İÇİNE gizli
  bir çerçeve olarak yüklüyor (SDK kaynağı bu depoda yok; emülatördeki
  karşılığı `/emulator/auth/iframe`, "Auth Emulator Helper Iframe",
  ebeveyne `postMessage` ile bağlı — firebase-tools 15.34.1
  `lib/emulator/auth/handlers.js`, okundu 2026-12-21). Çerçeve iki ana
  makine sınıfında da bu firebase.json'un deploy edildiği TEK siteden
  geliyor (ölçülen bu; başlıkların o yola uygulanıp uygulanmadığı
  aşağıda ayrıca ÖLÇÜLMEDİ diye yazılı):

  - `*.web.app` / `*.firebaseapp.com`'da `web/assets/ry-auth.js`
    `authDomain`'i sayfanın kendi ana makinesine çeviriyor; çerçeve aynı
    kökenden.
  - Kanonik `rytho.app`'te `ry-auth.js`'in `uygun`u false, `authDomain`
    `/__/firebase/init.js`'in verdiği `rhytoai.firebaseapp.com` kalıyor
    (CLAUDE.md §6: "authDomain o"); çerçeve oradan, ÇAPRAZ kökenden
    geliyor. O ana makine projenin varsayılan Hosting sitesinin adresi ve
    bu dosyada `site`/`target` yok (`.firebaserc` tek proje), yani deploy
    o siteye bu başlıklarla gidiyor.

  Yani `**`'a yazılan bir çerçeve yasağının etki alanı yalnız yedek alan
  değil, kanonik `rytho.app`'teki Google girişi de; orada çerçeve çapraz
  kökenli olduğu için `SAMEORIGIN` bile çare olmaz. Emülatör anlamında
  `**` o yolu kapsıyor (`__` nokta ile başlamadığı için); üretimin ayrılmış
  `/__/` yollarına kullanıcı başlığı uygulayıp uygulamadığı ÖLÇÜLMEDİ —
  uygulamıyorsa yasak zararsız kalırdı, ölçülmeden buna dayanılmaz. Bekçi bu
  yüzden ana makineden bağımsız olarak "çerçeve yasağı taşıyan hiçbir kaynak
  `/__/` yolunu kapsamaz" der.
* **Cross-Origin-Opener-Policy yok.** Panel ve pano Google girişini
  `signInWithPopup` ile yapıyor (`rytho-admin/app.js`, `affiliate/ortak.js`);
  `same-origin` açılır pencereyle bağı koparır ve giriş düşer. Bir gün
  gerekirse aday yalnız `same-origin-allow-popups`tır ve önce iki girişin
  (e-posta + Google, iki ana makinede) ölçülmesi gerekir — bu bekçi o
  kararı bilinçli verdirmek için kırmızıya döner.
* **Tam CSP yok.** Dört genel sayfada iki satır içi kademeli giriş
  betiği ve yazı tipi bağlantısında satır içi `onload="this.media='all'"`
  var; `test_web_stil.py` ikincisini ZORUNLU tutuyor. Satır içine izin
  vermeyen bir `script-src` ikisini de engeller: yazı tipi `media="print"`te
  kalır (sayfa marka fontu olmadan çizilir) ve kademeli giriş hiç koşmaz.
  Bu yüzden CSP değeri YALNIZ `frame-ancestors` taşır; bir yönerge eklemek
  bu iki satır içi kullanımın kararını yeniden açmak demektir.

Site geneli: `X-Content-Type-Options: nosniff` ve
`Referrer-Policy: strict-origin-when-cross-origin`. İkincisinin değeri
güncel tarayıcıların varsayılanıyla aynı; yani bugün identitytoolkit'e ve
reCAPTCHA'ya giden Referer değişmez (çapraz kökene yalnız köken gider) —
Browser API anahtarının referrer kısıtı bugün ne görüyorsa onu görür.
`/.well-known/` dosyaları emülatör anlamında `**`'a girmiyor; ikisinin
`Content-Type`'ı zaten açıkça yazılı, nosniff onlara bir şey katmaz.

Önbellek (HOST-05) ve çakışma
-----------------------------
`no-cache` yalnız `**/*.html` ve `/` kaynaklarındaydı. Emülatör (yerel
firebase-tools 15.34.1 → superstatic 10.0.0) başlık kaynağını İSTEK
yoluyla eşleştiriyor: başlık ara katmanı yeniden yazmalardan ÖNCE koşuyor
ve `req.url`'nin yolunu kullanıyor. O anlamda `/en/`, `/i/<ad>` ve
`/r/<KOD>` iki kurala da uymuyordu ve Hosting varsayılanına kalıyordu
(`04212e4` commit mesajı o varsayılanı "1 saat" diye kaydetmiş). Üretimin
istek yolunu mu yeniden yazma hedefini mi eşleştirdiği ölçülmedi; o yüzden
İKİSİNİ de kapsayan kaynaklar seçildi (`/i/**` hem `/i/ornek`i hem
`/i/index.html`i tutar). `/en/**`'ın `/en/`i kapsaması, aynı biçimdeki
`/rytho-admin/**`'ın `/rytho-admin/`e `no-store` verdiğinin üretimde
ölçülmesine dayanıyor (2026-09-28, `d092b94` commit mesajı).

Çakışma: `/assets/**` (`public, max-age=3600`) ile `/assets/ry-*.js` ve
`/assets/appcheck.js` (`no-store`) giriş zincirinin betiklerinde; `**/*.html`
(`no-cache`) ile üç özel klasörün `no-store`u o klasörlerin
`index.html`inde üst üste biniyordu. Emülatörde eşleşen bütün kurallar
sırayla uygulanır ve SONRAKİ kazanır. Üretimde 2026-09-28'de
`/assets/ry-api.js` için `no-store` ölçüldü (`d092b94`: "daha özel girdi
kazanıyor") — ama o konfigürasyonda daha özel kural aynı zamanda daha
SONRAKİ kuraldı, yani "sonraki kazanır" ile "özel olan kazanır" o ölçümden
ayrılamaz. Firebase belgesinde bir öncelik kuralı bu turda doğrulanamadı
(ağ çağrısı yapılmadı). Bu yüzden öncelik kuralına hiç dayanmamak için
çakışma KALDIRILDI: `/assets/**` uzantılara ve dört adlı site betiğine
daraltıldı, `**/*.html` genel klasörlere bölündü. Bedeli: adı/uzantısı
listede olmayan yeni bir varlık ya da yeni bir HTML klasörü hiçbir önbellek
kararı almaz — `test_her_varlik_dosyasi_tek_onbellek_karari_tasir` ve
`test_html_donen_her_istek_tek_ve_bayatlamayan_onbellek_karari_tasir` tam
o an kırmızıya döner.

HTML kararı dosya yollarıyla değil İSTEK yollarıyla sınanır: emülatör
başlığı istek yolu üzerinden eşlediği için `/` isteği yalnız `/` kuralına
uyar, `/index.html`inkine değil (`_MINIMATCH_OLCUMU`). Bekçinin ilk hâli
yalnız dosyalara bakıyordu ve çürütme turu (2026-12-21) kök kuralı
silinince, `public, max-age=86400` yapılınca ya da `/i/**` `/i/*`e
daraltılınca (`/i/` açıkta kalır) takımın yeşil kaldığını ölçtü.

Eşleştirici ve sınırı
---------------------
`fnmatch` KULLANILAMAZ: orada `*` eğik çizgiyi de geçer, yani
`/assets/*.js` `/assets/a/b.js`'i, `/i/*` `/i/a/b`'yi tutar. Buradaki küçük
eşleştirici emülatörün anlamını taklit eder: kaynağın başına `/` eklenir
(glob-slash), sonra seçeneksiz minimatch 6.2.3 gibi — `*` ve `?` tek bölüt
içinde ve jokerli bölüt boş olamaz (`/i/*` `/i/`i tutmaz), `**` yalnız tek
başına bir bölütse sıfır ya da daha çok bölüt (`/x/**` `/x/`i tutar, `/x`i
tutmaz), desen bitince yoldaki tek sondaki `/` hoş görülür (`/en` `/en/`i
tutar), joker `.` ile başlayan adı tutmaz, `@(a|b)` düz seçenekler.
Anlamadığı yapıyı (`!( )`, `+( )`, `*( )`, `?( )`, `{a,b}`, `[abc]`)
YANLIŞ okumak yerine REDDEDER (ValueError): o yapıların üretimde ne
yaptığı ölçülmeden bekçi yeşil kalmamalı. `regex` anahtarı Python
`re.search` ile okunur (emülatör RE2 + aranma anlamı; RE2 kabaca `re`'nin
alt kümesi). Modellenmeyenler: üretimin `/__/` yollarındaki davranışı,
yönlendirme yanıtları, `cleanUrls`/`trailingSlash` (firebase.json'da yok).
Eşleştirici eski ve yeni firebase.json'un 30 kaynağı (başlık + yeniden
yazma + kenar örnekleri) ile 102 yolun çapraz çarpımında (3060 çift)
emülatörün kendi minimatch'iyle karşılaştırıldı: 3060/3060 aynı
(2026-12-20). İlk sürüm 10 çiftte ayrışıyordu — boş bölüt ve sondaki `/`
kuralı eksikti; ölçüm olmasa fark edilmezdi. İki kural sonra minimatch'in
kaynağında da okundu (`dist/cjs/index.js`: jokerli bölüte `(?=.)`,
`matchOne` "desen bitti, yolda tek boş bölüt kaldı" dalı).
`test_eslestirici_emulatorun_glob_anlamini_tasir` o ölçümün örneklerini
çiviliyor.

Deploy sonrası (sahip; bu dosya bunları KANITLAMAZ)
---------------------------------------------------
`curl -I` ile: `/`, `/en/`, `/i/x`, `/r/XXXX`, `/assets/ry-api.js`,
`/assets/rytho.css`, `/rytho-admin/`, `/auth/action`. Tarayıcıda: panel
girişi (e-posta + Google) hem rytho.app'te hem rhytoai.web.app'te, ortak
panosu Google girişi, şifre sıfırlama uçtan uca. `/__/firebase/` betikleri
nosniff altında yüklenmeli (panelin girişi onlardan geçiyor).

İletişim bağlantısı (H16 asgari)
--------------------------------
Hukuk sayfalarında destek adresi düz `<strong>` metindi; yalnız işaretleme
mailto bağlantısına çevrildi, görünen metin bayt bayt aynı (etiketler
soyularak karşılaştırıldı). Metin bekçileri (`test_gizlilik_kopyalari`,
`test_honesty`) METNİ çiviliyor; buradaki bekçi işaretlemenin değişmezini
tutar: görünen her adres tıklanabilir ve hedefi o adres (`mailto:ADRES`
ya da `mailto:ADRES?subject=…`), her mailto hedefi sayfada yazılı.
Bağlantı metni serbest; yazım (`MAILTO:`, konu satırı, "bize yazın")
çivilenmez.

Çalıştırma:
    .venv/bin/python -m pytest tests/test_web_hosting_basliklari.py -q
"""
from __future__ import annotations

import json
import pathlib
import re
from html.parser import HTMLParser
from urllib.parse import unquote

import pytest

_KOK = pathlib.Path(__file__).resolve().parents[2]
_WEB = _KOK / "web"

#: Çerçeve yasağı gereken klasörler: yazan eylem taşıyan üç yüzey.
_HASSAS = ("/rytho-admin/", "/affiliate/", "/auth/")

#: Firebase'in ayrılmış yardımcıları. `/__/auth/iframe` panelin ve panonun
#: İÇİNDE çerçeveleniyor: *.web.app'te aynı kökenden, rytho.app'te
#: rhytoai.firebaseapp.com'dan (modül başlığı).
_AYRILMIS = ("/__/auth/iframe", "/__/auth/handler", "/__/firebase/init.js")

#: Hesap işlemi bağlantısı e-postada eğik çizgisiz geliyor
#: (Action URL `.../auth/action`), dosya ise `auth/action/index.html`.
_EK_ISTEK_YOLLARI = ("/auth/action",)

_SEG = r"(?!\.)[^/]*"


def _bolut_regex(bolut: str) -> str:
    """Tek bir yol bölütünü (iki `/` arası) regex'e çevirir."""
    parcalar = []
    i = 0
    while i < len(bolut):
        c = bolut[i]
        sonraki = bolut[i + 1:i + 2]
        if c == "@" and sonraki == "(":
            kapanis = bolut.find(")", i)
            if kapanis < 0:
                raise ValueError(f"kapanmamış @( ) : {bolut!r}")
            secenekler = bolut[i + 2:kapanis].split("|")
            for s in secenekler:
                if not s or re.search(r"[*?\[\]{}()!+@]", s):
                    raise ValueError(
                        f"@( ) içinde yalnız düz seçenek anlaşılıyor: {bolut!r}")
            parcalar.append(
                "(?:" + "|".join(re.escape(s) for s in secenekler) + ")")
            i = kapanis + 1
            continue
        if c in "!+*?" and sonraki == "(":
            raise ValueError(f"desteklenmeyen extglob {c}( ) : {bolut!r}")
        if c in "[]{}()|":
            raise ValueError(f"desteklenmeyen glob yapısı {c!r}: {bolut!r}")
        if c == "*":
            parcalar.append("[^/]*")
        elif c == "?":
            parcalar.append("[^/]")
        else:
            parcalar.append(re.escape(c))
        i += 1
    rx = "".join(parcalar)
    # minimatch seçeneksiz (dot:false): jokerle başlayan bölüt `.` ile
    # başlayan adı tutmaz — `/.well-known/` bu yüzden `**`'a girmiyor.
    if bolut[:1] in ("*", "?"):
        rx = r"(?!\.)" + rx
    # minimatch jokerli bölüte `(?=.)` ekler: `/i/*` boş bölütü, yani
    # `/i/`i TUTMAZ (`/i/**` tutar).
    if re.search(r"[*?]|@\(", bolut):
        rx = r"(?=[^/])" + rx
    return rx


def _glob_regex(kaynak: str) -> re.Pattern[str]:
    """Firebase `source` glob'unu emülatör anlamıyla regex'e çevirir."""
    yol = kaynak if kaynak.startswith("/") else "/" + kaynak
    yol = re.sub(r"/{2,}", "/", yol)
    bolutler = yol.split("/")[1:]
    parcalar = []
    for n, bolut in enumerate(bolutler):
        if bolut == "**":
            if n == len(bolutler) - 1:
                # Sondaki `**`: önündeki `/` ZORUNLU, ardından boş da olabilen
                # bölütler — `/x/**` `/x/`i tutar, `/x`i tutmaz.
                parcalar.append("/" + _SEG + "(?:/" + _SEG + ")*")
            else:
                parcalar.append("(?:/" + _SEG + ")*")
        else:
            # minimatch: `**` yalnız TEK BAŞINA bir bölütse özeldir;
            # `/health**` gibi bölüt içinde düz `*` gibi davranır.
            while "**" in bolut:
                bolut = bolut.replace("**", "*")
            parcalar.append("/" + _bolut_regex(bolut))
    # Desen `**` ile bitmiyorsa minimatch yoldaki TEK sondaki `/`i hoş
    # görür: `/en` `/en/`i, `/en/*` `/en/x/`i tutar.
    sonek = "" if bolutler[-1] == "**" else "/?"
    return re.compile("^" + "".join(parcalar) + sonek + "$")


def _eslesir(kural: dict, yol: str) -> bool:
    if "source" in kural or "glob" in kural:
        return bool(_glob_regex(kural.get("source") or kural["glob"]).match(yol))
    if "regex" in kural:
        return re.search(kural["regex"], yol) is not None
    raise ValueError(f"kaynaksız başlık kuralı: {kural!r}")


def _hosting() -> dict:
    return json.loads((_KOK / "firebase.json").read_text(encoding="utf-8"))[
        "hosting"]


def _kurallar() -> list[dict]:
    return _hosting()["headers"]


def _basliklar(yol: str) -> dict[str, set[str]]:
    """Yola uyan BÜTÜN kuralların başlıkları: anahtar (küçük harf) → değerler.

    Değer KÜME: iki kural aynı anahtara farklı değer yazıyorsa küme iki
    elemanlı olur ve hangisinin kazandığı öncelik kuralına kalır.
    """
    cikti: dict[str, set[str]] = {}
    for kural in _kurallar():
        if _eslesir(kural, yol):
            for b in kural.get("headers", []):
                cikti.setdefault(b["key"].lower(), set()).add(b["value"])
    return cikti


def _dosya_yollari() -> list[str]:
    """`web/` altındaki her yayınlanan dosyanın istek yolu.

    Adı `.` ile başlayan dosyalar Hosting'in `**/.*` yok sayma kuralına
    düşer (bir Mac'te `.DS_Store` gibi); `.well-known/` klasörünün
    İÇİNDEKİ dosyalar ise yayınlanıyor, onlar kalır.
    """
    yollar = []
    for p in sorted(_WEB.rglob("*")):
        if p.is_file() and not p.name.startswith("."):
            yollar.append("/" + p.relative_to(_WEB).as_posix())
    return yollar


def _yeniden_yazma_ornekleri() -> list[tuple[str, str]]:
    """Statik bir sayfaya yeniden yazılan her kaynak için (örnek istek, hedef)."""
    ornekler = []
    for r in _hosting().get("rewrites", []):
        if "destination" not in r:
            continue  # Cloud Run uçları — sayfa değil
        istek = r["source"].replace("**", "ornek").replace("*", "ornek")
        ornekler.append((istek, r["destination"]))
    return ornekler


def _istek_yollari() -> list[str]:
    """Dosyalar + klasör istekleri (`/en/`) + yeniden yazılan istekler."""
    dosyalar = _dosya_yollari()
    yollar = set(dosyalar)
    for y in dosyalar:
        if y.endswith("/index.html"):
            yollar.add(y[: -len("index.html")])
    for istek, hedef in _yeniden_yazma_ornekleri():
        yollar.update((istek, hedef))
    yollar.update(_EK_ISTEK_YOLLARI)
    return sorted(yollar)


def _html_istek_yollari() -> list[str]:
    """HTML dönen her istek: `.html` dosyaları, dizin istekleri (`/`, `/i/`,
    `/en/`, `/rytho-admin/` …), statik sayfaya yeniden yazılan istekler ve
    e-postadaki eğik çizgisiz hesap işlemi adresi. Dizin istekleri ayrı
    sayılır: emülatör anlamında `/` isteği `/index.html`in kuralına uymaz
    (modül başlığı, "Önbellek")."""
    yeniden = {istek for istek, _ in _yeniden_yazma_ornekleri()}
    return [y for y in _istek_yollari()
            if y.endswith((".html", "/")) or y in yeniden
            or y in _EK_ISTEK_YOLLARI]


def _nokta_bolutlu(yol: str) -> bool:
    return any(b.startswith(".") for b in yol.split("/"))


# --- eşleştiricinin kendisi ------------------------------------------------

#: (kaynak, yol, emülatörün minimatch 6.2.3'ünün verdiği sonuç). Hepsi
#: yerel firebase-tools 15.34.1 içindeki superstatic'in kendi minimatch'i ve
#: glob-slash'i ile koşturularak okundu (2026-12-20). `fnmatch` aynı
#: satırların 11'ini ters veriyor (ölçüldü): `*` eğik çizgiyi geçiyor,
#: `@( )`, nokta kuralı ve sondaki `/` hoşgörüsü yok.
_MINIMATCH_OLCUMU = (
    ("**", "/", True),
    ("**", "/__/auth/iframe", True),
    ("**", "/.well-known/apple-app-site-association", False),
    ("**/*.html", "/index.html", True),
    ("**/*.html", "/en/legal/privacy.html", True),
    ("**/*.html", "/en/", False),
    ("/", "/", True),
    ("/", "/index.html", False),
    ("/rytho-admin/**", "/rytho-admin/", True),
    ("/rytho-admin/**", "/rytho-admin", False),
    ("/rytho-admin/**", "/rytho-admin/gorunumler/genel.js", True),
    ("/auth/**", "/auth/action", True),
    ("/auth/**", "/__/auth/iframe", False),
    ("/i/**", "/i/", True),
    ("/i/**", "/i", False),
    ("/en/**", "/en/", True),
    ("/en/**", "/en", False),
    ("/assets/ry-*.js", "/assets/ry-api.js", True),
    ("/assets/ry-*.js", "/assets/sub/ry-api.js", False),
    ("/assets/*.js", "/assets/a/b.js", False),
    ("/i/*", "/i/a/b", False),
    ("/i/*", "/i/", False),
    ("/*", "/", False),
    ("**/*", "/", False),
    ("/en", "/en/", True),
    ("/en/*", "/en/x/", True),
    ("/health**", "/healthz", True),
    ("/*.html", "/legal/gizlilik.html", False),
    ("/assets/**/*.@(css|svg)", "/assets/rytho.css", True),
    ("/assets/**/*.@(css|svg)", "/assets/screens/a.svg", True),
    ("/assets/**/*.@(css|svg)", "/assets/ry-api.js", False),
    ("/assets/@(app-showcase|starfield).js", "/assets/starfield.js", True),
    ("/assets/@(app-showcase|starfield).js", "/assets/ry-api.js", False),
)


@pytest.mark.parametrize("kaynak, yol, beklenen", _MINIMATCH_OLCUMU)
def test_eslestirici_emulatorun_glob_anlamini_tasir(kaynak, yol, beklenen):
    """Eşleştirici yanlışsa aşağıdaki her bekçi yanlış yolu sınar."""
    assert bool(_glob_regex(kaynak).match(yol)) is beklenen, (
        f"{kaynak!r} ~ {yol!r}: emülatör {beklenen} veriyor")


@pytest.mark.parametrize("kaynak", (
    "/assets/!(ry-*).js", "/a/+(b)", "/a/{b,c}.js", "/a/[bc].js",
    "/a/@(b|c*).js", "/a/*(b).js",
))
def test_eslestirici_anlamadigi_kalibi_reddeder(kaynak):
    """Anlamadığı yapıyı sessizce düz metin sayan eşleştirici, o kaynağı
    hiçbir yola uymuyor sanır ve bekçiler yeşil kalır."""
    with pytest.raises(ValueError):
        _glob_regex(kaynak)


# --- çerçeve yasağı (HOST-01) ----------------------------------------------

def test_hassas_yollar_cerceveye_konamaz():
    yollar = _istek_yollari()
    for onek in _HASSAS:
        kapsam = [y for y in yollar if y.startswith(onek)]
        # Boş kapsam bekçiyi kör yapar: klasör taşınırsa burada patlasın.
        assert kapsam, f"{onek} altında sunulan yol yok — klasör mü taşındı?"
        for y in kapsam:
            b = _basliklar(y)
            assert b.get("x-frame-options") == {"DENY"}, (
                f"{y}: X-Frame-Options DENY değil: {b.get('x-frame-options')}")
            assert b.get("content-security-policy") == {
                "frame-ancestors 'none'"}, (
                f"{y}: CSP frame-ancestors 'none' değil: "
                f"{b.get('content-security-policy')}")


def test_cerceve_yasagi_ayrilmis_yollara_ve_tum_siteye_yazilmaz():
    """Çerçeve yasağı Firebase'in `/__/auth/iframe` yardımcısına ulaşırsa
    panel ve pano Google girişi iki ana makine sınıfında da kırılır:
    rytho.app'te de, çünkü orada çerçeve aynı siteden sunulan
    rhytoai.firebaseapp.com'dan geliyor (modül başlığı)."""
    yasaklayanlar = []
    for kural in _kurallar():
        for b in kural.get("headers", []):
            anahtar, deger = b["key"].lower(), b["value"].lower()
            if anahtar == "x-frame-options" or (
                    anahtar == "content-security-policy"
                    and "frame-ancestors" in deger):
                yasaklayanlar.append(kural)
                break
    assert yasaklayanlar, "çerçeve yasağı taşıyan kural yok (bekçi kör)"
    for kural in yasaklayanlar:
        for y in _AYRILMIS:
            assert not _eslesir(kural, y), (
                f"{kural.get('source') or kural.get('regex')!r} çerçeve "
                f"yasağını {y} yoluna da uyguluyor")


def test_csp_yalniz_frame_ancestors_tasir():
    """Satır içine izin vermeyen bir `script-src`, kademeli giriş betiğini
    ve yazı tipi bağlantısının `onload`unu engeller (modül başlığı)."""
    for kural in _kurallar():
        for b in kural.get("headers", []):
            if b["key"].lower() != "content-security-policy":
                continue
            yonergeler = [p.strip() for p in b["value"].split(";") if p.strip()]
            assert yonergeler and all(
                p.lower().startswith("frame-ancestors") for p in yonergeler), (
                f"{kural.get('source')!r}: CSP frame-ancestors dışında yönerge "
                f"taşıyor: {b['value']!r}")


def test_cross_origin_opener_policy_yok():
    """COOP `same-origin` signInWithPopup bağını koparır (modül başlığı)."""
    for kural in _kurallar():
        for b in kural.get("headers", []):
            assert b["key"].lower() != "cross-origin-opener-policy", (
                f"{kural.get('source')!r}: COOP {b['value']!r} — Google "
                f"girişi açılır pencereyle yapılıyor, önce iki girişi ölç")


def test_nosniff_ve_referrer_policy_tum_sitede():
    yollar = [y for y in _istek_yollari() if not _nokta_bolutlu(y)]
    assert len(yollar) > 20, f"sunulan yol sayısı şüpheli az: {len(yollar)}"
    for y in yollar:
        b = _basliklar(y)
        assert b.get("x-content-type-options") == {"nosniff"}, (
            f"{y}: X-Content-Type-Options nosniff almıyor")
        assert b.get("referrer-policy") == {"strict-origin-when-cross-origin"}, (
            f"{y}: Referrer-Policy strict-origin-when-cross-origin almıyor: "
            f"{b.get('referrer-policy')}")


# --- önbellek (HOST-05) ve çakışma ---------------------------------------

#: HTML'in alabileceği kararlar: ikisinde de tarayıcı sayfayı her yüklemede
#: sunucuya sorar. `max-age` taşıyan bir HTML kararı `04212e4`'ün
#: kapattığı kusuru geri getirir (commit mesajı: Firebase varsayılanı 1
#: saatti, her site güncellemesi ziyaretçiye 1 saat geç ulaşıyordu).
_HTML_KARARLARI = ({"no-cache"}, {"no-store"})


def test_html_donen_her_istek_tek_ve_bayatlamayan_onbellek_karari_tasir():
    """Kök `/`, dizin istekleri (`/i/`, `/r/`, `/en/`), yeniden yazılan
    istekler ve hedefleri dahil: HTML dönen her istek yolu TEK bir önbellek
    kararı alır ve o karar `no-cache` ya da `no-store`dur. İstek yolu da
    yeniden yazma hedefi de sınanır — üretimin hangisini eşleştirdiği
    ölçülmedi (modül başlığı). Sınır: "her istek" dosyaya ya da yeniden
    yazmaya karşılık gelen istekler demek; bilinmeyen bir yolun 404.html
    yanıtı modellenmedi."""
    ornekler = _yeniden_yazma_ornekleri()
    assert ornekler, "statik sayfaya yeniden yazma yok — /i/ ve /r/ nerede?"
    yollar = _html_istek_yollari()
    beklenen = {"/", "/i/", "/r/", "/en/", "/i/ornek", "/r/ornek",
                "/i/index.html", "/r/index.html", "/index.html"}
    assert beklenen <= set(yollar), (
        f"HTML istek listesi eksik (bekçi kör): {sorted(beklenen - set(yollar))}")
    for y in yollar:
        cc = _basliklar(y).get("cache-control")
        assert cc in _HTML_KARARLARI, (
            f"{y}: Cache-Control {cc} — HTML için tek bir no-cache ya da "
            f"no-store bekleniyor (yoksa Hosting varsayılanına kalır)")


def test_hicbir_yol_ayni_basliga_iki_deger_almaz():
    """İki değer = öncelik kuralına bağımlılık; o kural belgede
    doğrulanamadı ve 2026-09-28 ölçümü iki açıklamayı ayıramıyor."""
    cakisanlar = []
    for y in _istek_yollari() + list(_AYRILMIS):
        for anahtar, degerler in _basliklar(y).items():
            if len(degerler) > 1:
                cakisanlar.append(f"{y} {anahtar}: {sorted(degerler)}")
    assert not cakisanlar, "aynı başlığa iki kural:\n" + "\n".join(cakisanlar)


def test_her_varlik_dosyasi_tek_onbellek_karari_tasir():
    """`/assets/**` daraltıldığı için yeni bir dosya kararsız kalabilir; bu
    test o an kırmızıya döner. (HTML'in kararı yukarıdaki istek yolu
    testinde.)"""
    yollar = [y for y in _dosya_yollari() if y.startswith("/assets/")]
    assert yollar, "/assets/ altında dosya yok (bekçi kör)"
    for y in yollar:
        cc = _basliklar(y).get("cache-control")
        assert cc and len(cc) == 1, (
            f"{y}: önbellek kararı yok ya da çakışıyor ({cc}) — firebase.json "
            f"Cache-Control kurallarına ekle")
    # Giriş zincirinin paylaşılan betikleri ve özel klasörler no-store kalır:
    # bayat bir ry-auth.js / appcheck.js paneli de panoyu da girişsiz bırakır.
    giris = [y for y in _dosya_yollari()
             if re.fullmatch(r"/assets/(ry-[^/]*|appcheck)\.js", y)]
    assert len(giris) >= 3, f"giriş zinciri betikleri bulunamadı: {giris}"
    ozel = [y for y in _istek_yollari() if y.startswith(_HASSAS)]
    for y in giris + ozel:
        assert _basliklar(y).get("cache-control") == {"no-store"}, (
            f"{y}: no-store değil")


# --- hukuk sayfalarında iletişim bağlantısı (H16 asgari) -----------------

_ADRES = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def _mailto_hedefleri(href: str | None) -> list[str] | None:
    """`mailto:` bağlantısının alıcıları (küçük harf); mailto değilse None.

    RFC 6068'in yazım serbestlikleri yazım olarak çivilenmesin diye
    çözülür: şema büyük/küçük harf duyarsız (`MAILTO:`), `?` sonrası başlık
    alanları (`?subject=hesap%20silme`) alıcıya dahil değil, alıcı yüzde
    kodlu ya da virgülle birden çok olabilir. Adres karşılaştırması büyük/
    küçük harf duyarsız.
    """
    if not href or not href.lower().startswith("mailto:"):
        return None
    alicilar = unquote(href[len("mailto:"):].split("?", 1)[0])
    return [a.strip().lower() for a in alicilar.split(",") if a.strip()]


class _AdresTarayici(HTMLParser):
    """Görünen metindeki her adresi, içinde bulunduğu `<a href>` ile eşler;
    sayfadaki her mailto bağlantısını ayrıca toplar.

    Yorumlar `handle_comment`e gider, `handle_data`ya değil: adresi ANLATAN
    bir HTML yorumu bu bekçiyi yanıltamaz (CLAUDE.md §5). `<script>` ve
    `<style>` içeriği de görünen metin değildir, sayılmaz.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._hrefler: list[str | None] = []
        self._gizli = 0
        self.gorunen: list[tuple[str, str | None]] = []
        self.mailto: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._gizli += 1
        elif tag == "a":
            href = dict(attrs).get("href")
            self._hrefler.append(href)
            if _mailto_hedefleri(href) is not None:
                self.mailto.append(href)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._gizli = max(0, self._gizli - 1)
        elif tag == "a" and self._hrefler:
            self._hrefler.pop()

    def handle_data(self, data):
        if self._gizli:
            return
        href = self._hrefler[-1] if self._hrefler else None
        for m in _ADRES.finditer(data):
            self.gorunen.append((m.group(0), href))


def _iletisim_ihlalleri(html: str) -> list[str]:
    """Bir sayfadaki iletişim bağlantısı ihlalleri; boşsa sayfa temiz.

    İki yön: (1) görünen her adres bir bağlantının İÇİNDE, o bağlantı mailto
    ve alıcıları arasında o adres var; (2) her mailto alıcısı sayfada METİN
    olarak da yazılı. Bağlantı metni serbest ("bize yazın" olabilir) ama
    hukuk metni adresi yazılı veriyor ve metin bekçileri onu çiviliyor;
    adres yalnız href'te kalsaydı e-posta istemcisi tanımlı olmayan
    ziyaretçi onu okuyamazdı.
    """
    t = _AdresTarayici()
    t.feed(html)
    t.close()
    ihlaller = []
    for adres, href in t.gorunen:
        hedefler = _mailto_hedefleri(href)
        if href is None:
            ihlaller.append(f"{adres} görünüyor ama bir bağlantının içinde "
                            f"değil — tıklanamıyor")
        elif hedefler is None:
            ihlaller.append(f"{adres} bir bağlantının içinde ama bağlantı "
                            f"mailto değil (href={href!r})")
        elif adres.lower() not in hedefler:
            ihlaller.append(f"{adres} yazan bağlantı başka bir adrese gidiyor "
                            f"(href={href!r})")
    yazili = {a.lower() for a, _ in t.gorunen}
    for href in t.mailto:
        for hedef in _mailto_hedefleri(href):
            if hedef not in yazili:
                ihlaller.append(f"mailto alıcısı {hedef} sayfada yazılı değil "
                                f"(href={href!r}) — bağlantı metni serbest, "
                                f"adres metinde görünür kalmalı")
    return ihlaller


def test_hukuk_sayfalarinda_destek_adresi_mailto_baglantisi():
    sayfalar = (sorted((_WEB / "legal").glob("*.html"))
                + sorted((_WEB / "en" / "legal").glob("*.html")))
    assert len(sayfalar) >= 6, f"hukuk sayfası sayısı düştü: {len(sayfalar)}"
    toplam = 0
    for p in sayfalar:
        metin = p.read_text(encoding="utf-8")
        t = _AdresTarayici()
        t.feed(metin)
        t.close()
        toplam += len(t.gorunen)
        ihlaller = _iletisim_ihlalleri(metin)
        assert not ihlaller, (
            f"{p.relative_to(_KOK).as_posix()}:\n" + "\n".join(ihlaller))
    assert toplam > 0, "hukuk sayfalarında hiç adres bulunamadı (bekçi kör)"


def test_iletisim_bekcisinin_DISI_var():
    """Meşru yazımlar geçer, değişmezi bozan her biçim yakalanır. Bu test
    olmasa bekçinin ilk hâli gibi tek bir yazımı (`href == "mailto:" +
    metin`) çivileyen bir sürüm de, hiçbir şeyi yakalamayan bir sürüm de
    yeşil kalırdı."""
    a = "destek@ornek.app"
    gecer = (
        f'<p><a href="mailto:{a}">{a}</a></p>',
        f'<p><a href="mailto:{a}?subject=hesap%20silme">{a}</a></p>',
        f'<p><a href="MAILTO:{a}">{a}</a></p>',
        f'<p><a href="mailto:Destek@Ornek.app">{a}</a></p>',
        f'<p>Adres: <a href="mailto:{a}">{a}</a>. '
        f'<a href="mailto:{a}?subject=x">Bize yazın</a>.</p>',
        f'<!-- eski adres {a} düz metindi --><p>adres yok</p>',
        f'<script>var e = "{a}";</script><p>adres yok</p>',
    )
    for html in gecer:
        assert not _iletisim_ihlalleri(html), (
            f"bekçi fazla dar: {html!r} → {_iletisim_ihlalleri(html)}")
    yakalanir = (
        f"<p>{a}</p>",
        f'<p><strong>{a.replace("@", "&#64;")}</strong></p>',
        f'<p><a href="https://ornek.app">{a}</a></p>',
        f'<p><a href="mailto:baska@ornek.app">{a}</a></p>',
        f'<p><a href="mailto:{a}">Bize yazın</a></p>',
    )
    for html in yakalanir:
        assert _iletisim_ihlalleri(html), f"bekçi kör: {html!r}"
