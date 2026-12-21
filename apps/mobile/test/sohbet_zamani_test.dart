// Sohbetin zaman dili (`sohbet_zamani.dart`) — saf fonksiyon bekçileri.
//
// İki ekran (sohbet ve konu listesi) aynı "bugün/dün" kararını bu
// dosyadan alıyor; burada kayan bir sınır ikisinde birden yanlış gün
// basar. En sinsi hâl yaz saati: iki yerel gece yarısı arası 23 saat olan
// gecede `Duration.inDays` 0 döner ve dünün konusu "bugün" görünürdü.
import 'dart:ui' show Locale;

import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:rytho/features/chat/sohbet_zamani.dart';
import 'package:rytho/l10n/app_localizations.dart';

void main() {
  setUpAll(() async {
    await initializeDateFormatting('tr');
    await initializeDateFormatting('en');
  });

  final tr = lookupAppLocalizations(const Locale('tr'));
  final en = lookupAppLocalizations(const Locale('en'));

  group('takvimGunFarki', () {
    test('aynı gün, gece yarısından bir dakika önce ve sonra', () {
      final simdi = DateTime(2026, 12, 21, 0, 1);
      expect(takvimGunFarki(DateTime(2026, 12, 20, 23, 59), simdi), 1,
          reason: 'iki dakika önceki an DÜN — saat farkı değil takvim');
      expect(takvimGunFarki(DateTime(2026, 12, 21, 0, 0), simdi), 0);
    });

    test('23 saatlik gece (yaz saati) bir TAM gün sayılır', () {
      // Yerel saat diliminden bağımsız kurgu: 23 saatlik fark doğrudan
      // `inDays` ile 0 çıkar; takvim farkı 1 olmalı.
      final once = DateTime(2026, 3, 28, 23, 30);
      final sonra = once.add(const Duration(hours: 23));
      expect(sonra.difference(once).inDays, 0,
          reason: 'kurgunun kendisi: inDays 23 saati sıfıra yuvarlar');
      expect(takvimGunFarki(once, sonra), 1);
    });

    test('ay ve yıl sınırı', () {
      expect(takvimGunFarki(DateTime(2025, 12, 31, 22), DateTime(2026, 1, 1, 8)),
          1);
      expect(takvimGunFarki(DateTime(2026, 2, 28), DateTime(2026, 3, 1)), 1);
    });
  });

  group('zamanBolumu', () {
    final simdi = DateTime(2026, 12, 21, 15);
    test('dört bölümün sınırları', () {
      expect(zamanBolumu(DateTime(2026, 12, 21, 0, 5), simdi),
          ZamanBolumu.bugun);
      expect(zamanBolumu(DateTime(2026, 12, 20, 23, 50), simdi),
          ZamanBolumu.dun);
      expect(zamanBolumu(DateTime(2026, 12, 19, 12), simdi),
          ZamanBolumu.sonYediGun);
      expect(zamanBolumu(DateTime(2026, 12, 15, 12), simdi),
          ZamanBolumu.sonYediGun, reason: '6 gün önce hâlâ son 7 gün');
      expect(zamanBolumu(DateTime(2026, 12, 14, 12), simdi),
          ZamanBolumu.dahaOnce, reason: '7 gün önce artık "daha önce"');
    });

    test('gelecekteki damga (cihaz saati geride) "bugün"e düşer', () {
      expect(zamanBolumu(DateTime(2026, 12, 22, 9), simdi), ZamanBolumu.bugun);
    });

    test('bölüm başlıkları TR ve EN', () {
      expect(ZamanBolumu.values.map((b) => bolumEtiketi(tr, b)).toList(),
          ['Bugün', 'Dün', 'Son 7 gün', 'Daha önce']);
      expect(ZamanBolumu.values.map((b) => bolumEtiketi(en, b)).toList(),
          ['Today', 'Yesterday', 'Previous 7 days', 'Earlier']);
    });
  });

  group('konuZamanEtiketi', () {
    final simdi = DateTime(2026, 12, 21, 15);
    test('bugün ve dün SAAT — gün bölüm başlığında yazılı', () {
      expect(konuZamanEtiketi(DateTime(2026, 12, 21, 9, 5), simdi, 'tr'),
          '09:05');
      expect(konuZamanEtiketi(DateTime(2026, 12, 20, 19, 41), simdi, 'tr'),
          '19:41');
      // CLDR saat ile AM/PM arasına dar bölünmez boşluk (U+202F) koyuyor;
      // boşluğun cinsi bu bekçinin konusu değil.
      final en741 = konuZamanEtiketi(DateTime(2026, 12, 20, 19, 41), simdi, 'en');
      expect(en741, startsWith('7:41'));
      expect(en741, endsWith('PM'));
    });

    test('daha eskisi gün + ay; başka yılsa yıl da', () {
      expect(konuZamanEtiketi(DateTime(2026, 12, 18, 8), simdi, 'tr'),
          '18 Ara');
      expect(konuZamanEtiketi(DateTime(2025, 12, 18, 8), simdi, 'tr'),
          '18 Ara 2025',
          reason: 'geçen Aralık bu Aralık sanılmasın');
    });
  });

  group('gunAyiriciEtiketi', () {
    final simdi = DateTime(2026, 12, 21, 15);
    test('Bugün / Dün / tam gün adı', () {
      expect(gunAyiriciEtiketi(tr, DateTime(2026, 12, 21, 1), simdi, 'tr'),
          'Bugün');
      expect(gunAyiriciEtiketi(tr, DateTime(2026, 12, 20, 23), simdi, 'tr'),
          'Dün');
      expect(gunAyiriciEtiketi(tr, DateTime(2026, 12, 3, 12), simdi, 'tr'),
          '3 Aralık');
      expect(gunAyiriciEtiketi(tr, DateTime(2025, 12, 3, 12), simdi, 'tr'),
          '3 Aralık 2025');
      expect(gunAyiriciEtiketi(en, DateTime(2026, 12, 20, 23), simdi, 'en'),
          'Yesterday');
    });
  });
}
