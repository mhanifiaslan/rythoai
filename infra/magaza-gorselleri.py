#!/usr/bin/env python3
"""Mağaza görselleri — iki mağaza, TEK tasarım, aynı simülatör yakalamaları.

Kullanım (depo kökünden; Pillow yalnız öne çıkan grafik için gerekir ve
backend venv'inde var):
    backend/.venv/bin/python infra/magaza-gorselleri.py --dil tr   # App Store + Play TR + öne çıkan TR
    backend/.venv/bin/python infra/magaza-gorselleri.py --dil en   # Play EN + öne çıkan EN

Girdi: iPhone 17 Pro Max simülatöründen `xcrun simctl io <udid> screenshot`
ile alınmış 1320x2868 ham kareler (varsayılan
`store/app-store/raw/2026-12-21` ve `…-en`, git dışı). Çıktılar:

| Yer | Ölçü | Ne |
|---|---|---|
| `store/app-store/ekran/6.9/` | 1320x2868 | App Store, Dynamic Island (large) |
| `store/app-store/ekran/6.3/` | 1206x2622 | App Store, Dynamic Island (medium) — ZORUNLU grup |
| `store/play/ekran/<dil>/` | 1080x1920 | Play telefon karesi, 9:16 |
| `store/play/feature-graphic-<dil>.png` | 1024x500 | Play öne çıkan grafik |
| `web/assets/paylasim/onizleme-<dil>.png` | 1024x500 | sitenin paylaşım kartı = öne çıkan grafiğin AYNISI |

Hepsi alfa kanalsız PNG (iki mağaza da alfayı reddediyor).

## Neden iki mağaza için ayrı tuval

App Store'un zorunlu grubu "Dynamic Island (medium)" (okundu 2026-12-20);
büyük kümenin onun yerine geçtiği açıkça yazmıyor, o yüzden iki boy.
Play 2,3 kata kadar uzun kareyi KABUL ediyor ama öne çıkarılma için 9:16
ve en az 1080 px öneriyor (okundu 2026-12-21, Play Console Yardım 9866151).
App Store karesi (2,17 kat) Play'e yüklenebilirdi; öneriyi kaçırırdı.

## Neden Play karesinde durum çubuğu kadraj dışı

Ham kare iOS simülatöründen: üstünde iOS durum çubuğu var ve App Store
çerçevesi Dynamic Island çiziyor. Play'de iPhone'a özgü öğe göstermek
yanıltıcı olur (Apple'ın 2.3.10'u tersini yasaklıyor; Play'deki karşılığı
ölçülmedi, risk alınmadı). Arayüzün kendisi iki platformda aynı Flutter
kodu. Play çerçevesi o yüzden durum çubuğunu KADRAJLA atar (piksel
değişmez, yalnız kesilir), ekranın üstüne ham karenin kendi zemin renginde
boş bir şerit ve nötr bir kamera deliği koyar. Şeride simge çizilmez:
olmayan bir Android durum çubuğu uydurmak arayüz pikseli üretmek olurdu.

## Neden HTML + Chrome

Makinede Pillow yok; Chrome başsız kipte HTML'i piksel piksel basıyor ve
uygulamanın KENDİ fontlarını (pakette gelen Sora/Manrope) kullanabiliyor.
Fontlar ve kareler data: URI olarak gömülür: file:// sayfasından @font-face
yüklemek Chrome'da köken kuralına takılır ve sessizce sistem fontuna düşer.
Chrome PNG'si alfa taşıyabilir; ffmpeg `rgb24` ile kanal atılır.

## Piksel kuralı (docs/store-launch.md)

Arayüz pikseli ELLE DÜZENLENMEZ. Ham kare telefon çerçevesine yalnız
ÖLÇEKLENEREK (Play'de ayrıca üstten KIRPILARAK) girer; başlık ve alt metin
karenin DIŞINA, arka plana yazılır. "Çıkıntı" (büyütülmüş bölge) aynı
karenin değiştirilmemiş bir parçasıdır.

## Öne çıkan grafik neden burada

Eskiden ayrı bir Windows betiği (Pillow + Montserrat) üretiyordu; ekran
kareleri Sora ile, grafik Montserrat ile basılınca iki mağazanın görseli
iki ayrı marka gibi duruyordu. Aynı zemin, aynı işaret, aynı fontlar artık
tek yerden. Sitenin paylaşım kartı grafiğin piksel piksel aynısı olmak
zorunda (`backend/tests/test_web_paylasim_gorseli.py`), o yüzden kopya da
burada yazılır: ayrı yazılsaydı biri bayat kalırdı.
"""
import argparse
import base64
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIZINI = os.path.join(KOK, "apps", "mobile", "assets", "google_fonts")
LOGO = os.path.join(KOK, "apps", "mobile", "assets", "brand", "rytho_logo.svg")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

