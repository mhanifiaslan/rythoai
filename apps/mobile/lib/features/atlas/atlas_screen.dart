import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/okuma_durumu.dart';
import '../../core/providers.dart';
import '../../theme/rytho_theme.dart';
import '../../widgets/atlas_widgets.dart' show AstrolabeSpinner, RythoyaSor;
import '../../theme/rytho_tokens.dart';
import '../../widgets/common.dart';
import '../../widgets/glass.dart';
import '../../widgets/kart_rayi.dart';
import '../../widgets/kart_temasi.dart';
import '../../widgets/rytho_ikon.dart';
import '../../widgets/chart/chart_data.dart';
import '../../widgets/chart/chart_wheel.dart';
import '../../widgets/chart/wheel_painter.dart' show WheelAspectFilter;
import '../../widgets/liste_satiri.dart';
import '../../widgets/nebula_widgets.dart';
import '../../widgets/okuma_kabi.dart' show bugununEtiketi;
import 'chart_inspector_screen.dart';
import '../../widgets/markdown_text.dart' show markdownToPlain;
import '../../widgets/reading_card.dart';
import '../chat/chat_screen.dart';
import '../share/share_card.dart' show shareReportCard;
import '../face/face_reading_flow.dart';
import '../shell/app_shell.dart' show shellTabProvider;
import '../oracle/oracle_screen.dart';
import '../paywall/bedel_rozeti.dart';
import '../paywall/kilit_rozeti.dart';
import '../paywall/ozellik_katalogu.dart';
import '../paywall/paywall_acilis.dart';
import 'birth_hexagram_screen.dart';
import 'atlas_detail_screens.dart';
import 'inner_calendar_screen.dart';
import 'solar_return_screen.dart';
import '../sky/sky_now_screen.dart' show SkyNowSummary;
import '../../widgets/motion.dart';
import '../../core/api.dart' show friendlyError;
import '../../l10n/app_localizations.dart';

/// ATLAS — **haritan**. Dizin ekranı.
///
/// ## Yeniden kurgulandı
///
/// Önceki hâli ~2000 px'di: çark, kişi kartı, gezegen ızgarası, kişilik
/// çubukları, katlanır açı listesi ve sınırsız uzunlukta AI raporu alt alta
/// duruyordu. Kullanıcının tarifi "her şey her yerde hissi var, tam bir kaos"
/// idi ve teşhis "çok özellik var" değildi — **hepsinin aynı seviyede
/// durmasıydı**.
///
/// Şimdi: üstte çark (haritanın bir bakışta özeti), altında dört giriş. Her
/// giriş kendi sayfasını açıyor (bkz. atlas_detail_screens.dart).
///
/// Kişi kartı buradan tamamen kalktı; doğum verisi profile taşındı ve orada
/// **düzenlenebilir** oldu (bkz. features/profile/birth_record_screen.dart).
class AtlasScreen extends ConsumerStatefulWidget {
  const AtlasScreen({super.key});

  @override
  ConsumerState<AtlasScreen> createState() => _AtlasScreenState();
}

class _AtlasScreenState extends ConsumerState<AtlasScreen> {
  /// Çark görünümü (R3-3): 0 = Haritam, 1 = Şu an gökyüzü, 2 = İkili çark.
  int _gorunum = 0;

