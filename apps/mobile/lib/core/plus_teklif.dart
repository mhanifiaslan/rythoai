/// Rytho+ teklif kadansı — kime, ne zaman, kaç kez (sahip onayı 2026-12-13).
///
/// ## Neden var
/// Uygulamanın kendiliğinden gösterdiği tek satış anı, hesap ömründe bir
/// kez açılan tanıtım paywall'ıydı ve onun bayrağı CİHAZA bağlıydı: aynı
/// telefondaki ikinci hesap tanıtımı hiç görmüyordu, yeniden kurulumda ise
/// bir hesap ikinci kez görüyordu. Denemesi biten kullanıcıya da, aboneliği
/// düşene de hiçbir şey söylenmiyordu. Burada üç şey tek yerde duruyor:
/// hesap (uid) başına cihaz kaydı, saf karar ([oturumIsteminiSec]) ve kararı
/// ekranda uygulayan akış ([oturumIsteminiYurut]).
///
/// ## En ağır hata: aboneye teklif
/// Beş kilit, her birinin bekçisi ayrı (`plus_teklif_karar_test`,
/// `plus_davet_test`):
/// 1. Kitle `bilinmiyor` iken hiçbir şey — ne yüzey ne sayaç.
/// 2. Göstermeden hemen önce `/billing/status` TAZE okunur; "süresi geçti"
///    diyen cevapta mağazaya da sorulur (`magazaYetkisiniOku`).
/// 3. Bu cihazda başarılı satın alma / geri yükleme (paywall'da da Abonelik
///    ekranında da): 7 gün otomatik teklif yok; süreç boyunca hap da gizli
///    ([surecteSatinAlindiProvider]).
/// 4. Davet sayfası açıkken kitle teklif dışına düşerse sayfa kapanır.
/// 5. Tek sınıflandırıcı: kitle YALNIZ `plusTeklifKitlesiProvider`dan.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/legacy.dart' show StateProvider;
import 'package:shared_preferences/shared_preferences.dart';

import '../features/paywall/paywall_acilis.dart' show PaywallKaynak, acPaywall;
import '../features/paywall/plus_davet.dart' show acPlusDavet;
import 'analytics.dart';
import 'gun_donumu.dart' show gunAnahtari;
import 'notifications.dart'
    show ensureNotificationPermissionAsked, notificationPromptShown;
import 'oturum.dart';
import 'providers.dart' show authStateProvider;
import 'subscription.dart'
    show
        MagazaYetkisi,
        PlusTeklifKitlesi,
        SubscriptionStatus,
        magazaYetkisiOkuyucuProvider,
        plusTeklifKitlesi,
        plusTeklifKitlesiProvider,
        subscriptionProvider;

// ---------------------------------------------------------------------------
// Sabitler — sahip kararları (2026-12-13), ölçülmüş değil.
// ---------------------------------------------------------------------------

/// Ücretsiz kullanıcının davet merdiveni: son otomatik tekliften bu kadar
/// TAKVİM günü sonra. Son basamakta sabit kalır ("bir daha gösterme" yok,
/// tavan 30 günde bir).
const List<int> kUcretsizMerdiveni = [3, 7, 14, 30];

/// Eski abonenin merdiveni. Düşüş bu cihazda GÖRÜLDÜYSE önüne 0 eklenir
/// ("sona erdi" daveti ilk uygun oturumda); görülmediyse (yeniden kurulum)
/// doğrudan 7'den başlar — ne zaman düştüğünü bilmediğimiz birine "az önce
/// sona erdi" demek ölçülmemiş bir şey söylemek olurdu.
const List<int> kEskiAboneMerdiveni = [7, 14, 30];

/// Analitik `step` tavanı: 30 günlük basamaktan sonrası hep 5.
const int kAdimTavani = 5;

/// Son para ekranından (paywall ya da kredi mağazası, 402 dahil) bu kadar
/// süre otomatik teklif yok. Denemede pencere kısa: deneme üç gün sürüyor
/// ve 72 saat onun tamamını yutardı.
const Duration kParaEkraniSessizligi = Duration(hours: 72);
const Duration kDenemeParaEkraniSessizligi = Duration(hours: 24);

/// Bu cihazda başarılı satın alma / geri yüklemeden sonra otomatik teklif
/// yok. Sunucu yetkiyi geç görürse kitle bir süre "abone değil" okunur;
/// o pencerede ödemiş kullanıcıya davet açılmasın.
const Duration kSatinAlmaSessizligi = Duration(days: 7);

/// İlk değer çizildikten sonra teklif bu kadar bekler. Bir BEKLEME, hareket
/// değil: kullanıcı ekranı bir an görsün, açılırken önüne sayfa düşmesin.
/// O arada başka rota açılırsa teklif iptal edilir ve sayaç yanmaz.
const Duration kTeklifGecikmesi = Duration(seconds: 1);

