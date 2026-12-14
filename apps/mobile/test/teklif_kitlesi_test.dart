// Teklif kitlesi bekçileri: Rytho+ teklifini KİM görür — tek sınıflandırıcı.
//
// Satış yüzeylerinin en ağır hatası aboneye teklif göstermek; ikincisi
// denemedekine hiç göstermemek. İkisi de aynı yanlış sorudan doğuyor:
// `active`e bakmak. Sunucu denemesinde `active` true (kapılar gerçekten
// açık), yani `active`e bakan teklif denemedekini abone sanır; ürün
// kimliğine bakan teklif ise denemede alıp iade edeni abone sanır.
// Bu dosya beş hâli SUNUCUNUN GERÇEK CEVAP ŞEKİLLERİYLE çiviler
// (`api/billing.py` `status`, `core/entitlements.py` `get_subscription`).
//
// Sağlayıcı koşturulmaz: sahte bir Firebase `User`ı isterdi
// (`plus_kapisi_test` ile aynı gerekçe); karar saf işlevde.
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/subscription.dart';

const _oturumVar = AsyncData<Object?>('uid');

/// Sunucu gövdesinden durum — alan adları uçla birebir.
SubscriptionStatus _sunucu(Map<String, dynamic> govde) =>
    SubscriptionStatus.fromJson(govde);

PlusTeklifKitlesi _kitle(SubscriptionStatus durum,
        {AsyncValue<Object?> oturum = _oturumVar}) =>
    plusTeklifKitlesi(oturum: oturum, abonelik: AsyncData(durum));

/// "Yeniden kuruluyor ama ÖNCEKİ değeri taşıyor" ya da "hata ama önceki
/// değeri taşıyor" hâllerini GERÇEKTEN üretir.
///
/// `AsyncValue.copyWithPrevious` paket-içi; hâl gerçek bir kapsamda
/// doğuruluyor (`plus_kapisi_test` deseni). Üretilen hâlin şekli çağıranda
/// ayrıca doğrulanıyor — kurulum tutmazsa test sessizce geçmesin.
Future<AsyncValue<SubscriptionStatus>> _oncekiniTasiyan(
    SubscriptionStatus onceki,
    {required bool hata}) async {
  var cagri = 0;
  final kaynak = FutureProvider<SubscriptionStatus>((ref) async {
    if (cagri++ > 0 && hata) throw StateError('ikinci okuma düştü');
    return onceki;
  });
  final kap = ProviderContainer(retry: (_, _) => null);
  addTearDown(kap.dispose);
  await kap.read(kaynak.future);
  kap.invalidate(kaynak);
  if (!hata) return kap.read(kaynak);
  await expectLater(kap.read(kaynak.future), throwsA(isA<StateError>()));
  return kap.read(kaynak);
}

