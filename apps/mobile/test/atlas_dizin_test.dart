// D6 bekçileri — Atlas dizini: bölüm rayları (2026-12-19; önce 2×2
// kehanet ızgarası + alt alta satırlar), tek liste satırı (tam rapor),
// tek kilit rozeti, tek paywall kapısı, dizin sonunda sohbet kapısı.
//
// Ölçülen hâl: dört karo tek satırda ~80 dp genişlikteydi ve başlıklar
// "…" ile kırpılıyordu (design-system §9b: başlıkta ellipsis yok); kilit
// bir karoda çıplak gri ikon, satırda `🔒` emojisi; paywall iki yerden düz
// `MaterialPageRoute(fullscreenDialog: true)` ile açılıyordu (kaynak
// etiketi ve özellik taşınmıyordu).
import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/providers.dart';
import 'package:rytho/features/atlas/atlas_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/main.dart' show kMaxTextScale;
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/theme/rytho_tokens.dart' show RythoSpace;
import 'package:rytho/widgets/atlas_widgets.dart' show RythoyaSor;
import 'package:rytho/widgets/liste_satiri.dart';
import 'package:rytho/widgets/rytho_ikon.dart';
import 'package:rytho/features/paywall/kilit_rozeti.dart';

final _tr = AppLocalizationsTr();

String _yorumsuz(String yol) => File(yol)
    .readAsStringSync()
    .replaceAll('\r\n', '\n')
    .split('\n')
    .where((s) => !s.trimLeft().startsWith('//'))
    .join('\n');

/// Atlas'ı dar ekranda (320 dp × `kMaxTextScale`) uzun bir yüzeye kurar.
///
/// Harita BOŞ natal yük (nokta/ev/açı yok): çark boş çizilir, dizin
/// tamamen kurulur. Gökyüzü sağlayıcısı HİÇ dönmez (bölüm `loading`
/// dalında boş); abonelik açık, natal rapor `null` (kilitli satır).
Future<void> _darAtlas(WidgetTester tester, {required bool abone}) async {
  tester.view.physicalSize = const Size(320, 2600);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  final hal = abone ? PlusHali.abone : PlusHali.aboneDegil;
  await tester.pumpWidget(ProviderScope(
    overrides: [
      natalChartProvider.overrideWith((ref) async => <String, dynamic>{
            'points': <Map<String, dynamic>>[],
            'houses': <Map<String, dynamic>>[],
            'aspects': <Map<String, dynamic>>[],
          }),
      skyNowProvider
          .overrideWith((ref) => Completer<Map<String, dynamic>>().future),
      aboneHaliProvider.overrideWithValue(hal),
      raporKapisiProvider.overrideWithValue(hal),
      natalReportProvider.overrideWith((ref) async => null),
    ],
    child: MaterialApp(
      locale: const Locale('tr'),
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      supportedLocales: AppLocalizations.supportedLocales,
      theme: buildRythoTheme(),
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(
            textScaler: const TextScaler.linear(kMaxTextScale),
            disableAnimations: true),
        child: child!,
      ),
      home: const AtlasScreen(),
    ),
  ));
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 1500));
  await tester.pump(const Duration(milliseconds: 1500));
}

