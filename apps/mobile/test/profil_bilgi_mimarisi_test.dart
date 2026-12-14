// Profilin bilgi mimarisi bekçileri (D3/D4, sahip onayı 2026-12-13).
//
// Ölçülen kusur: profil 3 kart, 3 grup başlığı ve 11 satırdı; cihaz turu 1
// (`34e754c`) kartları birleştirdi ama satır sayısı önce de sonra da 11'di,
// çünkü SAYIYI tutan bir test yoktu. Sahibin tarifi "10 değil 3-4 tane
// göreyim". Bu dosya beş şeyi çiviler:
//
//   1. Sayaç cırcırı: üst düzeyde TAM 4 satır, tek kart, grup başlığı yok.
//   2. Sıra: Rytho+ < Doğum kaydı < Bildirimler < Hesap.
//   3. Kayıpsızlık: eski 11 satırın Hesap'a inen 8'i orada SettingsRow olarak
//      duruyor; Hesabı sil sayfanın SON satırı ve TEK girişi.
//   4. Rytho+ satırının dört hâli × iki yön (paywall / Abonelik ekranı).
//   5. Tek sınıflandırıcı: profil ve Abonelik ekranı "kim deneme, kim abone"
//      kararını kendisi kurmaz.
//
// ⚠️ Bekçiler kararın KODDA durduğunu kanıtlar, ekranda doğru göründüğünü
// değil (K7 dersi). Yerleşim cihazda kapanır.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/plus_teklif.dart' show surecteSatinAlindiProvider;
import 'package:rytho/core/providers.dart';
import 'package:rytho/core/subscription.dart';
import 'package:rytho/core/wallet.dart';
import 'package:rytho/features/paywall/paywall_acilis.dart' show PaywallKaynak;
import 'package:rytho/features/paywall/paywall_screen.dart';
import 'package:rytho/features/profile/hesap_ekrani.dart';
import 'package:rytho/features/profile/profile_screen.dart';
import 'package:rytho/features/profile/subscription_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/theme/rytho_tokens.dart';
import 'package:rytho/widgets/common.dart' show SettingsRow;
import 'package:rytho/widgets/glass.dart' show GlassPanel;

final _tr = AppLocalizationsTr();

/// Kaynak bekçisi bir şeyin YOKLUĞUNU ararken kendi açıklama yorumuna
/// takılmasın: tam satır yorumları atılır.
String _yorumsuz(String yol) => File(yol)
    .readAsStringSync()
    .replaceAll('\r\n', '\n')
    .split('\n')
    .where((s) => !s.trimLeft().startsWith('//'))
    .join('\n');

const profilOrnegi = <String, dynamic>{
  'displayName': 'Zeynep',
  'username': 'zeynep',
  'birthDate': '1988-03-07',
  'streakCount': 3,
};

const _cuzdan =
    WalletStatus(allowance: 12, purchased: 0, monthlyAllowance: 100);

class RotaGozcusu extends NavigatorObserver {
  final itilenler = <Route<dynamic>>[];

  @override
  void didPush(Route<dynamic> route, Route<dynamic>? previousRoute) =>
      itilenler.add(route);
}

/// İtilen rotanın SAYFASI — monte edilmeden (paywall_acilis_test deseni):
/// paywall'ın kendisi RevenueCat ister, burada yalnız NEREYE gidildiği
/// ölçülüyor.
Widget itilenSayfa(Route<dynamic> rota, BuildContext context) =>
    switch (rota) {
      final MaterialPageRoute<dynamic> r => r.builder(context),
      final PageRouteBuilder<dynamic> r => r.pageBuilder(
          context, kAlwaysCompleteAnimation, kAlwaysDismissedAnimation),
      _ => throw StateError('beklenmeyen rota: ${rota.runtimeType}'),
    };

