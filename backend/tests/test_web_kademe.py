r"""Kaydırmayla kademeli giriş yalnız betik koşarken gizler — bekçi.

NEDEN (ölçüldü 2026-12-20, başsız Chrome, sayfaların ağsız yerel kopyası):
`rytho.css` `.acil { opacity: 0 }` kuralını KOŞULSUZ yazıyordu; dört sayfada
(ana sayfa TR/EN 51 öğe, ortaklık TR/EN 40 öğe, H1 dahil) öğeleri yalnız
sayfa sonundaki satır içi gözcü betiği görünür yapıyordu ve o betik
gözcünün (IntersectionObserver) varlığını yoklamıyordu. Satır içi betikler
koşmayınca da, gözcü silinince de 51/51 öğe opaklık 0'da kaldı — App Store
Destek adresi olan ana sayfa bomboş görünüyordu. Sınıfsız kural paneldeki
hata toast kabını da (`#toast-acil`, `class="toast-kap acil"`) görünmez
yapıyordu: opaklık 0 ölçüldü, onarımdan sonra 1.

Hiçbiri hiçbir yerde kırmızı görünmüyordu: JS açık, gözcü var — yani her
geliştirici makinesinde — sayfa kusursuz.

Değişmezler:

1. Bir `.acil` öğesini GİZLEYEN her kural kapı sınıfını (`kademeli`)
   ŞART koşar — `rytho.css`te de, sayfanın kendi `<style>` bloğunda da;
   `.acil` öğesinin `style` niteliği onu gizlemez (nitelik kapıya
   bağlanamaz). Kapıyı olumsuzlayan (`:not(.kademeli)`) ya da kapısız bir
   seçenekle yumuşatan (`:where(.kademeli, body)`) seçici kapı sayılmaz.
2. Kapı kaskadı DEĞİŞTİRMEZ: gizleme kuralının özgüllüğü sınıfsız `.acil`
   ile aynı (0,1,0). Hareket azaltma kuralı gizlemeyi yenmeye devam eder.
   `.kademeli .acil` (0,2,0) yazılsaydı hareket azaltmanın sınıfsız `.acil`
   (0,1,0) kuralı kaybederdi; ölçülen sonuç (2026-12-21, başsız Chrome,
   1280×800, hareket azaltma öykünmesiyle): gövde kalıcı görünmez KALMIYOR —
   gözcü yine açıyor — ama hareket azaltan kullanıcı olağan yolu görüyor:
   51 öğenin hepsi (H1 dahil) gizli doğuyor, 48'i kaydırılana dek gizli
   kalıyor, 51'inde geçiş açık, öğeler kaydırıldıkça
   kayarak giriyor. Bozulan tasarım kuralı "hareket hiç kurulmaz".
3. Gizlemenin bir AÇILIŞI var: `.acil.gorunur` gizlenen her özelliği
   (opaklık, `visibility`, `display`) geri açar ve her gizleme kuralını
   yener — sayfanın kendi stil bloğu dahil, belge sırasıyla.
4. Kapı sınıfı işaretlemede STATİK durmaz ve betikte yalnız `<head>`deki
   tanınan ekleme ile, YALNIZ gözcü varken konur (gövdeden sonra konsa
   içerik önce görünür, sonra kaybolur). Koşul HESAPLANIR: gözcü yokken
   koşulun hiçbir değerde doğru olmaması gerekir — `|| true` kuyruğu geçmez.
   Gözcüyü kuran betik `new IntersectionObserver`dan ÖNCE gözcünün
   yokluğunu yoklar ve o dalda `.acil` öğelerinin HEPSİNİ görünür kılar
   (ikinci kilit: başlıktaki koşul bir gün ayrışırsa gövde yine görünür).
5. Panel kapı sınıfını koymaz: oradaki `acil` bir toast kabı, kaydırma
   girişi değil.

Kaynak bekçileri her makinede koşar. (4)'ün davranışı ayrıca sahte bir DOM
ile KOŞTURULUR (node varsa; `test_panel_defter` deseni): gözcü yokken
kapı yok ve N/N öğe açık; gözcü varken kapı var, N/N öğe gözlenir ve
kesişince açılır.

Yorumlar eşleşmeden ÖNCE atılır — bir şeyin YOKLUĞUNU arayan bekçi, onu
ANLATAN yorumu görmemeli (CLAUDE.md §5); rytho.css'in kendi açıklaması
`.kademeli .acil` ve sınıfsız kuralı anıyor.

Çalıştırma:
    .venv/bin/python -m pytest tests/test_web_kademe.py -q
"""
from __future__ import annotations

import html.parser
import itertools
import json
import pathlib
import re
import shutil
import subprocess

import pytest

_KOK = pathlib.Path(__file__).resolve().parents[2]
_WEB = _KOK / "web"
_CSS = _WEB / "assets" / "rytho.css"
_PANEL = _WEB / "rytho-admin"

#: Kapı sınıfı — CSS ile sayfa betiği AYNI adı kullanmak zorunda; ikisi
#: ayrışırsa ya gizleme hiç kurulmaz ya da hiç kalkmaz.
_KAPI = "kademeli"

#: Gizleyen bildirimler ve onları geri açan karşılıkları, özellik özellik.
#: Açılış AYNI özelliği açmalı: `opacity: 1`, `visibility: hidden`i açmaz.
_GIZLEYEN = {
    "opacity": re.compile(r"(?:^|;)\s*opacity\s*:\s*0(?:\.0+)?\s*(!important)?\s*(?:;|$)", re.M),
    "visibility": re.compile(r"(?:^|;)\s*visibility\s*:\s*hidden\s*(!important)?\s*(?:;|$)", re.M),
    "display": re.compile(r"(?:^|;)\s*display\s*:\s*none\s*(!important)?\s*(?:;|$)", re.M),
}
_ACAN = {
    "opacity": re.compile(r"(?:^|;)\s*opacity\s*:\s*1(?:\.0+)?\s*(!important)?\s*(?:;|$)", re.M),
    "visibility": re.compile(r"(?:^|;)\s*visibility\s*:\s*visible\s*(!important)?\s*(?:;|$)", re.M),
    "display": re.compile(r"(?:^|;)\s*display\s*:\s*(?!none\b)[\w-]+\s*(!important)?\s*(?:;|$)", re.M),
}


def _bildirimler(govde: str, desenler: dict) -> dict[str, bool]:
    """{özellik: !important mı} — gövdede eşleşen bildirimler."""
    sonuc = {}
    for ozellik, desen in desenler.items():
        m = desen.search(govde)
        if m:
            sonuc[ozellik] = m.group(1) is not None
    return sonuc


# ---------------------------------------------------------------------------
# CSS okuma
# ---------------------------------------------------------------------------

def _yorumsuz_css(css: str) -> str:
    """Yorumları boşluğa çevirir; satır sayısı korunur (hata satır göstersin)."""
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)),
                  css, flags=re.S)