HAM_G, HAM_Y = 1320, 2868      # iPhone 17 Pro Max simülatör karesi
BEZEL = 26
# App Store çerçevesinin ekran yüksekliği: tuş yerleri buna göre ölçülmüştü,
# başka tuvalde oranla taşınır.
_APPLE_EKRAN_Y = 2868 - 760 - 150 - 2 * BEZEL

# `kirp`: ham karenin üstünden kesilen px (durum çubuğu; ölçüldü
# 2026-12-21 — saat ve simgeler 150 px'te bitiyor, Atlas karesinde
# Dynamic Island izi 148'e iniyor). `bant`: ekranın üstünde, ham kare
# ölçeğinde boş şerit (kamera deliğinin yeri).
PROFILLER = {
    "apple": dict(G=1320, Y=2868, metin_ust=170, tel_ust=760, alt=150,
                  kirp=0, bant=0, ada="island",
                  ciktilar=[(("app-store", "ekran", "6.9"), None),
                            (("app-store", "ekran", "6.3"), (1206, 2622))]),
    "play": dict(G=1440, Y=2560, metin_ust=150, tel_ust=700, alt=110,
                 kirp=160, bant=96, ada="delik",
                 ciktilar=[(("play", "ekran", "{dil}"), (1080, 1920))]),
}