/// Profil ya da Hesap ekranını pompalar. Kitle sınıflandırıcının YERİNE
/// geçer (sky_hiyerarsi_test deseni): sınıflandırıcının kendisi
/// `authStateProvider` üzerinden Firebase ister ve kendi testinde
/// (`teklif_kitlesi_test`) ölçülüyor.
///
/// Yükseklik uzun: Hesap ekranının son satırı kısa pencerede tembel
/// listede hiç kurulmazdı.
Future<RotaGozcusu> profilPompala(
  WidgetTester tester, {
  Widget? ana,
  PlusTeklifKitlesi kitle = PlusTeklifKitlesi.ucretsiz,
  Future<SubscriptionStatus>? abonelik,
  Future<WalletStatus>? cuzdan,
  bool surecte = false,
  Map<String, dynamic> profil = profilOrnegi,
}) async {
  tester.view.physicalSize = const Size(390 * 3, 2000 * 3);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final gozcu = RotaGozcusu();
  await tester.pumpWidget(ProviderScope(
    overrides: [
      profileProvider.overrideWith((ref) => Stream.value(profil)),
      subscriptionProvider.overrideWith(
          (ref) => abonelik ?? Future.value(SubscriptionStatus.none)),
      walletProvider
          .overrideWith((ref) => cuzdan ?? Future.value(_cuzdan)),
      plusTeklifKitlesiProvider.overrideWithValue(kitle),
      surecteSatinAlindiProvider.overrideWith((ref) => surecte),
      uygulamaSurumuProvider.overrideWith((ref) async => '1.20.0 (54)'),
    ],
    child: MaterialApp(
      locale: const Locale('tr'),
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      supportedLocales: AppLocalizations.supportedLocales,
      theme: buildRythoTheme(),
      navigatorObservers: [gozcu],
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(disableAnimations: true),
        child: child!,
      ),
      // `kullanici`: Firebase başlatılmadan ekran — oturum yok.
      home: ana ?? ProfileScreen(kullanici: () => null),
    ),
  ));
  await tester.pump();
  await tester.pump(RythoMotion.base);
  return gozcu;
}

/// Teklif hâlindeki satırın başlığı: başlık hapıyla aynı glif + "Rytho+'a geç".
final _teklifBasligi = '✦ ${_tr.subGoPlus}';

