/// Telefon doğrulama — hesaba numara BAĞLAMA (ayrı giriş yöntemi değil).
///
/// ## Akış
///
/// 1. Kullanıcı numarasını girer → Firebase SMS gönderir
///    (`verifyPhoneNumber`; Android'de bazen SMS'siz otomatik doğrular).
/// 2. Kod girilir → `linkWithCredential` mevcut hesaba numarayı bağlar.
/// 3. Token TAZELENİR (`getIdToken(true)`) — `phone_number` claim'i ancak
///    yeni token'da görünür — ve sunucuya "bağladım, kaydet" denir
///    (`POST /account/phone/sync`, gövdesiz: sunucu numarayı TOKEN'dan okur,
///    istemci beyanına güvenmez).
///
/// Sunucu tarafında hash dizini rehber eşleşmesinin (R3) temelini kurar;
/// ham numara Firestore'a hiç yazılmaz.
library;

import 'dart:async';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_crashlytics/firebase_crashlytics.dart';
import 'package:flutter/foundation.dart'
    show TargetPlatform, defaultTargetPlatform, kDebugMode, visibleForTesting;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api.dart';
import '../../l10n/app_localizations.dart';
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/atlas_widgets.dart';
import '../../widgets/cosmic_scaffold.dart';
import '../../widgets/phone_number_field.dart';

/// Firebase'in telefon doğrulama hatasını ekran metnine çevirir. `kaydet`
/// true ise sebep istemciden görünmüyordur ve iz düşülmelidir (çağıran
/// Crashlytics'e yazar). `gonderim` hatanın SMS İSTEME aşamasında mı
/// (`verifyPhoneNumber`) yoksa kodu bağlama aşamasında mı
/// (`linkWithCredential`) geldiğini söyler: "bu numaraya kod
/// gönderilemiyor" yalnız ilkinde doğru bir cümledir.
///
/// Sunucunun "Error code: 39" reddi (Identity Platform istek kaydında
/// `SendVerificationCode`, gRPC 13) iki platforma FARKLI biçimde ulaşıyor:
/// - Android SDK metni mesajın içine koyuyor (`[ Error code:39 ]`, kod
///   `internal-error` ya da `unknown` — ikisi de cihazda görüldü,
///   2026-08-07 / 2026-08-12 / 2026-12-07).
/// - iOS SDK tanımadığı her sunucu cevabını `internalError` (17999) ile
///   sarıp genel açıklamayı veriyor, FlutterFire de alttaki hatayı
///   (`NSUnderlyingError`) düşürüyor: Dart'a yalnız `internal-error`
///   gelir, metin HİÇ gelmez (kaynakta okundu: `AuthBackend.swift`,
///   `FLTFirebaseAuthPlugin.m` `convertToFlutterError`). Gönderim
///   aşamasında iOS'ta ölçülen her `internal-error` (2026-11-12 → 12-07,
///   altı deneme) sunucu kaydında Error code 39'du.
///
/// Error 39 NUMARAYI izliyor, platformu ya da cihazı değil (ölçüldü
/// 2026-12-07): aynı numara iPhone'da da Android'de de reddedildi, aynı
/// iPhone dakikalar sonra başka bir numaraya SMS gönderdi; bir numara
/// ilk reddinden 12 gün sonra da reddedildi, bir başkası günlükteki ilk
/// denemesinde reddedildi. Kod Google'ın resmi belgelerinde geçmiyor
/// (araştırıldı 2026-12-07); bir Firebase çalışanının forumdaki "numara
/// başına deneme kotası" açıklaması o ilk-deneme reddine oturmuyor.
/// O yüzden metin
/// yalnız ölçüleni söyler — bu numaraya şu an gönderilemiyor; "çok
/// deneme yaptın" ya da "birkaç saat bekle" DEMEZ (eski metin ikisini de
/// diyordu, ikisi de bu verilerle çelişiyor).
@visibleForTesting
({String metin, bool kaydet}) telefonHatasi(
  FirebaseAuthException e,
  AppLocalizations l10n, {
  required bool gonderim,
  TargetPlatform? platform,
}) {
  // Ret her cihazda aynı kodla gelmiyor (Android'de 'unknown' da
  // görüldü) — koddan önce mesaja bak.
  final mesaj = e.message ?? '';
  final ret39 = mesaj.contains('17499') || mesaj.contains('Error code:39');
  switch (e.code) {
    case 'credential-already-in-use':
    case 'account-exists-with-different-credential':
      return (metin: l10n.phoneTakenError, kaydet: false);
    case 'invalid-verification-code':
    case 'invalid-verification-id':
      return (metin: l10n.phoneCodeWrong, kaydet: false);
    case 'invalid-phone-number':
      return (metin: l10n.phoneInvalid, kaydet: false);
    case 'too-many-requests':
    case 'quota-exceeded':
      return (metin: l10n.phoneTooManyTries, kaydet: false);
    // Aşağıdaki üçü KURULUM sorunlarıdır ve eskiden jenerik "bir şeyler
    // ters gitti"ye düşüyordu — kullanıcı "kod gelmiyor" diyor, neden
    // hiç görünmüyordu. Artık ayrışıyor: sağlayıcı kapalı / uygulama
    // doğrulaması (SHA-256, Play Integrity) eksik.
    case 'operation-not-allowed':
      return (metin: l10n.phoneSmsDisabled, kaydet: false);
    case 'app-not-authorized':
    case 'missing-client-identifier':
      return (metin: l10n.phoneAppNotVerified, kaydet: false);
    default:
      if (gonderim && ret39) {
        return (metin: l10n.phoneSendRefused, kaydet: false);
      }
      // iOS'ta metin görünmediği için gönderim aşamasındaki torba kod da
      // aynı cümleyi alır — ama iz düşülür: sebep istemciden okunamıyor,
      // Crashlytics zamanı sunucu kaydıyla eşleştirmeye yarar.
      if (gonderim &&
          e.code == 'internal-error' &&
          (platform ?? defaultTargetPlatform) == TargetPlatform.iOS) {
        return (metin: l10n.phoneSendRefused, kaydet: true);
      }
      return (metin: l10n.genericError, kaydet: true);
  }
}