def _kurallar(css: str) -> list[tuple[int, int, tuple[str, ...], str, str]]:
    """(sıra, satır, kapsayan @-kuralları, seçici, gövde).

    Yığınla yürür: `@media … {` bir kap açar, `seçici {…}` bir kural.
    Regex'le iç kuralı aramak @media'yı kaybederdi; hareket azaltma
    iddiası tam olarak "bu kural hangi @media'nın içinde" sorusu.
    """
    css = _yorumsuz_css(css)
    yigin: list[str] = []
    sonuc = []
    bas = i = 0
    while i < len(css):
        c = css[i]
        if c == "{":
            # Süslüsüz @-deyimi (`@import …;`) öndeki seçiciye yapışmasın.
            bas += css[bas:i].rfind(";") + 1
            on = css[bas:i]
            satir = css[:bas + len(on) - len(on.lstrip())].count("\n") + 1
            if on.strip().startswith("@"):
                yigin.append(on.strip())
                bas = i + 1
            else:
                j = css.index("}", i)
                sonuc.append((len(sonuc), satir, tuple(yigin), on.strip(),
                              css[i + 1:j]))
                i, bas = j, j + 1
        elif c == "}":
            if yigin:
                yigin.pop()
            bas = i + 1
        i += 1
    return sonuc


def _seciciler(liste: str) -> list[str]:
    """Virgülle ayrılmış seçici listesi; parantez içindeki virgül bölmez."""
    parca, derin, simdiki = [], 0, ""
    for c in liste:
        if c == "(":
            derin += 1
        elif c == ")":
            derin -= 1
        if c == "," and derin == 0:
            parca.append(simdiki.strip())
            simdiki = ""
        else:
            simdiki += c
    parca.append(simdiki.strip())
    return [p for p in parca if p]


def _bilesikler(secici: str) -> list[str]:
    """Birleştiricilerle (boşluk, >, +, ~) ayrılmış bileşik seçiciler;
    parantez içi bölünmez (`:where(.a .b)` tek parça)."""
    parca, derin, simdiki = [], 0, ""
    for c in secici:
        if c == "(":
            derin += 1
        elif c == ")":
            derin -= 1
        if derin == 0 and (c.isspace() or c in ">+~"):
            if simdiki:
                parca.append(simdiki)
            simdiki = ""
        else:
            simdiki += c
    if simdiki:
        parca.append(simdiki)
    return parca


def _siniflar(bilesik: str) -> set[str]:
    return set(re.findall(r"\.([\w-]+)", bilesik))


def _eslesen_parantez(metin: str, ac: int) -> int:
    """`metin[ac]`teki parantezin eşi; dize içleri sayılmaz. Bulunamazsa
    ValueError — çağıran "tanınmadı" diye ele alır."""
    acan = metin[ac]
    kapayan = {"(": ")", "{": "}", "[": "]"}[acan]
    derin, i, tirnak = 0, ac, None
    while i < len(metin):
        c = metin[i]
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
    raise ValueError(f"kapanmayan {acan!r}")


_SOZDE = re.compile(r":(where|is|not|has|matches|-webkit-any)\(")


def _olumsuzlamasiz(bilesik: str) -> str:
    """`:not(…)` grupları atılmış bileşik — olumsuzlanan sınıf öğede OLMAMALI,
    yani ne konu ne kapı olarak sayılabilir."""
    i, cikti = 0, ""
    while i < len(bilesik):
        m = _SOZDE.match(bilesik, i)
        if m and m.group(1) == "not":
            i = _eslesen_parantez(bilesik, m.end() - 1) + 1
            continue
        cikti += bilesik[i]
        i += 1
    return cikti


def _zorunlu_siniflar(bilesik: str) -> set[str]:
    """Bileşiğin eşleşmesi için öğede BULUNMASI ŞART olan sınıflar.
    `:not(…)` ve `:has(…)` hiçbir şey şart koşmaz; `:where(A, B)` /
    `:is(A, B)` seçeneklerin ORTAK şartıdır (biri kapısızsa kapı şart
    değildir). Seçenek karmaşık bir seçiciyse (`.kademeli body`) bütün
    bileşiklerinin şartı sayılır — hepsi aynı ata zincirinde durur."""
    sonuc: set[str] = set()
    i = 0
    while i < len(bilesik):
        m = _SOZDE.match(bilesik, i)
        if m:
            kap = _eslesen_parantez(bilesik, m.end() - 1)
            if m.group(1) not in ("not", "has"):
                secenekler = [set().union(*(_zorunlu_siniflar(b)
                                             for b in _bilesikler(s)))
                              for s in _seciciler(bilesik[m.end():kap])]
                if secenekler:
                    sonuc |= set.intersection(*secenekler)
            i = kap + 1
            continue
        m = re.compile(r"\.([\w-]+)").match(bilesik, i)
        if m:
            sonuc.add(m.group(1))
            i = m.end()
            continue
        i += 1
    return sonuc


def _ozgulluk(secici: str) -> tuple[int, int, int]:
    """(kimlik, sınıf/nitelik/sözde-sınıf, öğe). Yalnız bu dosyanın
    kullandığı biçimler: `:where()` SIFIR sayar (tanımı bu), `:is()` ve
    `:not()` içeriği kadar sayar."""
    s = secici
    while True:
        yeni = re.sub(r":where\([^()]*\)", "", s)
        yeni = re.sub(r":(?:is|not)\(([^()]*)\)", r" \1 ", yeni)
        if yeni == s:
            break
        s = yeni
    kimlik = len(re.findall(r"#[\w-]+", s))
    s = re.sub(r"#[\w-]+", " ", s)
    sinif = len(re.findall(r"\.[\w-]+|\[[^\]]*\]", s))
    s = re.sub(r"\.[\w-]+|\[[^\]]*\]", " ", s)
    s = re.sub(r"::[\w-]+", " x ", s)  # sözde öğe = öğe ağırlığı
    sinif += len(re.findall(r":[\w-]+", s))
    s = re.sub(r":[\w-]+", " ", s)
    oge = len(re.findall(r"(?<![\w-])[a-zA-Z][\w-]*", s))
    return (kimlik, sinif, oge)


def _acil_konulu(secici: str) -> bool:
    """Seçicinin KONUSU (son bileşik) `.acil`i eşleyebilir mi —
    `.acil .x` torunu hedefler, `.x:not(.acil)` `.acil`i dışlar."""
    b = _bilesikler(secici)
    return bool(b) and "acil" in _siniflar(_olumsuzlamasiz(b[-1]))


def _kapili(secici: str) -> bool:
    """Kapı sınıfı konunun ATALARINDA ŞART mı (`:where(.kademeli) .acil`).
    `:where(:not(.kademeli)) .acil` ters kapıdır: JS kapalıyken de gizler."""
    b = _bilesikler(secici)
    return any(_KAPI in _zorunlu_siniflar(ata) for ata in b[:-1])


def _acil_kurallari(css: str):
    """(sıra, satır, @-kapları, tek seçici, gövde) — konusu `.acil` olanlar."""
    for sira, satir, kaplar, liste, govde in _kurallar(css):
        for s in _seciciler(liste):
            if _acil_konulu(s):
                yield sira, satir, kaplar, s, govde


def _hareket_azaltmada(kaplar: tuple[str, ...]) -> bool:
    return any(re.search(r"prefers-reduced-motion\s*:\s*reduce", k) for k in kaplar)


def _gizleyenler(kurallar):
    return [k for k in kurallar
            if _bildirimler(k[4], _GIZLEYEN) and not _hareket_azaltmada(k[2])]