// ---------------------------------------------------------------------------
// Karar türleri
// ---------------------------------------------------------------------------

/// Davetin kipi — metin ve analitik `kind` buradan.
enum DavetKipi {
  /// Denemenin son 24 saati (`trialDaysLeft == 1`).
  denemeSonu('trial_last'),
  ucretsiz('free'),

  /// Eski abone: "Rytho+ üyeliğin sona erdi".
  sonaErdi('lapsed');

  const DavetKipi(this.etiket);

  /// `plus_invite_*` olaylarının `kind` parametresi.
  final String etiket;
}

enum IstemTuru { yok, tanitim, bildirimIzni, davet }

/// [oturumIsteminiSec]in cevabı: bu oturumda ne açılır?
@immutable
class OturumIstemi {
  const OturumIstemi._(this.tur) : kip = null, adim = null;

  const OturumIstemi.davet(DavetKipi this.kip, int this.adim)
      : tur = IstemTuru.davet;

  static const yok = OturumIstemi._(IstemTuru.yok);
  static const tanitim = OturumIstemi._(IstemTuru.tanitim);
  static const bildirimIzni = OturumIstemi._(IstemTuru.bildirimIzni);

  final IstemTuru tur;
  final DavetKipi? kip;

  /// Merdivendeki kaçıncı davet (1..[kAdimTavani]) — analitik `step`.
  final int? adim;

  /// Satış mı? Taze okuma yalnız bunlardan önce yapılır.
  bool get teklif => tur == IstemTuru.tanitim || tur == IstemTuru.davet;

  @override
  bool operator ==(Object other) =>
      other is OturumIstemi &&
      other.tur == tur &&
      other.kip == kip &&
      other.adim == adim;

  @override
  int get hashCode => Object.hash(tur, kip, adim);

  @override
  String toString() => tur == IstemTuru.davet
      ? 'OturumIstemi.davet(${kip!.name}, $adim)'
      : 'OturumIstemi.${tur.name}';
}

// ---------------------------------------------------------------------------
// Hesap başına cihaz kaydı
// ---------------------------------------------------------------------------

/// Bir hesabın (uid) BU CİHAZDAKİ teklif geçmişi.
///
/// Cihazda tutuluyor, sunucuda değil: sunucuya alan eklemek deploy
/// bağımlılığı doğururdu ve kaydın ayırt ettiği şey ("bu cihaz kullanıcıyı
/// denemede gördü") zaten yalnız cihazda ölçülüyor. Bedeli: yeniden kurulum
/// kaydı sıfırlar (Android'de `allowBackup=false`), en kötü sonuç bir fazla
/// teklif.
@immutable
class PlusTeklifKaydi {
  const PlusTeklifKaydi({
    required this.ilkGun,
    this.sonOtomatikGun,
    this.basamak = 0,
    this.tanitimGoruldu = false,
    this.denemeGoruldu = false,
    this.denemeDavetiGoruldu = false,
    this.aboneGoruldu = false,
  });

  /// Kaydın oluştuğu yerel takvim günü. O gün otomatik teklif YOK: yeni
  /// kurulum, güncelleme günü ve mağaza incelemesi bundan korunur.
  final String ilkGun;

  /// Son otomatik teklifin (tanıtım ya da davet) yerel günü — günde en çok
  /// bir teklif ve merdivenin tabanı.
  final String? sonOtomatikGun;

  /// Merdivende kaç davet gösterildi. Deneme daveti SAYMAZ (yoksa denemeden
  /// çıkan kullanıcının merdiveni 3 yerine 7'den başlardı); abone görülünce
  /// sıfırlanır.
  final int basamak;

  /// Tanıtım paywall'ı bu hesaba gösterildi (ömürde bir kez).
  final bool tanitimGoruldu;

  /// Bu cihaz hesabı denemede gördü: tanıtım "deneme süren bitti" bağlam
  /// satırını ancak o zaman taşır. Sunucu biten denemeyi hiç olmamış
  /// denemeden ayırmıyor; ayrım yalnız buradan gelir.
  final bool denemeGoruldu;

  /// Denemenin son 24 saati daveti gösterildi (bir kez).
  final bool denemeDavetiGoruldu;

  /// Bu cihaz hesabı abone gördü: sonradan eski aboneye düşerse "sona
  /// erdi" daveti ilk uygun oturumda gelir.
  final bool aboneGoruldu;