void main() {
  group('BİLİNMİYOR — hiçbir teklif, hiçbir sayaç', () {
    test('oturum HENÜZ geri yüklenmedi: abonelik `none` olsa bile', () {
      // Asıl tuzak: soğuk açılışta oturum gelmeden abonelik sağlayıcısı
      // `none` ile BAŞARIYLA tamamlanıyor (okunabildi true, active false).
      // Yalnız aboneliğe bakan bir karar gerçek aboneye o anda ÜCRETSİZ
      // derdi ve başlık hapı onun ekranında bir an yanardı.
      expect(
          plusTeklifKitlesi(
              oturum: const AsyncLoading<Object?>(),
              abonelik: const AsyncData(SubscriptionStatus.none)),
          PlusTeklifKitlesi.bilinmiyor);
    });

    test('oturum YOK: muhatabı olmayan teklif olmaz', () {
      // Kilit kapısı ([PlusHali]) bunu "bilinen olumsuz" sayar; teklif için
      // ÜCRETSİZ dönmek çıkış anındaki karede sayaç yakabilirdi.
      expect(
          plusTeklifKitlesi(
              oturum: const AsyncData<Object?>(null),
              abonelik: const AsyncData(SubscriptionStatus.none)),
          PlusTeklifKitlesi.bilinmiyor);
    });

    test('abonelik yükleniyor', () {
      expect(
          plusTeklifKitlesi(
              oturum: _oturumVar,
              abonelik: const AsyncLoading<SubscriptionStatus>()),
          PlusTeklifKitlesi.bilinmiyor);
    });

    test('sunucuya ulaşılamadı (okunabildi=false)', () {
      expect(_kitle(SubscriptionStatus.bilinmiyor),
          PlusTeklifKitlesi.bilinmiyor);
    });

    test('satın alma sonrası tazeleme: önceki "ücretsiz" TAŞINSA bile',
        () async {
      // `_waitForServerEntitlement` aboneliği art arda geçersizleştiriyor;
      // Riverpod o arada önceki "abone değil"i taşımaya devam ediyor. O
      // değere bakılsaydı ödeme biteli saniyeler olan kişiye hap çizilirdi.
      final hal = await _oncekiniTasiyan(_sunucu({'active': false}),
          hata: false);
      expect(hal.isLoading, isTrue, reason: 'kurulum: tazeleme hâli');
      expect(hal.hasValue, isTrue, reason: 'kurulum: önceki değer taşınıyor');

      expect(plusTeklifKitlesi(oturum: _oturumVar, abonelik: hal),
          PlusTeklifKitlesi.bilinmiyor);
    });

    test('hata, önceki "ücretsiz"i taşısa bile', () async {
      final hal = await _oncekiniTasiyan(_sunucu({'active': false}),
          hata: true);
      expect(hal.hasError, isTrue, reason: 'kurulum: hata hâli');
      expect(hal.hasValue, isTrue,
          reason: 'kurulum: Riverpod 3 hatada önceki değeri taşıyor — '
              'taşımasaydı bu test hiçbir şey ölçmezdi');

      expect(plusTeklifKitlesi(oturum: _oturumVar, abonelik: hal),
          PlusTeklifKitlesi.bilinmiyor);
    });
  });

  group('ABONE — active ve deneme günü YOK', () {
    test('mağaza abonesi', () {
      expect(
          _kitle(_sunucu({
            'active': true,
            'product_id': 'rytho_plus_monthly',
            'will_renew': true,
          })),
          PlusTeklifKitlesi.abone);
    });

    test('iptal etti, süresi sürüyor (will_renew=false)', () {
      expect(
          _kitle(_sunucu({
            'active': true,
            'product_id': 'rytho_plus_monthly',
            'will_renew': false,
          })),
          PlusTeklifKitlesi.abone);
    });

    test('ödeme sorunu ek süresi: kayıt aktif, yenileme kapalı', () {
      // `BILLING_ISSUE` webhook'ta `_CANCELLATION_EVENTS` kümesinde: kayıt
      // `active: true`, `willRenew: false` yazılıyor.
      expect(
          _kitle(_sunucu({
            'active': true,
            'product_id': 'rytho_plus_monthly',
            'will_renew': false,
            'is_trial': false,
          })),
          PlusTeklifKitlesi.abone);
    });

    test('RYTHO_FORCE_PLUS: ürün kimliği YOK ama deneme günü de yok', () {
      // Eski "deneme = active && ürün kimliği boş" ölçütü (Abonelik
      // ekranı) bunu DENEME sayıyordu.
      expect(_kitle(_sunucu({'active': true})), PlusTeklifKitlesi.abone);
    });

    test('MAĞAZA denemesi (is_trial=true) aboneliktir', () {
      // Sunucu `is_trial`ı mağaza kaydının `period_type == TRIAL`ından da
      // dolduruyor; o kişi süre bitince ücretlendirilecek bir abone.
      // `trial_days_left` mağaza aboneliği aktifken hesaplanmıyor.
      expect(
          _kitle(_sunucu({
            'active': true,
            'product_id': 'rytho_plus_monthly',
            'is_trial': true,
          })),
          PlusTeklifKitlesi.abone);
    });
  });

  group('DENEME — active ve deneme günü dolu', () {
    test('sunucu denemesi (OT6), ürün kimliği yok', () {
      expect(
          _kitle(_sunucu({
            'active': true,
            'is_trial': true,
            'trial_days_left': 3,
          })),
          PlusTeklifKitlesi.deneme);
    });

    test('son 24 saat (trial_days_left=1)', () {
      expect(
          _kitle(_sunucu({
            'active': true,
            'is_trial': true,
            'trial_days_left': 1,
          })),
          PlusTeklifKitlesi.deneme);
    });

    test('iade köşesi: ürün kimliği KALDI, deneme sürüyor', () {
      // Denemede satın alıp iade eden hesap: kayıt ürün kimliğini taşıyor,
      // mağaza aboneliği aktif değil, sunucu deneme gününü yine dolduruyor.
      // Ürün kimliğiyle "abone" saymak ona teklifi hiç göstermezdi.
      expect(
          _kitle(_sunucu({
            'active': true,
            'product_id': 'rytho_plus_monthly',
            'is_trial': true,
            'trial_days_left': 2,
          })),
          PlusTeklifKitlesi.deneme);
    });
  });

  group('ESKİ ABONE ve ÜCRETSİZ — active değil', () {
    test('süresi geçmiş kayıt ürün kimliğini taşıyor → ESKİ ABONE', () {
      // `get_subscription` süresi geçen kayıtta `productId`i döndürüyor.
      expect(
          _kitle(_sunucu({
            'active': false,
            'product_id': 'rytho_plus_monthly',
          })),
          PlusTeklifKitlesi.eskiAbone);
    });

    test('ürün kimliği yok → ÜCRETSİZ', () {
      expect(_kitle(_sunucu({'active': false})), PlusTeklifKitlesi.ucretsiz);
    });

    test('boş ürün kimliği → ÜCRETSİZ (eski abone uydurulmaz)', () {
      expect(_kitle(_sunucu({'active': false, 'product_id': ''})),
          PlusTeklifKitlesi.ucretsiz);
    });
  });

  group('teklifGorur — küme tek yerde', () {
    test('yalnız deneme, eski abone ve ücretsiz', () {
      expect(
          {
            for (final k in PlusTeklifKitlesi.values)
              if (k.teklifGorur) k,
          },
          {
            PlusTeklifKitlesi.deneme,
            PlusTeklifKitlesi.eskiAbone,
            PlusTeklifKitlesi.ucretsiz,
          });
    });

    test('abone ve bilinmiyor HİÇBİR hâlde teklif görmez', () {
      expect(PlusTeklifKitlesi.abone.teklifGorur, isFalse);
      expect(PlusTeklifKitlesi.bilinmiyor.teklifGorur, isFalse);
    });
  });
}
