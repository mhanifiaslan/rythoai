// Telefon doğrulama hata metni — sunucunun "Error code: 39" reddi.
//
// Ölçülen (2026-12-07, Identity Platform istek kaydı): ret NUMARAYI izliyor;
// aynı numara iPhone'da da Android'de de reddedildi, aynı iPhone başka
// numaraya SMS gönderdi. Android SDK metni mesaja koyuyor, iOS SDK +
// FlutterFire yalnız `internal-error` iletiyor (metin gelmez).
//
// Neden ayrı bekçi: üç koşul birlikte yaşıyor — aşama (gönderim / bağlama),
// platform ve mesajdaki iz. Biri düşerse ekran ya ölçülmemiş bir sebep
// söyler ("çok deneme", "birkaç saat bekle" — eski metin), ya kod
// bağlarken "bu numaraya gönderilemiyor" der, ya da iOS'taki reddi
// "Bir şeyler ters gitti"ye geri indirir.

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/features/profile/phone_verify_screen.dart';
import 'package:rytho/l10n/app_localizations.dart';

AppLocalizations _tr() => lookupAppLocalizations(const Locale('tr'));

FirebaseAuthException _hata(String kod, [String? mesaj]) =>
    FirebaseAuthException(code: kod, message: mesaj);

const _iosGenel =
    'An internal error has occurred, print and inspect the error details '
    'for more information.';

void main() {
  final l10n = _tr();

  group('gönderim aşaması — Error code 39', () {
    test('iOS internal-error (metin gelmez): ret cümlesi + iz düşülür', () {
      final s = telefonHatasi(_hata('internal-error', _iosGenel), l10n,
          gonderim: true, platform: TargetPlatform.iOS);
      expect(s.metin, l10n.phoneSendRefused);
      expect(s.kaydet, isTrue);
    });

    test('iOS internal-error, mesajsız: ret cümlesi + iz', () {
      final s = telefonHatasi(_hata('internal-error'), l10n,
          gonderim: true, platform: TargetPlatform.iOS);
      expect(s.metin, l10n.phoneSendRefused);
      expect(s.kaydet, isTrue);
    });

    test('Android internal-error + "[ Error code:39 ]": ret cümlesi, iz yok',
        () {
      final s = telefonHatasi(
          _hata('internal-error',
              'An internal error has occurred. [ Error code:39 ]'),
          l10n,
          gonderim: true,
          platform: TargetPlatform.android);
      expect(s.metin, l10n.phoneSendRefused);
      expect(s.kaydet, isFalse);
    });

    test('unknown + "Error code:39" iki platformda da ret cümlesi', () {
      for (final p in [TargetPlatform.iOS, TargetPlatform.android]) {
        final s = telefonHatasi(_hata('unknown', '[ Error code:39 ]'), l10n,
            gonderim: true, platform: p);
        expect(s.metin, l10n.phoneSendRefused, reason: '$p');
        expect(s.kaydet, isFalse, reason: '$p');
      }
    });

    test('mesajda 17499: ret cümlesi', () {
      final s = telefonHatasi(_hata('internal-error', 'code 17499'), l10n,
          gonderim: true, platform: TargetPlatform.android);
      expect(s.metin, l10n.phoneSendRefused);
      expect(s.kaydet, isFalse);
    });

    test('Android internal-error, iz YOK: sebep ölçülmedi → genel + iz', () {
      final s = telefonHatasi(
          _hata('internal-error', 'An internal error has occurred.'), l10n,
          gonderim: true, platform: TargetPlatform.android);
      expect(s.metin, l10n.genericError);
      expect(s.kaydet, isTrue);
    });
  });

  group('bağlama aşaması — SMS gönderilmiyor, ret cümlesi YANLIŞ olur', () {
    test('iOS internal-error: genel metin + iz', () {
      final s = telefonHatasi(_hata('internal-error', _iosGenel), l10n,
          gonderim: false, platform: TargetPlatform.iOS);
      expect(s.metin, l10n.genericError);
      expect(s.kaydet, isTrue);
    });

    test('mesajda Error code:39 olsa bile: genel metin + iz', () {
      for (final p in [TargetPlatform.iOS, TargetPlatform.android]) {
        final s = telefonHatasi(_hata('unknown', '[ Error code:39 ]'), l10n,
            gonderim: false, platform: p);
        expect(s.metin, l10n.genericError, reason: '$p');
        expect(s.kaydet, isTrue, reason: '$p');
      }
    });
  });

  group('torba dal', () {
    test('iOS web-internal-error (reCAPTCHA sayfası): genel metin + iz', () {
      final s = telefonHatasi(
          _hata('web-internal-error',
              'Requests from this iOS client application <empty> are blocked.'),
          l10n,
          gonderim: true,
          platform: TargetPlatform.iOS);
      expect(s.metin, l10n.genericError);
      expect(s.kaydet, isTrue);
    });

    test('tanınmayan kod Android\'de genel metin + iz', () {
      final s = telefonHatasi(_hata('bilinmeyen-bir-kod'), l10n,
          gonderim: true, platform: TargetPlatform.android);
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
          for (final gonderim in [true, false]) {
            final s = telefonHatasi(_hata(g.key), l10n,
                gonderim: gonderim, platform: p);
            expect(s.metin, g.value, reason: '$p gonderim=$gonderim');
            expect(s.kaydet, isFalse, reason: '$p gonderim=$gonderim');
          }
        }
      });
    }
  });

  test('platform verilmezse defaultTargetPlatform okunur', () {
    debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
    addTearDown(() => debugDefaultTargetPlatformOverride = null);
    expect(telefonHatasi(_hata('internal-error'), l10n, gonderim: true).metin,
        l10n.phoneSendRefused);
    debugDefaultTargetPlatformOverride = TargetPlatform.android;
    expect(telefonHatasi(_hata('internal-error'), l10n, gonderim: true).metin,
        l10n.genericError);
  });

  // Eski metnin iki ölçülmemiş iddiası geri gelmesin: ret 12 gün sürdü
  // (saatler değil) ve bir numara günlükteki İLK denemesinde reddedildi
  // (deneme sayısı değil). Sözlüğün iki dilinde de.
  test('ret cümlesi süre ya da deneme sayısı iddia etmez', () {
    final en = lookupAppLocalizations(const Locale('en'));
    final tr = l10n.phoneSendRefused.toLowerCase();
    for (final yasak in ['saat', 'deneme yüzünden', 'çok sayıda']) {
      expect(tr.contains(yasak), isFalse, reason: yasak);
    }
    final ing = en.phoneSendRefused.toLowerCase();
    for (final yasak in ['hour', 'too many', 'attempts']) {
      expect(ing.contains(yasak), isFalse, reason: yasak);
    }
  });
}
