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
import 'package:rytho/core/wallet.dart' show WalletStatus, walletProvider;
import 'package:rytho/features/paywall/ozellik_katalogu.dart';
import 'package:rytho/features/atlas/atlas_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/main.dart' show kMaxTextScale;
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/theme/rytho_tokens.dart' show RythoSpace;
import 'package:rytho/widgets/atlas_widgets.dart' show RythoyaSor;
import 'package:rytho/widgets/glass.dart' show SkeletonPanel;
import 'package:rytho/widgets/kart_rayi.dart' show KartRayi;
import 'package:rytho/widgets/liste_satiri.dart';
import 'package:rytho/widgets/nebula_widgets.dart' show Pressable;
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
Future<void> _darAtlas(
  WidgetTester tester, {
  required bool abone,
  double genislik = 320,
  double olcek = kMaxTextScale,
  Locale dil = const Locale('tr'),
  WalletStatus? cuzdan,
  PlusHali? hal,
}) async {
  tester.view.physicalSize = Size(genislik, 2600);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  hal ??= abone ? PlusHali.abone : PlusHali.aboneDegil;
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
      if (cuzdan != null) walletProvider.overrideWith((_) async => cuzdan),
    ],
    child: MaterialApp(
      locale: dil,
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
            textScaler: TextScaler.linear(olcek),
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
      // Konum KARONUN kendisinden (metni taşıyan en yakın `Pressable`):
      // 2026-12-21'den beri başlık karonun DİBİNE yaslı ve iki satıra saran
      // başlık ("Doğum Heksagramı") komşusundan daha yukarıda başlar —
      // başlığın tepesi artık karonun yerini söylemiyor.
      Offset ust(String metin) => tester.getTopLeft(find
          .ancestor(of: find.text(metin), matching: find.byType(Pressable))
          .first);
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

    // İnceleme (2026-12-20): 56 pt'lik amblem gelince karonun üst satırı
    // (amblem + bedel + kilit) dar karoda taşıyordu — 360 dp'de 8 px, EN'de
    // 21 px. Testler cüzdanı yüklemediği için bedel rozeti hiç çizilmiyor
    // ve kusur görünmüyordu; burada bedeller GERÇEKTEN çizili.
    final cuzdan = WalletStatus(
      allowance: 0,
      purchased: 0,
      monthlyAllowance: 100,
      // İki haneli bedel: bugünkü 2 ve 5'ten geniş, pay bırakır.
      costs: {
        for (final o in PlusOzellik.values)
          if (o.sunucuAdi != null) o.sunucuAdi!: 15,
      },
    );
    for (final (genislik, olcek, dil) in [
      (320.0, kMaxTextScale, const Locale('tr')),
      (320.0, kMaxTextScale, const Locale('en')),
      (360.0, 1.0, const Locale('en')),
      (390.0, 1.0, const Locale('en')),
    ]) {
      testWidgets('bedel + kilit karoda TAŞMAZ: $genislik dp × $olcek, '
          '${dil.languageCode}', (tester) async {
        await _darAtlas(
          tester,
          abone: false,
          genislik: genislik,
          olcek: olcek,
          dil: dil,
          cuzdan: cuzdan,
        );
        expect(tester.takeException(), isNull, reason: 'karo taşıyor');
        expect(find.textContaining('15'), findsWidgets,
            reason: 'senaryo kurulmadı: bedel rozeti çizilmedi');
        expect(find.byType(KilitRozeti), findsNWidgets(6));
      });
    }

    for (final olcek in [1.0, kMaxTextScale]) {
      testWidgets('abonelik cevabı gelince "Diğer sistemler" rayı ZIPLAMAZ '
          '(× $olcek)', (tester) async {
        // İnceleme (2026-12-20): sabit 100 px'lik iskelet gerçek karonun
        // 155 px'ine zıplıyordu (1,3 ölçekte 191,8).
        Future<double> rayBoyu(PlusHali hal) async {
          await _darAtlas(tester,
              abone: false, hal: hal, genislik: 390, olcek: olcek);
          return tester
              .getSize(find.ancestor(
                of: find.text(_tr.atlasSectionOther),
                matching: find.byType(KartRayi),
              ))
              .height;
        }

        final iskelet = await rayBoyu(PlusHali.bilinmiyor);
        expect(find.byType(SkeletonPanel), findsWidgets,
            reason: 'senaryo kurulmadı: iskelet çizilmedi');
        // Görünmez karo ekran okuyucuya hüküm söylemez, dokunuş almaz.
        // Alt dize: karo semantiği birleşik (başlık + alt yazı + kilit),
        // tam eşleşme gerçek karoda da hiçbir şey bulmazdı.
        final yuzSemantigi =
            find.bySemanticsLabel(RegExp(RegExp.escape(_tr.faceReadingTitle)));
        expect(yuzSemantigi, findsNothing);
        await tester.tap(find.text(_tr.faceReadingTitle),
            warnIfMissed: false);
        await tester.pump();
        await tester.pump(const Duration(seconds: 1));
        expect(
          tester.state<NavigatorState>(find.byType(Navigator)).canPop(),
          isFalse,
          reason: 'cevap yokken karoya dokunuş bir sayfa açtı',
        );
        expect(tester.takeException(), isNull);
        final gercek = await rayBoyu(PlusHali.aboneDegil);
        expect(find.byType(SkeletonPanel), findsNothing);
        expect(yuzSemantigi, findsWidgets,
            reason: 'arama gerçek karoyu da bulmuyor: yokluk denetimi kör');
        expect(gercek, iskelet);
      });
    }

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
      // Görünüm seçici 2026-12-21'de `GlassSegments`ten çarkın sayfalarına
      // bağlı sekme şeridine geçti (sahip: kaydırarak da değişsin); şerit
      // `harita_karti.dart`ta, davranışı harita_karti_test'te. Burada
      // tutulan: kartın kendi kopyası Atlas'ta yeniden doğmasın.
      expect(k, contains('HaritaKarti('));
      expect(k, isNot(contains('ChartWheel(')),
          reason: 'çark Atlas\'ta kartın dışında ikinci kez kurulmuş');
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

    test('Plus karosunun amblemi KENDİ özelliğinin katalog teması', () {
      // Emoji döneminde karo ile katalog ayrışmıştı (`☯` / `☯️`). Çizim
      // (2026-12-20'den beri amblem + köşe ışığı) katalogdan okunur VE
      // okunan üye karonun bedel/kapı özelliğiyle aynıdır — biri yüz
      // karosuna BaZi amblemini koyarsa kırmızı.
      final cift = RegExp(r'tema: PlusOzellik\.(\w+)\.kartTemasi!,\s*ozellik:'
          r'(?:\s*kapi == PlusHali\.bilinmiyor\s*\?\s*null\s*:)?'
          r'\s*PlusOzellik\.(\w+)');
      final ciftler = cift.allMatches(k).toList();
      expect(ciftler.length, 6, reason: 'iki zaman + dört kehanet karosu');
      for (final m in ciftler) {
        expect(m.group(1), m.group(2));
      }
      expect(RegExp(r'tema: PlusOzellik\.').allMatches(k).length, 6,
          reason: 'eşleşmeyen biçimde yazılmış bir karo çizimi var');
      expect(k, isNot(contains('ikon: PlusOzellik.')),
          reason: 'karo yeniden ikona dönmüş; amblem katalogdan okunmalı');
    });

    test('ray başlıklarında gösterge sağa SABİT (sagdaSabit)', () {
      // Varsayılan `SectionHeader` sığmayan eki alt satıra, SOLA indirir;
      // ray göstergesi orada başlıktan kopuk görünüyordu (inceleme
      // 2026-12-20). Üç rayın üçü de sabit yolu kullanmalı.
      final gostergeli =
          RegExp(r'SectionHeader\([^;]*?trailing: g\b[^)]*\)').allMatches(k);
      expect(gostergeli.length, 3, reason: 'üç ray başlığı');
      for (final m in gostergeli) {
        expect(m.group(0), contains('sagdaSabit: true'), reason: m.group(0));
      }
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
