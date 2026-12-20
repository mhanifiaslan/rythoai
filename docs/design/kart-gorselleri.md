# Kart amblemleri

Sahip isteği (2026-12-20): kartlarda "hiç görsel yok"; köşeden iki renkli
bir ışık ve kartın anlattığı şeyle uyumlu bir görsel. Bu belge 13 amblemin
nasıl üretildiğini ve yeniden üretilirken neyin değişmemesi gerektiğini
kaydeder. Kod tarafı: `apps/mobile/lib/widgets/kart_temasi.dart`.

## Üretim

- Model: **Nano Banana 3** (`imagen-nano-banana-3`), Magnefic bağlantısı
  üzerinden. 1:1, 1k, `transparentBackground: true`, çağrı başına 2 varyant.
- Model çağrı başına **en çok bir** `style` referansı kabul ediyor; iki
  referanslı 11 çağrı reddedildi (ücret düşmedi), tek referansla yinelendi.
- Stil referansları, ilk iki denemenin seçilen çıktıları:
  - `SyqqYpCUb8` — iç dünya (hilal + lotus). Çoğu amblemin referansı.
  - `gOHHneNSXO` — kariyer (dağ + yıldız). Yıl haritası ve BaZi'nin
    referansı (sıcak tonlar).
- Harcanan: 26 görsel × 50 kredi ≈ 1.300 kredi. Özgün 1024 px PNG'ler
  depoda YOK; Magnefic kütüphanesinde duruyor.

İstem kalıbı (her amblemde aynı, yalnız KONU ve RENK değişir):

> A single centered emblem for a mobile astrology app card about "KONU":
> NESNE. Rendered as luminous frosted glass with RENK tones, delicate gold
> edges, gentle inner glow, smooth gradients, minimal and elegant, premium
> lifestyle illustration, same visual style as the reference. Isolated
> single object on a fully transparent background, no text, no letters, no
> frame, no scenery.

| Dosya | Konu | Nesne | Işık tonları | Referans |
|---|---|---|---|---|
| `tema_kariyer` | career | dağ zirvesi, kıvrılan yol, dört köşeli yıldız | altın → amber | (stil denemesi) |
| `tema_iliskiler` | relationships | birbirinin çevresinde dönen iki küre, ışık şeridi | magenta → mor | `SyqqYpCUb8` |
| `tema_ic_dunya` | inner world | lotusu taşıyan hilal, üç yıldız | lila → mavi | (stil denemesi) |
| `tema_para` | money | sekiz köşeli yıldız oyulmuş yeşim disk, iki yaprak | yeşil → turkuaz | `SyqqYpCUb8` |
| `kisilik` | personality and the four elements | yıldızın çevresinde dört taş | magenta → altın | `SyqqYpCUb8` |
| `gezegenler` | planet positions | halkalı gezegen ve yörüngesindeki ay | mavi → mor | `SyqqYpCUb8` |
| `acilar` | aspects between planets | halka içinde üç yıldızlı üçgen | altın → lila | `SyqqYpCUb8` |
| `yil_haritasi` | the year from birthday to birthday | güneş diski, kendine dönen yörünge | altın → amber | `gOHHneNSXO` |
| `ic_mevsim` | inner seasons | beş ay evresi yayı | lila → mavi | `SyqqYpCUb8` |
| `yuz_okuma` | face reading | yandan sade bir yüz, kontur yıldızları | magenta → lila | `SyqqYpCUb8` |
| `i_ching` | I Ching | altı çubuklu heksagram, delikli sikke | yeşil → turkuaz | `SyqqYpCUb8` |
| `bazi` | BaZi, the four pillars | dört cam sütun, tepelerinde küre | amber → magenta | `gOHHneNSXO` |
| `dogum_kapisi` | the birth gate | ışıktan kemer, içinde yıldız | mor → magenta | `SyqqYpCUb8` |

Her konudan iki varyant çıktı; seçilen varyant
`tools/kart_gorseli_isle.py` içindeki `SECIM` tablosunda.

## Pakete dönüşüm

`backend/.venv/bin/python -I tools/kart_gorseli_isle.py <kaynak_dizin>`

1. Alfa sınır kutusuna kırp (eşik 10): varyantlar kareyi farklı doldurduğu
   için kırpılmasaydı amblemler kartta farklı boyda görünürdü.
2. %6 payla kareye yerleştir, 216 px'e küçült (72 dp × 3).
3. WebP, kalite 88, alfa kalitesi 90 → `apps/mobile/assets/kart/`.

Ölçülen: 13 dosya, toplam 233.550 bayt (~228 KiB), en büyüğü 25.958 bayt
(`yil_haritasi`).

## Kurallar

- **Piksel elle düzenlenmez.** Beğenilmeyen amblem yeniden üretilir (aynı
  istem kalıbı, aynı referans), elle rötuşlanmaz.
- Amblem dekordur: ekran okuyucuya okunmaz, ölçülmüş bir şey iddia etmez.
  Renk konuyu söyler, hükmü değil ("para" amblemi kazanç vaat etmez).
- Metin ve harf YOK (istemde açıkça yasak); seçimde de bakılır.
- Yeni bir kart amblemi eklenince `KartTemasi.hepsi`ye girmeli: varlık
  bekçisi (`test/kart_temasi_test.dart`) klasörde temasız dosya ya da
  temada eksik dosya bulursa kızarır, kontrast bekçisi
  (`test/kontrast_test.dart`) yeni temanın ışığını kendiliğinden ölçer.

## Köşe ışığı

İki tonlu radyal ışık (`KoseIsigi`, `widgets/glass.dart`): köşede ana ton
%46, yarıçapın %25'inde ikinci ton %26, %62'sinde sönük. Yarıçap kartın
kısa kenarı kadar, **en çok 200 px**. Tavan bir kontrast kararı: geniş
kartta (iPad, yan yana iki karo) ışık metne yayılıyor ve soluk alt yazı
4,5:1'in altına iniyordu (kısa kenar 280 px'te, kişilik teması 3,62:1).
Tavanla, metnin başladığı en yakın konumlarda (köşeden 76 px; soluk alt
yazı 94 px) 13 temanın hepsi her kart boyunda ≥ 4,56:1 (en kötüsü kişilik
temasının alt yazısı, kısa kenar 200) — hesap `kontrast_test`te. Köşenin
kendisinde (amblemin yeri) tema başlığı tutmaz: kariyer 3,63:1, altın
2,97:1 — metin bu yüzden köşeden uzakta başlar.
