"""Panel sözlüğü sunucunun YAZDIĞI kümeyi kapsıyor mu — kaynak bekçisi.

NEDEN bekçi: `web/rytho-admin/sozluk.js` denetim izinin ve zilin üç
kümesini Türkçeye çeviriyor ve üçü de sunucudan sessizce ayrışmıştı
(PANEL-2 / PANEL-7, ölçüldü 2026-12-20):

* `EYLEMLER` — denetim eyleminin adı. Ödeme webhook'u (`api/billing.py`)
  `adminAudit`'e 13 `billing.*` eylemi yazıyor ve hiçbiri sözlükte yoktu:
  parası alınıp kredisi yüklenmemiş kullanıcının izi Sistem'de ham
  İngilizce kodla, gri rozetle, sıradan bir kayıt gibi duruyordu. Sistem'in
  eylem seçicisi bu listeden kurulduğu için o eylemler seçiciden de
  seçilemiyordu; yalnız adrese elle yazılan `#/sistem?action=billing.…`
  ile süzülebiliyordu (`sistem.js` adresten gelen bilinmeyen eylemi
  seçiciye ham koduyla ekliyor).
* `PARAMETRE` — iz parametresinin adı. `partner.update` `PartnerPatch`
  alanlarını yazıyor; sözlükte `minPayout` vardı (sunucu `minPayoutTry`
  yazıyor), `sharePercent`/`notes`/`taxId`/`iban`/`hasNote` yoktu — mali
  işlemin izi İngilizce görünüyordu. `note` ise hiçbir yazanı olmayan ölü
  anahtardı.
* `DIKKAT` — zil kalemi (`admin_service.attention` `tur`). Sözlükte
  olmayan tür Genel'in Dikkat listesinde, Genel'in kendi `/attention`
  isteği başarılıyken ham anahtarla basılır (`genel.js` `dikkatListesi`:
  sözlük yoksa yedek etiket anahtarın kendisi; istek düşerse zilin
  `label`lı listesine geçer). Zil (`app.js`
  `dikkatNormalize`) sunucunun `label`ını kullanır; ham anahtar orada
  yalnız `label`sız kalemde çıkar — `ekle(…)` ile gelenler `label`
  taşımıyor.

Dördüncü küme sözlükte değil `gorunumler/sistem.js`te: Sistem →
Veritabanı dizinleri satırının adı (`dizinAdi`, koleksiyon ve alan
sözlüğü). Sunucu yeni bir yoklama biçimi eklemişti
(`reports(createdAt >= taban, createdAt DESC)`) ve panel onu
"reports: kayıt tarihi + kayıt tarihi (yeniden eskiye)" diye — koleksiyon
İngilizce, aralık koşulu kaybolmuş — basıyordu.

`eylem()` / `parametreAdi()` / `dikkat()` bilinmeyeni HAM döndürür: ekran
kırılmaz, yalnız anlamsızlaşır. Hiçbir davranış testi bu yüzden
yakalamıyordu.

Küme elle yazılmış bir listeden DEĞİL, kaynağın kendisinden türetilir:
`"action"` anahtarlı her sözlük `adminAudit` yazımıdır (backend'de başka
yok — `test_adminaudit_yazani_yalniz_iki_dosya` bunu tutuyor). Eylem adı ya
da `params` bir fonksiyon parametresinden geliyorsa o fonksiyonun çağrı
yerlerine inilir (`_audit(...)`, `_denetim_izi(...)`, `_rest_izi(...)`).
Yani yeni bir `_audit` çağrısı, yeni bir webhook izi ya da araya giren yeni
bir yardımcı bu dosyaya dokunmadan kapsama girer. Zil türleri ise
`attention()`in DÖNDÜRDÜĞÜ listenin veri akışından okunur
(`_dikkat_turleri`): liste yalnız sözlük literaliyle büyüyebilir. Çözülemeyen
ifade ya da izlenemeyen yol (dışarıdan gelen değişken eylem adı, `.update()`
ile büyüyen params, `dict(tur=…)` ya da bir yardımcının döndürdüğü zil
kalemi, gövdede yeniden bağlanan parametre, `+=`/`for`/`with`/demetle
bağlanan ad, ikinci ya da bezeyicili `def attention`) SESSİZCE atlanmaz:
test düşer, çünkü atlanan her ifade kümeden bir parça eksiltir ve alt küme
denetimi yine yeşil kalırdı. Çözücünün GÖRMEDİĞİ yollar — sınırı bunlar:
dinamik bağlama (`globals()[…]`, `setattr`, `exec`), başka bir modülden
yapılan `admin_service.attention = …` ataması ve `ast`in göremediği her şey
(çalışma anında üretilen kod).

Yorumlar eşleşmeye girmez (CLAUDE.md §5 — bir şeyi ANLATAN yorum bekçiyi
yanıltmasın): Python tarafı `ast` ile (yorum ve docstring dışarıda), JS
tarafı yorumları atan bir dizgeçle okunur. `sozluk.js`'in kendi yorumları
`report.update`, `feedback.update` gibi eylem kodlarını anıyor ve yoruma
alınmış bir liste satırı da kod gibi görünür; yorum okunsaydı listeden
düşen bir eylem yorumda durduğu için "var" sayılırdı.

Çalıştırma:  .venv/bin/python -m pytest tests/test_panel_sozluk_kapsami.py -q
"""
from __future__ import annotations

import ast
import importlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Iterator

import pytest

_BACKEND = Path(__file__).resolve().parents[1]
_ADMIN = _BACKEND / "api" / "admin.py"
_BILLING = _BACKEND / "api" / "billing.py"
_ADMIN_SERVIS = _BACKEND / "services" / "admin_service.py"
_SOZLUK = _BACKEND.parent / "web" / "rytho-admin" / "sozluk.js"
_SISTEM = _BACKEND.parent / "web" / "rytho-admin" / "gorunumler" / "sistem.js"
_NODE = shutil.which("node")

# Değerlerine dokunup anahtar kümesini AYNEN geçiren yardımcılar. Gerekçe
# her birinin kendi tanımında: `_ortak_izi_maskele` ödeme kimliklerini
# "<N hane — gizlendi>" işaretine indirir, "ötekilere dokunmaz"
# (admin.py docstring). Buraya anahtar EKLEYEN ya da SİLEN bir yardımcı
# yazılmaz — o zaman bekçi yanlış küme kıyaslardı.
_ANAHTAR_KORUYAN = {"_ortak_izi_maskele"}

# `params` anahtarı olup sözlükte BİLEREK adı olmayan (Sistem'de ham
# görünmesi istenen) anahtarlar → gerekçe. Bugün boş: her anahtarın adı var.
_BILEREK_ADSIZ: dict[str, str] = {}

# Bugün hiçbir yazanı olmayan ama sözlükte BİLEREK tutulan anahtarlar →
# gerekçe. Tek meşru sebep: yazan değişti ve ESKİ kayıtlar `adminAudit`te bu
# anahtarla duruyor (iz silinmez, hesap silinse de kalır). Bugün boş: kaldırılan
# `note` ve `minPayout` hiçbir zaman ize yazılmamıştı — admin.py ve billing.py
# git geçmişinde ikisi de params anahtarı olarak geçmiyor (`note` yalnız
# istek modelinin alanıydı: FeedbackPatch, PayoutCreate).
_TARIHSEL: dict[str, str] = {}


# ---------------------------------------------------------------------------
# Python kaynağı: AST çözücü
# ---------------------------------------------------------------------------

_FONKSIYON = (ast.FunctionDef, ast.AsyncFunctionDef)


def _kendi_dugumleri(kapsam: ast.AST) -> Iterator[ast.AST]:
    """Kapsamın kendi düğümleri — iç fonksiyon/sınıf gövdesine inmeden.

    İnseydi iç fonksiyonun yerel `params`ı dış kapsamın aynı adlı
    değişkenine karışırdı (`_rest_izi` ile `_denetim_izi` ikisi de
    `params` adını kullanıyor)."""
    yigin = list(ast.iter_child_nodes(kapsam))
    while yigin:
        dugum = yigin.pop()
        yield dugum
        if isinstance(dugum, (*_FONKSIYON, ast.ClassDef, ast.Lambda)):
            continue
        yigin.extend(ast.iter_child_nodes(dugum))