class PhoneVerifyScreen extends ConsumerStatefulWidget {
  const PhoneVerifyScreen({super.key});

  @override
  ConsumerState<PhoneVerifyScreen> createState() => _PhoneVerifyScreenState();
}

class _PhoneVerifyScreenState extends ConsumerState<PhoneVerifyScreen> {
  /// Alanın tam durumu — ülke DE lazım: SMS bölge kapısı ve ülkeye göre
  /// uzunluk kontrolü yalnız E.164 dizesiyle yapılamaz.
  PhoneEntry _giris = const PhoneEntry.bos();
  final _kod = TextEditingController();
  String? _verificationId;

  /// Firebase'in verdiği yeniden gönderme jetonu. Bu jetonla yapılan
  /// çağrı YENİ bir doğrulama değil, aynı doğrulamanın TEKRARIDIR.
  /// Eskiden atılıyordu ve kullanıcının tek çaresi "numarayı değiştir"
  /// ile sıfırdan doğrulama başlatmaktı (2026-09-08 canlı bulgusu).
  /// Firebase'in numara başına gönderim sınırı var (belgesi: Auth
  /// limits); her yeni doğrulama ona yaklaştırır. Error code 39'un bu
  /// sınırla bağı ÖLÇÜLMEDİ — bkz. [telefonHatasi].
  int? _resendToken;

  bool _mesgul = false;
  String? _hata;

  /// Geri sayım: 0 ise "tekrar gönder" aktif.
  int _bekleme = 0;
  Timer? _sayac;

  /// Kod istendikten bu yana geçen saniye — yol gösterici metin bunun
  /// eşiğinde belirir.
  int _gecen = 0;

  static const _resendSaniye = 60;
  static const _ipucuSaniye = 45;

