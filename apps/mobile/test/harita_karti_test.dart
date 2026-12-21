// Atlas harita kartı (2026-12-21) — GERÇEK AĞAÇ bekçileri.
//
// Sahibin üç şikâyetinin karşılığı burada ölçülür: (1) "ne olduğunu,
// tıklanınca ne çıkacağını bilmiyoruz" → kartın TEK fiili görünür bir
// "İncele" hapı ve dokunuş o görünümün İnceleme'sini açar; gömülü çark
// salt önizleme. (2) "sağa sola kaydırarak diğerine gidebilir" → kaydırma
// görünümü değiştirir, sekme ve not onu izler; sekmeye dokunmak da sayfayı
// sürer ve hareket azaltmada ATLAR (`animateToPage` sıfırı reddeder).
// (3) "flu" → çark düz koyu zeminde (`zemin: true`).
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:rytho/core/providers.dart';
import 'package:rytho/features/atlas/chart_inspector_screen.dart';
import 'package:rytho/features/atlas/harita_karti.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/widgets/chart/chart_wheel.dart';

final _tr = AppLocalizationsTr();

Map<String, dynamic> _natal({bool saatli = true}) => {
      'points': [
        {'name': 'Sun', 'name_local': 'Güneş', 'abs_position': 10.0,
          'sign': 'aries', 'position': 10.0},
        {'name': 'Moon', 'name_local': 'Ay', 'abs_position': 95.0,
          'sign': 'cancer', 'position': 5.0},
        {'name': 'Saturn', 'name_local': 'Satürn', 'abs_position': 190.0,
          'sign': 'libra', 'position': 10.0},
      ],
      'houses': saatli
          ? [
              for (var i = 0; i < 12; i++)
                {'house': i + 1, 'abs_position': (i * 30.0) % 360},
            ]
          : <Map<String, dynamic>>[],
      'aspects': <Map<String, dynamic>>[],
    };

final _gokyuzu = <String, dynamic>{
  'planets': [
    {'name': 'Sun', 'name_local': 'Güneş', 'longitude': 197.2,
      'sign': 'libra', 'degree_in_sign': 17.2},
    {'name': 'Moon', 'name_local': 'Ay', 'longitude': 40.5,
      'sign': 'taurus', 'degree_in_sign': 10.5},
  ],
  'aspects': <Map<String, dynamic>>[],
};

final _transit = <String, dynamic>{
  'transiting_points': [
    {'name': 'Jupiter', 'name_local': 'Jüpiter', 'abs_position': 40.0,
      'sign': 'taurus', 'position': 10.0},
  ],
  'aspects_to_natal': <Map<String, dynamic>>[],
};

/// İtilen rotaları biriktirir; rota KURULMADAN incelenir (İnceleme'nin
/// natal kipi profil/Firebase ister — burada ölçülen yalnız NEREYE gittiği).
class _Gozcu extends NavigatorObserver {
  final itilenler = <Route<dynamic>>[];
  @override
  void didPush(Route<dynamic> route, Route<dynamic>? previousRoute) =>
      itilenler.add(route);
}

Future<_Gozcu> _kur(
  WidgetTester tester, {
  Map<String, dynamic>? chart,
  int baslangic = 0,
  ValueChanged<int>? degisti,
  bool hareketsiz = true,
  double genislik = 400,
  double olcek = 1.0,
}) async {
  tester.view.physicalSize = Size(genislik * 3, 1400 * 3);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final gozcu = _Gozcu();
  await tester.pumpWidget(ProviderScope(
    overrides: [
      skyNowProvider.overrideWith((ref) async => _gokyuzu),
      transitsProvider.overrideWith((ref) async => _transit),
    ],
    child: MaterialApp(
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      supportedLocales: AppLocalizations.supportedLocales,
      locale: const Locale('tr'),
      theme: buildRythoTheme(),
      navigatorObservers: [gozcu],
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(
          textScaler: TextScaler.linear(olcek),
          disableAnimations: hareketsiz,
        ),
        child: child!,
      ),
      // Atlas'taki gibi dikey kaydırılan bir listede: yatay sayfa
      // kaydırması dikey kaydırmayla birlikte yaşamalı.
      home: Scaffold(
        body: ListView(children: [
          HaritaKarti(
            chart: chart ?? _natal(),
            baslangic: baslangic,
            gorunumDegisti: degisti,
          ),
          // Görünümden uzun: dikey kaydırılacak bir şey olsun.
          const SizedBox(height: 3000),
        ]),
      ),
    ),
  ));
  await tester.pump();
  await tester.pump();
  return gozcu;
}

