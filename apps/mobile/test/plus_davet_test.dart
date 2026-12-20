// Rytho+ daveti, başlık hapı ve teklif AKIŞI bekçileri (D2).
//
// En ağır hata ABONEYE TEKLİF; teklif önerisi §10.1'in beş kilidinin
// her birinin burada (ya da `plus_teklif_karar_test`te) ayrı bekçisi var:
//   1. bilinmiyor = hiçbir şey   → karar tablosu + "taze okuma okunamadı"
//                                  + başlık hapı (sky_hiyerarsi_test)
//   2. göstermeden önce TAZE okuma → "taze cevap abone" akış testi
//   3. 7 günlük satın alma damgası + süreç bayrağı → PaywallScreen testleri
//   4. sayfa açıkken abone olunca kapanır → davet sayfası testi
//   5. tek sınıflandırıcı        → kaynak bekçisi (`.active` yok)
//
// `Purchases`, Firebase ve mağaza bu dosyada hiç çağrılmaz: kitle doğrudan
// değerle, abonelik ve paketler dikişlerle verilir.
import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/legacy.dart' show StateProvider;
// `Override` flutter_riverpod 3'te misc.dart'tan geliyor.
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:purchases_flutter/purchases_flutter.dart';
import 'package:rytho/core/analytics.dart';
import 'package:rytho/core/api.dart' show apiProvider;
import 'package:rytho/core/discovery.dart' show kDiscoveryStateKey;
import 'package:rytho/core/gun_donumu.dart' show gunAnahtari;
import 'package:rytho/core/notifications.dart'
    show IzinSonucu, ensureNotificationPermissionAsked;
import 'package:rytho/core/oturum.dart';
import 'package:rytho/core/plus_teklif.dart';
import 'package:rytho/core/providers.dart' show PlusHali, profileProvider;
import 'package:rytho/core/sound.dart';
import 'package:rytho/core/subscription.dart';
import 'package:rytho/core/wallet.dart';
import 'package:rytho/features/paywall/paywall_acilis.dart';
import 'package:rytho/features/paywall/paywall_screen.dart';
import 'package:rytho/features/paywall/plus_davet.dart';
import 'package:rytho/features/shell/app_shell.dart' show shellTabProvider;
import 'package:rytho/features/sky/sky_screen.dart'
    show SkyScreen, teklifEkraniUygun;
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/main.dart' show kMaxTextScale;
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/widgets/atlas_widgets.dart' show GoldButton;
import 'package:rytho/widgets/fade_through_route.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'dar_ekran_test.dart' show tasmaYok;
import 'sky_hiyerarsi_test.dart' show skyOverrides, skyPump;

AppLocalizations _tr() => lookupAppLocalizations(const Locale('tr'));

/// Testin elle değiştirdiği kitle — sınıflandırıcının yerine geçer.
final _kitle =
    StateProvider<PlusTeklifKitlesi>((_) => PlusTeklifKitlesi.ucretsiz);

/// `/billing/status`a giden istekleri sayan sahte HTTP katmanı — Gökyüzü
/// bağlantısının TAZE okumayı gerçekten `apiProvider` üstünden yaptığını
/// ölçer.
class _SahteAdapter implements HttpClientAdapter {
  final yollar = <String>[];

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    yollar.add(options.path);
    return ResponseBody.fromString('{"active": false}', 200, headers: {
      Headers.contentTypeHeader: [Headers.jsonContentType],
    });
  }

  @override
  void close({bool force = false}) {}
}

class _RotaGozcusu extends NavigatorObserver {
  final itilenler = <Route<dynamic>>[];

  @override
  void didPush(Route<dynamic> route, Route<dynamic>? previousRoute) =>
      itilenler.add(route);
}

/// İtilen rotanın SAYFASI — monte edilmeden (paywall_acilis_test deseni).
Widget _sayfa(Route<dynamic> rota, BuildContext context) => switch (rota) {
      final MaterialPageRoute<dynamic> r => r.builder(context),
      final PageRouteBuilder<dynamic> r => r.pageBuilder(
          context, kAlwaysCompleteAnimation, kAlwaysDismissedAnimation),
      _ => throw StateError('beklenmeyen rota: ${rota.runtimeType}'),
    };

/// Paywall'ın kendisi gerçekten çizilirse (tanıtım akışı) mağaza dikişi.
const _kPaket = Package(
  r'$rc_monthly',
  PackageType.monthly,
  StoreProduct('rytho_plus_monthly', 'aylık', 'Aylık', 149.99, '₺149,99',
      'TRY'),
  PresentedOfferingContext('default', null, null),
);

/// Bugün öğle; [gunOnce] yerel gün anahtarı.
final _simdi = DateTime(2026, 12, 14, 12);
String gunOnce(int n) {
  final g = DateTime(_simdi.year, _simdi.month, _simdi.day - n);
  return '${g.year.toString().padLeft(4, '0')}-'
      '${g.month.toString().padLeft(2, '0')}-'
      '${g.day.toString().padLeft(2, '0')}';
}

/// Uygulamayı kurar; `home` gövdesindeki [Consumer] ref ve bağlamı verir.
class _Kurulum {
  _Kurulum(this.kap, this.gozcu);
  final ProviderContainer kap;
  final _RotaGozcusu gozcu;
  late WidgetRef ref;
  late BuildContext context;
}

Future<_Kurulum> _kur(
  WidgetTester tester, {
  PlusTeklifKitlesi kitle = PlusTeklifKitlesi.ucretsiz,
  Map<String, dynamic> profil = const {'sunSign': 'leo'},
  List<Override> ek = const [],
  double genislik = 400,
}) async {
  tester.view.physicalSize = Size(genislik * 2, 1800 * 2);
  tester.view.devicePixelRatio = 2;
  addTearDown(tester.view.reset);
  final kap = ProviderContainer(
    retry: (_, _) => null,
    overrides: [
      plusTeklifKitlesiProvider.overrideWith((ref) => ref.watch(_kitle)),
      profileProvider.overrideWith((ref) => Stream.value(profil)),
      teklifUidProvider.overrideWithValue('u1'),
      offeringsProvider.overrideWith((_) async => [_kPaket]),
      walletProvider.overrideWith((_) async => WalletStatus.unknown),
      ...ek,
    ],
  );
  addTearDown(kap.dispose);
  kap.read(_kitle.notifier).state = kitle;
  final k = _Kurulum(kap, _RotaGozcusu());
  await tester.pumpWidget(UncontrolledProviderScope(
    container: kap,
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
      navigatorObservers: [k.gozcu],
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(disableAnimations: true),
        child: child!,
      ),
      home: Scaffold(
        body: Consumer(builder: (context, ref, _) {
          k.ref = ref;
          k.context = context;
          return const SizedBox.expand();
        }),
      ),
    ),
  ));
  await tester.pump();
  return k;
}

/// Alt sayfanın giriş/çıkış geçişi bitsin (`pumpAndSettle` değil: paywall
/// çizilirse yıldız alanı sonsuz döner).
Future<void> _gecis(WidgetTester tester) async {
  for (var i = 0; i < 6; i++) {
    await tester.pump(const Duration(milliseconds: 150));
  }
}

List<String> _sayfaMetinleri(WidgetTester tester) => tester
    .widgetList<Text>(find.descendant(
        of: find.byType(PlusDavetSayfasi), matching: find.byType(Text)))
    .map((t) => t.data ?? t.textSpan?.toPlainText() ?? '')
    .toList();

