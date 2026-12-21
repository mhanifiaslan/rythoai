/// Sohbetin zaman dili — gün ayırıcısı, balon saati, gelen kutusu bölümü.
///
/// SAF ve test edilebilir: "şimdi" dışarıdan verilir. İki ekran (sohbet ve
/// konu listesi) aynı "bugün/dün" kararını veriyor; ayrı ayrı yazılsaydı
/// gece yarısına yakın bir konu listede "Dün", sohbette "Bugün" diye
/// görünebilirdi.
///
/// Zaman YALNIZ veriden gelir: sunucunun yazdığı damga (`updatedAt`,
/// mesajın `createdAt`'i) ya da bu oturumda cihazın gördüğü an (mesajın
/// gönderildiği / cevabın geldiği an). Damgası olmayan satıra saat
/// uydurulmaz — bu dosyadaki her fonksiyon dolu bir `DateTime` ister,
/// boşu çağıran eler.
library;

import 'package:intl/intl.dart';

import '../../l10n/app_localizations.dart';

/// Gelen kutusunun bölümleri — en yeniden eskiye.
enum ZamanBolumu { bugun, dun, sonYediGun, dahaOnce }

/// İki anın arasındaki TAKVİM günü farkı (yerel saat).
///
/// NEDEN UTC'ye taşınıyor: iki yerel gece yarısının farkı yaz saati
/// geçişinde 23 ya da 25 saattir ve `inDays` 23 saati 0'a yuvarlar — geçiş
/// gecesinden sonraki gün "dün"ün konusu "bugün" görünürdü. Takvim
/// bileşenleri UTC gününe kopyalanınca fark her zaman tam gündür.
int takvimGunFarki(DateTime zaman, DateTime simdi) {
  final a = DateTime.utc(zaman.year, zaman.month, zaman.day);
  final b = DateTime.utc(simdi.year, simdi.month, simdi.day);
  return b.difference(a).inDays;
}

bool ayniTakvimGunu(DateTime a, DateTime b) => takvimGunFarki(a, b) == 0;

/// Anın bölümü. Gelecekteki bir damga (cihaz saati geride) "bugün"e
/// düşer: listenin başında durur, "daha önce" diye gömülmez.
ZamanBolumu zamanBolumu(DateTime zaman, DateTime simdi) {
  final fark = takvimGunFarki(zaman, simdi);
  if (fark <= 0) return ZamanBolumu.bugun;
  if (fark == 1) return ZamanBolumu.dun;
  if (fark < 7) return ZamanBolumu.sonYediGun;
  return ZamanBolumu.dahaOnce;
}

/// Gelen kutusu bölüm başlığı.
String bolumEtiketi(AppLocalizations l10n, ZamanBolumu bolum) =>
    switch (bolum) {
      ZamanBolumu.bugun => l10n.chatDayToday,
      ZamanBolumu.dun => l10n.chatDayYesterday,
      ZamanBolumu.sonYediGun => l10n.chatListPrevious7Days,
      ZamanBolumu.dahaOnce => l10n.chatListEarlier,
    };

/// Balonun altındaki saat: dilin kendi saat biçimi (TR "19:41", EN
/// "7:41 PM").
String mesajSaati(DateTime zaman, String dil) =>
    DateFormat.jm(dil).format(zaman);

/// Konu satırının sağındaki zaman. Bugün ve dün SAAT taşır — gün zaten
/// bölüm başlığında yazılı, satırda bir daha "Dün" demek tekrar olurdu.
/// Daha eskisi gün ve ay ("20 Ara"); başka bir yılsa yıl da eklenir, yoksa
/// geçen Aralık'ın konusu bu Aralık'ınki sanılırdı.
String konuZamanEtiketi(DateTime zaman, DateTime simdi, String dil) {
  if (takvimGunFarki(zaman, simdi) <= 1) return mesajSaati(zaman, dil);
  if (zaman.year == simdi.year) return DateFormat('d MMM', dil).format(zaman);
  return DateFormat('d MMM y', dil).format(zaman);
}

/// Sohbetteki gün ayırıcısı: "Bugün", "Dün", "20 Aralık", "20 Aralık 2025".
String gunAyiriciEtiketi(
    AppLocalizations l10n, DateTime zaman, DateTime simdi, String dil) {
  final fark = takvimGunFarki(zaman, simdi);
  if (fark <= 0) return l10n.chatDayToday;
  if (fark == 1) return l10n.chatDayYesterday;
  if (zaman.year == simdi.year) return DateFormat('d MMMM', dil).format(zaman);
  return DateFormat('d MMMM y', dil).format(zaman);
}
