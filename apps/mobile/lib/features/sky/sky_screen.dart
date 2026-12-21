import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/discovery.dart';
import '../../core/motivation.dart';
import '../../core/providers.dart';
import '../../core/sound.dart';
import '../../core/birth_record.dart' show BirthRecord;
import '../../core/oturum.dart' show oturumIstemiProvider;
import '../../core/plus_teklif.dart'
    show
        YurutmeSonucu,
        kTeklifGecikmesi,
        oturumIsteminiYurut,
        plusHapGorunurProvider;
import '../../core/subscription.dart'
    show abonelikDurumunuOku, subscriptionProvider;
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/atlas_widgets.dart';
import '../../widgets/common.dart';
import '../../widgets/glass.dart';
import '../../widgets/kart_rayi.dart';
import '../../widgets/kart_temasi.dart';
import '../../widgets/motion.dart';
import '../../widgets/nebula_widgets.dart';
import '../../widgets/reading_card.dart';
import '../../widgets/rytho_ikon.dart';
import '../../widgets/star_burst.dart';
import '../../widgets/token_chip.dart';
import '../shell/app_shell.dart' show shellTabProvider;
import '../paywall/ozellik_katalogu.dart';
import '../paywall/plus_davet.dart' show PlusUstHap;
import '../paywall/plus_locked_card.dart';
import 'calendar_strip.dart';
import 'sign_story_screen.dart';
import '../../widgets/basis_sheet.dart';
import '../../theme/rytho_glyphs.dart'
    show kExtraPointGlyphs, kPlanetTextGlyphs;
import '../chat/chat_screen.dart';
import '../../core/api.dart' show apiProvider, friendlyError;
import '../profile/diary_screen.dart' show DiaryScreen;
import '../../core/notifications.dart' show pendingNotificationProvider;
import '../../l10n/app_localizations.dart';

/// Ana ekranın ÖN-ÇEKECEĞİ burç anahtarları (P2-2).
///
/// Dönen liste bilerek **tek elemanlı**: yalnız kullanıcının kendi burcu.
/// Halkada o burç zaten en başta duruyor (aşağıdaki `signOrder`) ve
/// kullanıcının kendi burcu, hakkında bir şey ÖLÇÜLEBİLEN tek burç —
/// dokunma dağılımı ölçülmedi, o yüzden "çoğu dokunuş buraya" diye bir
/// gerekçe YAZILMIYOR. Kalanlar dokunulunca çekilir.
///
/// ⚠️ On iki burcu birden ön-çekmek on iki PARALEL LLM tetiği demek olurdu.
/// Yorum sunucuda dönem başına burç başına bir kez üretiliyor; soğuk
/// önbellekte on iki eşzamanlı çağrı hem kotayı hem maliyeti bir kullanıcının
/// tek açılışına yıkar. Kalan on bir burç dokunulduğunda çekilir.
///
/// Burç bilinmiyorsa (profilde `sunSign` yok, doğum verisi eksik) liste BOŞ:
/// hesaplanmamış bir şey için istek atılmaz.
List<String> onCekilecekBurclar(int kullaniciBurcIndeksi) =>
    kullaniciBurcIndeksi < 0 || kullaniciBurcIndeksi >= kSignKeys.length
        ? const []
        : [kSignKeys[kullaniciBurcIndeksi]];

/// Keşif halkasındaki dilim sayısı — "1/3" etiketinin paydası.
const int kKesifDilimi = 3;

/// Oturum isteminin (tanıtım, bildirim izni, Rytho+ daveti) Gökyüzü'nde
/// açılabileceği ekran — SAF karar, bekçisi tablo (`plus_davet_test`).
///
/// * [sekme] 0: başka sekmedeyken açılan teklif kullanıcının baktığı şeyin
///   önüne, bağlamsız düşerdi.
/// * [rotaOnde]: üstte hikâye, sohbet ya da başka bir sayfa varken teklif o
///   sayfanın ÜSTÜNE açılırdı.
/// * [kapi] bilinmiyor değil: abonelik okunmadan kilit kartının yerinde
///   iskelet duruyor — kullanıcı henüz hiçbir değer görmedi.
/// * [gunluk] veri dalında: yüklenirken ya da hatadayken de aynı gerekçe.
bool teklifEkraniUygun({
  required int sekme,
  required bool rotaOnde,
  required PlusHali kapi,
  required AsyncValue<Object?> gunluk,
}) =>
    sekme == 0 &&
    rotaOnde &&
    kapi != PlusHali.bilinmiyor &&
    gunluk.hasValue &&
    !gunluk.hasError;

/// GÖKYÜZÜ — **bugün** ekranı.
///
/// ## Omurga (D5, yukarıdan aşağıya)
///
/// 1. Başlık: avatar · selam + ad · bakiye hapı.
/// 2. Burç şeridi — hikâye halkası, dokunma tam ekran okuyucu açar.
/// 3. TEK "Bugün" başlığı: tarih · keşif halkası (n/3) · seri rozeti.
/// 4. Takvim şeridi (önündeki 30 gün).
/// 5. Sinyaller — alt etiket, bölüm başlığı DEĞİL.
/// 6. Kişiye özel okuma ya da kilit kartı.
/// 7. "Günlüğüm · Bugünü not et" satırı.
///
/// ## Neden bu sıra
///
/// Önceki hâlde "bugün" ÜÇ kez başlık oluyordu: sinyaller bölümünün kendi
/// `SectionHeader`ı ("Bugün gökyüzünde senin için"), içgörü başlığı
/// ("Bugünün İçgörüsü") ve her ikisinin sağındaki tarih. Aynı sayfada üç
/// "bugün" okuyan kullanıcı sayfayı üç ayrı bölüm sanıyordu; oysa hepsi
/// aynı günün anlatısı. Artık tek başlık var ve altındaki her şey (takvim,
/// sinyaller, okuma) onun gövdesi. Sinyallerin kendi etiketi kaldı ama
/// başlık rolünden alt etiket rolüne indi.
///
/// Günlük düğmesi BAŞLIKTA, sağ üstte. K7 (2026-10-10) onu okumanın altına
/// indirmişti; cihazda ölçüldü (2026-10-14): satır ekranın çok altında
/// kalıyor ve görünmüyordu. Sahip kararıyla geri alındı; ikon-tek düğmenin
/// "neye gittiği" sorunu etiket ve ipucuyla çözüldü (bkz. `_Header`).
///
/// ## Önceki yeniden kurgu (R3)
///
/// * **Burç yorumu** → hikâye okuyucusu ([SignStoryScreen]).
/// * **Gökyüzü çarkı** → Atlas. Akışta tek satırlık özet kaldı.
/// * **Tanıtım bandı** → silindi. Satış mesajı [PlusLockedCard]'da.
class SkyScreen extends ConsumerStatefulWidget {
  const SkyScreen({super.key});

