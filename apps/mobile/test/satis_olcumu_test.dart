// Satış ölçümü bekçileri: hangi yüzey sattı, kim almadan kapattı.
//
// Ölçülen kusur: `paywall_shown` kaynağını taşıyordu ama `purchase_started`
// ve `purchase_completed` PARAMETRESİZDİ — yani huni yüzey başına
// kurulamıyordu; "davet satıyor mu" sorusu yeni yüzeyler eklendiği gün
// cevapsız kalırdı. Kapanış olayı da yoktu: "Planları gör"e basıp almadan
// kapatan ile satın alan aynı izi bırakıyordu.
//
// Bir de "deneme süren bitti" bağlam satırı: ekran bunu kendisi
// hesaplayamaz (biten deneme ile hiç olmamış deneme sunucu cevabında aynı),
// çağıran ölçtüyse çizilir — ve sunucu "deneme sürüyor" derken ASLA.
//
// Mağaza yolu dikişle kesiliyor (`paketSatinAliciProvider`,
// `geriYukleyiciProvider`), olaylar `Analytics.testKaydedicisi` ile
// yakalanıyor: `Purchases` ve Firebase eklentileri `flutter test` içinde
// çağrılamaz.
import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
// `Override` türü flutter_riverpod 3'te misc.dart'tan geliyor.
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:purchases_flutter/purchases_flutter.dart';
import 'package:rytho/core/analytics.dart';
import 'package:rytho/core/sound.dart';
import 'package:rytho/core/subscription.dart';
import 'package:rytho/core/wallet.dart';
import 'package:rytho/features/paywall/paywall_acilis.dart';
import 'package:rytho/features/paywall/paywall_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// ARB'deki metin üretilen sınıftan okunur: metin değişince test kırılmaz,
/// anahtar silinirse derleme kırılır.
AppLocalizations _tr() => lookupAppLocalizations(const Locale('tr'));

const _kUrunKimligi = 'rytho_plus_monthly';

/// `Package` ve `StoreProduct`un const kurucuları var — eklentiye
/// dokunmadan gerçek tipler (odeme_guvenligi_test deseni).
///
/// Paket kimliği ürün kimliğinden BİLEREK farklı (RevenueCat'in `$rc_`
/// adlandırması): ikisi aynı olsaydı `product` parametresine yanlış alanın
/// yazılması bu dosyada fark edilmezdi.
const _kPaket = Package(
  r'$rc_monthly',
  PackageType.monthly,
  StoreProduct(_kUrunKimligi, 'aylık', 'Aylık', 149.99, '₺149,99', 'TRY'),
  PresentedOfferingContext('default', null, null),
);

/// Yakalanan olaylar — (ad, parametreler).
final _olaylar = <(String, Map<String, Object>?)>[];

Iterable<Map<String, Object>?> _parametreler(String ad) =>
    _olaylar.where((o) => o.$1 == ad).map((o) => o.$2);

/// Paywall'ı İKİNCİ rota olarak açar: `home` olarak kurulan tek rota pop
/// EDİLEMEZ, yani kapanış sözleşmesi ancak altında bir rota varken ölçülür.
Future<void> _paywallAc(
  WidgetTester tester, {
  required PaywallScreen ekran,
  List<Override> overrides = const [],
}) async {
  tester.view.physicalSize = const Size(1200, 12000);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final gezgin = GlobalKey<NavigatorState>();
  await tester.pumpWidget(ProviderScope(
    retry: (_, _) => null,
    overrides: [
      offeringsProvider.overrideWith((_) async => [_kPaket]),
      walletProvider.overrideWith((_) async => WalletStatus.unknown),
      ...overrides,
    ],
    child: MaterialApp(
      navigatorKey: gezgin,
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
        data: MediaQuery.of(context).copyWith(disableAnimations: true),
        child: child!,
      ),
      home: const Scaffold(body: SizedBox.shrink()),
    ),
  ));
  gezgin.currentState!.push(MaterialPageRoute<bool>(builder: (_) => ekran));
  // `pumpAndSettle` YASAK: yıldız alanı sonsuz döner.
  await tester.pump();
  await tester.pump(const Duration(seconds: 1));
}

