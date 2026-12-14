/// Rytho+ daveti (fiyatsız alt sayfa) ve Gökyüzü başlığındaki "✦ Rytho+"
/// hapı — teklifin iki yüzeyi.
///
/// ## Davette fiyat ve satın alma düğmesi NEDEN yok
/// Fiyat, şartlar ve "geri yükle" TEK evde, `PaywallScreen`de yaşar (mağaza
/// kuralı 3.1.2: abonelik satılan yerde süre, fiyat ve şart bağlantıları
/// birlikte görünmek zorunda). Davet o eve giden kapı: tek dolu düğme
/// "Planları gör" paywall'ı `PaywallKaynak.davet` ile açar. Fiyatı burada
/// da göstermek iki fiyat yüzeyi demekti — biri mağazanın canlı fiyatını,
/// öbürü bayat bir kopyayı söylerdi.
///
/// ## Kim görür
/// Yalnız `plusTeklifKitlesiProvider`ın teklif gördüğü kitle (deneme,
/// ücretsiz, eski abone). `active`e bakan bir teklif yüzeyi ya denemedekine
/// hiç görünmez ya da gerçek aboneye de görünür; tek sınıflandırıcı bunun
/// için var (`core/subscription.dart`).
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/birth_record.dart' show BirthRecord;
import '../../core/plus_teklif.dart' show DavetKipi, plusHapGorunurProvider;
import '../../core/providers.dart' show profileProvider;
import '../../core/subscription.dart'
    show PlusTeklifKitlesi, plusTeklifKitlesiProvider;
import '../../l10n/app_localizations.dart';
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/alt_sayfa.dart' show showRythoSheet;
import '../../widgets/atlas_widgets.dart' show GoldButton;
import '../../widgets/nebula_widgets.dart'
    show Pressable, localizedSignName, signDisplayName, signIndexOf;
import 'paywall_acilis.dart';

/// Davetin nasıl bittiği — `plus_invite_result{result}`.
enum DavetSonucu {
  /// "Planları gör" / "Rytho+'ı keşfet".
  planlar('cta'),

  /// "Şimdi değil" / "Keşfetmeye devam".
  simdiDegil('not_now'),

  /// Sürükleme, geri, dışarı dokunma.
  kapatildi('dismiss'),

  /// Sayfa açıkken kitle teklif dışına düştü (abone oldu ya da durum
  /// bilinmez oldu) ve sayfa KENDİNİ kapattı. Kullanıcının bir kararı
  /// değil; analitiğe sonuç diye yazılmaz.
  aboneOldu(null);

  const DavetSonucu(this.etiket);
  final String? etiket;
}

/// Daveti açar — TEK giriş kapısı (kaynak bekçisi: `PlusDavetSayfasi(`
/// yalnız burada kurulur).
///
/// "Planları gör"de önce sayfa kapanır, SONRA paywall açılır: paywall'dan
/// satın alıp dönen kullanıcının önünde yarım kalmış bir davet durmasın.
Future<DavetSonucu> acPlusDavet(BuildContext context,
    {required DavetKipi kip}) async {
  final sonuc = await showRythoSheet<DavetSonucu>(
        context,
        builder: (_) => PlusDavetSayfasi(kip: kip),
      ) ??
      DavetSonucu.kapatildi;
  if (sonuc == DavetSonucu.planlar && context.mounted) {
    await acPaywall(context, kaynak: PaywallKaynak.davet);
  }
  return sonuc;
}

/// Davet alt sayfasının gövdesi. Kabuk (`showRythoSheet`) zemin, tutamak,
/// kaydırma ve güvenli alanı verir; burada yeniden yazılmaz.
class PlusDavetSayfasi extends ConsumerStatefulWidget {
  const PlusDavetSayfasi({super.key, required this.kip});

  final DavetKipi kip;

  @override
  ConsumerState<PlusDavetSayfasi> createState() => _PlusDavetSayfasiState();
}

class _PlusDavetSayfasiState extends ConsumerState<PlusDavetSayfasi> {
  bool _kapandi = false;

  void _kapat(DavetSonucu sonuc) {
    if (_kapandi || !mounted) return;
    _kapandi = true;
    Navigator.of(context).pop(sonuc);
  }

