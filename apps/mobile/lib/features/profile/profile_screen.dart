import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../theme/rytho_tokens.dart';
import '../../widgets/common.dart';
import '../../widgets/dogum_formu.dart' show dogumTarihiYazisi;
import '../../widgets/glass.dart' show GlassPanel, SkeletonPanel;
import '../paywall/paywall_acilis.dart' show PaywallKaynak, acPaywall;
import 'birth_record_screen.dart';
import 'avatar_editor.dart';
import 'hesap_ekrani.dart';
import 'profile_sections.dart' show NotificationSettingsScreen;
import 'subscription_screen.dart';
import '../../core/plus_teklif.dart' show surecteSatinAlindiProvider;
import '../../core/providers.dart';
import '../../core/subscription.dart';
import '../../core/wallet.dart';
import '../../theme/rytho_theme.dart';
import '../../widgets/nebula_widgets.dart';
import '../../l10n/app_localizations.dart';

/// Bakiye yazısı: "12 kredi" — okunmamışsa "—".
///
/// Cüzdan `AsyncValue` olarak alınıyor (B10): yüklenirken, hatada ya da
/// sunucu okunamadığında sayı UYDURULMAZ; sıfır "bitti" demek.
String _bakiyeMetni(AsyncValue<WalletStatus> cuzdan, AppLocalizations l10n) {
  final c = cuzdan.hasError ? null : cuzdan.value;
  return c == null || c.bilinmiyor ? '—' : l10n.tokenBalanceChip(c.total);
}

/// Abonelik satırının değeri: "Rytho+ · 320 kredi" / "— · 320 kredi" /
/// "— · —".
///
/// Plan adı TEK sınıflandırıcıdan ([PlusTeklifKitlesi]) gelir. Eski hâl
/// `active`e bakıp denemedeki kullanıcıya "Rytho+" diyordu — ölçülen şey
/// (sunucu denemesi, `trial_days_left` dolu) yanlış adla sunuluyordu ve
/// "deneme" uygulamada üç ekranda üç ayrı ölçütle hesaplanıyordu.
///
/// Bilinmiyorsa "—": eski hâl `.value ?? none` ile abonelik YÜKLENİRKEN
/// aboneye "Ücretsiz" diyordu (ölçüldü 2026-10-10). Okunmamış bir plana ad
/// vermek, okunmamış bir bakiyeye sayı vermekle aynı yalan. İki yarı
/// BAĞIMSIZ: bakiye ayrı uçtan (`/billing/wallet`) okunuyor; abonelik
/// okunamazken okunmuş bakiyeyi de "—" yapmak, ölçüleni saklamak olurdu
/// (teklif önerisindeki "— · —" yalnız ikisi de okunamadığında).
String abonelikOzetiMetni(
  PlusTeklifKitlesi kitle,
  AsyncValue<WalletStatus> cuzdan,
  AppLocalizations l10n,
) {
  final plan = switch (kitle) {
    PlusTeklifKitlesi.bilinmiyor => '—',
    PlusTeklifKitlesi.abone => kPlusAdi,
    PlusTeklifKitlesi.deneme => l10n.subStatusTrial,
    PlusTeklifKitlesi.eskiAbone || PlusTeklifKitlesi.ucretsiz =>
      l10n.subPlanFree,
  };
  return '$plan · ${_bakiyeMetni(cuzdan, l10n)}';
}

/// Profilin ilk satırı — ne yazar, nereye gider.
///
/// [teklif] true ise satır paywall'ı açar (`PaywallKaynak.profil`), değilse
/// Abonelik ekranını.
typedef PlusSatiri = ({
  String baslik,
  String? altYazi,
  String deger,
  bool teklif,

  /// Başlığın ekran okuyucu metni — glifsiz ([SettingsRow.titleSemanticsLabel]).
  String baslikSemantik,
});

/// Teklif satırının başındaki işaret — başlık hapıyla aynı glif.
const _kPlusGlif = '✦';

