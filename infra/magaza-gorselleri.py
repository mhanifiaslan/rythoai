#!/usr/bin/env python3
"""Mağaza görselleri — iki mağaza, TEK tasarım, aynı simülatör yakalamaları.

Kullanım (depo kökünden; Pillow yalnız öne çıkan grafik için gerekir ve
backend venv'inde var):
    backend/.venv/bin/python infra/magaza-gorselleri.py --dil tr   # App Store + Play TR + öne çıkan TR
    backend/.venv/bin/python infra/magaza-gorselleri.py --dil en   # Play EN + öne çıkan EN

Girdi: iPhone 17 Pro Max simülatöründen `xcrun simctl io <udid> screenshot`
ile alınmış 1320x2868 ham kareler (varsayılan
`store/app-store/raw/2026-12-21-59` ve `…-59-en`, 1.20.0 (59) tasarımı,
git dışı). Çıktılar:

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

## Tasarım ve dil (sahip, 2026-12-21)

İlk set mor gece zemini, altın→pembe degrade vurgu kelimesi, kenarlarda
altın pırıltılar, telefonun arkasında mor hale ve harf aralıklı büyük
harfli üst başlıklarla basılmıştı. Sahip: "metinlerin renkleri klasik
lacivert ve turuncu, buram buram ben AI'yim diyor"; cümleler de "AI
kokuyor, akademik". Bu set o kalıbın hiçbir parçasını taşımaz:

- Zemin tek renk ailesinde, açık ve sıcak (`TEMA`); yıldız, pırıltı, hale yok.
- Başlık serif (PT Serif, OFL; macOS'ta kurulu). Vurgu RENKLE değil
  italikle yapılır — degrade yazı bu kalıbın en tanınır işaretiydi.
- Üst başlık (DAYANAK, AÇILAR…) yok: ekranın kendisi ne olduğunu söylüyor.
- Cümleler konuşur gibi ve kısa. Yasak kalıplar: "şablonla değil, … ile"
  gibi karşıtlık cümlesi, "artık … anlaşılır" gibi önceki hâli kötüleyen
  söz, uzun çizgiyle eklenen ara söz. İki mağaza aynı kareyi, aynı
  cümleyi kullanır.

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
# Dil kuralları yukarıda ("Tasarım ve dil"). `vurgu`: başlıkta italik
# yazılan kısım `<em>` ile işaretlenir.
# `cikinti`: ham karede (x, y, g, y) — büyütülüp telefonun üstüne taşınır.
# Koordinatlar 2026-12-21 yakalamalarında ölçüldü (kırpılıp gözle bakıldı);
# 59 yakalamalarında üç ekranın yerleşimi değişmedi, aynı bölgeler tutuyor.
KARELER = {
    "tr": [
        dict(ad="01-gokyuzu", kaynak="01-gokyuzu", marka=True,
             baslik="Bugün senin<br>için <em>ne var?</em>",
             alt="Rytho her gün doğum haritana ve gökyüzüne<br>bakıp sana özel birkaç cümle yazar."),
        dict(ad="02-dayanak", kaynak="02-dayanak",
             baslik="Merak edersen,<br><em>nedenini de gör</em>",
             alt="Her yorumun hangi gezegene, hangi açıya<br>dayandığını tek dokunuşla görebilirsin.",
             cikinti=(14, 2080, 1292, 380)),
        # "Gerçek konumlarından": çark Swiss Ephemeris ile hesaplanıyor
        # (backend/services/astro_service.py); ölçülen bir söz.
        dict(ad="03-dogum-haritasi", kaynak="03-dogum-haritasi",
             baslik="Doğduğun anın<br><em>gök haritası</em>",
             alt="Haritan, gezegenlerin o anki gerçek<br>konumlarından hesaplanır."),
        # Sohbet karesi: soruyu sahip 2026-12-20'de simülatörde kendisi yazdı
        # (ücretsiz günlük haktan düştü). 2026-12-21 yakalamaları (58 ve 59
        # tasarımı) aynı konuşmayı geçmişten AÇTI — yeni mesaj gönderilmedi,
        # kredi 8'de. "Haritanı
        # bildiği için" iddiasının dayanağı
        # `prompt_composer.compose_chat_message` (hafıza + harita + gökyüzü).
        dict(ad="04-sohbet", kaynak="07-sohbet",
             baslik="Aklındakini<br><em>Rytho'ya sor</em>",
             alt="Doğum haritanı bildiği için<br>sorularına sana göre cevap verir."),
        dict(ad="05-acilar", kaynak="06-acilar",
             baslik="Haritandaki açılar<br><em>sana ne anlatıyor?</em>",
             alt="Her açı önce sade bir cümleyle yazılır,<br>derecesi de hemen altında.",
             cikinti=(97, 417, 1126, 461)),
        dict(ad="06-kisilik", kaynak="05-kisilik",
             baslik="Sende hangi element<br><em>ağır basıyor?</em>",
             alt="Ateş, toprak, hava ve su haritanda<br>nasıl dağılmış, bir bakışta gör.",
             cikinti=(97, 1200, 1126, 210)),
        # Başlık kökeni söyler. "Batı astrolojisi, BaZi ve I Ching" virgülle
        # açıklama gibi okunup BaZi'yi Batı'nın bir türü sandırdı; "Batı da
        # var, Doğu da" bir şey söylemiyordu (sahip, 2026-12-21). BaZi ve
        # I Ching ikisi de Çin geleneği.
        dict(ad="07-atlas", kaynak="04-atlas-dizin",
             baslik="Batı astrolojisi<br><em>ve Çin'in iki geleneği</em>",
             alt="Doğum haritanın yanında BaZi ve I Ching de var.<br>Derin okumalar Rytho+ ile açılır."),
    ],
    # İngilizce set: arayüz uygulamanın kendi İngilizcesiyle yakalandı.
    # Sohbet karesi YOK: demo hesabın tek konuşması Türkçe; İngilizce bir
    # konuşma kurmak hesaba yeni mesaj yazdırmak demek (sahibin işi).
    # Türkçenin çevirisi değil, aynı kurallarla yazıldı.
    "en": [
        dict(ad="01-sky", kaynak="01-gokyuzu", marka=True,
             baslik="What's in the sky<br><em>for you today?</em>",
             alt="Every day, Rytho reads your birth chart and<br>the sky, then writes a few lines just for you."),
        dict(ad="02-basis", kaynak="02-dayanak",
             baslik="Curious why?<br><em>Just tap.</em>",
             alt="See which planet and which aspect<br>each reading is based on.",
             cikinti=(14, 2080, 1292, 380)),
        dict(ad="03-birth-chart", kaynak="03-dogum-haritasi",
             baslik="A map of the sky<br><em>the moment you were born</em>",
             alt="Your chart is calculated from where<br>the planets really were at that moment."),
        dict(ad="04-aspects", kaynak="06-acilar",
             baslik="What are your aspects<br><em>telling you?</em>",
             alt="Each aspect starts with a plain sentence,<br>with the exact degree right below.",
             cikinti=(97, 417, 1126, 461)),
        dict(ad="05-personality", kaynak="05-kisilik",
             baslik="Which element<br><em>leads in you?</em>",
             alt="See how fire, earth, air and water<br>are spread across your chart.",
             # İngilizce ekranda üstteki kart iki satır uzun: Earth satırı
             # Türkçedekinden ~80 px aşağıda (ham karede kırpılarak ölçüldü).
             cikinti=(97, 1282, 1126, 190)),
        dict(ad="06-atlas", kaynak="04-atlas-dizin",
             baslik="Western astrology<br><em>and two Chinese traditions</em>",
             alt="BaZi and I Ching sit right next to your birth chart.<br>Deeper readings unlock with Rytho+."),
    ],
}

# Öne çıkan grafiğin alt satırı = Play kısa açıklaması, harfi harfine
# (docs/store-launch.md "Mağaza metinleri"). İkisi birlikte değişir.
ONE_CIKAN = {
    "tr": "Doğum haritanı bilen, gökyüzünü<br>her gün izleyen kişisel astroloğun.",
    "en": "A personal astrologer who knows your<br>chart and follows the sky every day.",
}

# Açık, sıcak kâğıt zemin (sahip, 2026-12-21). Koyu mürdüm zemin de
# basılıp yan yana kondu; uygulamanın koyu ekranı onun üstünde zemine
# karışıyordu, açık zeminde öne çıkıyor. Seçilmeyen tema silindi.
# Anahtarlar `renk_` önekli: kare sözlüğünün `baslik`/`alt` METİN alanlarıyla
# aynı şablon sözlüğüne giriyorlar; önceki adlar çakıştı ve CSS'e renk
# yerine cümle yazıldı (2026-12-21, sohbet karesinde kesme işareti stili
# tümden bozunca görüldü).
TEMA = dict(
    zemin="radial-gradient(1200px 900px at 88% 6%, #E9DDEB 0%, transparent 70%),"
          " linear-gradient(180deg,#F6F0E8 0%,#EEE4D9 100%)",
    renk_baslik="#2B1730", renk_alt="#5F4D62", renk_cark="#5B3E66",
    tel_golge="0 50px 100px rgba(58,34,64,.30)", cikinti_kenar="rgba(43,23,48,.14)")
PLAY_ADI = "Rytho AI"


def _logo(renk):
    """İşaret SVG'si temanın başlık rengine boyanmış hâliyle (data URI).

    Kaynak beyaz çizilmiş (`fill:#fff`); açık zeminde kaybolurdu. CSS
    maskesiyle boyamak denendi, Chrome başsız kipte boyutsuz SVG maskesini
    hiç çizmedi (2026-12-21) — renk kaynağın içinde değiştiriliyor.
    """
    with open(LOGO, encoding="utf-8") as f:
        svg = f.read()
    assert "fill:#fff" in svg, "işaretin rengi değişmiş; _logo güncellenmeli"
    svg = svg.replace("fill:#fff", "fill:" + renk)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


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


def _cark(cx, cy, renk, olcek=1.0):
    # Soluk burç çarkı — arka planın tek süsü; metnin altında kalır ve
    # karşıtlığı bozmayacak kadar soluktur (opaklık 0,08).
    r1, r2, r3 = 560 * olcek, 470 * olcek, 300 * olcek
    cizgi = []
    for i in range(12):
        a = math.radians(i * 30 + 15)
        cizgi.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f"/>' % (
            cx + r2 * math.cos(a), cy + r2 * math.sin(a),
            cx + r1 * math.cos(a), cy + r1 * math.sin(a)))
    return ('<g stroke="%s" stroke-width="2" fill="none" opacity="0.08">'
            '<circle cx="%.0f" cy="%.0f" r="%.0f"/><circle cx="%.0f" cy="%.0f" r="%.0f"/>'
            '<circle cx="%.0f" cy="%.0f" r="%.0f"/>%s</g>' % (
                renk, cx, cy, r1, cx, cy, r2, cx, cy, r3, "".join(cizgi)))


# Başlık fontu PT Serif yerel olarak çağrılır (macOS'ta kurulu, OFL); veri
# URI'si gerekmez — köken kuralı yalnız @font-face dosya yüklemesine takılır.
# Font yoksa Chrome SESSİZCE başka bir serife düşer ve taşma bekçisi bunu
# görmez (genişlik yine sığabilir); o yüzden `main` dosyayı en başta arar.
PT_SERIF = "/System/Library/Fonts/Supplemental/PTSerif.ttc"
_FONT_CSS = """@font-face{font-family:Sora;font-weight:700;src:url(%(sora_b)s)}
@font-face{font-family:Sora;font-weight:600;src:url(%(sora_sb)s)}
@font-face{font-family:Manrope;font-weight:500;src:url(%(man_m)s)}
@font-face{font-family:Manrope;font-weight:700;src:url(%(man_b)s)}"""

def _html(kare, ham_dizin, fontlar, logo, p, t):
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

    ust_blok = ('<div class="marka"><img src="%s"><span>Rytho</span></div>' % logo
                ) if kare.get("marka") else ""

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
    d.update(t)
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
        cark=_cark(G - 170, 330, t["renk_cark"]),
        ust_blok=ust_blok, baslik=kare["baslik"], alt=kare["alt"], kaynak=kaynak,
        cikinti=cikinti, ada=ada)
    d["font_css"] = _FONT_CSS % d

    return """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