  @override
  ConsumerState<SkyScreen> createState() => _SkyScreenState();
}

class _SkyScreenState extends ConsumerState<SkyScreen> {
  int? _selectedSign;
  bool _streakTouched = false;

  /// Oturum isteminin (tanıtım / bildirim izni / Rytho+ daveti) işlendiği
  /// ya da planlandığı oturum. Yeni oturum (≥30 dk arka plan) bunu geride
  /// bırakır ve istem yeniden değerlendirilir; ertelenen istem `null`a
  /// döner ki aynı oturumda bir daha denensin.
  int? _isleneOturum;

  /// İstem ilk değerden [kTeklifGecikmesi] sonra çalışır; ekran söküldüğünde
  /// iptal edilir.
  Timer? _istemZamanlayici;

  /// Günlük kapı VERİ dalına en az bir kez ulaştı: "ilk değer ekranda".
  /// Yükleme ya da hata dalındayken istem açılmaz — kullanıcı henüz hiçbir
  /// şey görmedi.
  bool _ilkDegerGoruldu = false;

  /// Seri BU oturumda büyüdüyse yeni sayı (R12-C1) — rozet vurgusu bir kez
  /// oynar. Null: kutlanacak bir şey yok.
  int? _streakYeni;

  /// Keşif halkası BU oturumda 3/3'e ulaştı (OB4) — yıldız patlaması bir
  /// kez oynar.
  bool _kesifKutlama = false;

  /// Hikâyesi ön-çekilmiş burç indeksi (P2-2). Bu ekran profilin her
  /// yayınında yeniden çiziliyor; bayrak olmasa aynı istek her karede
  /// yeniden kurulurdu.
  int? _onCekilenBurc;

