// Rytho'nun kendi çizgi ikonları (sahip kararı 2026-12-20).
//
// Bekçinin işi: (1) her ikonun yolu çözülür ve 24×24 tuvalde durur —
// desteklenmeyen bir komutla eklenen yeni ikon ekranda boş çıkmadan burada
// kızarır; (2) ayrıştırıcının göreli komut, yay ve `S` yansıması gibi
// sessizce yanlış çizebilecek dalları açık bir karşılıkla ölçülür.
import 'dart:ui' show PathMetric;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/features/paywall/ozellik_katalogu.dart';
import 'package:rytho/widgets/basis_sheet.dart' show kThemeIcons, kThemeIkonlari;
import 'package:rytho/widgets/rytho_ikon.dart';

double _uzunluk(Path p) =>
    p.computeMetrics().fold(0.0, (t, PathMetric m) => t + m.length);

void main() {
  group('yol verisi', () {
    for (final ikon in RythoIkon.values) {
      test('${ikon.name}: çözülür, boş değil, 24×24 tuvalde', () {
        final yol = svgYolu(ikon.yol);
        final kutu = yol.getBounds();
        expect(_uzunluk(yol), greaterThan(10), reason: 'çizgi yok');
        // `getBounds` kontrol noktalarını da sayar; çizgi kalınlığı payı 1.
        expect(kutu.left, greaterThanOrEqualTo(-1));
        expect(kutu.top, greaterThanOrEqualTo(-1));
        expect(kutu.right, lessThanOrEqualTo(25));
        expect(kutu.bottom, lessThanOrEqualTo(25));
      });
    }

    test('önbellek aynı Path örneğini döndürür', () {
      expect(identical(rythoIkonYolu(RythoIkon.kredi),
          rythoIkonYolu(RythoIkon.kredi)), isTrue);
    });
  });

  group('ayrıştırıcı', () {
    test('göreli komutlar mevcut noktaya eklenir', () {
      final k = svgYolu('m1 1l2 0h2v2').getBounds();
      expect(k, const Rect.fromLTRB(1, 1, 5, 3));
    });

    test('ardışık çift M\'den sonra örtük çizgidir', () {
      // "M0 0 10 0" = M0 0 L10 0; çizgi yoksa uzunluk 0 olurdu.
      expect(_uzunluk(svgYolu('M0 0 10 0')), closeTo(10, 1e-6));
    });

    test('yay: iki yarım daire tam çember çizer', () {
      final yol = svgYolu('M4 12a8 8 0 1 0 16 0a8 8 0 1 0 -16 0');
      // Ölçüm eğriyi parçalara bölerek yapıyor; ölçülen 49,94 (çevre
      // 50,27) — %1 pay. Yarıçap yanlış çözülse fark metrelerce olurdu.
      expect(_uzunluk(yol), closeTo(2 * 3.14159265 * 8, 0.5));
      expect(yol.getBounds().left, closeTo(4, 0.01));
      expect(yol.getBounds().right, closeTo(20, 0.01));
    });

    test('S önceki kübiğin kontrol noktasını YANSITIR', () {
      // İkinci kontrol noktası (4,10) iki eksende de ASİMETRİK: yansıması
      // (16,-10). Simetrik seçilince (10,10 → 10,-10) x ekseninde yansıma
      // ile yansımasızlık aynı sayıyı veriyordu ve mutasyon yeşil kaldı.
      final s = _uzunluk(svgYolu('M0 0C0 10 4 10 10 0S20 -10 20 0'));
      final acik = _uzunluk(svgYolu('M0 0C0 10 4 10 10 0C16 -10 20 -10 20 0'));
      final yansimasiz =
          _uzunluk(svgYolu('M0 0C0 10 4 10 10 0C10 -10 20 -10 20 0'));
      expect(s, closeTo(acik, 1e-6));
      expect((s - yansimasiz).abs(), greaterThan(0.1),
          reason: 'karşılaştırma ayırt edici değil');
    });

    test('Z başlangıç noktasına döner; sonraki göreli komut oradan', () {
      final k = svgYolu('M2 2h4v4zl0 -2').getBounds();
      expect(k.top, 0, reason: 'l0 -2 başlangıç (2,2)\'den 2 yukarı');
    });

    test('desteklenmeyen komut ve komutsuz sayı FIRLATIR', () {
      expect(() => svgYolu('M0 0Q1 1 2 2'), throwsFormatException);
      expect(() => svgYolu('1 2'), throwsFormatException);
      expect(() => svgYolu('M0 0h4z 3 3'), throwsFormatException);
    });
  });

  group('eşlemeler', () {
    test('her sinyal temasının çizimi var', () {
      expect(kThemeIkonlari.keys.toSet(), kThemeIcons.keys.toSet());
    });

    test('Atlas karosu olan Plus özelliklerinin çizimi var', () {
      for (final o in [
        PlusOzellik.natal,
        PlusOzellik.bazi,
        PlusOzellik.face,
        PlusOzellik.birthHexagram,
        PlusOzellik.solarReturn,
        PlusOzellik.progressions,
        PlusOzellik.iching,
      ]) {
        expect(o.ikon, isNotNull, reason: o.name);
      }
    });

    test('iki Plus özelliği aynı çizimi paylaşmaz', () {
      final cizimler = [
        for (final o in PlusOzellik.values)
          if (o.ikon != null) o.ikon,
      ];
      expect(cizimler.toSet().length, cizimler.length);
    });
  });

  testWidgets('RythoIkonu verilen boyutta çizer ve semantik düğüm açmaz',
      (tester) async {
    final semantik = tester.ensureSemantics();
    await tester.pumpWidget(const Directionality(
      textDirection: TextDirection.ltr,
      child: Center(
          child: RythoIkonu(RythoIkon.gunluk, boyut: 30, renk: Colors.white)),
    ));
    expect(tester.getSize(find.byType(RythoIkonu)), const Size(30, 30));
    expect(find.bySemanticsLabel(RegExp('.')), findsNothing);
    semantik.dispose();
  });
}
