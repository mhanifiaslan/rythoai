/// HESAP — profilin dördüncü satırının açtığı ekran.
///
/// ## Neden ayrı bir ekran (sahip onayı 2026-12-13)
///
/// Profil dört satıra indi (Rytho+ · Doğum kaydı · Bildirimler · Hesap).
/// Kalan sekiz satır burada, üç küçük başlık altında; hiçbir satır
/// kaybolmadı, yalnız bir düzey aşağı indi.
///
/// Akordeon DEĞİL: açılınca profil yeniden uzar ve şikâyetin kendisi
/// buydu. "›" uygulamanın her yerinde "yeni sayfa" demek; tek gezinme dili.
///
/// ## Hesabı sil burada ve SON satır
///
/// Play'in hesap silme sayfası (`web/legal/hesap-silme.html`) "Profil →
/// Hesap ekranına gidin … en alttaki 'Hesabı sil' satırına dokunun" diyor
/// ve hosting yayını kilitli (CLAUDE.md §7). Eski hâlde bu cümle iki yerden
/// yanlıştı: "Hesap" bir grup başlığıydı, ekran değil; ve silme bir satır
/// değil Kişisel bilgiler formunun dibinde 12 pt soluk bir düğmeydi. Şimdi
/// harfiyen doğru. Silme TEK yerden açılır (`profil_bilgi_mimarisi_test`).
library;

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:package_info_plus/package_info_plus.dart';

import '../../core/providers.dart' show profileProvider;
import '../../l10n/app_localizations.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/common.dart' show SettingsRow;
import '../../widgets/glass.dart' show GlassPanel;
import '../../widgets/onay.dart' show onayliCikis;
import 'account_screen.dart';
import 'delete_account.dart' show showDeleteAccountSheet;
import 'feedback_screen.dart';
import 'profile_sections.dart';
import 'sign_in_methods_screen.dart';

User? _gecerliKullanici() => FirebaseAuth.instance.currentUser;

/// Uygulamanın görünen sürümü: "1.20.0 (54)". Okunamazsa `null`.
///
/// NEDEN Hakkında satırının değeri: destek yazışmasında ilk soru "hangi
/// sürüm" ve uygulama bunu hiçbir yerde göstermiyordu. Uygulama içi geri
/// bildirimde derleme numarası her isteğin `X-App-Build` başlığıyla zaten
/// gidiyor; mağaza yorumu ve e-postada gitmiyor, kullanıcı okuyup yazmalı.
///
/// Hata yutulur: sürüm bir bilgi satırı, okunamaması ekranı düşürmemeli.
/// Okunamayan değer "—" çizilir, uydurulmaz.
final uygulamaSurumuProvider = FutureProvider<String?>((_) async {
  try {
    final paket = await PackageInfo.fromPlatform();
    return '${paket.version} (${paket.buildNumber})';
  } catch (e) {
    debugPrint('Uygulama sürümü okunamadı: $e');
    return null;
  }
});

class HesapEkrani extends ConsumerWidget {
  const HesapEkrani({super.key, this.kullanici = _gecerliKullanici});

  /// Oturumdaki kullanıcı — TEST DİKİŞİ (`ProfileScreen.kullanici` ile aynı
  /// gerekçe: Firebase başlatılmadan pompalanabilsin).
  @visibleForTesting
  final User? Function() kullanici;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final profil = ref.watch(profileProvider).value ?? const {};
    final surum = ref.watch(uygulamaSurumuProvider);

    void ac(Widget sayfa) => Navigator.of(context)
        .push(MaterialPageRoute<void>(builder: (_) => sayfa));

    return SettingsPage(
      title: l10n.accountSection,
      children: [
        _grupBaslik(l10n.accountGroupYours),
        _kart([
          SettingsRow(
            icon: Icons.person_outline_rounded,
            title: l10n.personalInfo,
            value: profil['username'] != null
                ? '@${profil['username']}'
                : profil['displayName'] as String?,
            onTap: () => ac(const AccountScreen()),
          ),
          // Giriş yöntemleri (F4): şifre atama + Google bağlama.
          SettingsRow(
            icon: Icons.key_outlined,
            title: l10n.signInMethodsRow,
            value: signInMethodsSummary(kullanici(), l10n),
            onTap: () => ac(const SignInMethodsScreen()),
          ),
        ]),
        _grupBaslik(l10n.profileSectionPrefs),
        _kart([
          SettingsRow(
            icon: Icons.lock_outline_rounded,
            title: l10n.privacy,
            onTap: () => ac(const PrivacySettingsScreen()),
          ),
          SettingsRow(
            icon: Icons.tune_rounded,
            title: l10n.languageAndSounds,
            onTap: () => ac(const AppearanceSettingsScreen()),
          ),
        ]),
        // Marka grubu (D5): geri bildirim ve künye kullanıcının tercihi
        // değil, Rytho ile ilişkisi.
        _grupBaslik(kMarka),
        _kart([
          // GB-turu: mağaza yorumu ve e-posta dışında bize tek dokunuşla
          // ulaşılan yer; yanıt bildirim olarak döner.
          SettingsRow(
            icon: Icons.forum_outlined,
            title: l10n.profileFeedback,
            onTap: () => ac(const FeedbackScreen()),
          ),
          SettingsRow(
            icon: Icons.info_outline_rounded,
            title: l10n.about,
            value: surum.isLoading ? null : (surum.value ?? '—'),
            onTap: () => ac(const AboutScreen()),
          ),
        ]),
        const SizedBox(height: RythoSpace.md),
        _kart([
          // Oturumu kapat (D5): onaylı ve tek yoldan (`onayliCikis` →
          // `signOutEverywhere`: KT4 — satır içi çıkış cihaz devralma
          // bayrağını sıfırlamıyordu). Ok işareti YOK: "›" yeni sayfa
          // demek, bu satır bir onay diyaloğu açıyor.
          SettingsRow(
            icon: Icons.logout_rounded,
            title: l10n.signOut,
            trailing: const SizedBox.shrink(),
            onTap: () => onayliCikis(context),
          ),
          // Sayfanın SON satırı — dosya başlığındaki gerekçe.
          SettingsRow(
            icon: Icons.delete_outline_rounded,
            title: l10n.deleteAccount,
            onTap: () => showDeleteAccountSheet(context),
          ),
        ]),
      ],
    );
  }

  /// Satırları tek karta dizer, aralarına profildeki ince çizgiyi koyar.
  static Widget _kart(List<Widget> satirlar) => GlassPanel(
        padding: const EdgeInsets.symmetric(vertical: RythoSpace.xs),
        child: Column(children: [
          for (var i = 0; i < satirlar.length; i++) ...[
            if (i > 0) const Divider(height: 1, indent: RythoSpace.lg),
            satirlar[i],
          ],
        ]),
      );

  /// Grup başlığı (R3-5): kartların üstünde küçük etiket.
  ///
  /// Büyük harf dönüşümü YOK (D2 Türkçe harf): `toUpperCase()` Türkçe
  /// bilmez ("Tercihler" → "TERCIHLER", noktasız I) ve rol tipografisi
  /// (`RythoType.label`: w600 + harf aralığı) zaten etiket ağırlığını
  /// taşıyor; bağırmaya gerek yok.
  static Widget _grupBaslik(String metin) => Padding(
        padding: const EdgeInsets.fromLTRB(
            RythoSpace.xl, RythoSpace.sm, RythoSpace.xl, RythoSpace.xxs),
        child: Text(metin, style: RythoType.label),
      );
}