  /// Bölüm rayının günlük turu — bkz. [atlasTuru].
  OtomatikGecis _atlasTuru(String anahtar) => atlasTuru(ref, anahtar);

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    // R2-F1: çark ve dizin ÜCRETSİZ katmandan (LLM maliyeti sıfır olan
    // hesap). Rytho'nun derin okuması (natalReportProvider) Plus'ta kalır.
    final natal = ref.watch(natalChartProvider);

    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(title: Text(l10n.atlasTitle)),
      // Kehanet satırı natal raporun DIŞINDA duruyor.
      //
      // Yüz okuma önce `data != null` dalının içindeydi; sonuç şuydu: natal
      // rapor kilitliyken firaset girişi de hiç görünmüyordu. Oysa üç araç
      // da natal rapordan bağımsız çalışıyor (İching ücretsiz bile).
      //
      // Madde 11 (Revize R6): İching + BaZi Gökyüzü'nden BURAYA taşındı —
      // Yüz Okuma ile tek satır. Gökyüzü'nden ARAÇLAR bölümü kalktı.
      body: natal.when(
            // Harita hesabı hızlı ama ilk açılışta ağ turu var; sahne
            // (R12-B3) yüzde çubuğu olmadan gerçek işi anlatıyor.
            loading: () => StagedWaiting(stages: [
              l10n.atlasWaitStage1,
              l10n.atlasWaitStage2,
              l10n.atlasWaitStage3,
            ]),
            // Çıplak metin ÇIKMAZ SOKAKTI: dizin düşünce kullanıcının
            // elinde ne tekrar dene ne bildir kalıyordu.
            error: (e, _) => Center(
              child: ErrorCard(
                message: friendlyError(e, l10n),
                screen: 'atlas',
                onRetry: () => ref.invalidate(natalChartProvider),
              ),
            ),
            data: (data) {
              if (data == null) {
                // Doğum kaydı yoksa harita hesaplanamaz — bu bir kilit
                // DEĞİL, eksik veri durumu. Uzun süre `PlusLockedCard` +
                // "derin yorum Rytho+ ile açılır" gösteriliyordu: yorum
                // "kilit değil" diyor, ekran paywall gibi görünüyordu.
                // Kullanıcı ücretsiz olan çarkı parayla sanıyordu.
                return _BirthMissingCard(
                  onTap: () =>
                      ref.read(shellTabProvider.notifier).state = 3,
                );
              }
          final chart = Map<String, dynamic>.from(data);
          final points = List<Map<String, dynamic>>.from(chart['points'] ?? []);
          final houses = List<Map<String, dynamic>>.from(chart['houses'] ?? []);
          final aspects = List<Map<String, dynamic>>.from(chart['aspects'] ?? []);
          // Hesap beyanları (T0): ör. şehir çözülemedi → Yükselen yaklaşık.
          // Sunucu metni isteğin dilinde üretir; burada yalnız gösterilir.
          final beyanlar =
              List<String>.from(chart['disclosure_texts'] ?? const []);

          void ac(Widget sayfa) => Navigator.of(context)
              .push(MaterialPageRoute(builder: (_) => sayfa));

          // Rozet ve not kararları için (K3). Bilinmiyorken hüküm yok: ne
          // kilit ne bedel ne "Rytho+ ile açılır" notu.
          final kapi = ref.watch(aboneHaliProvider);

          // Kademeli giriş tek yoldan (`RythoReveal`): eski `next()` sayacı
          // beş ekranın kopyaladığı stagger yardımcısının bu dosyadaki
          // hâliydi ve reduce-motion'ı okumuyordu.
          return ListView(
            padding:
                const EdgeInsets.only(bottom: RythoSpace.dockClearance),
            children: [
              const SizedBox(height: RythoSpace.sm),
              // Beyan notu — BirthHexagram sınır beyanıyla aynı dil (bakır).
              if (beyanlar.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.fromLTRB(20, 4, 20, 4),
                  child: Text(beyanlar.join('\n'),
                      style:
                          RythoText.body(11.5, color: RythoColors.copper)),
                ),
              // Çark (R3-3): üç görünüm — Haritam / Şu an gökyüzü / İkili
              // çark (bi-wheel). Gökyüzü görünümü EVSİZ çizilir: ev ve
              // Yükselen konuma bağlıdır, konumsuz gökyüzüne ev çizmek
              // veri uydurmak olur (çark altındaki not bunu söyler).
              RythoReveal(
                index: 0,
                child: GlassPanel(
                  padding: const EdgeInsets.all(RythoSpace.sm),
                  child: Column(children: [
                    // Görünüm seçici bir DURUM göstergesi: tek bileşen
                    // (`GlassSegments`), segment başına `selected`
                    // semantiği oradan gelir. Panel dolgusu zaten var;
                    // seçicinin kendi kenarı sıfır (çift dolgu ölçülmüştü).
                    GlassSegments(
                      compact: true,
                      margin: EdgeInsets.zero,
                      index: _gorunum,
                      labels: [
                        l10n.atlasWheelNatal,
                        l10n.atlasWheelSky,
                        l10n.atlasWheelBiwheel,
                      ],
                      onChanged: (i) => setState(() => _gorunum = i),
                    ),
                    const SizedBox(height: RythoSpace.xs),
                    // HI-turu: üç görünüm de ORTAK ChartWheel'e geçti. Eski
                    // satır-içi gezegen kartı kalktı — dokunma her yerde
                    // aynı alt-sayfa ailesini açar (showPointSheet), gökyüzü
                    // ve bi-wheel görünümleri de artık dokunulabilir.
                    Builder(builder: (context) {
                      final boyut = MediaQuery.of(context).size.width - 72;
                      final skyAsync = ref.watch(skyNowProvider);
                      final sky = skyAsync.value;
                      final transits = _gorunum == 2
                          ? ref.watch(transitsProvider).value
                          : null;
                      final yukleniyor = switch (_gorunum) {
                        1 => sky == null,
                        // Bi-wheel dış halkasızken SESSİZCE tek halkaya
                        // düşmez (eski kusur) — bekleme gösterilir.
                        2 => sky == null || transits == null,
                        _ => false,
                      };
                      if (yukleniyor) {
                        return const Padding(
                          padding: EdgeInsets.all(RythoSpace.xl),
                          child: AstrolabeSpinner(),
                        );
                      }
                      final veri = switch (_gorunum) {
                        1 => ChartData.fromSky(sky!,
                            label: l10n.chartLegendSkyNow),
                        2 => ChartData.fromTransits(chart, transits!,
                            innerLabel: l10n.chartLegendYou,
                            outerLabel: l10n.chartLegendSkyNow),
                        _ => ChartData.fromNatal(chart,
                            label: l10n.chartLegendYou),
                      };
                      return Column(children: [
                        Center(
                          child: ChartWheel(
                            key: ValueKey('cark-$_gorunum'),
                            data: veri,
                            size: boyut,
                            interactive: false,
                            filter: _gorunum == 0
                                ? WheelAspectFilter.all
                                : WheelAspectFilter.major,
                            maxOrb: _gorunum == 2 ? 3.0 : 8.0,
                            onPlanetTap: (g) => showPointSheet(
                                context, pointSheetMap(g.point)),
                            onAspectTap: (a) =>
                                showAspectSheet(context, aspectSheetMap(a)),
                          ),
                        ),
                        if (_gorunum != 0 || houses.isEmpty)
                          Padding(
                            padding: const EdgeInsets.fromLTRB(10, 2, 10, 6),
                            child: Text(
                                _gorunum == 1
                                    ? l10n.atlasSkyWheelNote
                                    : _gorunum == 2
                                        ? l10n.atlasBiwheelNote
                                        : l10n.atlasHourUnknownWheelNote,
                                style: RythoText.body(11,
                                    color: RythoColors.parchmentDim,
                                    height: 1.4)),
                          ),
                        // Harita İnceleme girişi (HI-turu): astrolog gözü
                        // için tam ekran — zoom, filtreler, açı tablosu.
                        Align(
                          alignment: Alignment.centerRight,
                          child: TextButton.icon(
                            onPressed: () => Navigator.of(context).push(
                                MaterialPageRoute(
                                    builder: (_) => ChartInspectorScreen(
                                        mode: switch (_gorunum) {
                                          1 => ChartInspectorMode.sky,
                                          2 => ChartInspectorMode.biwheel,
                                          _ => ChartInspectorMode.natal,
                                        }))),
                            icon: const Icon(Icons.open_in_full_rounded,
                                size: 15),
                            label: Text(l10n.chartExpandTooltip,
                                style: RythoText.label(11,
                                    color: RythoColors.goldBright)),
                          ),
                        ),
                      ]);
                    }),
                  ]),
                ),
              ),

              // ---------- ŞU AN GÖKYÜZÜNDE ----------
              // Gökyüzü'nden buraya taşındı (R3-2): gökyüzü durumu haritanın
              // yanında yaşar; tek satır özet, dokununca tam sayfa.
              RythoReveal(
                  index: 1, slide: 0, child: SectionHeader(l10n.skyNow)),
              ref.watch(skyNowProvider).when(
                    loading: () => const SizedBox.shrink(),
                    // Bölüm hatası da çıkış yollu: tekrar dene gökyüzü
                    // sağlayıcısını yeniler, bildir doğru ekran koduyla.
                    error: (e, _) => ErrorCard(
                      message: friendlyError(e, l10n),
                      screen: 'atlas',
                      onRetry: () => ref.invalidate(skyNowProvider),
                    ),
                    data: (sky) => RythoReveal(
                        index: 2, slide: 0, child: SkyNowSummary(sky: sky)),
                  ),

              // ---------- DİZİN ----------
              //
              // Kişi kartı BURADAN KALKTI: doğum verisi profile taşındı ve
              // orada düzenlenebilir oldu. Aynı bilginin iki yerde durması
              // kullanıcının "profilimde olan bilgiler de var" şikayetinin
              // kaynağıydı; üstelik burada salt okunurdu.
              // ---------- BANA DAİR ----------
              // Ücretsiz katman: harita HESABI (çark, yerleşimler, açılar).
              // Ücretli olan Rytho'nun bu haritayı OKUMASI.
              // Üç ücretsiz karo yatay rayda (2026-12-19): alt alta üç satır
              // dizinin geri kalanını ekranın altına itiyordu. Tam rapor
              // rayın ALTINDA tam genişlik satır kalır (sahip kararı K2):
              // ücretli olan ile ücretsiz olan aynı rafta durmasın.
              // Başlık rayın içinden çizilir: konum noktaları onun sağ
              // ucunda (2026-12-20), başlık ve ray birlikte belirir.
              RythoReveal(
                index: 3,
                child: KartRayi(
                  duzen: KartRayiDuzeni.dizin,
                  ustSatir: (g) =>
                      SectionHeader(l10n.atlasSectionAbout,
                          trailing: g, sagdaSabit: true),
                  otomatik: _atlasTuru('atlas.banaDair'),
                  kartlar: [
                    _DizinKarosu(
                      tema: KartTemasi.kisilik,
                      title: l10n.atlasTraits,
                      subtitle: l10n.atlasTraitsSubtitle,
                      // R5-1: ekran artık kendi sayımını yapmıyor; sunucunun
                      // kanonik dağılımını okuyor (chart'ın tamamı gerekli).
                      onTap: () => ac(AtlasTraitsScreen(chart: chart)),
                    ),
                    _DizinKarosu(
                      tema: KartTemasi.gezegenler,
                      title: l10n.atlasPlanetPositions,
                      subtitle: l10n.atlasPlanetsSubtitle,
                      onTap: () => ac(AtlasPlanetsScreen(points: points)),
                    ),
                    _DizinKarosu(
                      tema: KartTemasi.acilar,
                      title: l10n.atlasAspects,
                      subtitle: l10n.atlasAspectsCount(aspects.length),
                      onTap: () => ac(AtlasAspectsScreen(aspects: aspects)),
                    ),
                  ],
                ),
              ),
              RythoReveal(
                index: 4,
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: RythoSpace.lg,
                  ),
                  child: Column(
                    children: [
                      // Tam okuma: LLM üretimi → Rytho+ .
                      const _FullReportRow(),
                      // Not yalnız ABONE OLMAYANA (sahip kararı K3): aboneye
                      // "derin okuma Rytho+ ile açılır" demek, sahip olduğu
                      // şeyi satmaktı. Abonelik bilinmiyorken de yok — hüküm
                      // henüz yok.
                      if (kapi == PlusHali.aboneDegil)
                        Padding(
                          padding: const EdgeInsets.only(
                            top: RythoSpace.xs,
                            left: RythoSpace.xxs,
                          ),
                          child: Text(
                            l10n.atlasFreeChartNote,
                            style: RythoText.body(
                              11,
                              color: RythoColors.parchmentDim,
                              height: 1.4,
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ),

              // ---------- ZAMAN ----------
              // Natal "an"ın haritasıydı; bunlar yılın ve iç mevsimin.
              // Başlıklar insan dilinde (R2-I1), teknik ad alt satırda.
              // İki karo: sığıyorsa yan yana sabit, sığmıyorsa (dar ekran,
              // büyük yazı) ray. Kilit ve bedel rozeti artık karoda (K3):
              // ikisi de Rytho+ ve abone olmayan sayfaya girip ancak orada
              // kilit görüyordu. Dokunuş DEĞİŞMEDİ — sayfa kendi kilit
              // kartını gösterir (`PlusLockedCard`), paywall oradan açılır.
              RythoReveal(
                index: 5,
                child: KartRayi(
                  duzen: KartRayiDuzeni.dizin,
                  ustSatir: (g) =>
                      SectionHeader(l10n.atlasSectionTime,
                          trailing: g, sagdaSabit: true),
                  otomatik: _atlasTuru('atlas.zaman'),
                  kartlar: [
                    _DizinKarosu(
                      tema: PlusOzellik.solarReturn.kartTemasi!,
                      ozellik: kapi == PlusHali.bilinmiyor
                          ? null
                          : PlusOzellik.solarReturn,
                      locked: kapi == PlusHali.aboneDegil,
                      title: l10n.atlasYearChart,
                      subtitle: l10n.atlasYearChartSubtitle,
                      onTap: () => ac(const SolarReturnScreen()),
                    ),
                    _DizinKarosu(
                      tema: PlusOzellik.progressions.kartTemasi!,
                      ozellik: kapi == PlusHali.bilinmiyor
                          ? null
                          : PlusOzellik.progressions,
                      locked: kapi == PlusHali.aboneDegil,
                      title: l10n.atlasInnerCalendar,
                      subtitle: l10n.atlasInnerCalendarSubtitle,
                      onTap: () => ac(const InnerCalendarScreen()),
                    ),
                  ],
                ),
              ),

              // ---------- DİĞER SİSTEMLER ----------
              // Batı astrolojisi ana vaat; İching/BaZi/firaset onun yanında
              // duran keşif alanları — aynı seviyede değil, altında.
              const RythoReveal(
                index: 7,
                child: Padding(
                  padding: EdgeInsets.only(bottom: RythoSpace.sm),
                  child: _DivinationRow(),
                ),
              ),
              // Dizinin sonunda sohbet kapısı: kullanıcı neyin olduğunu
              // gördükten sonra soruyla gelir; tohum ön-doldurur, göndermez.
              //
              // Hap kendi genişliğinde ve kenar dolgusunda: liste çocuğu
              // olarak doğrudan konunca liste onu ekran genişliğine geriyor,
              // hap iki kenara yapışıyordu (simülatörde görüldü 2026-12-20;
              // öteki ekranlar zaten `Align` ile koyuyor).
              RythoReveal(
                index: 7,
                slide: 0,
                child: Padding(
                  padding:
                      const EdgeInsets.symmetric(horizontal: RythoSpace.lg),
                  child: Align(
                    alignment: Alignment.centerLeft,
                    child: RythoyaSor(
                        onTap: () => Navigator.of(context).push(
                            MaterialPageRoute(
                                builder: (_) => ChatScreen(
                                    initialText: l10n.atlasAskPrefill)))),
                  ),
                ),
              ),
            ],
          );
            },
          ),
    );
  }
}

/// Dizin satırının öncüsü: çizgi madalyon. Karolar amblem taşır
/// (2026-12-20); satır bir liste öğesi, karonun yanında aynı ağırlıkta
/// ikinci bir resim karoyu gölgelerdi.
class _DizinIkonu extends StatelessWidget {
  const _DizinIkonu(this.ikon);

  final RythoIkon ikon;

  @override
  Widget build(BuildContext context) =>
      KartMadalyonu(ikon: ikon, renk: RythoColors.lilac);
}

/// Tam natal okuma satırı — Rytho+ .
///
/// Abone değilse istek ATILMAZ (natalReportProvider zaten null döner);
/// satır kilit rozetiyle görünür ve dokunuş paywall'ı açar. Abonede rapor
/// hazır olduğunda okuma sayfasına gider.
///
/// R5-0 (hata): eskiden `rapor.value` doğrudan okunuyordu ve `AsyncValue`
/// YÜKLENİRKEN de null olduğu için ABONE, rapor üretilirken (LLM çağrısı
/// saniyeler sürer) 🔒 görüyor ve dokununca paywall'a düşüyordu. Bu yüzden
/// yükleniyor → satır bekliyor der ve dokunuş yutulur; hata → tekrar
/// denenebilir.
///
/// ⚠️ O turda yazılan "yalnız gerçekten `null` veri kilittir" cümlesi
/// EKSİKTİ ve P2'de ölçüldü: `null`ın ÜÇÜNCÜ bir kaynağı var. Abonelik ya da
/// profil cevabı gelmemişken sağlayıcı istek atmadan `null` dönüyor ve satır
/// yine kilitli çiziliyordu — "ekran açılınca kilitli, bekleyince açılıyor"
/// şikâyetinin Atlas'taki yüzü buydu. Kapı artık [raporKapisiProvider]'dan
/// sorulur.
///
/// `fallback` bayrağı bu yüzeyde `natalReportProvider`da fırlatılıyor
/// (`RaporUretilemedi`) ve `error` dalına düşüyor; `data` dalı yine de
/// `okumaDurumuFromYanit` ile okunuyor — bayrağı okuyan tek nokta o, bu
/// satır ikinci bir okuyucu olmaz.
class _FullReportRow extends ConsumerWidget {
  const _FullReportRow();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final kapi = ref.watch(raporKapisiProvider);
    final rapor = ref.watch(natalReportProvider);
    final harita = ref.watch(natalChartProvider).value;

    // Paylaşım kartındaki rozetler: Büyük Üçlü. HESAPLANMIŞ sonuçlar —
    // doğum tarihi/saati/yeri karta hiçbir koşulda yazılmaz.
    List<(String, String)> rozetler() {
      if (harita == null) return const [];
      final noktalar = List<Map<String, dynamic>>.from(
          (harita['points'] as List?) ?? const []);
      String? burc(String ad) {
        for (final p in noktalar) {
          if (p['name'] == ad) {
            final i = signIndexOf(p['sign_tr']);
            return i >= 0 ? signDisplayName(l10n, i) : null;
          }
        }
        return null;
      }

      // `ascendant` sunucudan "Aslan ♌" biçiminde METİN gelir (Map değil);
      // `signIndexOf` sembole toleranslı.
      final asc = signIndexOf(harita['ascendant'] as String?);
      final gunes = burc('Sun');
      final ay = burc('Moon');
      return [
        if (gunes != null) (l10n.bigThreeSun, gunes),
        if (ay != null) (l10n.bigThreeMoon, ay),
        if (asc >= 0) (l10n.bigThreeAscendant, signDisplayName(l10n, asc)),
      ];
    }

    // Paylaş kapısı okuma sayfasının SONUNDA (`ReadingScreen.onShare`
    // oraya iner); yanında sohbet kapısı — tohum ön-doldurur, göndermez.
    void ac(String metin) => Navigator.of(context).push(MaterialPageRoute(
          builder: (_) => ReadingScreen(
            title: l10n.atlasFullReport,
            label: l10n.atlasReadingNote,
            body: metin,
            onShare: (ctx) => shareReportCard(
              ctx,
              title: l10n.atlasFullReport,
              body: markdownToPlain(metin),
              dateLabel: bugununEtiketi(),
              badges: rozetler(),
              glyph: '✦',
            ),
            trailing: Builder(
              builder: (ctx) => RythoyaSor(
                  onTap: () => Navigator.of(ctx).push(MaterialPageRoute(
                      builder: (_) =>
                          ChatScreen(initialText: l10n.atlasAskPrefill)))),
            ),
          ),
        ));

    // Dokunuş yolu (kullanıcı kilide BASTI): fade-through, kaynak etiketi
    // `atlas_report` — `acPaywall` tek giriş.
    void paywall() => acPaywall(context,
        kaynak: PaywallKaynak.atlasRapor, ozellik: PlusOzellik.natal);

    return rapor.when(
      loading: () => ListeSatiri(
        leading: _DizinIkonu(RythoIkon.dogumHaritasi),
        title: l10n.atlasFullReport,
        subtitle: l10n.atlasReportPreparing,
        onTap: () {},
      ),
      // Hata nesnesi ATILIYORDU: yedek metin artik `RaporUretilemedi` olarak
      // buraya duser (gz-2) ve sabit "tekrar dene" alt satiri kullaniciya ne
      // "su an uretemedik" ne "jetonun iade edildi" diyordu — yani durust
      // cumle ekrana HIC gelmiyordu. Alt satir bu dalda uc satira aciliyor:
      // iade cumlesi tek satira sigmiyor ve ellipsis tam da soylenmesi
      // gereken yeri kesiyordu.
      error: (e, _) => ListeSatiri(
        leading: _DizinIkonu(RythoIkon.dogumHaritasi),
        title: l10n.atlasFullReport,
        subtitle: friendlyError(e, l10n),
        subtitleLines: 3,
        onTap: () => ref.invalidate(natalReportProvider),
      ),
      data: (veri) {
        final metin = switch (okumaDurumuFromYanit(veri)) {
          OkumaHazir(:final metin) => metin,
          _ => null,
        };
        // Kapı BİLİNMİYORken `null` "abone değil" DEMİYOR: cevap gelmemiş ve
        // ücretli uca henüz istek atılmamış. Kilit rozeti basmak ödemiş
        // kullanıcıya yalan, dokunuşu paywall'a göndermek ikinci yalan —
        // "hazırlanıyor" demek de üçüncüsü olurdu (hiçbir şey hazırlanmıyor).
        // Satır rozetsiz durur ve dokunuş yutulur, yükleniyor dalıyla aynı
        // duruş; kapı açılır açılmaz gerçek hâl çizilir.
        final bilinmiyor = kapi == PlusHali.bilinmiyor;
        return ListeSatiri(
          leading: _DizinIkonu(RythoIkon.dogumHaritasi),
          title: l10n.atlasFullReport,
          subtitle: l10n.atlasFullReportSubtitle,
          locked: metin == null && !bilinmiyor,
          // Bedel SATIRDA (D7): abone olmayan kilidin yanında kaç kredi
          // olduğunu görür. Kapı bilinmiyorken rozet de yok — satır o
          // hâlde hiçbir hüküm taşımıyor. Chevron korunur (sağ uç
          // `trailing` ile değişince kendiliğinden düşüyordu).
          trailing: bilinmiyor
              ? null
              : Row(mainAxisSize: MainAxisSize.min, children: const [
                  BedelRozeti(PlusOzellik.natal, kucuk: true),
                  SizedBox(width: RythoSpace.xs),
                  Icon(Icons.chevron_right_rounded,
                      size: 18, color: RythoColors.parchmentDim),
                ]),
          onTap: () {
            if (bilinmiyor) return;
            if (metin == null) {
              paywall();
            } else {
              ac(metin);
            }
          },
        );
      },
    );
  }
}

/// Doğum kaydı eksikken gösterilen kart — **paywall değil**.
///
/// Çark, yerleşimler ve açılar ücretsiz; eksik olan tek şey doğum
/// kaydının kendisi. Bu yüzden kilit rozeti, kilit rengi ve "Rytho+ ile
/// açılır" dili KULLANILMAZ; kart doğrudan kaydı tamamlamaya götürür.
class _BirthMissingCard extends StatelessWidget {
  const _BirthMissingCard({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.all(RythoSpace.lg),
      child: GlassPanel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              const RythoIkonu(RythoIkon.dogumHaritasi,
                  boyut: 24, renk: RythoColors.lilac),
              const SizedBox(width: 10),
              Expanded(
                child: Text(l10n.birthMissingTitle,
                    style: RythoText.display(16, w: FontWeight.w700)),
              ),
            ]),
            const SizedBox(height: RythoSpace.sm),
            Text(l10n.birthMissingBody,
                style: RythoText.body(13, height: 1.5,
                    color: RythoColors.parchmentDim)),
            const SizedBox(height: RythoSpace.md),
            Pressable(
              onTap: onTap,
              // Eylem metni + ok esnemiyordu; uzun çeviri ("Doğum
              // bilgilerini tamamla") dar ekranda oku dışarı itiyordu.
              // `Wrap`: sığmazsa ok alt satıra iner, metin kısaltılmaz.
              child: Wrap(
                crossAxisAlignment: WrapCrossAlignment.center,
                spacing: 6,
                runSpacing: 4,
                children: [
                  Text(l10n.birthMissingAction,
                      style: RythoText.body(13,
                          w: FontWeight.w700, color: RythoColors.lilac)),
                  const Icon(Icons.arrow_forward_rounded,
                      size: 15, color: RythoColors.lilac),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// kerykeion'un ham nokta adının İngilizce GÖSTERİMİ.
///
/// Backend'in İngilizce alanı (`name`, `p1`, `p2`) kerykeion'un HAM adı:
/// gezegende okunur ("Saturn") ama özel noktada değil — İngilizce
/// arayüzde açı listesi "Saturn — True_North_Lunar_Node", "Ascendant —
/// Medium_Coeli" yazıyordu (simülatörde görüldü 2026-12-21, mağaza
/// görseli çekilirken). Türkçe dal `*_tr` alanını okuduğu için kusur
/// orada hiç görünmedi. Adlar backend `prompts/en.py` `PLANET_NAMES` ile
/// aynı: okumalar ve sohbet o adı kullanıyor, ekran başkasını demesin.
/// Tabloda olmayan ad olduğu gibi kalır (gezegenler, Ascendant/Descendant
/// zaten okunur).
const Map<String, String> kNoktaAdiEn = {
  'Mean_Lilith': 'Lilith',
  'True_North_Lunar_Node': 'North Node',
  'True_South_Lunar_Node': 'South Node',
  'Medium_Coeli': 'Midheaven (MC)',
  'Imum_Coeli': 'IC',
};

String _ingilizceNoktaAdi(Object? ham) {
  final ad = (ham ?? '').toString();
  return kNoktaAdiEn[ad] ?? ad;
}

/// Gezegen + burç etiketi, arayüz diline göre.
///
/// Backend her iki adı da döndürüyor (`name` İngilizce, `name_tr` Türkçe);
/// burç adı yalnızca Türkçe geldiği için indekse çevrilip yerelleştiriliyor.
String planetSignLabel(BuildContext context, Map<String, dynamic> p) {
  final l10n = AppLocalizations.of(context);
  final ingilizce = Localizations.localeOf(context).languageCode == 'en';
  final signIndex = kSignNamesTr.indexOf(p['sign_tr'] ?? '');
  final gezegen = ingilizce
      ? _ingilizceNoktaAdi(p['name'])
      : (p['name_tr'] ?? p['name'] ?? '');
  final burc = signIndex >= 0
      ? signDisplayName(l10n, signIndex)
      : (p['sign_tr'] ?? '');
  return '$gezegen — $burc';
}

/// Açıdaki iki gezegen: "Güneş — Satürn" / "Sun — Saturn".
///
/// Natal harita ucu her iki adı da döndürüyor (`p1` İngilizce, `p1_tr`).
String aspectPairLabel(BuildContext context, Map<String, dynamic> a) {
  final ingilizce = Localizations.localeOf(context).languageCode == 'en';
  if (ingilizce) {
    return '${_ingilizceNoktaAdi(a['p1'])} — ${_ingilizceNoktaAdi(a['p2'])}';
  }
  final p1 = a['p1_tr'] ?? a['p1'] ?? '';
  final p2 = a['p2_tr'] ?? a['p2'] ?? '';
  return '$p1 — $p2';
}

/// Açı türü: "Kare" / "Square".
///
/// İngilizce alan kerykeion'dan küçük harfle geliyor ("square"), gösterirken
/// baş harfi büyütülür. Çıplak `toUpperCase` BİLEREK: girdi İngilizce açı
/// adı, ASCII kanıtlı (`turkce_harf_test` allowlist'i bu gerekçeyle).
String aspectKindLabel(BuildContext context, Map<String, dynamic> a) {
  final ingilizce = Localizations.localeOf(context).languageCode == 'en';
  if (!ingilizce) return (a['aspect_tr'] ?? a['aspect'] ?? '').toString();
  final ham = (a['aspect'] ?? '').toString();
  if (ham.isEmpty) return '';
  return ham[0].toUpperCase() + ham.substring(1);
}

// `localizedSign` KALDIRILDI: tek çağıran `_PersonCard`'dı, o da profile
// taşındı. Analiz aracı kullanılmayan üst düzey fonksiyonu uyarmıyor, bu
// yüzden elle temizlendi.
//
// `_AtlasRow` ve `_WheelSegment` de KALKTI: dizin satırı `ListeSatiri`
// (beş kopyanın tek varisi — başlıkta ellipsis yok, kilit tek rozet),
// görünüm seçici `GlassSegments`. Her ikisi de "aynı kavram için tek
// bileşen" kuralının bu dosyadaki borcuydu.

/// Kehanet ızgarası: Yüz Okuma · İching · BaZi · Doğum Kapısı — 2×2.
///
/// Madde 11 (Revize R6): İching + BaZi Gökyüzü'ndeki ARAÇLAR bölümünden
/// buraya taşındı. R10: sekmeli `OracleScreen` kalktı — her karo kendi
/// bağımsız sayfasını açıyor (karodan sonra sayfada aynı iki seçeneğin
/// sekme olarak tekrar çıkması kafa karıştırıyordu).
///
/// NEDEN 2×2 (tek satır değil): dört karo yan yana ~80 dp genişlik
/// bırakıyordu ve başlıklar tek satıra kırpılıp "…" alıyordu — tam da
/// ayırt edici kısım kesiliyordu (design-system §9b: başlıkta ellipsis
/// yok). İki sütunda başlık iki satıra sarar, kırpılmaz.
///
/// Yüz Okuma karosu ücretli uca **istek atmadan** kilit gösteriyor: abone
/// olmayan biri karoda kilit rozeti görür, dokununca paywall açılır, kamera
/// hiç başlamaz. Kamerayı açıp sonunda 402 almak, kullanıcıya yüzünü boşuna
/// taratmak olurdu. (Eski tam genişlik `FaceReadingEntry` kartının kuralı,
/// karo biçiminde devam ediyor.)
class _DivinationRow extends ConsumerWidget {
  const _DivinationRow();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    // Dört karo da Rytho+ (V2: İching ve BaZi de kilitlendi) — tek kapı.
    //
    // Eski hâl `abonelik.value?.active ?? false` idi ve abonelik cevabı
    // gelmeden DÖRT KARO BİRDEN kilitli çiziliyordu: ödemiş kullanıcı Atlas'ı
    // açtığında dört kilit rozeti görüp birkaç yüz ms sonra hepsinin
    // kaybolmasını izliyordu. Üçüncü hâl artık ayrı çiziliyor.
    final kapi = ref.watch(aboneHaliProvider);
    final plus = kapi == PlusHali.abone;

    Widget baslik(Widget? g) =>
        SectionHeader(l10n.atlasSectionOther, trailing: g, sagdaSabit: true);

    // Dokunuş yolu: kullanıcı kilitli karoya BASTI → fade-through, kaynak
    // `atlas_tile`, özellik katalogdan (paywall hangi karodan gelindiğini
    // bilir).
    void paywall(PlusOzellik ozellik) =>
        acPaywall(context, kaynak: PaywallKaynak.atlasKaro, ozellik: ozellik);

    void ac(Widget sayfa) => Navigator.of(context)
        .push(MaterialPageRoute(builder: (_) => sayfa));

    final karolar = [
      _DizinKarosu(
        tema: PlusOzellik.face.kartTemasi!,
        ozellik: PlusOzellik.face,
        title: l10n.faceReadingTitle,
        subtitle: l10n.faceReadingTileSubtitle,
        locked: !plus,
        onTap: () => plus
            ? startFaceReading(context, ref)
            : paywall(PlusOzellik.face),
      ),
      _DizinKarosu(
        tema: PlusOzellik.iching.kartTemasi!,
        ozellik: PlusOzellik.iching,
        title: l10n.iChing,
        subtitle: l10n.iChingSubtitle,
        locked: !plus,
        onTap: () =>
            plus ? ac(const IChingScreen()) : paywall(PlusOzellik.iching),
      ),
      _DizinKarosu(
        tema: PlusOzellik.bazi.kartTemasi!,
        ozellik: PlusOzellik.bazi,
        title: l10n.baZi,
        subtitle: l10n.baZiSubtitle,
        locked: !plus,
        onTap: () =>
            plus ? ac(const BaziScreen()) : paywall(PlusOzellik.bazi),
      ),
      // Doğum Kapısı (İ5): çekim değil kimlik katmanı — abone değilken
      // kilit rozeti, dokununca paywall (Yüz Okuma karosuyla aynı kural).
      _DizinKarosu(
        tema: PlusOzellik.birthHexagram.kartTemasi!,
        ozellik: PlusOzellik.birthHexagram,
        title: l10n.birthHexagram,
        subtitle: l10n.birthHexagramSubtitle,
        locked: !plus,
        onTap: () => plus
            ? ac(const BirthHexagramScreen())
            : paywall(PlusOzellik.birthHexagram),
      ),
    ];

    // Cevap yokken ne kilit rozeti ne de açık karo: ikisi de bir hüküm.
    // Dokunma da YOK — paywall açmak "abone değilsin" demek, sayfayı açmak
    // ise ücretli uca 402'ye koşmak olurdu.
    //
    // İskelet AYNI rayda, aynı dört karonun görünmez çiziminin üstünde
    // (`_IskeletKaro`): veri gelince ray boyu değişmez. Sabit boylu iskelet
    // (100 px) gerçek karonun 155 px'ine (1,3 ölçekte 191,8) zıplıyordu
    // (ölçüldü 2026-12-20); gösterge satırı da sabit boylu (`KartRayi`).
    // Sayfanın üst bölümleri ayrıca değişebilir (abone olmayana ücretsiz
    // harita notu) — bu kural yalnız bu rayın kendi boyunu tutar.
    if (kapi == PlusHali.bilinmiyor) {
      return KartRayi(
        duzen: KartRayiDuzeni.dizin,
        ustSatir: baslik,
        kartlar: [for (final k in karolar) _IskeletKaro(k)],
      );
    }

    // Dört karo tek rayda (2026-12-19; önce 2×2 ızgaraydı). Karolar eşit
    // boyda — uzun başlık bir karoyu uzatınca komşusu kısa kalmaz.
    return KartRayi(
      duzen: KartRayiDuzeni.dizin,
      ustSatir: baslik,
      otomatik: atlasTuru(ref, 'atlas.digerSistemler'),
      kartlar: karolar,
    );
  }
}

/// Yüklenirken karo: gerçek karo yerleşim için GÖRÜNMEZ çizilir, üstünde
/// iskelet parlar. Boy her yazı ölçeğinde ve dilde gerçek karonun boyu
/// (başlık sarması dahil); hiçbir hesap kopyalanmaz.
///
/// Görünmez karo ne dokunuş alır ne ekran okuyucuya okunur: kilit ve
/// bedel orada bir hüküm taşır, cevap yokken ikisi de söylenmez. İkisi de
/// ayrı bir sarmalayıcı istemez: sıfır saydamlık çocuğu semantik ağacından
/// düşürür (`RenderOpacity.visitChildrenForSemantics`, alfa 0) ve üstteki
/// dekorlu iskelet dokunuşu kendisi alır (Stack isabeti üstten arar).
class _IskeletKaro extends StatelessWidget {
  const _IskeletKaro(this.karo);

  final Widget karo;

  @override
  Widget build(BuildContext context) => Stack(
        children: [
          Opacity(opacity: 0, child: karo),
          // `double.infinity`: iskelet `Positioned.fill`in sıkı kısıtına
          // uyar, yani görünmez karonun boyunu alır.
          const Positioned.fill(
            child: SkeletonPanel(
              height: double.infinity,
              margin: EdgeInsets.zero,
            ),
          ),
        ],
      );
}

/// Bölüm rayının otomatik geçişi: Atlas sekmesi öndeyken, karo başına
/// okuma süresinin tabanı (karo bir başlık ve bir alt satır — en kısa
/// metin).
///
/// Üç bölümün üçü de kayar ama aynı anda biri (bkz. `KartRayi` tur
/// sahibi); bir ray başa dönünce sıra ekranda görünen sıradakine geçer.
OtomatikGecis atlasTuru(WidgetRef ref, String anahtar) => OtomatikGecis(
  anahtar: anahtar,
  etkin: ref.watch(shellTabProvider) == 1,
  bekleme: (_) => okumaSuresi(''),
);

/// Dizin karosu — `ListeSatiri` ile aynı kart kabı (dolgu, köşe, kontur,
/// `Pressable`), yalnız DİKEY: raydaki dar karoda satır düzeni sığmaz.
///
/// Atlas'ın üç bölümü de bu karoyu kullanır (eski adı `_DivinationTile`,
/// yalnız kehanet satırındaydı). Başlıkta ellipsis YOK ve satır tavanı da
/// yok (design-system §9b): karolar raydaki en uzun karonun boyunda, uzun
/// başlık sarar ve kırpılmaz. Alt yazı tekrar eden veri, kısaltma serbest.
/// Kilit tek rozet (`KilitRozeti`, küçük/animasyonsuz: dört karoda aynı
/// anda dört kıvılcım dikkat dağıtır). Bedel rozeti yalnız [ozellik]
/// verilmişse — ücretsiz karonun bedeli yok, bilinmeyen kapıda hüküm yok.
class _DizinKarosu extends StatelessWidget {
  const _DizinKarosu({
    required this.tema,
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.ozellik,
    this.locked = false,
  });

  /// Amblem ve köşe ışığı. Plus karolarında katalogdan
  /// (`PlusOzellik.kartTemasi`): karo ve katalog aynı çizimi konuşsun —
  /// emoji döneminde `☯` ile `☯️` ayrışması ölçülmüştü.
  final KartTemasi tema;
  final PlusOzellik? ozellik;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final bool locked;

  @override
  Widget build(BuildContext context) {
    final ozellik = this.ozellik;
    return Pressable(
      onTap: onTap,
      child: Container(
        // Kalkık yüzey: `GlassPanel` ile aynı degrade ve gölge (2026-12-20)
        // — karo kartın bir türü, ayrı bir ton taşımasın. Kontur temanın
        // renginde; gölge nötr: yan yana dokuz renkli gölge rafı
        // boyardı, ışık yalnız köşede kalsın.
        decoration: BoxDecoration(
          gradient: RythoColors.yuzeyDegrade,
          borderRadius: BorderRadius.circular(RythoRadius.card),
          border: Border.all(color: tema.renk.withValues(alpha: 0.35)),
          boxShadow: const [RythoColors.kartGolgesi],
        ),
        // Köşe ışığı yuvarlak köşeden taşmasın.
        clipBehavior: Clip.antiAlias,
        child: Stack(
          fit: StackFit.passthrough,
          children: [
            Positioned.fill(
              child: KoseIsigi(renk: tema.renk, ikinciRenk: tema.ikinciRenk),
            ),
            Padding(
              padding: const EdgeInsets.all(RythoSpace.md),
              child: _karoIcerigi(ozellik),
            ),
          ],
        ),
      ),
    );
  }

  Widget _karoIcerigi(PlusOzellik? ozellik) => Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                KartAmblemi(tema),
                const SizedBox(width: RythoSpace.xs),
                // Bedel ve kilit ESNEK alanda, sağa yaslı ve sarabilir:
                // 56 pt'lik amblemin yanında dar karoda (360 dp'de iç
                // genişlik 118) "5 kredi" + kilit tek satıra sığmıyordu
                // (inceleme 2026-12-20: 8 px; EN 21 px taşma). Sığmayınca
                // kilit bedelin altına iner, karo taşmaz.
                Expanded(
                  child: Wrap(
                    alignment: WrapAlignment.end,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: RythoSpace.xs,
                    runSpacing: RythoSpace.xs,
                    children: [
                      // Bedel karoda (D7): harcamadan önce, kilitli-kilitsiz
                      // fark etmeksizin. Cüzdan bilinmiyorsa rozet susar.
                      if (ozellik != null) BedelRozeti(ozellik, kucuk: true),
                      // Ekran okuyucu "kilit" değil ürünün adını duyar.
                      if (locked)
                        Semantics(
                          label: kPlusAdi,
                          child: const KilitRozeti(kucuk: true),
                        ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: RythoSpace.sm),
            Text(title, style: RythoType.cardTitle),
            const SizedBox(height: RythoSpace.xxs),
            Text(
              subtitle,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: RythoType.caption),
        ]);
}
