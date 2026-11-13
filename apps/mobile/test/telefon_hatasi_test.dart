// Telefon doğrulama hata metni — iOS'ta torba `internal-error` "birkaç saat
// sonra dene" DEMEZ (2026-11-12 iPhone ölçümü), Android'de der (2026-08-07).
//
// Neden ayrı bekçi: eşleştirme iki platformda farklı ve fark yalnız bir
// koşulda yaşıyor. Koşul tek platforma indirilirse ya da koruma izi
// kontrolü düşerse ekran ya yanlış "bekle" der (iOS) ya da canlıdaki
// Android'in ölçülmüş metni sessizce genel metne iner.

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/features/profile/phone_verify_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';

AppLocalizations _tr() => lookupAppLocalizations(const Locale('tr'));

FirebaseAuthException _hata(String kod, [String? mesaj]) =>
    FirebaseAuthException(code: kod, message: mesaj);

void main() {
  final l10n = _tr();

  group('internal-error platforma göre ayrışır', () {
    test('iOS, koruma izi YOK: genel metin ve iz düşülür', () {
      final s = telefonHatasi(
          _hata('internal-error', 'An internal error has occurred.'), l10n,
          platform: TargetPlatform.iOS);
      expect(s.metin, l10n.genericError);
      expect(s.metin, isNot(l10n.phoneTemporarilyBlocked));
      expect(s.kaydet, isTrue);
    });

    test('iOS, mesajsız: genel metin ve iz düşülür', () {
      final s = telefonHatasi(_hata('internal-error'), l10n,
          platform: TargetPlatform.iOS);
      expect(s.metin, l10n.genericError);
      expect(s.kaydet, isTrue);
    });

    test('iOS, mesajda "Error code:39": geçici durdurma metni', () {
      final s = telefonHatasi(
          _hata('internal-error', 'An internal error has occurred. '
              '[ Error code:39 ]'),
          l10n,
          platform: TargetPlatform.iOS);
      expect(s.metin, l10n.phoneTemporarilyBlocked);
      expect(s.kaydet, isFalse);
    });

    test('iOS, mesajda 17499: geçici durdurma metni', () {
      final s = telefonHatasi(_hata('internal-error', 'code 17499'), l10n,
          platform: TargetPlatform.iOS);
      expect(s.metin, l10n.phoneTemporarilyBlocked);
      expect(s.kaydet, isFalse);
    });

    test('Android, koruma izi YOK: davranış değişmedi (geçici durdurma)', () {
      final s = telefonHatasi(
          _hata('internal-error', 'An internal error has occurred.'), l10n,
          platform: TargetPlatform.android);
      expect(s.metin, l10n.phoneTemporarilyBlocked);
      expect(s.kaydet, isFalse);
    });
  });

  group('torba dal (default)', () {
    test('iOS web-internal-error (reCAPTCHA sayfası): genel metin + iz', () {
      final s = telefonHatasi(
          _hata('web-internal-error',
              'Requests from this iOS client application <empty> are blocked.'),
          l10n,
          platform: TargetPlatform.iOS);
      expect(s.metin, l10n.genericError);
      expect(s.kaydet, isTrue);
    });

    test('unknown + "Error code:39" iki platformda da geçici durdurma', () {
      for (final p in [TargetPlatform.iOS, TargetPlatform.android]) {
        final s = telefonHatasi(
            _hata('unknown', '[ Error code:39 ]'), l10n,
            platform: p);
        expect(s.metin, l10n.phoneTemporarilyBlocked, reason: '$p');
        expect(s.kaydet, isFalse, reason: '$p');
      }
    });

    test('tanınmayan kod Android\'de de genel metin + iz', () {
      final s = telefonHatasi(_hata('bilinmeyen-bir-kod'), l10n,
          platform: TargetPlatform.android);
      expect(s.metin, l10n.genericError);
      expect(s.kaydet, isTrue);
    });
  });

  group('bilinen kodlar iz düşmez ve kendi metnini alır', () {
    final beklenen = <String, String>{
      'credential-already-in-use': l10n.phoneTakenError,
      'account-exists-with-different-credential': l10n.phoneTakenError,
      'invalid-verification-code': l10n.phoneCodeWrong,
      'invalid-verification-id': l10n.phoneCodeWrong,
      'invalid-phone-number': l10n.phoneInvalid,
      'too-many-requests': l10n.phoneTooManyTries,
      'quota-exceeded': l10n.phoneTooManyTries,
      'operation-not-allowed': l10n.phoneSmsDisabled,
      'app-not-authorized': l10n.phoneAppNotVerified,
      'missing-client-identifier': l10n.phoneAppNotVerified,
    };
    for (final g in beklenen.entries) {
      test(g.key, () {
        for (final p in [TargetPlatform.iOS, TargetPlatform.android]) {
          final s = telefonHatasi(_hata(g.key), l10n, platform: p);
          expect(s.metin, g.value, reason: '$p');
          expect(s.kaydet, isFalse, reason: '$p');
        }
      });
    }
  });

  test('platform verilmezse defaultTargetPlatform okunur', () {
    debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
    addTearDown(() => debugDefaultTargetPlatformOverride = null);
    final s = telefonHatasi(_hata('internal-error'), l10n);
    expect(s.metin, l10n.genericError);
    debugDefaultTargetPlatformOverride = TargetPlatform.android;
    expect(telefonHatasi(_hata('internal-error'), l10n).metin,
        l10n.phoneTemporarilyBlocked);
  });
}