  /// Uygulamanın SMS gönderdiği bölgeler. Bu yorum eskiden konsolun
  /// `allowlistOnly: ["TR"]` olduğunu söylüyordu; ölçülen konsol ayarı
  /// (2026-11-13, Identity Toolkit `smsRegionConfig`) `allowByDefault`,
  /// yalnız `IL` kapalı. Yani bugün DAR olan bu küme, konsol değil. Küme
  /// konsoldan geniş olursa kullanıcı reddedilecek gönderim için boşuna
  /// bekler; genişletmek (SMS maliyeti) sahip kararı.
  static const _smsBolgeleri = {'TR'};

  @override
  void dispose() {
    _sayac?.cancel();
    _kod.dispose();
    super.dispose();
  }

  void _sayaciBaslat() {
    _sayac?.cancel();
    setState(() {
      _bekleme = _resendSaniye;
      _gecen = 0;
    });
    _sayac = Timer.periodic(const Duration(seconds: 1), (t) {
      if (!mounted) {
        t.cancel();
        return;
      }
      setState(() {
        _gecen++;
        if (_bekleme > 0) _bekleme--;
      });
      if (_bekleme == 0 && _gecen > _ipucuSaniye) t.cancel();
    });
  }

  Future<void> _kodGonder({bool tekrar = false}) async {
    final l10n = AppLocalizations.of(context);
    final giris = _giris;
    final ulke = giris.country;

    if (ulke == null || !giris.plausible) {
      setState(() => _hata = l10n.phoneInvalid);
      return;
    }
    // Bölge kapısı: gönderilemeyecek numaraya gönderim denemesi yapma.
    if (!_smsBolgeleri.contains(ulke.iso2)) {
      setState(() => _hata = l10n.phoneRegionUnsupported);
      return;
    }

    setState(() {
      _mesgul = true;
      _hata = null;
    });

    // try/catch ŞART: eskiden yoktu ve fırlatan her istisna (eklenti/kanal
    // hatası, Play Services yokluğu) _mesgul'u true bırakıp ekranı sonsuz
    // spinner'da donduruyordu — ne mesaj ne kayıt.
    try {
      await FirebaseAuth.instance.verifyPhoneNumber(
        phoneNumber: giris.e164,
        forceResendingToken: tekrar ? _resendToken : null,
        // Android otomatik doğrulaması: SMS beklemeden kimlik gelebilir.
        verificationCompleted: (credential) {
          _iz('auto');
          _bagla(credential);
        },
        verificationFailed: (e) {
          _iz('failed', kod: e.code);
          if (!mounted) return;
          setState(() {
            _mesgul = false;
            _hata = _firebaseHatasi(e, l10n, gonderim: true);
          });
        },
        codeSent: (verificationId, resendToken) {
          _iz('sent');
          if (!mounted) return;
          setState(() {
            _mesgul = false;
            _verificationId = verificationId;
            _resendToken = resendToken;
          });
          _sayaciBaslat();
        },
        codeAutoRetrievalTimeout: (verificationId) {
          _verificationId ??= verificationId;
        },
      );
    } on FirebaseAuthException catch (e) {
      _iz('failed', kod: e.code);
      if (!mounted) return;
      setState(() {
        _mesgul = false;
        _hata = _firebaseHatasi(e, l10n, gonderim: true);
      });
    } catch (e) {
      _iz('failed', kod: 'throw');
      if (!kDebugMode) {
        FirebaseCrashlytics.instance.recordError(
            'phone-verify send: $e', StackTrace.current,
            fatal: false);
      }
      if (!mounted) return;
      setState(() {
        _mesgul = false;
        _hata = l10n.genericError;
      });
    }
  }

