"""Davet karşılama sayfası (/i) — davet bağlantısı uygulamada AÇILAMADIĞINDA
görünen yüzey.

Sayfa tek dilli Türkçeydi: davet akışı kapalı testin sosyal katmanını ölçen
tek yol ve davetli tarafta uygulama kurulu değilse işletim sistemi App
Links'i çözemeyip bu sayfayı açıyor. İngilizce telefondaki davetli tamamen
Türkçe bir karşılama görüyordu. Android'de uygulama kuruluysa App Links
sayfayı atladığı için kusur iç testte görünmez — tam da yeni testçide çıkar.
Aynı depoda doğru desen vardı (web/auth/action/index.html), buraya
uygulanmamıştı.

2026-12-20 turu üç kusuru kapattı, her biri burada bir değişmezle tutuluyor:

* **iPhone çıkmaz sokağı.** iPhone'lu davetli yalnız bir Play düğmesi ve
  "kuruluysa doğrudan açılır" notu görüyordu; sayfa iOS sürümünün henüz
  olmadığını hiç söylemiyordu, kardeş sayfa (`web/r/`) söylüyordu. Eski
  bekçi ("iOS kapsam dışı") bunu KORUYORDU ve bir değişmezi değil tek bir
  yazımı tutuyordu. Şimdi: algılama `web/r/` ile aynı, App Store adresi
  yalnız sayısal kimlik kapısında, "Uygulamada aç" uygulamanın `applinks:`
  listesindeki DİĞER host'a gidiyor.
* **Ölçülmemiş durum beyanı.** Gövde "seni arkadaş olarak ekledi, daveti
  kabul et" diyordu. Davet sunucuda bir kayıt değil, yalnız bir bağlantı
  (`inviteLinkFor`): uygulama onu açınca ekleme sayfasını gönderenin adıyla
  dolduruyor ve daveti ALICI gönderiyor (`friends_screen.dart` prefill).
* **Süzülmeyen yol.** Yoldaki her metin marka renginde '@' ile basılıyordu
  ve bozuk yüzde kodlaması betiği yarıda kesiyordu. Şimdi uygulamanın
  süzgeci (`usernameFromInviteLink`) birebir, aynı sırayla.

2026-12-21 çürütme turunun ekledikleri:

* **Masaüstü ve iPad dalı.** Android ile aynı dala düşüyorlardı: kuramayacakları
  bir Play düğmesi ve "kurduktan sonra bir kez daha dokun" notu, platforma
  dair tek olgu yok. Şimdi durum satırı iki platformun bugünkü hâlini
  söylüyor (iPhone dalıyla aynı `APPSTORE_ID` kapısında) ve not bağlantıyı
  telefonda açmayı söylüyor. Play düğmesi kalıyor (Play web sayfası).
* **`[hidden]` kuralı.** Düğmeleri gizleyen tek şey sayfadaki
  `[hidden] { display: none !important; }`; davranış testi sahte DOM'da
  `.hidden` özelliğine baktığı için CSS'i hiç görmüyordu.

`node` varsa sayfanın betiği sahte bir DOM'da senaryo senaryo koşturulur;
yoksa davranış testi atlanır (Windows makinesinde node kurulu olmayabilir),
kaynak bekçileri her makinede koşar.

Çalıştırma:
    .venv\\Scripts\\python.exe -m pytest tests/test_davet_sayfasi.py -q
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
from urllib.parse import urlsplit

import pytest

_KOK = pathlib.Path(__file__).resolve().parents[2]
_SAYFA = _KOK / "web" / "i" / "index.html"
_ORTAK_SAYFA = _KOK / "web" / "r" / "index.html"
_DEEP_LINKS = _KOK / "apps" / "mobile" / "lib" / "core" / "deep_links.dart"
_AASA = _KOK / "web" / ".well-known" / "apple-app-site-association"
_ENTITLEMENTS = (_KOK / "apps" / "mobile" / "ios" / "Runner"
                 / "RunnerRelease.entitlements")


def _metin() -> str:
    return _SAYFA.read_text(encoding="utf-8")


def _yorumsuz() -> str:
    """Sayfayı HTML yorumları ATILMIŞ hâlde döndürür.

    ⚠️ Bir kez bu teste kendi yorumumuz takıldı: kaldırılan düğmenin neden
    kaldırıldığını anlatan yorum `href="#"` dizesini kelimesi kelimesine
    içeriyordu ve "çalışmayan düğme yok" iddiası sahte hata verdi. Aynı
    tuzak `infra/build-aab.ps1` izin kapısında da yaşandı: bir şeyin
    YOKLUĞUNU arayan bekçi, o şeyi ANLATAN yorumu görmemeli.
    """
    return re.sub(r"(?s)<!--.*?-->", "", _metin())


# ---------------------------------------------------------------------------
# Betik okuma: yorumlar atılır, dize ve düzenli ifade literalleri işaretlenir
# ---------------------------------------------------------------------------

#: Bu karakterlerden sonra gelen `/` bölme değil düzenli ifade başlatır.
_REGEX_ONCESI = frozenset("(,=:[!&|?{};+-*%<>~^")


def _js_tara(kod: str) -> tuple[str, list[bool]]:
    """Yorumları atılmış betik + karakter başına "literal içinde mi" maskesi.

    İki iş birden, çünkü ikisi de aynı taramayı ister. Yorumlar atılır:
    bir şeyin YOKLUĞUNU arayan bekçi onu ANLATAN yorumu görmemeli (App
    Store kapısını anlatan bir yorum `apps.apple.com` dese kapı dışında
    sayılırdı). Maske, blok sınırı bulunurken literal içindeki parantezi
    saydırmaz: bir dizedeki ya da düzenli ifadedeki `{`/`}` (`{3,20}` gibi
    bir niceleyici) sayılsaydı `if`/`try` gövdesinin sonu kayardı. Dize
    sırayla taranırken tüketildiği için `'https://…'` içindeki `//` yorum
    sanılmaz.
    """
    cikti: list[str] = []
    maske: list[bool] = []

    def ekle(parca: str, literal: bool) -> None:
        cikti.append(parca)
        maske.extend([literal] * len(parca))

    onceki = ""
    i, n = 0, len(kod)
    while i < n:
        c = kod[i]
        if kod.startswith("//", i):
            j = kod.find("\n", i)
            i = n if j < 0 else j
            ekle(" ", False)
            continue
        if kod.startswith("/*", i):
            i = kod.index("*/", i + 2) + 2
            ekle(" ", False)
            continue
        if c in "'\"`":
            j = i + 1
            while kod[j] != c:
                j += 2 if kod[j] == "\\" else 1
            ekle(kod[i:j + 1], True)
            onceki, i = c, j + 1
            continue
        if c == "/" and (not onceki or onceki in _REGEX_ONCESI):
            j, sinif = i + 1, False
            while True:
                d = kod[j]
                if d == "\\":
                    j += 2
                    continue
                if d == "[":
                    sinif = True
                elif d == "]":
                    sinif = False
                elif d == "/" and not sinif:
                    break
                j += 1
            j += 1
            while j < n and kod[j].isalpha():
                j += 1
            ekle(kod[i:j], True)
            onceki, i = "/", j
            continue
        ekle(c, False)
        if not c.isspace():
            onceki = c
        i += 1
    return "".join(cikti), maske


def _betik(yol: pathlib.Path = _SAYFA) -> str:
    sayfa = yol.read_text(encoding="utf-8")
    m = re.search(r"<script>(.*?)</script>", sayfa, re.S)
    assert m, f"{yol}: <script> bloğu yok"
    return m.group(1)


def _js(yol: pathlib.Path = _SAYFA) -> tuple[str, list[bool]]:
    return _js_tara(_betik(yol))


def _esi(kod: str, maske: list[bool], ac: int) -> int:
    """`kod[ac]` bir `(` ya da `{`; literal dışındaki eşinin konumu."""
    acan = kod[ac]
    kapa = {"(": ")", "{": "}"}[acan]
    derinlik = 0
    for i in range(ac, len(kod)):
        if maske[i]:
            continue
        if kod[i] == acan:
            derinlik += 1
        elif kod[i] == kapa:
            derinlik -= 1
            if derinlik == 0:
                return i
    raise AssertionError(f"{acan!r} kapanmıyor (konum {ac})")


def _bloklar(kod: str, maske: list[bool],
             desen: str) -> list[tuple[str, int, int]]:
    """`if (…) {` ya da `try {` bloklarının (koşul, gövde başı, gövde sonu).

    Desen `(` ya da `{` ile biter; gövdesiz `if` (süslü parantezsiz) atlanır —
    o biçimde kapı tek bir deyimi korur ve burada blok sayılmaz.
    """
    sonuc = []
    for m in re.finditer(desen, kod):
        if maske[m.start()]:
            continue
        i, kosul = m.end() - 1, ""
        if kod[i] == "(":
            j = _esi(kod, maske, i)
            kosul = kod[i + 1:j]
            i = j + 1
            while kod[i].isspace():
                i += 1
            if kod[i] != "{":
                continue
        sonuc.append((kosul, i, _esi(kod, maske, i)))
    return sonuc


def _js_dize(ham: str) -> str:
    return re.sub(r"\\(.)", r"\1", ham)


def _sozluk() -> dict[str, dict[str, str]]:
    """`var T = { tr: {…}, en: {…} }` → {"tr": {anahtar: metin}, "en": …}."""
    kod, maske = _js()
    bas = re.search(r"var T = \{", kod)
    assert bas, "T sözlüğü yok"
    son = _esi(kod, maske, bas.end() - 1)
    sonuc: dict[str, dict[str, str]] = {}
    for dil in ("tr", "en"):
        m = re.compile(rf"\b{dil}:\s*\{{").search(kod, bas.end(), son)
        assert m, f"T sözlüğünde {dil} dalı yok"
        blok = kod[m.end():_esi(kod, maske, m.end() - 1)]
        ciftler = re.findall(r"(\w+):\s*'((?:[^'\\]|\\.)*)'", blok)
        # Tek tırnaklı olmayan bir değer (çift tırnak, ifade) okunmadan
        # kalsaydı "iki dil aynı anahtarlar" iddiası onu hiç görmezdi.
        assert len(ciftler) == len(re.findall(r"^\s*\w+:", blok, re.M)), (
            f"T.{dil} içinde tek tırnaklı dize olmayan bir değer var")
        sonuc[dil] = {a: _js_dize(d) for a, d in ciftler}
    return sonuc


def _applinks_hostlari() -> set[str]:
    ent = _ENTITLEMENTS.read_text(encoding="utf-8")
    return set(re.findall(r"<string>applinks:([^<]+)</string>", ent))


def test_sayfa_dil_seciyor():
    metin = _metin()
    assert "navigator.language" in metin, (
        "dil seçimi yok: sayfa tarayıcı diline bakmalı "
        "(web/auth/action/index.html ile aynı desen)")
    assert "document.documentElement.lang" in metin
    for anahtar in ("tr: {", "en: {"):
        assert anahtar in metin, f"{anahtar} sözlüğü yok"


def test_gorunen_metinler_sozlukten_yaziliyor():
    """Gövdeye gömülü Türkçe kalırsa İngilizce dal onu değiştirmez.

    Liste elle yazılmıyor, sayfadan okunuyor: `<main>` içindeki HER kimlikli
    öğe betikten yazılmalı. Elle tutulan liste, yeni eklenen bir metin
    öğesini (iPhone durum satırı gibi) hiç görmezdi.
    """
    html = _yorumsuz()
    main = re.search(r"<main>(.*?)</main>", html, re.S)
    assert main, "<main> yok"
    kimlikler = set(re.findall(r'\bid="([^"]+)"', main.group(1)))
    assert {"baslik", "govde", "play", "not", "username"} <= kimlikler, (
        f"beklenen öğeler sayfada yok: {sorted(kimlikler)}")
    kod, _ = _js()
    yazilmayan = sorted(k for k in kimlikler
                        if f"getElementById('{k}')" not in kod)
    assert not yazilmayan, f"sözlükten yazılmayan öğeler: {yazilmayan}"


def test_sozlukte_iki_dil_ayni_anahtarlari_tasiyor_ve_her_gonderme_tanimli():
    """Bir dilde eksik anahtar JS'te HATA DEĞİL: değer `undefined` olur,
    hiçbir şey fırlatılmaz ve satır metinsiz kalır. iPhone metinleri yalnız
    iPhone'da okunduğu için masaüstünden bakan kimse eksikliği görmez —
    "iPhone dalı varsa TR ve EN metni sözlükte" iddiası tam bu."""
    sozluk = _sozluk()
    tr, en = sozluk["tr"], sozluk["en"]
    assert set(tr) == set(en), (
        f"yalnız tr: {sorted(set(tr) - set(en))}, "
        f"yalnız en: {sorted(set(en) - set(tr))}")
    bos = [f"{d}.{a}" for d, s in sozluk.items() for a, v in s.items()
           if not v.strip()]
    assert not bos, f"boş metin: {bos}"
    kod, maske = _js()
    gonderilen = set(re.findall(r"\bT\.(\w+)", kod))
    assert not gonderilen - set(tr), (
        f"sözlükte olmayan göndermeler: {sorted(gonderilen - set(tr))}")
    # Ters yön: okunmayan anahtar, çevirisi sessizce bayatlayan anahtardır.
    assert not set(tr) - gonderilen, (
        f"hiç okunmayan anahtarlar: {sorted(set(tr) - gonderilen)}")

    # iPhone dalı varsa durum satırı iki dilde de iPhone'u anar; boş ya da
    # alakasız bir metin yukarıdaki eşitlikten geçerdi. Masaüstü dalının
    # durum satırı İKİ platformu da anar: ziyaretçinin hangi telefonu
    # olduğunu sayfa bilmiyor.
    dallar = {"iphone": ("iphone", ("iPhone",)),
              "android": ("masaustu", ("Android", "iPhone"))}
    gorulen = set()
    for kosul, bas, son in _bloklar(kod, maske, r"\bif\s*\("):
        for isaret, (anahtar, platformlar) in dallar.items():
            if isaret not in kosul:
                continue
            gorulen.add(isaret)
            assert re.search(rf"\bT\.{anahtar}\b", kod[bas:son]), (
                f"{isaret} dalı durumu söylemiyor (T.{anahtar} yok)")
            for platform in platformlar:
                assert platform in tr[anahtar] and platform in en[anahtar], (
                    f"T.{anahtar} {platform}'u anmıyor")
    assert gorulen == set(dallar), f"platform dalları bulunamadı: {gorulen}"


def test_ingilizce_karsiliklar_var():
    en = " ".join(_sozluk()["en"].values())
    for beklenen in ("Get it on Google Play", "You have an invitation on Rytho",
                     "A friend of yours", "is inviting you to Rytho",
                     "Rytho for iPhone is on the way", "Open in the app",
                     "the iPhone version is on the way"):
        assert beklenen in en, f"İngilizce metin eksik: {beklenen!r}"


#: Var olmayan bir istek, ekleme ya da arkadaşlık durumunu beyan eden
#: KALIPLAR: (desen, neden, desenin yakaladığı örnek). Kelime başına ve
#: KAPALI ek listesiyle (CLAUDE.md §5): ham alt dize "ekle" doğru cümledeki
#: "ekleme sayfası"na, "accept" "acceptable"a takılırdı.
#:
#: Asıl ayrım ÖZNE: gönderenin yapmış olduğu bir iş ("seni ekledi",
#: "istek gönderdi", "sent you a request") yanlıştır; alıcının yapacağı
#: iş ("daveti oradan sen gönderirsin") doğrudur. Sözcük bekçisi özneyi
#: okuyamadığı için ayrımı zaman ve kişi ekleriyle YAKLAŞIK kuruyor;
#: kalıplar bazı 2. kişi gelecek biçimlerini de yakalar, yani alıcıyı
#: anlatan doğru bir cümle de kırmızı verebilir — o durumda kalıp
#: daraltılır ve örneği DIŞI testine eklenir. "İstek"
#: ve "friend request" sözcükleri tek başına yasak değil ("isteğini oradan
#: sen gönderirsin" doğru bir cümle), yalnız gönderilmiş ya da var olan bir
#: istek olarak kurulduklarında.
#:
#: Sınır: bu bir SÖZCÜK bekçisi, cümlenin anlamını okumaz; tuttuğu şey bu
#: listedeki yazımlardır. Listede olmayan yeni bir yazım geçer — o yüzden
#: her kalıbın örneği var ve görülen her yeni yazım buraya kalıp + örnek
#: olarak girer.
_DURUM_BEYANI = (
    (r"\bekl(?:edi|emiş|iyor|eyecek|endi|enmiş|eniyor|enecek)"
     r"(?:m|n|k|z|um|uz|sin|sın|sun|siniz|sınız|niz|nız|ler|lar)?\b",
     "gönderen kimseyi eklemedi; bağlantı yalnız ekleme sayfasını doldurur",
     "seni arkadaş olarak ekliyor."),
    (r"\bliste(?:s|ler)i(?:ne|nde)\b",
     "kimse kimsenin listesine eklenmedi",
     "Arkadaşın seni arkadaş listesine aldı."),
    (r"\b(?:istek|isteğ(?:i|in|ini))\b(?:\s+\S+){0,3}?\s+"
     r"(?:gönder(?:di|miş|iyor|ildi|ilmiş|ecek)"
     r"|yolla(?:dı|mış|ndı|nmış|yacak)|yolluyor)"
     r"(?:m|n|k|z|sin|sın|niz|nız|ler|lar)?\b",
     "gönderen istek göndermedi; isteği alıcı gönderir",
     "sana Rytho'da arkadaşlık isteği gönderdi."),
    (r"\b(?:gönder(?:diği|ilen|ilmiş)|yolla(?:dığı|nan|nmış))\s+(?:\S+\s+)?"
     r"(?:istek|isteğ(?:i|in))\b",
     "gönderilmiş bir istek yok",
     "Arkadaşının gönderdiği istek uygulamada."),
    (r"\bkabul\b", "kabul edilecek bir istek yok; daveti alıcı gönderir",
     "Daveti kabul et."),
    (r"\bonayla(?:r|rsan|rsın|man|mak|maya|ması|yın|dı|dın|mış|ndı|nmış)?\b",
     "onaylanacak bir arkadaşlık yok",
     "Uygulamayı açıp onayla."),
    (r"\bbekl(?:iyor|eyen|emekte)(?:lar|ler)?\b",
     "sunucuda bekleyen bir davet kaydı yok",
     "Rytho'da seni bekleyen bir davet var."),
    (r"\barkadaş(?:\s+old(?:u|un|unuz|uk)|sın|sınız|ız)\b",
     "kimse arkadaş olmadı",
     "Artık arkadaşsınız."),
    (r"\barkadaşlığ(?:ı|ın|ınız|ımız|ınızı)\b",
     "kurulmuş bir arkadaşlık yok",
     "Arkadaşlığınız kuruldu."),
    (r"\b(?:added|adds|adding|will add)\s+you\b",
     "the sender added no one; the link only pre-fills the add-friend page",
     "added you as a friend."),
    (r"\b(?:their|his|her)\s+(?:friends?\s+)?list\b",
     "no one is on anyone's list yet",
     "You are on their friends list."),
    (r"\bsen(?:t|ds|ding)\s+you\s+(?:an?\s+)?(?:\w+\s+){0,2}?requests?\b",
     "the sender sent no request; the recipient sends it",
     "sent you a friend request."),
    (r"\b(?:have|has|got|received|there's|there\s+is)\s+an?\s+(?:new\s+)?"
     r"friend(?:ship)?\s+request\b",
     "no friend request exists",
     "You have a friend request from @gezgin."),
    (r"\baccept(?:s|ed|ing)?\b",
     "there is no request to accept; the recipient sends the invite",
     "Open the app to accept the invitation."),
    (r"\b(?:confirm(?:s|ed|ing)?|approv(?:e|es|ed|ing))\b",
     "there is no friendship to confirm",
     "Confirm it in the app."),
    (r"\b(?:waiting|awaits?|pending)\b", "no invitation is stored anywhere",
     "An invitation is waiting for you."),
    (r"\bbe\s+(?:your\s+|their\s+)?friends?\b",
     "no friendship request exists",
     "invited you to be friends."),
    (r"\b(?:the|your)\s+friendship\b|\b(?:are|you['’]re)\s+(?:now\s+)?friends\b",
     "no friendship exists yet",
     "You are now friends on Rytho."),
)


def _durum_beyani(metin: str) -> list[str]:
    return [neden for desen, neden, _ in _DURUM_BEYANI
            if re.search(desen, metin, re.I)]


def _gorunen_metinler() -> list[str]:
    """Ziyaretçinin ya da bağlantı önizlemesinin göreceği her metin: meta
    içerikleri, başlık, gövdenin düz metni ve sözlüğün iki dili. Yorumlar
    ve betik kodu dışarıda — eski metni ANLATAN yorum burada sayılmamalı."""
    html = _yorumsuz()
    meta = re.findall(r'<meta\s[^>]*content="([^"]*)"', html)
    baslik = re.findall(r"<title>(.*?)</title>", html, re.S)
    govde = re.sub(r"(?s)<script>.*?</script>", " ",
                   html[html.index("<body>"):])
    duz = re.sub(r"<[^>]+>", " ", govde)
    return (meta + baslik + [duz]
            + [v for s in _sozluk().values() for v in s.values()])


def test_sayfa_olmayan_bir_istegi_ya_da_arkadasligi_beyan_eden_kaliplari_tasimiyor():
    """Davet bir BAĞLANTI, sunucuda bekleyen bir istek değil.

    `inviteLinkFor` yalnız `rytho.app/i/<ad>` adresini kurar; hiçbir kenar
    yazılmaz. Uygulama bağlantıyı açınca ekleme sayfasını gönderenin adıyla
    doldurur ve "Davet gönder"e ALICI basar. Eski metin "seni arkadaş olarak
    ekledi, daveti kabul et" diyordu ve bağlantı önizlemesi (og:description)
    "Arkadaşın seni ekledi" — ikisi de var olmayan bir durumu beyan
    ediyordu ve kullanıcı uygulamada kabul edecek bir şey bulamazdı.

    Ad bilinçli olarak "kalıpları": bekçi `_DURUM_BEYANI`deki yazımları
    arar, cümlenin anlamını değil. İlk sürümü yalnız kaldırılan metnin
    kelimelerini tanıyordu ve çürütme turu (2026-12-21) beş doğal yeniden
    yazımın ondan geçtiğini ölçtü; beşi de artık listede
    (`test_durum_beyani_bekcisinin_DISI_var`).
    """
    for metin in _gorunen_metinler():
        bulunan = _durum_beyani(metin)
        assert not bulunan, f"{metin.strip()[:80]!r}: {bulunan}"


def test_durum_beyani_bekcisinin_DISI_var():
    """Her kalıp kendi örneğini yakalar (ölü kalıp yok); eski metinler ve
    çürütme turunda eski listeden geçen beş yeniden yazım yakalanır; alıcının
    yapacağını anlatan doğru cümleler ve tuzak kelimeler yakalanmaz. Bu test
    olmasa "beyan yok" iki sebeple yeşil çıkabilirdi: metin temiz olduğu
    için, ya da desenler hiçbir şeyi yakalamadığı için."""
    for desen, _, ornek in _DURUM_BEYANI:
        assert re.search(desen, ornek, re.I), (
            f"kalıp kendi örneğini yakalamıyor: {desen!r} ~ {ornek!r}")
    for eski in ("seni arkadaş olarak ekledi. Daveti kabul etmek için "
                 "uygulamayı aç.",
                 "Rytho'da seni bekleyen bir davet var.",
                 "Arkadaşın seni ekledi.",
                 "added you as a friend. Open the app to accept the "
                 "invitation.",
                 # Çürütme turunda (2026-12-21) eski listeden geçenler:
                 "sent you a friend request.",
                 "sana Rytho'da arkadaşlık isteği gönderdi.",
                 "seni arkadaş olarak ekliyor.",
                 "invited you; confirm the friendship in the app.",
                 "Arkadaşın seni arkadaş listesine aldı."):
        assert _durum_beyani(eski), f"bekçi kör: {eski!r}"
    for olgu in ("arkadaş ekleme sayfası onun adıyla dolu gelir",
                 "ona arkadaşlık isteğini oradan sen gönderirsin",
                 "Arkadaşın bu bağlantıyı sana gönderdi.",
                 "Arkadaşın seni Rytho'ya davet ediyor.",
                 "onu arkadaş listene eklersin",
                 "Your friend sent you this link.",
                 "you send them a friend request from there",
                 "add them to your list", "A friend of yours",
                 "You have an invitation on Rytho",
                 "bekletilir", "an acceptable link", "eklersin",
                 "Bir eklenti yükle.", "kabullenmek zor", "confirmation"):
        assert not _durum_beyani(olgu), (
            f"bekçi fazla geniş: {olgu!r} → {_durum_beyani(olgu)}")


def test_app_store_adresi_yalniz_sayisal_kimlik_kapisinda_dogar():
    """Hiçbir yere gitmeyen ya da var olmayan bir mağaza sayfasına giden düğme
    yok.

    Bu testin eski hâli "iOS kapsam dışı" diyordu ve iPhone algılamasının
    TEK bir yazımını (`iPad|iPhone|iPod`) yasaklıyordu: gerekçesi bayattı
    (App Store Connect kaydı açık, TestFlight'ta paket var) ve değişmez
    değil yazım tutuyordu — `/iPhone|iPod/` ondan geçiyordu, ama bir App
    Store öğesi (`id="appstore"`) eklemek onu kırmızıya çeviriyordu; yani
    iPhone çıkmaz sokağını KORUYORDU. Korunan şey aslında şu: App Store
    adresi yalnız sayısal `APPSTORE_ID` kapısının İÇİNDE kurulur, kimlik
    boşken hiç doğmaz. Ortak bağlantısı sayfasının kapısıyla aynı değişmez
    (`test_web_seo`), burada "kapıdan sonra" değil "kapının gövdesinde".
    """
    assert 'href="#"' not in _yorumsuz()
    kod, maske = _js()
    kimlik = re.search(r"var APPSTORE_ID = '([^']*)';", kod)
    assert kimlik, "APPSTORE_ID sabiti yok"
    assert re.fullmatch(r"\d*", kimlik.group(1)), (
        f"APPSTORE_ID yalnız rakam olabilir: {kimlik.group(1)!r}")
    statik = re.sub(r"(?s)<script>.*?</script>", " ", _yorumsuz())
    assert "apps.apple.com" not in statik, (
        "App Store adresi statik HTML'de: betikten bağımsız, kapısız görünür")
    # Olumsuz kapı (`if (!/…/.test(APPSTORE_ID))`, masaüstü durum satırı)
    # kapı SAYILMAZ: gövdesi tam da kimlik BOŞKEN koşar, oraya konan bir
    # App Store adresi kimliksiz doğardı.
    kapilar = [(a, b) for kosul, a, b in _bloklar(kod, maske, r"\bif\s*\(")
               if "APPSTORE_ID" in kosul and not kosul.lstrip().startswith("!")]
    assert kapilar, "APPSTORE_ID'ye bakan bir if bloğu yok"
    konumlar = [m.start() for m in re.finditer(r"apps\.apple\.com", kod)]
    assert konumlar, (
        "App Store adresi hiç kurulmuyor: kimlik dolduğu gün iPhone yine "
        "'hazırlanıyor' okur")
    disarida = [k for k in konumlar if not any(a < k < b for a, b in kapilar)]
    assert not disarida, (
        f"App Store adresi kimlik kapısının DIŞINDA kuruluyor "
        f"(konum {disarida})")


def test_app_store_kimligi_ortak_sayfasiyla_ayni():
    """İki sayfa aynı App Store kaydına gider. Yayın günü biri doldurulup
    öteki unutulursa aynı iPhone'da biri "hazırlanıyor", öteki "App Store'dan
    indir" der."""
    def kimlik(yol: pathlib.Path) -> str:
        kod, _ = _js(yol)
        m = re.search(r"var APPSTORE_ID = '([^']*)';", kod)
        assert m, f"{yol}: APPSTORE_ID sabiti yok"
        return m.group(1)

    assert kimlik(_SAYFA) == kimlik(_ORTAK_SAYFA)


def _ios_algilayicilari(yol: pathlib.Path) -> tuple[set[str], set[str]]:
    kod, _ = _js(yol)
    ua = set(re.findall(r"(/[^/\n]+/)\.test\(navigator\.userAgent\)", kod))
    platform = {p for p in ("maxTouchPoints", "navigator.platform", "MacIntel")
                if p in kod}
    return {d for d in ua if "iP" in d}, platform


def test_iphone_algilamasi_ortak_sayfasiyla_ayni():
    """iPad paritesi. Uygulama iPhone'a özel (sahip kararı 1,
    `TARGETED_DEVICE_FAMILY = 1`) ve ortak bağlantısı sayfası iPad'i
    masaüstü dalında bırakıyor. Bu sayfa iPadOS'u ayrıca yakalasaydı
    (`MacIntel` + `maxTouchPoints`) aynı iPad bir sayfada iPhone, ötekinde
    masaüstü dalını görürdü. iPad'i iPhone dalına almak sahibin kararı ve
    iki sayfada BİRLİKTE değişir."""
    davet = _ios_algilayicilari(_SAYFA)
    ortak = _ios_algilayicilari(_ORTAK_SAYFA)
    assert davet[0], "davet sayfasında iPhone algılaması yok"
    assert davet == ortak, f"davet {davet}, ortak bağlantısı {ortak}"


def test_kullanici_adi_deseni_uygulamanin_suzgeciyle_birebir():
    """Sayfa yoldaki adı uygulamanın davet süzgeciyle AYNI kuralla süzer.

    Ayrışırsa iki sessiz kusurdan biri olur: sayfa uygulamanın kutuya
    doldurmayacağı bir adı '@' ile basıp "onun adıyla dolu gelir" der, ya da
    dolduracağı bir adı anonim gösterir. Süzgecin kendisi de var: yoldaki
    her metin marka renginde basılsaydı rytho.app/i/<herhangi bir cümle>
    o cümleyi Rytho'nun ağzından söylerdi (metin enjeksiyonu; textContent
    olduğu için XSS değil). Sıra da kural: uygulama önce kırpıp küçültür,
    sonra desene bakar — tersinde `Gezgin` reddedilirdi.
    """
    dart = _DEEP_LINKS.read_text(encoding="utf-8")
    bas = dart.index("String? usernameFromInviteLink(")
    fonk = dart[bas:dart.index("\n}\n", bas)]
    desen = re.search(r"RegExp\(r'([^']+)'\)", fonk)
    assert desen, "usernameFromInviteLink içinde desen bulunamadı"
    assert fonk.index(".trim().toLowerCase()") < fonk.index(".hasMatch("), (
        "uygulamanın sırası değişti: sayfa da aynı sırayı izlemeli")

    kod, _ = _js()
    sayfa = re.search(r"var DESEN = /(.+?)/;", kod)
    assert sayfa, "sayfada kullanıcı adı deseni (DESEN) yok"
    assert sayfa.group(1) == desen.group(1), (
        f"sayfa {sayfa.group(1)!r}, uygulama {desen.group(1)!r}")
    assert kod.index(".trim().toLowerCase()") < kod.index("DESEN.test("), (
        "sayfa adı desene kırpıp küçültmeden bakıyor")


def test_yoldaki_ad_yalniz_try_icinde_cozuluyor():
    """Bozuk yüzde kodlaması (`/i/%E0%A4%A`) `decodeURIComponent`te URIError
    fırlatır; yakalanmazsa betik orada durur ve sayfanın geri kalanı hiç
    kurulmaz. Uygulama aynı sınıfı bilerek onarmıştı (`pathSegments`
    çözümü try içinde, bozuk bağlantı uygulamayı düşürüyordu)."""
    kod, maske = _js()
    tryler = [(a, b) for _, a, b in _bloklar(kod, maske, r"\btry\s*\{")]
    konumlar = [m.start() for m in re.finditer(r"\bdecodeURI(?:Component)?\(",
                                               kod)]
    assert konumlar, "yoldaki ad hiç çözülmüyor"
    disarida = [k for k in konumlar if not any(a < k < b for a, b in tryler)]
    assert not disarida, f"try dışında çözüm (konum {disarida})"


def test_uygulamada_ac_hedefi_evrensel_baglanti_hostu():
    """"Uygulamada aç"ın gittiği her host uygulamanın `applinks:` listesinde
    olmalı ve AASA o host'ta `/i/` yolunu uygulamaya bağlamalı — değilse iOS
    bağlantıyı uygulamaya DEVRETMEZ ve düğme yalnız sayfayı yeniden açar.
    Hedef, sayfanın KENDİ host'u olamaz: Universal Link aynı alan adı içinde
    tetiklenmez. Ortak bağlantısı sayfasındaki eşinin (`test_web_seo`) bir
    adım ötesi: yedek hedef de haritada bir ANAHTAR olmalı, yoksa yedeğe
    düşen bir host'ta yedek kendisine dönebilirdi."""
    kod, _ = _js()
    harita = re.search(r"var DIGER_HOST = \{([^}]*)\};", kod)
    assert harita, "DIGER_HOST haritası yok"
    ciftler = dict(re.findall(r"'([^']+)':\s*'([^']+)'", harita.group(1)))
    yedek = re.search(
        r"DIGER_HOST\[(?:window\.)?location\.hostname\]\s*\|\|\s*'([^']+)'",
        kod)
    assert ciftler and yedek, "Uygulamada aç hedefi okunamadı"
    alanlar = _applinks_hostlari()
    for kaynak, hedef in ciftler.items():
        assert hedef in alanlar, f"{hedef} applinks listesinde yok"
        assert hedef != kaynak, "aynı host: Universal Link tetiklenmez"
    assert yedek.group(1) in alanlar, f"{yedek.group(1)} applinks'te yok"
    assert yedek.group(1) in ciftler, (
        f"yedek hedef {yedek.group(1)!r} haritada anahtar değil: o host'ta "
        f"açılan sayfa kendisine yönlenir")

    aasa = json.loads(_AASA.read_text(encoding="utf-8"))
    yollar = {y for d in aasa["applinks"]["details"]
              if d.get("appID", "").endswith(".ai.rytho")
              for y in d.get("paths", [])}
    assert "/i/*" in yollar, f"AASA /i/ yolunu uygulamaya bağlamıyor: {yollar}"
    assert re.search(r"'/i/'\s*\+\s*encodeURIComponent\(kullanici\)", kod), (
        "Uygulamada aç davet yoluna (/i/<ad>) gitmiyor")


def _ust_duzey_css_kurallari(css: str) -> list[tuple[list[str], str]]:
    """(seçici listesi, bildirimler) — yalnız EN ÜST düzey kurallar.

    `@media` gibi bir kabın içindeki kural koşulludur; koşulsuz gizleme
    arayan bekçi onu saymamalı. Yorumlar önce atılır: kuralı ANLATAN bir
    yorum kuralın yerine geçmemeli.
    """
    css = re.sub(r"(?s)/\*.*?\*/", " ", css)
    kurallar, derinlik, bas, govde_bas, secici = [], 0, 0, 0, ""
    for i, c in enumerate(css):
        if c == "{":
            if derinlik == 0:
                secici, govde_bas = css[bas:i], i + 1
            derinlik += 1
        elif c == "}":
            derinlik -= 1
            if derinlik == 0:
                kurallar.append(([" ".join(s.split()) for s in secici.split(",")],
                                 css[govde_bas:i]))
                bas = i + 1
    return kurallar


def _sayfanin_stilleri(yol: pathlib.Path) -> list[tuple[str, str]]:
    """(kaynak adı, CSS) — sayfanın `<style>` blokları ve depodaki bağlı
    stil dosyaları. Dış adresler (yazı tipi) okunmaz."""
    html = re.sub(r"(?s)<!--.*?-->", "", yol.read_text(encoding="utf-8"))
    stiller = [(f"{yol.parent.name}/<style>", css)
               for css in re.findall(r"(?s)<style\b[^>]*>(.*?)</style>", html)]
    for etiket in re.findall(r"<link\b[^>]*>", html):
        if not re.search(r'\brel="stylesheet"', etiket):
            continue
        href = re.search(r'\bhref="(/[^"?#]+)', etiket)
        if href:
            dosya = _KOK / "web" / href.group(1).lstrip("/")
            stiller.append((href.group(1), dosya.read_text(encoding="utf-8")))
    return stiller


@pytest.mark.parametrize("yol", (_SAYFA, _ORTAK_SAYFA),
                         ids=lambda y: y.parent.name)
def test_hidden_ile_gizlenen_dugme_gercekten_gizlenir(yol: pathlib.Path):
    """`hidden` tek başına bir `.buton`u gizlemez.

    Tarayıcının `[hidden] { display: none }` varsayılanı yazar kuralının
    altında kalır ve ortak kabuk `.buton`a `display: inline-flex` veriyor
    (`web/assets/rytho.css`). Kural yokken gizlenen düğme (iPhone'da Play,
    href'siz App Store ve "Uygulamada aç") gerçek tarayıcıda görünür kalır;
    davranış testi sahte DOM'da yalnız `.hidden` özelliğine baktığı için bunu
    GÖREMEZ. `!important` şart: yoksa sonuç özgüllüğe ve sıraya kalır, daha
    özgül bir `main .buton { display: … }` düğmeyi yine gösterir.

    Bekçi bir yazımı değil sonucu arar: kural sayfanın `<style>`ında da
    bağlı stil dosyasında da olabilir, seçici `[hidden]` ya da `*[hidden]`;
    `@media` içindeki kural koşullu olduğu için sayılmaz. Sınır: daha dar
    bir seçiciyle (`.buton[hidden]`) çözülürse bu bekçi kızarır ve bilerek
    genişletilmesi gerekir. Ortak bağlantısı sayfası aynı mekanizmaya
    dayandığı için o da burada sınanır.
    """
    html = re.sub(r"(?s)<!--.*?-->", "", yol.read_text(encoding="utf-8"))
    gizli_dugme = [m for m in re.findall(r"<a\b[^>]*>", html)
                   if re.search(r'\bclass="[^"]*\bbuton\b', m)
                   and re.search(r"\shidden(?=[\s>])", m)]
    assert gizli_dugme, (
        f"{yol.parent.name}: hidden ile başlayan .buton yok — bekçinin öncülü "
        f"değişti, kapsamı yeniden düşün")
    for kaynak, css in _sayfanin_stilleri(yol):
        for seciciler, bildirim in _ust_duzey_css_kurallari(css):
            if not {"[hidden]", "*[hidden]"} & set(seciciler):
                continue
            if re.search(r"(?:^|;)\s*display\s*:\s*none\s*!\s*important\b",
                         bildirim.strip(), re.I):
                return
    pytest.fail(
        f"{yol.parent.name}: koşulsuz `[hidden] {{ display: none !important; }}` "
        f"kuralı yok — `.buton` inline-flex olduğu için gizlenen düğme "
        f"görünür kalır (taranan: "
        f"{[k for k, _ in _sayfanin_stilleri(yol)]})")


# ---------------------------------------------------------------------------
# Davranış — node varsa sayfanın betiği sahte bir DOM'da koşturulur
# ---------------------------------------------------------------------------

_NODE = shutil.which("node")

_UA = {
    "android": ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36"),
    "iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
               "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 "
               "Mobile/15E148 Safari/604.1"),
    # iPadOS 13+ Safari'nin varsayılanı: kendini Mac diye tanıtır.
    "ipad_masaustu": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                      "Version/17.5 Safari/605.1.15"),
    "ipad_eski": ("Mozilla/5.0 (iPad; CPU OS 12_5 like Mac OS X) "
                  "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/12.1 "
                  "Mobile/15E148 Safari/604.1"),
    "masaustu": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                 "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 "
                 "Safari/537.36"),
}

