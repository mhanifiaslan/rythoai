"""Firestore kural metni için küçük bir okuyucu — kural bekçilerinin ortak
yardımcısı (`test_sikayetler`, `test_engelleme`).

Neden var: iki dosyanın bekçileri de "bloktaki İLK `allow`ı oku" desenini
kullanıyordu ve aynı yoldan atlatılabiliyordu. Firestore'da bir belgeye
uyan bütün `allow` ifadeleri VEYA'lanır — aynı bloktaki ikinci bir
`allow create` de, aynı koleksiyona uyan ikinci bir `match` bloğu da (joker
adı farklı, `{x=**}` ya da belgeler düzeyinde `/{document=**}`) tek bir `||`
gibi kilidi açar. İlk ifadeyi okuyan bekçi bunların hiçbirini görmez:
`test_sikayetler`te ikinci create, ikinci blok ve `{r=**}` mutasyonları
(çürütme turları), `test_engelleme`de friends/nudges/blocked için aynı
sınıftan dokuz mutasyon (kopyada, 2026-12-21) yeşil kalmıştı.

Girdi YORUMSUZ kural metnidir (her test kendi `_yorumsuz` işleviyle atar;
yorum atılmazsa kuralı ANLATAN yorum bekçiyi geçirirdi). Okuyucu dize
farkındadır (tek/çift tırnak; ters bölü bir sonraki karakteri kaçırır):
`matches('[A-Za-z0-9]{1,128}')` gibi bir desendeki süslü parantez blok,
`';'` de ifade sınırı sayılmaz — sayılsaydı meşru bir sıkılaştırma bekçiyi
yanlış teşhisle kırmızıya düşürürdü.

Bilinçli sınır: kural dilini tam ayrıştırmaz. Tanımadığı bir `match`
biçimi, dengesiz parantez/dize ya da blok gövdesinde `allow`/`function`
olmayan bir ifade görürse DÜŞER; sessizce atlamaz. Yorumları atan iki
`_yorumsuz` işlevi dize farkında DEĞİL: dize içindeki `//` ya da `/*`
yorumu erken açar (bugün kurallarda yok; olursa çoğunlukla dengesiz dize
olarak düşer, ama `'/*'` … `*/` arasında kalan kod bekçiden saklanabilir).
"""
from __future__ import annotations

import re

TB = chr(92)            # ters bölü — kaynakta kaçış katmanına güvenilmez

_PARCA = r"(?:[^\s{}/]+|\{[^}\s]*\})"
_MATCH = re.compile(rf"match\s*(/{_PARCA}(?:/{_PARCA})*)\s*\{{")
_KELIME_HARFI = re.compile(r"[A-Za-z0-9_.$]")

#: `write` = create + update + delete, `read` = get + list (kural dili).
_ACILIM = {"write": {"create", "update", "delete"}, "read": {"get", "list"}}
YAZMA = frozenset({"write", "create", "update", "delete"})


def _anahtar_kelime(metin: str, i: int, kelime: str) -> bool:
    """`metin[i:]` `kelime` anahtar sözcüğüyle mi başlıyor? Önünde ad
    harfi ya da nokta olmamalı (`.matches(` değil), ardından boşluk, `(`
    ya da `/` gelmeli (`matches` değil). `/` bilerek var: boşluksuz
    `match/x/{y}` yazımı tanınmasaydı blok hiç sayılmaz, içindeki izinler
    bekçiden kaçardı."""
    if not metin.startswith(kelime, i):
        return False
    if i > 0 and _KELIME_HARFI.match(metin[i - 1]):
        return False
    sonraki = metin[i + len(kelime):i + len(kelime) + 1]
    return sonraki == "" or sonraki.isspace() or sonraki in "(/"


