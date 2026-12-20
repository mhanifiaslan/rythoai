import 'dart:math' as math;

import 'package:flutter/gestures.dart' show kTouchSlop;
import 'package:flutter/material.dart';

import '../l10n/app_localizations.dart';
import '../theme/rytho_theme.dart';
import '../theme/rytho_tokens.dart';
import 'motion.dart';
import 'rytho_ikon.dart';

/// Yatay kart rayı — Gökyüzü sinyalleri ve Atlas dizini aynı bileşenden.
///
/// NEDEN: iki sayfa da aşağı doğru uzayan kart yığınlarıydı (sahip, cihazda
/// 2026-12-19); ölçülen hâl 320 dp × 1,3 yazıda üç sinyalin "Sana özel"i
/// 1283. piksele ittiğiydi. Yatay ray aynı içeriği tek satır boyunda taşır.
///
/// Üç karar bu dosyada, ekranlarda DEĞİL — iki ekran ayrı ayrı verseydi ilk
/// değişiklikte ayrışırdı:
/// - **Tek kart ray değildir**: sıradaki kartın kenarı görünmüyorsa kaydırma
///   vaadi yalandır. Kart sayısı 1 ise kart tam genişlikte durur.
/// - **Sığıyorsa sabit satır**: karolar ekrana sığıyorsa (geniş ekran, az
///   karo) kaydırma yoktur; gizli kaydırma alanı, dokunulamayan bir şey.
/// - **Eşit boy**: kartlar en uzununun boyunda (`IntrinsicHeight` +
///   stretch). Yan yana iki farklı boy kart "biri eksik" diye okunuyordu;
///   kartın dibindeki eylem satırı da ancak böyle hizalanır.
///
/// Otomatik geçiş ([OtomatikGecis]) isteğe bağlıdır ve kapıları burada.
///
/// Konum göstergesi bölüm başlığının SAĞ UCUNDA noktalardır (sahip,
/// 2026-12-20: rayın altındaki bölmeli çizgiler "hiç şık gözükmüyor").
/// Başlığı çağıran kurar ([ustSatir]); ray göstergeyi ona verir.
class KartRayi extends StatefulWidget {
  const KartRayi({
    super.key,
    required this.kartlar,
    this.duzen = KartRayiDuzeni.tekKart,
    this.denetleyici,
    this.otomatik,
    this.renk = RythoColors.lilac,
    this.ustSatir,
  });

  final List<Widget> kartlar;
  final KartRayiDuzeni duzen;

  /// Dışarıdan karta götürme (bildirim niyeti, "önemli gün" dokunuşu).
  final KartRayiDenetleyici? denetleyici;

  /// Otomatik geçiş. `null` → ray yalnız elle kayar.
  final OtomatikGecis? otomatik;

  /// Göstergenin dolum rengi.
  final Color renk;

  /// Rayın üstündeki başlık satırı. Ray kaydırılabiliyorsa [gosterge]
  /// (noktalar + durdur/oynat) dolu gelir ve çağıran onu başlığın sağına
  /// koyar; kaydırma yoksa `null` — sıradaki kart yokken nokta yalan olur.
  ///
  /// NEDEN geri çağırma: gösterge rayın durumunu (durak, bekleme) okur,
  /// başlık ise ekranın metnidir. Başlık raya taşınsaydı ray her ekranın
  /// başlık biçimini bilmek zorunda kalırdı.
  final Widget Function(Widget? gosterge)? ustSatir;

  @override
  State<KartRayi> createState() => _KartRayiState();
}

/// Rayın yerleşimi.
enum KartRayiDuzeni {
  /// Tek geniş kart + sıradakinin kenarı (Gökyüzü sinyalleri: her kart bir
  /// cümle taşıyor, okunacak genişlik gerekir).
  tekKart,

  /// Dar karolar: iki tam karo + üçüncünün kenarı (Atlas dizini: karo bir
  /// başlık ve bir alt satır, gezinme yüzeyi).
  dizin,
}

/// Rayı dışarıdan bir karta götürür.
///
/// NEDEN ayrı nesne: sabah bildirimi bir sinyalin dayanağını açıyor ve o
/// kart rayda ekran DIŞINDA olabilir — sayfa kapanınca kullanıcı başka bir
/// kartın önünde kalırdı. Ray henüz kurulmadıysa istek bekletilir ve ilk
/// yerleşimden sonra uygulanır (bildirimle soğuk açılış bu yoldan geçer).
class KartRayiDenetleyici {
  _KartRayiState? _durum;
  int? _bekleyen;

  /// [indeks]. kartı görünür yapar ve bu ziyaretin turunu DURDURUR:
  /// dışarıdan yönlendirilen kullanıcının önünden kart kaydırılmaz.
  void karta(int indeks) {
    final durum = _durum;
    if (durum == null || !durum.mounted) {
      _bekleyen = indeks;
      return;
    }
    durum._kartaGit(indeks);
  }
}

