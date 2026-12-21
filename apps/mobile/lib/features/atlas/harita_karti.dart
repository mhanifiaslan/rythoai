/// Atlas'ın üst kartı: çark ve üç görünümü (Haritam / Şu an gökyüzü /
/// İkili çark).
///
/// Sahip, 2026-12-21: "Haritada tıklanılabilir alanlar var ama ne olduğunu,
/// nereye tıklanacağını, tıklanınca ne çıkacağını bilmiyoruz." Kartın
/// eski hâlinde üç ayrı fiil vardı ve hiçbiri görünmüyordu: gezegene dokun
/// → alt-sayfa, açı çizgisine dokun → başka alt-sayfa, sağ altta 11 px'lik
/// bir metin bağlantısı → Harita İnceleme. Şimdi kartın TEK fiili var ve
/// adıyla yazılı: İncele. Gömülü çark salt önizleme (`ChartWheel.onTap`);
/// gezegen ve açı alt-sayfaları yalnız İnceleme'de, orada da ipucuyla.
///
/// Görünüm seçici kutulu bir segment değil, kayan göstergeli bir sekme
/// şeridi ve çark yatay kaydırılarak da değişir: üç görünüm aynı nesnenin
/// (gökyüzü) üç kesiti, sayfa gibi yan yana durmaları onu söylüyor.
/// Gösterge sayfanın KENDİ konumunu izler — parmak çarkı sürüklerken
/// sekme de onunla kayar, ikisi ayrışamaz.
///
/// Çark açık başlar (kapalı bir başlangıç, haritayı bir dokunuş uzağa
/// iterdi) ve düz koyu zemin üstünde çizilir (`ChartWheel.zemin`,
/// gerekçesi `kCarkZemini`).
///
/// Durum Atlas'ta yaşar ([baslangic] / [gorunumDegisti]): liste tembel
/// kurulur, kart ekrandan çıkıp geri gelince seçili görünüm kaybolmasın.
library;

import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/providers.dart';
import '../../l10n/app_localizations.dart';
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/atlas_widgets.dart' show AstrolabeSpinner;
import '../../widgets/chart/chart_data.dart';
import '../../widgets/chart/chart_wheel.dart';
import '../../widgets/chart/wheel_painter.dart' show WheelAspectFilter;
import '../../widgets/glass.dart';
import '../../widgets/motion.dart' show sayfayaGit;
import '../../widgets/nebula_widgets.dart' show Pressable;
import 'chart_inspector_screen.dart';

/// Görünüm sırası; sekme, sayfa ve İnceleme kipi bu sıraya bağlı.
const _kGorunumSayisi = 3;

/// Sekme şeridinin yüksekliği — parmak hedefi (iOS 44 pt alt sınırı).
const double _kSeritYuksekligi = 44.0;

ChartInspectorMode _incelemeKipi(int gorunum) => switch (gorunum) {
      1 => ChartInspectorMode.sky,
      2 => ChartInspectorMode.biwheel,
      _ => ChartInspectorMode.natal,
    };

class HaritaKarti extends StatefulWidget {
  const HaritaKarti({
    super.key,
    required this.chart,
    this.baslangic = 0,
    this.gorunumDegisti,
  });

  /// `natalChartProvider` yükü (Atlas'ın elindeki harita).
  final Map<String, dynamic> chart;

  /// Açılıştaki görünüm: 0 = Haritam, 1 = Şu an gökyüzü, 2 = İkili çark.
  final int baslangic;

  /// Kullanıcı görünüm değiştirince (sekme ya da kaydırma).
  final ValueChanged<int>? gorunumDegisti;

  @override
  State<HaritaKarti> createState() => _HaritaKartiState();
}

class _HaritaKartiState extends State<HaritaKarti> {
  late final PageController _sayfa =
      PageController(initialPage: widget.baslangic);
  late int _gorunum = widget.baslangic;

  @override
  void dispose() {
    _sayfa.dispose();
    super.dispose();
  }

  void _incele([int? gorunum]) {
    Navigator.of(context).push(MaterialPageRoute(
        builder: (_) =>
            ChartInspectorScreen(mode: _incelemeKipi(gorunum ?? _gorunum))));
  }

  void _sayfaDegisti(int i) {
    setState(() => _gorunum = i);
    widget.gorunumDegisti?.call(i);
  }

