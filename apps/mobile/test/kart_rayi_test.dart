// Kart rayı bekçileri (2026-12-19): yerleşim kararları ve günlük tek turun
// kapıları. Ekran testleri (sky_hiyerarsi, atlas_dizin) rayı GERÇEK ağaçta
// ölçüyor ama orada animasyonlar kapalı — turun kendisi yalnız burada
// koşuyor.
//
// Kural (motion_test ile aynı): sürekli animatörlü ağaçta `pumpAndSettle`
// YOK; tur da kendini yeniden kurduğu için süreli `pump` adımları.
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/theme/rytho_tokens.dart';
import 'package:rytho/widgets/kart_rayi.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'sky_hiyerarsi_test.dart' show yorumsuz;

final _tr = AppLocalizationsTr();

/// Test turunun duraktaki beklemesi (okuma süresinin tabanı).
const _bekleme = Duration(seconds: 6);

String get _bugun => DateTime.now().toIso8601String().substring(0, 10);

/// Uzunlukları FARKLI kartlar: eşit boy bekçisi ancak böyle bir şey ölçer.
List<Widget> _kartlar(int adet, {List<int>? dokunulan}) => [
  for (var i = 0; i < adet; i++)
    GestureDetector(
      key: ValueKey('kart$i'),
      onTap: () => dokunulan?.add(i),
      child: ColoredBox(
        color: Colors.black12,
        child: Text('kart $i ${'uzun kelime ' * (i * 6)}'),
      ),
    ),
];

OtomatikGecis _tur({bool etkin = true, String anahtar = 'test'}) =>
    OtomatikGecis(anahtar: anahtar, etkin: etkin, bekleme: (_) => _bekleme);

/// Rayı dikey bir listenin içinde kurar (ekranlardaki gibi). [ust] rayın
/// üstündeki boşluk: dikey kaydırma testinde ray ekranda kalsın diye.
Future<void> _kur(
  WidgetTester tester, {
  required Widget ray,
  Widget? ikinci,
  double genislik = 320,
  double olcek = 1,
  bool azalt = false,
  bool erisilebilir = false,
  double ust = 0,
  Map<String, Object> tercihler = const {},
}) async {
  SharedPreferences.setMockInitialValues(tercihler);
  tester.view.physicalSize = Size(genislik, 800);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    MaterialApp(
      locale: const Locale('tr'),
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      supportedLocales: AppLocalizations.supportedLocales,
      builder: (context, child) => MediaQuery(
        data: MediaQuery.of(context).copyWith(
          textScaler: TextScaler.linear(olcek),
          disableAnimations: azalt,
          accessibleNavigation: erisilebilir,
        ),
        child: child!,
      ),
      home: Scaffold(
        body: ListView(
          children: [
            SizedBox(height: ust),
            ray,
            ?ikinci,
            // Dış liste kaydırılabilsin (dikey kaydırma testi).
            const SizedBox(height: 2000),
          ],
        ),
      ),
    ),
  );
  // Tercih okuma + ilk değerlendirme.
  await tester.pump();
  await tester.pump();
}

/// Rayın kendi (yatay) kaydırıcısı.
/// `skipOffstage: false`: üstüne sayfa itilen rota sahne dışına çıkar ve
/// ray yine ölçülebilmeli.
Finder get _yatay => find.byWidgetPredicate(
  (w) => w is Scrollable && w.axisDirection == AxisDirection.right,
  skipOffstage: false,
);

double _ofset(WidgetTester tester, [int sira = 0]) =>
    tester.state<ScrollableState>(_yatay.at(sira)).position.pixels;

/// Bir kare: süreli adımın sonunu "bitti" saydırır.
const _kare = Duration(milliseconds: 16);