def _yener(acan, gizleyen) -> bool:
    """`acan` kural `gizleyen`in gizlediği HER özelliği kaskadda yeniyor mu:
    aynı özelliği açar ve (önem, özgüllük, sıra) üçlüsü daha büyük."""
    acilan = _bildirimler(acan[4], _ACAN)
    for ozellik, onemli in _bildirimler(gizleyen[4], _GIZLEYEN).items():
        if ozellik not in acilan or (acilan[ozellik], _ozgulluk(acan[3]), acan[0]) \
                <= (onemli, _ozgulluk(gizleyen[3]), gizleyen[0]):
            return False
    return True


def _acilislar(kurallar):
    """Konusu `.acil.gorunur` olan, hareket azaltma dışı açılış kuralları."""
    return [k for k in kurallar
            if "gorunur" in _siniflar(_olumsuzlamasiz(_bilesikler(k[3])[-1]))
            and _bildirimler(k[4], _ACAN) and not _hareket_azaltmada(k[2])]


def _azaltmalar(kurallar):
    """Hareket azaltmada `.acil`i koşulsuz açan kurallar (atada en çok kapı)."""
    return [k for k in kurallar
            if _hareket_azaltmada(k[2]) and _bildirimler(k[4], _ACAN)
            and _bilesikler(k[3])[-1] == ".acil"
            and all(_siniflar(a) <= {_KAPI} for a in _bilesikler(k[3])[:-1])]


def _kaskad_ihlalleri(kurallar, ad: str) -> list[str]:
    """(1), (3) ve hareket azaltma değişmezi bir kaskad üzerinde; kurallar
    belge sırasıyla numaralı olmalı."""
    sorun = []
    gizleyen = _gizleyenler(kurallar)
    for k in gizleyen:
        if not _kapili(k[3]):
            sorun.append(f"{ad} satır {k[1]}: `{k[3]}` `.acil`i `{_KAPI}` kapısı "
                         "OLMADAN gizliyor — JS kapalı, betik engelli ya da gözcüsüz "
                         "tarayıcıda gövde görünmez kalır; panel hata toast'ı da")
    acan, azaltma = _acilislar(kurallar), _azaltmalar(kurallar)
    for k in gizleyen:
        if not any(_yener(a, k) for a in acan):
            sorun.append(f"{ad} satır {k[1]}: `{k[3]}` gizlemesini hiçbir `.gorunur` "
                         "kuralı yenmiyor — gizleme hiç kalkmaz")
        if not any(_yener(a, k) for a in azaltma):
            sorun.append(f"{ad} satır {k[1]}: `{k[3]}` gizlemesini hareket azaltma "
                         "kuralı yenmiyor — hareket azaltan kullanıcı da gizlenip "
                         "kayan öğeler görür")
    return sorun


# ---------------------------------------------------------------------------
# (1)–(3) rytho.css
# ---------------------------------------------------------------------------

def _rytho():
    return list(_acil_kurallari(_CSS.read_text(encoding="utf-8")))


def test_acil_i_gizleyen_her_kural_kapiya_bagli():
    kurallar = _rytho()
    gizleyen = _gizleyenler(kurallar)
    # Taban: gizleme var. Yoksa "kapısız gizleme yok" hiçbir şey ölçmez
    # (sınıf adı değişmiş, bekçi körleşmiş olabilir).
    assert gizleyen, "rytho.css'te .acil'i gizleyen kural bulunamadı — bekçi kör"
    kapisiz = [(satir, s) for _, satir, _, s, _ in gizleyen if not _kapili(s)]
    assert not kapisiz, (
        f".acil'i gizleyen kural `{_KAPI}` kapısını şart koşmuyor: JS kapalı, "
        "betik engelli ya da gözcüsüz tarayıcıda gövde görünmez kalır; panel "
        "hata toast'ı da görünmez olur:\n  "
        + "\n  ".join(f"satır {no}: {s}" for no, s in kapisiz))


def test_kapi_kaskadi_degistirmez():
    """Kapılı gizleme sınıfsız `.acil` ile AYNI özgüllükte (0,1,0): kapı,
    gizlemenin `.acil`li öğelerdeki öteki kurallarla kazan/kaybet ilişkisini
    değiştirmez. Daha yüksek özgüllük hareket azaltmanın sınıfsız `.acil`
    kuralını yenerdi (ölçülen sonucu modül belgesinde, (2)).
    Tutmadığı: `.acil`li bir öğenin KENDİ `transform`unu açılışın
    `transform: none`u siler (`.cip.c5` ortalaması bu yüzden kayıyordu,
    116 px, ölçüldü 2026-12-21; artık kenar boşluğuyla ortalanıyor) —
    kapıdan bağımsız, bu bekçinin konusu değil."""
    hedef = _ozgulluk(".acil")
    sapan = [(satir, s, _ozgulluk(s)) for _, satir, _, s, _ in _gizleyenler(_rytho())
             if _ozgulluk(s) != hedef]
    assert not sapan, (
        f"kapılı gizlemenin özgüllüğü {hedef} olmalı — :where() kapısı bunu "
        "sağlar:\n  " + "\n  ".join(f"satır {no}: {s} → {o}" for no, s, o in sapan))


def test_gizlemenin_acilisi_gizlemeyi_yener():
    """Betik `gorunur` ekler; o sınıfı taşıyan kural gizlenen her özelliği
    geri açmalı ve her gizlemeyi yenmeli (daha özgül ya da eşit özgüllükte
    daha sonra), yoksa gizleme hiç kalkmaz. Kapı yalnız gizlemede
    sertleşirse (`html.kademeli .acil`, 0,2,1) sınıfsız `.acil.gorunur`
    (0,2,0) kaybeder ve bu kez gövde JS AÇIKKEN görünmez olur."""
    kurallar = _rytho()
    acan = _acilislar(kurallar)
    assert acan, ".acil.gorunur opaklığı 1'e çeken kural yok — gizleme hiç kalkmaz"
    for k in _gizleyenler(kurallar):
        assert any(_yener(a, k) for a in acan), (
            f"satır {k[1]} `{k[3]}` gizlemesini hiçbir `.gorunur` kuralı "
            f"yenmiyor: {[(a[1], a[3], _ozgulluk(a[3])) for a in acan]}")


def test_hareket_azaltma_gizlemeyi_yener():
    kurallar = _rytho()
    azaltma = _azaltmalar(kurallar)
    assert azaltma, ("prefers-reduced-motion: reduce içinde .acil'i görünür "
                     "kılan kural yok — tasarım sistemi kuralı: hareket hiç kurulmaz")
    for k in _gizleyenler(kurallar):
        assert any(_yener(a, k) for a in azaltma), (
            f"satır {k[1]} `{k[3]}` gizlemesini hareket azaltma kuralı "
            f"yenmiyor (özgüllük {_ozgulluk(k[3])}, azaltma "
            f"{[(_ozgulluk(a[3]), a[1]) for a in azaltma]}) — hareket "
            "azaltan kullanıcı da öğelerin gizlenip kayarak girdiğini görür")


