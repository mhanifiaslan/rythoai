import 'dart:io';

import 'package:flutter/gestures.dart' show kLongPressTimeout;
import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart' show SemanticsAction, SemanticsNode;
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/providers.dart';
import 'package:rytho/features/sky/sign_story_screen.dart';
import 'package:rytho/features/sky/sky_now_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/widgets/bolmeli_gosterge.dart' show kBolmeHedefi;
import 'package:rytho/widgets/motion.dart' show okumaSuresi;

/// Asama A2'nin iki degismezi.
///
/// ## 1. Serit HIKAYE acar
///
/// Burc yuvarlaklari Instagram/WhatsApp hikaye halkasi gibi GORUNUYORDU ama
/// oyle davranmiyordu: dokununca ekranin 200 px asagisindaki bir bolumun
/// metni degisiyordu. Kullanicinin tarifi buydu. Artik tam ekran okuyucu
/// aciliyor ve metin KIRPILMIYOR — okuyucunun varlik sebebi bu.
///
/// ## 2. Akistaki "Su an" TEK SATIR kalir
///
/// Eskiden akisin sonunda 230 px'lik cark + ay evresi + retro cipleri + sekiz
/// aci cipi tek blok halinde duruyordu; olculen ~1500 px'in buyuk dilimi
/// buydu. Ozet buyurse ayni sorun geri gelir ve bu kimsenin gozune carpmaz.

const _uzunYorum = 'Bugun gokyuzunde belirgin bir gerilim var ve bu gerilim '
    'kararlarini hizlandirmaya calisacak. Acele etme. Ay Balik burcunda '
    'ilerlerken sezgin yuksek ama olculerin kaygan. Aksama dogru netlesir.';

Map<String, dynamic> _yorum(String key) => {
      'reading': '$key: $_uzunYorum',
      'moon_phase': {'emoji': '🌒', 'name': 'Hilal', 'illumination': '%18'},
    };

final _gokyuzu = <String, dynamic>{
  'moon_phase': {'emoji': '🌒', 'name': 'Hilal', 'illumination': '%18'},
  'retrogrades': ['Merkur', 'Satürn'],
  'aspects': [
    {'p1': 'Ay', 'aspect': 'kare', 'p2': 'Mars'},
    {'p1': 'Güneş', 'aspect': 'üçgen', 'p2': 'Jüpiter'},
    {'p1': 'Venüs', 'aspect': 'karşıt', 'p2': 'Plüton'},
    {'p1': 'Merkür', 'aspect': 'altmışlık', 'p2': 'Neptün'},
  ],
};

/// Otomatik gecis testleri icin kisa metin: `okumaSuresi` taban degeri
/// olan 6 saniyeye duser, test 30 saniye beklemek zorunda kalmaz.
Map<String, dynamic> _kisaYorum(String key) => {'reading': '$key: Sakin bir gun.'};

Widget _sarKisa(Widget child) => _sarGenel(child, _kisaYorum);

Widget _sar(Widget child) => _sarGenel(child, _yorum);

Widget _sarGenel(
        Widget child, Map<String, dynamic> Function(String) uretici,
        {bool hareketAzalt = false, bool ekranOkuyucu = false}) =>
    ProviderScope(
      // Riverpod 3 düşen sağlayıcıyı kendiliğinden yeniden dener; hata
      // dalını ("Tekrar dene") çizen test o bekleyişte takılı kalırdı.
      retry: (_, _) => null,
      overrides: [
        signHoroscopeProvider.overrideWith((ref, key) async => uretici(key)),
      ],
      child: MaterialApp(
        localizationsDelegates: const [
          AppLocalizations.delegate,
          GlobalMaterialLocalizations.delegate,
          GlobalWidgetsLocalizations.delegate,
          GlobalCupertinoLocalizations.delegate,
        ],
        supportedLocales: AppLocalizations.supportedLocales,
        locale: const Locale('tr'),
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(
            disableAnimations: hareketAzalt,
            accessibleNavigation: ekranOkuyucu,
          ),
          child: child!,
        ),
        home: Scaffold(body: child),
      ),
    );

/// Hareket azaltma AÇIK, kısa metin.
Widget _sarKisaAzaltilmis(Widget child) =>
    _sarGenel(child, _kisaYorum, hareketAzalt: true);

