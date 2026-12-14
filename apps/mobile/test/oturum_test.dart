// Oturum ve oturum bütçesi bekçileri (D2, teklif önerisi §8).
//
// Oturum, teklif kadansının birimi: "oturum başına en çok bir kesinti" ancak
// oturumun ne olduğu doğru sayılırsa bir şey demek. Kısa uygulama
// değiştirmeyi oturum saymak (fotoğraf seçmek, bildirim merkezine bakmak)
// daveti kullanıcının telefonu kullanma biçimine bağlardı; hiç saymamak ise
// günlerce açık kalan uygulamada bütçeyi sonsuza dek dolu bırakırdı.
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/oturum.dart';

/// Gözcüyü sahte saatle kurar; [saat] her çağrıda o anki sahte zamanı
/// döndürür.
Future<ProviderContainer> gozcuKur(
    WidgetTester tester, DateTime Function() saat) async {
  final kap = ProviderContainer();
  addTearDown(kap.dispose);
  await tester.pumpWidget(UncontrolledProviderScope(
    container: kap,
    child: OturumGozcusu(saat: saat, child: const SizedBox()),
  ));
  return kap;
}

void yasam(WidgetTester tester, AppLifecycleState s) =>
    tester.binding.handleAppLifecycleStateChanged(s);

void main() {
  group('OturumGozcusu — oturumu sayar', () {
    testWidgets('soğuk açılış 1. oturum; açılışta yazılmaz', (tester) async {
      final kap = await gozcuKur(tester, () => DateTime(2026, 12, 14, 9));
      expect(kap.read(oturumIstemiProvider).oturum, 1);
      expect(kap.read(oturumIstemiProvider).dolu, isFalse);
    });

    testWidgets('30 dakikadan KISA arka plan yeni oturum DEĞİL',
        (tester) async {
      var an = DateTime(2026, 12, 14, 9);
      final kap = await gozcuKur(tester, () => an);
      kap.read(oturumIstemiProvider.notifier).kesinti(Kesinti.davet);
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.hidden);
      yasam(tester, AppLifecycleState.paused);
      an = an.add(const Duration(minutes: 29, seconds: 59));
      yasam(tester, AppLifecycleState.hidden);
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.resumed);
      expect(kap.read(oturumIstemiProvider).oturum, 1);
      expect(kap.read(oturumIstemiProvider).kesinti, Kesinti.davet,
          reason: 'kısa uygulama değiştirme bütçeyi sıfırlamaz');
    });

    testWidgets('30 dakika ve üstü arka plan YENİ oturum: bütçe sıfırlanır',
        (tester) async {
      var an = DateTime(2026, 12, 14, 9);
      final kap = await gozcuKur(tester, () => an);
      final defter = kap.read(oturumIstemiProvider.notifier);
      defter.kesinti(Kesinti.tanitim);
      defter.kutlama();
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.hidden);
      yasam(tester, AppLifecycleState.paused);
      an = an.add(kOturumEsigi);
      yasam(tester, AppLifecycleState.hidden);
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.resumed);
      final butce = kap.read(oturumIstemiProvider);
      expect(butce.oturum, 2);
      expect(butce.dolu, isFalse);
      expect(butce.kutlama, isFalse);
    });

    testWidgets('yalnız inactive (denetim merkezi, sistem diyaloğu) SAYILMAZ',
        (tester) async {
      var an = DateTime(2026, 12, 14, 9);
      final kap = await gozcuKur(tester, () => an);
      yasam(tester, AppLifecycleState.inactive);
      an = an.add(const Duration(hours: 2));
      yasam(tester, AppLifecycleState.resumed);
      expect(kap.read(oturumIstemiProvider).oturum, 1,
          reason: 'bildirim izni diyaloğu inactive üretir; uygulama arka '
              'plana geçmedi');
    });

    testWidgets('saat ilk arka plan anında başlar (hidden → paused)',
        (tester) async {
      var an = DateTime(2026, 12, 14, 9);
      final kap = await gozcuKur(tester, () => an);
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.hidden);
      an = an.add(const Duration(minutes: 20));
      yasam(tester, AppLifecycleState.paused);
      an = an.add(const Duration(minutes: 15));
      yasam(tester, AppLifecycleState.hidden);
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.resumed);
      expect(kap.read(oturumIstemiProvider).oturum, 2,
          reason: 'paused anından saymak 35 dakikayı 15 sanırdı');
    });

    testWidgets('saat geri alındıysa yeni oturum sayılmaz', (tester) async {
      var an = DateTime(2026, 12, 14, 9);
      final kap = await gozcuKur(tester, () => an);
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.hidden);
      yasam(tester, AppLifecycleState.paused);
      an = an.subtract(const Duration(hours: 5));
      yasam(tester, AppLifecycleState.hidden);
      yasam(tester, AppLifecycleState.inactive);
      yasam(tester, AppLifecycleState.resumed);
      expect(kap.read(oturumIstemiProvider).oturum, 1);
    });
  });

  group('OturumIstemiDefteri — bütçe', () {
    test('ilk yazan kazanır: tanıtımın açtığı paywall kaydı ezmez', () {
      final d = OturumIstemiDefteri();
      addTearDown(d.dispose);
      d.kesinti(Kesinti.tanitim);
      d.kesinti(Kesinti.paraEkrani);
      expect(d.state.kesinti, Kesinti.tanitim);
      expect(d.state.dolu, isTrue);
    });

    test('kutlama bütçeyi DOLDURMAZ, yalnız işaretler', () {
      final d = OturumIstemiDefteri();
      addTearDown(d.dispose);
      d.kutlama();
      expect(d.state.dolu, isFalse);
      expect(d.state.kutlama, isTrue);
      d.kesinti(Kesinti.bildirimIzni);
      expect(d.state.kutlama, isTrue, reason: 'kesinti kutlamayı silmez');
    });

    test('yeni oturum bütçeyi ve kutlamayı sıfırlar, sayacı artırır', () {
      final d = OturumIstemiDefteri();
      addTearDown(d.dispose);
      d.kesinti(Kesinti.buyukUclu);
      d.kutlama();
      d.yeniOturum();
      expect(d.state, const OturumButcesi(oturum: 2));
    });
  });
}