def test_css_okuyucunun_DISI_var():
    """Ayrıştırıcı, özgüllük ve kapı tanıma bekçinin dayandığı üç şey;
    hepsi bilinen girdilerle sınanır — yoksa "kapısız gizleme yok"
    ayrıştırıcı hiçbir kuralı bulamadığı için de doğru çıkabilir."""
    ornek = ("/* .acil { opacity: 0 } yorumda */\n"
             ".acil { opacity: 0; }\n"
             ":where(.kademeli) .acil { opacity: 0; transform: none; }\n"
             ".kademeli .acil.gorunur, .x { opacity: 1; }\n"
             ".acil .alt { opacity: 0; }\n"
             "@media (prefers-reduced-motion: reduce) {\n"
             "  .acil { opacity: 1; transition: none; }\n"
             "}\n"
             ".x:not(.acil) { opacity: 0; }\n")
    kurallar = list(_acil_kurallari(ornek))
    assert [(k[1], k[3]) for k in kurallar] == [
        (2, ".acil"), (3, ":where(.kademeli) .acil"),
        (4, ".kademeli .acil.gorunur"), (7, ".acil")]
    assert [k[1] for k in _gizleyenler(kurallar)] == [2, 3]
    assert [_kapili(k[3]) for k in kurallar] == [False, True, True, False]
    assert _hareket_azaltmada(kurallar[3][2])
    # Kapı şartı: olumsuzlama ve kapısız seçenek kapı DEĞİL.
    assert [_kapili(s) for s in (
        ":where(:not(.kademeli)) .acil", ":not(.kademeli) .acil",
        ":where(.kademeli, body) .acil", "body:not(.x) .acil",
        ":is(.kademeli) > .acil", ":where(.kademeli body) .acil",
        "html.kademeli .acil", ":where(.kademeli.y, .kademeli) .acil")] == [
        False, False, False, False, True, True, True, True]
    assert _ozgulluk(".acil") == _ozgulluk(":where(.kademeli) .acil") == (0, 1, 0)
    assert _ozgulluk(":where(:not(.kademeli)) .acil") == (0, 1, 0)
    assert _ozgulluk(".kademeli .acil") == (0, 2, 0)
    assert _ozgulluk("html.kademeli .acil") == (0, 2, 1)
    assert _ozgulluk("#toast-acil.toast-kap.acil") == (1, 2, 0)
    assert _ozgulluk(".cip.c5") == (0, 2, 0)
    # Açılış AYNI özelliği açmalı; önem (!important) sırayı bozar.
    g = (0, 1, (), ":where(.kademeli) .acil", "visibility: hidden")
    a = (1, 2, (), ":where(.kademeli) .acil.gorunur", "opacity: 1")
    assert not _yener(a, g)
    assert _yener((1, 2, (), a[3], "visibility: visible"), g)
    assert not _yener((1, 2, (), a[3], "opacity: 1"),
                      (0, 1, (), g[3], "opacity: 0 !important"))


# ---------------------------------------------------------------------------
# (1)–(3) sayfanın KENDİ stili — rytho.css ile birlikte, belge sırasıyla
# ---------------------------------------------------------------------------

def _yorumsuz_html(metin: str) -> str:
    return re.sub(r"<!--.*?-->", " ", metin, flags=re.S)