#: Sahte DOM: yalnız sayfanın kullandığı yüzey. `getElementById` sayfada
#: OLMAYAN bir kimliğe null döner — betikteki bir yazım hatası burada
#: TypeError olarak görünür, sessizce yeni öğe doğurmaz.
_KOSUM = r"""
'use strict';
const vm = require('vm');
const fs = require('fs');
const girdi = JSON.parse(fs.readFileSync(0, 'utf8'));
const sonuclar = girdi.senaryolar.map(function (s) {
  const ogeler = {};
  Object.keys(girdi.ogeler).forEach(function (id) {
    const ilk = girdi.ogeler[id];
    const nitelikler = Object.assign({}, ilk.attrs);
    ogeler[id] = {
      textContent: '',
      hidden: ilk.hidden,
      setAttribute: function (k, v) { nitelikler[k] = String(v); },
      getAttribute: function (k) { return k in nitelikler ? nitelikler[k] : null; },
      nitelikler: nitelikler
    };
  });
  const document = {
    title: '',
    documentElement: { lang: '' },
    getElementById: function (id) {
      return Object.prototype.hasOwnProperty.call(ogeler, id) ? ogeler[id] : null;
    }
  };
  const location = { pathname: s.yol, search: s.sorgu, hostname: s.host };
  const ortam = {
    window: { location: location },
    location: location,
    navigator: { userAgent: s.ua, language: s.dil },
    document: document,
    URLSearchParams: URLSearchParams
  };
  let hata = null;
  try { vm.runInNewContext(s.kod, ortam); } catch (e) { hata = String(e); }
  const durum = {};
  Object.keys(ogeler).forEach(function (id) {
    const o = ogeler[id];
    durum[id] = {
      metin: String(o.textContent),
      gizli: Boolean(o.hidden),
      href: o.nitelikler.href === undefined ? null : o.nitelikler.href
    };
  });
  return { hata: hata, durum: durum, baslik: document.title,
           lang: document.documentElement.lang };
});
process.stdout.write(JSON.stringify(sonuclar));
"""