  /// Kullanıcının kendi burcunun hikâyesini ekran açılırken ister (P2-2).
  ///
  /// ÖLÇÜLEN kusur: halka ana ekranda istek BİLE atmıyordu. [ZodiacChip] düz
  /// bir `StatelessWidget` ve gövdesinde tek `ref.watch` yok; istek ancak
  /// [SignStoryScreen] inşa edilince doğuyor. Yani halkaya dokunurken
  /// görülen bekleyiş "yavaş yükleme" değil, HİÇ BAŞLAMAMIŞ bir yüklemeydi.
  ///
  /// İstek `build` içinden değil kare SONUNDAN kurulur: sağlayıcıyı çizim
  /// sırasında kurmak bir yan etki ve bu ekran sık yeniden çiziliyor.
  /// Sağlayıcı auto-dispose DEĞİL (Riverpod varsayılanı), yani bir kez
  /// kurulması yeter — hikâye ekranı açıldığında yanıt önbellekte hazır.
  ///
  /// ⚠️ Aynı sebeple önbelleğe YALNIZ BAŞARI konur: auto-dispose olmayan bir
  /// sağlayıcıda, kimsenin görmediği bir hata oturum boyunca kalır
  /// (CLAUDE.md §5). Ön-çekme düşerse izini siler; yoksa kullanıcı halkaya
  /// dokunduğunda hikâye ekranı İSTEK ATMADAN hata kartı çizerdi — oysa
  /// ön-çekme olmasaydı o dokunuş taze bir istek atardı, yani hızlandırmak
  /// için eklenen şey tek başına bir gerileme olurdu. Döngü riski yok:
  /// [_onCekilenBurc] ön-çekmeyi burç başına bir kez kuruyor ve dinleyicisi
  /// olmayan bir sağlayıcı geçersizleştirildiğinde kendiliğinden koşmaz.
  void _onCekBurcHikayesi(int burcIndeksi) {
    if (_onCekilenBurc == burcIndeksi) return;
    final anahtarlar = onCekilecekBurclar(burcIndeksi);
    if (anahtarlar.isEmpty) return;
    _onCekilenBurc = burcIndeksi;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      for (final anahtar in anahtarlar) {
        ref.read(signHoroscopeProvider(anahtar).future).then((_) {},
            onError: (Object _) {
          if (!mounted) return;
          ref.invalidate(signHoroscopeProvider(anahtar));
        });
      }
    });
  }

  String _greeting(AppLocalizations l10n) {
    final hour = DateTime.now().hour;
    if (hour >= 5 && hour < 12) return l10n.greetingMorning;
    if (hour >= 12 && hour < 18) return l10n.greetingDay;
    if (hour >= 18 && hour < 23) return l10n.greetingEvening;
    return l10n.greetingNight;
  }

  /// Günlük seri: profil geldiğinde bir kez işlenir.
  ///
  /// R12-C1: dönen sayı artık atılmıyor — seri BÜYÜDÜYSE rozet vurgusu +
  /// mini yıldız patlaması + ses. Sıfırlanma (5→1) kutlanmaz; bugünkü
  /// ikinci açılış aynı sayıyı döndürür ve sessiz kalır.
  void _touchStreak(Map<String, dynamic> profile) {
    if (_streakTouched) return;
    _streakTouched = true;
    // OB4: günün gökyüzünü açmak keşif halkasının ilk dilimi.
    ref.read(discoveryProvider.notifier).mark(DiscoveryTask.daily);
    final onceki = (profile['streakCount'] as num?)?.toInt() ?? 0;
    DailyStreak.touch(profile).then<void>((yeni) {
      if (!mounted || yeni <= onceki) return;
      SoundFx.streak();
      setState(() => _streakYeni = yeni);
    }).catchError((_) {});
  }

  /// Oturum istemi: tanıtım paywall'ı, bildirim izni ya da Rytho+ daveti —
  /// oturum başına EN ÇOK biri, kullanıcı ilk değerini gördükten sonra.
  ///
  /// Neyin açılacağına `core/plus_teklif.dart` karar verir (sıra, kadans,
  /// kitle, hesap başına kayıt); bu ekran yalnız ZAMANI ve EKRAN şartını
  /// verir. Tanıtım hesap (uid) başına bir kez, yalnız ücretsiz kitleye.
  ///
  /// Neden ilk değerden SONRA: onboarding biter bitmez satış sayfası
  /// göstermek erken terk oranını artırıyor; hiç göstermemek ise kilitli
  /// karta dokunmayan kullanıcıya Rytho+'ın varlığını hiç duyurmuyor. Bu
  /// yüzden tetikleyici, günlük kapının veri dalına gelmesidir (kilitli
  /// kart da değer anlatır).
  ///
  /// Neden [kTeklifGecikmesi] beklenir: kullanıcı ekranı bir an görsün;
  /// o arada başka bir rota açılırsa (hikâye, bildirim niyeti) istem
  /// sayaç yakmadan ertelenir.
  void _istemiPlanla() {
    final oturum = ref.read(oturumIstemiProvider).oturum;
    if (_isleneOturum == oturum || !_ilkDegerGoruldu) return;
    _isleneOturum = oturum;
    _istemZamanlayici?.cancel();
    _istemZamanlayici = Timer(kTeklifGecikmesi, () async {
      if (!mounted) return;
      final sonuc = await oturumIsteminiYurut(
        context: context,
        ref: ref,
        oturum: oturum,
        ekranUygun: _ekranUygun,
        tazeOku: () => abonelikDurumunuOku(ref.read(apiProvider)),
      );
      if (sonuc == YurutmeSonucu.ertelendi &&
          mounted &&
          _isleneOturum == oturum) {
        _isleneOturum = null;
      }
    });
  }

  /// İstemin açılabileceği EKRAN — karar [teklifEkraniUygun]'da, burada
  /// yalnız o anki değerler okunur. Kök değişimi (giriş, onboarding) bu
  /// ekranı söker; o yüzden ayrı bir bütçe kalemi gerekmez.
  bool _ekranUygun() {
    if (!mounted) return false;
    return teklifEkraniUygun(
      sekme: ref.read(shellTabProvider),
      rotaOnde: ModalRoute.of(context)?.isCurrent ?? true,
      kapi: ref.read(raporKapisiProvider),
      gunluk: ref.read(dailyReadingProvider),
    );
  }

  @override
  void dispose() {
    _istemZamanlayici?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final daily = ref.watch(dailyReadingProvider);
    // ÜÇ DURUMLU kapı (P2): `daily`nin `null`ı artık YALNIZ "abone değil"
    // demek. "Henüz bilmiyorum" hâli AYRI çizilir — kilit değil iskelet.
    final plusKapisi = ref.watch(raporKapisiProvider);
    final profile = ref.watch(profileProvider).value ?? {};
    if (profile.isNotEmpty) _touchStreak(profile);

    // OB4: 3/3 kutlaması — günde bir (bayrak notifier'da). Ses + snackbar
    // burada, halka üstündeki yıldız patlaması _kesifKutlama ile çizimde.
    final kesif = ref.watch(discoveryProvider);
    ref.listen(discoveryProvider, (once, simdi) {
      if (!simdi.justCompleted || _kesifKutlama) return;
      ref.read(discoveryProvider.notifier).ackCelebration();
      // Kutlama snackbar'ı çıkan oturumda Rytho+ daveti atlanır: sevinç
      // anının hemen ardından satış cümlesi gelmesin.
      ref.read(oturumIstemiProvider.notifier).kutlama();
      setState(() => _kesifKutlama = true);
      SoundFx.success();
      ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.discoveryComplete)));
    });

    // Yeni oturum (≥30 dk arka plan) ya da Gökyüzü sekmesine dönüş: istem
    // yeniden değerlendirilir. Planlama dinleyici geri çağrısında — build
    // sırasında sağlayıcıya dokunmaz.
    ref.listen<int>(oturumIstemiProvider.select((b) => b.oturum),
        (_, _) => _istemiPlanla());
    ref.listen<int>(shellTabProvider, (_, sekme) {
      if (sekme == 0) _istemiPlanla();
    });

    final sunSign = profile['sunSign'] as String?;
    final userSignIndex = signIndexOf(sunSign);
    // Y1: saatsiz doğumda Ay ve Yükselen ölçülmedi; kilit kartı onları
    // vaat etmez.
    final saatBiliniyor = BirthRecord.fromProfile(profile).time != null;
    _onCekBurcHikayesi(userSignIndex);
    final selected = _selectedSign ?? (userSignIndex >= 0 ? userSignIndex : 0);
    final streak = (profile['streakCount'] as num?)?.toInt() ?? 0;

    // Burç şeridi: kullanıcının burcu önde, kalanı sırayla.
    final signOrder = [
      if (userSignIndex >= 0) userSignIndex,
      for (var i = 0; i < 12; i++)
        if (i != userSignIndex) i,
    ];

    return Scaffold(
      backgroundColor: Colors.transparent,
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          color: RythoColors.magenta,
          backgroundColor: RythoColors.inkLight,
          onRefresh: () async {
            // BEKLENİR: `invalidate` anında dönüyordu, dolayısıyla halka
            // hemen kayboluyor ve kullanıcı "olmadı" sanıp arka arkaya
            // çekiyordu — her çekiş dört isteği yeniden ateşliyordu.
            // Beklemek hem dürüst geri bildirim hem istek selinin freni.
            await Future.wait([
              // signalsProvider bu kaynaktan türetiliyor; kaynak tazelenir.
              ref.refresh(signalsDataProvider.future),
              ref.refresh(dailyReadingProvider.future),
              // Abonelik durumu da tazelensin: satın alma sonrası webhook
              // sunucuya islenene kadar kisa bir gecikme olabiliyor.
              ref.refresh(subscriptionProvider.future),
              // Takvim şeridi de tazelensin: sunucu penceresi gün dönümünde
              // kayıyor ve abonelik değişince kilit satırları açılıyor.
              ref.refresh(transitCalendarProvider.future),
            ]).catchError((_) => const <Object?>[]);
          },
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.only(bottom: RythoSpace.dockClearance),
            children: [
              const SizedBox(height: RythoSpace.sm),
              // Kademeli giriş tek yoldan: `RythoReveal(index:)`. Eski
              // `next()` sayacı yedi kopyanın yedincisiydi ve hareket
              // azaltmayı okumuyordu.
              RythoReveal(
                index: 0,
                slide: 0.08,
                child: _Header(
                  greeting: _greeting(l10n),
                  name: profile['displayName'] ?? l10n.defaultUserName,
                  photoUrl: profile['photoUrl'],
                  onAvatarTap: () =>
                      ref.read(shellTabProvider.notifier).state = 3,
                ),
              ),
              const SizedBox(height: RythoSpace.lg),

              // Burç şeridi — HİKÂYE halkası. Dokunma tam ekran okuyucu açar.
              // Yeri SABİT: her zaman başlığın hemen altında, sosyal medya
              // durum çubuğu gibi. Hiçbir bölüm (sinyaller dahil) bunu aşağı
              // itmez — R2-S6'da bir kez itilmişti, geri alındı.
              //
              // Eskiden bu şerit bir "seçici"ydi: dokunulunca 200 px aşağıdaki
              // bölümün metni değişiyordu, arada da alakasız bir tanıtım bandı
              // duruyordu. Görünüşü hikâye, davranışı sekme filtresiydi.
              RythoReveal(
                index: 1,
                slide: 0.08,
                child: SizedBox(
                  height: 78,
                  child: ListView.separated(
                    scrollDirection: Axis.horizontal,
                    padding: const EdgeInsets.symmetric(
                        horizontal: RythoSpace.lg),
                    itemCount: signOrder.length,
                    separatorBuilder: (_, _) =>
                        const SizedBox(width: RythoSpace.md),
                    itemBuilder: (_, i) => ZodiacChip(
                      signIndex: signOrder[i],
                      selected: signOrder[i] == selected,
                      onTap: () => _openStory(signOrder, i),
                    ),
                  ),
                ),
              ),

              // ---------- TEK "BUGÜN" BAŞLIĞI ----------
              // Altındaki takvim, sinyaller ve okuma bu başlığın gövdesi.
              // Seri rozeti ve keşif halkası burada: motivasyon sinyaller,
              // seri yan ürün — "neden her gün açayım"ın cevabı artık rozet
              // değil, gökyüzünün bugün söyledikleri.
              RythoReveal(
                index: 2,
                slide: 0,
                child: SectionHeader(
                  l10n.todaysInsight,
                  // `SectionHeader`'ın ek bilgisi kendi içinde de esnemeliydi:
                  // tarih + keşif halkası + seri rozeti esnemeyen bir `Row`du
                  // ve üçü birden dar ekranda kendi satırından taşıyordu.
                  // `Wrap` gerektiğinde rozetleri alt satıra indirir.
                  trailing: Wrap(
                      spacing: RythoSpace.sm,
                      runSpacing: RythoSpace.xs,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Text(
                          // Tarih biçimi de dile bağlı: sabit 'tr_TR'
                          // İngilizce arayüzde Türkçe ay adı gösteriyordu.
                          // Mono değil caption: bu bir tarih cümlesi, bir
                          // derece değeri değil.
                          DateFormat(
                                  'd MMMM',
                                  Localizations.localeOf(context)
                                      .toLanguageTag())
                              .format(DateTime.now()),
                          style: RythoType.caption,
                        ),
                        _DiscoveryRing(state: kesif, celebrate: _kesifKutlama),
                        _StreakRozet(streak: streak, celebrate: _streakYeni),
                      ]),
                ),
              ),

              // Takvim şeridi (R5-6) — "Önündeki 30 gün". Ücretsiz hesapta
              // da görünür: tarih ve tema gerçek, kilitli olan yalnız okuma.
              // Yükleme/hata/boş hâllerini kendi içinde ayırır (AsyncBolum).
              const RythoReveal(
                index: 3,
                slide: 0.08,
                child: CalendarStrip(),
              ),

              // ---------- SİNYALLER (R2-S3) ----------
              // "Rytho bugün senin için fark etti": sorulmadan konuşan
              // astrolog. Boş veri bölümü gizler; hata ARTIK gizlenmez —
              // kart + tekrar dene (G1).
              const RythoReveal(index: 4, child: _SignalsSection()),

              // ---------- KİŞİYE ÖZEL OKUMA ----------
              // Genel burç kartı BURADAN KALKTI (R3-2, cihaz bulgusu):
              // hikâye halkasındaki metnin aynısıydı — aynı sayfada iki kez
              // durması "tekrarlı bilgi" şikayetinin kaynağıydı. Genel yorum
              // artık YALNIZ halkada; içgörü başlığı kişiye özel okumanın.
              //
              // Rytho+: kişiye özel okuma. Abone değilse istek atılmaz;
              // kilitli kart gösterilir ve paywall ancak dokununca açılır.
              //
              // Abonelik cevabı GELMEDEN kilit kartı çizmek, parasını ödemiş
              // kullanıcıya her açılışta "abone değilsin" demekti. İskelet
              // okumanın HACMİNİ gösterir, hükmünü vermez — ne kilit ne
              // içerik. Tersi de yapılmadı: "yükleniyorsa abone varsay"
              // abone olmayana bir an kilitsiz kart gösterirdi.
              if (plusKapisi == PlusHali.bilinmiyor)
                const SkeletonPanel(height: 132)
              else
                daily.when(
                  loading: () => const Padding(
                    padding: EdgeInsets.all(RythoSpace.xl),
                    child: Center(child: AstrolabeSpinner()),
                  ),
                  error: (e, _) => Padding(
                    padding:
                        const EdgeInsets.symmetric(horizontal: RythoSpace.lg),
                    child: ErrorCard(
                      message: friendlyError(e, l10n),
                      onRetry: () => ref.invalidate(dailyReadingProvider),
                    ),
                  ),
                  data: (data) {
                    // Kullanıcı ilk değerini gördü (kilitli kart da değer
                    // anlatır): oturum istemi buradan planlanır — eskiden
                    // genel burç kartındaydı, kart kalktı (R3-2). Planlama
                    // kare SONUNDA: build içinden zamanlayıcı kurulmaz.
                    if (!_ilkDegerGoruldu) {
                      _ilkDegerGoruldu = true;
                      WidgetsBinding.instance.addPostFrameCallback((_) {
                        if (mounted) _istemiPlanla();
                      });
                    }
                    return data == null
                        ? PlusLockedCard(
                            // Katalog üyesi: emoji buradan gelir ve
                            // paywall hangi özellikten açıldığını bilir.
                            ozellik: PlusOzellik.daily,
                            title: l10n.personalReadingLocked,
                            description: userSignIndex < 0
                                ? l10n.personalReadingLockedBody
                                : saatBiliniyor
                                    ? l10n.personalReadingLockedBodyWithSign(
                                        signDisplayName(l10n, userSignIndex))
                                    : l10n
                                        .personalReadingLockedBodyWithSignNoTime(
                                            signDisplayName(
                                                l10n, userSignIndex)),
                          )
                        : _KisiselOkuma(data: data);
                  },
                ),

            ],
          ),
        ),
      ),
    );
  }

  /// Burç hikâyesini tam ekran açar.
  void _openStory(List<int> order, int index) {
    if (index < 0) return;
    Navigator.of(context).push(MaterialPageRoute(
      builder: (_) => SignStoryScreen(order: order, initialIndex: index),
      fullscreenDialog: true,
    ));
  }
}