String _yorumsuz(String yol) => File(yol)
    .readAsStringSync()
    .replaceAll('\r\n', '\n')
    .split('\n')
    .where((s) => !s.trimLeft().startsWith('//'))
    .join('\n');

Map<String, dynamic> _arb(String dil) =>
    jsonDecode(File('lib/l10n/app_$dil.arb').readAsStringSync())
        as Map<String, dynamic>;

/// Teklif yüzeylerinin kullanıcıya görünen ARB anahtarları.
bool _teklifAnahtari(String k) =>
    k.startsWith('plusInvite') ||
    k.startsWith('plusPill') ||
    k == 'personalReadingLockedBodyWithSignNoTime';

// ---------------------------------------------------------------------------
// Yasak dil — `\b` + KAPALI ek listesi (CLAUDE.md §5: alt dize eşleşmesi
// "iliş**kimde**"ye takılır). Kök + izinli ekler; ek listesi açık uçlu
// değil, yani "indirmek" "indirim"e, "priceless" "price"a takılmaz.
// ---------------------------------------------------------------------------
const _yasakKokler = <String, List<String>>{
  // TR
  'son şans': ['', 'ı', 'ın'],
  'kaçırma': ['', 'yın', 'yınız'],
  'sınırlı süre': ['', 'li', 'lik', 'liğine'],
  'indirim': ['', 'li', 'i', 'e', 'de', 'den'],
  'fırsat': ['', 'ı', 'lar', 'tan'],
  'acele': ['', ' et', ' edin'],
  'kaybet': ['', 'me', 'meyin', 'mek'],
  'pişman': ['', ' olma', ' olmayın'],
  // EN
  'last chance': [''],
  "don't miss": [''],
  'limited time': [''],
  'discount': ['', 's', 'ed'],
  'hurry': [''],
  'price': ['', 's'],
  'sale': ['', 's'],
};

final _yasakDesen = RegExp(
  '(?<!\\p{L})(?:${_yasakKokler.entries.map((e) => '${RegExp.escape(e.key)}'
      '(?:${e.value.map(RegExp.escape).join('|')})').join('|')})(?!\\p{L})',
  unicode: true,
);

/// Dile göre küçük harf: `toLowerCase` Türkçe bilmez ("İ" → "i̇", "I" →
/// "i"; CLAUDE.md §5) ve "İNDİRİMLİ"yi, "KAÇIRMAYIN"ı kaçırırdı.
String _kucult(String s, {required bool tr}) => tr
    ? s.replaceAll('İ', 'i').replaceAll('I', 'ı').toLowerCase()
    : s.toLowerCase();

bool _yasakVar(String s, {required bool tr}) =>
    _yasakDesen.hasMatch(_kucult(s, tr: tr));