  /// Ateşle-unut teşhis kaydı. Tam numara GİTMEZ — yalnız maskeli biçim
  /// ("+90532***4567") ve ülke. Bugüne kadar başarı yolunda hiçbir iz
  /// yoktu; "operatör mü düşürdü, numara mı yanlıştı" sorusu bu yüzden
  /// cevaplanamıyordu.
  void _iz(String asama, {String? kod}) {
    final ulke = _giris.country;
    if (ulke == null) return;
    unawaited(() async {
      try {
        await ref.read(apiProvider).post(
          '/api/v1/account/phone/attempt',
          data: {
            'stage': asama,
            'iso2': ulke.iso2,
            'masked': _giris.masked,
            'code': ?kod,
          },
        );
      } catch (_) {
        // Teşhis kaydı doğrulama akışını ASLA düşüremez.
      }
    }());
  }

  Future<void> _kodOnayla() async {
    final id = _verificationId;
    if (id == null) return;
    await _bagla(PhoneAuthProvider.credential(
      verificationId: id,
      smsCode: _kod.text.trim(),
    ));
  }

  Future<void> _bagla(PhoneAuthCredential credential) async {
    final l10n = AppLocalizations.of(context);
    final gezgin = Navigator.of(context);
    final mesajci = ScaffoldMessenger.of(context);
    final user = FirebaseAuth.instance.currentUser;
    if (user == null) {
      // Eskiden burada sessizce return ediliyordu ve _mesgul true kalıyordu:
      // otomatik doğrulama yolunda ekran sonsuz spinner'da donuyordu.
      if (!mounted) return;
      setState(() {
        _mesgul = false;
        _hata = l10n.genericError;
      });
      return;
    }

    setState(() {
      _mesgul = true;
      _hata = null;
    });
    try {
      if (user.phoneNumber == null) {
        await user.linkWithCredential(credential);
      } else {
        // Numara değişikliği: bağlama değil güncelleme.
        await user.updatePhoneNumber(credential);
      }

      // Claim ancak TAZE token'da görünür; tazelenmeden sync 400 döner.
      await user.getIdToken(true);
      await ref.read(apiProvider).post('/api/v1/account/phone/sync');
      _iz('verified');

      if (!mounted) return;
      _sayac?.cancel();
      mesajci.showSnackBar(SnackBar(content: Text(l10n.phoneLinkedDone)));
      gezgin.pop();
    } on FirebaseAuthException catch (e) {
      if (!mounted) return;
      setState(() {
        _mesgul = false;
        _hata = _firebaseHatasi(e, l10n, gonderim: false);
      });
    } catch (e) {
      // Sunucu 409'u (numara başka hesapta) dahil: detail kullanıcının
      // dilinde geliyor.
      if (!mounted) return;
      setState(() {
        _mesgul = false;
        _hata = friendlyError(e, l10n);
      });
    }
  }