def _ogeler() -> dict[str, dict]:
    """Gövdedeki kimlikli öğeler: başlangıçtaki `hidden` ve `href`."""
    html = _yorumsuz()
    sonuc = {}
    for m in re.finditer(r'<\w+\s([^>]*?\bid="([^"]+)"[^>]*)>',
                         html[html.index("<body>"):]):
        nitelik = m.group(1)
        href = re.search(r'\bhref="([^"]*)"', nitelik)
        sonuc[m.group(2)] = {
            "hidden": bool(re.search(r"(?:^|\s)hidden(?:\s|$)", nitelik)),
            "attrs": {"href": href.group(1)} if href else {},
        }
    return sonuc


def _kimlikli(kimlik: str) -> str:
    """Betiğin APPSTORE_ID'si `kimlik` olan kopyası — yayın gününün provası."""
    betik = _betik()
    yeni, n = re.subn(r"var APPSTORE_ID = '[^']*';",
                      f"var APPSTORE_ID = '{kimlik}';", betik)
    assert n == 1, "APPSTORE_ID sabiti yok ya da iki kez"
    return yeni


def _kos(senaryolar: list[dict]) -> dict[str, dict]:
    girdi = json.dumps({"ogeler": _ogeler(), "senaryolar": senaryolar})
    cikti = subprocess.run([_NODE, "-e", _KOSUM], input=girdi,
                           capture_output=True, text=True, encoding="utf-8",
                           timeout=60)
    assert cikti.returncode == 0, cikti.stderr
    return dict(zip((s["ad"] for s in senaryolar), json.loads(cikti.stdout)))


