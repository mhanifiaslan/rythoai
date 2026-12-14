// Profil ekranı bekçileri (D5 §6; 2026-12-13'te dört satıra göre yeniden).
//
// Ölçülen kusurlar (2026-10-10): "Oturumu kapat" ekranın tek dolu CTA'sı,
// ONAYSIZ ve dock'un hemen üstündeydi; abonelik satırı yüklenirken aboneye
// "Ücretsiz" diyordu (`.value ?? none`); doğum tarihi ham ISO basılıyordu;
// grup başlıkları `toUpperCase()` ile bağırıyordu (Türkçe bilmez).
// 2026-12-13: abonelik özeti denemedeki kullanıcıya "Rytho+" diyordu —
// eski fikstür `SubscriptionStatus(active: true)` ürünsüz/denemesiz bir
// FORCE_PLUS hesabıydı ama "abone" diye adlandırılıp bu kusuru çiviliyordu.
//
// Dört satırın sayısı, sırası ve Hesap ekranının kayıpsızlığı
// `profil_bilgi_mimarisi_test.dart`ta.
import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/subscription.dart';
import 'package:rytho/core/wallet.dart';
import 'package:rytho/features/profile/hesap_ekrani.dart';
import 'package:rytho/features/profile/profile_screen.dart';
import 'package:rytho/l10n/app_localizations_tr.dart';
import 'package:rytho/theme/rytho_tokens.dart';
import 'package:rytho/widgets/atlas_widgets.dart' show GoldButton;
import 'package:rytho/widgets/common.dart' show SettingsRow;

import 'profil_bilgi_mimarisi_test.dart' show profilPompala;

final _tr = AppLocalizationsTr();

/// Kaynak bekçisi bir şeyin YOKLUĞUNU ararken kendi açıklama yorumuna
/// takılmasın: tam satır yorumları atılır.
String _yorumsuz(String yol) => File(yol)
    .readAsStringSync()
    .replaceAll('\r\n', '\n')
    .split('\n')
    .where((s) => !s.trimLeft().startsWith('//'))
    .join('\n');

Future<void> _hesap(WidgetTester tester) =>
    profilPompala(tester, ana: HesapEkrani(kullanici: () => null));