  @override
  void initState() {
    super.initState();
    // Açılış anında da sorulur: dinleyici yalnız DEĞİŞİMİ duyar ve sayfa
    // teklif dışı bir kitleyle kurulduysa hiç tetiklenmezdi.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && !ref.read(plusTeklifKitlesiProvider).teklifGorur) {
        _kapat(DavetSonucu.aboneOldu);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    // Sayfa açıkken kitle teklif dışına düşerse (başka cihazda alındı ve
    // sunucu yakaladı, ya da durum yeniden okunuyor) sayfa kendini kapatır:
    // aboneye satış sayfası açık bırakılmaz, bilinmezken de hiçbir şey
    // çizilmez. Kapatma kare SONUNDA: dinleyici bir yeniden kurulumun
    // içinden çağrılabilir ve orada rota sökmek ağacı bozardı.
    ref.listen<PlusTeklifKitlesi>(plusTeklifKitlesiProvider, (_, yeni) {
      if (yeni.teklifGorur) return;
      WidgetsBinding.instance
          .addPostFrameCallback((_) => _kapat(DavetSonucu.aboneOldu));
    });

    final l10n = AppLocalizations.of(context);
    final profil = ref.watch(profileProvider).value ?? const {};
    final metin = _DavetMetni.kur(widget.kip, l10n, profil);

    return Padding(
      padding: const EdgeInsets.fromLTRB(
          RythoSpace.lg, RythoSpace.sm, RythoSpace.lg, RythoSpace.lg),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ExcludeSemantics(
            child: Text('✦',
                textAlign: TextAlign.center,
                style: RythoType.sectionTitle
                    .copyWith(color: RythoColors.gold)),
          ),
          const SizedBox(height: RythoSpace.sm),
          Semantics(
            header: true,
            child: Text(metin.baslik,
                textAlign: TextAlign.center, style: RythoType.sheetTitle),
          ),
          const SizedBox(height: RythoSpace.md),
          Text(metin.govde,
              textAlign: TextAlign.center, style: RythoType.body),
          if (metin.dayanak != null) ...[
            const SizedBox(height: RythoSpace.sm),
            Text(metin.dayanak!,
                textAlign: TextAlign.center, style: RythoType.dataSmall),
          ],
          const SizedBox(height: RythoSpace.lg),
          GoldButton(
            text: metin.birincil,
            onPressed: () => _kapat(DavetSonucu.planlar),
          ),
          const SizedBox(height: RythoSpace.xs),
          TextButton(
            onPressed: () => _kapat(DavetSonucu.simdiDegil),
            child: Text(metin.ikincil, style: RythoType.button),
          ),
        ],
      ),
    );
  }
}

/// Kipe göre davet metni. Sayı YOK — yalnız sunucunun deneme gününden
/// türeyen "son 24 saat" başlığı (yasak liste: `plus_davet_test`).
class _DavetMetni {
  const _DavetMetni({
    required this.baslik,
    required this.govde,
    required this.birincil,
    required this.ikincil,
    this.dayanak,
  });

  final String baslik;
  final String govde;
  final String birincil;
  final String ikincil;

  /// "Ay · Yükselen" satırı — YALNIZ doğum saati biliniyorsa. Saatsizde
  /// sunucu Yükselen üretmiyor ve Ay o gün içinde burç değiştirmiş olabilir;
  /// ölçülmemiş bir yerleşimi satış cümlesinin dayanağı yapmak, ürünün
  /// "hesaplanmamış şey söylenmez" ilkesini tam satış anında bozardı.
  final String? dayanak;

  static _DavetMetni kur(
      DavetKipi kip, AppLocalizations l10n, Map<String, dynamic> profil) {
    switch (kip) {
      case DavetKipi.denemeSonu:
        return _DavetMetni(
          baslik: l10n.plusInviteTrialTitle,
          govde: l10n.plusInviteTrialBody,
          birincil: l10n.plusInviteSeePlans,
          ikincil: l10n.plusInviteKeepExploring,
        );
      case DavetKipi.ucretsiz:
        final burc = signIndexOf(profil['sunSign'] as String?);
        final saatVar = BirthRecord.fromProfile(profil).time != null;
        final ay = profil['moonSign'] as String?;
        final yukselen = profil['ascendant'] as String?;
        return _DavetMetni(
          baslik: l10n.plusInviteFreeTitle,
          govde: burc < 0
              ? l10n.plusInviteFreeBody
              : l10n.plusInviteFreeBodyWithSign(signDisplayName(l10n, burc)),
          dayanak: saatVar && ay != null && yukselen != null
              ? l10n.plusInviteBasis(localizedSignName(l10n, ay),
                  localizedSignName(l10n, yukselen))
              : null,
          birincil: l10n.plusInviteExplore,
          ikincil: l10n.plusInviteNotNow,
        );
      case DavetKipi.sonaErdi:
        return _DavetMetni(
          baslik: l10n.plusInviteLapsedTitle,
          govde: l10n.plusInviteLapsedBody,
          birincil: l10n.plusInviteSeePlans,
          ikincil: l10n.plusInviteNotNow,
        );
    }
  }
}