def kural_bloklari(kurallar: str) -> list[dict]:
    """Her `match <yol> { … }` bloğu: `yol` (bloğun kendi yolu), `tam_yol`
    (dıştaki match bloklarının yollarıyla birleşik), `derinlik` (kaç süslü
    parantezin içinde açıldığı; `service` bloğu da sayılır) ve `govde`
    (bloğun kendi parantezleri arasındaki metin).

    Yoldaki joker (`{reportId}`) parantez sayılmaz; dize içindeki süslü
    parantez de sayılmaz."""
    bloklar: list[dict] = []
    yigin: list[tuple[int, str | None, str]] = []
    i, tirnak = 0, None
    while i < len(kurallar):
        c = kurallar[i]
        if tirnak:
            if c == TB:
                i += 2
                continue
            if c == tirnak:
                tirnak = None
        elif c in "'\"":
            tirnak = c
        elif _anahtar_kelime(kurallar, i, "match"):
            eslesme = _MATCH.match(kurallar, i)
            assert eslesme, f"tanınmayan match biçimi: {kurallar[i:i + 80]}"
            ust = yigin[-1][2] if yigin else ""
            yol = eslesme.group(1)
            yigin.append((eslesme.end(), yol, ust + yol))
            i = eslesme.end()
            continue
        elif c == "{":
            yigin.append((i + 1, None, yigin[-1][2] if yigin else ""))
        elif c == "}":
            assert yigin, "kural metninde fazladan '}'"
            bas, yol, tam_yol = yigin.pop()
            if yol is not None:
                bloklar.append({"yol": yol, "tam_yol": tam_yol,
                                "derinlik": len(yigin),
                                "govde": kurallar[bas:i]})
        i += 1
    assert not yigin and tirnak is None, "kural metninde dengesiz parantez/dize"
    return bloklar


def _parcalar(yol: str) -> list[str]:
    return [p for p in yol.split("/") if p]


def _dokunur(parcalar: list[str], hedef: list[str | None]) -> bool:
    """`parcalar` yolu `hedef` koleksiyonundaki bir belgeye YA DA onun
    altındaki herhangi bir yola uyabilir mi? `hedef`teki None herhangi bir
    kimliktir. Tekli joker bir parçaya, `{x=**}` sıfır ya da daha çok
    parçaya uyar; koleksiyonun ÜSTÜNDE biten yol (`/users/{uid}`) onun
    belgelerine uymaz. `{x=**}`in sıfır parçaya da uyması rules_version
    '2' anlamıdır (Firebase belgesi; dosya o sürümde)."""
    for i, parca in enumerate(parcalar):
        if parca.startswith("{") and "=**" in parca:
            return True
        if i == len(hedef):
            return True
        if parca.startswith("{") or hedef[i] is None:
            continue
        if parca != hedef[i]:
            return False
    return False


def dokunan_bloklar(kurallar: str, koleksiyon: list[str | None]) -> list[dict]:
    """`/databases/{database}/documents/<koleksiyon>` belgelerine ya da
    onların alt yollarına uyabilen BÜTÜN bloklar — joker adı ne olursa
    olsun, dıştaki bloğun içinde açılmış olsun ya da belgeler düzeyinde
    tam yolla yazılmış olsun. Alt yollar bilerek sayılır: bugün hiçbir
    korunan koleksiyonun meşru alt koleksiyon kuralı yok; biri gelirse
    bekçi kırmızı olur ve bilerek genişletilir."""
    hedef = ["databases", None, "documents", *koleksiyon]
    return [b for b in kural_bloklari(kurallar)
            if _dokunur(_parcalar(b["tam_yol"]), hedef)]


def koleksiyonun_tek_blogu(kurallar: str, koleksiyon: list[str | None]) -> dict:
    """Koleksiyona uyan TEK blok; birden çoksa ya da hiç yoksa düşer."""
    bulunan = dokunan_bloklar(kurallar, koleksiyon)
    assert len(bulunan) == 1, (
        f"{'/'.join(p or '*' for p in koleksiyon)} koleksiyonuna "
        f"{len(bulunan)} blok uyuyor: {[b['tam_yol'] for b in bulunan]}")
    return bulunan[0]