  void _sekmeyeGit(int i) {
    if (i == _gorunum) return;
    HapticFeedback.selectionClick();
    sayfayaGit(_sayfa, context, i);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final evler = (widget.chart['houses'] as List?) ?? const [];
    // Gökyüzü görünümü EVSİZ çizilir: ev ve Yükselen konuma bağlıdır,
    // konumsuz gökyüzüne ev çizmek veri uydurmak olur — not bunu söyler.
    final not = switch (_gorunum) {
      1 => l10n.atlasSkyWheelNote,
      2 => l10n.atlasBiwheelNote,
      _ => evler.isEmpty ? l10n.atlasHourUnknownWheelNote : null,
    };

    return GlassPanel(
      padding: const EdgeInsets.fromLTRB(
          RythoSpace.sm, RythoSpace.xs, RythoSpace.sm, RythoSpace.md),
      // Kartın tamamı aynı fiil: çarkın dışındaki boşluğa, nota dokunan da
      // İnceleme'ye gider. Sekmeler ve İncele hapı kendi dokunuşunu yutar.
      onTap: _incele,
      child: Column(children: [
        _GorunumSeridi(
          sayfa: _sayfa,
          secili: _gorunum,
          etiketler: [
            l10n.atlasWheelNatal,
            l10n.atlasWheelSky,
            l10n.atlasWheelBiwheel,
          ],
          sec: _sekmeyeGit,
        ),
        const SizedBox(height: RythoSpace.sm),
        // Boyut GERÇEK kısıttan (sky_now_screen emsali): eski
        // `MediaQuery genişliği - 72` dolgu varsayımıydı ve çarkı
        // kullanılabilir alandan 24 px küçük çiziyordu.
        LayoutBuilder(builder: (context, kisit) {
          final boyut = math.min(kisit.maxWidth, kCarkTavani);
          return SizedBox(
            height: boyut,
            child: PageView.builder(
              controller: _sayfa,
              itemCount: _kGorunumSayisi,
              onPageChanged: _sayfaDegisti,
              itemBuilder: (_, i) => Center(
                child: _CarkSayfasi(
                  gorunum: i,
                  chart: widget.chart,
                  boyut: boyut,
                  incele: () => _incele(i),
                ),
              ),
            ),
          );
        }),
        const SizedBox(height: RythoSpace.sm),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: not == null
                  ? const SizedBox.shrink()
                  : Padding(
                      padding: const EdgeInsets.only(left: RythoSpace.xs),
                      child: Text(not, style: RythoType.caption),
                    ),
            ),
            const SizedBox(width: RythoSpace.sm),
            InceleHapi(onTap: _incele),
          ],
        ),
      ]),
    );
  }
}

/// Bir görünümün çarkı. Kendi `ref`'iyle izler: sayfa kurulmadıkça (ör.
/// ikili çark sayfası hiç açılmadıysa) transit isteği atılmaz.
class _CarkSayfasi extends ConsumerWidget {
  const _CarkSayfasi({
    required this.gorunum,
    required this.chart,
    required this.boyut,
    required this.incele,
  });

  final int gorunum;
  final Map<String, dynamic> chart;
  final double boyut;
  final VoidCallback incele;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final sky = gorunum == 0 ? null : ref.watch(skyNowProvider).value;
    final transits = gorunum == 2 ? ref.watch(transitsProvider).value : null;
    final yukleniyor = switch (gorunum) {
      1 => sky == null,
      // Bi-wheel dış halkasızken SESSİZCE tek halkaya düşmez (eski kusur)
      // — bekleme gösterilir.
      2 => sky == null || transits == null,
      _ => false,
    };
    if (yukleniyor) {
      return SizedBox.square(
        dimension: boyut,
        child: const Center(child: AstrolabeSpinner()),
      );
    }
    final veri = switch (gorunum) {
      1 => ChartData.fromSky(sky!, label: l10n.chartLegendSkyNow),
      2 => ChartData.fromTransits(chart, transits!,
          innerLabel: l10n.chartLegendYou, outerLabel: l10n.chartLegendSkyNow),
      _ => ChartData.fromNatal(chart, label: l10n.chartLegendYou),
    };
    return ChartWheel(
      data: veri,
      size: boyut,
      interactive: false,
      zemin: true,
      filter: gorunum == 0 ? WheelAspectFilter.all : WheelAspectFilter.major,
      maxOrb: gorunum == 2 ? 3.0 : 8.0,
      onTap: incele,
    );
  }
}

/// Kayan göstergeli sekme şeridi. Gösterge ve etiket rengi sayfanın kesirli
/// konumundan okunur: kaydırma sürerken ikisi parmakla birlikte ilerler.
/// Kendi animasyonu YOK — hareket azaltmada sayfa atlayınca o da atlar
/// (`sayfayaGit` sıfır sürede `jumpToPage`a düşer).
class _GorunumSeridi extends StatelessWidget {
  const _GorunumSeridi({
    required this.sayfa,
    required this.secili,
    required this.etiketler,
    required this.sec,
  });

