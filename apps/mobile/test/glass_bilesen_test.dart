// Cam bileşenlerin D5 genişlemeleri: `GlassPanel.tone`, `GlassSegments`
// (compact, seçimsiz hâl, semantik) ve `SkeletonList`.
//
// Üçü de ekleme: eski çağrı yerleri aynı imzayla derlenmeye devam ediyor.
// Bekçilerin işi, göç (D6) bu bileşenlere geçtiğinde kopyaların taşıdığı
// davranışın kaybolmaması — yükseltilmiş ton gerçekten `inkLighter`,
// segment ekran okuyucuya "seçili" diyor, iskelet kopyalardaki üç bloğu
// aynı boyda çiziyor.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/theme/rytho_tokens.dart';
import 'package:rytho/widgets/glass.dart';

import 'dar_ekran_test.dart' show darEkranda, tasmaYok;

/// Hareketsiz çerçeve: iskelet parıltısı sürekli animatör, `disableAnimations`
/// onu hiç kurdurmaz; ölçülen şey yerleşim ve semantik.
Widget _sar(Widget child) => MaterialApp(
      theme: buildRythoTheme(),
      home: MediaQuery(
        data: const MediaQueryData(disableAnimations: true),
        child: Scaffold(body: child),
      ),
    );

/// Kartın dekorasyonu: `GlassPanel` dolguyu `Ink` dekorasyonuna yazar.
BoxDecoration _yuzey(WidgetTester tester) => tester
    .widget<Ink>(find.descendant(
        of: find.byType(GlassPanel), matching: find.byType(Ink)))
    .decoration! as BoxDecoration;

/// Kartın zemine düşen gölgesi: `Ink`'in dışındaki kap taşır (kırpılmasın).
List<BoxShadow> _golge(WidgetTester tester) {
  final kap = tester
      .widgetList<Container>(find.descendant(
          of: find.byType(GlassPanel), matching: find.byType(Container)))
      .first;
  return (kap.decoration! as BoxDecoration).boxShadow ?? const [];
}

/// Seçili görünen segment sayısı: zemin rengi verilen `AnimatedContainer`.
int _seciliSayisi(WidgetTester tester) => tester
    .widgetList<AnimatedContainer>(find.descendant(
        of: find.byType(GlassSegments),
        matching: find.byType(AnimatedContainer)))
    .where((c) => (c.decoration as BoxDecoration?)?.color != null)
    .length;

