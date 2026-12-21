// Kontrast bekçisi (D2, sahip kararı K5).
//
// Ölçüldü: `GoldButton`'un beyaz metni `primaryGradient`'ın magenta ucunda
// 3,36:1 — AA eşiği (normal metin) 4,5. Çözüm görsel kimliği değiştirmeden
// YALNIZ metin taşıyan yüzeyler için koyulaştırılmış `ctaGradient`: her
// durak yalnız L ekseninde, ≥ 4,6 tutana kadar indirildi (ton/doygunluk
// sabit). Bu test o sayıları sabitler; `primaryGradient`'ın AA altı kaldığını
// da BİLEREK sabitler — biri onu "düzeltirse" ctaGradient'ın var olma
// sebebi kaybolur ve ayrım kayar.
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/theme/rytho_tokens.dart';
import 'package:rytho/widgets/basis_sheet.dart'
    show kThemeColors, temaBaslikRengi;
import 'package:rytho/widgets/glass.dart' show KoseIsigi;
import 'package:rytho/widgets/kart_temasi.dart';

/// WCAG 2.x göreli parlaklık.
double _luminance(Color c) {
  double lin(double v) => v <= 0.03928 ? v / 12.92 : math.pow((v + 0.055) / 1.055, 2.4).toDouble();
  return 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
}

double kontrast(Color a, Color b) {
  final la = _luminance(a), lb = _luminance(b);
  final hi = math.max(la, lb), lo = math.min(la, lb);
  return (hi + 0.05) / (lo + 0.05);
}