void main() {
  final olaylar = <(String, Map<String, Object>?)>[];

  setUp(() {
    olaylar.clear();
    Analytics.testKaydedicisi = (ad, p) => olaylar.add((ad, p));
    SoundFx.calici = (_, _) async {};
    SharedPreferences.setMockInitialValues({});
  });
  tearDown(() {
    Analytics.testKaydedicisi = null;
    SoundFx.testIcinSifirla();
  });

  group('davet sayfası — fiyatsız, tek dolu düğme', () {
    for (final kip in DavetKipi.values) {
      testWidgets('${kip.name}: fiyat/sayaç/ünlem yok, tek GoldButton',
          (tester) async {
        final k = await _kur(tester);
        unawaited(acPlusDavet(k.context, kip: kip));
        await _gecis(tester);

        expect(find.byType(PlusDavetSayfasi), findsOneWidget);
        final metinler = _sayfaMetinleri(tester);
        expect(metinler, isNotEmpty);
        for (final m in metinler) {
          expect(m, isNot(matches(RegExp(r'[₺$€%!]'))), reason: m);
          if (kip != DavetKipi.denemeSonu) {
            expect(m, isNot(matches(RegExp(r'\d'))),
                reason: 'davette sayı yok: $m');
          }
        }
        final dolu = tester.widgetList<GoldButton>(find.descendant(
            of: find.byType(PlusDavetSayfasi),
            matching: find.byType(GoldButton)));
        expect(dolu, hasLength(1));
        expect(dolu.single.filled, isTrue);
        expect(
            find.descendant(
                of: find.byType(PlusDavetSayfasi),
                matching: find.byType(TextButton)),
            findsOneWidget);
      });
    }

    testWidgets('"Planları gör" → sayfa kapanır, paywall DAVET kaynağıyla',
        (tester) async {
      final l10n = _tr();
      final k = await _kur(tester);
      DavetSonucu? sonuc;
      unawaited(acPlusDavet(k.context, kip: DavetKipi.sonaErdi)
          .then((s) => sonuc = s));
      await _gecis(tester);
      final once = k.gozcu.itilenler.length;

      await tester.tap(find.text(l10n.plusInviteSeePlans));
      await tester.pump();

      expect(k.gozcu.itilenler.length, once + 1);
      final rota = k.gozcu.itilenler.last;
      expect(rota, isA<FadeThroughRoute<bool>>());
      final ekran = _sayfa(rota, k.context) as PaywallScreen;
      expect(ekran.kaynak, PaywallKaynak.davet);
      expect(sonuc, isNull, reason: 'paywall kapanana dek bekler');
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets('"Şimdi değil" → simdiDegil, paywall YOK', (tester) async {
      final l10n = _tr();
      final k = await _kur(tester);
      DavetSonucu? sonuc;
      unawaited(acPlusDavet(k.context, kip: DavetKipi.ucretsiz)
          .then((s) => sonuc = s));
      await _gecis(tester);
      final once = k.gozcu.itilenler.length;

      await tester.tap(find.text(l10n.plusInviteNotNow));
      await _gecis(tester);

      expect(sonuc, DavetSonucu.simdiDegil);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(k.gozcu.itilenler.length, once);
    });

    testWidgets('deneme kipinde ikincil düğme "Keşfetmeye devam"',
        (tester) async {
      final l10n = _tr();
      final k = await _kur(tester, kitle: PlusTeklifKitlesi.deneme);
      DavetSonucu? sonuc;
      unawaited(acPlusDavet(k.context, kip: DavetKipi.denemeSonu)
          .then((s) => sonuc = s));
      await _gecis(tester);
      expect(find.text(l10n.plusInviteTrialTitle), findsOneWidget);
      await tester.tap(find.text(l10n.plusInviteKeepExploring));
      await _gecis(tester);
      expect(sonuc, DavetSonucu.simdiDegil);
    });

    testWidgets('aşağı sürükleme kapatır → kapatildi', (tester) async {
      final k = await _kur(tester);
      DavetSonucu? sonuc;
      unawaited(acPlusDavet(k.context, kip: DavetKipi.ucretsiz)
          .then((s) => sonuc = s));
      await _gecis(tester);

      // Başlıktan tutup çekilir: sütunun boşluğu isabet testi almaz.
      await tester.drag(
          find.text(_tr().plusInviteFreeTitle), const Offset(0, 900));
      await _gecis(tester);

      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(sonuc, DavetSonucu.kapatildi);
    });

    for (final yeni in [
      PlusTeklifKitlesi.abone,
      PlusTeklifKitlesi.bilinmiyor,
    ]) {
      testWidgets('KİLİT 4: açıkken kitle ${yeni.name} olursa sayfa KENDİNİ '
          'kapatır, paywall açılmaz', (tester) async {
        final k = await _kur(tester);
        DavetSonucu? sonuc;
        unawaited(acPlusDavet(k.context, kip: DavetKipi.ucretsiz)
            .then((s) => sonuc = s));
        await _gecis(tester);
        expect(find.byType(PlusDavetSayfasi), findsOneWidget);
        final once = k.gozcu.itilenler.length;

        k.kap.read(_kitle.notifier).state = yeni;
        await _gecis(tester);

        expect(find.byType(PlusDavetSayfasi), findsNothing);
        expect(sonuc, DavetSonucu.aboneOldu);
        expect(k.gozcu.itilenler.length, once);
      });
    }

    testWidgets('KİLİT 4: teklif dışı kitleyle AÇILIRSA da hemen kapanır',
        (tester) async {
      final k = await _kur(tester, kitle: PlusTeklifKitlesi.abone);
      DavetSonucu? sonuc;
      unawaited(acPlusDavet(k.context, kip: DavetKipi.ucretsiz)
          .then((s) => sonuc = s));
      await _gecis(tester);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(sonuc, DavetSonucu.aboneOldu);
    });

    testWidgets('Ay · Yükselen dayanağı YALNIZ doğum saati biliniyorsa',
        (tester) async {
      final l10n = _tr();
      // Firestore burç adlarını TÜRKÇE tutuyor (`signIndexOf`).
      final profil = {
        'sunSign': 'Aslan',
        'moonSign': 'Balık',
        'ascendant': 'Terazi',
        'birthDate': '1990-08-01',
      };
      final dayanak = l10n.plusInviteBasis(
          l10n.signPisces, l10n.signLibra);

      var k = await _kur(tester, profil: {...profil, 'birthTime': '09:30'});
      unawaited(acPlusDavet(k.context, kip: DavetKipi.ucretsiz));
      await _gecis(tester);
      expect(find.text(dayanak), findsOneWidget);
      expect(find.text(l10n.plusInviteFreeBodyWithSign(l10n.signLeo)),
          findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());

      k = await _kur(tester, profil: profil);
      unawaited(acPlusDavet(k.context, kip: DavetKipi.ucretsiz));
      await _gecis(tester);
      expect(find.text(dayanak), findsNothing,
          reason: 'saatsiz doğumda Yükselen ölçülmedi');
    });
  });

  group('başlık hapı', () {
    testWidgets('geniş ekran: "✦ Rytho+" yazılı, dokununca BAŞLIK HAPI '
        'kaynağıyla paywall', (tester) async {
      final l10n = _tr();
      final k = await _kur(tester);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: k.kap,
        child: MaterialApp(
          locale: const Locale('tr'),
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          navigatorObservers: [k.gozcu],
          home: const Scaffold(body: Center(child: PlusUstHap())),
        ),
      ));
      expect(find.text(l10n.plusPillLabel), findsOneWidget);
      expect(find.bySemanticsLabel(l10n.plusPillSemantics), findsOneWidget);
      final once = k.gozcu.itilenler.length;
      await tester.tap(find.byType(PlusUstHap));
      expect(k.gozcu.itilenler.length, once + 1);
      final ekran = _sayfa(k.gozcu.itilenler.last,
          tester.element(find.byType(PlusUstHap))) as PaywallScreen;
      expect(ekran.kaynak, PaywallKaynak.ustHap);
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets('320 dp\'de de TAM yazılır (tek glif kipi yok); dokunma '
        'alanı ≥ 48', (tester) async {
      // Tek glif kipi başlık tek satırken vardı; karşılama kartında
      // (2026-12-20) hesap durumu kendi satırında ve "✦" tek başına
      // "bu ne" diye okunuyordu.
      final l10n = _tr();
      final k = await _kur(tester, genislik: 320);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: k.kap,
        child: MaterialApp(
          locale: const Locale('tr'),
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          home: const Scaffold(body: Center(child: PlusUstHap())),
        ),
      ));
      expect(find.text(l10n.plusPillLabel), findsOneWidget);
      expect(find.text('✦'), findsOneWidget);
      expect(find.bySemanticsLabel(l10n.plusPillSemantics), findsOneWidget);
      // Görünen hap 32 yüksekliğinde; dokunma alanı erişilebilirlik tabanı.
      final gorunen = find.descendant(
          of: find.byType(PlusUstHap), matching: find.byType(Container));
      expect(tester.getSize(gorunen.first).height, 32);
      final alan = tester.getSize(find.byType(PlusUstHap));
      expect(alan.width, greaterThanOrEqualTo(48));
      expect(alan.height, greaterThanOrEqualTo(48));
    });

    testWidgets('dokunma alanı: görünen hapın KENARINA yakın dokunuş da '
        'paywall açar', (tester) async {
      final k = await _kur(tester, genislik: 320);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: k.kap,
        child: MaterialApp(
          locale: const Locale('tr'),
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          navigatorObservers: [k.gozcu],
          home: const Scaffold(body: Center(child: PlusUstHap())),
        ),
      ));
      final gorunen = tester.getRect(find
          .descendant(
              of: find.byType(PlusUstHap), matching: find.byType(Container))
          .first);
      final once = k.gozcu.itilenler.length;
      // Görünen hapın 6 dp altı — 32'lik kutuda ıskalanırdı.
      await tester.tapAt(gorunen.bottomCenter + const Offset(0, 6));
      expect(k.gozcu.itilenler.length, once + 1);
      await tester.pumpWidget(const SizedBox.shrink());
    });

    // Sabit tablo: beklenen değer kitlenin KENDİ alanından türetilseydi
    // (`teklifGorur`) o alan bozulunca test de onunla birlikte bozulur,
    // yeşil kalırdı.
    for (final (kitle, gorunur) in const [
      (PlusTeklifKitlesi.bilinmiyor, false),
      (PlusTeklifKitlesi.abone, false),
      (PlusTeklifKitlesi.deneme, true),
      (PlusTeklifKitlesi.eskiAbone, true),
      (PlusTeklifKitlesi.ucretsiz, true),
    ]) {
      testWidgets('görünürlük: ${kitle.name} → $gorunur', (tester) async {
        final k = await _kur(tester, kitle: kitle);
        expect(k.kap.read(plusHapGorunurProvider), gorunur);
      });
    }

    testWidgets('abone kitlesinde hap HİÇ çizilmez (yer de kaplamaz)',
        (tester) async {
      final k = await _kur(tester, kitle: PlusTeklifKitlesi.abone);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: k.kap,
        child: MaterialApp(
          locale: const Locale('tr'),
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          home: const Scaffold(body: Center(child: PlusUstHap())),
        ),
      ));
      expect(find.text('✦'), findsNothing);
      expect(tester.getSize(find.byType(PlusUstHap)), Size.zero);
    });

    for (final genislik in [320.0, 360.0]) {
      testWidgets('Gökyüzü karşılama kartı $genislik dp × ${kMaxTextScale}x: '
          'tam hap + tam kredi hapı + günlük TAŞMAZ', (tester) async {
        await skyPump(
          tester,
          genislik: genislik,
          olcek: kMaxTextScale,
          overrides: skyOverrides(
              sinyaller: () => {'signals': []},
              kitle: PlusTeklifKitlesi.ucretsiz),
        );
        expect(find.byType(PlusUstHap), findsOneWidget);
        tasmaYok(tester, neden: 'karşılama kartı hap ile taşıyor');
      });
    }
  });

  group('akış — oturumIsteminiYurut', () {
    /// Kaydı, izin bayrağını ve önbellek aboneliğini hazırlar; akışı
    /// çalıştırır. Dönüş BEKLENMEZ, okunur (`sonuc()` bitmediyse null):
    /// davet ancak kapanınca döner ve bir mutasyon daveti açtırırsa
    /// `await` testi kırmızı değil ASKIDA bırakırdı.
    Future<({_Kurulum k, YurutmeSonucu? Function() sonuc, List<int> insa})>
        akis(
      WidgetTester tester, {
      required PlusTeklifKitlesi kitle,
      required SubscriptionStatus onbellek,
      required Future<SubscriptionStatus> Function() taze,
      PlusTeklifKaydi? kayit,
      bool izinSoruldu = true,
      bool Function()? ekranUygun,
      Future<bool> Function()? izinIste,
      OturumButcesi? butce,
      int oturum = kIlkOturum,
      Future<MagazaYetkisi> Function()? magaza,
      Map<String, Object> ekTercihler = const {},
      bool surecte = false,
      PlusTeklifKitlesi? tazeKitlesi,
      Completer<void>? yenidenOkumaKapisi,
    }) async {
      SharedPreferences.setMockInitialValues({
        if (izinSoruldu) 'notificationPermissionAsked': true,
        if (kayit != null)
          plusTeklifAnahtari('u1'): jsonEncode(kayit.toJson()),
        ...ekTercihler,
      });
      final insa = <int>[0];
      final k = await _kur(tester, kitle: kitle, ek: [
        subscriptionProvider.overrideWith((ref) async {
          insa[0]++;
          // Düşürülen önbelleğin YENİDEN okunması testin elinde: akış
          // teklifi bu okuma bitmeden açarsa davet `bilinmiyor` görüp
          // kendini kapatırdı (kilit 4).
          if (insa[0] > 1 && yenidenOkumaKapisi != null) {
            await yenidenOkumaKapisi.future;
          }
          return onbellek;
        }),
        // Varsayılan: mağazaya SORULMAZ — yalnız "süresi geçti" diyen taze
        // cevapta sorulur; başka hâlde sorulursa test kırmızı.
        magazaYetkisiOkuyucuProvider.overrideWithValue(
            magaza ?? () async => fail('mağazaya sorulmamalıydı')),
      ]);
      await k.kap.read(subscriptionProvider.future);
      for (var o = kIlkOturum; o < oturum; o++) {
        k.kap.read(oturumIstemiProvider.notifier).yeniOturum();
      }
      if (surecte) k.kap.read(surecteSatinAlindiProvider.notifier).state = true;
      if (butce?.kesinti != null) {
        k.kap.read(oturumIstemiProvider.notifier).kesinti(butce!.kesinti!);
      }
      YurutmeSonucu? bitis;
      unawaited(oturumIsteminiYurut(
        context: k.context,
        ref: k.ref,
        oturum: k.kap.read(oturumIstemiProvider).oturum,
        ekranUygun: ekranUygun ?? () => true,
        // Sunucunun gerçeği değiştiyse yüzeylerin kitlesi de (üretimde
        // önbellek yeniden okununca) onu görür; akış kendi kitlesini
        // başta okuduğu için bu ona dokunmaz.
        tazeOku: tazeKitlesi == null
            ? taze
            : () async {
                final c = await taze();
                k.kap.read(_kitle.notifier).state = tazeKitlesi;
                return c;
              },
        saat: () => _simdi,
        izinIste: izinIste ?? () async => fail('izin sorulmamalıydı'),
      ).then((s) => bitis = s));
      await _gecis(tester);
      return (k: k, sonuc: () => bitis, insa: insa);
    }

    Future<PlusTeklifKaydi?> kaydiOku() async {
      final prefs = await SharedPreferences.getInstance();
      final ham = prefs.getString(plusTeklifAnahtari('u1'));
      return ham == null ? null : PlusTeklifKaydi.fromJson(jsonDecode(ham));
    }

    const ucretsizDurum = SubscriptionStatus(active: false);
    final hazirKayit = PlusTeklifKaydi(
        ilkGun: gunOnce(30),
        sonOtomatikGun: gunOnce(3),
        tanitimGoruldu: true);

    testWidgets('taze cevap önbellekle aynı → davet açılır, kayıt ve bütçe '
        'yanar, önbellek TAZELENMEZ', (tester) async {
      final l10n = _tr();
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => ucretsizDurum,
          kayit: hazirKayit);

      expect(find.byType(PlusDavetSayfasi), findsOneWidget);
      expect(r.k.kap.read(oturumIstemiProvider).kesinti, Kesinti.davet);
      final kayit = (await kaydiOku())!;
      expect(kayit.basamak, 1);
      expect(kayit.sonOtomatikGun, gunOnce(0));
      expect(olaylar.where((o) => o.$1 == 'plus_invite_shown').single.$2,
          {'kind': 'free', 'step': 1});

      await tester.tap(find.text(l10n.plusInviteNotNow));
      await _gecis(tester);
      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(olaylar.where((o) => o.$1 == 'plus_invite_result').single.$2,
          {'kind': 'free', 'result': 'not_now'});
      r.k.kap.read(subscriptionProvider);
      expect(r.insa[0], 1, reason: 'aynı cevapta önbellek düşürülmez');
    });

    testWidgets('KİLİT 2: önbellek "ücretsiz" ama TAZE cevap abone → hiçbir '
        'şey açılmaz, sayaç yanmaz, önbellek tazelenir', (tester) async {
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => const SubscriptionStatus(
              active: true, productId: 'rytho_plus_monthly'),
          kayit: hazirKayit);

      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(find.byType(PaywallScreen), findsNothing);
      expect(r.k.kap.read(oturumIstemiProvider).dolu, isFalse);
      expect(await kaydiOku(), hazirKayit, reason: 'sayaç yanmadı');
      expect(olaylar.where((o) => o.$1.startsWith('plus_invite')), isEmpty);
      r.k.kap.read(subscriptionProvider);
      await tester.pump();
      expect(r.insa[0], 2, reason: 'farklı taze cevap önbelleği düşürür');
    });

    testWidgets('KİLİT 1: taze cevap OKUNAMADI → hiçbir şey, sayaç yanmaz, '
        'sağlam önbellek düşürülmez', (tester) async {
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => SubscriptionStatus.bilinmiyor,
          kayit: hazirKayit);

      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(r.k.kap.read(oturumIstemiProvider).dolu, isFalse);
      expect(await kaydiOku(), hazirKayit);
      r.k.kap.read(subscriptionProvider);
      await tester.pump();
      expect(r.insa[0], 1);
    });

    testWidgets('KİLİT 1: önbellek kitlesi bilinmiyor → taze okuma bile '
        'yapılmaz', (tester) async {
      var okundu = 0;
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.bilinmiyor,
          onbellek: ucretsizDurum,
          taze: () async {
            okundu++;
            return ucretsizDurum;
          },
          kayit: hazirKayit);
      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(okundu, 0);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(await kaydiOku(), hazirKayit);
    });

    testWidgets('ekran şartı düştü (başka rota) → ertelendi, sayaç yanmaz',
        (tester) async {
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => ucretsizDurum,
          kayit: hazirKayit,
          ekranUygun: () => false);
      expect(r.sonuc(), YurutmeSonucu.ertelendi);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(await kaydiOku(), hazirKayit);
      expect(r.k.kap.read(oturumIstemiProvider).dolu, isFalse);
    });

    testWidgets('taze okuma sürerken oturum döndü → ertelendi, sayaç yanmaz',
        (tester) async {
      final bekleyen = Completer<SubscriptionStatus>();
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () => bekleyen.future,
          kayit: hazirKayit);
      r.k.kap.read(oturumIstemiProvider.notifier).yeniOturum();
      bekleyen.complete(ucretsizDurum);
      await _gecis(tester);
      expect(r.sonuc(), YurutmeSonucu.ertelendi);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(await kaydiOku(), hazirKayit);
    });

    testWidgets('bütçe dolu (Büyük Üçlü) → hiçbir şey; kayıt yine de BUGÜN '
        'doğar', (tester) async {
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => fail('taze okuma yapılmamalı'),
          izinSoruldu: false,
          butce: const OturumButcesi(kesinti: Kesinti.buyukUclu));
      expect(r.sonuc(), YurutmeSonucu.tamam);
      final kayit = await kaydiOku();
      expect(kayit, isNotNull);
      expect(kayit!.ilkGun, gunOnce(0));
    });

    testWidgets('deneme son gün → deneme daveti; merdiven İLERLEMEZ',
        (tester) async {
      const deneme = SubscriptionStatus(active: true, trialDaysLeft: 1);
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.deneme,
          onbellek: deneme,
          taze: () async => deneme,
          kayit: PlusTeklifKaydi(ilkGun: gunOnce(2)));
      expect(find.text(_tr().plusInviteTrialTitle), findsOneWidget);
      final kayit = (await kaydiOku())!;
      expect(kayit.denemeDavetiGoruldu, isTrue);
      expect(kayit.denemeGoruldu, isTrue);
      expect(kayit.basamak, 0);
      expect(olaylar.where((o) => o.$1 == 'plus_invite_shown').single.$2,
          {'kind': 'trial_last', 'step': 1});
      await tester.drag(
          find.text(_tr().plusInviteTrialTitle), const Offset(0, 900));
      await _gecis(tester);
      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(olaylar.where((o) => o.$1 == 'plus_invite_result').single.$2,
          {'kind': 'trial_last', 'result': 'dismiss'});
    });

    testWidgets('tanıtım: tam ekran diyalog, "deneme bitti" bağlamı kayıttan, '
        'bütçe "tanıtım" kalır (paywall ezmez)', (tester) async {
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => ucretsizDurum,
          kayit: PlusTeklifKaydi(ilkGun: gunOnce(4), denemeGoruldu: true));
      final rota = r.k.gozcu.itilenler.last;
      expect(rota, isA<MaterialPageRoute<bool>>());
      expect((rota as MaterialPageRoute).fullscreenDialog, isTrue);
      final ekran = _sayfa(rota, r.k.context) as PaywallScreen;
      expect(ekran.kaynak, PaywallKaynak.tanitim);
      expect(ekran.denemeBitti, isTrue);
      expect(r.k.kap.read(oturumIstemiProvider).kesinti, Kesinti.tanitim);
      final kayit = (await kaydiOku())!;
      expect(kayit.tanitimGoruldu, isTrue);
      expect(kayit.sonOtomatikGun, gunOnce(0));
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets('izin sorulmamışsa ÖNCE izin; sorulduysa bütçe dolar',
        (tester) async {
      var soruldu = 0;
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => ucretsizDurum,
          kayit: hazirKayit,
          izinSoruldu: false,
          izinIste: () async {
            soruldu++;
            return true;
          });
      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(soruldu, 1);
      expect(r.k.kap.read(oturumIstemiProvider).kesinti, Kesinti.bildirimIzni);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(await kaydiOku(), hazirKayit, reason: 'davet bu oturumda yok');
    });

    testWidgets('izin SORULAMADIYSA oturum kesilmiş sayılmaz → davet',
        (tester) async {
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async => ucretsizDurum,
          kayit: hazirKayit,
          izinSoruldu: false,
          izinIste: () async => false);
      expect(find.byType(PlusDavetSayfasi), findsOneWidget);
      expect(r.k.kap.read(oturumIstemiProvider).kesinti, Kesinti.davet);
    });

    bool tamEkranVar(_Kurulum k) => k.gozcu.itilenler
        .any((x) => x is MaterialPageRoute && x.fullscreenDialog);

    testWidgets('KİLİT 2: TANITIM da göstermeden önce taze okunur — taze '
        'cevap abone → paywall açılmaz, kayıt yanmaz', (tester) async {
      var okundu = 0;
      final kayit = PlusTeklifKaydi(ilkGun: gunOnce(4));
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.ucretsiz,
          onbellek: ucretsizDurum,
          taze: () async {
            okundu++;
            return const SubscriptionStatus(
                active: true, productId: 'rytho_plus_monthly');
          },
          kayit: kayit);
      expect(okundu, 1);
      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(tamEkranVar(r.k), isFalse);
      expect(find.byType(PaywallScreen), findsNothing);
      expect(r.k.kap.read(oturumIstemiProvider).dolu, isFalse);
      expect(await kaydiOku(), kayit, reason: 'sayaç yanmadı');
    });

    testWidgets('iki TEKLİF farklıysa (önbellek deneme son gün, taze '
        'ücretsiz) bu oturumda HİÇBİRİ açılmaz', (tester) async {
      final r = await akis(tester,
          kitle: PlusTeklifKitlesi.deneme,
          onbellek: const SubscriptionStatus(active: true, trialDaysLeft: 1),
          taze: () async => ucretsizDurum,
          kayit: PlusTeklifKaydi(ilkGun: gunOnce(4)));
      expect(r.sonuc(), YurutmeSonucu.tamam);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(tamEkranVar(r.k), isFalse);
      expect((await kaydiOku())!.sonOtomatikGun, isNull);
      r.k.kap.read(subscriptionProvider);
      await tester.pump();
      expect(r.insa[0], 2, reason: 'önbellek yine de tazelenir');
    });

    group('ESKİYEN ÖNBELLEK — yeni oturumda deneme/abone taze okunur', () {
      const ikiGun = SubscriptionStatus(active: true, trialDaysLeft: 2);
      const birGun = SubscriptionStatus(active: true, trialDaysLeft: 1);

      testWidgets('önbellek "2 gün", taze "1 gün" → son 24 saat daveti; '
          'önbellek yeniden okunmadan AÇILMAZ', (tester) async {
        final kapi = Completer<void>();
        final r = await akis(tester,
            kitle: PlusTeklifKitlesi.deneme,
            onbellek: ikiGun,
            taze: () async => birGun,
            kayit: PlusTeklifKaydi(ilkGun: gunOnce(2)),
            oturum: 2,
            yenidenOkumaKapisi: kapi);
        expect(find.byType(PlusDavetSayfasi), findsNothing,
            reason: 'önbellek yeniden okunurken kitle bilinmiyor görünür');
        expect(r.insa[0], 2);
        kapi.complete();
        await _gecis(tester);
        expect(find.text(_tr().plusInviteTrialTitle), findsOneWidget);
        expect(olaylar.where((o) => o.$1 == 'plus_invite_shown').single.$2,
            {'kind': 'trial_last', 'step': 1});
        await tester.drag(
            find.text(_tr().plusInviteTrialTitle), const Offset(0, 900));
        await _gecis(tester);
        expect(r.sonuc(), YurutmeSonucu.tamam);
      });

      testWidgets('önbellek "deneme", taze "ücretsiz" → tanıtım "deneme '
          'bitti" bağlamıyla', (tester) async {
        final r = await akis(tester,
            kitle: PlusTeklifKitlesi.deneme,
            onbellek: ikiGun,
            taze: () async => ucretsizDurum,
            kayit: PlusTeklifKaydi(ilkGun: gunOnce(4)),
            oturum: 2);
        final ekran =
            _sayfa(r.k.gozcu.itilenler.last, r.k.context) as PaywallScreen;
        expect(ekran.kaynak, PaywallKaynak.tanitim);
        expect(ekran.denemeBitti, isTrue);
        await tester.pumpWidget(const SizedBox.shrink());
      });

      testWidgets('izin sorulamayınca ikinci tur AYNI taze cevabı kullanır '
          '(oturum başına tek istek)', (tester) async {
        var okundu = 0;
        await akis(tester,
            kitle: PlusTeklifKitlesi.deneme,
            onbellek: ikiGun,
            taze: () async {
              okundu++;
              return birGun;
            },
            kayit: PlusTeklifKaydi(ilkGun: gunOnce(2)),
            oturum: 2,
            izinSoruldu: false,
            izinIste: () async => false);
        expect(okundu, 1);
        expect(find.text(_tr().plusInviteTrialTitle), findsOneWidget);
        await tester.drag(
            find.text(_tr().plusInviteTrialTitle), const Offset(0, 900));
        await _gecis(tester);
      });

      testWidgets('AÇILIŞ oturumunda taze okuma YOK (önbellek açılışın kendi '
          'okuması)', (tester) async {
        final r = await akis(tester,
            kitle: PlusTeklifKitlesi.deneme,
            onbellek: ikiGun,
            taze: () async => fail('açılış oturumunda taze okuma yapılmaz'),
            kayit: PlusTeklifKaydi(ilkGun: gunOnce(2)));
        expect(r.sonuc(), YurutmeSonucu.tamam);
        expect(find.byType(PlusDavetSayfasi), findsNothing);
      });

      testWidgets('önbellek abone, taze "süresi geçti", mağaza kapalı → '
          '"sona erdi" daveti', (tester) async {
        var soruldu = 0;
        await akis(tester,
            kitle: PlusTeklifKitlesi.abone,
            onbellek: const SubscriptionStatus(
                active: true, productId: 'rytho_plus_monthly'),
            taze: () async => const SubscriptionStatus(
                active: false, productId: 'rytho_plus_monthly'),
            tazeKitlesi: PlusTeklifKitlesi.eskiAbone,
            kayit: hazirKayit,
            oturum: 2,
            magaza: () async {
              soruldu++;
              return MagazaYetkisi.kapali;
            });
        expect(soruldu, 1);
        expect(find.text(_tr().plusInviteLapsedTitle), findsOneWidget);
        await tester.drag(
            find.text(_tr().plusInviteLapsedTitle), const Offset(0, 900));
        await _gecis(tester);
      });
    });

    group('SÜRESİ GEÇTİ — davetten önce mağazaya sorulur', () {
      const eski = SubscriptionStatus(
          active: false, productId: 'rytho_plus_monthly');
      final dusmusKayit = PlusTeklifKaydi(
          ilkGun: gunOnce(30),
          sonOtomatikGun: gunOnce(10),
          tanitimGoruldu: true,
          aboneGoruldu: true);
      for (final (magaza, acilir) in [
        (MagazaYetkisi.kapali, true),
        (MagazaYetkisi.magazaYok, true),
        (MagazaYetkisi.acik, false),
        (MagazaYetkisi.bilinmiyor, false),
      ]) {
        testWidgets('mağaza ${magaza.name} → davet '
            '${acilir ? 'açılır' : 'AÇILMAZ, sayaç yanmaz'}', (tester) async {
          var soruldu = 0;
          final r = await akis(tester,
              kitle: PlusTeklifKitlesi.eskiAbone,
              onbellek: eski,
              taze: () async => eski,
              kayit: dusmusKayit,
              magaza: () async {
                soruldu++;
                return magaza;
              });
          expect(soruldu, 1);
          expect(find.text(_tr().plusInviteLapsedTitle),
              acilir ? findsOneWidget : findsNothing);
          if (acilir) {
            await tester.drag(
                find.text(_tr().plusInviteLapsedTitle), const Offset(0, 900));
            await _gecis(tester);
            return;
          }
          expect(r.sonuc(), YurutmeSonucu.tamam);
          expect(r.k.kap.read(oturumIstemiProvider).dolu, isFalse);
          expect(olaylar.where((o) => o.$1.startsWith('plus_invite')), isEmpty);
          expect(await kaydiOku(), dusmusKayit);
        });
      }
    });

    group('KİLİT 3 akışta — damga ya da bayrak varken taze okuma bile YOK',
        () {
      final birGunOnce =
          _simdi.subtract(const Duration(days: 1)).millisecondsSinceEpoch;
      final onSaatOnce =
          _simdi.subtract(const Duration(hours: 10)).millisecondsSinceEpoch;
      for (final (ad, tercihler, surecte) in [
        ('bu süreçte satın alındı', const <String, Object>{}, true),
        ('7 gün içinde satın alma damgası',
            {'plusTeklifCihaz.satinAlmaMs': birGunOnce}, false),
        ('72 saat içinde para ekranı damgası',
            {'plusTeklifCihaz.sonParaEkraniMs': onSaatOnce}, false),
      ]) {
        testWidgets(ad, (tester) async {
          final r = await akis(tester,
              kitle: PlusTeklifKitlesi.ucretsiz,
              onbellek: ucretsizDurum,
              taze: () async => fail('taze okuma yapılmamalı'),
              kayit: hazirKayit,
              ekTercihler: tercihler,
              surecte: surecte);
          expect(r.sonuc(), YurutmeSonucu.tamam);
          expect(find.byType(PlusDavetSayfasi), findsNothing);
          expect(r.k.kap.read(oturumIstemiProvider).dolu, isFalse);
          expect(await kaydiOku(), hazirKayit);
        });
      }
    });
  });

  group('Gökyüzü bağlantısı — zaman, ekran şartı, taze okuma', () {
    test('ekran şartı tablosu: sekme 0, rota önde, kapı bilinen, günlük '
        'veri dalında — biri düşerse istem AÇILMAZ', () {
      const veri = AsyncValue<Object?>.data(null);
      bool uygun({
        int sekme = 0,
        bool rotaOnde = true,
        PlusHali kapi = PlusHali.aboneDegil,
        AsyncValue<Object?> gunluk = veri,
      }) =>
          teklifEkraniUygun(
              sekme: sekme, rotaOnde: rotaOnde, kapi: kapi, gunluk: gunluk);
      expect(uygun(), isTrue);
      expect(uygun(kapi: PlusHali.abone), isTrue,
          reason: 'kapı bilinen her hâlde; kitle kararı akışın');
      expect(uygun(sekme: 1), isFalse);
      expect(uygun(sekme: 3), isFalse);
      expect(uygun(rotaOnde: false), isFalse);
      expect(uygun(kapi: PlusHali.bilinmiyor), isFalse);
      expect(uygun(gunluk: const AsyncValue<Object?>.loading()), isFalse);
      expect(
          uygun(
              gunluk: AsyncValue<Object?>.error(
                  StateError('x'), StackTrace.empty)),
          isFalse);
    });

    /// Gökyüzü'nü teklifin gerçekten açılabileceği hâlde kurar: kaydın
    /// sahibi var, kayıt vadesi gelmiş, kitle ücretsiz, taze okuma sahte
    /// HTTP üstünden.
    Future<_SahteAdapter> gokyuzu(WidgetTester tester,
        {Map<String, Object> ekTercihler = const {}}) async {
      final adapter = _SahteAdapter();
      final simdi = DateTime.now();
      final kayit = PlusTeklifKaydi(
          ilkGun: gunAnahtari(simdi.subtract(const Duration(days: 30))),
          sonOtomatikGun:
              gunAnahtari(simdi.subtract(const Duration(days: 3))),
          tanitimGoruldu: true);
      await skyPump(
        tester,
        overrides: [
          ...skyOverrides(
              sinyaller: () => {'signals': []},
              kitle: PlusTeklifKitlesi.ucretsiz,
              uid: 'u1'),
          apiProvider.overrideWithValue(
              Dio(BaseOptions(baseUrl: 'https://test.invalid'))
                ..httpClientAdapter = adapter),
        ],
        ekTercihler: {
          plusTeklifAnahtari('u1'): jsonEncode(kayit.toJson()),
          ...ekTercihler,
        },
      );
      return adapter;
    }

    ProviderContainer kap(WidgetTester tester) =>
        ProviderScope.containerOf(tester.element(find.byType(SkyScreen)));

    /// Zamanlayıcı ([kTeklifGecikmesi]) + akış + alt sayfa geçişi.
    Future<void> bekle(WidgetTester tester) async {
      await tester.pump(kTeklifGecikmesi);
      await _gecis(tester);
    }

    testWidgets('ilk değerden SONRA davet açılır; taze okuma apiProvider '
        'üstünden /billing/status', (tester) async {
      final adapter = await gokyuzu(tester);
      await bekle(tester);
      expect(adapter.yollar, ['/api/v1/billing/status']);
      expect(find.byType(PlusDavetSayfasi), findsOneWidget);
      expect(kap(tester).read(oturumIstemiProvider).kesinti, Kesinti.davet);
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets("başka sekmedeyken açılmaz, sayaç yanmaz; Gökyüzü'ne "
        'dönünce açılır', (tester) async {
      final adapter = await gokyuzu(tester);
      kap(tester).read(shellTabProvider.notifier).state = 1;
      await bekle(tester);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(adapter.yollar, isEmpty);
      expect(kap(tester).read(oturumIstemiProvider).dolu, isFalse);

      kap(tester).read(shellTabProvider.notifier).state = 0;
      await tester.pump();
      await bekle(tester);
      expect(find.byType(PlusDavetSayfasi), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets('üstte başka rota varken açılmaz (hikâye, sohbet…)',
        (tester) async {
      final adapter = await gokyuzu(tester);
      final c = kap(tester);
      unawaited(Navigator.of(tester.element(find.byType(SkyScreen))).push(
          MaterialPageRoute<void>(builder: (_) => const Scaffold())));
      await tester.pump();
      await bekle(tester);
      expect(find.byType(PlusDavetSayfasi, skipOffstage: false), findsNothing);
      expect(adapter.yollar, isEmpty);
      expect(c.read(oturumIstemiProvider).dolu, isFalse);
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets('keşif kutlaması çıkan oturumda davet ATLANIR',
        (tester) async {
      // Sohbet ve Çevrem bugün yapıldı; Gökyüzü'nü açmak üçüncü dilim.
      final bugun = gunAnahtari(DateTime.now());
      final adapter = await gokyuzu(tester,
          ekTercihler: {kDiscoveryStateKey: '$bugun:6'});
      await bekle(tester);
      expect(kap(tester).read(oturumIstemiProvider).kutlama, isTrue);
      expect(find.byType(PlusDavetSayfasi), findsNothing);
      expect(adapter.yollar, isEmpty, reason: 'karar taze okumadan önce yok');
      await tester.pumpWidget(const SizedBox.shrink());
    });
  });

  group('KİLİT 3 — para ekranı damgası, satın alma damgası, süreç bayrağı',
      () {
    Future<ProviderContainer> paywallAc(WidgetTester tester,
        {List<Override> ek = const []}) async {
      tester.view.physicalSize = const Size(1200, 12000);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      final kap = ProviderContainer(retry: (_, _) => null, overrides: [
        offeringsProvider.overrideWith((_) async => [_kPaket]),
        walletProvider.overrideWith((_) async => WalletStatus.unknown),
        subscriptionProvider.overrideWith((_) async => SubscriptionStatus.none),
        plusTeklifKitlesiProvider.overrideWith((ref) => ref.watch(_kitle)),
        ...ek,
      ]);
      addTearDown(kap.dispose);
      final gezgin = GlobalKey<NavigatorState>();
      await tester.pumpWidget(UncontrolledProviderScope(
        container: kap,
        child: MaterialApp(
          navigatorKey: gezgin,
          locale: const Locale('tr'),
          localizationsDelegates: AppLocalizations.localizationsDelegates,
          supportedLocales: AppLocalizations.supportedLocales,
          theme: buildRythoTheme(),
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context).copyWith(disableAnimations: true),
            child: child!,
          ),
          home: const Scaffold(body: SizedBox.shrink()),
        ),
      ));
      gezgin.currentState!.push(MaterialPageRoute<bool>(
          builder: (_) => const PaywallScreen(kaynak: PaywallKaynak.ustHap)));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      return kap;
    }

    Future<void> kutlamaBitsin(WidgetTester tester) async {
      await tester.pump();
      await tester.pump(const Duration(seconds: 2));
      await tester.pump(const Duration(seconds: 1));
    }

    testWidgets('paywall açılınca: bütçe "para ekranı" + 72 saat damgası',
        (tester) async {
      final kap = await paywallAc(tester);
      expect(kap.read(oturumIstemiProvider).kesinti, Kesinti.paraEkrani);
      expect(await sonParaEkrani(), isNotNull);
      expect(await sonSatinAlma(), isNull);
      expect(kap.read(surecteSatinAlindiProvider), isFalse);
    });

    testWidgets('satın alma başarılı → 7 gün damgası + süreç bayrağı; hap '
        'ücretsiz kitlede bile GİZLİ', (tester) async {
      final kap = await paywallAc(tester, ek: [
        paketSatinAliciProvider.overrideWithValue(
            (_, _) async => SatinAlmaSonucu.sunucuGecikti),
      ]);
      kap.read(_kitle.notifier).state = PlusTeklifKitlesi.ucretsiz;
      expect(kap.read(plusHapGorunurProvider), isTrue);

      await tester.tap(find.text(_tr().paywallContinue));
      await kutlamaBitsin(tester);

      expect(await sonSatinAlma(), isNotNull);
      expect(kap.read(surecteSatinAlindiProvider), isTrue);
      expect(kap.read(plusHapGorunurProvider), isFalse,
          reason: 'sunucu gecikti: kitle hâlâ ücretsiz okunuyor');
    });

    testWidgets('yetki gelmediyse (yetkiYok) damga BASILMAZ', (tester) async {
      final kap = await paywallAc(tester, ek: [
        paketSatinAliciProvider
            .overrideWithValue((_, _) async => SatinAlmaSonucu.yetkiYok),
      ]);
      await tester.tap(find.text(_tr().paywallContinue));
      await kutlamaBitsin(tester);
      expect(await sonSatinAlma(), isNull);
      expect(kap.read(surecteSatinAlindiProvider), isFalse);
    });

    testWidgets('geri yükleme başarılı → aynı damga ve bayrak',
        (tester) async {
      final kap = await paywallAc(tester, ek: [
        geriYukleyiciProvider.overrideWithValue((_) async => true),
      ]);
      await tester.tap(find.text(_tr().restorePurchases));
      await kutlamaBitsin(tester);
      expect(await sonSatinAlma(), isNotNull);
      expect(kap.read(surecteSatinAlindiProvider), isTrue);
    });
  });

  group('bildirim izni dönüşü (oturum bütçesi okur)', () {
    test('sorulduysa true; sorulamadıysa ve önceden sorulduysa false',
        () async {
      SharedPreferences.setMockInitialValues({});
      expect(
          await ensureNotificationPermissionAsked(
              requester: () async => IzinSonucu.sorulamadi),
          isFalse);
      expect(
          await ensureNotificationPermissionAsked(
              requester: () async => IzinSonucu.reddedildi),
          isTrue);
      expect(
          await ensureNotificationPermissionAsked(
              requester: () async => fail('ikinci kez sorulmaz')),
          isFalse);
    });
  });

  group('kaynak bekçileri', () {
    final teklif = _yorumsuz('lib/core/plus_teklif.dart');
    final davet = _yorumsuz('lib/features/paywall/plus_davet.dart');

    test('KİLİT 5: teklif yüzeyleri `.active` okumaz, kitle TEK '
        'sınıflandırıcıdan', () {
      final aktif = RegExp(r'\.active\b');
      expect(aktif.hasMatch(teklif), isFalse);
      expect(aktif.hasMatch(davet), isFalse);
      for (final k in [teklif, davet]) {
        expect(k, isNot(contains('aboneHaliProvider')));
        expect(k, isNot(contains('raporKapisiProvider')));
        expect(k, isNot(contains('aboneAynasiProvider')));
      }
      expect(teklif, contains('ref.read(plusTeklifKitlesiProvider)'));
      expect(davet, contains('ref.watch(plusHapGorunurProvider)'));
      expect(davet, contains('plusTeklifKitlesiProvider'));
      final sky = _yorumsuz('lib/features/sky/sky_screen.dart');
      final bas = sky.indexOf('class _Header');
      final son = sky.indexOf('class _SignalsSection');
      expect(sky.substring(bas, son),
          contains('ref.watch(plusHapGorunurProvider)'));
    });

    test('davet YALNIZ acPlusDavet ile açılır; sayfa yalnız orada kurulur',
        () {
      final cagiranlar = <String>[];
      final kuranlar = <String>[];
      for (final f in Directory('lib').listSync(recursive: true)) {
        if (f is! File || !f.path.endsWith('.dart')) continue;
        final yol = f.path.replaceAll(r'\', '/');
        final k = _yorumsuz(yol);
        if (RegExp(r'acPlusDavet\(\s*context').hasMatch(k)) {
          cagiranlar.add(yol);
        }
        if (RegExp(r'PlusDavetSayfasi\(kip').hasMatch(k)) kuranlar.add(yol);
      }
      expect(cagiranlar, ['lib/core/plus_teklif.dart']);
      expect(kuranlar, ['lib/features/paywall/plus_davet.dart']);
      expect(RegExp(r'PlusDavetSayfasi\(kip').allMatches(davet), hasLength(1));
      expect(davet, contains('showRythoSheet<DavetSonucu>('));
    });

    test('davette fiyat ve mağaza YOK', () {
      for (final yasak in [
        'Purchases.',
        'priceString',
        'offeringsProvider',
        'StoreProduct',
        'purchasePackage',
        '₺',
      ]) {
        expect(davet, isNot(contains(yasak)), reason: yasak);
      }
      expect(teklif, isNot(contains('Purchases.')));
    });

    test('teklif metinlerinde sayı yalnız denemenin "24"ü; %, ₺, ünlem yok',
        () {
      for (final dil in ['tr', 'en']) {
        final arb = _arb(dil);
        final anahtarlar = arb.keys
            .where((k) => !k.startsWith('@'))
            .where(_teklifAnahtari)
            .toList();
        expect(anahtarlar.length, greaterThanOrEqualTo(15), reason: dil);
        for (final a in anahtarlar) {
          final v = arb[a] as String;
          expect(v, isNot(matches(RegExp(r'[%₺$€!]'))), reason: '$dil $a');
          final sayilar = RegExp(r'\d+').allMatches(v).map((m) => m[0]);
          if (a == 'plusInviteTrialTitle') {
            expect(sayilar, ['24'], reason: '$dil $a');
          } else {
            expect(sayilar, isEmpty, reason: '$dil $a');
          }
        }
      }
    });

    test('yasak dil yok (kelime başı + kapalı ek listesi)', () {
      for (final dil in ['tr', 'en']) {
        final arb = _arb(dil);
        for (final a in arb.keys.where(_teklifAnahtari)) {
          final v = _kucult(arb[a] as String, tr: dil == 'tr');
          expect(_yasakDesen.firstMatch(v)?[0], isNull, reason: '$dil $a');
        }
      }
    });

    test('yasak dil deseni TUZAK kelimelere takılmaz, gerçeklerini yakalar',
        () {
      for (final (tuzak, tr) in [
        ('indirmek', true),
        ('sonsuz şans', true),
        ('Salepçi', true),
        ('fırsatçılık', true),
        ('kaçırmak istediğin', true),
        ('priceless', false),
        ('wholesale', false),
      ]) {
        expect(_yasakVar(tuzak, tr: tr), isFalse, reason: tuzak);
      }
      for (final (gercek, tr) in [
        ('Son şans', true),
        ('KAÇIRMAYIN', true),
        ('sınırlı süreliğine', true),
        ('İNDİRİMLİ', true),
        ('Last chance', false),
        ("Don't miss", false),
        ('PRICE', false),
      ]) {
        expect(_yasakVar(gercek, tr: tr), isTrue, reason: gercek);
      }
    });

    test('bütçe yazıcıları yerinde: 402, Büyük Üçlü, bildirim niyeti, '
        'kredi mağazası', () {
      final api = _yorumsuz('lib/core/api.dart');
      expect(api,
          contains('ref.read(oturumIstemiProvider.notifier).kesinti(Kesinti.paraEkrani)'));
      final kabuk = _yorumsuz('lib/features/shell/app_shell.dart');
      expect(kabuk, contains('.kesinti(Kesinti.buyukUclu)'));
      expect(kabuk, contains('.kesinti(Kesinti.bildirimNiyeti)'));
      final magaza = _yorumsuz('lib/features/paywall/token_store_screen.dart');
      expect(magaza, contains('paraEkraniAcildi(ref, takili: () => mounted)'));
      final main = _yorumsuz('lib/main.dart');
      expect(main, contains('OturumGozcusu('));
    });
  });
}
