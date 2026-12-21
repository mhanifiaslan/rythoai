// "Yaşadığın şehir" akışı doğum şehrini soruyormuş gibi görünüyordu
// (sahip bildirdi, 2026-12-21): pencerenin alan etiketi "Doğum şehri",
// arama sayfası "Doğduğun şehrin adını yazmaya başla" diyordu. Alan natal
// veriye dokunmaz; etiket kullanıcıya doğum kaydını değiştirdiğini
// düşündürüyordu. Aynı tek cümle Çevrem'in kişi formunda da başkasının
// doğum yerini "doğduğun" diye soruyordu.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/city_directory.dart';
import 'package:rytho/core/providers.dart';
import 'package:rytho/features/profile/residence_dialog.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/theme/rytho_tokens.dart';
import 'package:rytho/widgets/city_search_field.dart';

final _tr = AppLocalizationsTr();

Widget _uygulama(Widget govde) => MaterialApp(
      locale: const Locale('tr'),
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      supportedLocales: AppLocalizations.supportedLocales,
      theme: buildRythoTheme(),
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(disableAnimations: true),
        child: child!,
      ),
      home: Scaffold(body: govde),
    );

void main() {
  test('üç amacın üç ayrı yönergesi var; yaşanan şehir doğumu anmıyor', () {
    final yonergeler = {
      _tr.citySearchPrompt,
      _tr.citySearchPromptResidence,
      _tr.citySearchPromptPerson,
    };
    expect(yonergeler, hasLength(3));
    expect(_tr.citySearchPromptResidence, contains('Yaşadığın'));
    expect(_tr.citySearchPromptResidence.toLowerCase(),
        isNot(contains('doğ')));
    expect(_tr.residenceCityField.toLowerCase(), isNot(contains('doğ')));
  });

  for (final (amac, beklenen) in [
    (SehirAramaAmaci.kendiDogumYeri, _tr.citySearchPrompt),
    (SehirAramaAmaci.yasadigiYer, _tr.citySearchPromptResidence),
    (SehirAramaAmaci.kisininDogumYeri, _tr.citySearchPromptPerson),
  ]) {
    testWidgets('arama sayfası $amac için kendi yönergesini gösterir',
        (tester) async {
      final dizin = (await tester.runAsync(CityDirectory.load))!;
      await tester.pumpWidget(_uygulama(Builder(
        builder: (context) => TextButton(
            onPressed: () => showCitySearch(context,
                amac: amac, yukle: () async => dizin),
            child: const Text('AÇ')),
      )));
      await tester.tap(find.text('AÇ'));
      await tester.pump();
      await tester.pump(RythoMotion.route);
      await tester.pump();

      expect(find.text(beklenen), findsOneWidget);
    });
  }

  testWidgets('yaşadığın şehir penceresinin alanı "Doğum şehri" demez',
      (tester) async {
    await tester.pumpWidget(ProviderScope(
      overrides: [
        profileProvider.overrideWith((ref) => Stream.value(const {})),
      ],
      child: _uygulama(Consumer(
        builder: (context, ref, _) => TextButton(
            onPressed: () => showResidenceDialog(context, ref),
            child: const Text('AÇ')),
      )),
    ));
    await tester.tap(find.text('AÇ'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    final alan = tester.widget<TextField>(find.byType(TextField));
    expect(alan.decoration?.labelText, _tr.residenceCityField);
    expect(find.text(_tr.onboardingCity), findsNothing);
  });

  // Pencere gerçek dizini isolate'ta yükler, testte açılamaz; çağıranın
  // hangi amacı verdiği bu yüzden kaynaktan tutulur. Parametrenin
  // varsayılanı olmadığı için amaç vermeyen çağrı zaten derlenmez.
  test('çağıranlar doğru amacı veriyor', () {
    String oku(String yol) => File(yol).readAsStringSync();
    expect(oku('lib/features/profile/residence_dialog.dart'),
        contains('amac: SehirAramaAmaci.yasadigiYer'));
    expect(oku('lib/features/people/person_form_screen.dart'),
        contains('amac: SehirAramaAmaci.kisininDogumYeri'));
    expect(oku('lib/features/profile/birth_record_screen.dart'),
        contains('amac: SehirAramaAmaci.kendiDogumYeri'));
    expect(oku('lib/features/onboarding/onboarding_wizard.dart'),
        contains('amac: SehirAramaAmaci.kendiDogumYeri'));
  });
}
