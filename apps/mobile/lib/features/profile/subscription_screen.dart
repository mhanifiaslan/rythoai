/// Abonelik ve Jetonlar ekranı (A1).
///
/// ## Neden var
///
/// Backend plan/yenileme/deneme ve tam cüzdan durumunu baştan beri
/// döndürüyordu (`/billing/status` + `/billing/wallet`) ama hiçbir ekran
/// göstermiyordu: kullanıcı "Rytho+ üyeliğim var mı, ne zaman yenilenir,
/// kaç jetonum kaldı" sorularını uygulama içinden cevaplayamıyordu.
/// TokenStoreScreen'e kalıcı bir menü girişi bile yoktu (yalnız 402
/// interceptor'ı ve sohbet çipi açıyordu). Bu ekran ikisini tek çatıda
/// toplar; profil satırından açılır.
///
/// ## Üç hâl (D7)
/// Durum `?? SubscriptionStatus.none` ile okunuyordu: yüklenirken ve okuma
/// DÜŞTÜĞÜNDE aboneye "Ücretsiz" diyordu — plan kartı, "Rytho+'a geç"
/// düğmesi, hepsi. Şimdi yükleniyor → iskelet, okunamadı → `ErrorCard`
/// (tazeleme elle; sağlayıcı auto-dispose değil, ekranı kapatıp açmak
/// bayat sonucu kurtarmaz), okundu → kart.
///
/// "Satın alımları geri yükle" ÜÇ HÂLDE de görünür (2026-12-13). Eski hâlde
/// yalnız kartın içindeydi; durum okunamayınca ekran yalnız hata kartı
/// çiziyordu. Oysa geri yüklemeye en çok ihtiyaç duyan, aboneliği okunamayan
/// kullanıcı: cihaz değiştiren abone tam o anda buraya gelir.
///
/// ## Kim kim (2026-12-13)
/// Abone/deneme/ücretsiz ayrımı TEK sınıflandırıcıdan ([durumunKitlesi]).
/// Eski hâl `active && ürün kimliği boş` ile "deneme" diyordu: FORCE_PLUS
/// hesabı (ürünsüz, denemesiz) "Deneme sürümü" görüyordu, denemede satın
/// alıp iade eden (ürün kimliği kalmış, deneme sürüyor) "Aylık" görüyordu.
library;

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:purchases_flutter/purchases_flutter.dart' show Store;
import 'package:url_launcher/url_launcher.dart';

import '../../core/plus_teklif.dart' show satinAlmaBasarili;
import '../../core/purchase_errors.dart' show purchaseErrorText;
import '../../core/subscription.dart';
import '../../core/wallet.dart';
import '../../l10n/app_localizations.dart';
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/atlas_widgets.dart';
import '../../widgets/common.dart';
import '../../widgets/cosmic_scaffold.dart';
import '../../widgets/glass.dart';
import '../paywall/paywall_acilis.dart';
import '../paywall/token_store_screen.dart';

/// Mağazanın abonelik yönetimi sayfası. `sku` boşsa genel abonelikler
/// sayfası açılır — kullanıcıyı hiçbir durumda çıkmaz sokakta bırakmayız.
///
/// iOS'ta Apple'ın sabit adresi kullanılır: ürün kimliği ALMAZ ve App Store
/// kaydı olmadan da çalışır. Platform ayrımı olmadan bu fonksiyon iOS'ta
/// Play sayfasını açıyordu — abonelik iptali oradan İMKÂNSIZ ve bu, mağaza
/// kuralı ihlali sayılır (kullanıcı aboneliğini yönetebilmeli).
Uri storeSubscriptionUri(String? productId) {
  if (defaultTargetPlatform == TargetPlatform.iOS) {
    return Uri.parse(_kAppleAbonelikleri);
  }
  return _playAbonelikAdresi(productId);
}

const String _kAppleAbonelikleri =
    'https://apps.apple.com/account/subscriptions';