/// Kutlama perdesi (1,4 sn) iner, ekran `true` ile kapanır.
Future<void> _kutlamaBitsin(WidgetTester tester) async {
  await tester.pump();
  await tester.pump(const Duration(seconds: 2));
  await tester.pump(const Duration(seconds: 1));
}

void main() {
  setUp(() {
    _olaylar.clear();
    Analytics.testKaydedicisi = (ad, p) => _olaylar.add((ad, p));
    // Kutlama sesi çalar; ses kanalı ve tercih deposu eklenti ister.
    SharedPreferences.setMockInitialValues({});
    SoundFx.calici = (_, _) async {};
  });
  tearDown(() {
    Analytics.testKaydedicisi = null;
    SoundFx.testIcinSifirla();
  });

  group('olaylar KAYNAĞI taşıyor', () {
    testWidgets('satın alma: started + completed(reason, product), '
        'kapanış SAYILMAZ', (tester) async {
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(kaynak: PaywallKaynak.ustHap),
          overrides: [
            subscriptionProvider
                .overrideWith((_) async => SubscriptionStatus.none),
            paketSatinAliciProvider.overrideWithValue(
                (_, _) async => SatinAlmaSonucu.sunucuOnayladi),
          ]);

      await tester.tap(find.text(l10n.paywallContinue));
      await _kutlamaBitsin(tester);

      expect(find.byType(PaywallScreen), findsNothing,
          reason: 'kurulum: başarıda ekran kapanır');
      expect(_parametreler('paywall_shown'), [
        {'reason': 'header_pill'}
      ]);
      expect(_parametreler('purchase_started'), [
        {'reason': 'header_pill'}
      ]);
      expect(_parametreler('purchase_completed'), [
        {'reason': 'header_pill', 'product': _kUrunKimligi}
      ]);
      expect(_parametreler('paywall_closed'), isEmpty,
          reason: 'satın alan "almadan kapattı" sayılmaz');
    });

    testWidgets('sunucu gecikti: yine tamamlandı sayılır', (tester) async {
      // Ödeme cihazda bitti, sunucu bütçe içinde görmedi — ekran yine
      // kapanıyor (bilinçli karar); ölçüm de satışı kaybetmemeli.
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(kaynak: PaywallKaynak.davet),
          overrides: [
            subscriptionProvider
                .overrideWith((_) async => SubscriptionStatus.none),
            paketSatinAliciProvider.overrideWithValue(
                (_, _) async => SatinAlmaSonucu.sunucuGecikti),
          ]);

      await tester.tap(find.text(l10n.paywallContinue));
      await _kutlamaBitsin(tester);

      expect(_parametreler('purchase_completed'), [
        {'reason': 'invite_sheet', 'product': _kUrunKimligi}
      ]);
      expect(_parametreler('paywall_closed'), isEmpty);
    });

    testWidgets('yetki yok: tamamlanmadı, sonra kapatınca kapanış sayılır',
        (tester) async {
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(kaynak: PaywallKaynak.profil),
          overrides: [
            subscriptionProvider
                .overrideWith((_) async => SubscriptionStatus.none),
            paketSatinAliciProvider.overrideWithValue(
                (_, _) async => SatinAlmaSonucu.yetkiYok),
          ]);

      await tester.tap(find.text(l10n.paywallContinue));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      expect(_parametreler('purchase_started'), [
        {'reason': 'profile_row'}
      ]);
      expect(_parametreler('purchase_completed'), isEmpty);

      await tester.tap(find.byIcon(Icons.arrow_back_rounded));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));

      expect(find.byType(PaywallScreen), findsNothing);
      expect(_parametreler('paywall_closed'), [
        {'reason': 'profile_row'}
      ]);
    });

    testWidgets('almadan kapatma: paywall_closed{reason}', (tester) async {
      await _paywallAc(tester,
          ekran: const PaywallScreen(kaynak: PaywallKaynak.tanitim),
          overrides: [
            subscriptionProvider
                .overrideWith((_) async => SubscriptionStatus.none),
          ]);

      // `MaterialPageRoute` diyalog değil: simge ← (dokunuş rotası).
      await tester.tap(find.byIcon(Icons.arrow_back_rounded));
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));

      expect(find.byType(PaywallScreen), findsNothing);
      expect(_parametreler('paywall_closed'), [
        {'reason': 'intro'}
      ]);
    });

    testWidgets('başarılı geri yükleme de sonuçtur: kapanış sayılmaz',
        (tester) async {
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(kaynak: PaywallKaynak.kilitKarti),
          overrides: [
            subscriptionProvider
                .overrideWith((_) async => SubscriptionStatus.none),
            geriYukleyiciProvider.overrideWithValue((_) async => true),
          ]);

      await tester.tap(find.text(l10n.restorePurchases));
      await _kutlamaBitsin(tester);

      expect(find.byType(PaywallScreen), findsNothing,
          reason: 'kurulum: geri yükleme ekranı `true` ile kapatır');
      expect(_parametreler('purchases_restored'), [
        {'found': 'true'}
      ]);
      expect(_parametreler('paywall_closed'), isEmpty,
          reason: '`acPaywall` `true` döndürürken ölçüm "sonuçsuz" demesin');
    });
  });

  group('"deneme süren bitti" bağlam satırı', () {
    testWidgets('çağıran ölçtüyse ve sunucu "abone değil" diyorsa çizilir',
        (tester) async {
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(
              kaynak: PaywallKaynak.tanitim, denemeBitti: true),
          overrides: [
            subscriptionProvider.overrideWith(
                (_) async => SubscriptionStatus.fromJson({'active': false})),
          ]);

      expect(find.text(l10n.paywallTrialEnded), findsOneWidget);
      expect(find.text(l10n.trialBannerTitle), findsNothing);
    });

    testWidgets('çağıran istemediyse çizilmez — ekran kendisi UYDURMAZ',
        (tester) async {
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(kaynak: PaywallKaynak.tanitim),
          overrides: [
            subscriptionProvider.overrideWith(
                (_) async => SubscriptionStatus.fromJson({'active': false})),
          ]);

      expect(find.text(l10n.paywallTrialEnded), findsNothing);
    });

    testWidgets('deneme SÜRÜYORSA çizilmez: iki çelişik cümle yan yana durmaz',
        (tester) async {
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(
              kaynak: PaywallKaynak.tanitim, denemeBitti: true),
          overrides: [
            subscriptionProvider.overrideWith((_) async =>
                SubscriptionStatus.fromJson({
                  'active': true,
                  'is_trial': true,
                  'trial_days_left': 1,
                })),
          ]);

      expect(find.text(l10n.trialBannerTitle), findsOneWidget,
          reason: 'kurulum: geri sayım bandı çiziliyor');
      expect(find.text(l10n.paywallTrialEnded), findsNothing);
    });

    testWidgets('sunucu ABONE diyorsa çizilmez', (tester) async {
      // Başka cihazda alınmış abonelik: "deneme bitti" artık söylenecek
      // gerçek değil.
      final l10n = _tr();
      await _paywallAc(tester,
          ekran: const PaywallScreen(
              kaynak: PaywallKaynak.tanitim, denemeBitti: true),
          overrides: [
            subscriptionProvider.overrideWith((_) async =>
                SubscriptionStatus.fromJson(
                    {'active': true, 'product_id': _kUrunKimligi})),
          ]);

      expect(find.text(l10n.paywallTrialEnded), findsNothing);
    });

    // Bağlam cümlesi sunucunun OKUNMUŞ "abone değil" cevabına bağlı: durum
    // yüklenirken ya da okunamamışken "deneme bitti" ölçülmemiş bir şeyi
    // söylerdi (o anda ödemiş bir aboneye de denk gelebilir).
    for (final (ad, durum) in [
      ('okunamadıysa', () async => SubscriptionStatus.bilinmiyor),
      ('yükleniyorsa', () => Completer<SubscriptionStatus>().future),
    ]) {
      testWidgets('sunucu $ad çizilmez', (tester) async {
        final l10n = _tr();
        await _paywallAc(tester,
            ekran: const PaywallScreen(
                kaynak: PaywallKaynak.tanitim, denemeBitti: true),
            overrides: [subscriptionProvider.overrideWith((_) => durum())]);

        expect(find.text(l10n.paywallTrialEnded), findsNothing);
      });
    }
  });
}