def _parametreler(fonk: ast.AST) -> list[ast.arg]:
    a = fonk.args
    liste = [*a.posonlyargs, *a.args, *a.kwonlyargs]
    if a.vararg:
        liste.append(a.vararg)
    if a.kwarg:
        liste.append(a.kwarg)
    return liste


_KAVRAMA = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _hedefte(hedef: ast.AST, ad: str) -> bool:
    """`ad` bu atama/döngü hedefinde AD olarak bağlanıyor mu — demet, liste
    ve yıldızlı öğe dahil. `x[ad] = …` ya da `x.ad = …` adı bağlamaz."""
    if isinstance(hedef, ast.Name):
        return hedef.id == ad
    if isinstance(hedef, (ast.Tuple, ast.List)):
        return any(_hedefte(e, ad) for e in hedef.elts)
    if isinstance(hedef, ast.Starred):
        return _hedefte(hedef.value, ad)
    return False


def _govdesinde(ust: ast.AST, cocuk: ast.AST) -> bool:
    return any(cocuk is s for s in ust.body)


class _Modul:
    def __init__(self, yol: Path):
        self.yol = yol
        self.agac = ast.parse(yol.read_text(encoding="utf-8"), filename=str(yol))
        self.ust: dict[ast.AST, ast.AST] = {}
        for dugum in ast.walk(self.agac):
            for cocuk in ast.iter_child_nodes(dugum):
                self.ust[cocuk] = dugum
        self._yolda: set[tuple[int, str, str]] = set()

    # -- konum ---------------------------------------------------------------

    def yer(self, dugum: ast.AST) -> str:
        return f"{self.yol.name}:{getattr(dugum, 'lineno', '?')}"

    def kapsamlar(self, dugum: ast.AST) -> list[ast.AST]:
        """En içteki fonksiyondan modüle, düğümü saran kapsamlar. Fonksiyon
        yalnız GÖVDESİNDEKİ düğümün kapsamıdır: bezeyicisi, varsayılan
        değerleri ve tip notları tanımın dış kapsamında değerlendirilir."""
        zincir: list[ast.AST] = []
        cocuk, d = dugum, self.ust.get(dugum)
        while d is not None:
            if isinstance(d, _FONKSIYON) and _govdesinde(d, cocuk):
                zincir.append(d)
            cocuk, d = d, self.ust.get(d)
        zincir.append(self.agac)
        return zincir

    def baglamalar(self, kapsam: ast.AST, ad: str) -> list[tuple[ast.AST, ast.AST | None]]:
        """Kapsamda `ad`ı bağlayan HER düğüm: (düğüm, değer). Değer yalnız
        düz `ad = X` / `ad: T = X` atamasında dolu; öteki her bağlamada
        (`+=`, `for`/`with … as`/`except … as` hedefi, demet açma, walrus,
        `import … as`, iç `def`/`class`, `del`, `match` yakalaması,
        `global`/`nonlocal`) None — o değer bekçiye görünmez. Kavrama hedefi
        sayılmaz: Python 3'te kavramanın kendi kapsamını bağlar (ad o
        kavramanın İÇİNDEYSE `_bul` ayrıca düşer). Kapsam dışından bağlama
        da sayılır: modülde herhangi bir fonksiyonun `global ad`ı,
        fonksiyonda iç fonksiyonun `nonlocal ad`ı."""
        sonuc: list[tuple[ast.AST, ast.AST | None]] = []
        for d in _kendi_dugumleri(kapsam):
            if isinstance(d, ast.Assign):
                for h in d.targets:
                    if isinstance(h, ast.Name) and h.id == ad:
                        sonuc.append((d, d.value))
                    elif _hedefte(h, ad):
                        sonuc.append((d, None))
            elif isinstance(d, ast.AnnAssign):
                if isinstance(d.target, ast.Name) and d.target.id == ad and d.value is not None:
                    sonuc.append((d, d.value))
            elif isinstance(d, (ast.AugAssign, ast.For, ast.AsyncFor)):
                if _hedefte(d.target, ad):
                    sonuc.append((d, None))
            elif isinstance(d, ast.withitem):
                if d.optional_vars is not None and _hedefte(d.optional_vars, ad):
                    sonuc.append((d, None))
            elif isinstance(d, ast.Delete):
                if any(_hedefte(h, ad) for h in d.targets):
                    sonuc.append((d, None))
            elif isinstance(d, ast.NamedExpr):
                if d.target.id == ad:
                    sonuc.append((d, None))
            elif isinstance(d, ast.alias):
                if (d.asname or d.name.partition(".")[0]) == ad:
                    sonuc.append((d, None))
            elif isinstance(d, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar,
                                *_FONKSIYON, ast.ClassDef)):
                if d.name == ad:
                    sonuc.append((d, None))
            elif isinstance(d, ast.MatchMapping):
                if d.rest == ad:
                    sonuc.append((d, None))
        dis = ast.Global if isinstance(kapsam, ast.Module) else ast.Nonlocal
        sonuc += [(d, None) for d in ast.walk(kapsam)
                  if isinstance(d, (ast.Global, ast.Nonlocal)) and ad in d.names
                  and (isinstance(d, dis) or self.kapsamlar(d)[0] is kapsam)]
        return sonuc

    def _bul(self, ad_dugumu: ast.Name):
        """Adın görüldüğü kapsam: ("param", fonk, []) ya da
        ("atama", kapsam, [değer ifadeleri]).

        Kapsamdaki BÜTÜN bağlamalar toplanır (`baglamalar`) ve değeri
        bekçiye görünmeyen tek bir bağlama bile test düşürür. Önceki sürüm
        düz `=` atamalarını alıp ötekileri sessizce atlıyordu, parametreyi de
        gövdesine bakmadan çağrı yerlerine çözüyordu: sınayıcının `+=`,
        `for`, demet, `with` ve "parametre gövdede yeniden atanır"
        mutasyonları yeşil kaldı. Gövdede yeniden bağlanan parametre de düşer
        — çağrı yerinden okunan değer o noktadan sonra geçerli değildir.

        Ad, kendisini bağlayan bir lambda'nın, kavramanın ya da sınıf
        gövdesinin içindeyse düşer: o kapsamlar modellenmiyor."""
        ad = ad_dugumu.id
        cocuk, ust = ad_dugumu, self.ust.get(ad_dugumu)
        while ust is not None and not (isinstance(ust, _FONKSIYON) and _govdesinde(ust, cocuk)):
            if isinstance(ust, ast.ClassDef) and _govdesinde(ust, cocuk):
                raise AssertionError(f"{self.yer(ad_dugumu)}: `{ad}` sınıf gövdesinde — "
                                     "çözücü sınıf kapsamını modellemez")
            if (isinstance(ust, ast.Lambda) and cocuk is ust.body
                    and ad in {p.arg for p in _parametreler(ust)}):
                raise AssertionError(f"{self.yer(ad_dugumu)}: `{ad}` bir lambda parametresi — "
                                     "değeri çağrı yerinden izlenemez")
            if isinstance(ust, _KAVRAMA) and any(_hedefte(g.target, ad) for g in ust.generators):
                raise AssertionError(f"{self.yer(ad_dugumu)}: `{ad}` bir kavrama değişkeni — "
                                     "değeri izlenemez")
            cocuk, ust = ust, self.ust.get(ust)
        for kapsam in self.kapsamlar(ad_dugumu):
            baglar = self.baglamalar(kapsam, ad)
            izlenemez = [d for d, v in baglar if v is None]
            if izlenemez:
                raise AssertionError(
                    f"{self.yer(izlenemez[0])}: `{ad}` değeri izlenemeyen bir biçimde bağlanıyor "
                    f"({type(izlenemez[0]).__name__}) — yalnız düz `{ad} = …` çözülür")
            if isinstance(kapsam, _FONKSIYON) and ad in {p.arg for p in _parametreler(kapsam)}:
                if baglar:
                    raise AssertionError(
                        f"{self.yer(baglar[0][0])}: `{ad}` parametresi gövdede yeniden atanıyor — "
                        "çağrı yerinden okunan değer artık geçerli değil")
                return "param", kapsam, []
            if baglar:
                return "atama", kapsam, [v for _, v in baglar]
        raise AssertionError(f"{self.yer(ad_dugumu)}: `{ad}` çözülemedi "
                             "(atanmadığı ya da tanınmayan bir yoldan geldiği için)")

    # -- parametreden çağrı yerine ------------------------------------------

    def _cagri_argumanlari(self, fonk: ast.AST, ad: str) -> list[ast.AST]:
        """`fonk`un `ad` parametresine çağrı yerlerinde verilen ifadeler.

        Verilmeyen yerde varsayılan ifade döner (`params=None` → None, yani
        katkı yok). Fonksiyon çağrılmadan bir yere geçirilirse (geri çağırma
        olarak saklanırsa) çağrı yerleri görünmez — test düşer."""
        tanim_kapsami = self.kapsamlar(fonk)[0]  # fonk'u tanımlayan kapsam
        konumlu = [p.arg for p in (*fonk.args.posonlyargs, *fonk.args.args)]
        varsayilan: dict[str, ast.AST | None] = {}
        for p, v in zip(reversed(konumlu), reversed(fonk.args.defaults)):
            varsayilan[p] = v
        for p, v in zip(fonk.args.kwonlyargs, fonk.args.kw_defaults):
            if v is not None:
                varsayilan[p.arg] = v
        sonuc: list[ast.AST] = []
        for d in ast.walk(tanim_kapsami):
            if isinstance(d, ast.Name) and d.id == fonk.name and isinstance(d.ctx, ast.Load):
                cagri = self.ust.get(d)
                if not (isinstance(cagri, ast.Call) and cagri.func is d):
                    raise AssertionError(f"{self.yer(d)}: `{fonk.name}` çağrılmadan geçiriliyor — "
                                         "çağrı yerleri izlenemez")
                if any(isinstance(a, ast.Starred) for a in cagri.args) or any(
                        k.arg is None for k in cagri.keywords):
                    raise AssertionError(f"{self.yer(cagri)}: `{fonk.name}` *args/**kwargs ile "
                                         "çağrılıyor — parametre eşlenemez")
                ifade = next((k.value for k in cagri.keywords if k.arg == ad), None)
                if ifade is None and ad in konumlu and konumlu.index(ad) < len(cagri.args):
                    ifade = cagri.args[konumlu.index(ad)]
                if ifade is None:
                    ifade = varsayilan.get(ad)
                if ifade is not None:
                    sonuc.append(ifade)
        return sonuc

    def _parametreden(self, fonk: ast.AST, ad: str,
                      cozucu: Callable[[ast.AST], set[str]]) -> set[str]:
        anahtar = (id(fonk), ad, cozucu.__name__)
        if anahtar in self._yolda:
            return set()
        self._yolda.add(anahtar)
        try:
            sonuc: set[str] = set()
            for ifade in self._cagri_argumanlari(fonk, ad):
                sonuc |= cozucu(ifade)
            return sonuc
        finally:
            self._yolda.discard(anahtar)

    # -- eylem adları --------------------------------------------------------

    def dizeler(self, ifade: ast.AST) -> set[str]:
        """İfadenin alabileceği bütün dize değerleri (eylem adı, zil türü)."""
        if isinstance(ifade, ast.Constant) and isinstance(ifade.value, str):
            return {ifade.value}
        if isinstance(ifade, ast.IfExp):
            return self.dizeler(ifade.body) | self.dizeler(ifade.orelse)
        if isinstance(ifade, ast.Name):
            tur, kapsam, degerler = self._bul(ifade)
            if tur == "param":
                return self._parametreden(kapsam, ifade.id, self.dizeler)
            return set().union(*(self.dizeler(v) for v in degerler))
        if (isinstance(ifade, ast.Call) and isinstance(ifade.func, ast.Attribute)
                and ifade.func.attr == "get" and isinstance(ifade.func.value, ast.Name)
                and len(ifade.args) == 2):
            # `_GERI_ALMA_IZI.get(durum, "...unmatched")`: sözlüğün bütün
            # değerleri + varsayılan. Varsayılansız `.get` None verebilir —
            # eylem adı None olamaz, o yüzden o biçim tanınmaz (düşer).
            tur, _, degerler = self._bul(ifade.func.value)
            if tur != "atama" or not all(isinstance(v, ast.Dict) for v in degerler):
                raise AssertionError(f"{self.yer(ifade)}: `.get` bir sözlük literaline çözülmedi")
            sonuc = self.dizeler(ifade.args[1])
            for sozluk in degerler:
                for v in sozluk.values:
                    sonuc |= self.dizeler(v)
            return sonuc
        raise AssertionError(f"{self.yer(ifade)}: dize çözülemedi: {ast.unparse(ifade)}")

    # -- params anahtarları ---------------------------------------------------

    def anahtarlar(self, ifade: ast.AST | None) -> set[str]:
        """Bir `params` ifadesinin üreteceği anahtarlar. İç içe sözlüğün
        anahtarları DAHİL: Sistem (`sistem.js` ayrıntı satırı) iç nesnenin
        anahtarlarını da `parametreAdi` ile basıyor (`export.users`
        `filters`)."""
        if ifade is None or (isinstance(ifade, ast.Constant) and ifade.value is None):
            return set()
        if isinstance(ifade, ast.Dict):
            sonuc: set[str] = set()
            for k, v in zip(ifade.keys, ifade.values):
                if k is None:  # {**ifade}
                    sonuc |= self.anahtarlar(v)
                    continue
                if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                    raise AssertionError(f"{self.yer(k)}: params anahtarı dize literali değil")
                sonuc.add(k.value)
                sonuc |= self._ic_anahtarlar(v)
            return sonuc
        if isinstance(ifade, ast.BoolOp):  # `params or {}`
            return set().union(*(self.anahtarlar(v) for v in ifade.values))
        if isinstance(ifade, ast.Name):
            tur, kapsam, degerler = self._bul(ifade)
            if tur == "param":
                return self._parametreden(kapsam, ifade.id, self.anahtarlar)
            sonuc = set().union(*(self.anahtarlar(v) for v in degerler))
            return sonuc | self._sonradan_eklenen(kapsam, ifade.id)
        if isinstance(ifade, ast.Call):
            ad = ifade.func.id if isinstance(ifade.func, ast.Name) else None
            if ad in _ANAHTAR_KORUYAN and len(ifade.args) == 1:
                return self.anahtarlar(ifade.args[0])
            if isinstance(ifade.func, ast.Attribute) and ifade.func.attr == "model_dump":
                return self._model_alanlari(ifade.func.value)
        raise AssertionError(f"{self.yer(ifade)}: params çözülemedi: {ast.unparse(ifade)}")

    def _ic_anahtarlar(self, deger: ast.AST) -> set[str]:
        """Değer bir sözlükse (literal ya da sözlüğe atanmış yerel ad) onun
        anahtarları; düz değerde (`req.reason`, rota parametresi) boş."""
        if isinstance(deger, ast.Dict):
            return self.anahtarlar(deger)
        if isinstance(deger, ast.Name):
            # `_bul`un AssertionError'ı YUTULMAZ: izlenemeyen bir bağlama
            # (`|=`, `for`) burada boş küme sayılsaydı iç params
            # sözlüğünün anahtarları sessizce bekçiden düşerdi.
            tur, _, degerler = self._bul(deger)
            if tur == "atama" and degerler and all(isinstance(v, ast.Dict) for v in degerler):
                return self.anahtarlar(deger)
        return set()

    def _sonradan_eklenen(self, kapsam: ast.AST, ad: str) -> set[str]:
        """`ad["k"] = …` ile eklenen anahtarlar (`config.min_build`
        `parametreler["platform"]`, `_rest_izi` `params["deneme"]`).
        `.update()`/`.setdefault()` ile büyütme izlenemez — düşer."""
        sonuc: set[str] = set()
        for d in _kendi_dugumleri(kapsam):
            hedefler: list[ast.AST] = []
            if isinstance(d, ast.Assign):
                hedefler = list(d.targets)
            elif isinstance(d, (ast.AnnAssign, ast.AugAssign)):
                hedefler = [d.target]
            for h in hedefler:
                if isinstance(h, ast.Subscript) and isinstance(h.value, ast.Name) and h.value.id == ad:
                    if not (isinstance(h.slice, ast.Constant) and isinstance(h.slice.value, str)):
                        raise AssertionError(f"{self.yer(h)}: `{ad}[…]` anahtarı dize literali değil")
                    sonuc.add(h.slice.value)
            if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                    and isinstance(d.func.value, ast.Name) and d.func.value.id == ad
                    and d.func.attr in {"update", "setdefault", "__setitem__"}):
                raise AssertionError(f"{self.yer(d)}: `{ad}.{d.func.attr}(…)` params'a izlenemeyen "
                                     f"anahtar ekliyor — `{ad}['k'] = …` biçimine çevir")
        return sonuc

    def _model_alanlari(self, nesne: ast.AST) -> set[str]:
        """`req.model_dump(...)`: `req`in tip notundaki pydantic modelin
        alanları. Kaynaktaki sınıf gövdesi değil `model_fields` okunur —
        miras alınan alan da ize yazılır."""
        if not isinstance(nesne, ast.Name):
            raise AssertionError(f"{self.yer(nesne)}: model_dump yalnız bir ada çağrılırsa çözülür")
        tur, fonk, _ = self._bul(nesne)
        notu = next((p.annotation for p in _parametreler(fonk) if p.arg == nesne.id), None) \
            if tur == "param" else None
        if not isinstance(notu, ast.Name):
            raise AssertionError(f"{self.yer(nesne)}: `{nesne.id}` tip notu bir model adı değil")
        modul_adi = ".".join(self.yol.relative_to(_BACKEND).with_suffix("").parts)
        model = getattr(importlib.import_module(modul_adi), notu.id)
        return set(model.model_fields)