Uri _playAbonelikAdresi(String? productId) {
  const paket = 'ai.rytho';
  // Play webhook'u ürün kimliğini "urun:base_plan" biçiminde gönderebilir
  // (rytho_plus_monthly:monthly). Play'in sku parametresi base-plan eki
  // tanımaz — ':' öncesi kırpılır, yoksa "Yönet" sayfası açılmaz (M1).
  final sku = (productId ?? '').split(':').first;
  return Uri.parse(sku.isEmpty
      ? 'https://play.google.com/store/account/subscriptions'
      : 'https://play.google.com/store/account/subscriptions'
          '?sku=$sku&package=$paket');
}

/// "Aboneliği yönet"in açacağı sayfa: aboneliğin ALINDIĞI mağaza (U47).
///
/// Hesap iki platformda ortak; Android'de abone olup iPhone'da giren
/// kullanıcı orada da Rytho+. Yalnız çalışan platforma bakan eski yol ona
/// aboneliğin OLMADIĞI mağazanın sayfasını açıyordu ve iptal yolu
/// bulunamıyordu (tersi Android'de). [kaynak] RevenueCat yetkisinin
/// `store` alanı (bkz. `abonelikKaynakMagazasi`); bilinmiyorsa, ya da
/// yetki bir mağaza aboneliği değilse (promosyon, test mağazası…), çalışan
/// platformun mağazası açılır — eski davranış.
///
/// Karşı platformun sayfası tarayıcıda açılır ve ikisinin de web yüzü var
/// (2026-09-27, HTTP düzeyinde ölçüldü): Play adresi Google girişine, ardından
/// aynı abonelik sayfasına yönleniyor; Apple adresi Android tarayıcı
/// kimliğiyle `account.apple.com/account/manage/section/subscriptions`a
/// yönleniyor. Girişten sonraki sayfa cihazda denenmedi.
Uri aboneligiYonetAdresi(Store? kaynak, String? productId) {
  switch (kaynak) {
    case Store.appStore:
    case Store.macAppStore:
      return Uri.parse(_kAppleAbonelikleri);
    case Store.playStore:
      return _playAbonelikAdresi(productId);
    default:
      return storeSubscriptionUri(productId);
  }
}

/// Bilinen ürün kimliğini insan diline çevirir; bilinmeyene ham kimlik.
///
/// Kimlik listesi RevenueCat panelindeki ürünlerle elle senkron —
/// `kTokenPackIds` (wallet.dart) ile aynı disiplin.
String planDisplayName(AppLocalizations l10n, String? productId) {
  if (productId == null || productId.isEmpty) return kPlusAdi;
  final id = productId.toLowerCase();
  if (id.contains('month')) return l10n.subPlanMonthly;
  if (id.contains('year') || id.contains('annual')) return l10n.subPlanYearly;
  return productId;
}

/// Abonelik yönetim sayfasını açan fonksiyon — `url_launcher.launchUrl`
/// imzası (`ForceUpdateScreen.launcher` ile aynı desen).
typedef AbonelikSayfasiAcici = Future<bool> Function(Uri adres,
    {LaunchMode mode});

Future<bool> _varsayilanAcici(Uri adres,
        {LaunchMode mode = LaunchMode.platformDefault}) =>
    launchUrl(adres, mode: mode);

class SubscriptionScreen extends ConsumerStatefulWidget {
  const SubscriptionScreen({super.key, this.adresAcici});

  /// Test dikişi; üretimde `url_launcher.launchUrl`. U47'nin asıl iddiası —
  /// "Aboneliği yönet" aboneliğin ALINDIĞI mağazayı açar — ancak açılan
  /// adres görülebilirse ölçülür; dikişsiz hâlde `_manage` eski
  /// `storeSubscriptionUri`'ye geri dönse hiçbir test fark etmezdi.
  final AbonelikSayfasiAcici? adresAcici;

  @override
  ConsumerState<SubscriptionScreen> createState() =>
      _SubscriptionScreenState();
}

class _SubscriptionScreenState extends ConsumerState<SubscriptionScreen> {
  bool _restoreBusy = false;