  String _firebaseHatasi(FirebaseAuthException e, AppLocalizations l10n,
      {required bool gonderim}) {
    final sonuc = telefonHatasi(e, l10n, gonderim: gonderim);
    // Nedeni bilmiyorsak en azından BİZ öğrenelim: kod+mesaj Crashlytics'e
    // gider. iOS'un `internal-error`ı bu kapıdan geçene kadar HİÇBİR yere
    // gitmiyordu; `_iz` yalnız kodu taşıyor, mesajı değil.
    if (sonuc.kaydet && !kDebugMode) {
      FirebaseCrashlytics.instance.recordError(
          'phone-verify: ${e.code}: ${e.message}', StackTrace.current,
          fatal: false);
    }
    return sonuc.metin;
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final kodAsamasi = _verificationId != null;

    return CosmicScaffold(
      appBar: AppBar(title: Text(l10n.phoneVerifyTitle)),
      body: SafeArea(
        child: ListView(
          // U48: iOS sayı tuş takımında kapatma tuşu yok (bkz. alan).
          keyboardDismissBehavior: sayiKlavyesiKaydirmaDavranisi,
          padding: const EdgeInsets.fromLTRB(RythoSpace.xl, RythoSpace.md,
              RythoSpace.xl, RythoSpace.xxl),
          children: [
            Text(l10n.phoneVerifyBody, style: RythoType.bodyDim),
            const SizedBox(height: RythoSpace.xl),
            if (!kodAsamasi) ...[
              PhoneNumberField(
                onChanged: (giris) => setState(() {
                  _giris = giris;
                  _hata = null;
                }),
              ),
              // Gönderim ÖNCESİ derlenmiş numarayı göster: yanlış derlenmiş
              // ya da yanlış yazılmış numaraya karşı en ucuz savunma bu.
              // Firebase yanlış numarayı da kabul edip faturalandırıyor,
              // kullanıcının gördüğü tek şey "kod gelmiyor" oluyor.
              if (_giris.plausible) ...[
                const SizedBox(height: RythoSpace.md),
                Text(l10n.phoneWillSendTo(_giris.e164),
                    style: RythoType.caption),
              ],
            ] else ...[
              Text(l10n.phoneCodeSentTo(_giris.e164), style: RythoType.body),
              const SizedBox(height: RythoSpace.md),
              TextField(
                controller: _kod,
                style: RythoType.body,
                keyboardType: TextInputType.number,
                autofillHints: const [AutofillHints.oneTimeCode],
                onTapOutside: sayiKlavyesiDisDokunus,
                decoration: InputDecoration(labelText: l10n.phoneCodeLabel),
                onChanged: (_) => setState(() => _hata = null),
              ),
              const SizedBox(height: RythoSpace.sm),
              // İki kurtarma düğmesi esnemeyen bir `Row`daydı: "Kodu
              // tekrar gönder (42)" + "Numarayı değiştir" dar ekranda tek
              // satıra sığmıyor, ikincisi ekran dışına taşıyordu. `Wrap`
              // sığdığında aynı görünür, sığmadığında alt satıra iner.
              // `SizedBox`: Wrap gevşek kısıtta büzülür, `spaceBetween`
              // yayacak boşluk bulamaz.
              SizedBox(
                width: double.infinity,
                child: Wrap(
                  alignment: WrapAlignment.spaceBetween,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                  // TEKRAR GÖNDER: forceResendingToken ile, yani AYNI
                  // doğrulamanın tekrarı. "Numarayı değiştir" yolu sıfırdan
                  // yeni doğrulama başlatır ve Firebase'in kötüye kullanım
                  // korumasını tetikler — kurtarma yolu bu olmalı, o değil.
                  TextButton(
                    onPressed: (_mesgul || _bekleme > 0)
                        ? null
                        : () => _kodGonder(tekrar: true),
                    child: Text(
                      _bekleme > 0
                          ? l10n.phoneResendIn(_bekleme)
                          : l10n.phoneResend,
                      style: RythoType.caption,
                    ),
                  ),
                  TextButton(
                    onPressed: _mesgul
                        ? null
                        : () {
                            _sayac?.cancel();
                            setState(() {
                              _verificationId = null;
                              _bekleme = 0;
                              _gecen = 0;
                              _kod.clear();
                            });
                          },
                    child: Text(l10n.phoneChangeNumber,
                        style: RythoType.caption),
                  ),
                ],
              ),
              ),
              // Kod gelmediğinde kullanıcı ne yapacağını bilsin. Bugünkü
              // canlı olayda kullanıcı 8 dakika bekleyip kaydı bıraktı;
              // ekranda ne tekrar gönderme ne yönlendirme vardı.
              if (_gecen >= _ipucuSaniye) ...[
                const SizedBox(height: RythoSpace.md),
                Text(l10n.phoneNoCodeHelp, style: RythoType.caption),
              ],
            ],
            if (_hata != null) ...[
              const SizedBox(height: RythoSpace.md),
              Text(_hata!,
                  style: RythoText.body(13, color: RythoColors.madder)),
            ],
            const SizedBox(height: RythoSpace.xxl),
            GoldButton(
              text: kodAsamasi ? l10n.phoneConfirmCode : l10n.phoneSendCode,
              busy: _mesgul,
              onPressed: _mesgul
                  ? null
                  : (kodAsamasi ? _kodOnayla : _kodGonder),
            ),
          ],
        ),
      ),
    );
  }
}