@pytest.mark.skipif(_NODE is None, reason="node kurulu değil")
def test_sayfa_davranisi_platform_ve_yol_senaryolarinda():
    """Kaynak bekçilerinin söylediğini betiğin kendisi yapıyor mu.

    Her senaryoda: betik fırlatmaz, `href="#"` doğmaz, App Store adresi
    yalnız iPhone + sayısal kimlik senaryosunda görünür ve görünen her
    "Uygulamada aç" sayfanın kendi host'u DIŞINDA, `applinks:` listesindeki
    bir host'a gider.
    """
    sozluk = _sozluk()
    tr, en = sozluk["tr"], sozluk["en"]
    bos = _kimlikli("")

    def senaryo(ad: str, kod: str = bos, ua: str = "android",
                yol: str = "/i/gezgin", sorgu: str = "",
                host: str = "rytho.app", dil: str = "tr-TR") -> dict:
        return {"ad": ad, "kod": kod, "ua": _UA[ua], "yol": yol,
                "sorgu": sorgu, "host": host, "dil": dil, "_ua": ua}

    liste = [
        senaryo("android"),
        senaryo("iphone", ua="iphone", yol="/i/Gezgin"),
        senaryo("iphone_diger_host", ua="iphone", host="rhytoai.web.app"),
        senaryo("iphone_kimlikli", kod=_kimlikli("123456789"), ua="iphone"),
        senaryo("iphone_harfli_kimlik", kod=_kimlikli("12ab"), ua="iphone"),
        senaryo("android_kimlikli", kod=_kimlikli("123456789")),
        senaryo("ipad_masaustu", ua="ipad_masaustu"),
        senaryo("ipad_eski", ua="ipad_eski"),
        senaryo("masaustu", ua="masaustu"),
        senaryo("masaustu_kimlikli", kod=_kimlikli("123456789"),
                ua="masaustu"),
        senaryo("masaustu_adsiz", ua="masaustu", yol="/i/"),
        senaryo("masaustu_ingilizce", ua="masaustu", dil="en-GB"),
        senaryo("bozuk_kodlama", yol="/i/%E0%A4%A"),
        senaryo("bozuk_ikinci_parca", yol="/i/gezgin/%E0"),
        senaryo("enjeksiyon", yol="/i/Hesab%C4%B1n%20kapat%C4%B1ld%C4%B1"),
        senaryo("kirpma", yol="/i/%20Gezgin%20"),
        senaryo("kisa", yol="/i/ab"),
        senaryo("adsiz", yol="/i/"),
        senaryo("iphone_bozuk", ua="iphone", yol="/i/%E0%A4%A"),
        senaryo("ingilizce", dil="en-US"),
        senaryo("iphone_elle_ingilizce", ua="iphone", sorgu="?lang=en"),
    ]
    sonuc = _kos(liste)
    alanlar = _applinks_hostlari()

    for s in liste:
        r = sonuc[s["ad"]]
        assert r["hata"] is None, f"{s['ad']}: betik fırlattı: {r['hata']}"
        hrefler = {k: v["href"] for k, v in r["durum"].items()
                   if v["href"] is not None}
        assert "#" not in hrefler.values(), f"{s['ad']}: href=\"#\""
        apple = [k for k, v in hrefler.items() if "apps.apple.com" in v]
        if s["ad"] == "iphone_kimlikli":
            assert apple == ["appstore"], f"{s['ad']}: {hrefler}"
        else:
            assert not apple, f"{s['ad']}: App Store adresi doğdu: {hrefler}"
        ac = r["durum"]["uygulamada"]
        if not ac["gizli"]:
            hedef = urlsplit(ac["href"]).hostname
            assert s["_ua"] == "iphone", f"{s['ad']}: iPhone dışında düğme"
            assert hedef in alanlar and hedef != s["host"], (
                f"{s['ad']}: Uygulamada aç {hedef!r}'e gidiyor")

    def d(ad: str) -> dict:
        return sonuc[ad]["durum"]

    # Play düğmesi Android'de ve masaüstünde (iPad dahil) görünür; App Store
    # ve "Uygulamada aç" bu dallarda hiç kurulmaz.
    android_dali = ("android", "android_kimlikli")
    masaustu_dali = ("masaustu", "ipad_masaustu", "ipad_eski",
                     "masaustu_kimlikli")
    for ad in android_dali + masaustu_dali:
        assert not d(ad)["play"]["gizli"], ad
        assert d(ad)["play"]["href"].startswith(
            "https://play.google.com/store/apps/details?id=ai.rytho"), ad
        assert d(ad)["play"]["metin"] == tr["magaza"], ad
        for oge in ("appstore", "uygulamada"):
            assert d(ad)[oge]["gizli"], f"{ad}: {oge} görünüyor"
        assert d(ad)["username"]["metin"] == "@gezgin", ad
        assert d(ad)["govde"]["metin"] == tr["govde"], ad

    # Android: kurulum notu ("bir kez daha dokun"), durum satırı yok.
    for ad in android_dali:
        assert not d(ad)["not"]["gizli"], ad
        assert d(ad)["not"]["metin"] == tr["not"], ad
        assert d(ad)["durum"]["gizli"], f"{ad}: durum görünüyor"

    # Masaüstü ve iPad: Android notu DEĞİL, bağlantıyı telefonda aç notu;
    # kimlik boşken iki platformun bugünkü hâli, doluyken "hazırlanıyor"
    # yazılmaz.
    for ad in masaustu_dali:
        assert not d(ad)["not"]["gizli"], ad
        assert d(ad)["not"]["metin"] == tr["masaustuNot"], ad
    for ad in ("masaustu", "ipad_masaustu", "ipad_eski"):
        assert not d(ad)["durum"]["gizli"], f"{ad}: durum gizli"
        assert d(ad)["durum"]["metin"] == tr["masaustu"], ad
    assert d("masaustu_kimlikli")["durum"]["gizli"], (
        "kimlik doluyken masaüstünde 'iPhone sürümü hazırlanıyor' yazıyor")
    ma = d("masaustu_adsiz")
    assert ma["not"]["gizli"], "ad yokken telefonda açmak hiçbir şey taşımaz"
    assert not ma["durum"]["gizli"] and not ma["play"]["gizli"]
    mi = d("masaustu_ingilizce")
    assert mi["durum"]["metin"] == en["masaustu"]
    assert mi["not"]["metin"] == en["masaustuNot"]

    # iPhone, kimlik yok: Play gizli, durum satırı, karşı host'a düğme.
    ip = d("iphone")
    assert ip["play"]["gizli"] and ip["appstore"]["gizli"]
    assert ip["appstore"]["href"] is None
    assert not ip["durum"]["gizli"] and ip["durum"]["metin"] == tr["iphone"]
    assert ip["username"]["metin"] == "@gezgin", "ad küçültülmedi"
    assert ip["uygulamada"]["href"] == "https://rhytoai.web.app/i/gezgin"
    assert ip["uygulamada"]["metin"] == tr["iosAc"]
    assert not ip["not"]["gizli"] and ip["not"]["metin"] == tr["iosNot"]
    assert (d("iphone_diger_host")["uygulamada"]["href"]
            == "https://rytho.app/i/gezgin")

    # Yayın günü provası: sayısal kimlik App Store düğmesini kurar ve
    # "hazırlanıyor" söylenmez; sayısal olmayan kimlik hiçbir şey kurmaz.
    ik = d("iphone_kimlikli")
    assert not ik["appstore"]["gizli"]
    assert ik["appstore"]["href"] == "https://apps.apple.com/tr/app/id123456789"
    assert ik["appstore"]["metin"] == tr["iosIndir"]
    assert ik["durum"]["gizli"] and ik["play"]["gizli"]
    ih = d("iphone_harfli_kimlik")
    assert ih["appstore"]["gizli"] and not ih["durum"]["gizli"]

    # Süzgeç: uygulamanın kabul etmeyeceği her ad anonim + tek cümle.
    for ad in ("bozuk_kodlama", "bozuk_ikinci_parca", "enjeksiyon", "kisa",
               "adsiz", "iphone_bozuk"):
        assert d(ad)["username"]["metin"] == tr["anonim"], ad
        assert d(ad)["govde"]["metin"] == tr["govdeAnonim"], ad
    assert d("kirpma")["username"]["metin"] == "@gezgin"
    ib = d("iphone_bozuk")
    assert ib["uygulamada"]["gizli"], "ad yokken düğme hiçbir şey taşımaz"
    assert ib["not"]["gizli"] and not ib["durum"]["gizli"]

    # Dil: tarayıcı dili ve elle seçim; elle seçim karşı host'a taşınır.
    ing = sonuc["ingilizce"]
    assert ing["lang"] == "en" and ing["baslik"] == en["pageTitle"]
    assert d("ingilizce")["govde"]["metin"] == en["govde"]
    assert d("ingilizce")["play"]["metin"] == en["magaza"]
    assert d("ingilizce")["not"]["metin"] == en["not"]
    ie = d("iphone_elle_ingilizce")
    assert ie["uygulamada"]["href"] == (
        "https://rhytoai.web.app/i/gezgin?lang=en")
    assert ie["durum"]["metin"] == en["iphone"]


def test_davet_baglantisi_lang_tasimiyor():
    """Bilinçli: gönderenin dili alıcının dili değil. Bağlantıya `?lang=`
    eklenirse sayfa YANLIŞ dili seçer ve bu testin gerekçesi bozulur."""
    dart = (_KOK / "apps" / "mobile" / "lib" / "core"
            / "deep_links.dart").read_text(encoding="utf-8")
    assert "lang=" not in dart