/// Profilin Rytho+ satırının DÖRT hâli — saf işlev, bekçisi ekransız.
///
/// - Bilinmiyor ve abone: "Abonelik ve krediler" → Abonelik ekranı. Teklif
///   dili ve ✦ YOK: okunmamış bir durumda ödemiş kullanıcıya satış satırı
///   çizilmez, abonede kalan şey satış değil yönetim (yenilenme, iptal,
///   geri yükleme, K2 kredi paketi).
/// - Ücretsiz, deneme, eski abone: "✦ Rytho+'a geç" → doğrudan paywall
///   (sahip onayı 2026-12-13). Eski hâlde ücretsiz kullanıcı satın almaya
///   profilden İKİ dokunuşla ulaşıyordu ve satır 11 satırın 9.'suydu.
///   Abonelik ekranındaki kayıp yok: geri yükleme paywall'da, bakiye ve
///   devir notu kredi mağazasında.
///
/// [surecteSatinAlindi]: bu süreçte satın alma ya da geri yükleme başarılı
/// oldu ama sunucu henüz yakalamadı (`SatinAlmaSonucu.sunucuGecikti`).
/// Kitle bir süre "abone değil" okunur; ödemiş kullanıcıya teklif satırı
/// gösterilmesin diye satır o arada BİLİNMİYOR gibi çizilir — başlık
/// hapının da süreç boyunca gizlenmesiyle aynı kilit (plus_teklif.dart,
/// kilit 3).
///
/// [denemeGunu] yalnız gösterim içindir (sunucunun `trial_days_left`i);
/// kim deneme sayılır kararı [kitle]de, yani `core/subscription.dart`ta.
/// Kalan 1 gün "son gün" DEĞİL "son 24 saat": sunucu kalan süreyi YUKARI
/// yuvarlıyor, 1 = en çok 24 saat ve deneme ertesi sabah bitebilir.
PlusSatiri plusSatiri({
  required PlusTeklifKitlesi kitle,
  required bool surecteSatinAlindi,
  required int? denemeGunu,
  required AsyncValue<WalletStatus> cuzdan,
  required AppLocalizations l10n,
}) {
  final etkin = surecteSatinAlindi && kitle.teklifGorur
      ? PlusTeklifKitlesi.bilinmiyor
      : kitle;
  if (!etkin.teklifGorur) {
    return (
      baslik: l10n.profileSubscriptionRow,
      altYazi: null,
      deger: abonelikOzetiMetni(etkin, cuzdan, l10n),
      teklif: false,
      baslikSemantik: l10n.profileSubscriptionRow,
    );
  }
  final altYazi = switch (etkin) {
    PlusTeklifKitlesi.deneme => denemeGunu == null
        ? l10n.subStatusTrial
        : denemeGunu <= 1
            ? l10n.plusInviteTrialTitle
            : l10n.profilePlusTrialDays(denemeGunu),
    PlusTeklifKitlesi.eskiAbone => l10n.plusInviteLapsedTitle,
    _ => l10n.profilePlusFreeSubtitle,
  };
  return (
    baslik: '$_kPlusGlif ${l10n.subGoPlus}',
    altYazi: altYazi,
    deger: _bakiyeMetni(cuzdan, l10n),
    teklif: true,
    baslikSemantik: l10n.subGoPlus,
  );
}

User? _gecerliKullanici() => FirebaseAuth.instance.currentUser;