/// Hapın yüksekliği — kredi hapıyla AYNI (`token_chip.dart`): yan yana iki
/// hap aynı satır çizgisinde dursun.
const double _kHapYuksekligi = 32;

/// Hapın DOKUNMA alanı — görünen hapı büyütmeden. Dar ekranda hap 32×32'lik
/// bir glif ve hemen yanında kredi hapı duruyor: biri satış ekranını, öbürü
/// kredi mağazasını açıyor (o da 72 saatlik sessizlik damgası basar).
/// Android'in erişilebilirlik ölçütü 48 dp, iOS'unki 44 pt; kod iki
/// platformda aynı olduğu için katı olan.
const double kHapDokunmaAlani = 48;

/// Bu genişliğin altında hap yalnız "✦" glifidir. Başlık satırında avatar,
/// ad, kredi hapı ve günlük düğmesi de var; 320 dp'de tam hap adı
/// sıfıra ezerdi. Eşik ürün kararı (teklif önerisi §2A), cihazda ölçülecek.
const double kDarBaslikEsigi = 360;

/// Gökyüzü başlığındaki kalıcı "✦ Rytho+" hapı.
///
/// `IconButton` DEĞİL `Pressable`: başlığın diğer dokunulabilirleri de
/// `Pressable` ve hikâye ekranının "tam iki IconButton" bekçisi ikon
/// düğmelerini sayıyor. Dar ekranda ikon-tek olduğu için adı iki yoldan:
/// ekran okuyucuya `semanticLabel`, uzun basışta `Tooltip`.
class PlusUstHap extends ConsumerWidget {
  const PlusUstHap({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Kendi kapısı da var: başlık hapı ancak görünürken yerleştiriyor, ama
    // hap başka bir yere konursa abone kapısı onunla birlikte gelsin.
    if (!ref.watch(plusHapGorunurProvider)) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final dar = MediaQuery.sizeOf(context).width < kDarBaslikEsigi;
    final stil = RythoType.button.copyWith(color: RythoColors.goldBright);
    final hap = Pressable(
      semanticLabel: l10n.plusPillSemantics,
      onTap: () => acPaywall(context, kaynak: PaywallKaynak.ustHap),
      // `Pressable` isabeti çocuğun kutusu kadar alıyor; görünen hap
      // ortada kalır, kutu en az [kHapDokunmaAlani] olur.
      child: ConstrainedBox(
        constraints: const BoxConstraints(
            minWidth: kHapDokunmaAlani, minHeight: kHapDokunmaAlani),
        child: Center(
          widthFactor: 1,
          heightFactor: 1,
          child: ExcludeSemantics(
            child: Container(
              height: _kHapYuksekligi,
              width: dar ? _kHapYuksekligi : null,
              padding: dar
                  ? EdgeInsets.zero
                  : const EdgeInsets.symmetric(horizontal: RythoSpace.md),
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: RythoColors.inkLight,
                borderRadius: BorderRadius.circular(RythoRadius.pill),
                border: Border.all(
                    color: RythoColors.gold.withValues(alpha: 0.45)),
              ),
              child: dar
                  ? Text('✦', style: stil)
                  : Row(mainAxisSize: MainAxisSize.min, children: [
                      Text('✦', style: stil),
                      const SizedBox(width: RythoSpace.xs),
                      Text(l10n.plusPillLabel, style: stil),
                    ]),
            ),
          ),
        ),
      ),
    );
    return dar ? Tooltip(message: l10n.plusPillSemantics, child: hap) : hap;
  }
}
