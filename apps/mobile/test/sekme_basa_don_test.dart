// Açık sekmeye ikinci dokunuş → en üste (2026-12-21).
//
// Sahip: "Atlas'ta kaydırıp Gökyüzü'ne gidip dönünce kaldığı yerde
// duruyor, doğru mu?" Karar: geçişte yer KORUNUR (platform geleneği), açık
// sekmeye tekrar dokununca en üste çıkılır. Mekanizma kabukta: her sekme
// kendi `PrimaryScrollController`ı içinde ve ekranların ana listeleri
// denetleyicisiz (birincil), yani o denetleyiciye bağlanır.
//
// SINIR: `AppShell`in tamamı burada kurulmuyor (onlarca sağlayıcı ve ağ
// ister). Kabuğun kablolaması kaynaktan, dayandığı Flutter davranışı
// (denetleyicisiz liste en yakın birincil denetleyiciye bağlanır; iki sekme
// birbirini kaydırmaz) küçük bir ağaçta ölçülür. Cihazda görüldü: simülatör.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

String _yorumsuz(String yol) => File(yol)
    .readAsStringSync()
    .replaceAll('\r\n', '\n')
    .split('\n')
    .where((s) => !s.trimLeft().startsWith('//'))
    .join('\n');

Widget _sekme(ScrollController k, String ad) => PrimaryScrollController(
      controller: k,
      child: Scaffold(
        body: ListView(children: [
          for (var i = 0; i < 60; i++)
            SizedBox(height: 80, child: Text('$ad $i')),
        ]),
      ),
    );

void main() {
  test('kabuk: sekme başına birincil denetleyici; açık sekmeye dokunuş başa '
      'döndürür, öteki sekmeye geçirir', () {
    final k = _yorumsuz('lib/features/shell/app_shell.dart');
    expect(k, contains('PrimaryScrollController('));
    expect(k, contains('controller: _kaydirmalar[i]'));
    expect(
        RegExp(r'onChanged: \(i\) => i == index\s*\?\s*_basaDon\(i\)')
            .hasMatch(k),
        isTrue,
        reason: 'açık sekmeye dokunuş başa dönmüyor');
    // Hareket azaltmada atlayarak: animateTo sıfır süreyi reddeder.
    expect(k, contains('jumpTo(0)'));
  });

  testWidgets('denetleyicisiz liste sekmenin denetleyicisine bağlanır; '
      'başa dönüş yalnız o sekmeyi kaydırır', (tester) async {
    final a = ScrollController();
    final b = ScrollController();
    addTearDown(a.dispose);
    addTearDown(b.dispose);
    await tester.pumpWidget(MaterialApp(
      home: Stack(children: [
        Offstage(child: _sekme(b, 'b')),
        _sekme(a, 'a'),
      ]),
    ));
    expect(a.hasClients, isTrue, reason: 'liste sekmenin denetleyicisinde');

    await tester.drag(find.text('a 3'), const Offset(0, -1200));
    await tester.pump();
    b.jumpTo(400);
    await tester.pump();
    expect(a.offset, greaterThan(0));

    a.jumpTo(0);
    await tester.pump();
    expect(a.offset, 0);
    expect(b.offset, 400, reason: 'öteki sekmenin yeri korunur');
  });
}