def _yazan_sozlukler(modul: _Modul) -> list[tuple[ast.Dict, dict[str, ast.AST]]]:
    """`"action"` anahtarlı her sözlük literali: `adminAudit` yazımı."""
    sonuc = []
    for d in ast.walk(modul.agac):
        if isinstance(d, ast.Dict):
            alanlar = {k.value: v for k, v in zip(d.keys, d.values)
                       if isinstance(k, ast.Constant) and isinstance(k.value, str)}
            if "action" in alanlar:
                sonuc.append((d, alanlar))
    return sonuc


def _sunucu_kumesi(yol: Path) -> tuple[set[str], set[str]]:
    """(eylem adları, params anahtarları) — bir dosyanın `adminAudit`e
    yazdığı her şey."""
    modul = _Modul(yol)
    eylemler: set[str] = set()
    anahtarlar: set[str] = set()
    for _, alanlar in _yazan_sozlukler(modul):
        eylemler |= modul.dizeler(alanlar["action"])
        anahtarlar |= modul.anahtarlar(alanlar.get("params"))
    return eylemler, anahtarlar


def _tek_tanim(modul: _Modul, ad: str) -> ast.AST:
    """Modül düzeyinde `ad`ın TEK bağlaması: en üst düzeyde, bezeyicisiz bir
    `def`. Çalışma anında geçerli olan SON bağlamadır ve bezeyici dönüşü
    değiştirebilir; ilk tanımı okumak (`next(...)`) ikisini de görmüyordu —
    sınayıcının modül sonuna eklediği ikinci `def attention` ve kaleme
    ekleme yapan bezeyici yeşil kaldı. `ad = sar(ad)` sarmalaması ve başka
    bir fonksiyondan `global ad` ile yeniden bağlama da ikinci bağlama
    sayılır (`baglamalar`)."""
    baglar = modul.baglamalar(modul.agac, ad)
    tanim = baglar[0][0] if len(baglar) == 1 else None
    assert (isinstance(tanim, _FONKSIYON) and any(tanim is d for d in modul.agac.body)
            and not tanim.decorator_list), \
        (f"{modul.yol.name}: `{ad}` modülde tek ve bezeyicisiz bir `def` olmalı — "
         f"bağlamalar: {[modul.yer(d) for d, _ in baglar]}")
    return tanim