  final PageController sayfa;
  final int secili;
  final List<String> etiketler;
  final ValueChanged<int> sec;

  /// Sayfa henüz yerleşmediyse (ilk kare) seçili indeks.
  double _konum() {
    if (!sayfa.hasClients || sayfa.positions.length != 1) {
      return secili.toDouble();
    }
    final p = sayfa.position;
    if (!p.hasContentDimensions || !p.hasPixels) return secili.toDouble();
    return sayfa.page ?? secili.toDouble();
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(builder: (context, kisit) {
      final hucre = kisit.maxWidth / etiketler.length;
      return AnimatedBuilder(
        animation: sayfa,
        builder: (context, _) {
          final konum = _konum().clamp(0.0, etiketler.length - 1.0);
          return SizedBox(
            height: _kSeritYuksekligi,
            child: Stack(children: [
              const Positioned(
                left: 0,
                right: 0,
                bottom: 0,
                height: 1,
                child: ColoredBox(color: RythoColors.glassStroke),
              ),
              Positioned(
                left: konum * hucre + hucre * 0.2,
                width: hucre * 0.6,
                bottom: 0,
                height: 2,
                child: const DecoratedBox(
                  decoration: BoxDecoration(
                    color: RythoColors.lilac,
                    borderRadius:
                        BorderRadius.all(Radius.circular(RythoRadius.pill)),
                  ),
                ),
              ),
              Row(children: [
                for (var i = 0; i < etiketler.length; i++)
                  Expanded(
                    // Ekran okuyucu her sekmeyi "düğme, seçili" diye duyar
                    // (GlassSegments'in sözleşmesi); alt ağaç dışlanır ki
                    // etiket iki kez okunmasın.
                    child: Semantics(
                      button: true,
                      selected: i == secili,
                      label: etiketler[i],
                      excludeSemantics: true,
                      onTap: () => sec(i),
                      child: GestureDetector(
                        behavior: HitTestBehavior.opaque,
                        onTap: () => sec(i),
                        child: Center(
                          child: Padding(
                            padding: const EdgeInsets.symmetric(
                                horizontal: RythoSpace.xs),
                            // Dar ekran + büyük yazı ölçeği: etiket
                            // kesilmez ya da taşmaz, küçülür.
                            child: FittedBox(
                              fit: BoxFit.scaleDown,
                              child: Text(
                                etiketler[i],
                                maxLines: 1,
                                style: RythoType.button.copyWith(
                                  color: Color.lerp(
                                    RythoColors.parchmentDim,
                                    RythoColors.parchment,
                                    (1 - (konum - i).abs()).clamp(0.0, 1.0),
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
              ]),
            ]),
          );
        },
      );
    });
  }
}

/// "İncele" hapı: çarkı Harita İnceleme'de açan tek fiilin adı. Atlas
/// kartı ve Şu an gökyüzü ekranı aynı hapı kullanır (iki yerde iki ayrı
/// bağlantı dili olmasın). "Rytho'ya sor" ile aynı lila
/// hap dili (dokunulur bir yüzey, satış değil — altın CTA değil).
///
/// Çarkın köşesine BİNMEDİ, altında duruyor. Kare köşesinde jantla
/// kesişmeden kalan genişlik, bu hapın yüksekliğinde (37 px) 320 dp'de
/// 45, 360 dp'de 58, 393 dp'de 68 px (geometriyle ölçüldü 2026-12-21);
/// yalnız ikon + boşluk + yatay dolgu 45 px tutuyor, etiketle birlikte hap
/// dış burç bandının glif dilimlerini örterdi — netlik turunda çarkı
/// örtmek ters yön.
class InceleHapi extends StatelessWidget {
  const InceleHapi({super.key, required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Pressable(
      onTap: onTap,
      // Kısa etiket görünür, tam ad ekran okuyucuda.
      semanticLabel: l10n.chartExpandTooltip,
      child: Container(
        padding: const EdgeInsets.symmetric(
            horizontal: RythoSpace.md, vertical: RythoSpace.sm),
        decoration: BoxDecoration(
          color: RythoColors.lilac.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(RythoRadius.pill),
          border: Border.all(color: RythoColors.lilac.withValues(alpha: 0.55)),
        ),
        child: ExcludeSemantics(
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            const Icon(Icons.open_in_full_rounded,
                size: 15, color: RythoColors.lilac),
            const SizedBox(width: RythoSpace.xs + RythoSpace.xxs),
            Text(l10n.chartInspectAction,
                style: RythoType.button.copyWith(color: RythoColors.lilac)),
          ]),
        ),
      ),
    );
  }
}