/// Kartları okuma süresiyle gezdiren otomatik geçiş.
///
/// Kural seti (2026-12-20): ekran her ziyarette kendiliğinden kayar, son
/// karttan sonra BAŞA döner; dokunuş, elle kaydırma, "Duraklat" ya da
/// dışarıdan yönlendirme o ziyaret için durdurur, "Oynat" sürdürür.
/// Ziyaret = sekme öne gelir ya da uygulama arka plandan döner; üstte açılıp
/// kapanan sayfa ziyareti YENİLEMEZ (karta dokunup dayanağını okuyan
/// kullanıcının dönüşünde ray kendiliğinden kaymasın).
///
/// ⚠️ Önceki kural "günde bir kez, son kartta durur"du (2026-12-19). Sahip
/// cihazda "otomatik geçişler olmuyor" dedi (2026-12-20): tur günün ilk
/// bakışında bitiyor, sonra ekran hiç kıpırdamıyordu — bir kez görülen
/// hareket, olmayan hareketten ayırt edilemiyordu. Kalıcı kayıt bu yüzden
/// kalktı; geri getirilirse aynı şikâyet döner.
///
/// Hiç koşmadığı hâller (hareket azaltma, ekran okuyucu gezinmesi, sekme
/// arkada, üstte başka sayfa, uygulama arka planda, ray ekranda değil, dış
/// liste kayıyor) [_KartRayiState] içinde.
class OtomatikGecis {
  const OtomatikGecis({
    required this.anahtar,
    required this.bekleme,
    required this.etkin,
  });

  /// Rayın adı (ör. `gok`, `atlas.banaDair`) — test ve iz için; kalıcı
  /// bir kayda yazılmaz.
  final String anahtar;

  /// [indeks]. durakta bekleme — okuma süresi ([okumaSuresi]).
  final Duration Function(int indeks) bekleme;

  /// Ekranın sekmesi önde mi. Kabuk gizli sekmeleri ağaçta CANLI tutuyor
  /// (yalnız saydamlaştırıyor), yani bu bilgi ağaçtan çıkarılamaz; çağıran
  /// söyler.
  final bool etkin;
}

/// Kart rayı ölçüleri. Bölüm kenarı ve kart arası tokenlardan; kenar payı
/// "sıradaki kart var" demeye yetecek en dar şerit (40 dp ≈ bir parmak).
const double _kYan = RythoSpace.lg;
const double _kAra = RythoSpace.sm;
const double _kKenar = 40;

/// Tek kartın tavanı: geniş ekranda okuma satırı uzayıp gitmesin.
const double _kTekKartTavan = 400;

/// Tek kartların sabit satıra geçtiği taban genişlik (yazı ölçeğiyle büyür).
const double _kTekKartTaban = 280;

/// Karo taban genişliği (yazı ölçeğiyle büyür): iki satıra saran başlık
/// ("Gezegen konumları") 1,3 ölçekte bile kelime ortasından kırılmasın.
const double _kKaroTaban = 132;

/// Rayın altındaki pay: kalkık kartın gölgesi (16 px aşağı, 36 bulanık)
/// bir sonraki bölüme çarpmasın. Eskiden bu boşluğu altta duran gösterge
/// satırı (44 dp) dolduruyordu; gösterge başlığa çıkınca pay açıkça yazıldı.
const double _kAltPay = RythoSpace.md;

/// Gösterge noktasının dokunma hedefi: WCAG 2.5.8 tabanı (24 dp). Nokta
/// 6 dp çizilir, hedef onun etrafındaki kare.
const double _kNoktaHedefi = 24;

/// Nokta çapı ve etkin noktanın hap uzunluğu. Etkin olan uzar: konumu renk
/// tek başına söylemesin (renk körlüğü), biçim de söylesin.
const double _kNokta = 6;
const double _kEtkinNokta = 20;

/// Durdur/oynat düğmesinin dokunma hedefi: Apple'ın 44 pt tabanı (eski
/// alttaki gösterge satırındaki düğmeyle aynı). Boy AÇIKÇA bu: Material
/// 32'lik düğmeyi yerleşimde sessizce 48'e büyütüyordu ve başlık satırı
/// o 48'in tabanına hizalanınca noktalar başlıktan ~16 pt yukarıda
/// kalıyordu (simülatörde görüldü 2026-12-20).
const double _kDugme = 44;
const double _kDugmeSimgesi = 18;

/// Rayın bu kadarı görünmüyorsa tur başlamaz: yarısı ekran dışında kayan
/// kart, kullanıcının görmediği bir yerde "okundu" sayılırdı.
const double _kGorunurlukOrani = 0.8;

/// Ekrandaki tek tur sahibi. Atlas'ta üç ray aynı anda görünebilir; üçü
/// birden kayarsa sayfa kıpırdar ve hiçbiri okunmaz. Sahip bir tur
/// bitirince (başa döndü) sırayı devreder; bırakınca (durduruldu, ray
/// ekrandan çıktı) sıradaki ray değerlendirir.
final ValueNotifier<Object?> _turSahibi = ValueNotifier<Object?>(null);

