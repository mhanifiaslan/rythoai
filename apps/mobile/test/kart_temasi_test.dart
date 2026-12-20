// Kart teması bekçileri (2026-12-20): amblem varlıkları pakette, boyutları
// işlem betiğinin çıktısıyla aynı, her dosyanın bir teması var, amblem ekran
// okuyucuya okunmaz.
//
// Kontrast hesabı burada DEĞİL: `kontrast_test` ("köşe ışığı") aynı
// tabloyu (`KartTemasi.hepsi`) gezer.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/features/paywall/ozellik_katalogu.dart';
import 'package:rytho/widgets/basis_sheet.dart' show kThemeColors;
import 'package:rytho/widgets/kart_temasi.dart';

/// `tools/kart_gorseli_isle.py` çıktısı: 72 dp × 3 (en yoğun ekran).
const _kenar = 216;

/// Dosya başına tavan. Ölçülen en büyüğü 25,9 KB (2026-12-20); tavan ondan
/// biraz geniş — işlenmemiş 1024 px'lik bir PNG'nin (≈1 MB) pakete
/// kaçmasını yakalar, ayarın ufak oynamasını değil.
const _dosyaTavani = 40 * 1024;

/// WebP VP8X başlığından genişlik/yükseklik ve alfa bayrağı.
///
/// NEDEN başlık okuması: kod çözücü test ortamında yok sayılabilir, başlık
/// ise RIFF düzeninde sabit yerde (bayt 20 bayraklar, 24-29 boyut-1).
({int en, int boy, bool alfa}) _webp(List<int> b) {
  expect(String.fromCharCodes(b.sublist(0, 4)), 'RIFF');
  expect(String.fromCharCodes(b.sublist(8, 12)), 'WEBP');
  expect(String.fromCharCodes(b.sublist(12, 16)), 'VP8X',
      reason: 'genişletilmiş biçim değil: alfa taşımıyor olabilir');
  int u24(int i) => b[i] | (b[i + 1] << 8) | (b[i + 2] << 16);
  return (en: u24(24) + 1, boy: u24(27) + 1, alfa: (b[20] & 0x10) != 0);
}

void main() {
  group('varlıklar', () {
    test('her temanın amblemi diskte: 216×216, alfalı WebP, tavan altında',
        () {
      for (final t in KartTemasi.hepsi) {
        final dosya = File(t.gorsel);
        expect(dosya.existsSync(), isTrue, reason: '${t.gorsel} yok');
        final b = dosya.readAsBytesSync();
        expect(b.length, lessThanOrEqualTo(_dosyaTavani),
            reason: '${t.gorsel}: ${b.length} bayt');
        final w = _webp(b);
        expect((w.en, w.boy), (_kenar, _kenar), reason: t.gorsel);
        expect(w.alfa, isTrue,
            reason: '${t.gorsel} saydam değil: kartta kare kutu görünür');
      }
    });

    test('klasörde temasız dosya yok (pakette ölü ağırlık)', () {
      final kullanilan = {for (final t in KartTemasi.hepsi) t.gorsel};
      final disk = Directory('assets/kart')
          .listSync()
          .whereType<File>()
          // Windows'ta `listSync` yolu ters bölüyle verir; asset yolu hep
          // düz bölü — normalleştirilmezse orada bu test hep kırmızı olurdu.
          .map((f) => f.path.replaceAll(r'\', '/'))
          .toSet();
      expect(disk, kullanilan);
    });

    test('iki tema aynı amblemi paylaşmaz', () {
      final yollar = KartTemasi.hepsi.map((t) => t.gorsel).toList();
      expect(yollar.toSet(), hasLength(yollar.length));
    });

    test('klasör pubspec\'te tanımlı (yoksa Image.asset çalışma anında '
        'patlar, derleme yeşil kalır)', () {
      final p = File('pubspec.yaml').readAsStringSync();
      expect(RegExp(r'^\s*-\s*assets/kart/\s*$', multiLine: true).hasMatch(p),
          isTrue);
    });
  });

  group('eşlemeler', () {
    test('sinyal temaları kThemeColors ile AYNI küme', () {
      expect(kSinyalKartTemalari.keys.toSet(), kThemeColors.keys.toSet());
    });

    test('Atlas karosu olan her Plus özelliğinin teması var; olmayanın yok',
        () {
      // Karo çizimini katalogdan okur (`atlas_dizin_test` karo ↔ özellik
      // eşliğini tutar). `ikon` ile aynı küme DEĞİL: `natal`ın ikonu var
      // ama karosu yok — Tam rapor bir satır.
      const karolu = {
        PlusOzellik.face,
        PlusOzellik.iching,
        PlusOzellik.bazi,
        PlusOzellik.birthHexagram,
        PlusOzellik.solarReturn,
        PlusOzellik.progressions,
      };
      for (final o in PlusOzellik.values) {
        expect(o.kartTemasi != null, karolu.contains(o), reason: o.name);
      }
    });

    test('ikinci ton ana tondan farklı (tek renkli ışık "iki ton" değil)',
        () {
      for (final t in KartTemasi.hepsi) {
        expect(t.ikinciRenk, isNot(t.renk), reason: t.gorsel);
      }
    });
  });

  group('KartAmblemi', () {
    Future<void> kur(WidgetTester tester, {double olcek = 1}) =>
        tester.pumpWidget(MediaQuery(
          data: MediaQueryData(textScaler: TextScaler.linear(olcek)),
          child: const Directionality(
            textDirection: TextDirection.ltr,
            child: Center(child: KartAmblemi(KartTemasi.kariyer)),
          ),
        ));

    testWidgets('ekran okuyucuya OKUNMAZ (dekor; kartın adı metinde)',
        (tester) async {
      await kur(tester);
      final resim = tester.widget<Image>(find.byType(Image));
      expect(resim.excludeFromSemantics, isTrue);
    });

    testWidgets('yazı ölçeğiyle büyür, küçük ölçekte KÜÇÜLMEZ', (tester) async {
      await kur(tester, olcek: 0.8);
      expect(tester.getSize(find.byType(KartAmblemi)).width, kAmblemBoyu,
          reason: 'küçülseydi metin köşeye, ışığın içine yaklaşırdı');
      await kur(tester, olcek: 1.5);
      expect(tester.getSize(find.byType(KartAmblemi)).width,
          kAmblemBoyu * 1.5);
    });
  });
}