void main() {
  group('Oturumu kapat — Hesap ekranında', () {
    testWidgets('GoldButton YOK, SettingsRow VAR', (tester) async {
      await _hesap(tester);

      expect(find.widgetWithText(GoldButton, _tr.signOut), findsNothing,
          reason: 'dock üstündeki onaysız dolu CTA geri gelmiş');
      expect(find.widgetWithText(SettingsRow, _tr.signOut), findsOneWidget);
      expect(find.byType(GoldButton), findsNothing,
          reason: 'Hesap ekranında dolu CTA yok; her satır kendi sayfasını '
              'açar');
    });

    testWidgets('dokununca onay diyaloğu: gövde signOutConfirmBody; '
        'vazgeç → diyalog kapanır', (tester) async {
      await _hesap(tester);

      await tester.tap(find.widgetWithText(SettingsRow, _tr.signOut));
      await tester.pump();
      await tester.pump(RythoMotion.base);

      expect(find.byType(AlertDialog), findsOneWidget);
      expect(find.text(_tr.signOutConfirmBody), findsOneWidget,
          reason: 'çıkışın bedeli (bildirimler durur) söylenmeli');
      // Başlık + onay düğmesi, ikisi de `signOut`; satırın kendisi de.
      expect(find.text(_tr.signOut), findsNWidgets(3));

      await tester.tap(find.widgetWithText(TextButton, _tr.cancel));
      await tester.pump();
      await tester.pump(RythoMotion.base);
      expect(find.byType(AlertDialog), findsNothing);
    });

    testWidgets('profilde dolu CTA ve çıkış satırı YOK', (tester) async {
      await profilPompala(tester);
      expect(find.byType(GoldButton), findsNothing);
      expect(find.text(_tr.signOut), findsNothing);
    });
  });

  group('abonelikOzetiMetni — okunmamış plana ad verilmez', () {
    const w = WalletStatus(allowance: 12, purchased: 0, monthlyAllowance: 100);

    test('bilinmiyor + cüzdan yükleniyor → "— · —" (eski hâl "Ücretsiz" '
        'diyordu)', () {
      expect(
          abonelikOzetiMetni(PlusTeklifKitlesi.bilinmiyor,
              const AsyncValue.loading(), _tr),
          '— · —');
    });

    test('cüzdan hata / okunamadı → bakiye "—"', () {
      expect(
          abonelikOzetiMetni(PlusTeklifKitlesi.bilinmiyor,
              AsyncValue.error('x', StackTrace.empty), _tr),
          '— · —');
      expect(
          abonelikOzetiMetni(PlusTeklifKitlesi.abone,
              const AsyncValue.data(WalletStatus.unknown), _tr),
          '$kPlusAdi · —');
    });

    test('abone → kPlusAdi; deneme → subStatusTrial (Rytho+ DEĞİL); '
        'ücretsiz ve eski abone → subPlanFree', () {
      const c = AsyncValue.data(w);
      final kredi = _tr.tokenBalanceChip(12);
      expect(abonelikOzetiMetni(PlusTeklifKitlesi.abone, c, _tr),
          '$kPlusAdi · $kredi');
      expect(abonelikOzetiMetni(PlusTeklifKitlesi.deneme, c, _tr),
          '${_tr.subStatusTrial} · $kredi');
      expect(abonelikOzetiMetni(PlusTeklifKitlesi.ucretsiz, c, _tr),
          '${_tr.subPlanFree} · $kredi');
      expect(abonelikOzetiMetni(PlusTeklifKitlesi.eskiAbone, c, _tr),
          '${_tr.subPlanFree} · $kredi');
    });

    testWidgets('ekranda: kitle bilinmiyor ve cüzdan gelmemişken satır "—" '
        'yazar, "Ücretsiz" YAZMAZ', (tester) async {
      await profilPompala(tester,
          kitle: PlusTeklifKitlesi.bilinmiyor,
          abonelik: Completer<SubscriptionStatus>().future,
          cuzdan: Completer<WalletStatus>().future);

      expect(find.text('— · —'), findsOneWidget);
      expect(find.textContaining(_tr.subPlanFree), findsNothing,
          reason: 'yüklenirken aboneye "Ücretsiz" denmez');
    });
  });

  group('grup başlıkları bağırmaz — Hesap ekranında', () {
    testWidgets('üç başlık olduğu gibi: Hesabın · Tercihler · Rytho',
        (tester) async {
      await _hesap(tester);
      expect(find.text(_tr.accountGroupYours), findsOneWidget);
      expect(find.text(_tr.profileSectionPrefs), findsOneWidget);
      expect(find.text(kMarka), findsOneWidget);
      expect(find.text('TERCİHLER'), findsNothing);
      expect(find.text('TERCIHLER'), findsNothing);
    });

    test('kaynak: toUpperCase yok, dolu CTA yok; çıkış onaylı ve marka '
        'grubu Hesap ekranında (yorumsuz)', () {
      for (final yol in [
        'lib/features/profile/profile_screen.dart',
        'lib/features/profile/hesap_ekrani.dart',
      ]) {
        final k = _yorumsuz(yol);
        expect(k, isNot(contains('toUpperCase(')), reason: yol);
        expect(k, isNot(contains('GoldButton(')), reason: yol);
      }
      final hesap = _yorumsuz('lib/features/profile/hesap_ekrani.dart');
      expect(hesap, contains('onayliCikis(context)'));
      expect(hesap, contains('_grupBaslik(kMarka)'));
    });
  });

  group('doğum tarihi satırı', () {
    testWidgets('ISO değil, dilde tarih: 7 Mart 1988', (tester) async {
      await profilPompala(tester);
      expect(find.text('7 Mart 1988'), findsOneWidget);
      expect(find.text('1988-03-07'), findsNothing);
    });
  });
}