/// Kurulu raylar, kurulma sırasıyla (ekranda yukarıdan aşağıya). Sıra
/// devri bu listeyi döngüyle gezer: başa dönen ray sırayı bir sonrakine
/// verir, yoksa kendisi sürdürür.
final List<_KartRayiState> _raylar = [];

/// Yerleşim hesabı — `build` içinde genişlikten türetilir, kaydırma
/// sınırı ölçüm beklemeden bilinir (durak listesi fizik için şart).
class _Geometri {
  _Geometri({
    required this.sigiyor,
    required this.genislik,
    required this.adim,
    required this.sonOfset,
  });

  /// Kartlar sabit satıra sığıyor mu (kaydırma yok).
  final bool sigiyor;

  /// Raydaki kart genişliği.
  final double genislik;

  /// Bir duraktan ötekine: kart + ara.
  final double adim;

  /// Kaydırma sınırı.
  final double sonOfset;

  /// Son durak indeksi. Son durak her zaman kaydırma SINIRIDIR: tam adım
  /// katı sınırı aşabilir ve son kart sağ kenara yaslanmalı.
  int get sonDurak => sigiyor || sonOfset <= 0.5
      ? 0
      : math.max(1, (sonOfset / adim - 0.01).ceil());

  double ofset(int durak) =>
      durak >= sonDurak ? sonOfset : math.min(durak * adim, sonOfset);

  int durakAt(double piksel) {
    if (sonDurak == 0) return 0;
    if (piksel >= sonOfset - 0.5) return sonDurak;
    return (piksel / adim).round().clamp(0, sonDurak);
  }

  List<double> get duraklar => [for (var i = 0; i <= sonDurak; i++) ofset(i)];
}