void main() {
  const beyaz = Colors.white;

  test('ctaGradient her durakta beyaz metinle ≥ 4,5:1 (AA)', () {
    for (final durak in RythoColors.ctaGradient.colors) {
      expect(kontrast(durak, beyaz), greaterThanOrEqualTo(4.5),
          reason: '#${durak.toARGB32().toRadixString(16)} beyazla '
              '${kontrast(durak, beyaz).toStringAsFixed(2)}:1');
    }
  });

  test('ctaGradient tonu korunur: ilk durak primaryGradient ile aynı', () {
    // Koyulaştırma violet'e dokunmadı (5,85:1 zaten geçiyordu); kimlik
    // sınırı: degrade yine violet'ten başlar.
    expect(RythoColors.ctaGradient.colors.first, RythoColors.violet);
    expect(RythoColors.ctaGradient.colors.length,
        RythoColors.primaryGradient.colors.length);
  });

  test('primaryGradient AA ALTINDA kalır — ctaGradient bu yüzden var', () {
    // Dekoratif degrade metin taşımaz; onu koyulaştırmak kimliği
    // değiştirirdi (K5). Bu iddia bilerek sabit: magenta ucu beyazla < 4,5.
    expect(kontrast(RythoColors.magenta, beyaz), lessThan(4.5));
  });

  test('metin renkleri ink zemin üstünde ≥ 4,5:1', () {
    for (final (ad, renk) in [
      ('parchment', RythoColors.parchment),
      ('parchmentDim', RythoColors.parchmentDim),
      ('lilac', RythoColors.lilac),
      ('madder', RythoColors.madder),
      ('caution', RythoColors.caution),
      ('gold', RythoColors.gold),
      ('celadon', RythoColors.celadon),
    ]) {
      for (final zemin in [RythoColors.ink, RythoColors.inkLight, RythoColors.inkLighter]) {
        expect(kontrast(renk, zemin), greaterThanOrEqualTo(4.5),
            reason: '$ad / #${zemin.toARGB32().toRadixString(16)}: '
                '${kontrast(renk, zemin).toStringAsFixed(2)}:1');
      }
    }
  });

  // Kalkık yüzey (sahip, 2026-12-20): kart bir ton açıldı. Metin
  // renklerinin AÇILAN yüzeyde de AA tuttuğu burada; tutmasaydı kartı
  // belirginleştirmek okunabilirliği satın almak olurdu.
  test('metin renkleri kart yüzeylerinde ≥ 4,5:1', () {
    final yuzeyler = {
      'yuzeyDegrade üst': RythoColors.yuzeyDegrade.colors.first,
      'yuzeyDegrade alt': RythoColors.yuzeyDegrade.colors.last,
      'yuzeyYuksek': RythoColors.yuzeyYuksek,
      'glassFill/ink': Color.alphaBlend(RythoColors.glassFill, RythoColors.ink),
    };
    for (final (ad, renk) in [
      ('parchment', RythoColors.parchment),
      ('parchmentDim', RythoColors.parchmentDim),
      ('lilac', RythoColors.lilac),
      ('madder', RythoColors.madder),
      ('gold', RythoColors.gold),
      ('celadon', RythoColors.celadon),
    ]) {
      yuzeyler.forEach((zad, zemin) {
        expect(kontrast(renk, zemin), greaterThanOrEqualTo(4.5),
            reason: '$ad / $zad: ${kontrast(renk, zemin).toStringAsFixed(2)}:1');
      });
    }
  });

  group('köşe ışığı (KoseIsigi, iki ton) — metnin GERÇEK konumunda', () {
    // Işık köşede `basAlfa` ile başlar, yarıçapın `ortaDurak` katında
    // ikinci tona geçer, `sonDurak` katında söner; yarıçap kısa kenar
    // kadar, en çok `yaricapTavani`. Metin köşeden en az
    // `kMetinKoseUzakligi` uzakta (amblemin sağında ya da altında).
    //
    // Eski hâl köşenin tepe değerine (%34) göre ölçüyordu; iki tonlu ışık
    // köşede %46 ve orada tema başlığı TUTMAZ (kariyer, kısa kenar 200:
    // başlık 3,63:1, altın 2,97:1) — ama orada metin yok, amblem var. Ölçü o yüzden metnin başladığı yerden: her
    // kart boyu (kısa kenar 100–600) ve köşeden her uzaklık için en kötü.
    //
    // Gradyan ara değeri: Skia ön-çarpımsız karıştırır; motor (Impeller)
    // farklıysa sonuç değişmesin diye İKİ yol da hesaplanır, kötüsü alınır.
    final zemin = RythoColors.yuzeyDegrade.colors.first;

    List<Color> isik(KartTemasi t, double d, double kisa,
        {double tavan = KoseIsigi.yaricapTavani}) {
      final r = KoseIsigi.yaricap * math.min(kisa, tavan);
      final u = d / r;
      if (u >= KoseIsigi.sonDurak) return [zemin];
      final Color a, b;
      final double k;
      if (u <= KoseIsigi.ortaDurak) {
        a = t.renk.withValues(alpha: KoseIsigi.basAlfa);
        b = t.ikinciRenk.withValues(alpha: KoseIsigi.ortaAlfa);
        k = u / KoseIsigi.ortaDurak;
      } else {
        a = t.ikinciRenk.withValues(alpha: KoseIsigi.ortaAlfa);
        b = t.ikinciRenk.withValues(alpha: 0);
        k = (u - KoseIsigi.ortaDurak) /
            (KoseIsigi.sonDurak - KoseIsigi.ortaDurak);
      }
      double l(double x, double y) => x + (y - x) * k;
      // Ön-çarpımlı: kanal × alfa ara değerlenir, zemin kalan alfayla.
      final alfa = l(a.a, b.a);
      Color oncarpimli() => Color.from(
            alpha: 1,
            red: l(a.r * a.a, b.r * b.a) + zemin.r * (1 - alfa),
            green: l(a.g * a.a, b.g * b.a) + zemin.g * (1 - alfa),
            blue: l(a.b * a.a, b.b * b.a) + zemin.b * (1 - alfa),
          );
      return [Color.alphaBlend(Color.lerp(a, b, k)!, zemin), oncarpimli()];
    }

    /// [renk] metninin, köşeden [enAz] px ve ötesinde, her kart boyunda en
    /// kötü kontrastı.
    double enKotu(KartTemasi t, Color renk, double enAz) {
      var m = double.infinity;
      for (var kisa = 100.0; kisa <= 600; kisa += 4) {
        final sinir =
            KoseIsigi.sonDurak * math.min(kisa, KoseIsigi.yaricapTavani);
        for (var d = enAz; d <= sinir + 1; d += 1) {
          for (final c in isik(t, d, kisa)) {
            m = math.min(m, kontrast(renk, c));
          }
        }
      }
      return m;
    }

    String ad(KartTemasi t) => t.gorsel.split('/').last;

    test('sinyal kartı: tema başlığı ve altın zamanlama ≥ 4,5:1', () {
      kSinyalKartTemalari.forEach((tema, t) {
        // Sinyal kartı KOMPAKT amblem taşır (2026-12-21): tema adı ve
        // zamanlama köşeye karodakinden yakın.
        final baslik =
            enKotu(t, temaBaslikRengi(t.renk), kKompaktMetinKoseUzakligi);
        expect(baslik, greaterThanOrEqualTo(4.5),
            reason: '$tema başlık: ${baslik.toStringAsFixed(2)}:1');
        final altin = enKotu(t, RythoColors.gold, kKompaktMetinKoseUzakligi);
        expect(altin, greaterThanOrEqualTo(4.5),
            reason: '$tema altın: ${altin.toStringAsFixed(2)}:1');
      });
    });

    test('her kartta gövde/başlık (parşömen) ve soluk alt yazı ≥ 4,5:1', () {
      // Soluk alt yazı başlığın ALTINDA: başlık satırı en az punto kadar
      // (16) ve araları `xxs`.
      const altYazi = kMetinKoseUzakligi + 16 + RythoSpace.xxs;
      for (final t in KartTemasi.hepsi) {
        // Gövde en yakın yerde: kompakt amblemin altı (sinyal kartı).
        final govde =
            enKotu(t, RythoColors.parchment, kKompaktMetinKoseUzakligi);
        expect(govde, greaterThanOrEqualTo(4.5),
            reason: '${ad(t)} gövde: ${govde.toStringAsFixed(2)}:1');
        final soluk = enKotu(t, RythoColors.parchmentDim, altYazi);
        expect(soluk, greaterThanOrEqualTo(4.5),
            reason: '${ad(t)} alt yazı: ${soluk.toStringAsFixed(2)}:1');
      }
    });

    test('tavan olmasaydı geniş kartta soluk alt yazı TUTMAZDI — tavan bu '
        'yüzden var', () {
      // Tavansız ışık: kısa kenar 280 px'lik karo (iPad'de yan yana iki).
      const t = KartTemasi.kisilik;
      const d = kMetinKoseUzakligi + 16 + RythoSpace.xxs;
      const kisa = 280.0;
      expect(kisa, greaterThan(KoseIsigi.yaricapTavani),
          reason: 'senaryo kurulmadı: kart tavanın altında');
      final tavansiz = isik(t, d, kisa, tavan: double.infinity);
      expect(tavansiz.map((c) => kontrast(RythoColors.parchmentDim, c)),
          everyElement(lessThan(4.5)));
      expect(KoseIsigi.oran(const Size(400, kisa)),
          closeTo(KoseIsigi.yaricapTavani / kisa, 1e-9));
    });

    test('köşenin kendisinde (amblemin yeri) tema başlığı TUTMAZ — metin bu '
        'yüzden köşeden uzakta', () {
      const t = KartTemasi.kariyer;
      final kose = isik(t, 0, 200);
      expect(kose.map((c) => kontrast(temaBaslikRengi(t.renk), c)),
          everyElement(lessThan(4.5)));
    });

    test('sinyal temasının ana tonu kThemeColors ile AYNI', () {
      // Kartın kontur/gölge/başlık rengi `kThemeColors`tan, ışığın ilk tonu
      // `KartTemasi`ndan; ikisi ayrışırsa köşe ile başlık iki ayrı renk
      // konuşur ve yukarıdaki ölçüm yanlış rengi ölçer.
      expect(kSinyalKartTemalari.keys.toSet(), kThemeColors.keys.toSet());
      kSinyalKartTemalari.forEach((tema, t) {
        expect(t.renk, kThemeColors[tema], reason: tema);
      });
    });
  });

  test('onGradient beyazdır — degrade üstü metnin tek rengi', () {
    expect(RythoColors.onGradient, Colors.white);
  });
}