  PlusTeklifKaydi copyWith({
    String? sonOtomatikGun,
    int? basamak,
    bool? tanitimGoruldu,
    bool? denemeGoruldu,
    bool? denemeDavetiGoruldu,
    bool? aboneGoruldu,
  }) =>
      PlusTeklifKaydi(
        ilkGun: ilkGun,
        sonOtomatikGun: sonOtomatikGun ?? this.sonOtomatikGun,
        basamak: basamak ?? this.basamak,
        tanitimGoruldu: tanitimGoruldu ?? this.tanitimGoruldu,
        denemeGoruldu: denemeGoruldu ?? this.denemeGoruldu,
        denemeDavetiGoruldu: denemeDavetiGoruldu ?? this.denemeDavetiGoruldu,
        aboneGoruldu: aboneGoruldu ?? this.aboneGoruldu,
      );

  Map<String, Object?> toJson() => {
        'ilkGun': ilkGun,
        if (sonOtomatikGun != null) 'sonOtomatikGun': sonOtomatikGun,
        'basamak': basamak,
        'tanitimGoruldu': tanitimGoruldu,
        'denemeGoruldu': denemeGoruldu,
        'denemeDavetiGoruldu': denemeDavetiGoruldu,
        'aboneGoruldu': aboneGoruldu,
      };

  /// Bozuk ya da tanınmayan kayıtta `null` — çağıran ne yapacağına karar
  /// verir (bkz. [plusTeklifKaydiniOku]).
  static PlusTeklifKaydi? fromJson(Object? ham) {
    if (ham is! Map) return null;
    final ilk = ham['ilkGun'];
    final son = ham['sonOtomatikGun'];
    final basamak = ham['basamak'];
    if (ilk is! String || _gunCoz(ilk) == null) return null;
    if (son != null && (son is! String || _gunCoz(son) == null)) return null;
    if (basamak != null && (basamak is! int || basamak < 0)) return null;
    bool b(String ad) => ham[ad] == true;
    return PlusTeklifKaydi(
      ilkGun: ilk,
      sonOtomatikGun: son as String?,
      basamak: (basamak as int?) ?? 0,
      tanitimGoruldu: b('tanitimGoruldu'),
      denemeGoruldu: b('denemeGoruldu'),
      denemeDavetiGoruldu: b('denemeDavetiGoruldu'),
      aboneGoruldu: b('aboneGoruldu'),
    );
  }

  @override
  bool operator ==(Object other) =>
      other is PlusTeklifKaydi &&
      other.ilkGun == ilkGun &&
      other.sonOtomatikGun == sonOtomatikGun &&
      other.basamak == basamak &&
      other.tanitimGoruldu == tanitimGoruldu &&
      other.denemeGoruldu == denemeGoruldu &&
      other.denemeDavetiGoruldu == denemeDavetiGoruldu &&
      other.aboneGoruldu == aboneGoruldu;

  @override
  int get hashCode => Object.hash(ilkGun, sonOtomatikGun, basamak,
      tanitimGoruldu, denemeGoruldu, denemeDavetiGoruldu, aboneGoruldu);

  @override
  String toString() => 'PlusTeklifKaydi(${toJson()})';
}

DateTime? _gunCoz(String gun) {
  final p = gun.split('-');
  if (p.length != 3) return null;
  final y = int.tryParse(p[0]);
  final a = int.tryParse(p[1]);
  final g = int.tryParse(p[2]);
  if (y == null || a == null || g == null) return null;
  // UTC: yaz saati geçişinde yerel gece yarıları 23 ya da 25 saat arayla
  // düşer ve `inDays` bir günü yutardı.
  return DateTime.utc(y, a, g);
}

/// İki yerel gün anahtarı arasındaki TAKVİM günü farkı.
///
/// Saat farkı değil takvim günü: merdiven "3 gün sonra" diyor; dün akşam
/// 22:00'deki tekliften bu sabah 09:00'a "0 gün" demek kullanıcının
/// takvimiyle çelişirdi.
int gunFarki(String once, String sonra) =>
    _gunCoz(sonra)!.difference(_gunCoz(once)!).inDays;

/// Kaydı bu oturumda görülen kitleyle günceller — SAF.
///
/// Abone görülünce merdiven sıfırlanır: yeniden abone olup tekrar düşen
/// kullanıcı önceki merdivenin 30 günlük basamağına değil "sona erdi"
/// davetine döner.
PlusTeklifKaydi kitleyiIsle(PlusTeklifKaydi k, PlusTeklifKitlesi kitle) =>
    switch (kitle) {
      PlusTeklifKitlesi.deneme =>
        k.denemeGoruldu ? k : k.copyWith(denemeGoruldu: true),
      PlusTeklifKitlesi.abone => k.aboneGoruldu && k.basamak == 0
          ? k
          : k.copyWith(aboneGoruldu: true, basamak: 0),
      PlusTeklifKitlesi.bilinmiyor ||
      PlusTeklifKitlesi.eskiAbone ||
      PlusTeklifKitlesi.ucretsiz =>
        k,
    };