PageController _sayfa(WidgetTester tester) =>
    tester.widget<PageView>(find.byType(PageView)).controller!;

/// Kaydırma bitene kadar (fırlatma benzetimi süreye bağlı, hareket
/// azaltmadan bağımsız).
Future<void> _yerles(WidgetTester tester) async {
  for (var i = 0; i < 12; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}

void main() {
  GoogleFonts.config.allowRuntimeFetching = false;

  group('sekmeler', () {
    testWidgets('üç sekme ekran okuyucuya düğme; yalnız açık olan seçili',
        (tester) async {
      final semantik = tester.ensureSemantics();
      await _kur(tester);
      expect(
          tester.getSemantics(find.bySemanticsLabel(_tr.atlasWheelNatal)),
          isSemantics(
              isButton: true,
              isSelected: true,
              hasTapAction: true,
              label: _tr.atlasWheelNatal));
      for (final ad in [_tr.atlasWheelSky, _tr.atlasWheelBiwheel]) {
        expect(tester.getSemantics(find.bySemanticsLabel(ad)),
            isSemantics(isButton: true, isSelected: false, label: ad),
            reason: '$ad seçili duyuruluyor');
      }
      // Etiket iki kez okunmaz (Semantics düğümü + çıplak Text).
      expect(find.bySemanticsLabel(_tr.atlasWheelSky), findsOneWidget);
      semantik.dispose();
    });

    testWidgets('sekmeye dokunmak sayfayı sürer — hareket azaltmada ATLAR',
        (tester) async {
      final degisimler = <int>[];
      await _kur(tester, hareketsiz: true, degisti: degisimler.add);
      await tester.tap(find.text(_tr.atlasWheelBiwheel));
      // TEK kare: hareket azaltmada kaydırma animasyonu yok, sayfa anında
      // yerinde. `animateToPage(Duration.zero)` assert ile düşerdi.
      await tester.pump();
      expect(tester.takeException(), isNull);
      expect(_sayfa(tester).page, 2.0);
      expect(degisimler.last, 2);
      await tester.pump();
      expect(find.text(_tr.atlasBiwheelNote), findsOneWidget);
    });

    testWidgets('hareket açıkken sekme sayfaya kayarak gider', (tester) async {
      await _kur(tester, hareketsiz: false);
      await tester.tap(find.text(_tr.atlasWheelSky));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      final arada = _sayfa(tester).page!;
      expect(arada, greaterThan(0.0));
      expect(arada, lessThan(1.0), reason: 'geçiş animasyonsuz atladı');
      await _yerles(tester);
      expect(_sayfa(tester).page, 1.0);
    });
  });

  group('kaydırma', () {
    testWidgets('sola kaydırma görünümü değiştirir; sekme ve not izler',
        (tester) async {
      final semantik = tester.ensureSemantics();
      final degisimler = <int>[];
      await _kur(tester, degisti: degisimler.add);
      expect(find.text(_tr.atlasSkyWheelNote), findsNothing);

      await tester.drag(find.byType(PageView), const Offset(-300, 0));
      await _yerles(tester);
      expect(_sayfa(tester).page, 1.0);
      expect(degisimler, [1]);
      expect(find.text(_tr.atlasSkyWheelNote), findsOneWidget);
      expect(tester.getSemantics(find.bySemanticsLabel(_tr.atlasWheelSky)),
          isSemantics(isButton: true, isSelected: true,
              label: _tr.atlasWheelSky));

      await tester.drag(find.byType(PageView), const Offset(-300, 0));
      await _yerles(tester);
      expect(_sayfa(tester).page, 2.0);
      expect(find.text(_tr.atlasBiwheelNote), findsOneWidget);
      semantik.dispose();
    });

    testWidgets('dikey sürükleme SAYFAYI kaydırır, çark sayfası değişmez',
        (tester) async {
      await _kur(tester);
      final liste = tester.state<ScrollableState>(find
          .ancestor(
              of: find.byType(HaritaKarti), matching: find.byType(Scrollable))
          .first);
      await tester.drag(find.byType(PageView), const Offset(0, -120));
      await _yerles(tester);
      expect(liste.position.pixels, greaterThan(0));
      expect(_sayfa(tester).page, 0.0);
    });

    testWidgets('kart yeniden kurulunca son görünümde açılır', (tester) async {
      await _kur(tester, baslangic: 2);
      expect(_sayfa(tester).page, 2.0);
      expect(find.text(_tr.atlasBiwheelNote), findsOneWidget);
    });
  });

  group('tek fiil: İncele', () {
    testWidgets('gömülü çark SALT ÖNİZLEME ve düz zeminli', (tester) async {
      await _kur(tester);
      final cark = tester.widget<ChartWheel>(find.byType(ChartWheel));
      expect(cark.onTap, isNotNull);
      expect(cark.onPlanetTap, isNull,
          reason: 'gezegen alt-sayfası Atlas\'ta geri gelmiş — iki fiil');
      expect(cark.onAspectTap, isNull);
      expect(cark.interactive, isFalse,
          reason: 'pinch sayfa kaydırmasıyla yarışır');
      expect(cark.zemin, isTrue, reason: 'çark kalkık yüzeyde — flu');
    });

    testWidgets('hap görünür, ekran okuyucuda tam ad', (tester) async {
      final semantik = tester.ensureSemantics();
      await _kur(tester);
      expect(find.text(_tr.chartInspectAction), findsOneWidget);
      expect(
          tester.getSemantics(find.bySemanticsLabel(_tr.chartExpandTooltip)),
          isSemantics(isButton: true, hasTapAction: true,
              label: _tr.chartExpandTooltip));
      semantik.dispose();
    });

    for (final (sayfa, kip) in const [
      (0, ChartInspectorMode.natal),
      (1, ChartInspectorMode.sky),
      (2, ChartInspectorMode.biwheel),
    ]) {
      testWidgets('görünüm $sayfa: hap da çark da $kip açar', (tester) async {
        final gozcu = await _kur(tester, baslangic: sayfa);
        await tester.pump();

        await tester.tap(find.text(_tr.chartInspectAction));
        final rota = gozcu.itilenler.last as MaterialPageRoute<dynamic>;
        final ekran = rota.builder(tester.element(find.byType(HaritaKarti)))
            as ChartInspectorScreen;
        expect(ekran.mode, kip);

        // Çarkın kendi dokunuşu AYNI yere: geri çağrı doğrudan (jest →
        // onTap sözleşmesi cark_onizleme_sozlesme_test'te).
        tester.widget<ChartWheel>(find.byType(ChartWheel)).onTap!();
        final rota2 = gozcu.itilenler.last as MaterialPageRoute<dynamic>;
        expect(
            (rota2.builder(tester.element(find.byType(HaritaKarti)))
                    as ChartInspectorScreen)
                .mode,
            kip);
        // İtilen rotalar KURULMADAN ağaç sökülür (natal kip profil ister).
        await tester.pumpWidget(const SizedBox.shrink());
      });
    }
  });

  group('not', () {
    testWidgets('saatli natalde not yok; saatsizde "evler çizilmedi"',
        (tester) async {
      await _kur(tester);
      expect(find.text(_tr.atlasHourUnknownWheelNote), findsNothing);
      await tester.pumpWidget(const SizedBox.shrink());
      await _kur(tester, chart: _natal(saatli: false));
      expect(find.text(_tr.atlasHourUnknownWheelNote), findsOneWidget);
    });
  });

  testWidgets('320 dp × 1,3: üç görünümde de taşma yok', (tester) async {
    await _kur(tester, genislik: 320, olcek: 1.3);
    expect(tester.takeException(), isNull, reason: 'Haritam taşıyor');
    for (var i = 1; i <= 2; i++) {
      await tester
          .tap(find.text(i == 1 ? _tr.atlasWheelSky : _tr.atlasWheelBiwheel));
      await tester.pump();
      await tester.pump();
      expect(tester.takeException(), isNull, reason: 'görünüm $i taşıyor');
    }
  });
}