  Future<void> _restore() async {
    final l10n = AppLocalizations.of(context);
    final mesajci = ScaffoldMessenger.of(context);
    setState(() => _restoreBusy = true);
    try {
      final ok = await ref.read(geriYukleyiciProvider)(ref);
      // Teklif kilidi 3 burada da: bu ekrana okunamamış (bilinmiyor) durumla
      // da gelinir ve geri yüklemeden sonra sunucu yetkiyi geç yazarsa kitle
      // bir süre "abone değil" okunur — damga ve süreç bayrağı olmasa
      // ödemiş kullanıcının başlığında hap, profilinde "Rytho+'a geç",
      // sonraki oturumda davet çıkardı. Damga ekran söküldüyse de basılır.
      if (ok) satinAlmaBasarili(ref, takili: mounted);
      if (!mounted) return;
      mesajci.showSnackBar(SnackBar(
          content: Text(
              ok ? l10n.subRestoreDone : l10n.noActiveSubscription)));
    } catch (e) {
      // Tek kapı (D7): eski hâl `friendlyError` idi ve PlatformException'ı
      // tanımadığı için mağazanın ağ hatasında "beklenmeyen sorun" diyordu.
      if (mounted) {
        mesajci.showSnackBar(SnackBar(
            content: Text(purchaseErrorText(e, l10n, abonelik: true))));
      }
    } finally {
      if (mounted) setState(() => _restoreBusy = false);
    }
  }

  /// Kaynak mağaza sorulurken ikinci dokunuş ikinci bir sekme açmasın.
  bool _yonetimAciliyor = false;

  Future<void> _manage(String? productId) async {
    if (_yonetimAciliyor) return;
    _yonetimAciliyor = true;
    // Dış uygulamaya/tarayıcıya çıkar: mağaza aboneliği uygulama içinden
    // yönetilemez, iptal/duraklatma mağazanın işi. Açılan adres aboneliğin
    // ALINDIĞI mağazanın sayfası (U47) — iPhone'da Play'i açmak çıkmazdı.
    //
    // Sonuç OKUNUR (D7): açıcı açamayınca `false` döner ya da fırlatır;
    // eski hâl ikisini de yutuyordu ve düğme "basınca hiçbir şey olmuyor"
    // hissi veriyordu. Kullanıcıya yol söylenir: mağaza uygulamasının kendi
    // abonelikler sayfası.
    final l10n = AppLocalizations.of(context);
    final mesajci = ScaffoldMessenger.of(context);
    var acildi = false;
    try {
      final kaynak =
          await abonelikKaynakMagazasi(ref.read(musteriBilgisiGetiriciProvider));
      acildi = await (widget.adresAcici ?? _varsayilanAcici)(
          aboneligiYonetAdresi(kaynak, productId),
          mode: LaunchMode.externalApplication);
    } catch (_) {
      acildi = false;
    } finally {
      _yonetimAciliyor = false;
    }
    if (!acildi && mounted) {
      mesajci.showSnackBar(SnackBar(content: Text(l10n.subManageOpenFailed)));
    }
  }

  void _plusaGec() => acPaywall(context, kaynak: PaywallKaynak.abonelikEkrani);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final durum = ref.watch(subscriptionProvider);