def ifadeler(govde: str) -> list[str]:
    """Blok gövdesinin KENDİ düzeyindeki ifadeleri (iç blokların içi
    bölünmez). `;` yalnız dize ve iç blok dışında ifade sınırıdır;
    `function`/`match` ifadesi kendi kapanan parantezinde biter.
    Kural dilinde `;` İSTEĞE BAĞLI olduğu için kendi düzeyinde başlayan
    her `allow`/`function` de yeni ifade açar — yoksa noktalı virgülü
    yazılmamış bir önceki izne yapışan ikinci `allow` tek izin gibi
    okunur ve "tek yazma izni" bekçileri yeşil kalırdı."""
    sonuc: list[str] = []
    bas, derinlik, tirnak, i = 0, 0, None, 0

    def kes(son: int) -> None:
        parca = govde[bas:son].strip()
        if parca:
            sonuc.append(parca)

    while i < len(govde):
        c = govde[i]
        if tirnak:
            if c == TB:
                i += 2
                continue
            if c == tirnak:
                tirnak = None
        elif c in "'\"":
            tirnak = c
        elif derinlik == 0 and govde[bas:i].strip() and (
                _anahtar_kelime(govde, i, "allow")
                or _anahtar_kelime(govde, i, "function")):
            kes(i)
            bas = i
            continue
        elif derinlik == 0 and _anahtar_kelime(govde, i, "match"):
            eslesme = _MATCH.match(govde, i)
            assert eslesme, f"tanınmayan match biçimi: {govde[i:i + 80]}"
            derinlik = 1
            i = eslesme.end()
            continue
        elif c == "{":
            derinlik += 1
        elif c == "}":
            derinlik -= 1
            assert derinlik >= 0, "gövdede fazladan '}'"
            bastaki = govde[bas:i].lstrip()
            if derinlik == 0 and (_anahtar_kelime(bastaki, 0, "function")
                                  or _anahtar_kelime(bastaki, 0, "match")):
                kes(i + 1)
                bas = i + 1
        elif c == ";" and derinlik == 0:
            kes(i)
            bas = i + 1
        i += 1
    assert derinlik == 0 and tirnak is None, "gövdede dengesiz parantez/dize"
    kes(len(govde))
    return sonuc


def izinler(govde: str, fonksiyon_serbest: bool = False
            ) -> list[tuple[frozenset[str], str]]:
    """Blok gövdesindeki `allow` ifadeleri: (işlemler, koşul). Koşulsuz
    `allow read;` koşulu "true" sayılır — bekçi en kötü yorumu seçer;
    kural dilinin onu nasıl değerlendirdiği burada ölçülmedi.

    İç `match` bloğu her zaman düşer (kendi alt yolunu açar, bekçi onu
    okumaz). `function` yalnız `fonksiyon_serbest` ise atlanır: işlev izin
    VERMEZ, yalnız `allow` koşulunun içinden çağrılır. `allow`/`function`
    olmayan bir ifade de düşer: bekçi bloğun TAMAMINI tutar, yalnız
    tanıdığı satırları değil."""
    sonuc = []
    for ifade in ifadeler(govde):
        if _anahtar_kelime(ifade, 0, "function"):
            assert fonksiyon_serbest, f"blokta işlev var: {ifade[:80]}"
            continue
        assert not _anahtar_kelime(ifade, 0, "match"), (
            f"blokta iç match bloğu var: {ifade[:80]}")
        eslesme = re.fullmatch(
            r"allow\s+([a-z]+(?:\s*,\s*[a-z]+)*)\s*(?::\s*if\s+(.+))?",
            ifade, re.S)
        assert eslesme, f"tanınmayan ifade: {ifade[:80]}"
        islemler = frozenset(x.strip() for x in eslesme.group(1).split(","))
        sonuc.append((islemler, (eslesme.group(2) or "true").strip()))
    return sonuc


def acik_islemler(islemler: frozenset[str]) -> set[str]:
    """`write`/`read` kısaltmaları açılmış işlem kümesi."""
    acik: set[str] = set()
    for islem in islemler:
        acik |= _ACILIM.get(islem, {islem})
    return acik