// ---------------------------------------------------------------------------
// SAF karar
// ---------------------------------------------------------------------------

/// Bu oturumda ne açılır? — SAF işlev, sırası teklif önerisinin §8'i:
/// tanıtım > bildirim izni > davet.
///
/// Otomatik teklifin (tanıtım ya da davet) şartları HEPSİ birlikte:
/// * oturum bütçesi boş (Büyük Üçlü, bildirim niyeti, para ekranı… bu
///   oturumu kesmediyse);
/// * kitle teklif görür ([PlusTeklifKitlesi.teklifGorur]) — `bilinmiyor` ve
///   `abone` HİÇBİR hücrede teklif almaz;
/// * kayıt okunabildi ([kayit] `null` değil) — okunamayan kayıtla "ilk gün"
///   ve "bugün gösterildi" bilinemez, bilinmeyen kadans sıkma demektir;
/// * kaydın ilk günü değil, bugün otomatik teklif yapılmadı;
/// * son 7 günde bu cihazda satın alma / geri yükleme yok, bu süreçte de yok;
/// * son para ekranından beri 72 saat (denemede 24) geçti.
///
/// Bildirim izni teklif değil: kitleye ve kayda bakmaz, yalnız bütçeye ve
/// iznin daha önce sorulup sorulmadığına. Kitle bilinmiyorken de sorulur —
/// eski akışın davranışı.
OturumIstemi oturumIsteminiSec({
  required PlusTeklifKitlesi kitle,
  required int? denemeGunuKaldi,
  required PlusTeklifKaydi? kayit,
  required OturumButcesi butce,
  required bool izinSoruldu,
  required DateTime simdi,
  DateTime? sonParaEkrani,
  DateTime? sonSatinAlma,
  bool surecteSatinAlindi = false,
}) {
  if (butce.dolu) return OturumIstemi.yok;

  final bugun = gunAnahtari(simdi);
  final sessizlik = kitle == PlusTeklifKitlesi.deneme
      ? kDenemeParaEkraniSessizligi
      : kParaEkraniSessizligi;
  // Gelecekteki damga (saat geri alındı) negatif fark verir ve pencerenin
  // İÇİNDE sayılır: belirsizlikte teklif susar.
  final paraEkraniSessiz = sonParaEkrani != null &&
      simdi.difference(sonParaEkrani) < sessizlik;
  final satinAlmaSessiz = surecteSatinAlindi ||
      (sonSatinAlma != null &&
          simdi.difference(sonSatinAlma) < kSatinAlmaSessizligi);

  final teklifSerbest = kitle.teklifGorur &&
      kayit != null &&
      !satinAlmaSessiz &&
      !paraEkraniSessiz &&
      kayit.ilkGun != bugun &&
      kayit.sonOtomatikGun != bugun;

  if (teklifSerbest &&
      kitle == PlusTeklifKitlesi.ucretsiz &&
      !kayit.tanitimGoruldu) {
    return OturumIstemi.tanitim;
  }
  if (!izinSoruldu) return OturumIstemi.bildirimIzni;
  // Kutlama snackbar'ı çıkan oturumda davet atlanır (tanıtım kutlamadan
  // ÖNCE karara bağlanıyor; ikisi aynı oturuma düşmez).
  if (!teklifSerbest || butce.kutlama) return OturumIstemi.yok;
  return _davet(kitle, denemeGunuKaldi, kayit, bugun) ?? OturumIstemi.yok;
}

OturumIstemi? _davet(
    PlusTeklifKitlesi kitle, int? denemeGunu, PlusTeklifKaydi k, String bugun) {
  List<int> merdiven;
  DavetKipi kip;
  switch (kitle) {
    case PlusTeklifKitlesi.deneme:
      // Yalnız son 24 saat, bir kez. Sunucu kalan günü YUKARI yuvarlıyor
      // (`entitlements.trial_days_left`, en az 1): 1 = "en çok 24 saat
      // kaldı".
      if (denemeGunu != 1 || k.denemeDavetiGoruldu) return null;
      return const OturumIstemi.davet(DavetKipi.denemeSonu, 1);
    case PlusTeklifKitlesi.ucretsiz:
      // Davet tanıtımdan SONRA: tanıtım görülmeden davet açmak, Rytho+'ı
      // hiç anlatmadan "keşfet" demek olurdu.
      if (!k.tanitimGoruldu) return null;
      merdiven = kUcretsizMerdiveni;
      kip = DavetKipi.ucretsiz;
    case PlusTeklifKitlesi.eskiAbone:
      merdiven = k.aboneGoruldu
          ? const [0, ...kEskiAboneMerdiveni]
          : kEskiAboneMerdiveni;
      kip = DavetKipi.sonaErdi;
    case PlusTeklifKitlesi.bilinmiyor:
    case PlusTeklifKitlesi.abone:
      return null;
  }
  final aralik = merdiven[math.min(k.basamak, merdiven.length - 1)];
  final taban = k.sonOtomatikGun ?? k.ilkGun;
  if (gunFarki(taban, bugun) < aralik) return null;
  return OturumIstemi.davet(kip, math.min(k.basamak + 1, kAdimTavani));
}