# Metin kuralları docs/store-launch.md §4: sağlık iddiası yok, kesin kehanet
# yok; Plus'a bağlı içerik gösteren kare bunu SÖYLER (Apple 2.3.2).
# `cikinti`: ham karede (x, y, g, y) — büyütülüp telefonun üstüne taşınır.
# Koordinatlar 2026-12-21 yakalamalarında ölçüldü (kırpılıp gözle bakıldı).
KARELER = {
    "tr": [
        dict(ad="01-gokyuzu", kaynak="01-gokyuzu", marka=True,
             baslik="Gökyüzü bugün<br><em>sana</em> ne diyor?",
             alt="Doğum haritan ve bugünün gökyüzü<br>her gün kişisel bir içgörüde buluşur."),
        dict(ad="02-dayanak", kaynak="02-dayanak", ust="DAYANAK",
             baslik="Bu cümle<br>nereden <em>geliyor</em>?",
             alt="Hangi gezegen, hangi açı, kaç derece:<br>dayanağı tek dokunuşla gör.",
             cikinti=(14, 2080, 1292, 380)),
        dict(ad="03-dogum-haritasi", kaynak="03-dogum-haritasi", ust="DOĞUM HARİTASI",
             baslik="Doğduğun anın<br><em>gerçek</em> gökyüzü",
             alt="Gezegenler, açılar ve dereceler astronomik<br>hesapla çizilir; hazır şablonla değil."),
        # Sohbet karesi: soruyu sahip 2026-12-20'de simülatörde kendisi yazdı
        # (ücretsiz günlük haktan düştü). 2026-12-21 yakalaması aynı konuşmayı
        # geçmişten AÇTI — yeni mesaj gönderilmedi, kredi 8'de. "Haritanı ve
        # bugünün gökyüzünü" iddiasının dayanağı
        # `prompt_composer.compose_chat_message` (hafıza + harita + gökyüzü).
        dict(ad="04-sohbet", kaynak="07-sohbet", ust="SOHBET",
             baslik="Haritanı bilen<br>bir <em>sohbet</em>",
             alt="Sorunu yaz; Rytho doğum haritan ve<br>bugünün gökyüzüyle cevap verir."),
        dict(ad="05-acilar", kaynak="06-acilar", ust="AÇILAR",
             baslik="Açılar artık<br><em>anlaşılır</em>",
             alt="Ana açılar önce sade bir cümleyle anlatılır;<br>teknik ayrıntı hemen altında.",
             cikinti=(97, 417, 1126, 461)),
        dict(ad="06-kisilik", kaynak="05-kisilik", ust="KİŞİLİK",
             baslik="Astroloji,<br><em>sade</em> dille",
             alt="Element ve nitelik dengen:<br>önce ne anlama geldiği, sonra sayısı.",
             cikinti=(97, 1200, 1126, 210)),
        dict(ad="07-atlas", kaynak="04-atlas-dizin", ust="ATLAS",
             baslik="Üç gelenek,<br><em>tek uygulama</em>",
             alt="Batı astrolojisi, BaZi ve I Ching bir arada.<br>Derin okumalar Rytho+ ile açılır."),
    ],
    # İngilizce set: arayüz uygulamanın kendi İngilizcesiyle yakalandı.
    # Sohbet karesi YOK: demo hesabın tek konuşması Türkçe; İngilizce bir
    # konuşma kurmak hesaba yeni mesaj yazdırmak demek (sahibin işi).
    "en": [
        dict(ad="01-sky", kaynak="01-gokyuzu", marka=True,
             baslik="What is the sky<br><em>telling you</em> today?",
             alt="Your birth chart meets today's sky<br>in a personal insight, every day."),
        dict(ad="02-basis", kaynak="02-dayanak", ust="THE BASIS",
             baslik="Where does this<br>line <em>come from</em>?",
             alt="Which planet, which aspect, how many degrees:<br>see the basis with one tap.",
             cikinti=(14, 2080, 1292, 380)),
        dict(ad="03-birth-chart", kaynak="03-dogum-haritasi", ust="BIRTH CHART",
             baslik="The <em>real</em> sky<br>of your birth",
             alt="Planets, aspects and degrees come from<br>astronomical calculation, not a template."),
        dict(ad="04-aspects", kaynak="06-acilar", ust="ASPECTS",
             baslik="Aspects, finally<br><em>clear</em>",
             alt="Each major aspect starts with a plain sentence;<br>the technical detail sits right below.",
             cikinti=(97, 417, 1126, 461)),
        dict(ad="05-personality", kaynak="05-kisilik", ust="PERSONALITY",
             baslik="Astrology in<br><em>plain words</em>",
             alt="Your element and modality balance:<br>what it means first, then the count.",
             # İngilizce ekranda üstteki kart iki satır uzun: Earth satırı
             # Türkçedekinden ~80 px aşağıda (ham karede kırpılarak ölçüldü).
             cikinti=(97, 1282, 1126, 190)),
        dict(ad="06-atlas", kaynak="04-atlas-dizin", ust="ATLAS",
             baslik="Three traditions,<br><em>one app</em>",
             alt="Western astrology, BaZi and I Ching together.<br>Deeper readings unlock with Rytho+."),
    ],
}

# Öne çıkan grafiğin alt satırı = Play kısa açıklaması, harfi harfine
# (docs/store-launch.md "Mağaza metinleri"). Yeni bir pazarlama cümlesi
# yazılmadı: mağazada zaten onaylı olan söz grafiğe taşındı.
ONE_CIKAN = {
    "tr": "Gerçek gökyüzü hesabıyla çalışan<br>kişisel astroloji rehberin.",
    "en": "Your personal astrology guide,<br>powered by real sky calculations.",
}
# Play'deki uygulama adı (iki dilde aynı, docs/store-launch.md). App
# Store'daki kayıtlı ad "Rytho"; öne çıkan grafik yalnız Play'de görünür.
PLAY_ADI = "Rytho AI"


def _data(yol, tur):
    with open(yol, "rb") as f:
        return "data:%s;base64,%s" % (tur, base64.b64encode(f.read()).decode("ascii"))