void main() {
  group('GlassPanel.tone', () {
    testWidgets('varsayılan ton kalkık yüzey degradesi, raised ton '
        'yuzeyYuksek; ikisi de gölgeli', (tester) async {
      // Sahip (2026-12-20): kart "karanlıklar içinde karanlık"tı — #1C1326
      // %90, zeminden yalnız %6'lık konturla ayrılıyordu. Kart artık bir
      // ton açık degrade ve gölgeyle zeminden kalkıyor.
      await tester.pumpWidget(_sar(const GlassPanel(child: SizedBox())));
      expect(_yuzey(tester).gradient, RythoColors.yuzeyDegrade);
      expect(_yuzey(tester).color, isNull);
      expect(_golge(tester), contains(RythoColors.kartGolgesi));

      await tester.pumpWidget(_sar(
          const GlassPanel(tone: GlassTone.raised, child: SizedBox())));
      expect(_yuzey(tester).color, RythoColors.yuzeyYuksek,
          reason: 'kart içindeki kart OPAK: saydam dolgu altındaki kartla '
              'karışıp kaybolur');
      expect(_yuzey(tester).gradient, isNull);
    });

    testWidgets('vurgu: köşe ışığı içeriğin ALTINDA, kontur ve gölge o '
        'renkte; dokunuşu yutmaz', (tester) async {
      var dokunus = 0;
      await tester.pumpWidget(_sar(GlassPanel(
        vurgu: RythoColors.magenta,
        vurguKosesi: Alignment.topRight,
        onTap: () => dokunus++,
        child: const SizedBox(width: 200, height: 120, child: Text('içerik')),
      )));
      final isik = find.descendant(
          of: find.byType(GlassPanel),
          matching: find.byWidgetPredicate((w) =>
              w is DecoratedBox &&
              w.decoration is BoxDecoration &&
              (w.decoration as BoxDecoration).gradient is RadialGradient));
      expect(isik, findsOneWidget);
      final radyal = (tester.widget<DecoratedBox>(isik).decoration
              as BoxDecoration)
          .gradient! as RadialGradient;
      expect(radyal.center, Alignment.topRight);
      expect(radyal.colors.first.toARGB32() & 0xFFFFFF,
          RythoColors.magenta.toARGB32() & 0xFFFFFF);

      final kontur = _yuzey(tester).border! as Border;
      expect(kontur.top.color.toARGB32() & 0xFFFFFF,
          RythoColors.magenta.toARGB32() & 0xFFFFFF);
      expect(_golge(tester).first.color.toARGB32() & 0xFFFFFF,
          RythoColors.magenta.toARGB32() & 0xFFFFFF);
      expect(_golge(tester), isNot(contains(RythoColors.kartGolgesi)),
          reason: 'renkli gölge nötr gölgenin YERİNE; ikisi üst üste '
              'kartı çamurlaştırır');

      // Işık metnin altında: Stack'te içerikten ÖNCE çizilir.
      final yigin = tester.widget<Stack>(find.ancestor(
          of: isik, matching: find.byType(Stack)).first);
      expect(yigin.children.first, isA<Positioned>());

      await tester.tap(find.text('içerik'));
      expect(dokunus, 1, reason: 'ışık katmanı dokunuşu yutmamalı');
    });

    testWidgets('vurgusuz kartta köşe ışığı YOK', (tester) async {
      await tester.pumpWidget(_sar(const GlassPanel(child: SizedBox())));
      expect(
          find.descendant(
              of: find.byType(GlassPanel),
              matching: find.byWidgetPredicate((w) =>
                  w is DecoratedBox &&
                  w.decoration is BoxDecoration &&
                  (w.decoration as BoxDecoration).gradient
                      is RadialGradient)),
          findsNothing);
    });

    testWidgets('kart yarıçapı token\'dan: 16', (tester) async {
      // Üç ayrı kart yarıçapı dolaşıyordu (22/20/24); tek kaynak token.
      // 22 → 16: sahip, 2026-12-20 ("biraz fazla yuvarlak").
      const panel = GlassPanel(child: SizedBox());
      expect(panel.radius, RythoRadius.card);
      expect(RythoRadius.card, 16);
    });

    RadialGradient radyalOf(WidgetTester tester) =>
        (tester.widget<DecoratedBox>(find.descendant(
                    of: find.byType(GlassPanel),
                    matching: find.byWidgetPredicate((w) =>
                        w is DecoratedBox &&
                        w.decoration is BoxDecoration &&
                        (w.decoration as BoxDecoration).gradient
                            is RadialGradient)))
                .decoration as BoxDecoration)
            .gradient! as RadialGradient;

    testWidgets('ikinci vurgu: ışık köşede ana tonla başlar, ikinci tona '
        'geçer ve söner', (tester) async {
      await tester.pumpWidget(_sar(const GlassPanel(
        vurgu: RythoColors.gold,
        ikinciVurgu: RythoColors.amber,
        child: SizedBox(width: 200, height: 120),
      )));
      final r = radyalOf(tester);
      expect(r.colors.map((c) => c.toARGB32() & 0xFFFFFF).toList(), [
        RythoColors.gold.toARGB32() & 0xFFFFFF,
        RythoColors.amber.toARGB32() & 0xFFFFFF,
        RythoColors.amber.toARGB32() & 0xFFFFFF,
      ]);
      expect(r.colors.last.a, 0, reason: 'ışık kartın içinde sönmeli');
      expect(r.stops,
          [0, KoseIsigi.ortaDurak, KoseIsigi.sonDurak]);
    });

    testWidgets('ikinci vurgu verilmezse ışık tek renk (eski kartlar aynı)',
        (tester) async {
      await tester.pumpWidget(_sar(const GlassPanel(
        vurgu: RythoColors.magenta,
        child: SizedBox(width: 200, height: 120),
      )));
      final r = radyalOf(tester);
      expect(r.colors.map((c) => c.toARGB32() & 0xFFFFFF).toSet(),
          {RythoColors.magenta.toARGB32() & 0xFFFFFF});
    });

    testWidgets('geniş kartta ışık yarıçapı TAVANDA kalır (metne yayılmaz)',
        (tester) async {
      // Kısa kenar 400: oransal yarıçap 1,0 olsaydı ışık 248 px'e uzanır,
      // soluk alt yazı 4,5:1'in altına inerdi (`kontrast_test`).
      await tester.pumpWidget(_sar(const GlassPanel(
        vurgu: RythoColors.magenta,
        padding: EdgeInsets.zero,
        child: SizedBox(width: 600, height: 400),
      )));
      final kutu = tester.getSize(find.byType(KoseIsigi));
      final r = radyalOf(tester);
      final kisa = kutu.shortestSide;
      expect(kisa, greaterThan(KoseIsigi.yaricapTavani),
          reason: 'senaryo kurulmadı');
      expect(r.radius * kisa, closeTo(KoseIsigi.yaricapTavani, 0.5));
    });
  });

  group('GlassPanel.dikeyDoldur', () {
    // Kart rayında eylem satırı kartın DİBİNE oturmalı (`Spacer`). Panelin
    // iç sütunu `min` ve çocuğu esnek olmayan kalem olarak koyuyordu:
    // çocuk sınırsız yükseklik alıyor, `Spacer` fırlıyordu.
    Widget kart({required bool doldur}) => SizedBox(
      height: 300,
      child: GlassPanel(
        margin: EdgeInsets.zero,
        dikeyDoldur: doldur,
        child: const Column(children: [Text('üst'), Spacer(), Text('dip')]),
      ),
    );

    testWidgets('açıkken panel verilen boyu doldurur, Spacer dibe iter', (
      tester,
    ) async {
      await tester.pumpWidget(
        _sar(Align(alignment: Alignment.topCenter, child: kart(doldur: true))),
      );
      expect(tester.takeException(), isNull);
      expect(tester.getSize(find.byType(GlassPanel)).height, 300);
      final dip = tester.getBottomLeft(find.text('dip')).dy;
      // Panel 300; dip metni alt dolgunun (16) hemen üstünde.
      expect(dip, closeTo(300 - 16, 1));
    });

    testWidgets('kapalıyken (varsayılan) davranış ESKİSİ: Spacer fırlar', (
      tester,
    ) async {
      // Bayrağın gerekçesinin kendisi: kapalı hâlde aynı ağaç kurulamaz.
      // Bu test kırmızıya dönerse panel artık her zaman dolduruyordur ve
      // dikey listelerdeki her panel ekranı kaplar.
      await tester.pumpWidget(
        _sar(Align(alignment: Alignment.topCenter, child: kart(doldur: false))),
      );
      expect(tester.takeException(), isNotNull);
    });

    testWidgets('IntrinsicHeight içinde içeriği kadar ölçülür', (tester) async {
      await tester.pumpWidget(
        _sar(
          Align(
            alignment: Alignment.topCenter,
            child: IntrinsicHeight(
              child: GlassPanel(
                margin: EdgeInsets.zero,
                dikeyDoldur: true,
                child: const Column(children: [Text('üst'), Spacer()]),
              ),
            ),
          ),
        ),
      );
      expect(tester.takeException(), isNull);
      expect(
        tester.getSize(find.byType(GlassPanel)).height,
        lessThan(100),
        reason: 'raydaki kart en uzun kartın boyunu ölçemez',
      );
    });
  });

  group('GlassSegments', () {
    const etiketler = ['Giriş yap', 'Üye ol'];

    testWidgets('tam boy 42 dp, compact 36 dp', (tester) async {
      await tester.pumpWidget(
          _sar(GlassSegments(labels: etiketler, index: 0, onChanged: (_) {})));
      expect(tester.getSize(find.byType(GlassSegments)).height, 42);

      await tester.pumpWidget(_sar(GlassSegments(
          labels: etiketler, index: 0, compact: true, onChanged: (_) {})));
      expect(tester.getSize(find.byType(GlassSegments)).height, 36,
          reason: 'form içi seçici sekme çubuğunun ağırlığını taşımamalı');
    });

    testWidgets('index null: hiçbir segment seçili çizilmez', (tester) async {
      // Cinsiyet seçici ilk açılışta bir seçeneği seçili GÖSTEREMEZ —
      // kullanıcı seçmediği şeyi beyan etmiş olur.
      await tester.pumpWidget(
          _sar(GlassSegments(labels: etiketler, onChanged: (_) {})));
      expect(_seciliSayisi(tester), 0);

      await tester.pumpWidget(
          _sar(GlassSegments(labels: etiketler, index: 1, onChanged: (_) {})));
      expect(_seciliSayisi(tester), 1);
    });

    testWidgets('her segment ekran okuyucuya düğme + seçili/seçili değil der',
        (tester) async {
      final semantik = tester.ensureSemantics();
      await tester.pumpWidget(
          _sar(GlassSegments(labels: etiketler, index: 1, onChanged: (_) {})));

      expect(
          tester.getSemantics(find.bySemanticsLabel('Üye ol')),
          isSemantics(
              isButton: true,
              isSelected: true,
              hasTapAction: true,
              label: 'Üye ol'));
      expect(
          tester.getSemantics(find.bySemanticsLabel('Giriş yap')),
          isSemantics(isButton: true, isSelected: false, label: 'Giriş yap'),
          reason: 'seçili olmayan segment "seçili" diye duyulmamalı');
      // Etiket iki kez okunmaz: Semantics düğümü + çıplak Text.
      expect(find.bySemanticsLabel('Üye ol'), findsOneWidget);
      // Tutamak test GÖVDESİNDE kapatılır: `addTearDown` doğrulamadan
      // sonra koşuyor ve test "tutamak açık kaldı" diye düşüyor.
      semantik.dispose();
    });

    testWidgets('dokununca seçim değişir (compact dahil)', (tester) async {
      var secilen = -1;
      await tester.pumpWidget(_sar(GlassSegments(
          labels: etiketler,
          index: 0,
          compact: true,
          onChanged: (i) => secilen = i)));
      await tester.tap(find.text('Üye ol'));
      expect(secilen, 1);
    });

    testWidgets('seçili segment degrade/glow almaz (doktrin korunur)',
        (tester) async {
      await tester.pumpWidget(
          _sar(GlassSegments(labels: etiketler, index: 0, onChanged: (_) {})));
      final kutular = tester.widgetList<AnimatedContainer>(find.descendant(
          of: find.byType(GlassSegments),
          matching: find.byType(AnimatedContainer)));
      for (final k in kutular) {
        final d = k.decoration as BoxDecoration?;
        expect(d?.gradient, isNull, reason: 'segment durum, buton eylem');
        expect(d?.boxShadow ?? const [], isEmpty);
      }
    });

    testWidgets('320 dp × 1,3 ölçekte gerçek etiketlerle taşma yok',
        (tester) async {
      await darEkranda(
          tester, GlassSegments(labels: etiketler, index: 0, onChanged: (_) {}));
      tasmaYok(tester);
    });
  });

  group('SkeletonList', () {
    testWidgets('varsayılan üç blok: 150 / 110 / 90', (tester) async {
      // Kopyaların (solar_return, inner_calendar, birth_hexagram) ölçüsü:
      // rapor sayfalarının gerçek bölüm hacimleri, cevap gelince düzen
      // zıplamasın diye.
      await tester.pumpWidget(_sar(const SkeletonList()));
      final bloklar =
          tester.widgetList<SkeletonPanel>(find.byType(SkeletonPanel));
      expect(bloklar.map((b) => b.height).toList(), [150, 110, 90]);
    });

    testWidgets('yükseklik listesi birebir uygulanır', (tester) async {
      await tester.pumpWidget(
          _sar(const SkeletonList(heights: [64, 64, 64, 64])));
      expect(find.byType(SkeletonPanel), findsNWidgets(4));
      for (final b in tester.widgetList<SkeletonPanel>(find.byType(SkeletonPanel))) {
        expect(b.height, 64);
      }
    });

    testWidgets('alt dolgu dock payı: son blok dock\'un altında kalmaz',
        (tester) async {
      await tester.pumpWidget(_sar(const SkeletonList()));
      final liste = tester.widget<ListView>(find.byType(ListView));
      expect((liste.padding as EdgeInsets?)?.bottom, RythoSpace.dockClearance);
    });

    testWidgets('320 dp × 1,3 ölçekte taşma yok', (tester) async {
      await darEkranda(
          tester, const SizedBox(height: 500, child: SkeletonList()));
      tasmaYok(tester);
    });
  });
}
