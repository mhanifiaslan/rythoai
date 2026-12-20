// Kart rayı bekçileri (2026-12-19): yerleşim kararları, otomatik geçişin
// kapıları ve konum göstergesi. Ekran testleri (sky_hiyerarsi, atlas_dizin)
// rayı GERÇEK ağaçta ölçüyor ama orada animasyonlar kapalı — turun kendisi
// yalnız burada koşuyor.
//
// 2026-12-20: "günde bir tur, son kartta durur" kuralı kalktı (sahip:
// "otomatik geçişler olmuyor"). Yeni kural her ziyarette döngü; testler
// ikisinin farkını tek tek çiviler.
//
// Kural (motion_test ile aynı): sürekli animatörlü ağaçta `pumpAndSettle`
// YOK; tur da kendini yeniden kurduğu için süreli `pump` adımları.
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/theme/rytho_tokens.dart';
import 'package:rytho/widgets/common.dart' show SectionHeader;
import 'package:rytho/widgets/kart_rayi.dart';

import 'sky_hiyerarsi_test.dart' show yorumsuz;

final _tr = AppLocalizationsTr();

/// Test turunun duraktaki beklemesi (okuma süresinin tabanı).
const _bekleme = Duration(seconds: 6);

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
}) async {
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
  // İlk yerleşim + ilk değerlendirme (kare sonrası geri çağırma).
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

  group('otomatik geçiş', () {
    testWidgets('durak durak ilerler; son karttan sonra BAŞA döner ve sürer', (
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
      final konum = tester.state<ScrollableState>(_yatay).position;
      expect(_ofset(tester), konum.maxScrollExtent,
          reason: 'son durak kaydırma sınırı');

      // Eski kural burada DURUYORDU ve ekran bir daha kıpırdamıyordu.
      await _birDurak(tester);
      expect(_ofset(tester), 0, reason: 'son karttan başa dönmedi');
      await _birDurak(tester);
      expect(_ofset(tester), bir, reason: 'ikinci tur başlamadı');
      expect(find.byTooltip(_tr.storyPause), findsOneWidget);
    });

    testWidgets('ray kalıcı kayıt TUTMAZ: aynı gün yeniden kurulan ray yine '
        'kayar', (tester) async {
      // Eski kural günde bir turu tercih deposuna yazıyordu; ikinci açılışta
      // ray hiç kıpırdamıyordu (ölçüldü, simülatör, 2026-12-20).
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await _birDurak(tester);
      await _birDurak(tester);
      await _birDurak(tester);
      await tester.pumpWidget(const SizedBox());
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0));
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

    testWidgets('otomatik geçişsiz ara hâl (Atlas iskeleti) kullanıcının '
        'durdurmasını SİLMEZ', (tester) async {
      // İnceleme (2026-12-20): abonelik yeniden okunurken ray iskelete
      // (otomatik: null) gidip dönüyor; bu "ziyaret kapandı" sayılınca
      // karoya dokunup dönen kullanıcının önünde ray kendiliğinden kayıyordu.
      final tur = ValueNotifier(true);
      addTearDown(tur.dispose);
      await _kur(
        tester,
        ray: ValueListenableBuilder<bool>(
          valueListenable: tur,
          builder: (_, v, _) =>
              KartRayi(kartlar: _kartlar(3), otomatik: v ? _tur() : null),
        ),
      );
      await tester.tap(find.byKey(const ValueKey('kart0')));
      await tester.pump();
      tur.value = false;
      await tester.pump();
      await tester.pump();
      tur.value = true;
      await tester.pump();
      await tester.pump();
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), 0, reason: 'iskelet dönüşü durdurmayı sildi');
      expect(find.byTooltip(_tr.storyPlay), findsOneWidget);
    });

    testWidgets('durdurulmuş ray dış listede ekrandan çıkıp dönünce '
        'DURDURULMUŞ kalır (atılmaz)', (tester) async {
      // İnceleme (2026-12-20): Gökyüzü/Atlas tembel liste; uzun okumanın
      // sonuna kaydırılınca bölüm atılıyor, dönüşte yeni durum turu
      // baştan başlatıyordu.
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await _birDurak(tester);
      final konum = _ofset(tester);
      expect(konum, greaterThan(0), reason: 'senaryo kurulmadı');
      await tester.tap(find.byTooltip(_tr.storyPause));
      await tester.pump();
      // Dokunuşun mürekkep halkası sürerken InkWell rayı zaten tutar
      // (ölçüldü: o sırada atılmıyordu, bekçi kör kalıyordu); halka söner.
      await tester.pump(const Duration(seconds: 2));
      final dis = tester.state<ScrollableState>(
        find.byWidgetPredicate(
          (w) => w is Scrollable && w.axisDirection == AxisDirection.down,
        ),
      );
      dis.position.jumpTo(1800);
      await tester.pump();
      await tester.pump();
      expect(find.byType(KartRayi), findsNothing,
          reason: 'senaryo kurulmadı: ray ekrandan çıkmadı');
      dis.position.jumpTo(0);
      await tester.pump();
      await tester.pump();
      await _birDurak(tester);
      expect(find.byTooltip(_tr.storyPlay), findsOneWidget,
          reason: 'ray atılıp yeniden kuruldu, durdurma unutuldu');
      expect(_ofset(tester), konum);
    });

    testWidgets('karta dokunuş bu ziyarette DURDURUR; düğme "Oynat" olur', (
      tester,
    ) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.tap(find.byKey(const ValueKey('kart0')));
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), 0, reason: 'ilgilenen kullanıcının önünden kaydı');
      expect(find.byTooltip(_tr.storyPlay), findsOneWidget,
          reason: 'duran ray kullanıcı isterse yeniden dönebilmeli');
    });

    testWidgets('durdurulan ray YENİ ziyarette yeniden kayar (sekme dönüşü)', (
      tester,
    ) async {
      final etkin = ValueNotifier(true);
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
      await tester.tap(find.byKey(const ValueKey('kart0')));
      await _birDurak(tester);
      expect(_ofset(tester), 0);

      etkin.value = false;
      await tester.pump();
      await tester.pump();
      etkin.value = true;
      await tester.pump();
      await tester.pump();
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0),
          reason: 'önceki ziyaretin "durdur"u taşındı');
    });

    testWidgets('uygulama arka plandan dönünce durdurulan ray yeniden kayar', (
      tester,
    ) async {
      addTearDown(() => tester.binding
          .handleAppLifecycleStateChanged(AppLifecycleState.resumed));
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.tap(find.byKey(const ValueKey('kart0')));
      await _birDurak(tester);
      expect(_ofset(tester), 0);

      for (final durum in const [
        AppLifecycleState.inactive,
        AppLifecycleState.hidden,
        AppLifecycleState.paused,
        AppLifecycleState.hidden,
        AppLifecycleState.inactive,
        AppLifecycleState.resumed,
      ]) {
        tester.binding.handleAppLifecycleStateChanged(durum);
        await tester.pump();
      }
      await tester.pump();
      await _birDurak(tester);
      expect(_ofset(tester), greaterThan(0));
    });

    testWidgets('bildirim perdesi (inactive → resumed) ziyareti YENİLEMEZ', (
      tester,
    ) async {
      addTearDown(() => tester.binding
          .handleAppLifecycleStateChanged(AppLifecycleState.resumed));
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.tap(find.byKey(const ValueKey('kart0')));
      await tester.pump();
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
      await tester.pump();
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pump();
      await _birDurak(tester);
      expect(_ofset(tester), 0, reason: 'perdeyi çekmek "durdur"u sildi');
    });

    testWidgets('üstte açılıp kapanan sayfa ziyareti YENİLEMEZ: karta dokunup '
        'dönen kullanıcıya ray kaymaz', (tester) async {
      await _kur(
        tester,
        ray: KartRayi(kartlar: _kartlar(3), otomatik: _tur()),
      );
      await tester.tap(find.byKey(const ValueKey('kart0')));
      await tester.pump();
      final nav = tester.state<NavigatorState>(find.byType(Navigator));
      nav.push(
        MaterialPageRoute<void>(
          builder: (_) => const Scaffold(body: Text('dayanak')),
        ),
      );
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      nav.pop();
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), 0);
    });

    testWidgets('rayı elle YATAY kaydırmak bu ziyarette durdurur', (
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
      expect(find.byTooltip(_tr.storyPlay), findsOneWidget);
    });

    testWidgets('rayın üstünden DİKEY kaydırma turu durdurmaz, bekletir', (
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

    testWidgets('geçiş sırasında karta dokunuş YUTULUR ve turu durdurur', (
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

    testWidgets('Duraklat durdurur, Oynat sürdürür', (tester) async {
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

    testWidgets('iki ray görünürken aynı anda YALNIZ biri kayar; tur bitince '
        'sıra ötekine geçer', (tester) async {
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
      expect(_ofset(tester, 0), greaterThan(0));
      expect(_ofset(tester, 1), 0, reason: 'iki ray birden kıpırdadı');

      await _birDurak(tester); // birinci son kartta
      await _birDurak(tester); // birinci başa döner, sırayı devreder
      expect(_ofset(tester, 0), 0, reason: 'birinci başa dönmedi');

      await _birDurak(tester);
      expect(_ofset(tester, 1), greaterThan(0),
          reason: 'sıra ikinci raya geçmedi — biri sonsuza dek dönüyor');
      expect(_ofset(tester, 0), 0, reason: 'iki ray birden kıpırdadı');
    });

    testWidgets('sırası gelmemiş rayda "Oynat" sırayı ALIR', (tester) async {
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
      // İkinci rayı durdur, sonra oynat: kullanıcı BU rayı istedi.
      await tester.tap(find.byKey(const ValueKey('kart0')).at(1));
      await tester.pump();
      await tester.tap(find.byTooltip(_tr.storyPlay));
      await tester.pump();
      await _birDurak(tester);
      expect(_ofset(tester, 1), greaterThan(0), reason: 'Oynat sırayı almadı');
      expect(_ofset(tester, 0), 0, reason: 'iki ray birden kıpırdadı');
    });
  });

  group('gösterge', () {
    Widget baslikli({required int adet, OtomatikGecis? otomatik}) => KartRayi(
      kartlar: _kartlar(adet),
      otomatik: otomatik,
      ustSatir: (g) => Row(
        children: [const Expanded(child: Text('Başlık')), ?g],
      ),
    );

    testWidgets('noktalar başlık satırının SAĞ UCUNDA, kartların üstünde; '
        'düğme noktaların sağında', (tester) async {
      // Sahip (2026-12-20): rayın altındaki bölmeli çizgiler "hiç şık
      // gözükmüyor"; konum sağ üstte noktalarla.
      await _kur(tester, ray: baslikli(adet: 3, otomatik: _tur()));
      final baslik = tester.getRect(find.text('Başlık'));
      final ilk = tester.getRect(find.bySemanticsLabel('1/3'));
      final son = tester.getRect(find.bySemanticsLabel('3/3'));
      final kart = tester.getRect(find.byKey(const ValueKey('kart0')));
      expect(ilk.left, greaterThan(baslik.left));
      expect(ilk.center.dy, closeTo(baslik.center.dy, 16),
          reason: 'noktalar başlıkla aynı satırda değil');
      expect(son.bottom, lessThanOrEqualTo(kart.top),
          reason: 'gösterge kartların altına inmiş');
      final dugme = tester.getRect(find.byTooltip(_tr.storyPause));
      expect(dugme.left, greaterThanOrEqualTo(son.right - 0.5));
    });

    testWidgets('EKRANLARIN başlığında (SectionHeader) noktalar ve düğme '
        'başlık metniyle aynı hizada; düğme 44 pt', (tester) async {
      // Simülatörde görüldü (2026-12-20): başlık satırı alta hizalıyken
      // Material düğmeyi sessizce 48'e büyütüyor, noktalar başlığın ~16 pt
      // üstünde süzülüyordu. Yukarıdaki test kendi ORTALI satırını kurduğu
      // için bunu göremezdi; burada Atlas'ın kullandığı başlık var.
      await _kur(
        tester,
        ray: KartRayi(
          kartlar: _kartlar(3),
          otomatik: _tur(),
          ustSatir: (g) => SectionHeader('Başlık', trailing: g, sagdaSabit: true),
        ),
      );
      final baslik = tester.getRect(find.text('Başlık'));
      final nokta = tester.getRect(find.bySemanticsLabel('2/3'));
      final dugme = tester.getRect(find.byTooltip(_tr.storyPause));
      expect(nokta.center.dy, closeTo(baslik.center.dy, 1));
      expect(dugme.center.dy, closeTo(baslik.center.dy, 1));
      expect(dugme.size, const Size(44, 44),
          reason: 'dokunma hedefi açık değil: Material yeniden büyütür');
    });

    testWidgets('uzun başlıkta gösterge yine SAĞ UÇTA; başlık kendi içinde '
        'sarar', (tester) async {
      // İnceleme (2026-12-20): SectionHeader `Wrap(spaceBetween)` iken
      // sığmayan gösterge alt satıra, SOLA iniyordu (320 dp'de "Diğer
      // sistemler" + 3 nokta + düğme).
      const uzun = 'Diğer sistemler ve biraz daha uzun bir başlık';
      await _kur(
        tester,
        olcek: 1.3,
        ray: KartRayi(
          kartlar: _kartlar(3),
          otomatik: _tur(),
          ustSatir: (g) => SectionHeader(uzun, trailing: g, sagdaSabit: true),
        ),
      );
      expect(tester.takeException(), isNull);
      final baslik = tester.getRect(find.text(uzun));
      final nokta = tester.getRect(find.bySemanticsLabel('2/3'));
      final dugme = tester.getRect(find.byTooltip(_tr.storyPause));
      expect(dugme.right, closeTo(320 - RythoSpace.xl, 0.5),
          reason: 'düğme satırın sağ ucunda değil');
      expect(nokta.left, greaterThan(baslik.right - 0.5));
      expect(nokta.center.dy, inInclusiveRange(baslik.top, baslik.bottom),
          reason: 'gösterge başlığın satırında değil');
    });

    testWidgets('başlık boyu düğmeden bağımsız: iskelet → veri ZIPLAMAZ', (
      tester,
    ) async {
      // İnceleme (2026-12-20): Atlas iskeletinde otomatik geçiş (düğme) yok;
      // satır düğmeyle uzasaydı veri gelince başlık 20 px büyürdü.
      final tur = ValueNotifier(false);
      addTearDown(tur.dispose);
      await _kur(
        tester,
        ray: ValueListenableBuilder<bool>(
          valueListenable: tur,
          builder: (_, v, _) => KartRayi(
            kartlar: _kartlar(3),
            otomatik: v ? _tur() : null,
            ustSatir: (g) => SectionHeader('Başlık', trailing: g, sagdaSabit: true),
          ),
        ),
      );
      final iskelet = tester.getSize(find.byType(SectionHeader)).height;
      expect(find.byTooltip(_tr.storyPause), findsNothing);
      tur.value = true;
      await tester.pump();
      await tester.pump();
      expect(find.byTooltip(_tr.storyPause), findsOneWidget);
      expect(tester.getSize(find.byType(SectionHeader)).height, iskelet);
    });

    testWidgets('etkin nokta UZUN hap: konum yalnız renkle söylenmez; her '
        'nokta ≥ 24 dp hedef', (tester) async {
      await _kur(tester, ray: baslikli(adet: 3));
      final etkin = tester.getSize(find.bySemanticsLabel('1/3'));
      final diger = tester.getSize(find.bySemanticsLabel('2/3'));
      expect(etkin.width, greaterThan(diger.width));
      expect(diger.width, greaterThanOrEqualTo(24));
      expect(diger.height, greaterThanOrEqualTo(24));
    });

    testWidgets('sıradaki kart yokken başlık çizilir, gösterge VERİLMEZ', (
      tester,
    ) async {
      Widget? alinan = const SizedBox();
      var cagrildi = false;
      await _kur(
        tester,
        ray: KartRayi(
          kartlar: _kartlar(1),
          otomatik: _tur(),
          ustSatir: (g) {
            cagrildi = true;
            alinan = g;
            return const Text('Başlık');
          },
        ),
      );
      expect(cagrildi, isTrue);
      expect(alinan, isNull, reason: 'tek kartta nokta yalan olur');
      expect(find.text('Başlık'), findsOneWidget);
      expect(find.bySemanticsLabel('1/1'), findsNothing);
    });

    testWidgets('sığan dizin karoları: başlık var, gösterge yok', (
      tester,
    ) async {
      Widget? alinan = const SizedBox();
      await _kur(
        tester,
        genislik: 400,
        ray: KartRayi(
          duzen: KartRayiDuzeni.dizin,
          kartlar: _kartlar(2),
          ustSatir: (g) {
            alinan = g;
            return const Text('Başlık');
          },
        ),
      );
      expect(_yatay, findsNothing);
      expect(alinan, isNull);
      expect(find.text('Başlık'), findsOneWidget);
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

    test('günlük kalıcı kayıt GERİ GELMEDİ: ray tercih deposu okumaz', () {
      // "Günde bir tur" kuralı kalktı (2026-12-20): tur ilk bakışta bitiyor,
      // ekran bir daha kıpırdamıyordu. Kayıt geri gelirse şikâyet döner.
      expect(k, isNot(contains('SharedPreferences')));
      expect(k, isNot(contains('shared_preferences')));
    });

    test('rayın göstergesi noktalar; bölmeli gösterge hikâyede kaldı', () {
      expect(k, isNot(contains('BolmeliGosterge')));
      expect(k, contains('class _RayNoktalari'));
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
    testWidgets('karta(i): o karta gider ve bu ziyaretin turunu durdurur', (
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
      expect(find.byTooltip(_tr.storyPlay), findsOneWidget);
    });

    testWidgets('bildirim: karta() sekme öne gelirken AYNI karede verilse de '
        'durdurma tutar', (tester) async {
      // İnceleme (2026-12-20): bildirim geri çağırması (karta) sekme
      // değişiminden önce kaydediliyor, rayın değerlendirmesi ondan sonra
      // koşuyor ve ziyaretin açılış kenarı durdurmayı siliyordu — kart
      // yönlendirilen kullanıcının önünden kayıyordu.
      final d = KartRayiDenetleyici();
      final etkin = ValueNotifier(false);
      addTearDown(etkin.dispose);
      await _kur(
        tester,
        ray: ValueListenableBuilder<bool>(
          valueListenable: etkin,
          builder: (_, e, _) => KartRayi(
            kartlar: _kartlar(3),
            denetleyici: d,
            otomatik: _tur(etkin: e),
          ),
        ),
      );
      WidgetsBinding.instance.addPostFrameCallback((_) => d.karta(1));
      etkin.value = true;
      await tester.pump();
      // Kaydırma animasyonu karta()'nın koştuğu karenin SONRAKİNDE başlar.
      await tester.pump();
      await tester.pump(RythoMotion.route * 2);
      final konum = _ofset(tester);
      expect(konum, greaterThan(0), reason: 'senaryo kurulmadı');
      await _birDurak(tester);
      await _birDurak(tester);
      expect(_ofset(tester), konum,
          reason: 'yönlendirilen kartın önünden ray kaydı');
      expect(find.byTooltip(_tr.storyPlay), findsOneWidget);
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

    testWidgets('gösterge noktasına dokunuş o durağa gider', (tester) async {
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