/// Abonenin kişiye özel okuması: giriş + tek atış altın parıltı.
///
/// Parıltı DÖNGÜ DEĞİL (bir kez süpürür) ve hareket azaltmada hiç
/// kurulmaz; giriş `RythoReveal`den gelir — eski zincir çıplak süreli ve
/// kapısızdı.
class _KisiselOkuma extends StatelessWidget {
  const _KisiselOkuma({required this.data});

  final Map<String, dynamic> data;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    // Sunucu burç adını Türkçe döndürüyor; ekrana ham basmak İngilizce
    // arayüzde "Oğlak" yazdırıyordu.
    final gunes = localizedSignName(l10n, data['sun_sign'] as String?);
    final ay = localizedSignName(l10n, data['moon_sign'] as String?);
    final yukselen = localizedSignName(l10n, data['ascendant'] as String?);
    final parcalar = <String>[
      if (gunes.isNotEmpty) '☀️ $gunes',
      if (ay.isNotEmpty) '🌙 $ay',
      if (yukselen.isNotEmpty) '⬆️ $yukselen',
    ];
    final kart = ReadingCard(
      label: parcalar.join(' · '),
      title: l10n.personalReadingTitle,
      body: data['reading'] ?? '',
      glow: true,
    );
    return RythoReveal(
      index: 0,
      child: reduceMotion(context)
          ? kart
          : kart.animate().shimmer(
              delay: RythoMotion.slow,
              duration: RythoMotion.sweep,
              color: RythoColors.gold.withValues(alpha: 0.12)),
    );
  }
}

