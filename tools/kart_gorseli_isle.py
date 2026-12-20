# -*- coding: utf-8 -*-
r"""Kart amblemlerini (Nano Banana 3 çıktısı, 1024 px şeffaf PNG) pakete
girecek WebP'lere çevirir.

Kullanım (backend venv'i — Pillow orada):
    backend/.venv/bin/python -I tools/kart_gorseli_isle.py <kaynak_dizin>

Kaynak dizinde `<ad>.png` dosyaları beklenir; adlar aşağıdaki SECIM
tablosundan. Çıktı `apps/mobile/assets/kart/<hedef>.webp`.

NEDEN kırpma + yeniden ortalama: üretici her amblemi tuvalde farklı
boşlukla bırakıyor (ölçüldü: aynı istemle bir varyant tuvalin %45'ini,
öteki %70'ini dolduruyor). Kartta yan yana duran iki amblemin biri öbürünün
yarısı kadar görünürdü. Şeffaflık sınırına kırpıp aynı kenar payıyla kareye
oturtmak hepsini aynı "optik boya" getirir.

NEDEN 216 px: kartta en büyük çizim 72 dp; 3x ekranda 216 fiziksel piksel.
Daha büyüğü paketi şişirir, görünmez.
"""
import pathlib
import sys

from PIL import Image

KOK = pathlib.Path(__file__).resolve().parents[1]
HEDEF_DIZIN = KOK / 'apps' / 'mobile' / 'assets' / 'kart'

# kaynak dosya adı (seçilen varyant) -> paketteki ad
SECIM = {
    'kariyer-2': 'tema_kariyer',
    'iliski-1': 'tema_iliskiler',
    'ic-1': 'tema_ic_dunya',
    'para-2': 'tema_para',
    'kisilik-1': 'kisilik',
    'gezegen-2': 'gezegenler',
    'aci-2': 'acilar',
    'yil-2': 'yil_haritasi',
    'mevsim-1': 'ic_mevsim',
    'yuz-1': 'yuz_okuma',
    'iching-2': 'i_ching',
    'bazi-1': 'bazi',
    'kapi-1': 'dogum_kapisi',
}

KENAR = 216
# Kenar payı: ışıma halesi kesilmesin diye kırpılan kutunun %6'sı.
PAY_ORANI = 0.06
# Bu değerin altındaki alfa "boş" sayılır: üreticinin bıraktığı neredeyse
# görünmez toz kutuyu tuval kenarına kadar büyütürdü.
ALFA_ESIGI = 10


def isle(kaynak: pathlib.Path, hedef: pathlib.Path) -> int:
    resim = Image.open(kaynak).convert('RGBA')
    alfa = resim.getchannel('A').point(lambda a: 255 if a > ALFA_ESIGI else 0)
    kutu = alfa.getbbox()
    if kutu is None:
        raise SystemExit(f'{kaynak.name}: tamamen şeffaf')
    kirpik = resim.crop(kutu)
    w, h = kirpik.size
    kenar = int(max(w, h) * (1 + 2 * PAY_ORANI))
    tuval = Image.new('RGBA', (kenar, kenar), (0, 0, 0, 0))
    tuval.paste(kirpik, ((kenar - w) // 2, (kenar - h) // 2))
    tuval = tuval.resize((KENAR, KENAR), Image.LANCZOS)
    tuval.save(hedef, 'WEBP', quality=88, alpha_quality=90, method=6)
    return hedef.stat().st_size


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    kaynak_dizin = pathlib.Path(sys.argv[1])
    HEDEF_DIZIN.mkdir(parents=True, exist_ok=True)
    toplam = 0
    for kaynak_ad, hedef_ad in SECIM.items():
        boy = isle(kaynak_dizin / f'{kaynak_ad}.png',
                   HEDEF_DIZIN / f'{hedef_ad}.webp')
        toplam += boy
        print(f'{hedef_ad:16} {boy / 1024:6.1f} KB')
    print(f'{"toplam":16} {toplam / 1024:6.1f} KB')


if __name__ == '__main__':
    main()
