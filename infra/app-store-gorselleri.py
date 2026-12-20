#!/usr/bin/env python3
"""App Store ekran görselleri — simülatör yakalamasını çerçeveye oturtur.

Kullanım (depo kökünden):
    python3 infra/app-store-gorselleri.py [--ham <dizin>] [--cikti <dizin>]

Girdi: iPhone 17 Pro Max simülatöründen `xcrun simctl io <udid> screenshot`
ile alınmış 1320x2868 ham kareler (varsayılan `store/app-store/raw/2026-12-20`,
git dışı). Çıktı: `store/app-store/ekran/6.9/` (1320x2868) ve
`store/app-store/ekran/6.3/` (1206x2622) — alfa kanalsız PNG.

## Neden iki boy

App Store Connect'in ekran görüntüsü sayfası (okundu 2026-12-20) yalnız
iPhone uygulaması için ZORUNLU grubu "Dynamic Island (medium)" diye yazıyor
(1179x2556 / 1206x2622); 1320x2868 "large" grubunda ve isteğe bağlı. Sayfa,
büyük kümenin orta grubun yerine geçtiğini AÇIKÇA söylemiyor — o yüzden iki
boy da üretilir. İki oranın farkı %0,07 (1320/2868 ↔ 1206/2622), yani
küçültme gözle görülür bir bozulma yapmaz.

## Neden HTML + Chrome

Makinede Pillow yok; Chrome başsız kipte HTML'i piksel piksel basıyor ve
uygulamanın KENDİ fontlarını (pakette gelen Sora/Manrope) kullanabiliyor.
Fontlar ve kareler data: URI olarak gömülür: file:// sayfasından @font-face
yüklemek Chrome'da köken kuralına takılır ve sessizce sistem fontuna düşer.
Chrome PNG'si alfa taşıyabilir ve Apple alfa kanallı görseli reddeder;
ffmpeg `rgb24` ile kanal atılır.

## Piksel kuralı (docs/store-launch.md)

Arayüz pikseli ELLE DÜZENLENMEZ. Ham kare telefon çerçevesine yalnız
ÖLÇEKLENEREK girer; başlık ve alt metin karenin DIŞINA, arka plana yazılır.
"Çıkıntı" (büyütülmüş bölge) aynı karenin değiştirilmemiş bir parçasıdır —
yeni bir şey çizmez, var olanı yakınlaştırır. Dynamic Island hapı cihaz
çerçevesinin parçasıdır: simctl yakalaması onu çizmez, gerçek telefonda
ekranın üstünde durur.
"""
import argparse
import base64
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

GEN, YUK = 1320, 2868          # 6,9" tuval = ham kare boyu
ORTA = (1206, 2622)            # 6,3" zorunlu grup

# Telefon yerleşimi — her karede AYNI: dizi yan yana bakılınca telefonlar
# aynı hizada durur, yalnız metin ve içerik değişir.
TEL_UST = 760
BEZEL = 26
TEL_ALT_BOSLUK = 150
EKRAN_Y = YUK - TEL_UST - TEL_ALT_BOSLUK - 2 * BEZEL
EKRAN_G = round(EKRAN_Y * GEN / YUK)
OLCEK = EKRAN_G / GEN          # ham kare → telefon ekranı