/// Seri rozeti + kutlama (R12-C1, R2-S3'te başlıktan bölüm başlığına indi).
///
/// Kutlama sahnesi `Kutlama`da (tek tanım); profildeki sayı Firestore
/// turundan henüz dönmediyse yeni sayı [celebrate]'ten gösterilir —
/// kullanıcı artışı ANINDA görür. Anahtar yeni sayıyı taşır: aynı oturumda
/// ikinci artış da kutlanır.
class _StreakRozet extends StatelessWidget {
  const _StreakRozet({required this.streak, this.celebrate});

  final int streak;

  /// Seri bu oturumda büyüdüyse yeni sayı. Null: vurgu yok.
  final int? celebrate;

  @override
  Widget build(BuildContext context) {
    return Kutlama(
      key: ValueKey('seri-${celebrate ?? 0}'),
      celebrate: celebrate != null,
      child: StreakBadge(count: celebrate ?? streak),
    );
  }
}

/// Günlük keşif halkası (OB4) — üç dilim: gökyüzü · sohbet · çevre.
///
/// Dolmuş dilim altın, boş dilim cam çizgisi; yanında "n/3" sayacı —
/// halka tek başına "kaçta kaç" sorusunu yalnız gören göze cevaplıyordu,
/// sayı ekran okuyucuya da söylüyor. 3/3'te bir kez yıldız patlamasıyla
/// kutlanır ([celebrate]; ses ve snackbar SkyScreen'de). Cihaz-yerel bir
/// ritüel göstergesidir; dokunulmaz, yalnız anlatır (Tooltip).
class _DiscoveryRing extends StatelessWidget {
  const _DiscoveryRing({required this.state, this.celebrate = false});

  final DiscoveryState state;
  final bool celebrate;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final dolu = [
      for (var i = 0; i < kKesifDilimi; i++)
        if (state.mask & (1 << i) != 0) i,
    ].length;
    final halka = SizedBox(
      width: 26,
      height: 26,
      child: CustomPaint(
        painter: _DiscoveryRingPainter(
          mask: state.mask,
          done: RythoColors.goldBright,
          empty: RythoColors.glassStroke,
        ),
        child: state.complete
            ? Center(
                child: Text('✦',
                    style: RythoText.glyph(9, color: RythoColors.goldBright)))
            : null,
      ),
    );
    return Tooltip(
      message: l10n.discoveryRingTooltip,
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Kutlama(
          key: const ValueKey('kesif-33'),
          celebrate: celebrate,
          child: halka,
        ),
        const SizedBox(width: RythoSpace.xs),
        Text('$dolu/$kKesifDilimi', style: RythoType.caption),
      ]),
    );
  }
}

class _DiscoveryRingPainter extends CustomPainter {
  const _DiscoveryRingPainter(
      {required this.mask, required this.done, required this.empty});

  final int mask;
  final Color done;
  final Color empty;

  @override
  void paint(Canvas canvas, Size size) {
    final merkez = Offset(size.width / 2, size.height / 2);
    final yaricap = size.width / 2 - 2;
    const dilim = 2 * math.pi / 3;
    const bosluk = 0.30; // radyan — dilimler ayrışsın
    for (var i = 0; i < 3; i++) {
      final boya = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.6
        ..strokeCap = StrokeCap.round
        ..color = (mask & (1 << i)) != 0 ? done : empty;
      canvas.drawArc(
        Rect.fromCircle(center: merkez, radius: yaricap),
        -math.pi / 2 + i * dilim + bosluk / 2,
        dilim - bosluk,
        false,
        boya,
      );
    }
  }

  @override
  bool shouldRepaint(_DiscoveryRingPainter old) =>
      old.mask != mask || old.done != done || old.empty != empty;
}

/// Üst şerit: degrade halkalı avatar + selamlama + (teklif kitlesine)
/// "✦ Rytho+" hapı + bakiye hapı + günlük düğmesi.
///
/// Rytho+ hapı yalnız teklif kitlesinde (deneme, ücretsiz, eski abone) ve
/// kredi hapının SOLUNDA; o kitlede kredi hapı `compact`. Abone ve
/// "bilinmiyor" için başlık bugünküyle BİREBİR aynı — aboneye satış hapı,
/// bilinmezken de bir şey çizilmez (bekçi: `plus_davet_test`).
///
/// ÇERÇEVESİZ (sahip, 2026-12-21): 2026-12-20'nin karşılama KARTI ekranın
/// üst ~220 pt'sini kaplıyordu ve sahip "fazla alan kaplıyor, çerçeveli
/// kart" dedi — uygulama başlıkları zeminin üstünde çerçevesiz durur. Aynı
/// içerik tek satırda: solda avatar, ortada selam + ad + hesap hapları,
/// sağda günlük. 12-20'nin itirazı ("dar ve sıkışık": ad 18 px'e kısılıp
/// tek satıra sıkıştırılıyordu) geri gelmesin diye ad 24 px, iki satıra
/// kadar sarar; haplar adın ALTINDA kendi satırında kalır.
///
/// Günlük düğmesi BURADA (K7 cihazda geri alındı, 2026-10-14): okumanın
/// altındaki satır ekranın çok altında kalıyor ve görünmüyordu — sahip
/// kendi cihazında ölçtü. Sağ üst köşe ekranın hiç kaymayan noktası.
/// 2026-12-21'den beri altın halkalı ve ADIYLA ([_GunlukDugmesi]): sahip
/// "günlük biraz daha öne çıkarılabilir" dedi; ikon-tek cam kare kartın
/// ışığında kayboluyordu.
class _Header extends ConsumerWidget {
  const _Header({
    required this.greeting,
    required this.name,
    required this.photoUrl,
    required this.onAvatarTap,
  });

  final String greeting;
  final String name;
  final String? photoUrl;