class _AcilTarayici(html.parser.HTMLParser):
    """Nitelikleri tarayıcının okuduğu gibi okur (çift/tek tırnak, tırnaksız):
    `.acil` öğeleri ve kapı sınıfını statik taşıyan öğeler."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.acil: list[dict] = []
        self.statik_kapi: list[str] = []

    def handle_starttag(self, ad, nitelikler):
        d = {k: (v if v is not None else "") for k, v in nitelikler}
        siniflar = d.get("class", "").split()
        if "acil" in siniflar:
            self.acil.append(d)
        if _KAPI in siniflar:
            self.statik_kapi.append(f"<{ad} class=\"{d['class']}\">")


def _tara(metin: str) -> _AcilTarayici:
    t = _AcilTarayici()
    t.feed(metin)
    t.close()
    return t


def _yayin_sayfalari() -> list[pathlib.Path]:
    return [y for y in sorted(_WEB.rglob("*.html")) if _PANEL not in y.parents]


def _acil_sayfalari() -> list[str]:
    """`.acil` öğesi taşıyan yayın sayfaları. Liste ELLE yazılmıyor: yeni
    bir sayfa kademeli girişi kullandığı gün kendiliğinden kapsama girer.
    Panel dışarıda — onun `acil`i toast kabı, bkz. (5)."""
    return [y.relative_to(_KOK).as_posix() for y in _yayin_sayfalari()
            if _tara(y.read_text(encoding="utf-8")).acil]


_ACIL_SAYFALARI = _acil_sayfalari()


def _sayfa_stilleri(yol: pathlib.Path) -> list[tuple[str, str]]:
    """(ad, css) — sayfanın uyguladığı stiller BELGE SIRASIYLA: bağlı yerel
    stil dosyaları ve kendi `<style>` blokları. Dış (`https://`) stil
    dosyası okunamaz ve sayılmaz (yazı tipi)."""
    html = _yorumsuz_html(yol.read_text(encoding="utf-8"))
    kaynaklar = []
    for m in re.finditer(r"<link\b([^>]*)>|<style\b[^>]*>(.*?)</style>", html,
                         re.S | re.I):
        if m.group(1) is None:
            kaynaklar.append((f"{yol.relative_to(_KOK).as_posix()} <style>",
                              m.group(2)))
            continue
        nit = m.group(1)
        if not re.search(r"""\brel\s*=\s*["']?stylesheet\b""", nit, re.I):
            continue
        h = re.search(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", nit)
        adres = next(g for g in h.groups() if g is not None) if h else ""
        if not adres or re.match(r"(?:https?:)?//", adres):
            continue
        yerel = adres.split("?")[0].split("#")[0]
        dosya = (_WEB / yerel.lstrip("/")) if yerel.startswith("/") \
            else (yol.parent / yerel)
        assert dosya.exists(), f"{yol}: bağlı stil dosyası yok: {adres}"
        kaynaklar.append((dosya.relative_to(_KOK).as_posix(),
                          dosya.read_text(encoding="utf-8")))
    return kaynaklar


def _sayfa_kaskadi(yol: pathlib.Path):
    """Sayfanın bütün `.acil` kuralları tek kaskadda; sıra numarası belge
    sırasıdır (sonra gelen stil bloğu, eşit özgüllükte rytho.css'i yener)."""
    kurallar, sira = [], 0
    for ad, css in _sayfa_stilleri(yol):
        for _, satir, kaplar, s, govde in _acil_kurallari(css):
            kurallar.append((sira, f"{ad}:{satir}", kaplar, s, govde))
            sira += 1
    return kurallar


@pytest.mark.parametrize("yol", _ACIL_SAYFALARI)
def test_sayfanin_kendi_stili_kapiyi_ve_acilisi_bozmaz(yol: str):
    """(1) ve (3) sayfanın uyguladığı kaskadın TAMAMINDA: rytho.css'in
    bekçisi yeşilken sayfanın `<style>` bloğuna yazılan kapısız
    `.acil { opacity: 0 }` ya da rytho.css'ten SONRA gelen kapılı bir
    gizleme (hareket azaltma kuralını sırayla yener) aynı kusuru geri getirir.
    `.acil` öğesinin `style` niteliği hiç gizleyemez: nitelik kapıya
    bağlanamaz."""
    sayfa = _KOK / yol
    kaskad = _sayfa_kaskadi(sayfa)
    assert any(ad.endswith("rytho.css") for ad, _ in _sayfa_stilleri(sayfa)), (
        f"{yol}: rytho.css bağlı değil — kaskad bekçisi kör kalırdı")
    sorun = _kaskad_ihlalleri(kaskad, yol)
    for d in _tara(sayfa.read_text(encoding="utf-8")).acil:
        if _bildirimler(d.get("style", ""), _GIZLEYEN):
            sorun.append(f"{yol}: `.acil` öğesi style niteliğiyle gizleniyor "
                         f"(kapıya bağlanamaz): style=\"{d['style']}\"")
    assert not sorun, "\n".join(sorun)


def test_sayfa_kaskadi_DISI_var():
    """Sayfa stili gerçekten okunuyor: kapısız gizleme ve rytho.css'ten SONRA
    gelen kapılı gizleme kalır; rytho.css kendi başına temiz."""
    rytho = [(i, f"r:{k[1]}", k[2], k[3], k[4]) for i, k in enumerate(_rytho())]
    assert _kaskad_ihlalleri(rytho, "r") == []
    n = len(rytho)
    kapisiz = rytho + [(n, "s:1", (), ".acil", "opacity: 0;")]
    assert any("OLMADAN" in s for s in _kaskad_ihlalleri(kapisiz, "s"))
    sonra = rytho + [(n, "s:1", (), ":where(.kademeli) .acil", "opacity: 0;")]
    sorun = _kaskad_ihlalleri(sonra, "s")
    assert sorun and all("hareket azaltma" in s for s in sorun), sorun


# ---------------------------------------------------------------------------
# (4) Sayfalar — kapı ve gözcü betikleri
# ---------------------------------------------------------------------------

_IO_ATOMU = re.compile(
    r"""\s*(?:['"]IntersectionObserver['"]\s+in\s+window"""
    r"""|window\s*\.\s*IntersectionObserver(?![\w$])"""
    r"""|typeof\s+(?:window\s*\.\s*)?IntersectionObserver\s*"""
    r"""(?:!==?\s*['"]undefined['"]|===?\s*['"]function['"]))""")
_IO_VAR = r"""['"]IntersectionObserver['"]\s+in\s+window|window\.IntersectionObserver"""
_KAPI_EKLE = re.compile(
    r"document\.documentElement\.classList\.add\(\s*['\"]" + _KAPI + r"['\"]\s*\)")
_KAPI_DIZESI = re.compile(
    r"""(['"`])(?:(?!\1)[^\\]|\\.)*?(?<![\w-])""" + _KAPI + r"""(?![\w-])""")


def _kosul_agaci(metin: str):
    """Koşulun mantık ağacı: `!`, `&&`, `||`, parantez; gözcü yoklaması
    (`'IntersectionObserver' in window` ve eşdeğerleri) `io` terimi,
    `true/false` sabit, kalan her parça serbest terim. Okunamazsa ValueError."""
    s, i = metin, [0]

    def bosluk():
        while i[0] < len(s) and s[i[0]].isspace():
            i[0] += 1

    def veya():
        d = ve()
        bosluk()
        while s.startswith("||", i[0]):
            i[0] += 2
            d = ("veya", d, ve())
            bosluk()
        return d

    def ve():
        d = tekli()
        bosluk()
        while s.startswith("&&", i[0]):
            i[0] += 2
            d = ("ve", d, tekli())
            bosluk()
        return d

    def tekli():
        bosluk()
        if s.startswith("!", i[0]) and not s.startswith("!=", i[0]):
            i[0] += 1
            return ("degil", tekli())
        return birincil()

    def birincil():
        bosluk()
        m = _IO_ATOMU.match(s, i[0])
        if m:
            i[0] = m.end()
            return ("io",)
        m = re.compile(r"(true|false)(?![\w$])").match(s, i[0])
        if m:
            i[0] = m.end()
            return ("sabit", m.group(1) == "true")
        if s.startswith("(", i[0]):
            i[0] += 1
            d = veya()
            bosluk()
            if not s.startswith(")", i[0]):
                raise ValueError("kapanmayan parantez")
            i[0] += 1
            return d
        bas, derin, tirnak = i[0], 0, None
        while i[0] < len(s):
            c = s[i[0]]
            if tirnak:
                if c == tirnak:
                    tirnak = None
            elif c in "'\"`":
                tirnak = c
            elif c == "(":
                derin += 1
            elif c == ")":
                if derin == 0:
                    break
                derin -= 1
            elif derin == 0 and (s.startswith("&&", i[0]) or s.startswith("||", i[0])):
                break
            i[0] += 1
        terim = s[bas:i[0]].strip()
        if not terim:
            raise ValueError(f"boş terim: {metin!r}")
        return ("serbest", terim)

    agac = veya()
    bosluk()
    if i[0] != len(s):
        raise ValueError(f"artık: {s[i[0]:]!r}")
    return agac


def _serbestler(d) -> set[str]:
    if d[0] == "serbest":
        return {d[1]}
    return set().union(*(_serbestler(c) for c in d[1:] if isinstance(c, tuple)))


def _kosul_degeri(d, io: bool, atama: dict) -> bool:
    tur = d[0]
    if tur == "io":
        return io
    if tur == "sabit":
        return d[1]
    if tur == "serbest":
        return atama[d[1]]
    if tur == "degil":
        return not _kosul_degeri(d[1], io, atama)
    a = _kosul_degeri(d[1], io, atama)
    b = _kosul_degeri(d[2], io, atama)
    return (a and b) if tur == "ve" else (a or b)


def _gozcu_yokken_hep(kosul: str, deger: bool) -> bool:
    """Gözcü YOKKEN koşul, serbest terimlerin HER değerinde `deger` mi.
    Kapı için `False` istenir (gözcüsüz tarayıcıda asla konmasın); gözcüsüz
    dal için `True`. Okunamayan koşul hiçbir şeyi kanıtlamaz: False."""
    try:
        agac = _kosul_agaci(kosul)
    except ValueError:
        return False
    serbest = sorted(_serbestler(agac))
    if len(serbest) > 8:
        return False
    return all(_kosul_degeri(agac, False, dict(zip(serbest, d))) is deger
               for d in itertools.product((True, False), repeat=len(serbest)))


def _js_yorumsuz(js: str) -> str:
    """Satır yorumları YALNIZ satır başından (dize içindeki `https://`
    kesilmesin), sonra blok yorumları — sıra `test_web_seo._r_sayfasi_kodu`
    ile aynı gerekçeyle."""
    js = re.sub(r"(?m)^[ \t]*//.*$", "", js)
    return re.sub(r"/\*.*?\*/", "", js, flags=re.S)


def _satir_ici_betikler(html: str) -> list[str]:
    """`src`siz her `<script>` — `type="module"` dahil: kapıyı koyan bir
    modül betiği de taranmalı (JSON-LD taranır ama kapı yazamaz)."""
    return [_js_yorumsuz(b) for b in re.findall(
        r"<script\b(?![^>]*\bsrc\s*=)[^>]*>(.*?)</script>", _yorumsuz_html(html),
        re.S | re.I)]


def _ekleme_kosulu(betik: str, konum: int) -> str | None:
    """`konum`daki eklemeyi taşıyan koşul. Tanınan biçimler: `if (K) ekle`,
    `if (K) { ekle … }` (blokta ilk deyim), `K && ekle`, `K || ekle`
    (koşul `!(K)`). `else` dalı ve başka her biçim None — tanınmayan koşul
    bağlı sayılmaz."""
    once = betik[:konum]
    sinir = max(once.rfind(";"), once.rfind("}"), once.rfind("{"))
    parca = once[sinir + 1:].strip()
    if not parca and sinir >= 0 and once[sinir] == "{":
        onceki = once[:sinir]
        parca = onceki[max(onceki.rfind(";"), onceki.rfind("}"),
                           onceki.rfind("{")) + 1:].strip()
        if not parca.startswith("if"):
            return None
    if re.search(r"(?<![\w$])else(?![\w$])", parca):
        return None
    m = re.match(r"if\s*\(", parca)
    if m:
        try:
            kap = _eslesen_parantez(parca, m.end() - 1)
        except ValueError:
            return None
        return parca[m.end():kap] if not parca[kap + 1:].strip() else None
    m = re.fullmatch(r"(.+?)\s*(&&|\|\|)", parca, re.S)
    if m:
        return m.group(1) if m.group(2) == "&&" else f"!({m.group(1)})"
    return None


def _kapi_gozcuye_bagli(betik: str) -> bool:
    """Betikteki HER kapı eklemesi gözcü yoklamasının koşulunda mı ve o
    koşul gözcü yokken hiçbir değerde doğru değil mi. Koşulsuz ekleme,
    `|| true` kuyruğu ya da ikinci bir koşulsuz ekleme gözcüsüz tarayıcıda
    gizleyip açmayan sayfa demek."""
    eklemeler = list(_KAPI_EKLE.finditer(betik))
    if not eklemeler:
        return False
    for m in eklemeler:
        kosul = _ekleme_kosulu(betik, m.start())
        if kosul is None or not _gozcu_yokken_hep(kosul, False):
            return False
    return True


def _kapi_yazimlari(betik: str) -> list[tuple[int, int]]:
    """Kapı sınıfını yazabilen her çağrı: `classList.add/toggle/replace(…)`,
    `className =/+=`, `setAttribute('class', …)` — argümanında kapı adı
    dize olarak geçenler. (başlangıç, bitiş)."""
    sonuc = []
    for m in re.finditer(r"classList\s*\.\s*(?:add|toggle|replace)\s*(\()"
                         r"|setAttribute\s*(\()\s*['\"]class['\"]"
                         r"|className\s*\+?=(?!=)", betik):
        if m.group(1) or m.group(2):
            ac = m.start(1) if m.group(1) else m.start(2)
            try:
                son = _eslesen_parantez(betik, ac) + 1
            except ValueError:
                son = len(betik)
        else:
            son = betik.find(";", m.end())
            son = len(betik) if son < 0 else son
        if _KAPI_DIZESI.search(betik[m.start():son]):
            sonuc.append((m.start(), son))
    return sonuc


def _yerel_dis_betikler(html: str, yol: pathlib.Path) -> list[tuple[str, str]]:
    sonuc = []
    for m in re.finditer(r"""<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["']""",
                         _yorumsuz_html(html)):
        adres = m.group(1).split("?")[0]
        if re.match(r"(?:https?:)?//", adres):
            continue
        dosya = (_WEB / adres.lstrip("/")) if adres.startswith("/") \
            else (yol.parent / adres)
        if dosya.exists():
            sonuc.append((dosya.relative_to(_KOK).as_posix(),
                          _js_yorumsuz(dosya.read_text(encoding="utf-8"))))
    return sonuc


def _kapi_ihlalleri(yol: pathlib.Path) -> list[str]:
    """(4)'ün kapı yarısı: statik işaretleme, `<head>` dışı ya da tanınmayan
    yazım, gözcüye bağlı olmayan koşul."""
    html = yol.read_text(encoding="utf-8")
    ad = yol.relative_to(_KOK).as_posix()
    sorun = [f"{ad}: kapı sınıfı işaretlemede statik: {e} — JS'siz ziyaretçide "
             "de gizler" for e in _tara(html).statik_kapi]
    bas = re.search(r"<head>(.*?)</head>", _yorumsuz_html(html), re.S)
    basta = _satir_ici_betikler(bas.group(1)) if bas else []
    govdede = [b for b in _satir_ici_betikler(html) if b not in basta]
    for b in basta:
        taninan = [m.span() for m in _KAPI_EKLE.finditer(b)]
        for bas_, son in _kapi_yazimlari(b):
            if not any(t0 <= bas_ < t1 for t0, t1 in taninan):
                sorun.append(f"{ad}: kapı sınıfı tanınmayan yoldan yazılıyor: "
                             f"{b[bas_:son]!r}")
        if taninan and not _kapi_gozcuye_bagli(b):
            sorun.append(f"{ad}: kapı sınıfı gözcü (IntersectionObserver) "
                         "yoklamasına bağlı değil — gözcüsüz tarayıcıda içerik "
                         "gizlenir ve hiç açılmaz")
    for kaynak, b in [(f"{ad} gövde betiği", b) for b in govdede] \
            + _yerel_dis_betikler(html, yol):
        for bas_, son in _kapi_yazimlari(b):
            sorun.append(f"{kaynak}: kapı sınıfı <head> dışında yazılıyor "
                         f"(içerik önce görünür, sonra kaybolur): {b[bas_:son]!r}")
    return sorun


def test_kademeli_sayfalar_bulundu():
    """Taban: tarama gerçekten sayfa buluyor. Ana sayfa (App Store Destek
    adresi) listede değilse ya sınıf adı değişti ya da tarama kör."""
    assert "web/index.html" in _ACIL_SAYFALARI, _ACIL_SAYFALARI
    assert len(_ACIL_SAYFALARI) >= 4, _ACIL_SAYFALARI


@pytest.mark.parametrize("yol", _ACIL_SAYFALARI)
def test_sayfa_kapiyi_basta_ve_gozcuye_bagli_kurar(yol: str):
    html = (_KOK / yol).read_text(encoding="utf-8")
    bas = re.search(r"<head>(.*?)</head>", html, re.S)
    assert bas, f"{yol}: <head> yok"
    basta = [b for b in _satir_ici_betikler(bas.group(1)) if _KAPI_EKLE.search(b)]
    assert basta, (
        f"{yol}: `.acil` öğesi var ama <head>'de kapı sınıfını (`{_KAPI}`) "
        "ekleyen satır içi betik yok — gizleme ya hiç kurulmaz ya da gövde "
        "çizildikten SONRA kurulup içeriği bir an gösterip kaybeder")
    sorun = _kapi_ihlalleri(_KOK / yol)
    assert not sorun, "\n".join(sorun)


def test_yayin_sayfalari_kapi_sinifini_statik_ya_da_bas_disinda_koymaz():
    """(4) `.acil` taşımayan sayfalarda da: kapı sınıfını yalnız sayfanın
    `<head>`deki koşullu betiği koyar. Statik `class="kademeli"` JS'siz
    ziyaretçide de gizler — WEB-02'nin aynısı."""
    sorun = [s for y in _yayin_sayfalari() for s in _kapi_ihlalleri(y)]
    assert not sorun, "\n".join(sorun)


def _gozcusuz_dal_ihlali(betik: str) -> str | None:
    """Gözcü yokken koşan dal (`if (K) {…}`, K gözcü yokken her değerde
    doğru) `new IntersectionObserver`dan önce var ve `.acil` öğelerinin
    HEPSİNİ görünür kılıyor mu. Hepsi = `document.querySelectorAll('.acil')`
    (ya da ona bağlanan ad) üzerinde, dalın üst düzeyinde duran bir döngü
    ve döngü gövdesinde koşulsuz `öğe.classList.add('gorunur')`."""
    yeni = betik.find("new IntersectionObserver")
    if yeni < 0:
        return "gözcüyü kuran ifade yok"
    sorgu = r"document\s*\.\s*querySelectorAll\(\s*['\"]\.acil['\"]\s*\)"
    adlar = re.findall(r"(?:var|let|const)\s+([\w$]+)\s*=\s*" + sorgu + r"\s*;", betik)
    kol = "(?:" + "|".join([sorgu] + [re.escape(a) for a in adlar]) + ")"
    for m in re.finditer(r"(?<![\w$])if\s*\(", betik[:yeni]):
        try:
            kap = _eslesen_parantez(betik, m.end() - 1)
        except ValueError:
            continue
        if not _gozcu_yokken_hep(betik[m.end():kap], True):
            continue
        blok = re.match(r"\s*\{", betik[kap + 1:])
        if not blok:
            return "gözcüsüz dal tek deyimli — döngü tanınmıyor, blok yaz"
        ac = kap + blok.end()
        govde = betik[ac + 1:_eslesen_parantez(betik, ac)]
        return None if _hepsini_acar(govde, kol) else (
            "gözcüsüz dal `.acil` öğelerinin HEPSİNİ açmıyor (taninan döngü + "
            "koşulsuz `classList.add('gorunur')` yok)")
    return "gözcü yokken koşan dal bulunamadı"


_KOSUL_SOZU = re.compile(r"(?<![\w$])(?:if|return|continue|break|switch|throw)(?![\w$])"
                         r"|&&|\|\||\?")


def _ust_duzeyde(govde: str, konum: int) -> bool:
    """`konum`daki deyim dalın üst düzeyinde mi: önündeki kod dengeli ve
    o deyimin başında koşul yok, önce `return` gelmiyor."""
    once = govde[:konum]
    if once.count("{") != once.count("}") or once.count("(") != once.count(")"):
        return False
    if re.search(r"(?<![\w$])return(?![\w$])", once):
        return False
    bas = max(once.rfind(";"), once.rfind("}"), once.rfind("{"))
    return not once[bas + 1:].strip()


def _hepsini_acar(govde: str, kol: str) -> bool:
    donguler = [
        r"(?:Array\s*\.\s*prototype|\[\s*\])\s*\.\s*forEach\s*\.\s*call\(\s*" + kol
        + r"\s*,\s*function\s*\(\s*(?P<p>[\w$]+)[^)]*\)\s*\{",
        kol + r"\s*\.\s*forEach\(\s*function\s*\(\s*(?P<p>[\w$]+)[^)]*\)\s*\{",
        kol + r"\s*\.\s*forEach\(\s*\(?\s*(?P<p>[\w$]+)[^)=]*\)?\s*=>\s*\{",
        r"for\s*\(\s*(?:var|let|const)\s+(?P<p>[\w$]+)\s+of\s+" + kol + r"\s*\)\s*\{",
    ]
    adaylar = []
    for desen in donguler:
        for m in re.finditer(desen, govde):
            adaylar.append((m.start(), re.escape(m.group("p")), m.end() - 1))
    for m in re.finditer(r"for\s*\(\s*(?:var|let)\s+(?P<i>[\w$]+)\s*=\s*0\s*;\s*(?P=i)\s*<\s*"
                         r"(?P<k>" + kol + r")\s*\.\s*length\s*;\s*(?:(?P=i)\s*\+\+|\+\+\s*"
                         r"(?P=i)|(?P=i)\s*\+=\s*1)\s*\)\s*\{", govde):
        adaylar.append((m.start(), re.escape(m.group("k")) + r"\s*\[\s*"
                        + re.escape(m.group("i")) + r"\s*\]", m.end() - 1))
    for bas, oge, ac in adaylar:
        if not _ust_duzeyde(govde, bas):
            continue
        try:
            ic = govde[ac + 1:_eslesen_parantez(govde, ac)]
        except ValueError:
            continue
        ekle = re.search(oge + r"\s*\.\s*classList\s*\.\s*add\(\s*['\"]gorunur['\"]", ic)
        if ekle and not _KOSUL_SOZU.search(ic[:ekle.start()]) \
                and "{" not in ic[:ekle.start()]:
            return True
    return False


@pytest.mark.parametrize("yol", _ACIL_SAYFALARI)
def test_gozcu_betigi_gozcusuzlugu_yoklar_ve_hepsini_acar(yol: str):
    html = (_KOK / yol).read_text(encoding="utf-8")
    kuran = [b for b in _satir_ici_betikler(html) if "new IntersectionObserver" in b]
    assert kuran, f"{yol}: `.acil` öğesi var ama gözcüyü kuran betik yok"
    for b in kuran:
        yeni = b.index("new IntersectionObserver")
        assert re.search(_IO_VAR, b[:yeni]), (
            f"{yol}: `new IntersectionObserver` gözcünün varlığı yoklanmadan "
            "çağrılıyor — gözcüsüz tarayıcıda betik fırlatır")
        sorun = _gozcusuz_dal_ihlali(b)
        assert sorun is None, (
            f"{yol}: {sorun} — <head>'deki kapı bir gün ayrışırsa gövde "
            "görünmez kalır (ikinci kilit)")


def test_sayfa_bekcisinin_DISI_var():
    """Kapı koşulu HESAPLANIR: koşullu tek satır, süslü parantezli if ve
    `&&` biçimi geçer; koşulsuz ekleme, `|| true` kuyruğu, ters koşul,
    yalnız yorumda geçen yoklama ve ikinci koşulsuz ekleme geçmez."""
    ekle = "document.documentElement.classList.add('kademeli');"
    gecer = [f"if ('IntersectionObserver' in window) {ekle}",
             f"var x = 1;\nif (\"IntersectionObserver\" in window) {{\n  {ekle}\n}}",
             f"window.IntersectionObserver && {ekle}",
             f"if (typeof IntersectionObserver !== 'undefined' && x) {ekle}",
             f"!('IntersectionObserver' in window) || {ekle}"]
    gecmez = [ekle,
              f"if ('IntersectionObserver' in window) {{}}\n{ekle}",
              f"if (!('IntersectionObserver' in window)) {ekle}",
              f"if ('IntersectionObserver' in window || true) {ekle}",
              f"if ('IntersectionObserver' in window || x) {ekle}",
              f"if ('IntersectionObserver' in window) {ekle}\n{ekle}",
              f"if (x) {{}} else {ekle}",
              _js_yorumsuz(f"// if ('IntersectionObserver' in window)\n{ekle}")]
    assert [_kapi_gozcuye_bagli(b) for b in gecer] == [True] * len(gecer)
    assert [_kapi_gozcuye_bagli(b) for b in gecmez] == [False] * len(gecmez)
    # Tanınmayan kapı yazımları da bulunur.
    for b in ("document.documentElement.className += ' kademeli';",
              "document.body.classList.toggle('kademeli', true);",
              "document.documentElement.setAttribute('class', 'kademeli');"):
        assert _kapi_yazimlari(b), b
    assert not _kapi_yazimlari("el.classList.add('gorunur'); var s = 'kademeli giriş';")


def test_gozcusuz_dal_bekcisinin_DISI_var():
    """Gözcüsüz dal BÜTÜN öğeleri açmalı: forEach.call, forEach, for-of ve
    sayaçlı döngü geçer; yalnız ilk öğeyi açan dal, koşullu açan döngü,
    başka koleksiyon, `return`den sonra gelen döngü ve dalın hiç olmaması
    kalır."""
    bas = ("var ogeler = document.querySelectorAll('.acil');\n"
           "if (!('IntersectionObserver' in window)) {\n")
    son = "\n  return;\n}\nvar g = new IntersectionObserver(function () {});"

    def b(dal):
        return bas + dal + son

    gecer = [
        "Array.prototype.forEach.call(ogeler, function (el) {\n"
        "  el.classList.add('gorunur');\n});",
        "ogeler.forEach(function (el) { el.classList.add('gorunur'); });",
        "ogeler.forEach((el) => { el.classList.add('gorunur'); });",
        "for (const el of ogeler) { el.classList.add('gorunur'); }",
        "for (var i = 0; i < ogeler.length; i++) { ogeler[i].classList.add('gorunur'); }",
    ]
    gecmez = [
        "if (ogeler[0]) ogeler[0].classList.add('gorunur');",
        "Array.prototype.forEach.call(ogeler, function (el, i) {\n"
        "  if (i === 0) el.classList.add('gorunur');\n});",
        "Array.prototype.forEach.call(document.querySelectorAll('.x'), "
        "function (el) { el.classList.add('gorunur'); });",
        "return;\nogeler.forEach(function (el) { el.classList.add('gorunur'); });",
        "if (x) { ogeler.forEach(function (el) { el.classList.add('gorunur'); }); }",
    ]
    assert [_gozcusuz_dal_ihlali(b(d)) for d in gecer] == [None] * len(gecer)
    assert all(_gozcusuz_dal_ihlali(b(d)) for d in gecmez)
    assert _gozcusuz_dal_ihlali("var g = new IntersectionObserver(f);")
    # Koşulu gözcü yokken de yanlış olabilen dal gözcüsüz dal sayılmaz.
    assert _gozcusuz_dal_ihlali(b(gecer[0]).replace(
        "!('IntersectionObserver' in window)", "!('IntersectionObserver' in window) && x"))


# ---------------------------------------------------------------------------
# (4) davranış — sahte DOM ile KOŞTURULUR (node varsa)
# ---------------------------------------------------------------------------

_NODE = shutil.which("node")

_KADEME_KOSUCU = r"""
var BETIKLER = @@BETIKLER@@, N = @@N@@;
function sinifListesi() {
  var s = {};
  return {
    add: function () { for (var i = 0; i < arguments.length; i++) s[arguments[i]] = true; },
    remove: function () { for (var i = 0; i < arguments.length; i++) delete s[arguments[i]]; },
    toggle: function (c, z) { var a = z === undefined ? !s[c] : !!z; if (a) s[c] = true; else delete s[c]; return a; },
    contains: function (c) { return !!s[c]; }
  };
}
function kos(gozcuVar) {
  var ogeler = [];
  for (var i = 0; i < N; i++) ogeler.push({ classList: sinifListesi() });
  var gozculer = [], hatalar = [];
  function Gozcu(cb) { this.cb = cb; this.gozlenen = []; gozculer.push(this); }
  Gozcu.prototype.observe = function (e) { this.gozlenen.push(e); };
  Gozcu.prototype.unobserve = function () {};
  var window = gozcuVar ? { IntersectionObserver: Gozcu } : {};
  var document = {
    documentElement: { classList: sinifListesi() },
    querySelectorAll: function (s) { return s === '.acil' ? ogeler : []; }
  };
  // Tarayıcıdaki gibi: bir betiğin hatası sonrakileri durdurmaz.
  BETIKLER.forEach(function (b) {
    try { new Function('window', 'document', 'IntersectionObserver', b)(
            window, document, window.IntersectionObserver); }
    catch (h) { hatalar.push(String(h)); }
  });
  function acik() { return ogeler.filter(function (e) { return e.classList.contains('gorunur'); }).length; }
  var sonuc = { kapi: document.documentElement.classList.contains('kademeli'),
                acik: acik(), hatalar: hatalar,
                gozlenen: gozculer.reduce(function (t, g) { return t + g.gozlenen.length; }, 0) };
  gozculer.forEach(function (g) {
    g.cb(g.gozlenen.map(function (e) { return { isIntersecting: true, target: e }; }), g);
  });
  sonuc.kesisinceAcik = acik();
  return sonuc;
}
console.log(JSON.stringify({ yok: kos(false), var: kos(true) }));
"""


@pytest.mark.skipif(_NODE is None, reason="node kurulu değil")
@pytest.mark.parametrize("yol", _ACIL_SAYFALARI)
def test_kademe_betikleri_davranis(yol: str):
    """Sayfanın satır içi betikleri belge sırasıyla koşturulur. Gözcü yokken:
    kapı sınıfı YOK ve N/N `.acil` öğesi `gorunur`. Gözcü varken: kapı VAR,
    N/N öğe gözlenir ve kesişince N/N açılır. Kaynak bekçisinin okuyamadığı
    bir yazım burada yine davranışıyla ölçülür."""
    html = (_KOK / yol).read_text(encoding="utf-8")
    n = len(_tara(html).acil)
    betikler = re.findall(r"<script>(.*?)</script>", _yorumsuz_html(html), re.S)
    program = (_KADEME_KOSUCU.replace("@@BETIKLER@@", json.dumps(betikler))
               .replace("@@N@@", str(n)))
    cikti = subprocess.run([_NODE, "-"], input=program, capture_output=True,
                           encoding="utf-8", timeout=60)
    assert cikti.returncode == 0, cikti.stderr
    r = json.loads(cikti.stdout)
    assert r["yok"]["kapi"] is False, f"{yol}: gözcü yokken kapı sınıfı kondu: {r}"
    assert r["yok"]["acik"] == n, f"{yol}: gözcü yokken {r['yok']['acik']}/{n} öğe açık: {r}"
    assert r["var"]["kapi"] is True, f"{yol}: gözcü varken kapı sınıfı yok: {r}"
    assert r["var"]["gozlenen"] == n, f"{yol}: {r['var']['gozlenen']}/{n} öğe gözleniyor: {r}"
    assert r["var"]["kesisinceAcik"] == n, f"{yol}: kesişince {r['var']['kesisinceAcik']}/{n}: {r}"


# ---------------------------------------------------------------------------
# (5) Panel
# ---------------------------------------------------------------------------

def test_panel_kapi_sinifini_koymaz():
    """Panel `rytho.css`i yüklüyor ve hata toast kabı `acil` sınıfını
    taşıyor. Kapı sınıfı panelde de konursa kap yeniden opaklık 0'a iner:
    hata bildirimleri (`role="alert"`) ekranda görünmez olur."""
    dosyalar = [p for p in _PANEL.rglob("*") if p.suffix in (".html", ".js")]
    assert dosyalar, "panel dosyaları bulunamadı — yol değişti, bekçi kör"
    # Sınıf olarak koyma biçimleri: tam dize literali ya da class="…".
    # Düz kelime aranmıyor — "kademeli" sıradan bir Türkçe kelime, panel
    # metninde geçmesi kapıyı açmaz.
    sinif = re.compile(r"""['"]""" + _KAPI + r"""['"]|class="[^"]*(?<![\w-])"""
                       + _KAPI + r"""(?![\w-])""")
    koyan = [p.relative_to(_PANEL).as_posix() for p in dosyalar
             if sinif.search(p.read_text(encoding="utf-8"))]
    assert not koyan, (
        f"panel `{_KAPI}` sınıfını anıyor: panelin `acil`i toast kabı, kapı "
        f"onu da gizler — {koyan}")