# Metin Türkçe, mağaza kuralları docs/store-launch.md §4: sağlık iddiası yok,
# kesin kehanet yok; Plus'a bağlı içerik gösteren kare bunu SÖYLER (Apple
# 2.3.2: ek satın alma isteyen öğe görselde belli olmalı).
# `cikinti`: ham karede (x, y, g, y) — büyütülüp telefonun üstüne taşınır.
KARELER = [
    dict(ad="01-gokyuzu", kaynak="01-gokyuzu", marka=True,
         baslik="Gökyüzü bugün<br><em>sana</em> ne diyor?",
         alt="Doğum haritan ve bugünün gökyüzü<br>her gün kişisel bir içgörüde buluşur."),
    dict(ad="02-dayanak", kaynak="02-dayanak", ust="DAYANAK",
         baslik="Bu cümle<br>nereden <em>geliyor</em>?",
         alt="Hangi gezegen, hangi açı, kaç derece:<br>dayanağı tek dokunuşla gör.",
         cikinti=(14, 2080, 1292, 390)),
    dict(ad="03-dogum-haritasi", kaynak="03-dogum-haritasi", ust="DOĞUM HARİTASI",
         baslik="Doğduğun anın<br><em>gerçek</em> gökyüzü",
         alt="Gezegenler, açılar ve dereceler astronomik<br>hesapla çizilir; hazır şablonla değil."),
    # Sohbet karesi (2026-12-20): soruyu sahip simülatörde kendisi yazdı;
    # mesaj ücretsiz günlük haktan düştü (kredi 8'de kaldı). Alt satırdaki
    # "haritanı ve bugünün gökyüzünü" iddiasının dayanağı
    # `prompt_composer.compose_chat_message` (hafıza + harita + gökyüzü).
    dict(ad="04-sohbet", kaynak="07-sohbet", ust="SOHBET",
         baslik="Haritanı bilen<br>bir <em>sohbet</em>",
         alt="Sorunu yaz; Rytho doğum haritan ve<br>bugünün gökyüzüyle cevap verir."),
    dict(ad="05-acilar", kaynak="06-acilar", ust="AÇILAR",
         baslik="Açılar artık<br><em>anlaşılır</em>",
         alt="Ana açılar önce sade bir cümleyle anlatılır;<br>teknik ayrıntı hemen altında.",
         cikinti=(97, 417, 1126, 460)),
    dict(ad="06-kisilik", kaynak="05-kisilik", ust="KİŞİLİK",
         baslik="Astroloji,<br><em>sade</em> dille",
         alt="Element ve nitelik dengen:<br>önce ne anlama geldiği, sonra sayısı.",
         cikinti=(97, 1196, 1126, 220)),
    dict(ad="07-atlas", kaynak="04-atlas-dizin", ust="ATLAS",
         baslik="Üç gelenek,<br><em>tek uygulama</em>",
         alt="Batı astrolojisi, BaZi ve I Ching bir arada.<br>Derin okumalar Rytho+ ile açılır."),
]


def _data(yol, tur):
    with open(yol, "rb") as f:
        return "data:%s;base64,%s" % (tur, base64.b64encode(f.read()).decode("ascii"))


def _yildizlar(tohum):
    # Tohumlu: aynı kare her üretimde aynı gökyüzünü alır (fark gürültüsü yok).
    r = random.Random(tohum)
    parca = []
    for _ in range(170):
        x, y = r.uniform(0, GEN), r.uniform(0, YUK)
        rr = r.choice((1.2, 1.6, 2.0, 2.6, 3.2))
        op = r.uniform(0.18, 0.75)
        parca.append('<circle cx="%.0f" cy="%.0f" r="%.1f" fill="#F4EFFA" '
                     'opacity="%.2f"/>' % (x, y, rr, op))
    # Altın pırıltılar YALNIZ kenar şeritlerinde: ilk üretimde başlığın
    # harflerinin üstüne düşüp okunurluğu bozdular.
    for i in range(7):
        x = r.uniform(40, 120) if i % 2 else r.uniform(GEN - 120, GEN - 40)
        y = r.uniform(80, TEL_UST - 60)
        s = r.uniform(10, 18)
        parca.append('<path d="M%.0f %.0f l%.1f %.1f l%.1f %.1f l%.1f %.1f '
                     'l%.1f %.1f l%.1f %.1f l%.1f %.1f l%.1f %.1f Z" '
                     'fill="#FFD98A" opacity="0.8"/>' % (
                         x, y - s, s * .28, s * .72, s * .72, s * .28,
                         -s * .72, s * .28, -s * .28, s * .72, -s * .28, -s * .72,
                         -s * .72, -s * .28, s * .72, -s * .28))
    return "".join(parca)


def _cark():
    # Soluk burç çarkı — arka planın imzası; metnin altında kalır ve
    # karşıtlığı bozmayacak kadar soluktur (opaklık 0,09).
    cx, cy, r1, r2 = 1150, 330, 560, 470
    cizgi = []
    import math
    for i in range(12):
        a = math.radians(i * 30 + 15)
        cizgi.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f"/>' % (
            cx + r2 * math.cos(a), cy + r2 * math.sin(a),
            cx + r1 * math.cos(a), cy + r1 * math.sin(a)))
    return ('<g stroke="#B79CFF" stroke-width="2" fill="none" opacity="0.09">'
            '<circle cx="%d" cy="%d" r="%d"/><circle cx="%d" cy="%d" r="%d"/>'
            '<circle cx="%d" cy="%d" r="%d"/>%s</g>' % (
                cx, cy, r1, cx, cy, r2, cx, cy, 300, "".join(cizgi)))


