// ChartWheel: görünür yakınlaştırma, yakın çarkta sürükleme, salt
// önizlemede gecikmesiz dokunuş ve düz koyu zemin (2026-12-21).
//
// Ölçülen kusurlar: (1) yakınlaştırma yalnız iki parmakla, sıfırlama yalnız
// çift dokunuşla yapılıyordu — ekranda izi olmayan jestler. (2) Yakın
// çarkı dikey gezmek isteyen parmak sayfayı kaydırıyordu: ölçek tanıyıcısı
// kaydırmayı 36 px'te, sayfa 18 px'te kabul ediyor. (3) Salt önizlemede
// sıfırlanacak zoom yokken kayıtlı çift-dokunuş tanıyıcısı İnceleme'yi açan
// dokunuşu ~300 ms bekletiyordu. (4) Kalkık kart yüzeyinde glif diskleri
// koyu leke, ev numaraları 4,5:1 altı — çark plakası.
import 'dart:async';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/widgets/chart/chart_data.dart';
import 'package:rytho/widgets/chart/chart_palette.dart';
import 'package:rytho/widgets/chart/chart_wheel.dart';
import 'package:rytho/widgets/chart/wheel_layout.dart';
import 'package:rytho/widgets/chart/wheel_painter.dart';

ChartPoint _p(String name, double lon) => ChartPoint(
      name: name,
      localName: name,
      absPosition: lon,
      signIndex: signIndexFromAny(null, lon),
      degreeInSign: lon % 30,
    );

ChartData _natal() => ChartData(
      rings: [
        ChartRing(kind: ChartRingKind.natal, points: [
          _p('Sun', 10), _p('Moon', 95), _p('Saturn', 190),
        ]),
      ],
      houses: [
        for (var i = 0; i < 12; i++)
          ChartHouse(house: i + 1, absPosition: (i * 30) % 360.0),
      ],
      aspects: const [
        ChartAspect(p1: 'Sun', p2: 'Saturn', kind: 'opposition', orb: 0.5),
      ],
    );

Widget _sar(Widget child) => MaterialApp(
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      supportedLocales: AppLocalizations.supportedLocales,
      locale: const Locale('tr'),
      home: Scaffold(body: child),
    );

/// Statik katmanı rasterleştirip bir pikselin RGBA'sını okur.
Future<List<int>> _piksel(ui.Picture resim, int boyut, Offset nokta) async {
  final img = await resim.toImage(boyut, boyut);
  final veri = (await img.toByteData(format: ui.ImageByteFormat.rawRgba))!;
  final i = (nokta.dy.round() * boyut + nokta.dx.round()) * 4;
  return [
    veri.getUint8(i),
    veri.getUint8(i + 1),
    veri.getUint8(i + 2),
    veri.getUint8(i + 3),
  ];
}

