import 'package:firebase_analytics/firebase_analytics.dart';
import 'package:flutter/foundation.dart';

/// Basit analytics cephesi — tüm olay adları tek yerde dursun.
///
/// Olaylar arka planda gönderilir; hata olursa uygulama akışını etkilemez.
///
/// **Kural: burada yalnızca var olan akışların olayları durur.** Şema bir
/// dönem kaldırılmış özelliklerin olaylarını taşıdı (gönderi yayınlama,
/// takip, kanal aboneliği, yüz analizi) — hiçbiri tetiklenmiyordu ama
/// konsolda var görünüyor, ölçümü kirletiyordu.
///
/// **Olaylara kişisel veri girmez.** Parametreler yalnızca dar kümeli
/// kategorilerdir (burç, rapor türü, tepki anahtarı); doğum verisi, kullanıcı
/// adı, arkadaş kimliği veya sohbet içeriği hiçbir olayda taşınmaz.
class Analytics {
  Analytics._();

  /// Olayı Firebase yerine YAKALAYAN kanal — TEST DİKİŞİ.
  ///
  /// Dikişsiz hâlde bir olayın parametre taşıyıp taşımadığı hiçbir testte
  /// sorulamıyordu: `purchase_started` ve `purchase_completed` parametresiz
  /// gönderiliyordu ve "hangi yüzey sattı" sorusunun cevapsız kalması yalnız
  /// konsolda, haftalar sonra fark edilirdi. `null` = üretim yolu.
  @visibleForTesting
  static void Function(String ad, Map<String, Object>? parametreler)?
      testKaydedicisi;

  static Future<void> _log(String name, [Map<String, Object>? params]) async {
    final kaydedici = testKaydedicisi;
    if (kaydedici != null) {
      kaydedici(name, params);
      return;
    }
    try {
      await FirebaseAnalytics.instance.logEvent(name: name, parameters: params);
    } catch (e) {
      debugPrint('Analytics olayı gönderilemedi ($name): $e');
    }
  }

  // --- Okumalar ---

  /// Rapor üretimi — type: daily | natal | bazi | synastry | dyad
  /// Sihirbaz hunisi (O3): adım başına bir olay — drop-off ölçülmeden
  /// oyunlaştırmanın işe yarayıp yaramadığı bilinemez.
  static void onboardingStep(String step) =>
      _log('onboarding_step', {'step': step});

  static void reportGenerated(String type) =>
      _log('report_generated', {'report_type': type});

  /// I Ching çekimi yapıldı — method: coins | yarrow
  static void ichingCast(String method) =>
      _log('iching_cast', {'method': method});

  // --- Abonelik ---
  //
  // Dönüşüm hunisi bu olaylarla ölçülür: paywall kaç kez göründü, kaç kişi
  // satın almaya başladı, kaçı tamamladı, kaçı sonuçsuz kapattı. Ortadaki
  // adım olmadan "paywall çalışmıyor" ile "mağaza akışı düşüyor" ayırt
  // edilemez. Dördü de aynı `reason`ı taşır: huni YÜZEY BAŞINA kurulabilsin.
  //
  // `reason` = `PaywallKaynak.etiket`. Değerler burada LİSTELENMEZ: bu yorum
  // "intro | locked" diyordu ve kaynak sekize çıktığında bayat kaldı; liste
  // tek yerde, `features/paywall/paywall_acilis.dart`ta yaşıyor.

  /// Paywall açıldı.
  static void paywallShown(String reason) =>
      _log('paywall_shown', {'reason': reason});

  /// Paywall satın alma ya da geri yükleme OLMADAN kapandı. Sonuçlanan
  /// açılış bu olayı göndermez; yani `paywall_shown` − `paywall_closed`
  /// yaklaşık sonuçlanan açılış sayısıdır (süreç öldürülürse kapanış hiç
  /// gönderilmez, fark o kadar şişer).
  static void paywallClosed(String reason) =>
      _log('paywall_closed', {'reason': reason});

  /// Kullanıcı satın alma akışını başlattı.
  static void purchaseStarted(String reason) =>
      _log('purchase_started', {'reason': reason});

  /// Satın alma tamamlandı ve mağaza yetkiyi verdi (sunucunun görmesi
  /// gecikmiş olabilir; ekran o hâlde de kapanıyor) — product: mağaza ürün
  /// kimliği (dar küme: aylık/yıllık ürünler; kişisel veri değil).
  static void purchaseCompleted(
          {required String reason, required String product}) =>
      _log('purchase_completed', {'reason': reason, 'product': product});

  /// Satın alımlar geri yüklendi — found: aktif abonelik bulundu mu.
  static void purchasesRestored({required bool found}) =>
      _log('purchases_restored', {'found': found.toString()});

  /// Rytho+ daveti açıldı — kind: trial_last | free | lapsed (`DavetKipi`),
  /// step: merdivendeki kaçıncı davet (1..5). Basamak ölçülmezse "kaçıncı
  /// davetten sonra kimse dönmüyor" sorusu cevapsız kalır ve merdivenin
  /// sıkıp sıkmadığı bilinemez.
  static void plusInviteShown({required String kind, required int step}) =>
      _log('plus_invite_shown', {'kind': kind, 'step': step});

  /// Davet nasıl bitti — result: cta | not_now | dismiss. Satış, `cta`dan
  /// sonra açılan paywall'ın `purchase_completed{reason: invite_sheet}`
  /// olayında sayılır; burada yalnız davetin kendisi.
  static void plusInviteResult({required String kind, required String result}) =>
      _log('plus_invite_result', {'kind': kind, 'result': result});

  // --- Bildirimler ---
  //
  // Bu kategoride retention doğrudan bildirime bağlı; izin oranı ve
  // bildirimden dönüş ölçülmezse bildirim sisteminin işe yarayıp yaramadığı
  // bilinemez.

  /// Sistem bildirim izni sorusunun sonucu.
  static void notificationPermission({required bool granted}) =>
      _log('notification_permission', {'granted': granted.toString()});

  /// Bildirime dokunularak uygulama açıldı — type: daily | streak | friend
  static void notificationOpened(String type) =>
      _log('notification_opened', {'notification_type': type});

  // --- Arkadaş katmanı ---

  /// Arkadaşlık daveti gönderildi.
  static void friendInviteSent() => _log('friend_invite_sent');

  /// Hazır tepki gönderildi — reaction: kapalı kümeden anahtar.
  static void reactionSent(String reaction) =>
      _log('reaction_sent', {'reaction': reaction});

  // --- Hesap ---

  /// Kullanıcı hesabını sildi. Kayıp analizinde en anlamlı sinyal.
  static void accountDeleted() => _log('account_deleted');

  // --- Geri bildirim (GB-turu) ---

  /// Uygulama içi geri bildirim gönderildi — type: bug | suggestion | other.
  /// Metin TAŞINMAZ: serbest metin kişisel veri içerebilir; ölçülen şey
  /// kanalın kullanılıp kullanılmadığı ve türlerin dağılımı.
  static void feedbackSent(String type) =>
      _log('feedback_sent', {'feedback_type': type});

  // --- Zorunlu güncelleme ---

  /// Güncelleme ekranı açıldı (PBZ). Eşik yükseltildiğinde kaç kullanıcının
  /// kilitlendiği ölçülmezse eşiğin bedeli bilinemez.
  static void forceUpdateShown() => _log('force_update_shown');
}