  /// Avatara dokunuş — Profil sekmesine geçiş (U1).
  final VoidCallback onAvatarTap;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final hapVar = ref.watch(plusHapGorunurProvider);
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: RythoSpace.lg),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Avatar dokunulabilir (U1): Profil sekmesine götürür — en
          // tanıdık desen (üstteki avatar = profil kapısı). İkon-tek
          // yüzey: ekran okuyucu sekmenin adını duyar.
          Pressable(
            onTap: onAvatarTap,
            semanticLabel: l10n.tabProfile,
            child: Container(
              padding: const EdgeInsets.all(RythoSpace.xxs),
              decoration: const BoxDecoration(
                shape: BoxShape.circle,
                gradient: RythoColors.primaryGradient,
              ),
              child: CircleAvatar(
                radius: _kAvatarYaricapi,
                backgroundColor: RythoColors.inkLight,
                backgroundImage:
                    photoUrl != null ? NetworkImage(photoUrl!) : null,
                child: photoUrl == null
                    ? Text('☽', style: RythoText.display(20))
                    : null,
              ),
            ),
          ),
          const SizedBox(width: RythoSpace.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(greeting, style: RythoType.caption),
                Text(name,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: RythoText.display(24, w: FontWeight.w600)),
                const SizedBox(height: RythoSpace.sm),
                // Hesap durumu kendi satırında. `Wrap`: büyük yazı
                // ölçeğinde iki hap yan yana sığmazsa alt satıra geçer.
                Wrap(
                  spacing: RythoSpace.sm,
                  runSpacing: RythoSpace.xs,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    if (hapVar) const PlusUstHap(),
                    // Bakiye hapı (U1): ekonomi ana ekranda her an
                    // görünür; dokununca mağaza açılır.
                    const TokenChip(),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(width: RythoSpace.sm),
          const _GunlukDugmesi(),
        ],
      ),
    );
  }
}

/// Avatarın yarıçapı: halkayla 52 pt — selam + ad satırlarının boyu.
const double _kAvatarYaricapi = 24;

/// Günlük düğmesinin dairesi: 44'lük dokunma tabanının üstünde.
const double _kGunlukDugmesi = 48;

/// Günlüğün kapısı: altın halkalı daire + altında adı.
///
/// NEDEN adıyla: K7'nin asıl itirazı "neye gittiği belli değil"di
/// (2026-10-14) ve o gün etiketle (`Tooltip` + `semanticLabel`) çözülmüştü —
/// ama ipucu yalnız uzun basışta görünür. Hikâye halkası gibi altına
/// yazılan ad, düğmeyi ilk bakışta okunur yapıyor. Altın, uygulamada
/// "senin için ayrılmış" vurgusu (bugünün tarihi, seri rozeti) — günlük
/// kullanıcının kendi yazdığı tek yüzey.
///
/// Ad tek satır ve kendi genişliğinde: 1,3 yazı ölçeğinde "My Journal"
/// ~80 pt; adın sütunu `Expanded` olduğu için daralan ad olur, düğme değil.
class _GunlukDugmesi extends StatelessWidget {
  const _GunlukDugmesi();

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Tooltip(
      message: l10n.diaryTitle,
      child: Pressable(
        semanticLabel: l10n.diaryTitle,
        onTap: () => Navigator.of(context)
            .push(MaterialPageRoute(builder: (_) => const DiaryScreen())),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: _kGunlukDugmesi,
              height: _kGunlukDugmesi,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: RythoColors.gold.withValues(alpha: 0.1),
                border: Border.all(
                    color: RythoColors.gold.withValues(alpha: 0.55),
                    width: 1.5),
                boxShadow: [
                  BoxShadow(
                    color: RythoColors.gold.withValues(alpha: 0.22),
                    blurRadius: 18,
                  ),
                ],
              ),
              child: const RythoIkonu(RythoIkon.gunluk,
                  boyut: 22, renk: RythoColors.gold),
            ),
            const SizedBox(height: RythoSpace.xs),
            // Ad düğmenin içinde: ekran okuyucu onu `semanticLabel` ile
            // zaten duyuyor, ikinci kez okunmasın.
            ExcludeSemantics(
              child: Text(
                l10n.diaryTitle,
                maxLines: 1,
                style: RythoType.caption.copyWith(
                  color: RythoColors.gold,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SignalsSection extends ConsumerStatefulWidget {
  const _SignalsSection();

  @override
  ConsumerState<_SignalsSection> createState() => _SignalsSectionState();
}

class _SignalsSectionState extends ConsumerState<_SignalsSection> {
  /// Sinyal rayını dışarıdan bir karta götürür (bildirim niyeti, "önemli
  /// gün" dokunuşu).
  final _ray = KartRayiDenetleyici();

  /// KA5: sabah bildirimi niyeti bir kez işlenir — sinyaller yüklendiğinde
  /// ilgili kartın "Neye dayanıyor?" sayfası kendiliğinden açılır.
  void _dailyNiyetiIsle(List<Map<String, dynamic>> sinyaller) {
    final niyet = ref.read(pendingNotificationProvider);
    if (niyet == null || niyet.type != 'daily') return;
    // BY-turu: bu ekran YALNIZ route=signal tüketir; route'suz/story
    // daily'yi merkezî tüketici (AppShell._niyetIsle) günlük okumaya
    // yönlendirir — burada dokunulmaz ki yarış çıkmasın.
    if (niyet.data['route'] != 'signal') return;
    if (sinyaller.isEmpty) return;
    ref.read(pendingNotificationProvider.notifier).clear();

    final bugun = DateTime.now().toIso8601String().substring(0, 10);
    if ((niyet.data['d'] ?? '') != bugun) return; // bayat: yalnız sekme

    // Parmak izi eşleşmesi: sinyaller bildirimden beri değiştiyse (nadir)
    // yanlış kartı açmak yerine 1 numaralı karta düşülür — asla yanlış
    // dayanak gösterilmez, en kötü durumda "bugünün ilk kartı" açılır.
    final veri = ref.read(signalsDataProvider).value ?? const {};
    final fp = veri['fingerprint'] as String? ?? '';
    var indeks = int.tryParse(niyet.data['idx'] ?? '0') ?? 0;
    if (fp.isEmpty || fp != (niyet.data['fp'] ?? '') ||
        indeks < 0 || indeks >= sinyaller.length) {
      indeks = 0;
    }
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      // Önce ray o karta: kart rayda ekran DIŞINDA olabilir ve sayfa
      // kapanınca kullanıcı başka bir kartın önünde kalırdı. Bu çağrı günün
      // otomatik turunu da bitirir — bildirimle gelenin önünden kart
      // kaydırılmaz.
      _ray.karta(indeks);
      _sinyalDayanaginiAc(context, sinyaller[indeks]);
    });
  }

  /// HAZIR sinyaller — yalnız veri hâlinde; yükleniyor ve hata boş sayılır.
  /// Niyet tüketimi içindir: hata ile boş aynı görünsün diye DEĞİL (o kusur
  /// G1'di ve çizim artık `AsyncBolum`dan geçiyor), yalnız "bildirimin
  /// kartı var mı" sorusu için.
  static List<Map<String, dynamic>> _hazirSinyaller(
          AsyncValue<List<Map<String, dynamic>>> durum) =>
      switch (durum) {
        AsyncData(:final value) => value,
        _ => const [],
      };

  @override
  Widget build(BuildContext context) {
    final durum = ref.watch(signalsProvider);
    // Niyet dinleyicisi sinyaller HAZIRKEN tetiklenmeli; hem ilk yükleme
    // (bildirimle soğuk açılış) hem sıcak dokunma bu yoldan geçer.
    ref.listen(pendingNotificationProvider, (previous, next) {
      if (next != null && next.type == 'daily') {
        final guncel = _hazirSinyaller(ref.read(signalsProvider));
        if (guncel.isNotEmpty) _dailyNiyetiIsle(guncel);
      }
    });
    final sinyaller = _hazirSinyaller(durum);
    if (sinyaller.isNotEmpty &&
        ref.read(pendingNotificationProvider)?.type == 'daily') {
      // Bir kare SONRA: işleyici niyeti tüketiyor (`clear()`) ve build
      // içinden sağlayıcı değiştirmek Riverpod'da yasak — hata ayıklamada
      // fırlıyordu, yayında aynı karede niyeti dinleyen kabuğu tutarsız
      // bırakırdı. Bu dal sinyaller bölüm kurulmadan ÖNCE hazırsa koşar
      // (ölçüldü: bildirim testi). Kare içinde niyeti dinleyici tüketmişse
      // işleyici kendi kapısında (`niyet == null`) döner.
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _dailyNiyetiIsle(sinyaller);
      });
    }

    // Üç hâl ayrı (G1): iskelet / hata kartı + tekrar dene / veri. Tekrar
    // dene KAYNAĞI geçersiz kılar — sinyaller `signalsDataProvider`dan
    // türetiliyor, türevi tek başına tazelemek aynı düşmüş cevabı okurdu.
    // Raydaki kartın boyu yazı ölçeğiyle büyür; iskelet sabit kalsaydı
    // veri gelince altındaki her şey zıplardı.
    final iskelet = MediaQuery.textScalerOf(context).scale(118);
    final parmakIzi =
        ref.watch(signalsDataProvider).value?['fingerprint'] as String? ?? '';
    return AsyncBolum<List<Map<String, dynamic>>>(
      durum: durum,
      onRetry: () => ref.invalidate(signalsDataProvider),
      iskeletYuksekligi: iskelet,
      bosMu: (s) => s.isEmpty,
      veri: (s) => _SinyalListesi(
        sinyaller: s,
        ray: _ray,
        parmakIzi: parmakIzi,
        // Kabuk gizli sekmeleri canlı tutuyor; tur yalnız Gökyüzü öndeyken.
        etkin: ref.watch(shellTabProvider) == 0,
      ),
    );
  }
}