%(font_css)s
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(G)dpx;height:%(Y)dpx;overflow:hidden}
body{position:relative;background:%(zemin)s}
svg.gok{position:absolute;inset:0}
.metin{position:absolute;left:90px;right:90px;top:%(metin_ust)dpx;text-align:center}
.marka{display:flex;align-items:center;justify-content:center;gap:20px;margin-bottom:34px}
.marka img{display:block;width:62px;height:62px}
.marka span{font:600 46px Sora;color:%(renk_baslik)s}
h1{font:700 108px/1.1 'PT Serif';color:%(renk_baslik)s;letter-spacing:-.01em;white-space:nowrap}
h1 em{font-style:italic;font-weight:400}
p{font:500 42px/1.45 Manrope;color:%(renk_alt)s;margin-top:36px;white-space:nowrap}
.tel{position:absolute;left:%(tel_x)dpx;top:%(tel_ust)dpx;width:%(tel_g)dpx;height:%(tel_y)dpx;
 border-radius:%(dis_r)dpx;padding:%(B)dpx;
 background:linear-gradient(150deg,#4A424F 0%%,#221D27 22%%,#16121A 55%%,#332C38 100%%);
 box-shadow:%(tel_golge)s, inset 0 0 0 2px rgba(255,255,255,.14),
  inset 0 0 0 9px #07050A}
.ekran{position:relative;width:%(ekran_g)dpx;height:%(ekran_y)dpx;border-radius:%(ic_r)dpx;overflow:hidden;background:%(serit)s}
.goruntu{position:absolute;left:0;top:%(bant)dpx;width:%(ekran_g)dpx;height:%(ekran_y)dpx;overflow:hidden}
.goruntu img{display:block;width:%(ekran_g)dpx;height:%(img_y)dpx;margin-top:-%(img_kay)dpx}
.ada{position:absolute;left:50%%;transform:translateX(-50%%);background:#000}
.tus{position:absolute;width:7px;border-radius:4px;background:linear-gradient(90deg,#2a2431,#4d4459)}
.cikinti{position:absolute;border-radius:40px;background-repeat:no-repeat;
 border:2px solid %(cikinti_kenar)s;box-shadow:0 40px 90px rgba(0,0,0,.45)}
</style></head><body>
<svg class="gok" width="%(G)d" height="%(Y)d" viewBox="0 0 %(G)d %(Y)d">%(cark)s</svg>
<div class="metin">%(ust_blok)s<h1>%(baslik)s</h1><p>%(alt)s</p></div>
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
  [['h1',108,60],['p',42,30]].forEach(function(t){
    var e=document.querySelector(t[0]); var s=t[1];
    while(e.scrollWidth>e.clientWidth+1 && s>t[2]){s-=2;e.style.fontSize=s+'px';}
  });
});
</script>
</body></html>""" % d


def _one_cikan_html(dil, fontlar, logo, t):
    G, Y = 1024, 500
    d = dict(fontlar)
    d.update(t)
    d.update(G=G, Y=Y, ad=PLAY_ADI, alt=ONE_CIKAN[dil], logo=logo,
             cark=_cark(250, 250, t["renk_cark"], 0.52))
    d["font_css"] = _FONT_CSS % d
    return """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
%(font_css)s
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(G)dpx;height:%(Y)dpx;overflow:hidden}
body{position:relative;background:%(zemin)s}
svg.gok{position:absolute;inset:0}
.isaret{position:absolute;left:160px;top:160px;width:180px;height:180px}
.metin{position:absolute;left:420px;right:40px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center}
h1{font:700 92px/1.05 'PT Serif';color:%(renk_baslik)s;letter-spacing:-.01em;white-space:nowrap}
.cizgi{width:64px;height:3px;border-radius:2px;background:%(renk_baslik)s;opacity:.35;margin:26px 0 24px}
p{font:500 30px/1.42 Manrope;color:%(renk_alt)s;white-space:nowrap}
</style></head><body>
<svg class="gok" width="%(G)d" height="%(Y)d" viewBox="0 0 %(G)d %(Y)d">%(cark)s</svg>
<img class="isaret" src="%(logo)s">
<div class="metin"><h1>%(ad)s</h1><div class="cizgi"></div><p>%(alt)s</p></div>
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
    # Önizleme: yalnız Play karesi + öne çıkan grafik verilen dizine yazılır;
    # store/ ve web/ dokunulmaz (sahip seçmeden mağaza dosyası değişmesin).
    ap.add_argument("--onizleme", default=None)
    ap.add_argument("--kareler", default=None, help="virgüllü ad listesi")
    a = ap.parse_args()
    if not os.path.exists(PT_SERIF):
        sys.exit("PT Serif yok: " + PT_SERIF + " (başlıklar başka fonta düşerdi)")
    t = TEMA
    logo = _logo(t["renk_baslik"])
    ham_dizin = a.ham or os.path.join(
        KOK, "store", "app-store", "raw", "2026-12-21-59" + ("" if a.dil == "tr" else "-en"))

    fontlar = {anahtar: _data(os.path.join(FONT_DIZINI, ad + ".ttf"), "font/ttf")
               for anahtar, ad in (("sora_b", "Sora-Bold"), ("sora_sb", "Sora-SemiBold"),
                                   ("man_m", "Manrope-Medium"), ("man_b", "Manrope-Bold"))}
    # App Store listesi yalnız Türkiye ve Türkçe (2026-11-09); İngilizce set
    # yalnız Play'in İngilizce listesi için.
    profiller = ("apple", "play") if a.dil == "tr" else ("play",)
    kareler = KARELER[a.dil]
    if a.kareler:
        kareler = [k for k in kareler if k["ad"] in a.kareler.split(",")]
    if a.onizleme:
        profiller = ("play",)
        os.makedirs(a.onizleme, exist_ok=True)

    gecici = tempfile.mkdtemp(prefix="rytho-magaza-")
    try:
        for kare in kareler:
            if not os.path.exists(os.path.join(ham_dizin, kare["kaynak"] + ".png")):
                sys.exit("ham kare yok: " + os.path.join(ham_dizin, kare["kaynak"] + ".png"))
        for ad in profiller:
            p = PROFILLER[ad]
            for kare in kareler:
                html = os.path.join(gecici, "%s-%s.html" % (ad, kare["ad"]))
                with open(html, "w", encoding="utf-8") as f:
                    f.write(_html(kare, ham_dizin, fontlar, logo, p, t))
                png = os.path.join(gecici, "%s-%s.png" % (ad, kare["ad"]))
                _bas(html, png, p["G"], p["Y"])
                for parcalar, boy in p["ciktilar"]:
                    if a.onizleme:
                        _alfasiz(png, os.path.join(a.onizleme, kare["ad"] + ".png"), boy)
                        continue
                    hedef = os.path.join(KOK, "store", *[x.format(dil=a.dil) for x in parcalar])
                    os.makedirs(hedef, exist_ok=True)
                    _alfasiz(png, os.path.join(hedef, kare["ad"] + ".png"), boy)
                print("✓", ad, kare["ad"])

        html = os.path.join(gecici, "one-cikan.html")
        with open(html, "w", encoding="utf-8") as f:
            f.write(_one_cikan_html(a.dil, fontlar, logo, t))
        png = os.path.join(gecici, "one-cikan.png")
        _bas(html, png, 1024, 500)
        if a.onizleme:
            _alfasiz(png, os.path.join(a.onizleme, "one-cikan-%s.png" % a.dil))
            return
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