/// Bir duraktaki beklemeyi ve ardından gelen geçişi bitirir.
///
/// İki tuzak, ikisi de ölçüldü: (1) ticker başlangıç anını `forward()`dan
/// SONRAKİ ilk karede alır — ilk `pump()` o yüzden; (2) süre TAM dolduğu
/// karede değer 1,0 olur ama durum `completed` OLMAZ (benzetim `t > süre`
/// ister) — `_kare` o yüzden. İkisi atlanırsa her adım bir durak geride
/// kalır ve test turun hiç başlamadığını sanar.
Future<void> _birDurak(WidgetTester tester) async {
  await tester.pump();
  await tester.pump(_bekleme + _kare);
  await tester.pump();
  await tester.pump(RythoMotion.route * 2);
  await tester.pump();
}

void main() {
  group('yerleşim', () {
    testWidgets('tek kart RAY DEĞİL: tam genişlik, kaydırma yok', (
      tester,
    ) async {
      // 1,3 ölçekte: kart tabanı (280 → 364) ekrana sığmıyor — ray yolu
      // tek karta açılsaydı burada kaydırıcı doğardı. 1,0'da iki yol aynı
      // görünüyor (mutasyonla ölçüldü).
      await _kur(tester, olcek: 1.3, ray: KartRayi(kartlar: _kartlar(1)));
      expect(
        _yatay,
        findsNothing,
        reason: 'sıradaki kart yokken kaydırma vaadi yalan',
      );
      expect(
        tester.getSize(find.byKey(const ValueKey('kart0'))).width,
        320 - 2 * RythoSpace.lg,
      );
    });

    testWidgets('dizin karoları sığıyorsa SABİT satır, eşit genişlik', (
      tester,
    ) async {
      await _kur(
        tester,
        genislik: 400,
        ray: KartRayi(duzen: KartRayiDuzeni.dizin, kartlar: _kartlar(2)),
      );
      expect(_yatay, findsNothing, reason: 'gizli kaydırma alanı');
      final a = tester.getSize(find.byKey(const ValueKey('kart0')));
      final b = tester.getSize(find.byKey(const ValueKey('kart1')));
      expect(a.width, b.width);
      expect(a.height, b.height, reason: 'eşit boy');
    });

    testWidgets('aynı iki karo büyük yazıda sığmaz → ray', (tester) async {
      await _kur(
        tester,
        genislik: 320,
        olcek: 1.3,
        ray: KartRayi(duzen: KartRayiDuzeni.dizin, kartlar: _kartlar(2)),
      );
      expect(
        _yatay,
        findsOneWidget,
        reason: 'karo tabanı yazı ölçeğiyle büyümüyor',
      );
    });

    testWidgets('tek kart düzeni: 320 dp\'de kart 256, sıradakinin kenarı '
        'görünür; kartlar EŞİT boyda', (tester) async {
      await _kur(tester, ray: KartRayi(kartlar: _kartlar(3)));
      expect(_yatay, findsOneWidget);
      final boylar = [
        for (var i = 0; i < 3; i++)
          tester.getSize(find.byKey(ValueKey('kart$i'))),
      ];
      expect(boylar.map((b) => b.width), everyElement(256.0));
      expect(
        boylar.map((b) => b.height),
        everyElement(boylar.last.height),
        reason: 'kısa kart uzun kartın boyuna gerilmiyor',
      );
      // Sıradaki kartın sol kenarı ekranın içinde.
      expect(
        tester.getTopLeft(find.byKey(const ValueKey('kart1'))).dx,
        lessThan(320),
      );
      // Gösterge: durak başına bir bölme, düğme rolünde.
      for (final e in ['1/3', '2/3', '3/3']) {
        expect(find.bySemanticsLabel(e), findsOneWidget);
      }
    });

    testWidgets('ray kart gölgesini KIRPMAZ (Clip.none)', (tester) async {
      // Kalkık yüzeyin gölgesi kartın 12 px altına düşüyor (2026-12-20);
      // kaydırma görünümünün varsayılan `hardEdge`'i onu rayın dibinde
      // keserdi.
      await _kur(tester, ray: KartRayi(kartlar: _kartlar(3)));
      final kaydirma = tester.widget<SingleChildScrollView>(find.ancestor(
          of: find.byKey(const ValueKey('kart0')),
          matching: find.byType(SingleChildScrollView)));
      expect(kaydirma.clipBehavior, Clip.none);
    });
  });

  group('günlük tek tur', () {
    testWidgets('durak durak ilerler, SON kartta durur ve günü işaretler', (
      tester,
    ) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      expect(_ofset(tester), 0);
      expect(
        find.byTooltip(_tr.storyPause),
        findsOneWidget,
        reason: 'kendiliğinden hareket eden içerikte durdurma düğmesi',
      );

      await _birDurak(tester);
      final bir = _ofset(tester);
      expect(bir, 256 + RythoSpace.sm, reason: 'ilk geçiş bir kart');

      await _birDurak(tester);
      final iki = _ofset(tester);
      final konum = tester.state<ScrollableState>(_yatay).position;
      expect(iki, konum.maxScrollExtent, reason: 'son durak kaydırma sınırı');

      // Son kartta durdu: başa SARMAZ, düğme kalkar.
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), iki);
      expect(find.byTooltip(_tr.storyPause), findsNothing);

      final t = await SharedPreferences.getInstance();
      expect(t.getString('kartRayi.tur.test'), '$_bugun|');
    });

    testWidgets('bugün tur yapıldıysa HİÇ kıpırdamaz', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
        tercihler: {'kartRayi.tur.test': '$_bugun|'},
      );
      await _birDurak(tester);
      expect(_ofset(tester), 0);
      expect(find.byTooltip(_tr.storyPause), findsNothing);
    });

    testWidgets('dün yapılmış tur bugünü kapatmaz', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
        tercihler: {'kartRayi.tur.test': '2000-01-01|'},
      );
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0));
    });

    OtomatikGecis surumlu(String surum) => OtomatikGecis(
      anahtar: 'test',
      surum: surum,
      etkin: true,
      bekleme: (_) => _bekleme,
    );

    testWidgets('bugün ESKİ sürümle yapıldıysa yeni sürüme yeni tur; işaret '
        'yeni sürümü taşır', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: surumlu('yeni')),
        tercihler: {'kartRayi.tur.test': '$_bugun|eski'},
      );
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0));
      final t = await SharedPreferences.getInstance();
      expect(t.getString('kartRayi.tur.test'), '$_bugun|yeni');
    });

    testWidgets('bugün AYNI sürümle yapıldıysa tur yok', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: surumlu('ayni')),
        tercihler: {'kartRayi.tur.test': '$_bugun|ayni'},
      );
      await _birDurak(tester);
      expect(_ofset(tester), 0);
    });

    testWidgets('hareket azaltma: tur yok, düğme yok', (tester) async {
      await _kur(
        tester,
        azalt: true,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await _birDurak(tester);
      expect(_ofset(tester), 0);
      expect(find.byTooltip(_tr.storyPause), findsNothing);
    });

    testWidgets('ekran okuyucu gezinmesi: tur yok', (tester) async {
      await _kur(
        tester,
        erisilebilir: true,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await _birDurak(tester);
      expect(_ofset(tester), 0);
    });

    testWidgets('sekme arkadayken tur yok; öne gelince başlar', (tester) async {
      final etkin = ValueNotifier(false);
      addTearDown(etkin.dispose);
      await _kur(
        tester,
        ray: ValueListenableBuilder<bool>(
          valueListenable: etkin,
          builder: (_, e, _) => KartRayi(
            kartlar: _kartlar(3),
            otomatik: _tur(etkin: e),
          ),
        ),
      );
      await _birDurak(tester);
      expect(_ofset(tester), 0, reason: 'gizli sekme kendi kendine kaydı');

      etkin.value = true;
      await tester.pump();
      await tester.pump();
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0));
    });

    testWidgets('üstte başka sayfa varken bekler; sayfa kapanınca BAŞTAN '
        'bekler (biriken süreyle atlamaz)', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.pump();
      await tester.pump(_bekleme ~/ 2);
      final nav = tester.state<NavigatorState>(find.byType(Navigator));
      nav.push(
        MaterialPageRoute<void>(
          builder: (_) => const Scaffold(body: Text('üst sayfa')),
        ),
      );
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      await tester.pump(_bekleme * 2);
      expect(_ofset(tester), 0, reason: 'görünmeyen ray kaydı');

      nav.pop();
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      // Yarım bekleme sayılmaz: dönüşten sonra süresinin dörtte üçü yetmez
      // (sıfırlanmasaydı kalan yarım dolar, kart kayardı).
      await tester.pump();
      await tester.pump(_bekleme * 3 ~/ 4);
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      expect(_ofset(tester), 0, reason: 'durduran kapı süreyi sıfırlamadı');
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0));
    });

    testWidgets('karta dokunuş turu KALICI bitirir', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.tap(find.byKey(const ValueKey('kart0')));
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), 0);
      final t = await SharedPreferences.getInstance();
      expect(
        t.getString('kartRayi.tur.test'),
        '$_bugun|',
        reason: 'ilgilenen kullanıcıya bugün tur yok',
      );
    });

    testWidgets('rayı elle YATAY kaydırmak turu kalıcı bitirir', (
      tester,
    ) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.drag(_yatay, const Offset(-300, 0));
      await tester.pump();
      await tester.pump(RythoMotion.route * 4);
      final elle = _ofset(tester);
      expect(elle, greaterThan(0), reason: 'sürükleme kaydırmadı');
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), elle, reason: 'elle kaydırandan sonra tur sürdü');
      expect(find.byTooltip(_tr.storyPause), findsNothing);
    });

    testWidgets('rayın üstünden DİKEY kaydırma turu bitirmez, bekletir', (
      tester,
    ) async {
      await _kur(
        tester,
        ust: 60,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.drag(
        find.byKey(const ValueKey('kart0')),
        const Offset(0, -40),
      );
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      await _birDurak(tester);
      expect(
        _ofset(tester),
        greaterThan(0),
        reason: 'sayfayı kaydıran parmak turu öldürdü',
      );
    });

    testWidgets('geçiş sırasında karta dokunuş YUTULUR ve turu bitirir', (
      tester,
    ) async {
      final dokunulan = <int>[];
      await _kur(
        tester,
        ray: KartRayi(
          kartlar: _kartlar(3, dokunulan: dokunulan),
          otomatik: _tur(),
        ),
      );
      await tester.pump();
      await tester.pump(_bekleme + _kare);
      await tester.pump();
      await tester.pump(RythoMotion.route ~/ 3);
      final orta = _ofset(tester);
      expect(orta, inExclusiveRange(0, 264), reason: 'geçiş başlamadı');
      await tester.tap(
        find.byKey(const ValueKey('kart1')),
        warnIfMissed: false,
      );
      expect(
        dokunulan,
        isEmpty,
        reason: 'altından kayan kart niyet edilmeden açıldı',
      );
      await tester.pump(RythoMotion.route * 2);
      await _birDurak(tester);
      expect(_ofset(tester), 264, reason: 'dokunuştan sonra tur sürdü');
    });

    testWidgets('Duraklat bekletir, Oynat sürdürür', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.tap(find.byTooltip(_tr.storyPause));
      await tester.pump();
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), 0);
      expect(
        find.byTooltip(_tr.storyPlay),
        findsOneWidget,
        reason: 'etiket EYLEMİ söyler',
      );

      await tester.tap(find.byTooltip(_tr.storyPlay));
      await tester.pump();
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0));
    });

    testWidgets('iki ray görünürken aynı anda YALNIZ biri kayar', (
      tester,
    ) async {
      await _kur(
        tester,
        ray: KartRayi(
          kartlar: _kartlar(3),
          otomatik: _tur(anahtar: 'a'),
        ),
        ikinci: KartRayi(
          kartlar: _kartlar(3),
          otomatik: _tur(anahtar: 'b'),
        ),
      );
      await _birDurak(tester);
      final ilk = [_ofset(tester, 0), _ofset(tester, 1)];
      expect(
        ilk.where((o) => o > 0),
        hasLength(1),
        reason: 'iki ray birden kıpırdadı',
      );
      // Birincinin turu bitince ikinci başlar.
      for (var i = 0; i < 4; i++) {
        await _birDurak(tester);
      }
      expect(_ofset(tester, 0), greaterThan(0));
      expect(
        _ofset(tester, 1),
        greaterThan(0),
        reason: 'sıradaki ray hiç başlamadı',
      );
    });
  });

  group('kaynak bekçisi — kart_rayi.dart', () {
    final k = yorumsuz('lib/widgets/kart_rayi.dart');

    test('ray ortak bileşen: abonelik bilmez', () {
      // Kilit ve bedel KARTIN işi (çağıran verir). Ray abonelik okusaydı
      // "bilinmiyor" hâlinde ne çizeceğine o karar verirdi ve dört yüzeyin
      // kapı kuralı (plus_kapisi_test) burada beşinci kez yazılırdı.
      // `Provider` çıplak aranmaz: `SingleTickerProviderStateMixin`e takılır.
      for (final yasak in [
        'subscription',
        'aboneHali',
        'PlusHali',
        'riverpod',
        'ref.watch',
      ]) {
        expect(k, isNot(contains(yasak)), reason: '$yasak rayda');
      }
    });

    test(
      'hareket tek yoldan: konumaGit (sıfır süre animateTo\'yu fırlatır)',
      () {
        expect(k, isNot(contains('animateTo(')));
        expect(k, isNot(contains('jumpTo(')));
        expect(k, contains('konumaGit('));
        // Bekleme denetleyicide: zamanlayıcı sekme arkadayken de sayardı.
        expect(k, isNot(contains('Timer(')));
      },
    );
  });

  group('dışarıdan yönlendirme', () {
    testWidgets('karta(i): o karta gider ve günün turunu bitirir', (
      tester,
    ) async {
      final d = KartRayiDenetleyici();
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), denetleyici: d, otomatik: _tur()),
      );
      d.karta(2);
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      final konum = tester.state<ScrollableState>(_yatay).position;
      expect(konum.pixels, konum.maxScrollExtent);
      await _birDurak(tester);
      expect(konum.pixels, konum.maxScrollExtent);
      expect(find.byTooltip(_tr.storyPause), findsNothing);
    });

    testWidgets('ray kurulmadan verilen istek ilk yerleşimden sonra uygulanır '
        '(bildirimle soğuk açılış)', (tester) async {
      final d = KartRayiDenetleyici()..karta(1);
      await _kur(
        tester,
        azalt: true,
        ray: KartRayi(kartlar: _kartlar(3), denetleyici: d),
      );
      await tester.pump();
      expect(_ofset(tester), 256 + RythoSpace.sm);
    });

    testWidgets('hareket azaltmada karta(i) ANINDA varır', (tester) async {
      final d = KartRayiDenetleyici();
      await _kur(
        tester,
        azalt: true,
        ray: KartRayi(kartlar: _kartlar(3), denetleyici: d),
      );
      d.karta(1);
      expect(_ofset(tester), 256 + RythoSpace.sm);
      expect(tester.takeException(), isNull);
    });

    testWidgets('gösterge bölmesine dokunuş o durağa gider', (tester) async {
      await _kur(
        tester,
        azalt: true,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.tap(find.bySemanticsLabel('3/3'));
      await tester.pump();
      final konum = tester.state<ScrollableState>(_yatay).position;
      expect(konum.pixels, konum.maxScrollExtent);
    });
  });
}