/// Sinyal kartları ve üstlerindeki alt etiket.
///
/// Etiket `SectionHeader` DEĞİL: sayfanın tek başlığı "Bugün" (bkz.
/// [SkyScreen]); bu satır onun altındaki bir alt bölümün adı ve etiket
/// rolünde çizilir. Sağında en yakın önemli gün: kartlarda tarih zaten
/// geçiyor, bu satır güne tek bakışta çapa atar — ve dokunulunca o günün
/// kartına götürür (kart rayda ekran dışında olabilir).
///
/// Kartlar yatay rayda (2026-12-19): alt alta üç kart "Sana özel"i ekranın
/// altına itiyordu. Sıra DEĞİŞMEDİ — okuma yine sinyallerin altında; ray
/// yalnız aradaki mesafeyi kısaltır.
class _SinyalListesi extends StatelessWidget {
  const _SinyalListesi({
    required this.sinyaller,
    required this.ray,
    required this.parmakIzi,
    required this.etkin,
  });

  final List<Map<String, dynamic>> sinyaller;
  final KartRayiDenetleyici ray;

  /// Sunucunun sinyal parmak izi: rayın kimliği. Sinyaller değişince ray
  /// baştan kurulur — eski durak yeni listede başka bir karta düşmesin.
  final String parmakIzi;
  final bool etkin;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final tarihler = [
      for (var i = 0; i < sinyaller.length; i++)
        if (sinyaller[i]['exact_on_local'] is String &&
            (sinyaller[i]['exact_on_local'] as String).isNotEmpty)
          (
            exactOn: sinyaller[i]['exact_on'] as String? ?? '',
            local: sinyaller[i]['exact_on_local'] as String,
            indeks: i,
          ),
    ]..sort((a, b) => a.exactOn.compareTo(b.exactOn));

    Widget baslik(Widget? gosterge) => Padding(
          padding: const EdgeInsets.fromLTRB(
              RythoSpace.xl, RythoSpace.md, RythoSpace.xl, RythoSpace.xs),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Etiket ve konum noktaları (sahip, 2026-12-20: sağ üstte)
              // AYNI satırda, dikeyde ortalı: gösterge 44 pt'lik düğmeyle
              // metinden uzun; alta hizalı satırda noktalar etiketin
              // üstünde süzülüyordu (simülatörde görüldü).
              Row(
                children: [
                  Expanded(
                    child: Text(l10n.signalsSection, style: RythoType.label),
                  ),
                  ?gosterge,
                ],
              ),
              // Önemli gün kendi satırında: sağ uç artık göstergenin.
              // Etiketle aynı `Wrap`te kaldığında dar ekranda iki satıra
              // sarıyor ve ortalı gösterge iki satırın arasına, etiketin
              // altına düşüyordu (390 dp'de 14,5 px, testte ölçüldü).
              if (tarihler.isNotEmpty)
                Semantics(
                  button: true,
                  child: GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTap: () => ray.karta(tarihler.first.indeks),
                    // Dikey dolgu dokunma hedefi için (≥24 dp).
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                        vertical: RythoSpace.xs,
                      ),
                      child: Text(
                        '✦ ${l10n.signalUpcoming(tarihler.first.local)}',
                        style: RythoType.caption.copyWith(
                          color: RythoColors.gold,
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        );

    return KartRayi(
      key: ValueKey(parmakIzi),
      denetleyici: ray,
      ustSatir: baslik,
      otomatik: OtomatikGecis(
        anahtar: 'gok',
        etkin: etkin,
        bekleme: (i) => okumaSuresi(_sinyalCumlesi(sinyaller[i])),
      ),
      kartlar: [
        for (final sinyal in sinyaller) _SignalCard(sinyal: sinyal),
      ],
    );
  }
}

/// Sinyal dayanağı sayfasını açan TEK yol — kart dokunuşu VE sabah
/// bildirimi buradan geçer.
///
/// İki giriş yolu ayrı ayrı yazılmıştı ve bildirim yolu `onAsk`i
/// GEÇİRMİYORDU; `basis_sheet` düğmeyi koşullu çizdiği için bildirimden
/// gelen kullanıcı sohbet kapısını HİÇ görmüyordu (ölçüldü). Çağrıyı tek
/// yere indirmek o sapmayı yapısal olarak imkânsız kılıyor: üçüncü bir
/// giriş yolu eklenirse düğme bedava geliyor.
void _sinyalDayanaginiAc(BuildContext context, Map<String, dynamic> sinyal) {
  final l10n = AppLocalizations.of(context);
  // Sayfaya karttaki CÜMLE de gider (R3-1): kullanıcı "neye dayanıyor"
  // sorusunu karttaki yoruma sorduysa sayfa o cümleyle açılmalı.
  final kartCumlesi = _sinyalCumlesi(sinyal);
  showSignalBasisSheet(
    context,
    {...sinyal, 'card_text': kartCumlesi},
    onAsk: () {
      Navigator.of(context).pop();
      // R4-1 / K2: soru O SİNYALE ÖZELDİR — karttaki cümle gider, model
      // kullanıcının okuduğu cümleyi açar ve "başka konu" hissi oluşmaz.
      Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => ChatScreen(
            // {technical} tohumdan düştü (D5): kullanıcının ağzına "orb 0.4°"
            // konuyordu; dayanak dayanak sayfasında, sohbet tohumunda değil.
            initialText: l10n.signalAskPrefill(kartCumlesi)),
      ));
    },
  );
}