def _kalem_turu(modul: _Modul, cagri: ast.Call) -> set[str]:
    """`liste.append(X)`: X bir sözlük literali olmalı ve `tur`u tam bir kez,
    dize anahtarıyla taşımalı. `**` yayılımı ya da değişken anahtar `tur`u
    bekçinin görmediği bir değerle ezebilirdi — düşer."""
    if len(cagri.args) != 1 or cagri.keywords:
        raise AssertionError(f"{modul.yer(cagri)}: zil listesine tek konumlu argümanla eklenmeli")
    kalem = cagri.args[0]
    if not isinstance(kalem, ast.Dict):
        raise AssertionError(f"{modul.yer(cagri)}: zil kalemi sözlük literali değil "
                             f"({ast.unparse(kalem)}) — türü izlenemez; `{{\"tur\": …}}` yaz")
    if not all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in kalem.keys):
        raise AssertionError(f"{modul.yer(kalem)}: zil kaleminde `**` ya da dize olmayan anahtar — "
                             "`tur` izlenemez")
    turler = [v for k, v in zip(kalem.keys, kalem.values) if k.value == "tur"]
    if len(turler) != 1:
        raise AssertionError(f"{modul.yer(kalem)}: zil kaleminde `tur` {len(turler)} kez")
    return modul.dizeler(turler[0])


def _zil_ucu_listeyi_dokunmadan_dondurur() -> None:
    """`api/admin.py` `/attention` ucu `attention()`in listesini olduğu gibi
    döndürür: dönüş sözlüğünün `items` değeri çağrının KENDİSİ. Uç listeye
    kalem ekleseydi ya da süzseydi o kalemin türü `_dikkat_turleri`nin
    okuduğu veri akışının dışında kalırdı."""
    modul = _Modul(_ADMIN)
    uclar = [d for d in ast.walk(modul.agac) if isinstance(d, _FONKSIYON) and any(
        isinstance(dek, ast.Call) and dek.args and isinstance(dek.args[0], ast.Constant)
        and dek.args[0].value == "/attention" for dek in d.decorator_list)]
    assert len(uclar) == 1, f"`/attention` ucu {len(uclar)} kez"
    cagrilar = [d for d in ast.walk(uclar[0]) if isinstance(d, ast.Call)
                and isinstance(d.func, ast.Attribute) and d.func.attr == "attention"
                and isinstance(d.func.value, ast.Name) and d.func.value.id == "admin_service"]
    assert len(cagrilar) == 1, f"{modul.yer(uclar[0])}: `admin_service.attention()` {len(cagrilar)} kez"
    cagri = cagrilar[0]
    sozluk = modul.ust.get(cagri)
    assert (not cagri.args and not cagri.keywords and isinstance(sozluk, ast.Dict)
            and isinstance(modul.ust.get(sozluk), ast.Return)
            and any(isinstance(k, ast.Constant) and k.value == "items" and v is cagri
                    for k, v in zip(sozluk.keys, sozluk.values))), \
        f"{modul.yer(cagri)}: zil ucu listeyi dokunmadan `return {{…, \"items\": admin_service.attention()}}` " \
        "biçiminde döndürmeli"


