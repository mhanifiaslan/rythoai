// İngilizce arayüzde özel noktaların HAM kerykeion adıyla görünmemesi.
//
// Kusur simülatörde mağaza görseli çekilirken görüldü (2026-12-21): Açılar
// ekranı İngilizcede "Saturn — True_North_Lunar_Node", "Ascendant —
// Medium_Coeli" basıyordu. Türkçe dal `*_tr` alanını okuduğu için hiçbir
// Türkçe test bunu göremezdi — bekçi o yüzden İngilizce koşuyor ve Türkçe
// dalın DEĞİŞMEDİĞİNİ de ayrıca tutuyor.
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/features/atlas/atlas_screen.dart'
    show aspectPairLabel, kNoktaAdiEn, planetSignLabel;
import 'package:rytho/l10n/app_localizations.dart';

Future<String> _etiket(WidgetTester tester, String dil,
    String Function(BuildContext) kur) async {
  late String sonuc;
  await tester.pumpWidget(MaterialApp(
    localizationsDelegates: const [
      AppLocalizations.delegate,
      GlobalMaterialLocalizations.delegate,
      GlobalWidgetsLocalizations.delegate,
      GlobalCupertinoLocalizations.delegate,
    ],
    supportedLocales: AppLocalizations.supportedLocales,
    locale: Locale(dil),
    home: Builder(builder: (c) {
      sonuc = kur(c);
      return const SizedBox();
    }),
  ));
  return sonuc;
}

void main() {
  testWidgets('İngilizce açı çiftinde ham kerykeion adı YOK', (tester) async {
    final etiket = await _etiket(
        tester,
        'en',
        (c) => aspectPairLabel(c, {
              'p1': 'Medium_Coeli', 'p1_tr': 'Tepe Noktası (MC)',
              'p2': 'True_North_Lunar_Node', 'p2_tr': 'Kuzey Ay Düğümü',
            }));
    expect(etiket, 'Midheaven (MC) — North Node');
    expect(etiket.contains('_'), isFalse);
  });

  testWidgets('İngilizce gezegen etiketi özel noktayı okunur yazar',
      (tester) async {
    final etiket = await _etiket(
        tester,
        'en',
        (c) => planetSignLabel(c, {
              'name': 'Imum_Coeli', 'name_tr': 'IC', 'sign_tr': 'Koç',
            }));
    expect(etiket, startsWith('IC — '));
  });

  testWidgets('İngilizcede gezegen adı olduğu gibi kalır', (tester) async {
    final etiket = await _etiket(
        tester,
        'en',
        (c) => aspectPairLabel(c, {
              'p1': 'Saturn', 'p1_tr': 'Satürn',
              'p2': 'Ascendant', 'p2_tr': 'Yükselen',
            }));
    expect(etiket, 'Saturn — Ascendant');
  });

  testWidgets('Türkçe dal DEĞİŞMEDİ: `*_tr` alanı okunur', (tester) async {
    final etiket = await _etiket(
        tester,
        'tr',
        (c) => aspectPairLabel(c, {
              'p1': 'Medium_Coeli', 'p1_tr': 'Tepe Noktası (MC)',
              'p2': 'Saturn', 'p2_tr': 'Satürn',
            }));
    expect(etiket, 'Tepe Noktası (MC) — Satürn');
  });

  test('tablo backend\'in alt çizgili BÜTÜN özel noktalarını kapsıyor', () {
    // Backend `astro_service.PLANET_TR` anahtarlarından alt çizgi taşıyanlar.
    // Yeni bir özel nokta eklenirse burası ve tablo birlikte güncellenir.
    const altCizgili = {
      'Mean_Lilith', 'True_North_Lunar_Node', 'True_South_Lunar_Node',
      'Medium_Coeli', 'Imum_Coeli',
    };
    expect(kNoktaAdiEn.keys.toSet(), altCizgili);
    for (final ad in kNoktaAdiEn.values) {
      expect(ad.contains('_'), isFalse, reason: ad);
    }
  });
}