/// Kartta okunan cümle: yorum ("insight") varsa o, yoksa başlık.
///
/// Yorum KA-turundan beri HER katmana üretiliyor (sunucu `/signals`,
/// abonelik kapısı yok); başlık şablonu üretim düştüğünde yedek. Kart,
/// dayanak sayfası ve rayın okuma süresi aynı cümleye bakar — biri yorumu
/// öteki başlığı okusaydı sayfa karttakinden başka bir cümleyle açılırdı.
String _sinyalCumlesi(Map<String, dynamic> sinyal) {
  final insight = sinyal['insight'] as String?;
  return (insight != null && insight.isNotEmpty)
      ? insight
      : (sinyal['headline'] as String? ?? '');
}

/// Tek sinyal kartı (raydaki biçim, 2026-12-19): köşede temanın amblemi,
/// yanında tema adı ve altında zamanlama, cümle, dipte "Neye dayanıyor? →".
/// Dokunuş dayanak alt-sayfasını açar (R2-S2).
///
/// Tema rengi (sahip kararı, [kThemeColors]) köşe ışığında, amblemde ve
/// tema adının açık tonunda: renk temayı söyler, iyi/kötüyü değil. Işık iki
/// tonlu ([kSinyalKartTemalari]); amblem ışığın çıktığı köşede durur.
class _SignalCard extends StatelessWidget {
  const _SignalCard({required this.sinyal});

  final Map<String, dynamic> sinyal;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final tema = sinyal['theme'] as String? ?? 'inner';
    final kartTemasi = kSinyalKartTemalari[tema] ?? KartTemasi.icDunya;
    final renk = kThemeColors[tema] ?? RythoColors.lilac;
    // Kartın metni GÜNDELİK dildedir (R2-S6) — "hayatında ne oluyor".
    // "Kiron natal Venüs ile üçgen" cümlesi buradan kalktı; teknik dayanak
    // "Neye dayanıyor?" sayfasında, kendi başlığı altında duruyor.
    final metin = _sinyalCumlesi(sinyal);
    final zaman = sinyal['timing_local'] as String?;
    // Köşedeki soluk glif: sinyali doğuran gezen gezegen. Ad tablolarda
    // yoksa ÇİZİLMEZ — tahmini bir glif, ölçülmemiş bir dayanak olurdu.
    final transit = sinyal['transit'] as String?;
    final glif = kPlanetTextGlyphs[transit] ?? kExtraPointGlyphs[transit];

    return GlassPanel(
      margin: EdgeInsets.zero,
      padding: const EdgeInsets.all(RythoSpace.md),
      // Raydaki kartlar eşit boyda; eylem satırı kartın DİBİNE oturur.
      dikeyDoldur: true,
      // Tema ışığı (sahip kararı 2026-12-20): kart kendi rengiyle köşeden
      // aydınlanır — koyu zeminde kartlar birbirinden ve zeminden ayrılsın.
      vurgu: renk,
      ikinciVurgu: kartTemasi.ikinciRenk,
      onTap: () => _sinyalDayanaginiAc(context, sinyal),
      child: Stack(
        clipBehavior: Clip.none,
        fit: StackFit.passthrough,
        children: [
          if (glif != null)
            Positioned(
              right: 0,
              bottom: 0,
              child: ExcludeSemantics(
                child: Text(
                  glif,
                  style: RythoText.glyph(
                    40,
                    color: renk.withValues(alpha: 0.2),
                  ),
                ),
              ),
            ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  // Kompakt amblem (2026-12-21, "daha slim"): yanındaki
                  // iki satırın boyunda; 56'lık amblem üst satırı uzatıyordu.
                  KartAmblemi(kartTemasi, taban: kKompaktAmblemBoyu),
                  const SizedBox(width: RythoSpace.sm),
                  // Tema adı ve zamanlama ALT ALTA: yan yana iken dar kartta
                  // zamanlama iki satıra kırpılıyordu (`maxLines: 2`, sessiz).
                  // Tarih cümlesi kırpılmaz; caption, mono değil — bir tarih
                  // cümlesi, ölçüm değeri değil.
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          sinyal['theme_local'] as String? ?? '',
                          // Tema adı kendi renginin açığında: ışıklı köşede
                          // duruyor, saf tema rengi orada ≥ 4,5:1 tutmuyor
                          // (`kontrast_test`, tema başlığı).
                          style: RythoText.display(
                            13.5,
                            w: FontWeight.w700,
                            color: temaBaslikRengi(renk),
                          ),
                        ),
                        if (zaman != null && zaman.isNotEmpty) ...[
                          const SizedBox(height: RythoSpace.xxs),
                          Text(
                            zaman,
                            style: RythoType.caption.copyWith(
                              color: RythoColors.gold,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: RythoSpace.sm),
              Text(metin, style: RythoType.body),
              const SizedBox(height: RythoSpace.sm),
              const Spacer(),
              // Oklu davet: takvim gün kartıyla AYNI yazım ve ölçü.
              Text(
                '${l10n.signalWhy} →',
                style: RythoType.caption.copyWith(fontWeight: FontWeight.w600),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