void main() {
  GoogleFonts.config.allowRuntimeFetching = false;

  group('denetleyici: görünür düğmeler jestle AYNI ölçekte', () {
    testWidgets('adım 1,5×; sınırda düğme kapanır; sıfırla 1×\'e döner',
        (tester) async {
      final d = CarkDenetleyici();
      addTearDown(d.dispose);
      var uyari = 0;
      d.addListener(() => uyari++);
      await tester.pumpWidget(_sar(ChartWheel(
          data: _natal(), size: 300, animate: false, denetleyici: d)));

      expect(d.zoom, 1.0);
      expect(d.uzaklasabilir, isFalse, reason: '1×\'te − açık');
      expect(d.yakinlasabilir, isTrue);

      d.yakinlastir();
      await tester.pump();
      expect(d.zoom, closeTo(1.5, 1e-9));
      expect(uyari, 1, reason: 'düğme durumu güncellenmez');
      expect(d.uzaklasabilir, isTrue);

      for (var i = 0; i < 6; i++) {
        d.yakinlastir();
        await tester.pump();
      }
      expect(d.zoom, kCarkZoomEnCok, reason: 'tavan aşıldı ya da varılmadı');
      expect(d.yakinlasabilir, isFalse, reason: 'tavanda + hâlâ açık');
      final tavandaUyari = uyari;
      d.yakinlastir();
      await tester.pump();
      expect(uyari, tavandaUyari, reason: 'değişmeyen ölçek için uyarı');

      d.sifirla();
      await tester.pump();
      expect(d.zoom, 1.0);
      expect(d.uzaklasabilir, isFalse);
    });

    testWidgets('salt önizleme çark düğmeyle büyümez', (tester) async {
      final d = CarkDenetleyici();
      addTearDown(d.dispose);
      await tester.pumpWidget(_sar(ChartWheel(
          data: _natal(),
          size: 300,
          animate: false,
          interactive: false,
          denetleyici: d)));
      d.yakinlastir();
      await tester.pump();
      expect(d.zoom, 1.0);
    });

    testWidgets('çark sökülünce denetleyici bağı çözülür', (tester) async {
      final d = CarkDenetleyici();
      addTearDown(d.dispose);
      await tester.pumpWidget(_sar(ChartWheel(
          data: _natal(), size: 300, animate: false, denetleyici: d)));
      d.yakinlastir();
      await tester.pump();
      await tester.pumpWidget(_sar(const SizedBox.shrink()));
      // Sökülmüş çarka komut gitmez (dispose edilmiş durumda setState
      // fırlatırdı) ve ölçek varsayılana döner.
      d.yakinlastir();
      expect(tester.takeException(), isNull);
      expect(d.zoom, 1.0);
    });
  });

  group('yakın çarkta sürükleme çarkın, 1×\'te sayfanın', () {
    Future<ScrollController> kur(WidgetTester tester, CarkDenetleyici d) async {
      final kaydirma = ScrollController();
      addTearDown(kaydirma.dispose);
      await tester.pumpWidget(_sar(ListView(
        controller: kaydirma,
        children: [
          ChartWheel(
              data: _natal(), size: 300, animate: false, denetleyici: d),
          const SizedBox(height: 3000),
        ],
      )));
      return kaydirma;
    }

    testWidgets('1×: dikey sürükleme sayfayı kaydırır', (tester) async {
      final d = CarkDenetleyici();
      addTearDown(d.dispose);
      final kaydirma = await kur(tester, d);
      await tester.drag(find.byType(ChartWheel), const Offset(0, -80));
      await tester.pump(const Duration(milliseconds: 400));
      expect(kaydirma.offset, greaterThan(0),
          reason: 'yakınlaştırılmamış çark sayfanın kaydırmasını yutuyor');
    });

    testWidgets('yakınken dikey sürükleme çarkı gezer, sayfa yerinde',
        (tester) async {
      final d = CarkDenetleyici();
      addTearDown(d.dispose);
      final kaydirma = await kur(tester, d);
      d.yakinlastir();
      await tester.pump();
      await tester.drag(find.byType(ChartWheel), const Offset(0, -80));
      await tester.pump(const Duration(milliseconds: 400));
      expect(kaydirma.offset, 0,
          reason: 'yakın çarkı gezmek isteyen parmak sayfayı kaydırıyor');
    });
  });

  testWidgets('salt önizlemede dokunuş BEKLEMEDEN gider (çift-dokunuş yok)',
      (tester) async {
    var acildi = 0;
    await tester.pumpWidget(_sar(ChartWheel(
        data: _natal(),
        size: 300,
        animate: false,
        interactive: false,
        onTap: () => acildi++)));
    await tester.tap(find.byType(ChartWheel));
    // Hiç süre ilerletilmeden: çift-dokunuş tanıyıcısı kayıtlı olsaydı
    // tekli dokunuş zaman aşımını (300 ms) beklerdi.
    expect(acildi, 1);
  });

  group('düz koyu zemin', () {
    test('zeminli statik katmanın göbeği plaka renginde, zeminsiz şeffaf',
        () async {
      final layout = WheelLayout.compute(const Size(200, 200), _natal());
      Object? hata;
      late List<int> zeminli, zeminsiz, kose;
      // GoogleFonts sızıntısı (chart_wheel_test emsali) yalnız yutulur.
      await runZonedGuarded(() async {
        try {
          final plakali = recordStaticLayer(layout, GlyphTextCache(),
              zemin: kCarkZemini);
          zeminli = await _piksel(plakali, 200, layout.center);
          // Jantın dışı (kare köşesi) plaka DEĞİL: kare değil daire.
          kose = await _piksel(plakali, 200, const Offset(1, 1));
          zeminsiz = await _piksel(
              recordStaticLayer(layout, GlyphTextCache()), 200, layout.center);
        } catch (e) {
          hata = e;
        }
      }, (e, s) {});
      expect(hata, isNull);
      expect(zeminli, [
        (kCarkZemini.r * 255).round(),
        (kCarkZemini.g * 255).round(),
        (kCarkZemini.b * 255).round(),
        255,
      ]);
      expect(zeminsiz[3], 0, reason: 'varsayılan çark plaka çiziyor');
      expect(kose[3], 0, reason: 'plaka jantın dışına taşıyor');
    });

    test('varsayılan KAPALI: paylaşım kartının görüntüsü değişmez', () {
      expect(ChartWheel(data: _natal(), size: 300).zemin, isFalse);
    });
  });
}