/// PROFİL — kendi profilin: kimlik, günlük seri ve **dört satır**.
///
/// ## Dört satır (sahip onayı 2026-12-13)
///
/// Rytho+ · Doğum kaydı · Bildirimler · Hesap. Geri kalan her şey Hesap
/// ekranında (`hesap_ekrani.dart`), oradaki gerekçeyle. Eski hâl tek
/// kaydırma sütununda 3 kart, 3 grup başlığı ve 11 satırdı; sahibin
/// tarifi "10 değil 3-4 tane göreyim". Cihaz turu 1 (`34e754c`) kartları
/// birleştirmişti ama satır sayısı önce de sonra da 11'di — sayıyı
/// tutan bir bekçi yoktu, şimdi var (`profil_bilgi_mimarisi_test`).
///
/// NEDEN bu dört: Rytho+ satırı aboneliği yönetmenin tek girişi ve satın
/// almanın başlık hapından sonraki kalıcı yolu (eskiden 11 satırın 9.'su,
/// üçüncü kartın içindeydi). Doğum kaydı tüm
/// okumaların temeli ve Atlas'ın "doğum kaydı yok" kartı kullanıcıyı
/// bu sekmeye gönderip satırı burada bulacağını varsayıyor. Bildirimler
/// üst düzeyde kalıyor çünkü gizlilik politikasının dört kopyası "Profil >
/// Bildirimler" diyor; yol ancak satır burada durursa doğru.
///
/// Başlık "Sicil" değil "Profil" (sahip onayı): alt sekme ve hukuk
/// metinleri "Profil" diyordu, kullanıcı tek kavram için iki ad görüyordu.
///
/// Bu ekran yalnızca kullanıcının kendisine gösterilir; `users/{uid}` dokümanı
/// doğum verisi içerdiği için Firestore'da da yalnızca sahibine okunabilir.
/// Arkadaşların gördüğü alanlar ayrı bir karttan gelir (`publicProfiles/{uid}`).
class ProfileScreen extends ConsumerStatefulWidget {
  const ProfileScreen({super.key, this.kullanici = _gecerliKullanici});

  /// Oturumdaki kullanıcı — TEST DİKİŞİ. Üretimde `FirebaseAuth.instance`;
  /// testte Firebase başlatılmadan ekran pompalanabilsin diye değiştirilir
  /// (sihirbazın `SihirbazSeciciler`i ile aynı gerekçe).
  @visibleForTesting
  final User? Function() kullanici;

