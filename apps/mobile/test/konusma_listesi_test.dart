// Konu listesi üç hâl bekçileri (D6): iskelet / hata+tekrar / satır.
//
// Ölçülen kusur: hata kartında "Tekrar dene" YOKTU. `conversationsProvider`
// bir akış sağlayıcısı; Firestore dinleyicisi bir kez düşünce kendiliğinden
// yeniden bağlanmıyor ve kullanıcı ekranı kapatıp açmadan konularına
// ulaşamıyordu. Satır da kendi `GlassPanel+Row`uydu: başlık tek satıra
// kırpılıp ellipsis alıyordu — konu başlığının ayırt edici kısmı sondadır.
//
// Sohbet turu (2026-12-21): satır kart değil gelen kutusu satırı
// (`KonuSatiri`), konular zaman bölümlerinde; ellipsis yasağı aynen
// sürüyor.
import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/conversations.dart';
import 'package:rytho/features/chat/conversation_list_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';
import 'package:rytho/main.dart' show kMaxTextScale;
import 'package:rytho/theme/rytho_theme.dart';
import 'package:rytho/widgets/common.dart' show ErrorCard;
import 'package:rytho/widgets/glass.dart' show SkeletonList, SkeletonPanel;

import 'dar_ekran_test.dart' show darEkranda, tasmaYok;

Conversation _konu(String id,
        {String? baslik,
        DateTime? zaman,
        bool rythoActi = false,
        int mesaj = 4}) =>
    Conversation(
      id: id,
      title: baslik ?? 'Konu $id',
      updatedAt: zaman ?? DateTime(2026, 9, 13, 10),
      rythoActi: rythoActi,
      messageCount: mesaj,
    );

Widget _ekran(Stream<List<Conversation>> Function(Ref) akis) => ProviderScope(
      overrides: [conversationsProvider.overrideWith(akis)],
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
        // Yıldız alanı ve kademeli giriş SÜREKLİ animatör; ölçülen şey
        // yerleşim.
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(disableAnimations: true),
          child: child!,
        ),
        home: const ConversationListScreen(),
      ),
    );

Future<void> _bekle(WidgetTester tester) async {
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 50));
}

void main() {
  testWidgets('yüklenirken tek iskelet bileşeni, dört satır', (tester) async {
    // Hiç değer vermeyen akış: sağlayıcı `loading`de kalır.
    final kontrol = StreamController<List<Conversation>>();
    addTearDown(kontrol.close);
    await tester.pumpWidget(_ekran((_) => kontrol.stream));
    await _bekle(tester);

    expect(find.byType(SkeletonList), findsOneWidget);
    expect(find.byType(SkeletonPanel), findsNWidgets(4));
  });

  testWidgets('hata → ErrorCard + Tekrar dene akışı YENİDEN kurar',
      (tester) async {
    var kurulum = 0;
    await tester.pumpWidget(_ekran((_) {
      kurulum++;
      return Stream<List<Conversation>>.error(StateError('firestore düştü'));
    }));
    await _bekle(tester);

    final kart = find.byType(ErrorCard);
    expect(kart, findsOneWidget);
    expect(tester.widget<ErrorCard>(kart).onRetry, isNotNull,
        reason: 'akış sağlayıcısı kendiliğinden yeniden bağlanmaz; '
            'tek çıkış elle tazeleme');
    expect(kurulum, 1);

    await tester.tap(find.text('Tekrar dene'));
    await _bekle(tester);
    expect(kurulum, 2, reason: 'Tekrar dene sağlayıcıyı tazelemedi');
  });

  testWidgets('satır KonuSatiri: başlık iki satır, ellipsis YOK',
      (tester) async {
    await tester.pumpWidget(
        _ekran((_) => Stream.value([_konu('a'), _konu('b')])));
    await _bekle(tester);

    expect(find.byType(KonuSatiri), findsNWidgets(2));
    final baslik = tester.widget<Text>(find.text('Konu a'));
    expect(baslik.maxLines, 2);
    expect(baslik.overflow, isNot(TextOverflow.ellipsis),
        reason: 'konu başlığının ayırt edici kısmı sondadır; "…" onu keser');
    // Tarih satırın sağında (eski konu: gün + ay).
    expect(find.textContaining('13 Eyl'), findsNWidgets(2));
    // İki konu aynı bölümde: tek başlık, aralarında tek çizgi.
    expect(find.text('Daha önce'), findsOneWidget);
    expect(find.byType(Divider), findsOneWidget);
  });

  testWidgets('konular zaman bölümlerinde: her başlık bir kez, sırayla',
      (tester) async {
    final s = DateTime.now();
    // Öğlen: "bugün" ve "dün" gece yarısına yakın koşuda da kaymasın.
    DateTime gun(int geri) => DateTime(s.year, s.month, s.day - geri, 12);
    await tester.pumpWidget(_ekran((_) => Stream.value([
          _konu('bugun1', zaman: gun(0)),
          _konu('bugun2', zaman: gun(0)),
          _konu('dun', zaman: gun(1)),
          _konu('hafta', zaman: gun(3)),
          _konu('eski', zaman: gun(40)),
        ])));
    await _bekle(tester);

    final basliklar = ['Bugün', 'Dün', 'Son 7 gün', 'Daha önce'];
    for (final b in basliklar) {
      expect(find.text(b), findsOneWidget, reason: '"$b" başlığı');
    }
    final dikey = [for (final b in basliklar) tester.getTopLeft(find.text(b)).dy];
    expect(dikey, orderedEquals([...dikey]..sort()),
        reason: 'bölümler en yeniden eskiye');
    // Çizgi yalnız aynı bölümdeki iki konu arasında (bugün × 2).
    expect(find.byType(Divider), findsOneWidget);
  });

  testWidgets('Rytho açtı, cevap bekliyor → satırda işaret; cevaplanınca yok',
      (tester) async {
    await tester.pumpWidget(_ekran((_) => Stream.value([
          _konu('soru', rythoActi: true, mesaj: 1),
          _konu('cevaplandi', rythoActi: true, mesaj: 3),
          _konu('benim', mesaj: 1),
        ])));
    await _bekle(tester);

    expect(find.text('Rytho sordu · cevabını bekliyor'), findsOneWidget,
        reason: 'ölçüt sunucunun `seed_pending`i: Rytho açtı VE ≤ 1 mesaj');
    final isaretli = find.ancestor(
        of: find.text('Rytho sordu · cevabını bekliyor'),
        matching: find.byType(KonuSatiri));
    expect(tester.widget<KonuSatiri>(isaretli).konu.id, 'soru');
  });

  testWidgets('uzun başlık 320 dp × 1,3 yazı ölçeğinde taşmaz, sarar',
      (tester) async {
    const uzun = 'Mars karşıtlığı ve iş görüşmemdeki gerginlik hakkında';
    await darEkranda(
      tester,
      SizedBox(
        height: 640,
        child: ProviderScope(
          overrides: [
            conversationsProvider.overrideWith(
                (ref) => Stream.value([_konu('a', baslik: uzun)])),
          ],
          child: const ConversationListScreen(),
        ),
      ),
      olcek: kMaxTextScale,
    );
    await _bekle(tester);

    tasmaYok(tester, neden: 'konu satırı dar ekranda taşıyor');
    expect(find.text(uzun), findsOneWidget);
  });
}