def _html(kare, ham_dizin, fontlar, logo):
    kaynak = _data(os.path.join(ham_dizin, kare["kaynak"] + ".png"), "image/png")
    tel_g = EKRAN_G + 2 * BEZEL
    tel_x = (GEN - tel_g) // 2
    ekran_yaricap = round(EKRAN_G * 0.125)
    ada_g, ada_y, ada_ust = round(EKRAN_G * 0.286), round(EKRAN_G * 0.084), round(EKRAN_G * 0.025)

    ust_blok = ""
    if kare.get("marka"):
        ust_blok = ('<div class="marka"><img src="%s"><span>Rytho</span></div>' % logo)
    else:
        ust_blok = '<div class="ust">%s</div>' % kare["ust"]

    cikinti = ""
    if kare.get("cikinti"):
        x, y, g, h = kare["cikinti"]
        # Telefon ekranının ~1,4 katı: daha azı "seçili satır" gibi okunur
        # (ilk üretimde 1,2 katı öyle göründü), yakınlaştırma olduğu belli
        # olmaz. Tuvalin kenarından 40 px içeride kalır.
        s = min(OLCEK * 1.4, 1240.0 / g)
        merkez_y = TEL_UST + BEZEL + (y + h / 2.0) * OLCEK
        cikinti = ('<div class="cikinti" style="width:%.0fpx;height:%.0fpx;left:%.0fpx;'
                   'top:%.0fpx;background-image:url(%s);background-size:%.1fpx auto;'
                   'background-position:-%.1fpx -%.1fpx"></div>' % (
                       g * s, h * s, (GEN - g * s) / 2.0, merkez_y - h * s / 2.0,
                       kaynak, GEN * s, x * s, y * s))

    return """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{font-family:Sora;font-weight:700;src:url(%(sora_b)s)}
@font-face{font-family:Sora;font-weight:600;src:url(%(sora_sb)s)}
@font-face{font-family:Manrope;font-weight:500;src:url(%(man_m)s)}
@font-face{font-family:Manrope;font-weight:700;src:url(%(man_b)s)}
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(G)dpx;height:%(Y)dpx;overflow:hidden}
body{position:relative;
 background:
  radial-gradient(1100px 900px at 15%% 4%%, rgba(123,47,247,.42), transparent 70%%),
  radial-gradient(900px 1100px at 100%% 58%%, rgba(230,74,207,.22), transparent 70%%),
  radial-gradient(1000px 800px at 0%% 100%%, rgba(123,47,247,.25), transparent 70%%),
  linear-gradient(180deg,#1E1030 0%%,#14091E 45%%,#0B0710 100%%);}
svg.gok{position:absolute;inset:0}
.metin{position:absolute;left:90px;right:90px;top:170px;text-align:center}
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
.ekran{position:relative;width:%(ekran_g)dpx;height:%(ekran_y)dpx;border-radius:%(ic_r)dpx;overflow:hidden;background:#000}
.ekran img{display:block;width:100%%;height:100%%}
.ada{position:absolute;left:50%%;transform:translateX(-50%%);top:%(ada_ust)dpx;width:%(ada_g)dpx;height:%(ada_y)dpx;
 border-radius:%(ada_y)dpx;background:#000}
.tus{position:absolute;width:7px;border-radius:4px;background:linear-gradient(90deg,#2a2431,#4d4459)}
.cikinti{position:absolute;border-radius:40px;background-repeat:no-repeat;
 border:2px solid rgba(183,156,255,.55);
 box-shadow:0 50px 110px rgba(0,0,0,.6),0 0 80px rgba(176,46,255,.40)}
</style></head><body>
<svg class="gok" width="%(G)d" height="%(Y)d" viewBox="0 0 %(G)d %(Y)d">%(cark)s%(yildiz)s</svg>
<div class="metin">%(ust_blok)s<h1>%(baslik)s</h1><p>%(alt)s</p></div>
<div class="hale"></div>
<div class="tus" style="left:%(tus_sol)dpx;top:%(t1)dpx;height:70px"></div>
<div class="tus" style="left:%(tus_sol)dpx;top:%(t2)dpx;height:130px"></div>
<div class="tus" style="left:%(tus_sol)dpx;top:%(t3)dpx;height:130px"></div>
<div class="tus" style="left:%(tus_sag)dpx;top:%(t2)dpx;height:190px"></div>
<div class="tel"><div class="ekran"><img src="%(kaynak)s"><div class="ada"></div></div></div>
%(cikinti)s
<script>
// Taşma bekçisi: başlık ya da alt satır 1140 px'i aşarsa punto küçülür —
// sessizce kesilmiş bir başlık mağazada ilk görülen kusur olurdu.
document.fonts.ready.then(function(){
  [['h1',104,60],['p',44,30]].forEach(function(t){
    var e=document.querySelector(t[0]); var s=t[1];
    while(e.scrollWidth>e.clientWidth+1 && s>t[2]){s-=2;e.style.fontSize=s+'px';}
  });
  document.body.setAttribute('data-hazir','1');
});
</script>
</body></html>""" % dict(
        sora_b=fontlar["Sora-Bold"], sora_sb=fontlar["Sora-SemiBold"],
        man_m=fontlar["Manrope-Medium"], man_b=fontlar["Manrope-Bold"],
        G=GEN, Y=YUK, B=BEZEL, tel_x=tel_x, tel_ust=TEL_UST, tel_g=tel_g,
        tel_y=EKRAN_Y + 2 * BEZEL, dis_r=ekran_yaricap + BEZEL, ic_r=ekran_yaricap,
        ekran_g=EKRAN_G, ekran_y=EKRAN_Y, ada_g=ada_g, ada_y=ada_y, ada_ust=ada_ust,
        tus_sol=tel_x - 5, tus_sag=tel_x + tel_g - 2,
        t1=TEL_UST + 300, t2=TEL_UST + 430, t3=TEL_UST + 590,
        cark=_cark(), yildiz=_yildizlar(kare["ad"]), ust_blok=ust_blok,
        baslik=kare["baslik"], alt=kare["alt"], kaynak=kaynak, cikinti=cikinti)