def _zemin_rengi(ham, y):
    """Ham karenin y satırının ortalama rengi — Play şeridi bununla boyanır.

    Şerit uydurma bir renkte olsaydı kırpma çizgisinde görünür bir kenar
    kalırdı; karenin KENDİ zemini alınınca ekran kesintisiz okunur.
    """
    cikti = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", ham, "-vf",
         "crop=%d:4:0:%d,scale=1:1:flags=area" % (HAM_G, y),
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        check=True, capture_output=True).stdout
    return "#%02X%02X%02X" % (cikti[0], cikti[1], cikti[2])


def _yildizlar(tohum, G, Y, ust_sinir, metin_kutusu=None, parilti_kutusu=None):
    # Tohumlu: aynı kare her üretimde aynı gökyüzünü alır (fark gürültüsü yok).
    # `metin_kutusu` (x0, y0, x1, y1) içine yıldız DÜŞMEZ: 2026-12-20 setinde
    # bir yıldız Atlas karesinde cümlenin noktasının dibine düştü ve kare
    # "açılır.." diye, yazım hatası gibi okunuyordu.
    r = random.Random(tohum)
    parca = []
    for _ in range(int(170 * G * Y / (1320 * 2868.0))):
        x, y = r.uniform(0, G), r.uniform(0, Y)
        rr = r.choice((1.2, 1.6, 2.0, 2.6, 3.2))
        op = r.uniform(0.18, 0.75)
        if metin_kutusu and (metin_kutusu[0] <= x <= metin_kutusu[2]
                             and metin_kutusu[1] <= y <= metin_kutusu[3]):
            continue
        parca.append('<circle cx="%.0f" cy="%.0f" r="%.1f" fill="#F4EFFA" '
                     'opacity="%.2f"/>' % (x, y, rr, op))
    # Altın pırıltılar YALNIZ kenar şeritlerinde: ilk üretimde başlığın
    # harflerinin üstüne düşüp okunurluğu bozdular.
    for i in range(7):
        x = r.uniform(40, 120) if i % 2 else r.uniform(G - 120, G - 40)
        y = r.uniform(80, max(120, ust_sinir - 60))
        s = r.uniform(10, 18)
        # Öne çıkan grafikte metin sağ kenara kadar uzanıyor; sağ şeritteki
        # pırıltı alt satırın son harfine biniyordu ("çalışan✦").
        if parilti_kutusu and (parilti_kutusu[0] <= x <= parilti_kutusu[2]
                               and parilti_kutusu[1] <= y <= parilti_kutusu[3]):
            continue
        parca.append('<path d="M%.0f %.0f l%.1f %.1f l%.1f %.1f l%.1f %.1f '
                     'l%.1f %.1f l%.1f %.1f l%.1f %.1f l%.1f %.1f Z" '
                     'fill="#FFD98A" opacity="0.8"/>' % (
                         x, y - s, s * .28, s * .72, s * .72, s * .28,
                         -s * .72, s * .28, -s * .28, s * .72, -s * .28, -s * .72,
                         -s * .72, -s * .28, s * .72, -s * .28))
    return "".join(parca)


def _cark(cx, cy, olcek=1.0):
    # Soluk burç çarkı — arka planın imzası; metnin altında kalır ve
    # karşıtlığı bozmayacak kadar soluktur (opaklık 0,09).
    r1, r2, r3 = 560 * olcek, 470 * olcek, 300 * olcek
    cizgi = []
    for i in range(12):
        a = math.radians(i * 30 + 15)
        cizgi.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f"/>' % (
            cx + r2 * math.cos(a), cy + r2 * math.sin(a),
            cx + r1 * math.cos(a), cy + r1 * math.sin(a)))
    return ('<g stroke="#B79CFF" stroke-width="2" fill="none" opacity="0.09">'
            '<circle cx="%.0f" cy="%.0f" r="%.0f"/><circle cx="%.0f" cy="%.0f" r="%.0f"/>'
            '<circle cx="%.0f" cy="%.0f" r="%.0f"/>%s</g>' % (
                cx, cy, r1, cx, cy, r2, cx, cy, r3, "".join(cizgi)))


_FONT_CSS = """@font-face{font-family:Sora;font-weight:700;src:url(%(sora_b)s)}
@font-face{font-family:Sora;font-weight:600;src:url(%(sora_sb)s)}
@font-face{font-family:Manrope;font-weight:500;src:url(%(man_m)s)}
@font-face{font-family:Manrope;font-weight:700;src:url(%(man_b)s)}"""