def _dikkat_turleri() -> set[str]:
    """Zil ucunun (`/attention`) döndürebileceği her kalemin `tur`u.

    Okunan, `attention()` içindeki sözlük literallerinin hepsi DEĞİL, dönen
    listenin veri akışı. Değişmez: `attention()` tek bir yerel listeyi
    döndürür (`return liste`), liste bir kez `liste = []` ile doğar ve
    yalnız `liste.append({…, "tur": …})` ile büyür. Bunun dışındaki her
    kullanım — `dict(tur=…)`, bir yardımcının döndürdüğü kalem,
    `extend`/`+=`/`insert`, takma ad, başka bir fonksiyona geçirme, iç
    fonksiyondan döndürme, `return liste + …` — test düşürür: o yoldan
    eklenen kalem bekçiye görünmez, küme küçülür ve alt küme denetimi yine
    yeşil kalırdı. Önceki sürüm `"tur"` anahtarlı literalleri tarıyordu ve
    sınayıcının iki mutasyonu (`dict(tur=…)`, modül düzeyi bir yardımcıdan
    dönen kalem) onu tam böyle yeşil bıraktı. `tur` değeri `dizeler` ile
    çözülür; `ekle(tur, …)` yardımcısının türü çağrı yerlerinden okunur.
    Okunan gövde çalışma anındakiyle aynı olmalı: `attention` modülde tek
    ve bezeyicisiz (`_tek_tanim`)."""
    _zil_ucu_listeyi_dokunmadan_dondurur()
    modul = _Modul(_ADMIN_SERVIS)
    fonk = _tek_tanim(modul, "attention")
    kendi = list(_kendi_dugumleri(fonk))
    assert not any(isinstance(d, (ast.Yield, ast.YieldFrom)) for d in kendi), \
        f"{modul.yer(fonk)}: attention üreteç olmamalı"
    donusler = [d for d in kendi if isinstance(d, ast.Return)]
    adlar = {d.value.id for d in donusler if isinstance(d.value, ast.Name)}
    assert donusler and len(adlar) == 1 and all(isinstance(d.value, ast.Name) for d in donusler), \
        (f"{modul.yer(fonk)}: attention tek bir yerel liste adını döndürmeli: "
         f"{[ast.unparse(d.value) if d.value else None for d in donusler]}")
    liste = adlar.pop()

    dogumlar: list[ast.AST] = []
    turler: set[str] = set()
    for d in ast.walk(fonk):
        if not (isinstance(d, ast.Name) and d.id == liste):
            continue
        ust = modul.ust[d]
        if isinstance(d.ctx, ast.Store):
            bos_liste = isinstance(getattr(ust, "value", None), ast.List) and not ust.value.elts
            tek_hedef = ((isinstance(ust, ast.Assign) and len(ust.targets) == 1 and ust.targets[0] is d)
                         or (isinstance(ust, ast.AnnAssign) and ust.target is d))
            if tek_hedef and bos_liste and modul.kapsamlar(d)[0] is fonk:
                dogumlar.append(ust)
                continue
            raise AssertionError(f"{modul.yer(d)}: `{liste}` yeniden bağlanıyor — zil kalemleri izlenemez")
        if isinstance(ust, ast.Return) and ust in donusler:
            continue
        cagri = modul.ust.get(ust)
        if (isinstance(ust, ast.Attribute) and ust.value is d and ust.attr == "append"
                and isinstance(cagri, ast.Call) and cagri.func is ust):
            turler |= _kalem_turu(modul, cagri)
            continue
        raise AssertionError(f"{modul.yer(d)}: `{liste}` izlenemeyen bir yoldan kullanılıyor "
                             f"({ast.unparse(ust)}) — zil kalemi yalnız `{liste}.append({{…}})` ile eklenir")
    assert len(dogumlar) == 1, f"{modul.yer(fonk)}: `{liste} = []` {len(dogumlar)} kez"
    return turler


# ---------------------------------------------------------------------------
# sozluk.js: yorumsuz dizgeç
# ---------------------------------------------------------------------------

_JS_AD = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*|[0-9]+(?:[.][0-9]+)?")
_ACAN, _KAPAYAN = "[{(", "]})"


def _js_dizgeler(kaynak: str) -> list[tuple[str, str]]:
    """(tür, değer): "dize" | "ad" | "im". Yorumlar ATILIR; dize içindeki
    `//` yorum sayılmaz (`'https://…'`). `sozluk.js`te düzenli ifade
    literali yok (2026-12-21'de okundu); doğarsa ve içinde tırnak ya da
    `//` taşırsa bu dizgeç onu dize/yorum sanıp şaşar. Çoğu şaşmada
    `_js_blok` bloğu bulamaz ya da kapatamaz ve test düşer, ama bu garanti
    değil — o gün buraya düzenli ifade dalı eklenir."""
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
            i = n if son < 0 else son + 2
        elif c in "'\"`":
            j, parca = i + 1, []
            while j < n and kaynak[j] != c:
                if kaynak[j] == "\\" and j + 1 < n:
                    parca.append(kaynak[j + 1])
                    j += 2
                    continue
                parca.append(kaynak[j])
                j += 1
            cikti.append(("dize", "".join(parca)))
            i = j + 1
        else:
            m = _JS_AD.match(kaynak, i)
            if m:
                cikti.append(("ad", m.group()))
                i = m.end()
            else:
                cikti.append(("im", c))
                i += 1
    return cikti


def _js_blok(dizgeler: list[tuple[str, str]], ad: str) -> list[tuple[str, str]]:
    """`var AD = [ … ]` / `{ … }` gövdesi (dış parantezler hariç). İki kez
    tanımlanırsa ikincisi birinciyi gölgeler — düşer."""
    baslar = [i for i in range(len(dizgeler) - 3)
              if dizgeler[i] == ("ad", "var") and dizgeler[i + 1] == ("ad", ad)
              and dizgeler[i + 2] == ("im", "=")]
    assert len(baslar) == 1, f"sozluk.js: `var {ad} =` {len(baslar)} kez"
    bas = baslar[0] + 3
    assert dizgeler[bas][0] == "im" and dizgeler[bas][1] in "[{", f"`{ad}` literal değil"
    derinlik = 0
    for j in range(bas, len(dizgeler)):
        tur, deger = dizgeler[j]
        if tur == "im" and deger in _ACAN:
            derinlik += 1
        elif tur == "im" and deger in _KAPAYAN:
            derinlik -= 1
            if derinlik == 0:
                return dizgeler[bas + 1:j]
    raise AssertionError(f"sozluk.js: `{ad}` kapanmıyor")


def _ust_duzey(blok: list[tuple[str, str]]) -> Iterator[tuple[int, tuple[str, str]]]:
    derinlik = 0
    for k, t in enumerate(blok):
        if derinlik == 0:
            yield k, t
        if t[0] == "im" and t[1] in _ACAN:
            derinlik += 1
        elif t[0] == "im" and t[1] in _KAPAYAN:
            derinlik -= 1


def _js_eylem_kodlari() -> list[str]:
    """EYLEMLER'in her `[kod, ad, …]` öğesinin ilk dizesi."""
    blok = _js_blok(_js_dizgeler(_SOZLUK.read_text(encoding="utf-8")), "EYLEMLER")
    kodlar = []
    for k, t in _ust_duzey(blok):
        if t == ("im", "["):
            assert blok[k + 1][0] == "dize", f"EYLEMLER öğesi dizeyle başlamıyor: {blok[k + 1]}"
            kodlar.append(blok[k + 1][1])
    return kodlar


def _js_nesne_anahtarlari(ad: str, dizgeler: list[tuple[str, str]] | None = None) -> list[str]:
    if dizgeler is None:
        dizgeler = _js_dizgeler(_SOZLUK.read_text(encoding="utf-8"))
    blok = _js_blok(dizgeler, ad)
    return [t[1] for k, t in _ust_duzey(blok)
            if t[0] in ("ad", "dize") and k + 1 < len(blok) and blok[k + 1] == ("im", ":")
            and (k == 0 or blok[k - 1] == ("im", ","))]