class _KartRayiState extends State<KartRayi>
    with
        SingleTickerProviderStateMixin,
        WidgetsBindingObserver,
        AutomaticKeepAliveClientMixin {
  final _kaydirma = ScrollController();

  /// Duraktaki bekleme. Zamanlayıcı DEĞİL denetleyici: göstergenin dolumu
  /// ve geçiş anı aynı saatten okunur. Kapı kapanınca AÇIKÇA durdurulur ve
  /// sıfırlanır — susturulmuş bir ticker zamanı saymaya devam eder
  /// (`ticker.dart`), sekmeye dönüldüğünde kart bir anda atlardı.
  late final AnimationController _bekleme;

  _Geometri? _geo;
  int _durak = 0;

  /// Bu ziyarette durduruldu: kullanıcı dokundu, elle kaydırdı,
  /// "Duraklat"a bastı ya da dışarıdan bir karta yönlendirildi. Yeni
  /// ziyarette ya da "Oynat"la kalkar.
  bool _durduruldu = false;

  /// Ziyaret kapısı son değerlendirmede açık mıydı. Kapalı → açık kenarı
  /// yeni ziyarettir. Başlangıç değeri `initState`te o anki kapı: kurulumla
  /// gelen dışarıdan yönlendirme (bildirimle soğuk açılış) ilk
  /// değerlendirmede "yeni ziyaret" sayılıp silinmesin.
  bool _ziyarette = false;

  /// Durdurma ziyaret kapısı KAPALIYKEN geldi (sekme arkadayken dışarıdan
  /// yönlendirme): bir sonraki ziyarete aittir, açılış kenarı onu silmez.
  bool _durdurmaSonrakiZiyarete = false;

  /// Durdurulmuş ray dış listede ekrandan çıkınca ATILMAZ. Gökyüzü ve
  /// Atlas tembel `ListView`; uzun okumanın sonuna kaydırılınca bölüm
  /// atılıyor, dönüşte yeni durum `_durduruldu = false` ile kuruluyor ve
  /// ray kullanıcının durdurduğu ziyarette kendiliğinden dönüyordu
  /// (inceleme 2026-12-20; eski kuralda günlük kalıcı kayıt bunu
  /// örtüyordu). Durmayan ray tutulmaz: dönüşte baştan kurulması zararsız.
  @override
  bool get wantKeepAlive => _durduruldu;

  /// Parmak rayın üstünde: dokunuş mu dikey kaydırma mı henüz belli değil.
  /// O arada kart altından kaymasın; bekleme durur ama SIFIRLANMAZ.
  bool _parmakta = false;
  Offset? _basilan;

  bool _gecisSuruyor = false;

  /// Göstergenin son çizildiği andaki tur hâli. Sahiplik başka raydan
  /// değişebilir (sıra devri, "Oynat") ve bekleme zaten 0'daysa denetleyici
  /// dinleyicilerine haber vermez — fark burada yakalanıp yeniden çizilir,
  /// yoksa sırasını devreden rayın noktası boş hap olarak kalırdı.
  bool _cizilenSuruyor = false;
  bool _degerlendirmePlanli = false;
  int? _bekleyenIndeks;
  ScrollPosition? _disKonum;

  @override
  void initState() {
    super.initState();
    // `late` ama TEMBEL DEĞİL: ilk kullanımda kurulsaydı hiç tur görmeyen
    // ray onu ilk kez `dispose` içinde kurardı (ölü bir `vsync` ile).
    _bekleme = AnimationController(vsync: this)
      ..addStatusListener(_beklemeDurumu);
    _raylar.add(this);
    _ziyarette = _ziyaretAcik;
    WidgetsBinding.instance.addObserver(this);
    _turSahibi.addListener(_sonraDegerlendir);
    _kaydirma.addListener(_kaydirmaDegisti);
    _bagla(widget.denetleyici);
  }

  void _bagla(KartRayiDenetleyici? d) {
    if (d == null) return;
    d._durum = this;
    if (d._bekleyen != null) {
      _bekleyenIndeks = d._bekleyen;
      d._bekleyen = null;
      _durduruldu = true;
      _durdurmayiZiyareteBagla();
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final dis = Scrollable.maybeOf(context, axis: Axis.vertical)?.position;
    if (!identical(dis, _disKonum)) {
      _disKonum?.isScrollingNotifier.removeListener(_sonraDegerlendir);
      _disKonum = dis;
      _disKonum?.isScrollingNotifier.addListener(_sonraDegerlendir);
    }
    _sonraDegerlendir();
  }

  @override
  void didUpdateWidget(KartRayi eski) {
    super.didUpdateWidget(eski);
    if (!identical(eski.denetleyici, widget.denetleyici)) {
      if (identical(eski.denetleyici?._durum, this)) {
        eski.denetleyici?._durum = null;
      }
      _bagla(widget.denetleyici);
    }
    _ziyaretKapandiysaIsle();
    _sonraDegerlendir();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    _ziyaretKapandiysaIsle();
    _sonraDegerlendir();
  }

  /// Ziyaretin KAPANIŞI anında işlenir, kare sonrasını beklemez: uygulama
  /// arka plandayken (`hidden`/`paused`) kare çizilmez ve geri çağırma ancak
  /// dönüşte (`inactive`) koşar — o anda kapı yine açık göründüğü için
  /// "çıkıp döndü" kenarı kaçar, durdurulmuş ray durdurulmuş kalırdı
  /// (testte ölçüldü). Açılış kenarı `_degerlendir`de: rayın yerleşmiş
  /// olması gerekir.
  void _ziyaretKapandiysaIsle() {
    // Otomatik geçişi olmayan hâl (Atlas'ta iskelet) ziyaret hakkında bir
    // şey söylemez: "kapandı" sayılsaydı iskelete gidip dönen ray
    // (abonelik yeniden okunurken) kullanıcının durdurmasını silerdi.
    if (widget.otomatik != null && !_ziyaretAcik) _ziyarette = false;
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _raylar.remove(this);
    _turSahibi.removeListener(_sonraDegerlendir);
    if (_sahip) _turSahibi.value = null;
    _disKonum?.isScrollingNotifier.removeListener(_sonraDegerlendir);
    if (identical(widget.denetleyici?._durum, this)) {
      widget.denetleyici?._durum = null;
    }
    _bekleme.dispose();
    _kaydirma.dispose();
    super.dispose();
  }

  bool get _sahip => identical(_turSahibi.value, this);

  bool get _turSerbest => widget.otomatik != null && !_durduruldu;

  /// Tur şu an bu rayda mı dönüyor (göstergenin dolumu buna bakar).
  bool get _turSuruyor => _turSerbest && _sahip;

  /// Ziyaret kapısı: sekme önde ve uygulama arka planda değil. Üstte açılan
  /// sayfa burada YOK — o turu bekletir ama ziyareti yenilemez.
  /// `inactive` de ziyaret sayılır: bildirim perdesini çekip bırakmak
  /// kullanıcının "durdur" kararını silmemeli.
  bool get _ziyaretAcik {
    final o = widget.otomatik;
    if (o == null || !o.etkin) return false;
    final yasam = WidgetsBinding.instance.lifecycleState;
    return yasam != AppLifecycleState.paused &&
        yasam != AppLifecycleState.hidden &&
        yasam != AppLifecycleState.detached;
  }

  /// Hareket hiç olamaz: düğme de gösterilmez (basınca bir şey yapmayan
  /// "Oynat" yalan olurdu).
  bool get _dugmeGorunur =>
      widget.otomatik != null &&
      !MediaQuery.disableAnimationsOf(context) &&
      !MediaQuery.accessibleNavigationOf(context);

  void _kaydirmaDegisti() {
    final geo = _geo;
    if (geo == null || !_kaydirma.hasClients) return;
    final yeni = geo.durakAt(_kaydirma.offset);
    if (yeni != _durak) setState(() => _durak = yeni);
  }

  void _sonraDegerlendir() {
    if (_degerlendirmePlanli || !mounted) return;
    _degerlendirmePlanli = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _degerlendirmePlanli = false;
      if (mounted) _degerlendir();
    });
    WidgetsBinding.instance.ensureVisualUpdate();
  }

  /// Tur hariç her kapı: bunlardan biri kapalıysa ekranda kıpırdayan bir
  /// şey OLMAZ.
  bool _kosullarUygun() {
    final o = widget.otomatik;
    final geo = _geo;
    if (o == null || !o.etkin || geo == null || geo.sonDurak == 0) {
      return false;
    }
    if (MediaQuery.disableAnimationsOf(context) ||
        MediaQuery.accessibleNavigationOf(context)) {
      return false;
    }
    if (!(ModalRoute.isCurrentOf(context) ?? true)) return false;
    final yasam = WidgetsBinding.instance.lifecycleState;
    if (yasam != null && yasam != AppLifecycleState.resumed) return false;
    if (_disKonum?.isScrollingNotifier.value ?? false) return false;
    return _gorunur();
  }

  bool _gorunur() {
    final kutu = context.findRenderObject();
    if (kutu is! RenderBox || !kutu.attached || !kutu.hasSize) return false;
    final dis = Scrollable.maybeOf(context, axis: Axis.vertical);
    if (dis == null) return true;
    final pencere = dis.context.findRenderObject();
    if (pencere is! RenderBox || !pencere.hasSize) return false;
    final ust = kutu.localToGlobal(Offset.zero, ancestor: pencere).dy;
    final alt = ust + kutu.size.height;
    final gorunen = math.min(alt, pencere.size.height) - math.max(ust, 0.0);
    return gorunen >= kutu.size.height * _kGorunurlukOrani;
  }

  void _degerlendir() {
    if (!mounted || _gecisSuruyor) return;
    final bekleyen = _bekleyenIndeks;
    if (bekleyen != null && _geo != null) {
      _bekleyenIndeks = null;
      _kartaGit(bekleyen);
      return;
    }
    final durdurulduOnce = _durduruldu;
    if (widget.otomatik != null) {
      final ziyaret = _ziyaretAcik;
      // Yeni ziyaret: önceki ziyaretin "durdur"u taşınmaz — kapı
      // kapalıyken gelen, yani BU ziyarete ait olan durdurma hariç.
      if (ziyaret && !_ziyarette) {
        if (!_durdurmaSonrakiZiyarete) _durduruldu = false;
        _durdurmaSonrakiZiyarete = false;
      }
      _ziyarette = ziyaret;
    }

    final kapiAcik =
        _turSerbest && (_sahip || _turSahibi.value == null) && _kosullarUygun();
    if (!kapiAcik) {
      if (_bekleme.isAnimating || _bekleme.value > 0) {
        _bekleme.stop();
        _bekleme.value = 0;
      }
      if (_sahip) _turSahibi.value = null;
    } else {
      _turSahibi.value = this;
      if (_parmakta) {
        _bekleme.stop();
      } else if (!_bekleme.isAnimating) {
        if (_bekleme.value == 0) {
          _bekleme.duration = widget.otomatik!.bekleme(_durak);
        }
        _bekleme.forward();
      }
    }
    if (durdurulduOnce != _durduruldu) updateKeepAlive();
    if (durdurulduOnce != _durduruldu || _cizilenSuruyor != _turSuruyor) {
      setState(() {});
    }
  }

  void _beklemeDurumu(AnimationStatus durum) {
    if (durum == AnimationStatus.completed) _ilerle();
  }

  Future<void> _ilerle() async {
    final geo = _geo;
    if (geo == null || !mounted) return;
    // Son kartın beklemesi bitti: BAŞA döner. Tur bitti, sıra devredilir.
    final basaDonus = _durak >= geo.sonDurak;
    final hedef = basaDonus ? 0 : _durak + 1;
    _gecisSuruyor = true;
    _bekleme.value = 0;
    // Geçiş sırasında kartlara dokunuş YUTULUR (`DrivenScrollActivity`
    // işaretçiyi yok sayar): altından kayan karta basan, niyet etmediği
    // kartı açmaz.
    await konumaGit(_kaydirma, context, geo.ofset(hedef));
    if (!mounted) return;
    _gecisSuruyor = false;
    if (basaDonus) _siraniDevret();
    _degerlendir();
  }

  /// Bir tur bitti (başa dönüldü): sahiplik sıradaki uygun raya geçer.
  /// Biri sonsuza dek dönseydi ekrandaki öbür raylar hiç kıpırdamazdı.
  /// Uygun aday yoksa sahiplik bu rayda kalır ve tur yeniden başlar.
  void _siraniDevret() {
    if (!_sahip) return;
    final i = _raylar.indexOf(this);
    for (var k = 1; k < _raylar.length; k++) {
      final aday = _raylar[(i + k) % _raylar.length];
      if (aday.mounted && aday._turSerbest && aday._kosullarUygun()) {
        _turSahibi.value = aday;
        return;
      }
    }
  }

  void _durdur() {
    _durdurmayiZiyareteBagla();
    if (_durduruldu) return;
    _durduruldu = true;
    _bekleme.stop();
    _bekleme.value = 0;
    if (_sahip) _turSahibi.value = null;
    updateKeepAlive();
    if (mounted) setState(() {});
  }

  /// Durdurma içinde bulunulan ziyarete aittir. Kapı açık ama açılış
  /// kenarı henüz işlenmemişse kenar burada TÜKETİLİR: bildirim `karta()`yı
  /// sekme değişimiyle aynı karede verir ve hemen ardından gelen
  /// değerlendirme onu "yeni ziyaret" sayıp silerdi — kullanıcının önünde
  /// kart yine kayardı (inceleme 2026-12-20). Kapı kapalıysa durdurma bir
  /// sonraki ziyarete taşınır. Otomatik geçiş yokken ziyaret bilinmez,
  /// dokunulmaz.
  void _durdurmayiZiyareteBagla() {
    if (widget.otomatik == null) return;
    if (_ziyaretAcik) {
      _ziyarette = true;
    } else {
      _durdurmaSonrakiZiyarete = true;
    }
  }

  void _kartaGit(int indeks) {
    _durdur();
    // Kaydırma yoksa (tek kart, sabit satır) gidilecek yer de yok.
    if (widget.kartlar.length <= 1) return;
    final geo = _geo;
    if (geo != null && geo.sonDurak == 0) return;
    if (geo == null || !_kaydirma.hasClients) {
      _bekleyenIndeks = indeks;
      _sonraDegerlendir();
      return;
    }
    konumaGit(_kaydirma, context, geo.ofset(indeks.clamp(0, geo.sonDurak)));
  }

  void _oynatDuraklat() {
    if (_durduruldu) {
      setState(() => _durduruldu = false);
      _durdurmaSonrakiZiyarete = false;
      updateKeepAlive();
      // Kullanıcı BU rayı istedi: sıra başka bir raydaysa alınır.
      _turSahibi.value = this;
      _degerlendir();
    } else {
      _durdur();
    }
  }

  _Geometri _olc(double w, int adet, TextScaler olcek) {
    switch (widget.duzen) {
      case KartRayiDuzeni.tekKart:
        final taban = olcek.scale(_kTekKartTaban);
        final sigiyor = 2 * _kYan + adet * taban + (adet - 1) * _kAra <= w;
        final kart = math.max(
          math.min(w - _kYan - _kAra - _kKenar, _kTekKartTavan),
          _kKaroTaban,
        );
        return _Geometri(
          sigiyor: sigiyor,
          genislik: kart,
          adim: kart + _kAra,
          sonOfset: math.max(
            0,
            2 * _kYan + adet * kart + (adet - 1) * _kAra - w,
          ),
        );
      case KartRayiDuzeni.dizin:
        final taban = olcek.scale(_kKaroTaban);
        final sigiyor = 2 * _kYan + adet * taban + (adet - 1) * _kAra <= w;
        final kart = math.max(taban, (w - _kYan - 2 * _kAra - _kKenar) / 2);
        return _Geometri(
          sigiyor: sigiyor,
          genislik: kart,
          adim: kart + _kAra,
          sonOfset: math.max(
            0,
            2 * _kYan + adet * kart + (adet - 1) * _kAra - w,
          ),
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    super.build(context); // AutomaticKeepAliveClientMixin
    // Bağımlılık kaydı: bu üçü değişince tur yeniden değerlendirilir
    // (`didChangeDependencies`).
    MediaQuery.disableAnimationsOf(context);
    MediaQuery.accessibleNavigationOf(context);
    ModalRoute.isCurrentOf(context);

    final olcek = MediaQuery.textScalerOf(context);
    final kartlar = widget.kartlar;
    if (kartlar.isEmpty) return const SizedBox.shrink();
    if (kartlar.length == 1) {
      _geo = null;
      return _basliklaSar(
        null,
        Padding(
          padding: const EdgeInsets.fromLTRB(
            _kYan,
            RythoSpace.xs,
            _kYan,
            _kAltPay,
          ),
          child: IntrinsicHeight(child: kartlar.single),
        ),
      );
    }

    return LayoutBuilder(
      builder: (context, kisit) {
        final geo = _olc(kisit.maxWidth, kartlar.length, olcek);
        _geo = geo;
        if (_durak > geo.sonDurak) _durak = geo.sonDurak;

        if (geo.sigiyor) {
          return _basliklaSar(
            null,
            Padding(
              padding: const EdgeInsets.fromLTRB(
                _kYan,
                RythoSpace.xs,
                _kYan,
                _kAltPay,
              ),
              child: IntrinsicHeight(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    for (var i = 0; i < kartlar.length; i++) ...[
                      if (i > 0) const SizedBox(width: _kAra),
                      Expanded(child: kartlar[i]),
                    ],
                  ],
                ),
              ),
            ),
          );
        }

        return _basliklaSar(
          _gosterge(geo),
          // Rayda DOKUNUŞ ya da YATAY kaydırma turu bu ziyaret için
          // DURDURUR: kullanıcı kartlarla ilgilenmeye başladı. Rayın
          // üstünden başlayan DİKEY kaydırma durdurmaz — sayfayı kaydırmak
          // için parmak çoğu zaman tam buraya iner; o yalnız bekletir (dış
          // liste kayarken kapı kapalı). `translucent`: geçiş sırasında iç
          // kaydırıcı işaretçiyi yok sayarken de dokunuş buraya ulaşmalı.
          Listener(
            behavior: HitTestBehavior.translucent,
            onPointerDown: (e) {
              _basilan = e.position;
              _parmakta = true;
              _degerlendir();
            },
            onPointerUp: (e) {
              final b = _basilan;
              _basilan = null;
              _parmakta = false;
              if (b != null && (e.position - b).distance < kTouchSlop) {
                _durdur();
              } else {
                _sonraDegerlendir();
              }
            },
            onPointerCancel: (_) {
              _basilan = null;
              _parmakta = false;
              _sonraDegerlendir();
            },
            child: NotificationListener<ScrollStartNotification>(
              onNotification: (n) {
                if (n.dragDetails != null) _durdur();
                return false;
              },
              child: SingleChildScrollView(
                controller: _kaydirma,
                scrollDirection: Axis.horizontal,
                // Kart gölgesi rayın altına taşar; varsayılan kırpma onu
                // kartın dibinde keskin bir çizgiyle keserdi. Ray tam
                // ekran genişliğinde: yatayda taşan kart zaten ekran dışı.
                clipBehavior: Clip.none,
                physics: _DurakFizigi(
                  duraklar: () => _geo?.duraklar ?? const <double>[0],
                ),
                padding: const EdgeInsets.fromLTRB(
                  _kYan,
                  RythoSpace.xs,
                  _kYan,
                  _kAltPay,
                ),
                child: IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (var i = 0; i < kartlar.length; i++) ...[
                        if (i > 0) const SizedBox(width: _kAra),
                        SizedBox(width: geo.genislik, child: kartlar[i]),
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  /// Başlık satırı + ray. Başlık yoksa gösterge (varsa) rayın üstünde
  /// sağa yaslı durur — konum yine aynı köşeden okunur.
  Widget _basliklaSar(Widget? gosterge, Widget ray) {
    final ust = widget.ustSatir;
    final Widget? baslik = ust != null
        ? ust(gosterge)
        : gosterge == null
            ? null
            : Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: _kYan - RythoSpace.xxs,
                ),
                child: Align(alignment: Alignment.centerRight, child: gosterge),
              );
    if (baslik == null) return ray;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [baslik, ray],
    );
  }

  Widget _gosterge(_Geometri geo) {
    final l10n = AppLocalizations.of(context);
    _cizilenSuruyor = _turSuruyor;
    // Boy hep düğmenin boyu: düğme yalnız otomatik geçişte var (Atlas
    // iskeletinde yok, hareket azaltmada yok) ve satır onunla uzayıp
    // kısalsaydı veri gelince başlık ve altındaki her şey zıplardı.
    return SizedBox(
      height: _kDugme,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          AnimatedBuilder(
            animation: _bekleme,
            builder: (context, _) => _RayNoktalari(
              adet: geo.sonDurak + 1,
              konum: _durak,
              // Tur bu rayda dönerken etkin nokta okuma süresiyle dolar;
              // dönmüyorsa yalnız konumu söyler (dolu).
              oran: _turSuruyor ? _bekleme.value : 1,
              renk: widget.renk,
              onTap: _kartaGit,
            ),
          ),
          if (_dugmeGorunur)
            // WCAG 2.2.2: kendiliğinden hareket eden içeriğin durdurma
            // düğmesi. Etiket DURUMU değil EYLEMİ söyler (hikâyeyle aynı).
            // Tur durmuşken de görünür ("Oynat"): dokunuşla duran ray
            // kullanıcı isterse yeniden döner.
            IconButton(
              tooltip: _durduruldu ? l10n.storyPlay : l10n.storyPause,
              padding: EdgeInsets.zero,
              constraints: const BoxConstraints.tightFor(
                width: _kDugme,
                height: _kDugme,
              ),
              style: IconButton.styleFrom(
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              ),
              iconSize: _kDugmeSimgesi,
              icon: Icon(
                _durduruldu ? Icons.play_arrow_rounded : Icons.pause_rounded,
                semanticLabel: _durduruldu ? l10n.storyPlay : l10n.storyPause,
                color: RythoColors.parchmentDim,
              ),
              onPressed: _oynatDuraklat,
            ),
        ],
      ),
    );
  }
}

/// Rayın konum noktaları: geçilen ve gelecek duraklar küçük nokta, içinde
/// bulunulan uzun hap. Tur dönerken hap okuma süresiyle DOLAR — sıradaki
/// kartın ne zaman geleceği görünür.
///
/// Her nokta bir atlama düğmesi: ekran okuyucu "i/adet" duyar (eski bölmeli
/// göstergeden devralındı; çıplak `GestureDetector` rol vermiyordu).
class _RayNoktalari extends StatelessWidget {
  const _RayNoktalari({
    required this.adet,
    required this.konum,
    required this.oran,
    required this.renk,
    required this.onTap,
  });

  final int adet;
  final int konum;

  /// Etkin hapın doluluğu, 0–1.
  final double oran;
  final Color renk;
  final ValueChanged<int> onTap;

  @override
  Widget build(BuildContext context) {
    final sure = kapili(context, RythoMotion.base);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (var i = 0; i < adet; i++)
          Semantics(
            button: true,
            selected: i == konum,
            label: '${i + 1}/$adet',
            excludeSemantics: true,
            onTap: () => onTap(i),
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTap: () => onTap(i),
              child: AnimatedContainer(
                duration: sure,
                curve: Curves.easeOutCubic,
                width: _kNoktaHedefi + (i == konum ? _kEtkinNokta - _kNokta : 0),
                height: _kNoktaHedefi,
                alignment: Alignment.center,
                child: AnimatedContainer(
                  duration: sure,
                  curve: Curves.easeOutCubic,
                  width: i == konum ? _kEtkinNokta : _kNokta,
                  height: _kNokta,
                  clipBehavior: Clip.antiAlias,
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(RythoRadius.pill),
                    color: i == konum
                        ? renk.withValues(alpha: 0.35)
                        : RythoColors.parchment.withValues(alpha: 0.28),
                  ),
                  child: i == konum
                      ? Align(
                          alignment: Alignment.centerLeft,
                          child: FractionallySizedBox(
                            widthFactor: oran.clamp(0.0, 1.0),
                            heightFactor: 1,
                            child: ColoredBox(color: renk),
                          ),
                        )
                      : null,
                ),
              ),
            ),
          ),
      ],
    );
  }
}