void main() {
  group('sayaç cırcırı — üst düzey', () {
    testWidgets('TAM 4 SettingsRow, TEK kart, grup başlığı YOK',
        (tester) async {
      await profilPompala(tester);
      expect(find.byType(SettingsRow), findsNWidgets(4),
          reason: 'profil 11 satırdan 4\'e indi; geri kayış buradan görünür');
      expect(find.byType(GlassPanel), findsOneWidget,
          reason: 'dört satır tek kartta; ikinci kart yoğunluğu geri getirir');
      for (final baslik in [
        _tr.accountGroupYours,
        _tr.profileSectionPrefs,
        kMarka,
      ]) {
        expect(find.text(baslik), findsNothing,
            reason: '"$baslik" grup başlığı Hesap ekranına ait');
      }
    });

    testWidgets('sıra: Rytho+ < Doğum kaydı < Bildirimler < Hesap',
        (tester) async {
      await profilPompala(tester);
      double dy(String baslik) => tester
          .getTopLeft(find.widgetWithText(SettingsRow, baslik))
          .dy;
      final sira = [
        dy(_teklifBasligi),
        dy(_tr.birthRecord),
        dy(_tr.notifications),
        dy(_tr.accountSection),
      ];
      expect(sira, orderedEquals([...sira]..sort()));
      // Eşitlik sıra sayılmaz: iki satır üst üste binmişse yukarıdaki
      // sıralama yeşil kalırdı.
      expect(sira.toSet(), hasLength(4));
    });

    testWidgets('Hesap satırı alt yazısı içini sayar ve Hesap ekranını açar',
        (tester) async {
      final gozcu = await profilPompala(tester);
      expect(find.text(_tr.accountRowSubtitle), findsOneWidget);
      final once = gozcu.itilenler.length;
      await tester.tap(find.widgetWithText(SettingsRow, _tr.accountSection));
      expect(gozcu.itilenler.length, once + 1);
      expect(
          itilenSayfa(gozcu.itilenler.last,
              tester.element(find.byType(ProfileScreen))),
          isA<HesapEkrani>());
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets('başlık "Profil" — sekme ve hukuk metinleriyle aynı ad',
        (tester) async {
      await profilPompala(tester);
      expect(find.widgetWithText(AppBar, _tr.tabProfile), findsOneWidget);
      expect(find.text('Sicil'), findsNothing);
    });
  });

  group('kayıpsızlık — Hesap ekranı', () {
    final sekizi = [
      _tr.personalInfo,
      _tr.signInMethodsRow,
      _tr.privacy,
      _tr.languageAndSounds,
      _tr.profileFeedback,
      _tr.about,
      _tr.signOut,
      _tr.deleteAccount,
    ];

    testWidgets('sekiz satırın her biri bir SettingsRow; başka satır yok',
        (tester) async {
      await profilPompala(tester, ana: HesapEkrani(kullanici: () => null));
      for (final ad in sekizi) {
        expect(find.widgetWithText(SettingsRow, ad), findsOneWidget,
            reason: '"$ad" Hesap ekranında kayboldu');
      }
      expect(find.byType(SettingsRow), findsNWidgets(sekizi.length));
    });

    testWidgets('Hesabı sil sayfanın SON satırı (Play silme sayfası "en '
        'alttaki satır" diyor)', (tester) async {
      await profilPompala(tester, ana: HesapEkrani(kullanici: () => null));
      final sil =
          tester.getTopLeft(find.widgetWithText(SettingsRow, _tr.deleteAccount));
      for (final ad in sekizi.where((a) => a != _tr.deleteAccount)) {
        expect(
            tester.getTopLeft(find.widgetWithText(SettingsRow, ad)).dy,
            lessThan(sil.dy),
            reason: '"$ad" Hesabı sil\'in altına kaymış');
      }
    });

    testWidgets('Oturumu kapat satırında ok işareti YOK (sayfa değil '
        'diyalog açar); Hesabı sil\'de VAR', (tester) async {
      await profilPompala(tester, ana: HesapEkrani(kullanici: () => null));
      Finder ok(String ad) => find.descendant(
          of: find.widgetWithText(SettingsRow, ad),
          matching: find.byIcon(Icons.chevron_right_rounded));
      expect(ok(_tr.signOut), findsNothing);
      expect(ok(_tr.deleteAccount), findsOneWidget);
    });

    testWidgets('Hakkında satırı sürümü gösterir', (tester) async {
      await profilPompala(tester, ana: HesapEkrani(kullanici: () => null));
      expect(
          find.descendant(
              of: find.widgetWithText(SettingsRow, _tr.about),
              matching: find.text('1.20.0 (54)')),
          findsOneWidget);
    });

    test('Hesabı sil TEK girişten açılır: hesap_ekrani.dart', () {
      final cagiranlar = <String>[];
      for (final f in Directory('lib').listSync(recursive: true)) {
        if (f is! File || !f.path.endsWith('.dart')) continue;
        final yol = f.path.replaceAll(r'\', '/');
        if (yol.endsWith('/delete_account.dart')) continue;
        if (_yorumsuz(yol).contains('showDeleteAccountSheet(')) {
          cagiranlar.add(yol);
        }
      }
      expect(cagiranlar, ['lib/features/profile/hesap_ekrani.dart']);
    });
  });

  group('Rytho+ satırı — dört hâl', () {
    Future<Widget> dokun(WidgetTester tester, RotaGozcusu gozcu,
        String baslik) async {
      final once = gozcu.itilenler.length;
      await tester.tap(find.widgetWithText(SettingsRow, baslik));
      expect(gozcu.itilenler.length, once + 1);
      return itilenSayfa(
          gozcu.itilenler.last, tester.element(find.byType(ProfileScreen)));
    }

    for (final kitle in [
      PlusTeklifKitlesi.ucretsiz,
      PlusTeklifKitlesi.deneme,
      PlusTeklifKitlesi.eskiAbone,
    ]) {
      testWidgets('${kitle.name}: "✦ Rytho+\'a geç" → paywall, kaynak profil',
          (tester) async {
        final gozcu = await profilPompala(tester,
            kitle: kitle,
            abonelik: Future.value(kitle == PlusTeklifKitlesi.deneme
                ? const SubscriptionStatus(active: true, trialDaysLeft: 2)
                : SubscriptionStatus.none));
        expect(find.text(_tr.profileSubscriptionRow), findsNothing);
        final sayfa = await dokun(tester, gozcu, _teklifBasligi);
        expect(sayfa, isA<PaywallScreen>());
        expect((sayfa as PaywallScreen).kaynak, PaywallKaynak.profil);
        await tester.pumpWidget(const SizedBox.shrink());
      });
    }

    for (final kitle in [
      PlusTeklifKitlesi.abone,
      PlusTeklifKitlesi.bilinmiyor,
    ]) {
      testWidgets('${kitle.name}: teklif dili ve ✦ YOK → Abonelik ekranı',
          (tester) async {
        final gozcu = await profilPompala(tester, kitle: kitle);
        expect(find.textContaining(_tr.subGoPlus), findsNothing);
        expect(find.textContaining('✦'), findsNothing);
        final sayfa = await dokun(tester, gozcu, _tr.profileSubscriptionRow);
        expect(sayfa, isA<SubscriptionScreen>());
        await tester.pumpWidget(const SizedBox.shrink());
      });
    }

    testWidgets('ekran okuyucu teklif satırında glifin adını OKUMAZ: '
        '"Rytho+\'a geç"', (tester) async {
      final semantik = tester.ensureSemantics();
      await profilPompala(tester);
      expect(find.text(_teklifBasligi), findsOneWidget,
          reason: 'görünen başlık glifli kalır');
      // Satır dokunulabilir tek düğüm: başlık, alt yazı ve değer tek
      // etikette birleşir — etiket başlığın GLİFSİZ hâliyle başlar.
      expect(
          find.bySemanticsLabel(
              RegExp('^${RegExp.escape(_tr.subGoPlus)}(\n|\$)')),
          findsOneWidget);
      expect(find.bySemanticsLabel(RegExp('✦')), findsNothing);
      semantik.dispose();
    });

    testWidgets('süreçte satın alındı: ücretsiz okunsa da teklif YOK '
        '(sunucu yakalayana kadar ödemiş kullanıcıya satış satırı yok)',
        (tester) async {
      await profilPompala(tester, surecte: true);
      expect(find.textContaining(_tr.subGoPlus), findsNothing);
      expect(find.text(_tr.profileSubscriptionRow), findsOneWidget);
    });
  });

  group('plusSatiri — saf işlev', () {
    const w = AsyncValue.data(_cuzdan);
    PlusSatiri satir(PlusTeklifKitlesi k,
            {int? gun, bool surecte = false,
            AsyncValue<WalletStatus> cuzdan = w}) =>
        plusSatiri(
            kitle: k,
            surecteSatinAlindi: surecte,
            denemeGunu: gun,
            cuzdan: cuzdan,
            l10n: _tr);

    test('ücretsiz: kişiye özel alt yazı, değer yalnız bakiye', () {
      final s = satir(PlusTeklifKitlesi.ucretsiz);
      expect(s.teklif, isTrue);
      expect(s.baslik, _teklifBasligi);
      expect(s.altYazi, _tr.profilePlusFreeSubtitle);
      expect(s.deger, _tr.tokenBalanceChip(12));
      expect(s.baslikSemantik, _tr.subGoPlus);
      expect(satir(PlusTeklifKitlesi.abone).baslikSemantik,
          _tr.profileSubscriptionRow);
    });

    test('deneme: kalan gün; 1 gün → "son 24 saat" (sunucu yukarı yuvarlar)',
        () {
      expect(satir(PlusTeklifKitlesi.deneme, gun: 2).altYazi,
          _tr.profilePlusTrialDays(2));
      expect(satir(PlusTeklifKitlesi.deneme, gun: 1).altYazi,
          _tr.plusInviteTrialTitle);
      expect(satir(PlusTeklifKitlesi.deneme, gun: 2).teklif, isTrue);
    });

    test('eski abone: üyeliğin sona erdi', () {
      expect(satir(PlusTeklifKitlesi.eskiAbone).altYazi,
          _tr.plusInviteLapsedTitle);
    });

    test('abone: yönetim satırı "Rytho+ · bakiye"; bilinmiyor "— · —"', () {
      final a = satir(PlusTeklifKitlesi.abone);
      expect(a.teklif, isFalse);
      expect(a.baslik, _tr.profileSubscriptionRow);
      expect(a.altYazi, isNull);
      expect(a.deger, '$kPlusAdi · ${_tr.tokenBalanceChip(12)}');
      expect(
          satir(PlusTeklifKitlesi.bilinmiyor,
                  cuzdan: const AsyncValue.loading())
              .deger,
          '— · —');
    });

    test('süreç bayrağı teklif kitlelerini BİLİNMİYOR gibi çizer, aboneye '
        'dokunmaz', () {
      for (final k in [
        PlusTeklifKitlesi.ucretsiz,
        PlusTeklifKitlesi.deneme,
        PlusTeklifKitlesi.eskiAbone,
      ]) {
        final s = satir(k, gun: 2, surecte: true);
        expect(s.teklif, isFalse, reason: k.name);
        expect(s.deger, startsWith('— · '), reason: k.name);
      }
      expect(satir(PlusTeklifKitlesi.abone, surecte: true).deger,
          startsWith(kPlusAdi));
    });
  });

  group('tek sınıflandırıcı', () {
    // "Kim deneme, kim abone" kararının biçimleri: `active`e bakmak, ürün
    // kimliğini ya da deneme gününü KARŞILAŞTIRMAK. Değeri GÖSTERMEK
    // (planın adı, kalan gün) serbest — karar değil.
    final karar = RegExp(r'\.active\b|productId!?\s*(==|!=)|'
        r'productId!?\??\.is(Not)?Empty|trialDaysLeft\s*(==|!=)');

    test('profile_screen.dart kendi kararını kurmaz', () {
      expect(karar.allMatches(_yorumsuz(
              'lib/features/profile/profile_screen.dart')).map((m) => m[0]),
          isEmpty);
    });

    test('Abonelik ekranının durum sınıfı kendi kararını kurmaz', () {
      final k = _yorumsuz('lib/features/profile/subscription_screen.dart');
      // Dosyanın başındaki adres ve ad yardımcıları ürün kimliğini BİÇİMLER
      // (Play sku'su, plan adı) — sınıflandırma değil; bekçi durum sınıfına
      // bakar.
      final sinif = k.substring(k.indexOf('class _SubscriptionScreenState'));
      expect(karar.allMatches(sinif).map((m) => m[0]), isEmpty);
      expect(sinif, contains('durumunKitlesi('));
    });

    test('durumunKitlesi: FORCE_PLUS aboneyi deneme saymaz; denemede iade '
        'edileni abone saymaz; okunamayan bilinmiyor', () {
      expect(durumunKitlesi(const SubscriptionStatus(active: true)),
          PlusTeklifKitlesi.abone);
      expect(
          durumunKitlesi(const SubscriptionStatus(
              active: true, productId: 'rytho_plus_monthly', trialDaysLeft: 2)),
          PlusTeklifKitlesi.deneme);
      expect(durumunKitlesi(SubscriptionStatus.bilinmiyor),
          PlusTeklifKitlesi.bilinmiyor);
      expect(
          durumunKitlesi(
              const SubscriptionStatus(
                  active: false, productId: 'rytho_plus_monthly')),
          PlusTeklifKitlesi.eskiAbone);
      expect(durumunKitlesi(SubscriptionStatus.none),
          PlusTeklifKitlesi.ucretsiz);
    });
  });

  group('Doğum kaydı sayfası — yaşadığın şehir oraya indi', () {
    test('kaynak: residence satırı doğum kaydı sayfasında, profilde değil',
        () {
      final dogum =
          _yorumsuz('lib/features/profile/birth_record_screen.dart');
      expect(dogum, contains('showResidenceDialog(context, ref)'));
      expect(dogum, contains('l10n.residenceCityTitle'));
      expect(_yorumsuz('lib/features/profile/profile_screen.dart'),
          isNot(contains('showResidenceDialog')));
    });
  });
}