// ---------------------------------------------------------------------------
// Kalıcı depo
// ---------------------------------------------------------------------------

/// Hesabın kayıt anahtarı.
String plusTeklifAnahtari(String uid) => 'plusTeklif.$uid';

/// ESKİ cihaz geneli tanıtım bayrağı — yalnız göç için okunur.
const String kEskiTanitimAnahtari = 'introPaywallShown';

/// Cihaz damgaları: para ekranı ve satın alma hesaptan bağımsız "bu cihazda"
/// ölçülüyor (sahip tarifi: "bu cihazda son 7 gün"). Önek uid anahtarından
/// ayrı ki bir uid damga adıyla çakışamasın.
const String _kSonParaEkrani = 'plusTeklifCihaz.sonParaEkraniMs';
const String _kSonSatinAlma = 'plusTeklifCihaz.satinAlmaMs';

/// Hesabın kaydını okur; yoksa BUGÜN doğar.
///
/// **Göç:** eski genel `introPaywallShown` true ise bu cihazda onu İLK okuyan
/// hesap tanıtımı "görmüş" sayılır ve genel anahtar silinir. Eski bayrak
/// cihaz geneliydi; hangi hesabın gördüğünü bilmiyoruz, ama silinmeden
/// kalsaydı ya hiçbir hesap tanıtımı göremezdi (eski davranış) ya da gören
/// hesap ikinci kez görürdü. İlk okuyan, büyük olasılıkla o cihazın tek
/// hesabıdır.
///
/// Bozuk kayıt yeniden doğar ama tanıtım "görüldü" sayılır: eski
/// `introPaywallShown`ın hata yolu da "gösterildi" diyordu — belirsizlikte
/// tam ekran satış sayfası açmamak güvenli taraf.
///
/// Depo hiç okunamazsa `null`: teklif o oturumda susar.
Future<PlusTeklifKaydi?> plusTeklifKaydiniOku(String uid,
    {required DateTime simdi}) async {
  try {
    final prefs = await SharedPreferences.getInstance();
    final anahtar = plusTeklifAnahtari(uid);
    final ham = prefs.getString(anahtar);
    PlusTeklifKaydi? kayit;
    var yaz = false;
    if (ham != null) {
      try {
        kayit = PlusTeklifKaydi.fromJson(jsonDecode(ham));
      } on FormatException {
        kayit = null;
      }
      if (kayit == null) {
        kayit = PlusTeklifKaydi(
            ilkGun: gunAnahtari(simdi), tanitimGoruldu: true);
        yaz = true;
      }
    } else {
      kayit = PlusTeklifKaydi(ilkGun: gunAnahtari(simdi));
      yaz = true;
    }
    final eski = prefs.getBool(kEskiTanitimAnahtari);
    if (eski == true && !kayit.tanitimGoruldu) {
      kayit = kayit.copyWith(tanitimGoruldu: true);
      yaz = true;
    }
    // Önce kayıt, sonra silme: arada süreç ölürse genel bayrak kalır ve
    // bir sonraki okuma göçü yeniden yapar (aynı hesap için etkisiz).
    if (yaz) await prefs.setString(anahtar, jsonEncode(kayit.toJson()));
    if (prefs.containsKey(kEskiTanitimAnahtari)) {
      await prefs.remove(kEskiTanitimAnahtari);
    }
    return kayit;
  } catch (_) {
    return null;
  }
}

Future<void> plusTeklifKaydiniYaz(String uid, PlusTeklifKaydi kayit) async {
  try {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(plusTeklifAnahtari(uid), jsonEncode(kayit.toJson()));
  } catch (_) {}
}

Future<DateTime?> _damgaOku(String anahtar) async {
  try {
    final prefs = await SharedPreferences.getInstance();
    final ms = prefs.getInt(anahtar);
    return ms == null ? null : DateTime.fromMillisecondsSinceEpoch(ms);
  } catch (_) {
    return null;
  }
}

Future<void> _damgaBas(String anahtar, DateTime an) async {
  try {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setInt(anahtar, an.millisecondsSinceEpoch);
  } catch (_) {}
}

