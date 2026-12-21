// Sohbet ekranının mesajlaşma yerleşimi — GERÇEK yerleşim ölçümü
// (sohbet turu, 2026-12-21).
//
// Sahip: "AI chat kullanışlı gelmiyor … mesajlaşma uygulamalarına benzer
// bir yapıda kurgula." Bu dosya o yerleşimin dört iddiasını ekranı monte
// edip ölçer, kaynak eşleştirmesiyle değil:
//   1. Liste ALTA yaslı: kısa konuşma giriş kutusunun hemen üstünde durur,
//      boşluk üstte kalır.
//   2. Uzun cevabın BAŞI görünür alanın tepesine gelir (ters listede
//      `ensureVisible(alignment: 1)`) ve "en yeniye in" düğmesi belirir;
//      düğme kullanıcıyı en yeni satıra indirir ve kendisi kaybolur.
//   3. Saat ve gün ayırıcısı yalnız GERÇEK damgadan: bu oturumda gönderilen
//      mesaj ve gelen cevap damgalı → grup başına bir saat, bir "Bugün".
//   4. Uzun basış mesaj menüsü: Kopyala panoya markdown'sız metni koyar.
//
// `ChatScreen` konu kimliği OLMADAN monte edilir: `_seed` yalnız var olan
// konuyu açarken `FirebaseAuth`a dokunuyor. Gönderim yolunun dokunduğu
// sağlayıcılar sahtelenir: sunucu (`apiProvider`), kişiler (ad eşlemesi),
// cüzdan (bakiye çipi); ses çalıcısı susturulur.
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/api.dart' show apiProvider;
import 'package:rytho/core/people.dart';
import 'package:rytho/core/sound.dart';
import 'package:rytho/core/wallet.dart';
import 'package:rytho/features/chat/chat_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/widgets/nebula_widgets.dart' show SuggestionChip;
import 'package:shared_preferences/shared_preferences.dart';

import 'cevrem_harness.dart' show SahteAdapter, sahteDio;

const double _kGenislik = 390;
const double _kYukseklik = 800;

Widget _ekran(SahteAdapter sunucu) => ProviderScope(
      overrides: [
        apiProvider.overrideWithValue(sahteDio(sunucu)),
        peopleProvider.overrideWith((_) => Stream.value(const <Person>[])),
        walletProvider.overrideWith((_) async => WalletStatus.unknown),
      ],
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
        // Yıldız alanı ve giriş animasyonları sürekli/zamanlı; ölçülen şey
        // YERLEŞİM. Hareket azaltmada kaydırmalar da atlamaya düşer
        // (`kapili` sıfır), yani ölçüm tek karede oturur.
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(disableAnimations: true),
          child: child!,
        ),
        home: const ChatScreen(),
      ),
    );

SahteAdapter _sunucu(String cevap) => SahteAdapter({
      '/api/v1/chat': jsonEncode({'reply': cevap, 'conversation_id': 'k1'}),
    });

Future<void> _kur(WidgetTester tester, SahteAdapter sunucu) async {
  tester.view.physicalSize = const Size(_kGenislik * 3, _kYukseklik * 3);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(_ekran(sunucu));
  await _bekle(tester);
}

/// Sahte sunucunun cevabı mikro görevlerle iner; birkaç kare yeter.
Future<void> _bekle(WidgetTester tester) async {
  for (var i = 0; i < 6; i++) {
    await tester.pump(const Duration(milliseconds: 20));
  }
}

Future<void> _gonder(WidgetTester tester, String metin) async {
  await tester.enterText(find.byType(TextField), metin);
  await tester.pump();
  await tester.tap(find.byIcon(Icons.arrow_upward_rounded));
  await _bekle(tester);
}

final _rythoBalonu =
    find.byWidgetPredicate((w) => w is SohbetBalonu && !w.mine);
final _kullaniciBalonu =
    find.byWidgetPredicate((w) => w is SohbetBalonu && w.mine);

