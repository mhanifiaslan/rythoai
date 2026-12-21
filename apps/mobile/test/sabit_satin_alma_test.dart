// Satın alma düğmesi ekranın ALTINA sabit (2026-12-21).
//
// Ölçülen kusur: "Rytho+ ile devam et" dokuz özellik satırının ve plan
// kutularının altındaydı; kaydırmayan kullanıcı düğmeyi hiç görmüyordu.
// Sahip: "Biz adama aldırmaya çalışıyoruz ama alma linkini ya da butonunu
// gizliyormuşuz gibi."
//
// Ölçü EN KÖTÜ hâlde alınıyor: küçük telefon (375×667, iPhone SE) ve test
// yazı tipi (her harf punto kadar geniş kare — içerik cihazdakinden uzun).
// Düğme burada kaydırmadan görünüyorsa her telefonda görünür.
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:purchases_flutter/purchases_flutter.dart';
import 'package:rytho/core/subscription.dart';
import 'package:rytho/core/wallet.dart';
import 'package:rytho/features/paywall/paywall_acilis.dart';
import 'package:rytho/features/paywall/paywall_screen.dart';
import 'package:rytho/features/paywall/token_store_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/widgets/atlas_widgets.dart' show GoldButton;

AppLocalizations _tr() => lookupAppLocalizations(const Locale('tr'));

const _kBaglam = PresentedOfferingContext('default', null, null);
const _kAylik = Package(
  'rytho_plus_monthly',
  PackageType.monthly,
  StoreProduct(
      'rytho_plus_monthly', 'aylık', 'Aylık', 249.99, '₺249,99', 'TRY'),
  _kBaglam,
);
const _kYillik = Package(
  'rytho_plus_annual',
  PackageType.annual,
  StoreProduct(
      'rytho_plus_annual', 'yıllık', 'Yıllık', 1999.99, '₺1.999,99', 'TRY'),
  _kBaglam,
);

const _kEkran = Size(375, 667);

Future<void> _ciz(WidgetTester tester, List<Package> paketler) =>
    _kur(tester, const PaywallScreen(kaynak: PaywallKaynak.tanitim), [
      subscriptionProvider.overrideWith((_) async => SubscriptionStatus.none),
      offeringsProvider.overrideWith((_) async => paketler),
      walletProvider.overrideWith((_) async => WalletStatus.unknown),
    ]);

Future<void> _kur(
    WidgetTester tester, Widget ekran, List<Override> gecersizler) async {
  tester.view.physicalSize = _kEkran * 2;
  tester.view.devicePixelRatio = 2;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ProviderScope(
    retry: (_, _) => null,
    overrides: gecersizler,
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
        data: MediaQuery.of(context).copyWith(disableAnimations: true),
        child: child!,
      ),
      home: ekran,
    ),
  ));
  // `pumpAndSettle` YASAK: yıldız alanı sonsuz döner.
  await tester.pump();
  await tester.pump(const Duration(seconds: 1));
}

/// Öğe ekranın İÇİNDE mi (kaydırmadan görünür mü)?
void _ekranda(WidgetTester tester, Finder f, String ad) {
  final r = tester.getRect(f);
  expect(r.top, greaterThanOrEqualTo(0), reason: '$ad ekranın üstünde');
  expect(r.bottom, lessThanOrEqualTo(_kEkran.height),
      reason: '$ad ekranın altında kalıyor — kaydırmadan görünmüyor');
}

void main() {
  testWidgets('küçük ekranda düğme ve fiyat KAYDIRMADAN görünür',
      (tester) async {
    final l10n = _tr();
    await _ciz(tester, const [_kAylik, _kYillik]);

    final dugme = find.widgetWithText(GoldButton, l10n.paywallContinue);
    expect(dugme, findsOneWidget);
    _ekranda(tester, dugme, 'satın alma düğmesi');

    // Fiyat düğmenin HEMEN üstünde: plan kutuları ekran dışındayken
    // kullanıcı neye bastığını buradan okur (mağaza kuralı).
    final ozet = find.textContaining('₺249,99');
    final ozetCubukta = find.descendant(
        of: find.ancestor(of: dugme, matching: find.byType(Column)).first,
        matching: ozet);
    expect(ozetCubukta, findsOneWidget,
        reason: 'seçili planın fiyatı düğmeyle aynı çubukta değil');
    _ekranda(tester, ozetCubukta, 'fiyat özeti');
    expect(tester.getRect(ozetCubukta).bottom,
        lessThanOrEqualTo(tester.getRect(dugme).top));
    expect(find.textContaining(l10n.planMonthly), findsWidgets);
  });

  testWidgets('liste kayınca düğme yerinde durur', (tester) async {
    final l10n = _tr();
    await _ciz(tester, const [_kAylik, _kYillik]);
    final dugme = find.widgetWithText(GoldButton, l10n.paywallContinue);
    final once = tester.getRect(dugme);
    await tester.drag(find.byType(ListView), const Offset(0, -600));
    await tester.pump();
    expect(tester.getRect(dugme), once, reason: 'düğme listeyle birlikte kaydı');
  });

  testWidgets('"Planı değiştir" plan kutularını görünür alana getirir',
      (tester) async {
    final l10n = _tr();
    await _ciz(tester, const [_kAylik, _kYillik]);
    final degistir = find.text(l10n.paywallChangePlan);
    expect(degistir, findsOneWidget);
    await tester.tap(degistir);
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    // Yıllık plan kutusunun başlığı (özet çubuğu yalnız seçili AYLIĞI
    // söylüyor, yani bu metin yalnız plan kutusunda).
    _ekranda(tester, find.text(l10n.planAnnual), 'yıllık plan kutusu');
  });

  testWidgets('tek planda "Planı değiştir" YOK (sahte karar sunulmaz)',
      (tester) async {
    final l10n = _tr();
    await _ciz(tester, const [_kAylik]);
    expect(find.text(l10n.paywallChangePlan), findsNothing);
    _ekranda(tester, find.widgetWithText(GoldButton, l10n.paywallContinue),
        'satın alma düğmesi');
  });

  testWidgets('kredi mağazası: satın alma düğmesi küçük ekranda KAYDIRMADAN '
      'görünür', (tester) async {
    final l10n = _tr();
    const urunler = [
      StoreProduct('rytho_tokens_small', '50', '50 kredi', 79.99, '₺96', 'TRY'),
      StoreProduct('rytho_tokens_medium', '100', '100 kredi', 139.99, '₺168',
          'TRY'),
      StoreProduct('rytho_tokens_large', '200', '200 kredi', 249.99, '₺300',
          'TRY'),
    ];
    await _kur(tester, const TokenStoreScreen(), [
      walletProvider.overrideWith((_) async => WalletStatus.none),
      tokenPacksProvider.overrideWith((_) async => urunler),
      subscriptionProvider
          .overrideWith((_) async => const SubscriptionStatus(active: true)),
    ]);
    final dugme = find.text(l10n.storeBuyWithPrice('₺96'));
    expect(dugme, findsOneWidget);
    _ekranda(tester, dugme, 'kredi satın alma düğmesi');
  });
}