Future<DateTime?> sonParaEkrani() => _damgaOku(_kSonParaEkrani);
Future<DateTime?> sonSatinAlma() => _damgaOku(_kSonSatinAlma);

// ---------------------------------------------------------------------------
// Sağlayıcılar
// ---------------------------------------------------------------------------

/// Bu SÜREÇTE başarılı satın alma / geri yükleme oldu.
///
/// Sunucu yetkiyi geç görürse (`SatinAlmaSonucu.sunucuGecikti`) kitle bir
/// süre "abone değil" okunur; ödemiş kullanıcının başlığında o arada
/// "✦ Rytho+" hapı durmasın. Süreç kapanınca kalkar — o zamana dek
/// sunucu çoktan yakalamış olur, 7 günlük damga da otomatik teklifi tutar.
///
/// Oturum kapanınca da kalkar (`GateRootGuard`, kapanış kenarı — çıkışın
/// her yolu oradan geçiyor): bayrak satın alan HESABIN gerçeği; aynı
/// süreçte giren başka bir hesaba taşınsaydı onun teklif yüzeylerini
/// sınıflandırıcıdan bağımsız gizlerdi.
final surecteSatinAlindiProvider = StateProvider<bool>((_) => false);

/// Teklif kaydının sahibi. Test dikişi de bu: `authStateProvider` Firebase
/// ister.
final teklifUidProvider =
    Provider<String?>((ref) => ref.watch(authStateProvider).value?.uid);

/// Gökyüzü başlığındaki "✦ Rytho+" hapı görünür mü? Kitle TEK
/// sınıflandırıcıdan; `active`e bakılmaz.
final plusHapGorunurProvider = Provider<bool>((ref) =>
    ref.watch(plusTeklifKitlesiProvider).teklifGorur &&
    !ref.watch(surecteSatinAlindiProvider));

// ---------------------------------------------------------------------------
// Ekran kancaları
// ---------------------------------------------------------------------------

/// Para ekranı (paywall ya da kredi mağazası) açıldı: oturum bütçesi dolar
/// ve 72/24 saatlik sessizliğin damgası basılır. `initState`ten çağrılır.
///
/// Bütçe kare SONUNDA yazılır: `initState` ağacın kurulumu sırasında koşar
/// ve oradan sağlayıcıya yazmak fırlatır (`GunDonumuGozcusu`nun ölçtüğü
/// hata). [takili] ekran o arada söküldüyse yazımı atlatır.
void paraEkraniAcildi(WidgetRef ref, {required bool Function() takili}) {
  unawaited(_damgaBas(_kSonParaEkrani, DateTime.now()));
  WidgetsBinding.instance.addPostFrameCallback((_) {
    if (!takili()) return;
    ref.read(oturumIstemiProvider.notifier).kesinti(Kesinti.paraEkrani);
  });
}

/// Satın alma ya da geri yükleme BAŞARILI (yetki geldi ya da sunucu
/// gecikti). Ekran söküldüyse yalnız cihaz damgası basılır.
void satinAlmaBasarili(WidgetRef ref, {required bool takili}) {
  unawaited(_damgaBas(_kSonSatinAlma, DateTime.now()));
  if (takili) ref.read(surecteSatinAlindiProvider.notifier).state = true;
}

// ---------------------------------------------------------------------------
// Akış
// ---------------------------------------------------------------------------

enum YurutmeSonucu {
  /// Karar verildi ve uygulandı (hiçbir şey açılmamış olabilir).
  tamam,

  /// Ekran şartı düştü (başka rota açıldı, sekme değişti, oturum döndü):
  /// hiçbir sayaç yanmadı, oturum yeniden denenebilir. Bütçe DOLDUYSA
  /// sonuç [tamam]dır — o oturumun kesintisi başka yerde yaşandı.
  ertelendi,
}