  @override
  ConsumerState<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends ConsumerState<ProfileScreen> {
  // Bildirim izni buradan İSTENMİYOR: profil ekranını açmak izin sormak için
  // yanlış an. İzin, kullanıcı ilk değeri gördükten sonra ana ekranda
  // isteniyor (bkz. core/notifications.dart ve sky_screen).

  @override
  Widget build(BuildContext context) {
    final profilAsync = ref.watch(profileProvider);
    final profile = profilAsync.value ?? {};
    final user = widget.kullanici();
    final l10n = AppLocalizations.of(context);
    final dil = Localizations.localeOf(context).toLanguageTag();

    // Profil henüz yüklenmediyse iskelet (R12-B3): eskiden bu ekran boş
    // haritayla ("yok" gibi görünen alanlarla) açılıyordu.
    if (profilAsync.isLoading && profile.isEmpty) {
      return Scaffold(
        backgroundColor: Colors.transparent,
        appBar: AppBar(title: Text(l10n.profileTitle)),
        body: ListView(
            padding: const EdgeInsets.only(top: 20, bottom: 110),
            children: const [
              SkeletonPanel(height: 140),
              SkeletonPanel(height: 84),
              SkeletonPanel(height: 220),
            ]),
      );
    }

    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(title: Text(l10n.profileTitle)),
      body: ListView(
          padding: const EdgeInsets.only(top: 8, bottom: 110),
          children: [
        const SizedBox(height: 12),
        Center(
          // Avatar dokunulabilir (U1): galeriden seç → konumlandır/
          // yakınlaştır → yükle. Küçük kalem rozeti dokunulabilirliği
          // İLAN eder — rozetsiz avatar "sadece resim" okunur.
          child: Pressable(
            onTap: _fotoDegistir,
            child: Stack(children: [
              Container(
                padding: const EdgeInsets.all(3),
                decoration: const BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: RythoColors.primaryGradient,
                  boxShadow: [
                    BoxShadow(
                        color: RythoColors.magentaGlow, blurRadius: 26),
                  ],
                ),
                child: CircleAvatar(
                  radius: 40,
                  backgroundColor: RythoColors.inkLight,
                  backgroundImage: profile['photoUrl'] != null
                      ? NetworkImage(profile['photoUrl'])
                      : null,
                  child: profile['photoUrl'] == null
                      ? Text('☽', style: RythoText.display(28))
                      : null,
                ),
              ),
              Positioned(
                right: 0,
                bottom: 0,
                child: Container(
                  padding: const EdgeInsets.all(5),
                  decoration: BoxDecoration(
                    color: RythoColors.inkLighter,
                    shape: BoxShape.circle,
                    border: Border.all(color: RythoColors.glassStroke),
                  ),
                  child: const Icon(Icons.edit_rounded,
                      size: 12, color: RythoColors.goldBright),
                ),
              ),
            ]),
          ),
        ),
        const SizedBox(height: 12),
        Center(
          child: Text(
              profile['displayName'] ??
                  user?.displayName ??
                  l10n.defaultUserName,
              style: RythoText.display(26)),
        ),
        const SizedBox(height: 4),
        Center(
          child: Text(user?.email ?? '',
              style: RythoText.mono(11, color: RythoColors.parchmentDim)),
        ),
        const SizedBox(height: 14),
        Center(
          child: Wrap(spacing: 8, children: [
            for (final badge in [
              if (profile['sunSign'] != null)
                (
                  emoji: '☀️',
                  text: localizedSignName(l10n, profile['sunSign'] as String?)
                ),
              if (profile['moonSign'] != null)
                (
                  emoji: '🌙',
                  text: localizedSignName(l10n, profile['moonSign'] as String?)
                ),
              if (profile['ascendant'] != null)
                (
                  emoji: '⬆️',
                  text: localizedSignName(l10n, profile['ascendant'] as String?)
                ),
            ])
              Builder(builder: (_) {
                // Profildeki değerler sembol içeriyor ("Kova ♒"), birebir
                // eşleşme tutmaz — rozet rengi bu yüzden hep varsayılana
                // düşüyordu.
                final signIndex = signIndexOf(badge.text);
                final color = signIndex >= 0
                    ? RythoColors.signColors[signIndex]
                    : RythoColors.lilac;
                // Firestore'daki değer Türkçe ("Kova ♒"); rozet metni arayüz
                // diline çevrilir, tanınmazsa geldiği gibi gösterilir.
                final ad = signIndex >= 0
                    ? signDisplayName(l10n, signIndex)
                    : badge.text;
                return Container(
                  padding: const EdgeInsets.symmetric(
                      horizontal: 12, vertical: 6),
                  decoration: BoxDecoration(
                    color: color.withValues(alpha: 0.14),
                    border: Border.all(color: color.withValues(alpha: 0.5)),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text('${badge.emoji} $ad',
                      style: RythoText.body(12, w: FontWeight.w700)),
                );
              }),
            // Günlük seri rozeti burç çiplerinin yanında (cihaz bulgusu
            // 2026-10-14: "profil çok yoğun"). Eskiden tam boy bir kartı
            // vardı — tek sayı için bir kart. Sıfırda rozet kendini gizler.
            StreakBadge(
                count: (profile['streakCount'] as num?)?.toInt() ?? 0),
          ]),
        ),
        // Takipçi/takip sayaçları kaldırıldı: tek yönlü takip yerine karşılıklı
        // arkadaşlık modeli kullanılıyor (bkz. features/friends).
        //
        // ---------- DÖRT SATIR (sahip onayı 2026-12-13) ----------
        //
        // TEK kart, grup başlığı YOK: dört satırı başlıklarla bölmek eski
        // "kart + başlık + kart" yoğunluğunu küçük ölçekte geri getirirdi.
        // Ayrıntılar Hesap ekranında ve orada gruplu.
        const SizedBox(height: RythoSpace.md),
        GlassPanel(
          padding: const EdgeInsets.symmetric(vertical: RythoSpace.xs),
          child: Column(children: [
            _plusSatiri(l10n),
            const Divider(height: 1, indent: RythoSpace.lg),
            SettingsRow(
              icon: Icons.cake_outlined,
              title: l10n.birthRecord,
              subtitle: l10n.birthRecordRowSubtitle,
              value: dogumTarihiYazisi(profile['birthDate'] as String?, dil),
              onTap: () => _ac(const BirthRecordScreen()),
            ),
            const Divider(height: 1, indent: RythoSpace.lg),
            SettingsRow(
              icon: Icons.notifications_none_rounded,
              title: l10n.notifications,
              onTap: () => _ac(const NotificationSettingsScreen()),
            ),
            const Divider(height: 1, indent: RythoSpace.lg),
            // Alt yazı Hesap'ın içini sayıyor: "Gizlilik", "Dil" ve "Geri
            // bildirim" üst düzeyden kalktı ve satırın adı tek başına
            // onların nereye gittiğini söylemiyor.
            SettingsRow(
              icon: Icons.person_outline_rounded,
              title: l10n.accountSection,
              subtitle: l10n.accountRowSubtitle,
              onTap: () => _ac(HesapEkrani(kullanici: widget.kullanici)),
            ),
          ]),
        ),
        // "Gönderilerin" bölümü kaldırıldı: kullanıcı üretimi serbest metin
        // v1 kapsamı dışında. Yerine Faz 5'te arkadaş katmanı (seri, hazır
        // tepkiler, günlük ikili dinamik) gelecek.
        const SizedBox(height: 24),
      ]),
    );
  }