    return CosmicScaffold(
      appBar: AppBar(title: Text(l10n.subscriptionScreenTitle)),
      body: SafeArea(
        child: switch (durum) {
          // ÜÇ HÂL: iskelet / tazeleme yolu / kart. `isLoading` ÖNCE: tazeleme
          // turunda eski değer taşınırken de "biliniyor" sayılmaz. Geri
          // yükleme üçünde de var (dosya başlığı).
          AsyncValue(isLoading: true) => Column(children: [
              const Expanded(child: SkeletonList()),
              _geriYukle(l10n),
              const SizedBox(height: RythoSpace.md),
            ]),
          AsyncValue(:final value?) when value.okunabildi =>
            _govde(context, l10n, value),
          _ => Center(
              child: SingleChildScrollView(
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  ErrorCard(
                    message: l10n.errorGeneric,
                    onRetry: () => ref.invalidate(subscriptionProvider),
                  ),
                  _geriYukle(l10n),
                ]),
              ),
            ),
        },
      ),
    );
  }

  /// "Satın alımları geri yükle" — üç hâlin hepsinde TEK kopya.
  ///
  /// Mağaza kuralı (App Store 3.1.1): geri yükleme yolu her zaman var
  /// olmalı. Cihaz değiştiren abone ilk açılışta "ücretsiz" ya da
  /// "okunamadı" görünümüne düşebilir; düğme o hâllerde saklanırsa
  /// aboneliğini geri almanın yolu kalmaz.
  Widget _geriYukle(AppLocalizations l10n) => Center(
        child: TextButton(
          onPressed: _restoreBusy ? null : _restore,
          child: Text(l10n.restorePurchases,
              style: RythoText.body(12.5, color: RythoColors.parchmentDim)),
        ),
      );

  Widget _govde(
      BuildContext context, AppLocalizations l10n, SubscriptionStatus abonelik) {
    // `.value ?? unknown` (D7): yüklenirken "0" DEĞİL "—". Eski `?? none`
    // bakiye kartında sıfır gösteriyordu — sıfır "bitti" demek.
    final cuzdan = ref.watch(walletProvider).value ?? WalletStatus.unknown;
    // KT3: denemedeki kullanıcı satın alma akışına ulaşabilmeli (aksi halde
    // ilk 3 gün paywall hiçbir yerden açılamıyordu) ve "Aboneliği yönet"
    // gibi mağazada karşılığı olmayan düğmeler görmemeli. Kim deneme,
    // kim abone: TEK sınıflandırıcı (dosya başlığı, "Kim kim").
    final kitle = durumunKitlesi(abonelik);
    final abone = kitle == PlusTeklifKitlesi.abone;
    final denemede = kitle == PlusTeklifKitlesi.deneme;
    final plusAcik = abone || denemede;
    final dil = Localizations.localeOf(context).toLanguageTag();
    String tarih(DateTime t) => DateFormat('d MMMM yyyy', dil).format(t);

    return ListView(
      padding: const EdgeInsets.fromLTRB(
          RythoSpace.lg, RythoSpace.md, RythoSpace.lg, RythoSpace.xxl),
      children: [
        // ---------- PLAN KARTI ----------
        GlassPanel(
          glow: plusAcik,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(l10n.subPlanLabel, style: RythoType.label),
              const SizedBox(height: RythoSpace.xs),
              Row(children: [
                Text(plusAcik ? '✦' : '✧',
                    style: RythoText.glyph(22, color: RythoColors.goldBright)),
                const SizedBox(width: RythoSpace.sm),
                Expanded(
                  // Denemede ürün adı DEĞİL marka: denemede satın alıp iade
                  // edenin kaydında ürün kimliği kalıyor ve "Aylık" yazmak
                  // ödenmemiş bir planı ödenmiş gibi adlandırırdı.
                  child: Text(
                      abone
                          ? planDisplayName(l10n, abonelik.productId)
                          : denemede
                              ? kPlusAdi
                              : l10n.subPlanFree,
                      style: RythoText.display(22)),
                ),
              ]),
              const SizedBox(height: RythoSpace.sm),
              if (denemede) ...[
                // Sunucu denemesi: dürüst durum satırı + satın alma
                // yolu AÇIK (deneme, satışın önsözü — duvarı değil).
                LabelValueRow(
                    label: l10n.subStatusLabel,
                    value: l10n.subStatusTrial),
                const SizedBox(height: RythoSpace.xs),
                // Kalan 1 = "son 24 saat", "son gün" DEĞİL: sunucu kalan
                // süreyi yukarı yuvarlıyor ve deneme ertesi sabah bitebilir.
                Text(
                    (abonelik.trialDaysLeft ?? 0) <= 1
                        ? l10n.trialBannerLastDay
                        : l10n.trialBannerDays(
                            abonelik.trialDaysLeft ?? 0),
                    style: RythoType.bodyDim),
                const SizedBox(height: RythoSpace.md),
                GoldButton(text: l10n.subGoPlus, onPressed: _plusaGec),
              ] else if (abone) ...[
                if (abonelik.isTrial == true)
                  LabelValueRow(
                      label: l10n.subStatusLabel,
                      value: l10n.subStatusTrial),
                // Yenilenme/bitiş TEK satırda ve dürüst dille:
                // otomatik yenileme kapalıysa "yenilenir" DENMEZ.
                if (abonelik.expiresAt != null)
                  LabelValueRow(
                    label: abonelik.willRenew == false
                        ? l10n.subEndsLabel
                        : l10n.subRenewsLabel,
                    value: tarih(abonelik.expiresAt!),
                  ),
                const SizedBox(height: RythoSpace.md),
                // Abonede "Yönet" İKİNCİL (`filled: false`): ekranın tek
                // dolu düğmesi aşağıdaki "Kredi paketi al" — kullanıcının
                // bu ekranda yapacağı asıl iş bakiyeyi doldurmak, iptal
                // etmek değil.
                GoldButton(
                    text: l10n.subManage,
                    filled: false,
                    onPressed: () => _manage(abonelik.productId)),
              ] else ...[
                Text(l10n.subPlanFreeBody, style: RythoType.bodyDim),
                const SizedBox(height: RythoSpace.md),
                GoldButton(text: l10n.subGoPlus, onPressed: _plusaGec),
              ],
              // Geri yükleme her hâlde görünür ([_geriYukle] gerekçesi).
              const SizedBox(height: RythoSpace.xs),
              _geriYukle(l10n),
            ],
          ),
        ),

        const SizedBox(height: RythoSpace.md),

        // ---------- JETON KARTI ----------
        // Bakiye bloğu TokenStoreScreen'dekiyle aynı dil: iki kova
        // ayrı gösterilir — hangisinin devredip hangisinin dönem
        // sonunda tazeleneceğini kullanıcı bilmeli.
        GlassPanel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(l10n.tokenBalanceLabel, style: RythoType.label),
              const SizedBox(height: RythoSpace.sm),
              // 34 punto bakiye + birim adı esnemiyordu: büyük yazı
              // ölçeğinde dört haneli bakiye birimi ekran dışına
              // itiyordu. İkisi de `Flexible` — sayı kırpılmaz.
              Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                Flexible(
                  // Okunamadıysa "—" (WalletStatus.bilinmiyor); dökümün
                  // her satırı aynı işlevden geçer (`bakiyeYazisi`).
                  child: Text(cuzdan.bakiyeYazisi(cuzdan.total),
                      style: RythoText.display(34)),
                ),
                const SizedBox(width: RythoSpace.sm),
                Flexible(
                  child: Padding(
                    padding: const EdgeInsets.only(bottom: 5),
                    child: Text(l10n.tokenUnit, style: RythoType.bodyDim),
                  ),
                ),
              ]),
              const SizedBox(height: RythoSpace.sm),
              // KT3: "0 / tavan" satırı yalnız abonede anlamlı; denemede/
              // ücretsizde yanıltıcı bir eksiklik gibi görünüyordu (aylık
              // hak abonelikle gelir).
              //
              // Tavan SAYISI buraya yazılmaz: `cuzdan.monthlyAllowance`
              // sunucudan gelir ve 300'den 100'e indi. Yoruma gömülen
              // sayı bir sonraki değişiklikte sessizce yanlış olur —
              // bu yorum tam o yüzden bir tur boyunca "0/300" diyordu.
              if (abone) ...[
                LabelValueRow(
                    label: l10n.subMonthlyAllowanceRow,
                    value: '${cuzdan.bakiyeYazisi(cuzdan.allowance)} / '
                        '${cuzdan.bakiyeYazisi(cuzdan.monthlyAllowance)}'),
                if (cuzdan.allowanceResetsAt != null)
                  LabelValueRow(
                      label: l10n.subAllowanceResetsRow,
                      value: tarih(cuzdan.allowanceResetsAt!)),
              ],
              LabelValueRow(
                  label: l10n.tokenPurchasedRow,
                  value: cuzdan.bakiyeYazisi(cuzdan.purchased)),
              const SizedBox(height: RythoSpace.xs),
              Text(l10n.tokenRolloverNote, style: RythoType.caption),
              // "Kredi paketi al" YALNIZ aboneye (K2): paketler aboneye
              // satılıyor (`token_store_screen.dart` gerekçesi); abone
              // olmayana düğme göstermek onu "paketler aboneye özel"
              // panelinden geri döndürmek olurdu. Denemede İKİNCİL
              // ağırlık: o kartın dolu düğmesi "Rytho+'a geç".
              if (plusAcik) ...[
                const SizedBox(height: RythoSpace.md),
                GoldButton(
                  text: l10n.subBuyTokens,
                  filled: abone,
                  onPressed: () => Navigator.of(context).push(
                      MaterialPageRoute(
                          builder: (_) => const TokenStoreScreen())),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}
