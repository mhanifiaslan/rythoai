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
import 'package:rytho/widgets/basis_sheet.dart'
    show kThemeColors, temaBaslikRengi;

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

  group('tema ışığı (GlassPanel.vurgu)', () {
    // Işık köşede %34 ile başlar (`GlassPanel`) ve yarıçapın %58'inde
    // söner; yarıçap kartın KISA kenarının 1,3 katı. Tema adı madalyonun
    // sağında (köşeden ≥ ~58 px), zamanlama satırı onun altında: kısa
    // kenarı 150 px'lik en küçük kartta bile o noktada ışık ≤ %25. Ad en
    // kötü hâle (%34, tam köşe) göre, zamanlama %25'e göre ölçülür.
    Color kose(Color renk, double alfa) => Color.alphaBlend(
        renk.withValues(alpha: alfa), RythoColors.yuzeyDegrade.colors.first);

    test('tema adı her temada ışığın en parlak noktasında ≥ 4,5:1', () {
      kThemeColors.forEach((tema, renk) {
        final k = kontrast(temaBaslikRengi(renk), kose(renk, 0.34));
        expect(k, greaterThanOrEqualTo(4.5),
            reason: '$tema: ${k.toStringAsFixed(2)}:1');
      });
    });

    test('saf tema rengi ve %45 açığı orada TUTMAZ — açma oranı bu yüzden '
        '%60', () {
      const m = RythoColors.magenta;
      expect(kontrast(m, kose(m, 0.34)), lessThan(4.5));
      expect(
          kontrast(Color.lerp(m, RythoColors.parchment, 0.45)!, kose(m, 0.34)),
          lessThan(4.5));
    });

    test('zamanlama (altın) ve gövde metni ışıklı bölgede ≥ 4,5:1', () {
      kThemeColors.forEach((tema, renk) {
        final altin = kontrast(RythoColors.gold, kose(renk, 0.25));
        expect(altin, greaterThanOrEqualTo(4.5),
            reason: '$tema altın: ${altin.toStringAsFixed(2)}:1');
        final govde = kontrast(RythoColors.parchment, kose(renk, 0.34));
        expect(govde, greaterThanOrEqualTo(4.5),
            reason: '$tema gövde: ${govde.toStringAsFixed(2)}:1');
      });
    });
  });

  test('onGradient beyazdır — degrade üstü metnin tek rengi', () {
    expect(RythoColors.onGradient, Colors.white);
  });
}