/// Dizin satırının madalyonu: tonlanmış halka, içinde çizgi ikon (Atlas
/// "Tam rapor" satırı). Çap yazı ölçeğiyle büyür: yanındaki iki satırlık
/// başlıkla aynı boyda kalsın.
///
/// Raydaki kartlarda madalyonun yerini amblem aldı (`KartAmblemi`, sahip
/// isteği 2026-12-20: "kartlarda hiç görsel yok"); ışıklı disk sunuşu o
/// yüzden kalktı.
class KartMadalyonu extends StatelessWidget {
  const KartMadalyonu({
    super.key,
    required this.ikon,
    required this.renk,
  });

  final RythoIkon ikon;
  final Color renk;

  @override
  Widget build(BuildContext context) {
    final cap = MediaQuery.textScalerOf(context).scale(_kMadalyonCapi);
    // İkon madalyon çapının ~%55'i: tuvaldeki madalyonlarla aynı oran.
    final ikonBoyu = cap * 0.55;
    return Container(
      width: cap,
      height: cap,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: renk.withValues(alpha: 0.16),
        border: Border.all(color: renk.withValues(alpha: 0.5)),
      ),
      child: RythoIkonu(ikon,
          boyut: ikonBoyu,
          renk: Color.lerp(renk, Colors.white, 0.3)),
    );
  }
}