_ZEMIN_CSS = """background:
  radial-gradient(%(r1)s at 15%% 4%%, rgba(123,47,247,.42), transparent 70%%),
  radial-gradient(%(r2)s at 100%% 58%%, rgba(230,74,207,.22), transparent 70%%),
  radial-gradient(%(r3)s at 0%% 100%%, rgba(123,47,247,.25), transparent 70%%),
  linear-gradient(180deg,#1E1030 0%%,#14091E 45%%,#0B0710 100%%);"""


def _html(kare, ham_dizin, fontlar, logo, p):
    G, Y = p["G"], p["Y"]
    ham = os.path.join(ham_dizin, kare["kaynak"] + ".png")
    kaynak = _data(ham, "image/png")

    # Ekran = (şerit + kırpılmış ham kare), ham kare oranında ölçeklenir.
    ekran_ham_y = p["bant"] + HAM_Y - p["kirp"]
    ekran_y = Y - p["tel_ust"] - p["alt"] - 2 * BEZEL
    ekran_g = round(ekran_y * HAM_G / float(ekran_ham_y))
    olcek = ekran_g / float(HAM_G)
    tel_g = ekran_g + 2 * BEZEL
    tel_x = (G - tel_g) // 2
    ekran_yaricap = round(ekran_g * 0.125)
    k = ekran_y / float(_APPLE_EKRAN_Y)
    bant_px = round(p["bant"] * olcek)
    serit = _zemin_rengi(ham, p["kirp"]) if p["bant"] else "#000"

    if p["ada"] == "island":
        ada_g, ada_y, ada_ust = round(ekran_g * 0.286), round(ekran_g * 0.084), round(ekran_g * 0.025)
        ada = ('<div class="ada" style="width:%dpx;height:%dpx;top:%dpx;'
               'border-radius:%dpx"></div>' % (ada_g, ada_y, ada_ust, ada_y))
    else:
        cap = round(ekran_g * 0.034)
        ada = ('<div class="ada" style="width:%dpx;height:%dpx;top:%dpx;'
               'border-radius:50%%;box-shadow:inset 0 0 0 2px #1d1924"></div>' % (
                   cap, cap, max(4, (bant_px - cap) // 2)))

    if kare.get("marka"):
        ust_blok = '<div class="marka"><img src="%s"><span>Rytho</span></div>' % logo
    else:
        ust_blok = '<div class="ust">%s</div>' % kare["ust"]

    cikinti = ""
    if kare.get("cikinti"):
        x, y, g, h = kare["cikinti"]
        # Telefon ekranının ~1,4 katı: daha azı "seçili satır" gibi okunur
        # (ilk üretimde 1,2 katı öyle göründü). Tuvalin kenarından 40 px
        # içeride kalır.
        s = min(olcek * 1.4, (G - 80.0) / g)
        merkez_y = p["tel_ust"] + BEZEL + (p["bant"] + y - p["kirp"] + h / 2.0) * olcek
        cikinti = ('<div class="cikinti" style="width:%.0fpx;height:%.0fpx;left:%.0fpx;'
                   'top:%.0fpx;background-image:url(%s);background-size:%.1fpx auto;'
                   'background-position:-%.1fpx -%.1fpx"></div>' % (
                       g * s, h * s, (G - g * s) / 2.0, merkez_y - h * s / 2.0,
                       kaynak, HAM_G * s, x * s, y * s))

    d = dict(fontlar)
    d.update(
        G=G, Y=Y, B=BEZEL, tel_x=tel_x, tel_ust=p["tel_ust"], tel_g=tel_g,
        tel_y=ekran_y + 2 * BEZEL, dis_r=ekran_yaricap + BEZEL, ic_r=ekran_yaricap,
        ekran_g=ekran_g, ekran_y=ekran_y, metin_ust=p["metin_ust"],
        bant=bant_px, serit=serit,
        img_y=round(HAM_Y * olcek), img_kay=round(p["kirp"] * olcek),
        tus_sol=tel_x - 5, tus_sag=tel_x + tel_g - 2,
        t1=p["tel_ust"] + round(300 * k), t2=p["tel_ust"] + round(430 * k),
        t3=p["tel_ust"] + round(590 * k),
        h1=round(70 * k), h2=round(130 * k), h3=round(190 * k),
        cark=_cark(G - 170, 330),
        yildiz=_yildizlar(kare["ad"], G, Y, p["tel_ust"],
                          (60, p["metin_ust"] - 30, G - 60, p["tel_ust"] - 20)),
        ust_blok=ust_blok, baslik=kare["baslik"], alt=kare["alt"], kaynak=kaynak,
        cikinti=cikinti, ada=ada, metin_sinir=G - 180,
        zemin=_ZEMIN_CSS % dict(r1="1100px 900px", r2="900px 1100px", r3="1000px 800px"))
    d["font_css"] = _FONT_CSS % d

    return """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
%(font_css)s
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(G)dpx;height:%(Y)dpx;overflow:hidden}
body{position:relative;%(zemin)s}
svg.gok{position:absolute;inset:0}
.metin{position:absolute;left:90px;right:90px;top:%(metin_ust)dpx;text-align:center}
.ust{font:700 34px Manrope;letter-spacing:.22em;color:#FFC24B;margin-bottom:34px}
.marka{display:flex;align-items:center;justify-content:center;gap:22px;margin-bottom:30px}
.marka img{width:64px;height:64px}
.marka span{font:600 50px Sora;color:#F4EFFA;letter-spacing:.01em}
h1{font:700 104px/1.1 Sora;color:#F4EFFA;letter-spacing:-.015em;white-space:nowrap}
h1 em{font-style:normal;background:linear-gradient(95deg,#FFD98A 0%%,#FFC24B 45%%,#FF9FD6 100%%);
 -webkit-background-clip:text;background-clip:text;color:transparent}
p{font:500 44px/1.42 Manrope;color:rgba(244,239,250,.74);margin-top:34px;white-space:nowrap}
.hale{position:absolute;left:%(tel_x)dpx;top:%(tel_ust)dpx;width:%(tel_g)dpx;height:%(tel_y)dpx;
 border-radius:%(dis_r)dpx;box-shadow:0 0 220px 40px rgba(176,46,255,.30)}
.tel{position:absolute;left:%(tel_x)dpx;top:%(tel_ust)dpx;width:%(tel_g)dpx;height:%(tel_y)dpx;
 border-radius:%(dis_r)dpx;padding:%(B)dpx;
 background:linear-gradient(150deg,#5A5068 0%%,#26202F 22%%,#17121D 55%%,#3A3246 100%%);
 box-shadow:0 70px 140px rgba(0,0,0,.65), inset 0 0 0 2px rgba(255,255,255,.16),
  inset 0 0 0 9px #07050A}
.ekran{position:relative;width:%(ekran_g)dpx;height:%(ekran_y)dpx;border-radius:%(ic_r)dpx;overflow:hidden;background:%(serit)s}
.goruntu{position:absolute;left:0;top:%(bant)dpx;width:%(ekran_g)dpx;height:%(ekran_y)dpx;overflow:hidden}
.goruntu img{display:block;width:%(ekran_g)dpx;height:%(img_y)dpx;margin-top:-%(img_kay)dpx}
.ada{position:absolute;left:50%%;transform:translateX(-50%%);background:#000}
.tus{position:absolute;width:7px;border-radius:4px;background:linear-gradient(90deg,#2a2431,#4d4459)}
.cikinti{position:absolute;border-radius:40px;background-repeat:no-repeat;
 border:2px solid rgba(183,156,255,.55);
 box-shadow:0 50px 110px rgba(0,0,0,.6),0 0 80px rgba(176,46,255,.40)}
</style></head><body>
<svg class="gok" width="%(G)d" height="%(Y)d" viewBox="0 0 %(G)d %(Y)d">%(cark)s%(yildiz)s</svg>
<div class="metin">%(ust_blok)s<h1>%(baslik)s</h1><p>%(alt)s</p></div>
<div class="hale"></div>
<div class="tus" style="left:%(tus_sol)dpx;top:%(t1)dpx;height:%(h1)dpx"></div>
<div class="tus" style="left:%(tus_sol)dpx;top:%(t2)dpx;height:%(h2)dpx"></div>
<div class="tus" style="left:%(tus_sol)dpx;top:%(t3)dpx;height:%(h2)dpx"></div>
<div class="tus" style="left:%(tus_sag)dpx;top:%(t2)dpx;height:%(h3)dpx"></div>
<div class="tel"><div class="ekran"><div class="goruntu"><img src="%(kaynak)s"></div>%(ada)s</div></div>
%(cikinti)s
<script>
// Taşma bekçisi: başlık ya da alt satır kutuyu aşarsa punto küçülür —
// sessizce kesilmiş bir başlık mağazada ilk görülen kusur olurdu.
document.fonts.ready.then(function(){
  [['h1',104,60],['p',44,30]].forEach(function(t){
    var e=document.querySelector(t[0]); var s=t[1];
    while(e.scrollWidth>e.clientWidth+1 && s>t[2]){s-=2;e.style.fontSize=s+'px';}
  });
});
</script>
</body></html>""" % d


def _one_cikan_html(dil, fontlar, logo):
    G, Y = 1024, 500
    d = dict(fontlar)
    d.update(G=G, Y=Y, ad=PLAY_ADI, alt=ONE_CIKAN[dil], logo=logo,
             cark=_cark(250, 250, 0.52),
             yildiz=_yildizlar("one-cikan-" + dil, G, Y, 470, (400, 90, G - 20, 410),
                                (400, 0, G, Y)),
             zemin=_ZEMIN_CSS % dict(r1="700px 520px", r2="560px 600px", r3="640px 420px"))
    d["font_css"] = _FONT_CSS % d
    return """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
%(font_css)s
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(G)dpx;height:%(Y)dpx;overflow:hidden}
body{position:relative;%(zemin)s}
svg.gok{position:absolute;inset:0}
.isaret{position:absolute;left:150px;top:150px;width:200px;height:200px;
 filter:drop-shadow(0 0 40px rgba(176,46,255,.55))}
.metin{position:absolute;left:420px;right:40px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center}
h1{font:700 96px/1.05 Sora;color:#F4EFFA;letter-spacing:-.015em;white-space:nowrap}
.cizgi{display:flex;align-items:center;gap:12px;margin:26px 0 24px}
.cizgi i{display:block;width:56px;height:3px;border-radius:2px;background:linear-gradient(90deg,#FFD98A,#FFC24B)}
.cizgi b{display:block;width:16px;height:16px;background:#FFC24B;
 clip-path:polygon(50%% 0,62%% 38%%,100%% 50%%,62%% 62%%,50%% 100%%,38%% 62%%,0 50%%,38%% 38%%)}
p{font:500 30px/1.42 Manrope;color:rgba(244,239,250,.78);white-space:nowrap}
</style></head><body>
<svg class="gok" width="%(G)d" height="%(Y)d" viewBox="0 0 %(G)d %(Y)d">%(cark)s%(yildiz)s</svg>
<img class="isaret" src="%(logo)s">
<div class="metin"><h1>%(ad)s</h1><div class="cizgi"><i></i><b></b></div><p>%(alt)s</p></div>
<script>
document.fonts.ready.then(function(){
  var e=document.querySelector('p'); var s=30;
  while(e.scrollWidth>e.clientWidth+1 && s>22){s-=1;e.style.fontSize=s+'px';}
});
</script>
</body></html>""" % d


def _bas(html_yolu, png_yolu, G, Y):
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=%d,%d" % (G, Y),
                    "--virtual-time-budget=6000", "--screenshot=" + png_yolu,
                    "file://" + html_yolu],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _alfasiz(girdi, cikti, boy=None):
    vf = ["-vf", "scale=%d:%d:flags=lanczos" % boy] if boy else []
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", girdi] + vf +
                   ["-pix_fmt", "rgb24", cikti], check=True)


def _kumlanmayi_yumusat(yol):
    """Öne çıkan grafiğin DÜZ alanlarındaki gradyan kumlanmasını yumuşatır.

    Chrome (Skia) CSS gradyanlarına ±1-3 düzeylik titreşim (dither) ekliyor;
    gözle görünmüyor ama PNG onu sıkıştıramıyor: grafik 340 KB çıktı ve
    sitenin paylaşım kartı bu grafiğin BİREBİR kopyası olduğu için sitenin
    tek görsel tavanını (300 KB, `test_web_paylasim_gorseli`) aştı. Yalnız
    kenarsız bölge bulanıklaştırılır: maske görüntü ile bulanığı arasındaki
    farkın 10 düzeyi aştığı her pikseli (yazı, işaret, çark çizgisi,
    yıldız) 5 px genişletilmiş olarak KORUR. Sonuç 213 KB, gözle aynı
    (ölçüldü 2026-12-21). Bu bir tasarım görseli; piksel kuralı uygulama
    YAKALAMALARI içindir, ekran karelerine bu adım uygulanmaz.
    """
    from PIL import Image, ImageChops, ImageFilter
    asil = Image.open(yol).convert("RGB")
    bulanik = asil.filter(ImageFilter.GaussianBlur(2))
    r, g, b = ImageChops.difference(asil, bulanik).split()
    fark = ImageChops.lighter(ImageChops.lighter(r, g), b)
    maske = fark.point(lambda v: 255 if v > 10 else 0).filter(ImageFilter.MaxFilter(5))
    Image.composite(asil, bulanik, maske).save(yol, "PNG", optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dil", choices=("tr", "en"), default="tr")
    ap.add_argument("--ham", default=None)
    a = ap.parse_args()
    ham_dizin = a.ham or os.path.join(
        KOK, "store", "app-store", "raw", "2026-12-21" + ("" if a.dil == "tr" else "-en"))

    fontlar = {anahtar: _data(os.path.join(FONT_DIZINI, ad + ".ttf"), "font/ttf")
               for anahtar, ad in (("sora_b", "Sora-Bold"), ("sora_sb", "Sora-SemiBold"),
                                   ("man_m", "Manrope-Medium"), ("man_b", "Manrope-Bold"))}
    logo = _data(LOGO, "image/svg+xml")
    # App Store listesi yalnız Türkiye ve Türkçe (2026-11-09); İngilizce set
    # yalnız Play'in İngilizce listesi için.
    profiller = ("apple", "play") if a.dil == "tr" else ("play",)

    gecici = tempfile.mkdtemp(prefix="rytho-magaza-")
    try:
        for kare in KARELER[a.dil]:
            if not os.path.exists(os.path.join(ham_dizin, kare["kaynak"] + ".png")):
                sys.exit("ham kare yok: " + os.path.join(ham_dizin, kare["kaynak"] + ".png"))
        for ad in profiller:
            p = PROFILLER[ad]
            for kare in KARELER[a.dil]:
                html = os.path.join(gecici, "%s-%s.html" % (ad, kare["ad"]))
                with open(html, "w", encoding="utf-8") as f:
                    f.write(_html(kare, ham_dizin, fontlar, logo, p))
                png = os.path.join(gecici, "%s-%s.png" % (ad, kare["ad"]))
                _bas(html, png, p["G"], p["Y"])
                for parcalar, boy in p["ciktilar"]:
                    hedef = os.path.join(KOK, "store", *[x.format(dil=a.dil) for x in parcalar])
                    os.makedirs(hedef, exist_ok=True)
                    _alfasiz(png, os.path.join(hedef, kare["ad"] + ".png"), boy)
                print("✓", ad, kare["ad"])

        html = os.path.join(gecici, "one-cikan.html")
        with open(html, "w", encoding="utf-8") as f:
            f.write(_one_cikan_html(a.dil, fontlar, logo))
        png = os.path.join(gecici, "one-cikan.png")
        _bas(html, png, 1024, 500)
        grafik = os.path.join(KOK, "store", "play", "feature-graphic-%s.png" % a.dil)
        _alfasiz(png, grafik)
        _kumlanmayi_yumusat(grafik)
        shutil.copyfile(grafik, os.path.join(KOK, "web", "assets", "paylasim",
                                             "onizleme-%s.png" % a.dil))
        print("✓ öne çıkan grafik + site paylaşım kartı", a.dil)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


if __name__ == "__main__":
    main()