/// `AstrolabeSpinner` surekli doner — `pumpAndSettle` hicbir zaman donmez.
Future<void> _bekle(WidgetTester tester) async {
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 400));
  await tester.pump(const Duration(milliseconds: 400));
}

void main() {
  group('hikaye okuyucu', () {
    testWidgets('istenen burcta acilir', (tester) async {
      // Serit sirasi kullanicinin burcunu one aliyor; okuyucu AYNI sirayi
      // almazsa kaydirinca beklenmedik burca gecilir.
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1, 2], initialIndex: 0)));
      await _bekle(tester);

      expect(find.textContaining('virgo:'), findsOneWidget);
      expect(find.textContaining('aries:'), findsNothing);
    });

    testWidgets('okuyucuda metin KIRPILMAZ', (tester) async {
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1, 2], initialIndex: 0)));
      await _bekle(tester);

      final metin =
          tester.widget<Text>(find.textContaining('virgo:'));
      // Kirpma olsaydi okuyucunun varlik sebebi kalmazdi: metin zaten
      // akistaki kartta 3 satir gorunuyor.
      expect(metin.maxLines, isNull,
          reason: 'hikaye sayfasinda tam metin gorunmeli');
    });

    testWidgets('yatay kaydirma sonraki burca gecer', (tester) async {
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1, 2], initialIndex: 0)));
      await _bekle(tester);

      await tester.drag(find.byType(PageView), const Offset(-500, 0));
      await _bekle(tester);

      expect(find.textContaining('aries:'), findsOneWidget);
    });

    testWidgets('ilerleme cubugu her burc icin bir bolme gosterir',
        (tester) async {
      final semantik = tester.ensureSemantics();
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1, 2, 3, 4], initialIndex: 2)));
      await _bekle(tester);

      // Bolmeler dokunulabilir olmali — atlamanin tek yolu kaydirma degil.
      // Sayim bolmenin KENDI adiyla ("i/adet") ve KESIN: eski hali ekrandaki
      // butun GestureDetector'lari ">= 6" diye sayiyordu; okuma alanina
      // eklenen dokunma dedektoru o sayima karisip bir bolmenin kaybini
      // gizlerdi.
      expect(find.bySemanticsLabel(RegExp(r'^\d+/6$')), findsNWidgets(6));
      for (var i = 1; i <= 6; i++) {
        expect(tester.getSemantics(find.bySemanticsLabel('$i/6')),
            isSemantics(isButton: true, hasTapAction: true));
      }
      semantik.dispose();
    });
  });

  group('otomatik ilerleme', () {
    // Kullanici ilk surumu eksik buldu: "kaydirinca degisiyor ama kendisi
    // gecmiyor otomatik (instagram whatsapp davranisi bekliyorum)".
    //
    // Instagram'in sabit 5 saniyesi buraya tasinamaz: orada icerik gorsel,
    // burada ~150 kelimelik metin. Bu yuzden sure kelimeden hesaplaniyor.

    test('sure metnin uzunlugundan hesaplanir', () {
      // 200 kelime/dakika -> 100 kelime = 30 sn (ust sinir).
      final yuz = List.filled(100, 'kelime').join(' ');
      expect(okumaSuresi(yuz).inSeconds, 30);

      // 40 kelime = 12 sn.
      final kirk = List.filled(40, 'kelime').join(' ');
      expect(okumaSuresi(kirk).inSeconds, 12);
    });

    test('cok kisa metin bir anda gecip gitmez', () {
      // Taban olmasaydi uc kelimelik yorum ~1 sn'de kayardi.
      expect(okumaSuresi('Sakin bir gun.').inSeconds, 6);
      expect(okumaSuresi('').inSeconds, 6);
    });

    test('cok uzun metin hikayeyi durmus gostermez', () {
      final devasa = List.filled(500, 'kelime').join(' ');
      expect(okumaSuresi(devasa).inSeconds, 30);
    });

    testWidgets('sure dolunca KENDILIGINDEN sonraki burca gecer',
        (tester) async {
      await tester.pumpWidget(
          _sarKisa(const SignStoryScreen(order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget);

      await tester.pump(const Duration(seconds: 7));
      await _bekle(tester);

      expect(find.textContaining('aries:'), findsOneWidget,
          reason: 'hikaye kendiliginden ilerlemiyor');
    });

    testWidgets('parmak ekrandayken DURUR', (tester) async {
      await tester.pumpWidget(
          _sarKisa(const SignStoryScreen(order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);

      // Basili tut: okuyor sayilir, sayfa altindan kaymamali.
      final dokunus = await tester.startGesture(const Offset(200, 400));
      await tester.pump(const Duration(seconds: 12));
      await tester.pump(const Duration(milliseconds: 400));
      expect(find.textContaining('virgo:'), findsOneWidget,
          reason: 'parmak ekrandayken ilerleme durmali');

      // Parmak kalkinca kaldigi yerden devam eder.
      await dokunus.up();
      // Once TEK kare: `Ticker` baslangic zamanini ilk tick'te kaydeder, o
      // karede ilerleme olmaz. Dogrudan 7 sn pompalamak sayaci hic
      // ilerletmezdi ve test urun hatasi varmis gibi duserdi.
      await tester.pump();
      await tester.pump(const Duration(seconds: 7));
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget);
    });

    testWidgets('son burcta sure dolunca ekran KAPANMAZ', (tester) async {
      // Instagram son hikayeden sonra cikar; burada okuma ortasinda
      // kullaniciyi ekrandan atmak olurdu. Yalniz KENDILIGINDEN ilerleme
      // icin: saga DOKUNUS kullanicinin eylemi ve kapatir (D1 grubu).
      await tester.pumpWidget(
          _sarKisa(const SignStoryScreen(order: [5], initialIndex: 0)));
      await _bekle(tester);

      await tester.pump(const Duration(seconds: 10));
      await _bekle(tester);

      expect(find.byType(SignStoryScreen), findsOneWidget);
      expect(find.textContaining('virgo:'), findsOneWidget);
    });
  });

  group('akistaki "Su an" ozeti', () {
    testWidgets('TEK SATIR kalir, cark akista yok', (tester) async {
      await tester.pumpWidget(_sar(SkyNowSummary(sky: _gokyuzu)));
      await _bekle(tester);

      final yukseklik =
          tester.getSize(find.byType(SkyNowSummary)).height;
      // Eski hali 230 px cark + cipler = ~400 px idi. Ozet bir satir.
      expect(yukseklik, lessThan(110),
          reason: 'ozet buyudu — akis yine uzar');
    });

    testWidgets('retro sayisini ve tek one cikan aciyi gosterir',
        (tester) async {
      await tester.pumpWidget(_sar(SkyNowSummary(sky: _gokyuzu)));
      await _bekle(tester);

      expect(find.textContaining('2 gezegen retro'), findsOneWidget);
      // Dort aci var; ozette YALNIZCA ilki. Hepsi bir bakista okunmuyordu.
      expect(find.textContaining('Ay kare Mars'), findsOneWidget);
      expect(find.textContaining('Venüs karşıt Plüton'), findsNothing);
    });

    testWidgets('aci yoksa cokmez', (tester) async {
      await tester.pumpWidget(_sar(const SkyNowSummary(sky: {
        'moon_phase': {'emoji': '🌕', 'name': 'Dolunay', 'illumination': '%99'},
      })));
      await _bekle(tester);

      expect(find.textContaining('Dolunay'), findsOneWidget);
    });
  });
  group('hareket azaltma ve görünür düğme (D5)', () {
    // Kendiliğinden kayan metin, "animasyonları azalt" diyen kullanıcı için
    // tam da rahatsız eden hareket sınıfı; eski hâl kapıyı okumuyordu.
    // Görünür Oynat/Duraklat de yoktu: "dokununca durur" gizli bir jestti
    // ve TalkBack kullanıcısı için hiç yoktu.
    testWidgets('reduceMotion: sayaç BAŞLAMAZ, sayfa kendiliğinden geçmez',
        (tester) async {
      await tester.pumpWidget(_sarKisaAzaltilmis(
          const SignStoryScreen(order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget);

      await tester.pump(const Duration(seconds: 7));
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget,
          reason: 'hareket azaltmada hikâye kendiliğinden akmamalı');
      expect(find.textContaining('aries:'), findsNothing);
      // Durmuş hâlin düğmesi "Oynat".
      expect(find.bySemanticsLabel('Oynat'), findsOneWidget);
      expect(find.bySemanticsLabel('Duraklat'), findsNothing);
    });

    testWidgets('reduceMotion: Oynat\'a basınca akar (istenen hareket)',
        (tester) async {
      await tester.pumpWidget(_sarKisaAzaltilmis(
          const SignStoryScreen(order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);

      await tester.tap(find.bySemanticsLabel('Oynat'));
      await tester.pump();
      expect(find.bySemanticsLabel('Duraklat'), findsOneWidget);
      await tester.pump(const Duration(seconds: 7));
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget,
          reason: 'kullanıcının kendi Oynat kararı kapıya takılmamalı');
    });

    testWidgets('normalde Duraklat görünür; basınca sayaç durur',
        (tester) async {
      await tester.pumpWidget(
          _sarKisa(const SignStoryScreen(order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);
      final duraklat = find.bySemanticsLabel('Duraklat');
      expect(duraklat, findsOneWidget);

      await tester.tap(duraklat);
      await tester.pump();
      expect(find.bySemanticsLabel('Oynat'), findsOneWidget);
      await tester.pump(const Duration(seconds: 12));
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget,
          reason: 'duraklatılmış hikâye kaymamalı');
    });

    testWidgets('bölme dokunma hedefi ≥ 24 dp ve düğme rolünde',
        (tester) async {
      final semantik = tester.ensureSemantics();
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1, 2], initialIndex: 0)));
      await _bekle(tester);

      // 3 px'lik çubuk 3 px'lik hedef demekti; parmakla atlamak şansa
      // kalıyordu.
      final bolme = find.bySemanticsLabel('2/4');
      expect(bolme, findsOneWidget);
      expect(tester.getSize(bolme).height, greaterThanOrEqualTo(kBolmeHedefi));
      expect(kBolmeHedefi, greaterThanOrEqualTo(24));
      expect(tester.getSemantics(bolme), isSemantics(isButton: true));
      semantik.dispose();
    });

    test('kaynak: hata düğmesi retry anahtarı; sayfa geçişi motion.sayfayaGit',
        () {
      final k = File('lib/features/sky/sign_story_screen.dart')
          .readAsStringSync()
          .replaceAll('\r\n', '\n')
          .split('\n')
          .where((s) => !s.trimLeft().startsWith('//'))
          .join('\n');
      // Yüz okumanın "Ayarları aç" anahtarı iki dilde tesadüfen "Tekrar
      // dene" okunuyordu; yüz metnini değiştiren ilk tur burayı sessizce
      // yanlış adlandırırdı.
      expect(k, isNot(contains('faceOpenSettings')));
      expect(k, contains('text: l10n.retry'));
      // Çıplak animateToPage sıfır süreyi assert ile reddeder.
      expect(k, isNot(contains('animateToPage(')));
      expect(k, contains('sayfayaGit(_sayfa, context, hedef'));
      expect(k, isNot(contains('Duration(seconds:')),
          reason: 'sayaç yer tutucusu çıplak sayı olmasın');
    });
  });

  group('dokunarak gezinme (D1)', () {
    // Sahip (2026-12-13): hikâyede sağa/sola dokunarak geçiş — WhatsApp
    // alışkanlığı. Test yüzeyi 800 px genişliğinde: x=100 "önceki" alanında
    // (sol 1/3), x=700 "sonraki" alanında. y=400 okuma alanında; bölmeler ve
    // başlık bunun çok üstünde, "Paylaş" ortada (x≈400) kalıyor.
    const sol = Offset(100, 400);
    const sag = Offset(700, 400);

    testWidgets('sağa dokunuş sonraki, sola dokunuş önceki burcu açar',
        (tester) async {
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1, 2], initialIndex: 1)));
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget);

      await tester.tapAt(sag);
      await _bekle(tester);
      expect(find.textContaining('taurus:'), findsOneWidget);

      await tester.tapAt(sol);
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget);

      // Sınır tek sabitten: oranın hemen solu "önceki", hemen sağı
      // "sonraki". Karşılaştırma kayarsa burası kızarır; oranın kendisi
      // önerinin kararı (sol 1/3), sessizce oynamasın diye ayrıca çivili.
      expect(kOncekiAlanOrani, closeTo(1 / 3, 1e-9));
      final genislik = tester.getSize(find.byType(PageView)).width;
      await tester.tapAt(Offset(genislik * kOncekiAlanOrani - 4, 400));
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget);
      await tester.tapAt(Offset(genislik * kOncekiAlanOrani + 4, 400));
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget);
    });

    testWidgets('geçiş sürerken ikinci dokunuş kaybolmaz: iki burç ilerler',
        (tester) async {
      // Öneride hesapla verilmişti (ölçülmemiş): onPageChanged geçişin
      // ortasında tetiklenir, `_konum` erken güncellenir. Ayrıca geçiş
      // sürerken dokunuş PageView'i tutar ve YATAY ScrollEnd üretir; kayma
      // bekçisi onu sayarsa bu ikinci dokunuş yutulurdu.
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1, 2], initialIndex: 0)));
      await _bekle(tester);

      await tester.tapAt(sag);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      await tester.tapAt(sag);
      await _bekle(tester);
      expect(find.textContaining('taurus:'), findsOneWidget,
          reason: 'ikinci hızlı dokunuş yutuldu');
    });

    testWidgets('ilk burçta sola dokunuş sayfayı değiştirmez, başa sarar',
        (tester) async {
      await tester.pumpWidget(
          _sarKisa(const SignStoryScreen(order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);
      await tester.pump();
      await tester.pump(const Duration(seconds: 3));

      double ilerleme() => tester
          .widgetList<LinearProgressIndicator>(
              find.byType(LinearProgressIndicator))
          .first
          .value!;
      expect(ilerleme(), greaterThan(0.3),
          reason: 'ön koşul: sayaç ilerlemiş olmalı, yoksa sarma ölçülmez');

      await tester.tapAt(sol);
      await tester.pump();
      expect(ilerleme(), lessThan(0.05), reason: 'ilerleme başa sarmalı');
      expect(find.textContaining('virgo:'), findsOneWidget);
      expect(find.textContaining('aries:'), findsNothing);

      // Başa saran sayaç durmuş kalmaz: kendi süresiyle yeniden akar.
      await tester.pump();
      await tester.pump(const Duration(seconds: 7));
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget,
          reason: 'başa saran sayaç yeniden akmalı');
    });

    testWidgets('son burçta sağa dokunuş ekranı KAPATIR', (tester) async {
      // Kendiliğinden ilerleme son burçta kapatmaz ("son burcta sure
      // dolunca ekran KAPANMAZ"); bu, kullanıcının KENDİ eylemi (sahip
      // kararı).
      await tester.pumpWidget(_sar(Builder(
        builder: (context) => TextButton(
          onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(
            fullscreenDialog: true,
            builder: (_) =>
                const SignStoryScreen(order: [5, 0], initialIndex: 0),
          )),
          child: const Text('aç'),
        ),
      )));
      await tester.tap(find.text('aç'));
      await _bekle(tester);
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget);

      // Son burç değilken sağ dokunuş KAPATMAZ, geçer.
      await tester.tapAt(sag);
      await _bekle(tester);
      expect(find.byType(SignStoryScreen), findsOneWidget);
      expect(find.textContaining('aries:'), findsOneWidget);

      await tester.tapAt(sag);
      await _bekle(tester);
      await _bekle(tester);
      expect(find.byType(SignStoryScreen), findsNothing,
          reason: 'son burçta sağa dokunuş ekranı kapatmalı');
      expect(find.text('aç'), findsOneWidget);
    });

    testWidgets('uzun basış SAĞ alanda bile sayfa geçirmez; kısa basış geçirir',
        (tester) async {
      // Dokunma tanıyıcısının üst süre sınırı yok: eşiksiz hâlde 600 ms
      // basıp bırakmak "dokunuş" sayılıp sayfayı geçirirdi. Basılı tutmak
      // duraklatmaktır.
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);

      final uzun = await tester.startGesture(sag);
      await tester.pump(kLongPressTimeout + const Duration(milliseconds: 100));
      await uzun.up();
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget,
          reason: 'uzun basış sayfa geçirmemeli');
      expect(find.textContaining('aries:'), findsNothing);

      // Eşiğin altı hâlâ dokunuş: bekçi her basışı yutmuyor.
      final kisa = await tester.startGesture(sag);
      await tester.pump(kLongPressTimeout ~/ 2);
      await kisa.up();
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget,
          reason: 'eşik altındaki basış dokunuştur');
    });

    testWidgets('parmak ekrandayken ekran sökülürse uzun basış sayacı '
        'askıda KALMAZ', (tester) async {
      // Parmak kalkmadan ekran kapanabilir (bildirim niyeti, kök değişimi,
      // geri hareketi): sayacı yalnız `_parmakKalkti` iptal etseydi süreçte
      // ölü bir zamanlayıcı kalırdı. Test bitişi bekleyen Timer'ı yakalar;
      // sayacın süresi DOLMADAN ağaç söküldüğü için iptal yalnız
      // `dispose`tan gelebilir.
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);

      await tester.startGesture(sag);
      await tester.pump(kLongPressTimeout ~/ 4);
      await tester.pumpWidget(const SizedBox.shrink());
    });

    testWidgets('kayan metni durduran dokunuş sayfa geçirmez; kendiliğinden '
        'biten kaymadan sonraki dokunuş geçirir', (tester) async {
      // Öneride SDK kaynağından çıkarılan, ölçülmemiş sıra burada çivilenir:
      // kaydırmayı tutan dokunuşun ScrollEnd'i dış Listener'dan ÖNCE gelir.
      // Bu sıra tutmasaydı kaydırmayı durdurmak sayfa geçirir, son burçta
      // ekranı kapatırdı.
      await tester.pumpWidget(_sarGenel(
          const SignStoryScreen(order: [5, 0, 1], initialIndex: 0),
          _cokUzunYorum));
      await _bekle(tester);

      double kayma() => tester
          .state<ScrollableState>(find.descendant(
              of: find.byType(ListView), matching: find.byType(Scrollable)))
          .position
          .pixels;

      await tester.fling(find.byType(ListView), const Offset(0, -200), 1500);
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 50));
      final once = kayma();
      await tester.pump(const Duration(milliseconds: 16));
      expect(kayma(), greaterThan(once),
          reason: 'ön koşul: dokunuş anında metin hâlâ kayıyor olmalı');

      await tester.tapAt(sag);
      await tester.pump();
      final durdugu = kayma();
      await tester.pump(const Duration(milliseconds: 100));
      expect(kayma(), durdugu,
          reason: 'ön koşul: dokunuş kaydırmayı durdurmalı');
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget,
          reason: 'kaydırmayı durduran dokunuş sayfa geçirmemeli');
      expect(find.textContaining('aries:'), findsNothing);

      // Kendiliğinden biten kaydırmanın bayrağı sonraki dokunuşa taşınmaz.
      await tester.fling(find.byType(ListView), const Offset(0, -200), 1500);
      for (var i = 0; i < 30; i++) {
        await tester.pump(const Duration(milliseconds: 100));
      }
      final durgun = kayma();
      await tester.pump(const Duration(milliseconds: 100));
      expect(kayma(), durgun, reason: 'ön koşul: kaydırma bitmiş olmalı');
      await tester.tapAt(sag);
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget,
          reason: 'duran metne dokunuş sayfa geçirmeli');
    });

    testWidgets('"Tekrar dene"ye dokunmak sayfa geçirmez', (tester) async {
      var istek = 0;
      await tester.pumpWidget(_sarGenel(
          const SignStoryScreen(order: [5, 0, 1], initialIndex: 0), (key) {
        istek++;
        throw Exception('ağ yok');
      }));
      await _bekle(tester);
      final dugme = find.text('Tekrar dene');
      expect(dugme, findsOneWidget);
      // Düğme "sonraki" alanında olmalı; solda kalsaydı test hiçbir şey
      // kanıtlamazdı (ilk burçta sol dokunuş zaten geçmez).
      expect(
          tester.getCenter(dugme).dx /
              tester.getSize(find.byType(PageView)).width,
          greaterThan(kOncekiAlanOrani));
      final onceki = istek;

      await tester.tap(dugme);
      await _bekle(tester);
      expect(istek, greaterThan(onceki),
          reason: 'düğme kendi dokunuşunu almalı');
      expect(find.text('Başak'), findsOneWidget,
          reason: 'iç düğmeye dokunuş sayfa geçirmemeli');
      expect(find.text('Koç'), findsNothing);
    });

    testWidgets('okuma metninin semantik düğümünde ve atalarında dokunma '
        'eylemi yok', (tester) async {
      // SDK'nın semantik dokunuşu düğümün MERKEZİNE düşer; merkez
      // "sonraki" alanında olduğu için ekran okuyucunun çift dokunuşu
      // sayfa geçirirdi.
      final semantik = tester.ensureSemantics();
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);

      SemanticsNode? dugum = tester.getSemantics(find.textContaining('virgo:'));
      var sayilan = 0;
      while (dugum != null) {
        expect(dugum.getSemanticsData().hasAction(SemanticsAction.tap), isFalse,
            reason: 'düğüm ${dugum.id} dokunma eylemi taşıyor');
        sayilan++;
        dugum = dugum.parent;
      }
      expect(sayilan, greaterThan(1), reason: 'ön koşul: atalar gezildi');
      semantik.dispose();
    });

    testWidgets('"Paylaş" okuma metniyle tek semantik düğüme birleşmez',
        (tester) async {
      // Test ağacında ölçüldü (2026-12-13): GoldButton'ın düğmesi kap
      // olmadığı için metin ve düğme TEK düğümdü — "virgo: … Paylaş",
      // düğme rolü, dokunma eylemi. Metnin tamamı bir "Paylaş" düğmesiydi
      // (cihazda dinlenmedi); üstteki "atalarında dokunma eylemi yok"
      // bekçisi de o birleşme sürerken anlamsızdı.
      final semantik = tester.ensureSemantics();
      await tester.pumpWidget(_sar(const SignStoryScreen(
          order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);

      final metin = tester.getSemantics(find.textContaining('virgo:'));
      expect(metin.label, isNot(contains('Paylaş')));
      expect(metin, isSemantics(isButton: false, hasTapAction: false));
      expect(tester.getSemantics(find.bySemanticsLabel('Paylaş')),
          isSemantics(isButton: true, hasTapAction: true));
      semantik.dispose();
    });

    testWidgets('hareket azaltmada dokunuş ANINDA geçer, assert ile düşmez',
        (tester) async {
      await tester.pumpWidget(_sarKisaAzaltilmis(
          const SignStoryScreen(order: [5, 0, 1], initialIndex: 0)));
      await _bekle(tester);

      await tester.tapAt(sag);
      // Saat İLERLEMEDEN iki kare: kaydırma animasyonu olsaydı sayfa
      // yerinden oynamamış olurdu.
      await tester.pump();
      await tester.pump();
      expect(tester.takeException(), isNull);
      expect(find.textContaining('aries:'), findsOneWidget,
          reason: 'hareket azaltmada geçiş anında olmalı');
    });

    testWidgets('ekran okuyucu açıkken alan dokunuşu dinlemez; bölme '
        'düğmeleri çalışır', (tester) async {
      final semantik = tester.ensureSemantics();
      await tester.pumpWidget(_sarGenel(
          const SignStoryScreen(order: [5, 0, 1], initialIndex: 0), _yorum,
          ekranOkuyucu: true));
      await _bekle(tester);

      await tester.tapAt(sag);
      await _bekle(tester);
      expect(find.textContaining('virgo:'), findsOneWidget,
          reason: 'ekran okuyucuda alana ulaşan dokunuş gezinme değil');

      // O kullanıcının yolu bölme düğmeleri: kapanmamış olmalı.
      await tester.tap(find.bySemanticsLabel('2/3'));
      await _bekle(tester);
      expect(find.textContaining('aries:'), findsOneWidget);
      semantik.dispose();
    });
  });
}

/// Ekrana sığmayan metin: test yüzeyinde (800×600) birkaç ekran boyu kayar,
/// fırlatma sonu değmeden yavaşlar. Süre üst sınırda (30 sn), test boyunca
/// kendiliğinden geçiş olmaz.
Map<String, dynamic> _cokUzunYorum(String key) =>
    {'reading': '$key: ${List.filled(900, 'kelime').join(' ')}'};