const double _kMadalyonCapi = 34;

/// Duraklara oturan kaydırma fiziği.
///
/// NEDEN `PageScrollPhysics` değil: sayfa fiziği `allowImplicitScrolling`i
/// kapatıyor ve ekran okuyucu ekran dışındaki karta kendiliğinden
/// kaydıramaz hâle geliyordu. Duraklar sabit sayfa genişliği de değil: son
/// durak kaydırma sınırı, son kart sağ kenara yaslanır.
///
/// Durak listesi bir FONKSİYON: `Scrollable` aynı türden yeni fiziği
/// konuma yeniden uygulamıyor, genişlik değişince (döndürme) eski örnek
/// bayat durakla kalırdı.
class _DurakFizigi extends ScrollPhysics {
  const _DurakFizigi({required this.duraklar, super.parent});

  final List<double> Function() duraklar;

  @override
  _DurakFizigi applyTo(ScrollPhysics? ancestor) =>
      _DurakFizigi(duraklar: duraklar, parent: buildParent(ancestor));

  double _hedef(ScrollMetrics p, double hiz, Tolerance t) {
    final liste = duraklar();
    final x = p.pixels;
    if (hiz > t.velocity) {
      for (final d in liste) {
        if (d > x + t.distance) return d;
      }
      return liste.last;
    }
    if (hiz < -t.velocity) {
      for (final d in liste.reversed) {
        if (d < x - t.distance) return d;
      }
      return liste.first;
    }
    var en = liste.first;
    for (final d in liste) {
      if ((d - x).abs() < (en - x).abs()) en = d;
    }
    return en;
  }

  @override
  Simulation? createBallisticSimulation(
    ScrollMetrics position,
    double velocity,
  ) {
    if ((velocity <= 0 && position.pixels <= position.minScrollExtent) ||
        (velocity >= 0 && position.pixels >= position.maxScrollExtent)) {
      return super.createBallisticSimulation(position, velocity);
    }
    final tolerans = toleranceFor(position);
    final hedef = _hedef(position, velocity, tolerans);
    if (hedef != position.pixels) {
      return ScrollSpringSimulation(
        spring,
        position.pixels,
        hedef,
        velocity,
        tolerance: tolerans,
      );
    }
    return null;
  }
}