/// Oturumun istemini Gökyüzü'nde uygular.
///
/// [ekranUygun] Gökyüzü'nün ekran şartı (sekme önde, rota en üstte, günlük
/// kapı veri dalında); her beklemeden sonra yeniden sorulur. [tazeOku]
/// `/billing/status`ı ÖNBELLEĞE BAKMADAN okur — göstermeden hemen önce, ve
/// yeni oturumda önbellek zamanla eskiyebilecek bir hâldeyse (deneme,
/// abone) karardan önce.
/// [izinIste] bildirim izni sorulduysa `true` döner (test dikişi).
Future<YurutmeSonucu> oturumIsteminiYurut({
  required BuildContext context,
  required WidgetRef ref,
  required int oturum,
  required bool Function() ekranUygun,
  required Future<SubscriptionStatus> Function() tazeOku,
  DateTime Function() saat = DateTime.now,
  Future<bool> Function() izinIste = ensureNotificationPermissionAsked,
}) async {
  // null: devam. Bütçe dolduysa bu oturum bitti (tamam); ekran ya da
  // oturum değiştiyse sayaç yakmadan ertelenir.
  YurutmeSonucu? engel() {
    if (!context.mounted || !ekranUygun()) return YurutmeSonucu.ertelendi;
    final butce = ref.read(oturumIstemiProvider);
    if (butce.oturum != oturum) return YurutmeSonucu.ertelendi;
    if (butce.dolu) return YurutmeSonucu.tamam;
    return null;
  }

  if (!context.mounted || !ekranUygun()) return YurutmeSonucu.ertelendi;
  final simdi = saat();
  final uid = ref.read(teklifUidProvider);
  final kitle = ref.read(plusTeklifKitlesiProvider);
  final onbellek = ref.read(subscriptionProvider).value;
  final surecte = ref.read(surecteSatinAlindiProvider);
  final defter = ref.read(oturumIstemiProvider.notifier);

  // Kayıt bütçeye bakmadan okunur ve işlenir: "ilk gün" kaydın İLK
  // görüldüğü gün, ilk BOŞ oturum değil — Büyük Üçlü'nün kestiği açılış da
  // kaydı doğurur.
  PlusTeklifKaydi? kayit;
  if (uid != null) {
    kayit = await plusTeklifKaydiniOku(uid, simdi: simdi);
    final once = kayit;
    if (once != null) {
      kayit = kitleyiIsle(once, kitle);
      if (kayit != once) await plusTeklifKaydiniYaz(uid, kayit);
    }
  }
  var izinSoruldu = await notificationPromptShown();
  final sonPara = await sonParaEkrani();
  final sonSatin = await sonSatinAlma();

  OturumIstemi sec(PlusTeklifKitlesi k, int? denemeGunu) => oturumIsteminiSec(
        kitle: k,
        denemeGunuKaldi: denemeGunu,
        kayit: kayit,
        butce: ref.read(oturumIstemiProvider),
        izinSoruldu: izinSoruldu,
        simdi: simdi,
        sonParaEkrani: sonPara,
        sonSatinAlma: sonSatin,
        surecteSatinAlindi: surecte,
      );

  // Önbellek bu oturumda ESKİYEBİLİR mi? Deneme günü azalır, deneme biter,
  // aboneliğin dönemi biter — hiçbiri uygulamaya bir olay getirmiyor ve
  // süreç günlerce açık kalabiliyor. Önbellek "deneme, 2 gün" dedikçe son
  // 24 saat daveti de, denemesi biten kişinin tanıtımı da açılmazdı
  // (denetim bulgusu, 2026-12-14). Açılış oturumu hariç: önbellek o oturumda
  // açılışın kendi okuması, ikinci bir istek yalnız sabit yük olurdu
  // (`yetkiToplayiciProvider`daki 429 gerekçesi).
  final eskiyebilir = oturum > kIlkOturum &&
      (kitle == PlusTeklifKitlesi.deneme || kitle == PlusTeklifKitlesi.abone);

  // Taze cevap oturum başına BİR kez okunur ve önbellek bir kez düşürülür:
  // izin sorulamayınca ikinci tur da taze cevaba bakar, iki istek atmaz.
  SubscriptionStatus? tazeCevap;
  var dusuruldu = false;

  // En çok iki tur: izin sorulamadıysa (diyalog açılmadı) oturum kesilmiş
  // sayılmaz ve davete bakılır — yoksa izni hiç sorulamayan cihaz davet
  // de hiç görmezdi.
  for (var tur = 0; tur < 2; tur++) {
    final once = engel();
    if (once != null) return once;
    var istem = sec(kitle, onbellek?.trialDaysLeft);

    // Taze okuma iki durumda: önbellek bir TEKLİF diyorsa (göstermeden
    // hemen önce — kilit 2) ya da önbellek eskiyebilir ve teklifi
    // GİZLİYOR olabilir. `bilinmiyor` hiçbirine girmez (kilit 1).
    if (istem.teklif || eskiyebilir) {
      final taze = tazeCevap ??= await tazeOku();
      if (!context.mounted) return YurutmeSonucu.ertelendi;
      final tazeKitle = plusTeklifKitlesi(
          oturum: AsyncData<Object?>(uid),
          abonelik: AsyncData<SubscriptionStatus>(taze));
      // Önbellek yalnız taze okuma BAŞARILIYSA ve farklıysa düşürülür.
      // Okunamayan taze cevapla düşürmek, sağlam önbelleği "bilinmiyor"
      // yapıp yedi yüzeyi iskelete atardı.
      final dusur = taze.okunabildi &&
          (kitle != tazeKitle ||
              onbellek?.trialDaysLeft != taze.trialDaysLeft);
      if (dusur && !dusuruldu) {
        dusuruldu = true;
        ref.invalidate(subscriptionProvider);
      }
      final tazeIstem = sec(tazeKitle, taze.trialDaysLeft);
      if (tazeIstem != istem) {
        // İkisi de TEKLİF ama farklıysa bu oturumda hiçbiri açılmaz:
        // karar önbelleğe göre kurulmuştu, yenisini önbellek tazelenince
        // bir sonraki oturum verir. Teklif DIŞI cevap (izin, hiçbir şey)
        // uygulanır; önbellek teklif DEMİYORKEN taze cevabın teklifi de
        // uygulanır — o okuma da göstermeden hemen önce yapıldı.
        if (tazeIstem.teklif && istem.teklif) return YurutmeSonucu.tamam;
        istem = tazeIstem;
      }
      if (istem.teklif && dusur) {
        // Düşürülen önbellek yeniden okunurken kitle `bilinmiyor`
        // görünür ve açık davet o anda kendini kapatırdı (kilit 4).
        // Teklif, yüzeylerin de taze hâli gördüğü an açılır.
        try {
          await ref.read(subscriptionProvider.future);
        } catch (_) {}
        if (!context.mounted) return YurutmeSonucu.ertelendi;
      }
      if (istem.teklif && tazeKitle == PlusTeklifKitlesi.eskiAbone) {
        // Sunucu süresi geçen kaydı nedeninden ayırmıyor: mağaza ek süre
        // tanıyorsa ya da yenileme webhook'u gecikmişse kişi hâlâ
        // abonedir. Mağaza açık diyorsa ya da cevap vermiyorsa susulur.
        final magaza = await ref.read(magazaYetkisiOkuyucuProvider)();
        if (!context.mounted) return YurutmeSonucu.ertelendi;
        if (magaza == MagazaYetkisi.acik ||
            magaza == MagazaYetkisi.bilinmiyor) {
          return YurutmeSonucu.tamam;
        }
      }
      final sonra = engel();
      if (sonra != null) return sonra;
    }

    switch (istem.tur) {
      case IstemTuru.yok:
        return YurutmeSonucu.tamam;
      case IstemTuru.bildirimIzni:
        if (await izinIste()) {
          if (defter.mounted) defter.kesinti(Kesinti.bildirimIzni);
          return YurutmeSonucu.tamam;
        }
        izinSoruldu = true;
        continue;
      case IstemTuru.tanitim:
        // `engel()` bunu zaten sordu; çözümleyici kapanışın içini görmüyor.
        // Yazımlardan ÖNCE: söküldüyse sayaç yanmasın.
        if (!context.mounted) return YurutmeSonucu.ertelendi;
        final k = kayit!;
        // Kayıt ve bütçe AÇMADAN önce, beklemeden yazılır: tanıtım ömürde
        // bir kez — açıldıktan sonra süreç ölse bile ikinci kez açılmasın.
        unawaited(plusTeklifKaydiniYaz(
            uid!,
            k.copyWith(
                tanitimGoruldu: true, sonOtomatikGun: gunAnahtari(simdi))));
        defter.kesinti(Kesinti.tanitim);
        await acPaywall(context,
            kaynak: PaywallKaynak.tanitim, denemeBitti: k.denemeGoruldu);
        return YurutmeSonucu.tamam;
      case IstemTuru.davet:
        if (!context.mounted) return YurutmeSonucu.ertelendi;
        final k = kayit!;
        final kip = istem.kip!;
        // Satın almayla bitmeyen her sonuç merdiveni bir basamak ilerletir —
        // "Şimdi değil", sürükleme, geri, "Planları gör"e basıp almadan
        // kapatmak. Hepsi aynı olduğu için ilerleme GÖSTERİMDE yazılır;
        // satın alan zaten abone olur ve merdiveni abone görülünce sıfırlanır.
        unawaited(plusTeklifKaydiniYaz(
            uid!,
            kip == DavetKipi.denemeSonu
                ? k.copyWith(
                    denemeDavetiGoruldu: true,
                    sonOtomatikGun: gunAnahtari(simdi))
                : k.copyWith(
                    basamak: k.basamak + 1,
                    sonOtomatikGun: gunAnahtari(simdi))));
        defter.kesinti(Kesinti.davet);
        Analytics.plusInviteShown(kind: kip.etiket, step: istem.adim!);
        final sonuc = await acPlusDavet(context, kip: kip);
        final etiket = sonuc.etiket;
        if (etiket != null) {
          Analytics.plusInviteResult(kind: kip.etiket, result: etiket);
        }
        return YurutmeSonucu.tamam;
    }
  }
  return YurutmeSonucu.tamam;
}