def _parametre_degeri_dallari() -> list[str]:
    """`parametreDegeri(anahtar, v)`in dallandığı anahtarlar: gövdedeki her
    `anahtar === '…'` karşılaştırmasının dizesi (parametre adı imzadan
    okunur). Dönen küme dallarla EŞİT: `anahtar` gövdede bu biçimin dışında
    bir kez bile geçerse (`==`, ters sıra, `switch`, `HARITA[anahtar]`, bir
    yardımcıya geçirme, yeniden atama) test düşer — o yoldan kurulan dal
    listeye girmez ve prototip bekçisi onu hiç çağırmazdı. Elle yazılmış
    liste tam bu yüzden kördü: sınayıcının eklediği düz `HARITA[s]` okumalı
    yeni dal yeşil kaldı. Aynı dize iki kez geçerse ikinci dal ölüdür —
    düşer."""
    dizgeler = _js_dizgeler(_SOZLUK.read_text(encoding="utf-8"))
    baslar = [i for i in range(len(dizgeler) - 3)
              if dizgeler[i] == ("ad", "function") and dizgeler[i + 1] == ("ad", "parametreDegeri")
              and dizgeler[i + 2] == ("im", "(")]
    assert len(baslar) == 1, f"sozluk.js: `function parametreDegeri(` {len(baslar)} kez"
    param = dizgeler[baslar[0] + 3]
    assert param[0] == "ad", f"parametreDegeri'nin ilk parametresi ad değil: {param}"
    kapanis = next(k for k in range(baslar[0], len(dizgeler)) if dizgeler[k] == ("im", ")"))
    assert dizgeler[kapanis + 1] == ("im", "{"), "parametreDegeri gövdesi bulunamadı"
    derinlik, son = 0, None
    for k in range(kapanis + 1, len(dizgeler)):
        tur, deger = dizgeler[k]
        if tur == "im" and deger in _ACAN:
            derinlik += 1
        elif tur == "im" and deger in _KAPAYAN:
            derinlik -= 1
            if derinlik == 0:
                son = k
                break
    assert son is not None, "parametreDegeri gövdesi kapanmıyor"
    govde = dizgeler[kapanis + 2:son]
    dallar = []
    for k, t in enumerate(govde):
        if t != param:
            continue
        if govde[k + 1:k + 4] == [("im", "=")] * 3 and k + 4 < len(govde) and govde[k + 4][0] == "dize":
            dallar.append(govde[k + 4][1])
            continue
        raise AssertionError(f"parametreDegeri: `{param[1]}` `=== '…'` dalı dışında kullanılıyor: "
                             f"{[d for _, d in govde[max(k - 2, 0):k + 5]]}")
    assert len(dallar) == len(set(dallar)), f"parametreDegeri'nde aynı dal iki kez: {dallar}"
    return dallar


# ---------------------------------------------------------------------------
# Dizin yoklaması adları: admin_service._index_probes ↔ sistem.js dizinAdi
# ---------------------------------------------------------------------------

_SISTEM_DIZIN_BAS = "  var KOLEKSIYON = {"
_SISTEM_DIZIN_FONK = "  function dizinAdi("


def _sistem_dizin_kaynagi() -> tuple[str, str]:
    """(sözlükler, sözlükler + `dizinAdi`) — sistem.js'in yalnız bu dilimi.
    Dosyanın tamamı `_js_dizgeler`e verilmez: sistem.js düzenli ifade
    literali taşıyor (`dizinAdi`nin kendisi dahil) ve dizgeç onları
    tanımaz; sözlük dilimi düzenli ifade literali taşımıyor."""
    kaynak = _SISTEM.read_text(encoding="utf-8")
    assert kaynak.count(_SISTEM_DIZIN_BAS) == 1 and kaynak.count(_SISTEM_DIZIN_FONK) == 1
    bas = kaynak.index(_SISTEM_DIZIN_BAS)
    fonk = kaynak.index(_SISTEM_DIZIN_FONK)
    assert bas < fonk, "sistem.js: KOLEKSIYON dizinAdi'den önce tanımlanmalı"
    son = kaynak.index("\n  }\n", fonk) + len("\n  }\n")
    return kaynak[bas:fonk], kaynak[bas:son]


def _dizin_adlari() -> list[str]:
    """`_index_probes`in `adaylar` listesindeki her `("ad", kurucu)` öğesinin
    adı — Sistem'e giden `indexes[].name` bunlardır (`for ad, kur in
    adaylar`). Liste literal değilse, öğesi dize ile başlamıyorsa ya da
    `adaylar` başka bir yoldan büyüyorsa test düşer; `_index_probes` modülde
    tek ve bezeyicisiz olmalı (`_tek_tanim`)."""
    modul = _Modul(_ADMIN_SERVIS)
    fonk = _tek_tanim(modul, "_index_probes")
    atamalar, adlar = [], []
    for d in ast.walk(fonk):
        if not (isinstance(d, ast.Name) and d.id == "adaylar"):
            continue
        ust = modul.ust[d]
        if isinstance(d.ctx, ast.Store) and isinstance(ust, ast.Assign) and isinstance(ust.value, ast.List):
            atamalar.append(ust.value)
        elif not (isinstance(ust, ast.For) and ust.iter is d):
            raise AssertionError(f"{modul.yer(d)}: `adaylar` izlenemeyen bir yoldan kullanılıyor")
    assert len(atamalar) == 1, f"`adaylar` {len(atamalar)} kez atanıyor"
    for oge in atamalar[0].elts:
        assert (isinstance(oge, ast.Tuple) and oge.elts and isinstance(oge.elts[0], ast.Constant)
                and isinstance(oge.elts[0].value, str)), \
            f"{modul.yer(oge)}: dizin adayı `(\"ad\", kurucu)` biçiminde değil"
        adlar.append(oge.elts[0].value)
    return adlar


# `dizinAdi`nin (sistem.js) tanıdığı üç parça biçimi ve ekranda aldığı ek.
# Burada yazılı olan SÖZLEŞMEDİR: node koşusu JS'in aynısını ürettiğini
# ölçer; sunucu dördüncü bir biçim yazarsa `_dizin_parcalari` düşer.
# "yalin" = koşulu adda YAZILMAMIŞ alan, eşitlik DEĞİL: çoğu yoklamada `==`
# ama `users(platform, appBuild)` `platform in […]` ve `appBuild >= 1`
# kuruyor. Ekran ona ek basmaz (koşulu addan bilemez); bu bekçi de yalın
# parçanın sorgudaki koşulunu sınamaz — yalnız adın nasıl çizildiğini.
_PARCA_EKI = {"yalin": "", "sira": " (yeniden eskiye)", "aralik": " aralığı"}
# Azalan sıra yalnız ZAMAN alanında "yeniden eskiye"dir; sayı alanında
# (`users(plan, streakCount DESC)`) "büyükten küçüğe" (sistem.js
# `ZAMAN_ALANI`). Eskiden seri sayısı da "yeniden eskiye" diye çiziliyordu.
_ZAMAN_ALANI = {"createdAt", "at", "lastSeenDaily"}


def _parca_eki(alan: str, bicim: str) -> str:
    if bicim == "sira" and alan not in _ZAMAN_ALANI:
        return " (büyükten küçüğe)"
    return _PARCA_EKI[bicim]
_PARCA = re.compile(r"(?P<alan>\w+)(?: (?P<sira>DESC)| (?P<aralik>>=|>|<=|<) \S.*)?")