  /// Rytho+ satırı — hâli [plusSatiri]'nda, burada yalnız çizim ve yön.
  ///
  /// Kitle TEK sınıflandırıcıdan okunur ([plusTeklifKitlesiProvider]);
  /// ekran kendi `active`/ürün kimliği kararını kurmaz.
  Widget _plusSatiri(AppLocalizations l10n) {
    final satir = plusSatiri(
      kitle: ref.watch(plusTeklifKitlesiProvider),
      surecteSatinAlindi: ref.watch(surecteSatinAlindiProvider),
      denemeGunu: ref.watch(subscriptionProvider).value?.trialDaysLeft,
      cuzdan: ref.watch(walletProvider),
      l10n: l10n,
    );
    return SettingsRow(
      icon: Icons.workspace_premium_outlined,
      title: satir.baslik,
      titleSemanticsLabel: satir.baslikSemantik,
      subtitle: satir.altYazi,
      value: satir.deger,
      onTap: satir.teklif
          ? () => acPaywall(context, kaynak: PaywallKaynak.profil)
          : () => _ac(const SubscriptionScreen()),
    );
  }

  void _ac(Widget sayfa) =>
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => sayfa));

  Future<void> _fotoDegistir() async {
    final l10n = AppLocalizations.of(context);
    final mesajci = ScaffoldMessenger.of(context);
    try {
      final ok = await changeAvatar(context);
      if (ok && mounted) {
        mesajci.showSnackBar(
            SnackBar(content: Text(l10n.avatarUpdated)));
      }
    } catch (_) {
      // Yükleme/ağ hatası: sessiz kalmak "bastım, olmadı" bırakır.
      if (mounted) {
        mesajci.showSnackBar(
            SnackBar(content: Text(l10n.avatarChangeFailed)));
      }
    }
  }
}

// `_row` ve `_FaceConsentRow` KALDIRILDI (Tasarım A4). Etiket-değer
// satırı `LabelValueRow`'a, rıza satırı da gizlilik alt sayfasına
// taşındı (bkz. profile_sections.dart).
