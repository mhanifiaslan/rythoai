// Paylaşım kartında adres + QR + bağlantı (2026-12-27).
//
// Kart yalnız "RYTHO" taşıyordu: kartı gören kişinin uygulamayı bulacağı
// hiçbir yol yoktu. Bekçi üç kartın üçünde de ikisini birden arar — ortak
// marka bloğundan çıkan bir kart yeniden adressiz kalırdı.
//
// Kanıt PNG'leri yalnız RYTHO_KANIT_DIR verilince basılır (coin_toss_kanit
// ile aynı düzen): QR'ın GERÇEKTEN okunduğu oradan, dış çözücüyle ölçülür.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:rytho/core/deep_links.dart';
import 'package:rytho/features/share/share_card.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_en.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/widgets/chart/chart_data.dart';

const _gezegenler = [
  'Sun', 'Moon', 'Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn', //
  'Uranus', 'Neptune', 'Pluto', 'Chiron',
];

ChartRing _halka(ChartRingKind tur, double kayma) =>
    ChartRing(kind: tur, points: [
      for (var i = 0; i < _gezegenler.length; i++)
        ChartPoint(
          name: _gezegenler[i],
          localName: _gezegenler[i],
          absPosition: (i * 31 + kayma) % 360,
          signIndex: signIndexFromAny(null, (i * 31 + kayma) % 360),
          degreeInSign: (i * 31 + kayma) % 30,
        ),
    ]);

ChartData _cark({bool ikili = false}) => ChartData(
      rings: [
        _halka(ChartRingKind.natal, 10),
        if (ikili) _halka(ChartRingKind.transit, 22),
      ],
      houses: [
        for (var i = 0; i < 12; i++)
          ChartHouse(house: i + 1, absPosition: (i * 30) % 360.0),
      ],
      aspects: const [],
    );

final _uzunRapor = List.filled(
    60,
    'Güneş Yengeç burcunda ve dokuzuncu evde; bu yerleşim duygusal '
    'derinliği uzak ufuklara taşır. ').join();

/// İki satıra taşan başlık — devam sayfasının en dar hâli.
const _uzunBaslik = 'Yıl haritan: güneş dönüşünün bu yıl sana getirdiği tema';

Map<String, Widget> _kartlar() {
  final sayfalar = ReportShareCard.sayfalar(_uzunRapor, rozetli: true);
  Widget sayfa(int no) => ReportShareCard(
        title: _uzunBaslik,
        body: sayfalar[no - 1],
        dateLabel: '27 Aralık 2026',
        badges: const [
          ('Güneş', 'Yengeç'),
          ('Yıl evi', '9. ev'),
          ('Yükselen', 'Terazi'),
        ],
        glyph: '✦',
        sayfaNo: no,
        sayfaSayisi: sayfalar.length,
      );
  return {
    'gunluk': const ShareCard(
      signName: 'Yengeç',
      signGlyph: '♋',
      reading: 'Bugün bir şeyi bitirmek, yeni bir şeye başlamaktan daha iyi '
          'gelir. Ertelediğin konuşmayı öğleden sonraya bırakma.',
      dateLabel: '27 Aralık 2026',
      moonName: 'Dolunay',
    ),
    'rapor-1': sayfa(1),
    'rapor-2': sayfa(2),
    'cark': ChartShareCard(data: _cark(), title: 'Harita İnceleme'),
    'cark-ikili':
        ChartShareCard(data: _cark(ikili: true), title: 'Harita İnceleme'),
  };
}

final _anahtar = GlobalKey();

Future<void> _kur(WidgetTester tester, Widget kart, Locale dil) async {
  tester.view.physicalSize = const Size(1080, 1920);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(
    locale: dil,
    localizationsDelegates: AppLocalizations.localizationsDelegates,
    supportedLocales: AppLocalizations.supportedLocales,
    home: Material(child: RepaintBoundary(key: _anahtar, child: kart)),
  ));
  await tester.pump();
}

void main() {
  GoogleFonts.config.allowRuntimeFetching = false;

  test('bağlantı dile göre; kişiyi ele veren yol taşımaz', () {
    expect(kartBaglantisi(const Locale('tr')), 'https://rytho.app');
    expect(kartBaglantisi(const Locale('en')), 'https://rytho.app/en/');
  });

  test('görselin yanındaki metin bağlantıyı taşır', () {
    for (final l10n in [AppLocalizationsTr(), AppLocalizationsEn()]) {
      expect(l10n.shareText('https://rytho.app'), endsWith('https://rytho.app'));
    }
    final kaynak = File('lib/features/share/share_card.dart').readAsStringSync();
    expect(kaynak, contains('l10n.shareText(kartBaglantisi(locale))'));
  });

  for (final dil in const [Locale('tr'), Locale('en')]) {
    for (final ad in ['gunluk', 'rapor-1', 'rapor-2', 'cark', 'cark-ikili']) {
      testWidgets('$ad (${dil.languageCode}): adres ve QR kartta, taşma yok',
          (tester) async {
        await _kur(tester, _kartlar()[ad]!, dil);
        expect(tester.takeException(), isNull, reason: 'kart taştı');
        expect(find.text(kInviteHost), findsOneWidget);
        final qr = find.byType(KartQr);
        expect(tester.widget<KartQr>(qr).baglanti, kartBaglantisi(dil));
        // Tuvalin içinde ve telefonda okutulacak kadar büyük.
        final kutu = tester.getRect(qr);
        expect(kutu.width, greaterThanOrEqualTo(180));
        expect(kutu.right, lessThanOrEqualTo(1080));
        expect(kutu.bottom, lessThanOrEqualTo(1920));
      });
    }
  }

  // `Text` dar kutuda hata vermez, fazlasını sessizce dışarı çizer:
  // `takeException` bunu GÖRMEZ. Metnin istediği yükseklik ayrıca ölçülür.
  for (final no in [1, 2]) {
    testWidgets('dolu rapor sayfası $no: metin QR bloğunun altına girmez',
        (tester) async {
      await _kur(tester, _kartlar()['rapor-$no']!, const Locale('tr'));
      final govde = find.textContaining('Güneş Yengeç burcunda');
      final p = tester.renderObject<RenderParagraph>(govde);
      final istenen = p.getMaxIntrinsicHeight(p.size.width);
      final ust = tester.getTopLeft(govde).dy;
      expect(ust + istenen,
          lessThanOrEqualTo(tester.getTopLeft(find.byType(KartQr)).dy));
    });
  }

  final hedef = Platform.environment['RYTHO_KANIT_DIR'];
  testWidgets('kanıt PNG', skip: hedef == null, (tester) async {
    for (final stil in [
      RythoText.body(20),
      RythoText.body(20, w: FontWeight.w700),
      RythoText.display(20),
      RythoText.label(20),
      RythoText.mono(20),
    ]) {
      expect(stil.fontFamily, isNotNull);
    }
    await tester.runAsync(GoogleFonts.pendingFonts);
    for (final MapEntry(key: ad, value: kart) in _kartlar().entries) {
      for (final dil in const [Locale('tr'), Locale('en')]) {
        await _kur(tester, kart, dil);
        await tester.runAsync(GoogleFonts.pendingFonts);
        await tester.pump();
        final sinir = _anahtar.currentContext!.findRenderObject()!
            as RenderRepaintBoundary;
        await tester.runAsync(() async {
          final resim = await sinir.toImage();
          final bayt = await resim.toByteData(format: ui.ImageByteFormat.png);
          File('$hedef/$ad-${dil.languageCode}.png')
              .writeAsBytesSync(bayt!.buffer.asUint8List());
        });
      }
    }
  });
}