def _dizin_parcalari(ad: str) -> tuple[str, list[tuple[str, str]]]:
    """`koleksiyon(alan, alan DESC, alan >= taban)` → (koleksiyon,
    [(alan, biçim)…])."""
    m = re.fullmatch(r"(\w+)\((.*)\)", ad)
    assert m, f"dizin adı `koleksiyon(alan, …)` biçiminde değil: {ad!r} — Sistem onu ham basar"
    parcalar = []
    for parca in m.group(2).split(","):
        p = _PARCA.fullmatch(parca.strip())
        assert p, f"{ad!r}: `{parca.strip()}` dizinAdi'nin tanıdığı bir biçim değil — Sistem onu ham basar"
        bicim = "sira" if p.group("sira") else ("aralik" if p.group("aralik") else "yalin")
        parcalar.append((p.group("alan"), bicim))
    return m.group(1), parcalar


# ---------------------------------------------------------------------------
# Bekçiler
# ---------------------------------------------------------------------------

def test_bekci_bilinen_kayitlari_buluyor():
    """Durum bekçisi sınadığı durumun KURULDUĞUNU kendisi doğrular
    (CLAUDE.md §6, `test_kopya_devri_k2_bayragini_tasir` dersi): çözücü bir
    yolu tanımayı bıraksa küme sessizce küçülür ve alt küme denetimi
    yeşil kalırdı. Her çözüm yolu için bilinen bir kayıt çivileniyor."""
    admin_eylem, admin_param = _sunucu_kumesi(_ADMIN)
    billing_eylem, billing_param = _sunucu_kumesi(_BILLING)
    # Parametreden çağrı yerine + üçlü ifadenin iki dalı (`eylem = … if … else …`).
    assert {"user.disable", "user.enable", "report.update", "partner.update"} <= admin_eylem
    # Webhook'un üç yazanı: `.get` değerleri + varsayılanı, modül sabiti
    # üzerinden `_rest_izi`, doğrudan sözlük (`_rest_izini_coz`).
    assert {"billing.refund_reversal_untraceable", "billing.refund_reversal_unmatched",
            "billing.transfer_rest_gecici", "billing.transfer_rest_cozuldu",
            "billing.unknown_pack"} <= billing_eylem
    assert len(billing_eylem) == 13, sorted(billing_eylem)
    # Sonradan eklenen anahtar, iç içe süzgeç, `model_dump` model alanı.
    assert {"platform", "activeSince", "minPayoutTry", "iban", "hasNote"} <= admin_param
    assert {"deneme", "sonuc", "transactionId"} <= billing_param
    # `ekle(tur, …)` çağrı yeri + doğrudan `{"tur": …}` sözlüğü.
    assert {"failedPushesToday", "belowMinIos", "openReportsUnmeasured"} <= _dikkat_turleri()
    # Dizin adları: `adaylar` literali okundu ve dizinAdi'nin üç biçimi de
    # sunucuda gerçekten var (biri yoksa onun sözleşmesi sınanmamış olurdu).
    adlar = _dizin_adlari()
    assert {"adminAudit(action, at DESC)", "users(platform, appBuild)"} <= set(adlar)
    assert {b for ad in adlar for _, b in _dizin_parcalari(ad)[1]} == set(_PARCA_EKI)
    # JS tarafı da gerçekten okundu.
    assert "user.credit" in _js_eylem_kodlari()
    assert "reason" in _js_nesne_anahtarlari("PARAMETRE")
    assert "openReports" in _js_nesne_anahtarlari("DIKKAT")
    assert "feedback" in _js_nesne_anahtarlari("KOLEKSIYON", _js_dizgeler(_sistem_dizin_kaynagi()[0]))


def test_eylem_kumesi_iki_yazanla_esit():
    """EYLEMLER = admin.py `_audit` ∪ billing.py webhook izi — EŞİTLİK,
    çünkü `sozluk.js` yorumu eşitlik iddia ediyor ve iki yön de kusur:
    eksik eylem Sistem'de ham kodla ve uyarısız rozetle görünür; ölü eylem
    Sistem'in eylem süzgecinde hiç sonuç vermeyen bir seçenek olur."""
    kodlar = _js_eylem_kodlari()
    assert len(kodlar) == len(set(kodlar)), "EYLEMLER'de aynı kod iki kez (sonraki öncekini ezer)"
    sunucu = _sunucu_kumesi(_ADMIN)[0] | _sunucu_kumesi(_BILLING)[0]
    eksik = sorted(sunucu - set(kodlar))
    olu = sorted(set(kodlar) - sunucu)
    assert not eksik and not olu, f"sözlükte eksik: {eksik} · yazanı olmayan: {olu}"


def test_billing_eylem_dizeleri_cozucudan_kacmaz():
    """İkinci ağ: billing.py'deki her `billing.x` biçimli dize literali
    çözülen kümede. Çözücünün tanımadığı yeni bir yoldan (ör. bir listeden
    seçilen ad) yazılan eylem burada düşer. Yorum AST'ye hiç girmez,
    docstring ise ayrıca dışlanır: ikisi de eylemi ANLATIR, yazmaz."""
    modul = _Modul(_BILLING)
    docstringler = {id(d.body[0].value) for d in ast.walk(modul.agac)
                    if isinstance(d, (ast.Module, *_FONKSIYON, ast.ClassDef))
                    and d.body and isinstance(d.body[0], ast.Expr)
                    and isinstance(d.body[0].value, ast.Constant)}
    literaller = {d.value for d in ast.walk(modul.agac)
                  if isinstance(d, ast.Constant) and isinstance(d.value, str)
                  and id(d) not in docstringler and re.fullmatch(r"billing[.][a-z_]+", d.value)}
    kacan = sorted(literaller - _sunucu_kumesi(_BILLING)[0])
    assert not kacan, f"çözücünün görmediği billing eylemi: {kacan}"


def test_parametre_anahtarlari_sozlukte():
    """Her `params` anahtarının (iç içe olanlar ve `PartnerPatch` alanları
    dahil) Türkçe adı var; yoksa Sistem'in ayrıntı satırı onu ham basar."""
    sozluk = _js_nesne_anahtarlari("PARAMETRE")
    assert len(sozluk) == len(set(sozluk)), "PARAMETRE'de aynı anahtar iki kez"
    sunucu = _sunucu_kumesi(_ADMIN)[1] | _sunucu_kumesi(_BILLING)[1]
    eksik = sorted(sunucu - set(sozluk) - set(_BILEREK_ADSIZ))
    assert not eksik, f"PARAMETRE'de adı olmayan params anahtarı: {eksik}"


def test_parametre_sozlugunde_olu_anahtar_yok():
    """Yazanı olmayan anahtar sözlüğün sunucuyla eşleştiği izlenimini verir
    — `minPayout` tam böyle `minPayoutTry`nin yerine iki ay durdu. Eski
    kayıtlar için bilerek tutulan anahtar `_TARIHSEL`e gerekçesiyle girer."""
    sunucu = _sunucu_kumesi(_ADMIN)[1] | _sunucu_kumesi(_BILLING)[1]
    olu = sorted(set(_js_nesne_anahtarlari("PARAMETRE")) - sunucu - set(_TARIHSEL))
    assert not olu, f"PARAMETRE'de yazanı olmayan anahtar: {olu}"


def test_dikkat_turleri_sozlukte():
    """Zil ucunun döndürebileceği her tür DIKKAT'te — küme dönen listenin
    veri akışından (`_dikkat_turleri`); izlenemeyen bir yoldan eklenen
    kalem burada düşer. Ters yön aranmaz: sözlükteki fazla kalem yalnız
    anahtarla aranıyor (`dikkat(k)`), hiçbir yerde listelenmiyor — zarar
    vermez."""
    eksik = sorted(_dikkat_turleri() - set(_js_nesne_anahtarlari("DIKKAT")))
    assert not eksik, f"DIKKAT'te olmayan zil türü: {eksik}"