def _bas(html_yolu, png_yolu):
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=%d,%d" % (GEN, YUK),
                    "--virtual-time-budget=6000", "--screenshot=" + png_yolu,
                    "file://" + html_yolu],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _alfasiz(girdi, cikti, boy=None):
    vf = ["-vf", "scale=%d:%d:flags=lanczos" % boy] if boy else []
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", girdi] + vf +
                   ["-pix_fmt", "rgb24", cikti], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ham", default=os.path.join(KOK, "store", "app-store", "raw", "2026-12-20"))
    ap.add_argument("--cikti", default=os.path.join(KOK, "store", "app-store", "ekran"))
    a = ap.parse_args()

    fontlar = {ad: _data(os.path.join(FONT_DIZINI, ad + ".ttf"), "font/ttf")
               for ad in ("Sora-Bold", "Sora-SemiBold", "Manrope-Medium", "Manrope-Bold")}
    logo = _data(LOGO, "image/svg+xml")
    for alt in ("6.9", "6.3"):
        os.makedirs(os.path.join(a.cikti, alt), exist_ok=True)

    gecici = tempfile.mkdtemp(prefix="rytho-asc-")
    try:
        for kare in KARELER:
            ham = os.path.join(a.ham, kare["kaynak"] + ".png")
            if not os.path.exists(ham):
                sys.exit("ham kare yok: " + ham)
            html = os.path.join(gecici, kare["ad"] + ".html")
            with open(html, "w", encoding="utf-8") as f:
                f.write(_html(kare, a.ham, fontlar, logo))
            png = os.path.join(gecici, kare["ad"] + ".png")
            _bas(html, png)
            _alfasiz(png, os.path.join(a.cikti, "6.9", kare["ad"] + ".png"))
            _alfasiz(png, os.path.join(a.cikti, "6.3", kare["ad"] + ".png"), ORTA)
            print("✓", kare["ad"])
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


if __name__ == "__main__":
    main()