/// Balonun altındaki saat: "14:05" biçimli metin.
final _saatler = find.byWidgetPredicate(
    (w) => w is Text && RegExp(r'^\d{1,2}:\d{2}$').hasMatch(w.data ?? ''));

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    SoundFx.calici = (_, _) async {};
  });

  testWidgets(
      'kısa konuşma ALTA yaslı: cevap giriş kutusunun hemen üstünde, '
      'boşluk üstte', (tester) async {
    await _kur(tester, _sunucu('Bugün sakin bir gün.'));

    // Boş konu: öneri çipleri var, "yeni konu" düğmesi yok (zaten yeni
    // bir konudasın).
    expect(find.byType(SuggestionChip), findsWidgets);
    expect(find.byIcon(Icons.add_comment_outlined), findsNothing);

    await _gonder(tester, 'Bugün nasıl geçer?');
    expect(tester.takeException(), isNull);

    final girisUst = tester.getTopLeft(find.byType(TextField)).dy;
    final cevapAlt = tester.getBottomLeft(_rythoBalonu).dy;
    expect(cevapAlt, lessThan(girisUst));
    expect(girisUst - cevapAlt, lessThan(64),
        reason: 'en yeni mesaj giriş kutusuna yaslanmalı; arada yalnız '
            'saat satırı ve dolgu var');
    final soruUst = tester.getTopLeft(_kullaniciBalonu).dy;
    expect(soruUst, greaterThan(_kYukseklik / 2),
        reason: 'kısa konuşmada boşluk ÜSTTE kalır (liste alttan büyür)');
    expect(soruUst, lessThan(tester.getTopLeft(_rythoBalonu).dy));

    // Konuşma başladı: çipler kalkar, "yeni konu" düğmesi gelir.
    expect(find.byType(SuggestionChip), findsNothing);
    expect(find.byIcon(Icons.add_comment_outlined), findsOneWidget);
  });

  testWidgets('saat grup başına bir kez, gün ayırıcısı bir kez (damgalı)',
      (tester) async {
    await _kur(tester, _sunucu('Kısa cevap.'));
    expect(_saatler, findsNothing, reason: 'boş konuda saat yok');

    await _gonder(tester, 'Merhaba');
    // Kullanıcı grubu + Rytho grubu: iki saat, tek "Bugün".
    expect(_saatler, findsNWidgets(2));
    expect(find.text('Bugün'), findsOneWidget);
  });

  testWidgets(
      'uzun cevap: BAŞI görünür alanın tepesinde, "en yeniye in" düğmesi '
      'en alta indirir', (tester) async {
    final semantik = tester.ensureSemantics();
    final uzun = List.generate(
            40, (i) => 'Satır ${i + 1}: uzun bir cevabın bir paragrafı.')
        .join('\n\n');
    await _kur(tester, _sunucu(uzun));

    await _gonder(tester, 'Bu ay neler olacak?');
    expect(tester.takeException(), isNull);

    final ustSinir = tester.getBottomLeft(find.byType(AppBar)).dy;
    final cevapUst = tester.getTopLeft(_rythoBalonu).dy;
    expect(cevapUst, greaterThanOrEqualTo(ustSinir - 1),
        reason: 'cevabın başı başlık çubuğunun altında kalmamalı');
    expect(cevapUst - ustSinir, lessThan(32),
        reason: 'uzun cevap BAŞINDAN okunur: tepesi görünür alanın tepesinde');
    expect(tester.getTopLeft(find.textContaining('Satır 1:')).dy,
        lessThan(_kYukseklik / 2));

    // Kullanıcı cevabın başında: en yeni satır bir ekrandan uzakta.
    expect(find.semantics.byLabel('En yeni mesaja in'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.keyboard_arrow_down_rounded));
    await _bekle(tester);
    final girisUst = tester.getTopLeft(find.byType(TextField)).dy;
    expect(girisUst - tester.getBottomLeft(_rythoBalonu).dy, lessThan(64),
        reason: 'düğme en yeni satırı giriş kutusunun üstüne indirmeli');
    // Semantik AĞACIN kendisine bakılır: `bySemanticsLabel` render
    // nesnesinin son düğümünü okur ve dışlanan alt ağaçta bayat kalır.
    expect(find.semantics.byLabel('En yeni mesaja in'), findsNothing,
        reason: 'en altta düğme gizli: ne duyurulur');
    final kalkan = tester.widget<IgnorePointer>(find
        .ancestor(
            of: find.byIcon(Icons.keyboard_arrow_down_rounded),
            matching: find.byType(IgnorePointer))
        .first);
    expect(kalkan.ignoring, isTrue, reason: 'gizli düğme dokunulmaz');
    semantik.dispose();
  });

  testWidgets('uzun basış → menü → Kopyala: panoya markdown\'sız metin',
      (tester) async {
    String? panoya;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform, (cagri) async {
      if (cagri.method == 'Clipboard.setData') {
        panoya = (cagri.arguments as Map)['text'] as String?;
      }
      return null;
    });
    addTearDown(() => tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, null));

    await _kur(tester, _sunucu('Bugün **Mars** seni hızlandırıyor.'));
    await _gonder(tester, 'Merhaba');

    await tester.longPress(_rythoBalonu);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Kopyala'), findsOneWidget);
    // Rytho cevabı paylaşılabilir de.
    expect(find.text('Paylaş'), findsOneWidget);

    await tester.tap(find.text('Kopyala'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(panoya, 'Bugün Mars seni hızlandırıyor.');
    expect(find.text('Mesaj kopyalandı.'), findsOneWidget);
  });

  testWidgets('kullanıcının kendi mesajında menü yalnız Kopyala',
      (tester) async {
    await _kur(tester, _sunucu('Tamam.'));
    await _gonder(tester, 'Benim sorum');

    await tester.longPress(_kullaniciBalonu);
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Kopyala'), findsOneWidget);
    expect(find.text('Paylaş'), findsNothing,
        reason: 'kullanıcının sorusu çoğu zaman kişisel; kart onu basmaz');
  });
}