def test_dizin_adlarinin_koleksiyon_ve_alani_sistem_sozlugunde():
    """Sistem → Veritabanı dizinleri satırı her yoklamanın adını Türkçe
    basar; `KOLEKSIYON`/`ALAN`da (sistem.js) olmayan ad HAM kalır —
    `reports` tam böyle eksikti. Node gerektirmez: anahtar kümesi ve parça
    biçimi (`_dizin_parcalari`)."""
    dizgeler = _js_dizgeler(_sistem_dizin_kaynagi()[0])
    koleksiyon = set(_js_nesne_anahtarlari("KOLEKSIYON", dizgeler))
    alan = set(_js_nesne_anahtarlari("ALAN", dizgeler))
    eksik = []
    for ad in _dizin_adlari():
        kol, parcalar = _dizin_parcalari(ad)
        if kol not in koleksiyon:
            eksik.append(f"{ad}: koleksiyon `{kol}`")
        eksik += [f"{ad}: alan `{a}`" for a, _ in parcalar if a not in alan]
    assert not eksik, f"sistem.js sözlüğünde adı olmayan: {eksik}"


@pytest.mark.skipif(_NODE is None, reason="node kurulu değil")
def test_dizin_adlari_sistemde_sozlesmeyle_cizilir():
    """`dizinAdi` gerçekten koşturulur (node) ve her sunucu adı
    `_PARCA_EKI` sözleşmesiyle çizilir. Statik bekçi anahtarları görür ama
    JS'in parçayı NASIL bastığını görmez — aralık koşulu tam orada
    kayboluyordu (parçanın yalnız ilk kelimesi okunuyordu)."""
    _, kod = _sistem_dizin_kaynagi()
    adlar = _dizin_adlari()
    betik = (kod + "\nprocess.stdout.write(JSON.stringify({K: KOLEKSIYON, A: ALAN, cikti: "
             + json.dumps(adlar) + ".map(dizinAdi)}));\n")
    # Betik stdin'den: komut satırı kod sayfasına (Windows cp1254) takılmasın.
    sonuc = subprocess.run([_NODE], input=betik, capture_output=True, encoding="utf-8",
                           timeout=60, check=True)
    veri = json.loads(sonuc.stdout)
    assert len(veri["cikti"]) == len(adlar)
    yanlis = []
    for ad, cizilen in zip(adlar, veri["cikti"]):
        kol, parcalar = _dizin_parcalari(ad)
        beklenen = (veri["K"].get(kol, kol) + ": "
                    + " + ".join(veri["A"].get(a, a) + _parca_eki(a, b) for a, b in parcalar))
        if cizilen != beklenen:
            yanlis.append((ad, cizilen, beklenen))
    assert not yanlis, f"(ad, çizilen, beklenen): {yanlis}"


# Kod almayan ya da kodu ada çevirmeyen dışa açık fonksiyonlar. Yeni bir
# fonksiyon buraya girmeden eklenirse aşağıdaki bekçi onu da prototip
# adlarıyla çağırır ve beklenen biçimde dönmüyorsa düşer — listeye bilerek
# alınır, sessizce atlanmaz.
_KOD_CEVIRMEYEN = {"bildirimTurleriKaydet", "bildirimTurleri", "evetHayir"}


@pytest.mark.skipif(_NODE is None, reason="node kurulu değil")
def test_prototip_adli_kod_ham_doner():
    """`sozluk.js`in kod → ad çeviren her fonksiyonu nesne prototipindeki
    bir adı (`constructor`, `toString`…) HAM döndürür. Düz `HARITA[k]`
    okuması prototipi de okuyordu: `parametreAdi('toString')` ekrana
    `function toString() { [native code] }` bastırıyordu, `eylemAdi`
    undefined döndürüp rozete tire bastırıyordu (node'da ölçüldü). `eylem`
    ham kodlu yedek öğeyi, `dikkat` null'ı döndürür. `parametreDegeri`
    gövdesindeki HER dalla sınanır — dal listesi kaynaktan türetilir
    (`_parametre_degeri_dallari`), elle yazılmaz."""
    dallar = _parametre_degeri_dallari()
    # Durum bekçisi: türetme gerçekten dalları buldu (parametre adı değişse
    # ya da dizgeç gövdeyi kaçırsa liste boş döner ve hiçbir dal sınanmazdı).
    assert {"env", "type", "status", "resolution", "durum"} <= set(dallar), dallar
    betik = "\n".join([
        "var window = {};",
        _SOZLUK.read_text(encoding="utf-8"),
        "var S = window.RY.sozluk, adlar = ['constructor', 'toString', 'valueOf', 'hasOwnProperty'];",
        "var atla = " + json.dumps(sorted(_KOD_CEVIRMEYEN)) + ";",
        "var anahtarlar = " + json.dumps(dallar) + ";",
        "var yanlis = [], sinanan = [];",
        "Object.keys(S).forEach(function (f) {",
        "  if (typeof S[f] !== 'function' || atla.indexOf(f) >= 0) return;",
        "  sinanan.push(f);",
        "  adlar.forEach(function (k) {",
        "    if (f === 'parametreDegeri') {",
        "      anahtarlar.forEach(function (a) {",
        "        var v = S[f](a, k); if (v !== k) yanlis.push([f + '(' + a + ')', k, String(v)]); });",
        "      return;",
        "    }",
        "    var v = S[f](k);",
        "    var dogru = f === 'eylem' ? (Array.isArray(v) && v[0] === k && v[1] === k)",
        "      : (f === 'dikkat' ? v === null : v === k);",
        "    if (!dogru) yanlis.push([f, k, String(v)]);",
        "  });",
        "});",
        "process.stdout.write(JSON.stringify({yanlis: yanlis, sinanan: sinanan}));",
    ])
    sonuc = subprocess.run([_NODE], input=betik, capture_output=True, encoding="utf-8",
                           timeout=60, check=True)
    veri = json.loads(sonuc.stdout)
    # Durum bekçisi: çağrılar gerçekten yapıldı (dışa açım boş dönseydi
    # ya da hepsi atlansaydı test hiçbir şey sınamadan yeşil kalırdı).
    assert {"eylem", "eylemAdi", "kosuDurumAdi", "parametreAdi", "dikkat",
            "parametreDegeri", "olayAdi"} <= set(veri["sinanan"]), veri["sinanan"]
    assert not veri["yanlis"], f"(fonksiyon, kod, dönen): {veri['yanlis']}"


def test_adminaudit_yazani_yalniz_iki_dosya():
    """Çözücü yalnız admin.py ve billing.py'yi okuyor. `"action"` anahtarlı
    sözlük (= `adminAudit` yazımı) üçüncü bir dosyada doğarsa, ya da o iki
    dosyanın yazan yardımcıları başka bir modülden çağrılırsa (çağrı yeri
    çözücünün görmediği dosyada kalır), küme sessizce eksik olurdu."""
    yazan_adlari = {"_audit", "_denetim_izi", "_rest_izi", "_rest_izini_coz"}
    yazanlar: set[Path] = set()
    disaridan: list[str] = []
    for dizin, altlar, dosyalar in os.walk(_BACKEND):
        altlar[:] = [a for a in altlar
                     if not a.startswith(".") and a not in {"tests", "__pycache__", "node_modules"}]
        for ad in dosyalar:
            if not ad.endswith(".py"):
                continue
            yol = Path(dizin) / ad
            agac = ast.parse(yol.read_text(encoding="utf-8"), filename=str(yol))
            for d in ast.walk(agac):
                if isinstance(d, ast.Dict) and any(
                        isinstance(k, ast.Constant) and k.value == "action" for k in d.keys):
                    yazanlar.add(yol)
                if yol not in (_ADMIN, _BILLING) and (
                        (isinstance(d, ast.Name) and d.id in yazan_adlari)
                        or (isinstance(d, ast.Attribute) and d.attr in yazan_adlari)
                        or (isinstance(d, ast.alias) and d.name in yazan_adlari)):
                    disaridan.append(f"{yol.relative_to(_BACKEND)}:{getattr(d, 'lineno', '?')}")
    assert yazanlar == {_ADMIN, _BILLING}, sorted(str(y.relative_to(_BACKEND)) for y in yazanlar)
    assert not disaridan, f"iz yazan yardımcı başka modülden kullanılıyor: {disaridan}"