void main() {
  group('gerçek ağaç — 320 dp × 1,3', () {
    testWidgets('dizin taşmaz; bölümler rayda; dizin sonu Rytho\'ya sor', (
      tester,
    ) async {
      await _darAtlas(tester, abone: true);
      expect(tester.takeException(), isNull, reason: 'dar ekranda taşma');

      // Liste satırı yalnız tam rapor: bana dair ve zaman karoya geçti,
      // tam rapor rayın ALTINDA tam genişlik kaldı (sahip kararı K2).
      expect(find.byType(ListeSatiri), findsOneWidget);

      // Kehanet karoları TEK satırda, soldan sağa katalog sırasıyla.
      Offset ust(String metin) => tester.getTopLeft(find.text(metin));
      final yuz = ust(_tr.faceReadingTitle);
      final iching = ust(_tr.iChing);
      final bazi = ust(_tr.baZi);
      final kapi = ust(_tr.birthHexagram).dy;
      expect(
        [iching.dy, bazi.dy, kapi],
        everyElement(yuz.dy),
        reason: 'kehanet karoları tek rayda değil',
      );
      expect(
        yuz.dx < iching.dx && iching.dx < bazi.dx,
        isTrue,
        reason: 'karolar soldan sağa dizilmiyor',
      );

      // Bana dair: üç karo tek satır; tam rapor satırı rayın altında.
      final kisilik = ust(_tr.atlasTraits);
      final gezegen = ust(_tr.atlasPlanetPositions);
      expect(gezegen.dy, kisilik.dy);
      expect(gezegen.dx, greaterThan(kisilik.dx));
      expect(
        ust(_tr.atlasFullReport).dy,
        greaterThan(kisilik.dy),
        reason: 'tam rapor rayın altında değil',
      );
      // Abone: "derin okuma Rytho+ ile açılır" notu YOK (K3).
      expect(find.text(_tr.atlasFreeChartNote), findsNothing);

      // Dizinin sonunda sohbet kapısı, tohumu Atlas'ın kendi anahtarı.
      final sor = find.byType(RythoyaSor);
      expect(sor, findsOneWidget);
      expect(tester.getTopLeft(sor).dy, greaterThan(kapi),
          reason: 'sohbet kapısı dizinin sonunda değil');
      // Hap kenara yapışmaz ve ekranı boydan boya kaplamaz (liste çocuğu
      // olarak doğrudan konunca 320 px'e geriliyordu — simülatörde
      // görüldü 2026-12-20).
      expect(tester.getTopLeft(sor).dx, RythoSpace.lg);
      expect(tester.getSize(sor).width, lessThan(320 - 2 * RythoSpace.lg));
    });

    testWidgets('abone değil: Plus karoları kilitli, kilit TEK rozet; '
        'ücretsiz harita notu görünür', (tester) async {
      await _darAtlas(tester, abone: false);
      expect(tester.takeException(), isNull);
      // Kilit: Rytho'nun Plus kilidi çizimi. Dört kehanet karosu + iki
      // zaman karosu (K3) altın diskli rozette (`KilitRozeti`, 6); kilitli
      // tam rapor satırı `ListeSatiri`nin çıplak çiziminde (1) = 7 kilit;
      // `🔒` emojisi hiç yok. Bana dair'in üç karosu ücretsiz: kilitsiz.
      expect(find.byType(KilitRozeti), findsNWidgets(6));
      expect(
          find.byWidgetPredicate(
              (w) => w is RythoIkonu && w.ikon == RythoIkon.plusKilidi),
          findsNWidgets(7));
      expect(find.text('🔒'), findsNothing);
      expect(find.text(_tr.atlasFreeChartNote), findsOneWidget);
    });
  });

  group('kaynak', () {
    final k = _yorumsuz('lib/features/atlas/atlas_screen.dart');

    test('paywall yalnız acPaywall ile; kaynak ve özellik taşınır', () {
      expect(k, isNot(contains('PaywallScreen(')),
          reason: 'paywall doğrudan itiliyor; kaynak etiketi kaybolur');
      expect(k, isNot(contains('fullscreenDialog')));
      expect(k, contains('kaynak: PaywallKaynak.atlasRapor'));
      expect(k, contains('kaynak: PaywallKaynak.atlasKaro'));
      expect(k, contains('ozellik: PlusOzellik.natal'));
    });

    test('liste satırı, segment ve kilit tek bileşenden', () {
      expect(k, isNot(contains('class _AtlasRow')));
      expect(k, contains('ListeSatiri('));
      expect(k, isNot(contains('class _WheelSegment')));
      expect(k, contains('GlassSegments('));
      expect(k, contains('KilitRozeti(kucuk: true)'));
      expect(k, isNot(contains('Icons.lock_rounded')),
          reason: 'çıplak kilit ikonu geri gelmiş');
      expect(k, isNot(contains("'🔒'")));
    });

    test('karo başlığında ellipsis YOK, satır tavanı da YOK', () {
      // Raydaki karolar eşit boyda (en uzunun boyu): başlık sarar, hiçbir
      // satır sayısında kırpılmaz.
      expect(k, isNot(contains('class _DivinationTile')));
      final karo = k.substring(k.indexOf('class _DizinKarosu'));
      expect(karo, contains('Text(title, style: RythoType.cardTitle)'));
      // Başlık satırı yukarıda birebir (ellipsis yok); alt yazıda ellipsis
      // meşru (ListeSatiri ile aynı). Tek satıra düşüş iki yerde de yasak.
      expect(karo, isNot(contains('maxLines: 1')));
    });

    test('kehanet karoları dizin rayında, karo emojisi katalogdan', () {
      final govde = k.substring(k.indexOf('class _DivinationRow'));
      expect(
        govde,
        contains('duzen: KartRayiDuzeni.dizin'),
        reason: 'kehanet karoları ortak raydan çıkmış',
      );
      expect(
        govde,
        isNot(contains('IntrinsicHeight(')),
        reason: 'elle kurulmuş ızgara geri gelmiş; eşit boy rayın işi',
      );
      expect(
        govde,
        isNot(contains("emoji: '")),
        reason: 'karo emojisi elle yazılmış; katalogla ayrışır',
      );
      expect(govde, contains('ozellik: PlusOzellik.face'));
    });

    test('Plus karosunun çizimi KENDİ özelliğinin katalog çizimi', () {
      // Emoji döneminde karo ile katalog ayrışmıştı (`☯` / `☯️`). Çizim
      // katalogdan okunur VE okunan üye karonun bedel/kapı özelliğiyle
      // aynıdır — biri yüz karosuna BaZi çizimini koyarsa kırmızı.
      final cift = RegExp(r'ikon: PlusOzellik\.(\w+)\.ikon!,\s*ozellik:'
          r'(?:\s*kapi == PlusHali\.bilinmiyor\s*\?\s*null\s*:)?'
          r'\s*PlusOzellik\.(\w+)');
      final ciftler = cift.allMatches(k).toList();
      expect(ciftler.length, 6, reason: 'iki zaman + dört kehanet karosu');
      for (final m in ciftler) {
        expect(m.group(1), m.group(2));
      }
      expect(RegExp(r'ikon: PlusOzellik\.').allMatches(k).length, 6,
          reason: 'eşleşmeyen biçimde yazılmış bir karo çizimi var');
    });

    test('karo kalkık yüzeyde: kartlarla aynı degrade ve gölge', () {
      final karo = k.substring(k.indexOf('class _DizinKarosu'));
      expect(karo, contains('gradient: RythoColors.yuzeyDegrade'));
      expect(karo, contains('RythoColors.kartGolgesi'));
      expect(karo, isNot(contains('RythoColors.glassFill')));
    });

    test('bölüm hataları ErrorCard(onRetry)', () {
      expect(k, contains('onRetry: () => ref.invalidate(natalChartProvider)'));
      expect(k, contains('onRetry: () => ref.invalidate(skyNowProvider)'));
      expect(k, isNot(contains('EdgeInsets.all(32)')),
          reason: 'çıplak Center(Text(friendlyError)) geri gelmiş');
    });

    test('stagger kopyası yok; kademeli giriş RythoReveal', () {
      expect(k, isNot(contains('.animate(')));
      expect(k, isNot(contains('next()')));
      expect(k, contains('RythoReveal('));
    });

    test('tarih etiketi tek kaynaktan (döngü kurmadan)', () {
      // `bugununEtiketi` okuma kabında: `atlas_screen → oracle_screen →
      // bazi_tab` zinciri Atlas'a geri dönemez.
      expect(k, isNot(contains('String bugununEtiketi()')));
      expect(k, contains("show bugununEtiketi"));
    });
  });
}
