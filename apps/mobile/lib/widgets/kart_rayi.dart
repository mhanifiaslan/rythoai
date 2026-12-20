import 'dart:math' as math;

import 'package:flutter/gestures.dart' show kTouchSlop;
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../l10n/app_localizations.dart';
import '../theme/rytho_theme.dart';
import '../theme/rytho_tokens.dart';
import 'bolmeli_gosterge.dart';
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
class KartRayi extends StatefulWidget {
  const KartRayi({
    super.key,
    required this.kartlar,
    this.duzen = KartRayiDuzeni.tekKart,
    this.denetleyici,
    this.otomatik,
    this.renk = RythoColors.lilac,
  });

  final List<Widget> kartlar;
  final KartRayiDuzeni duzen;

  /// Dışarıdan karta götürme (bildirim niyeti, "önemli gün" dokunuşu).
  final KartRayiDenetleyici? denetleyici;

  /// Günlük tek tur. `null` → ray yalnız elle kayar.
  final OtomatikGecis? otomatik;

  /// Göstergenin dolum rengi.
  final Color renk;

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

  /// [indeks]. kartı görünür yapar ve günün turunu BİTİRİR: dışarıdan
  /// yönlendirilen kullanıcının önünden kart kaydırılmaz.
  void karta(int indeks) {
    final durum = _durum;
    if (durum == null || !durum.mounted) {
      _bekleyen = indeks;
      return;
    }
    durum._kartaGit(indeks);
  }
}

/// Günde bir kez, kartları okuma süresiyle tek tur gezdiren otomatik geçiş.
///
/// Kural seti ("tek tur", sahip kararı 2026-12-19): son kartta DURUR, başa
/// sarmaz; bir anahtar için günde bir kez koşar; ilk dokunuşta kalıcı olarak
/// biter. Hiç koşmadığı hâller (hareket azaltma, ekran okuyucu gezinmesi,
/// sekme arkada, üstte başka sayfa, uygulama arka planda, ray ekranda
/// değil, dış liste kayıyor) [_KartRayiState] içinde.
class OtomatikGecis {
  const OtomatikGecis({
    required this.anahtar,
    required this.bekleme,
    required this.etkin,
    this.surum = '',
  });

  /// Kalıcı kaydın anahtarı (ör. `gok`, `atlas.banaDair`). Sabit kalmalı:
  /// içine günlük değişen bir şey konursa tercih deposu her gün bir anahtar
  /// büyür — değişen kısım [surum]a gider.
  final String anahtar;

  /// Aynı gün içinde içerik DEĞİŞİRSE tur yeniden hak edilir (Gökyüzü'nde
  /// sinyal parmak izi). Boş → yalnız gün.
  final String surum;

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

/// Gösterge bölmesi: 24 dp dokunma hedefinin (WCAG 2.5.8) üstünde.
const double _kBolmeGenisligi = 28;

/// Gösterge satırı SABİT boyda: duraklat düğmesi tur bitince kaybolur ve
/// satır kısalsaydı altındaki her şey zıplardı. 44 = iOS dokunma tabanı.
const double _kGostergeYuksekligi = 44;

/// Rayın bu kadarı görünmüyorsa tur başlamaz: yarısı ekran dışında kayan
/// kart, kullanıcının görmediği bir yerde "okundu" sayılırdı.
const double _kGorunurlukOrani = 0.8;

/// Ekrandaki tek tur sahibi. Atlas'ta üç ray aynı anda görünebilir; üçü
/// birden kayarsa sayfa kıpırdar ve hiçbiri okunmaz. Sahip bırakınca
/// (tur bitti, ray ekrandan çıktı) sıradaki ray değerlendirir.
final ValueNotifier<Object?> _turSahibi = ValueNotifier<Object?>(null);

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
    with SingleTickerProviderStateMixin, WidgetsBindingObserver {
  final _kaydirma = ScrollController();

  /// Duraktaki bekleme. Zamanlayıcı DEĞİL denetleyici: göstergenin dolumu
  /// ve geçiş anı aynı saatten okunur. Kapı kapanınca AÇIKÇA durdurulur ve
  /// sıfırlanır — susturulmuş bir ticker zamanı saymaya devam eder
  /// (`ticker.dart`), sekmeye dönüldüğünde kart bir anda atlardı.
  late final AnimationController _bekleme;

  _Geometri? _geo;
  int _durak = 0;

  /// Kalıcı: kullanıcı dokundu, dışarıdan yönlendirildi ya da son karta
  /// varıldı. Bir daha bu örnekte tur yok.
  bool _turBitti = false;

  /// Kullanıcı "Duraklat"a bastı (kalıcı değil, "Oynat" sürdürür).
  bool _duraklatildi = false;

  /// Parmak rayın üstünde: dokunuş mu dikey kaydırma mı henüz belli değil.
  /// O arada kart altından kaymasın; bekleme durur ama SIFIRLANMAZ.
  bool _parmakta = false;
  Offset? _basilan;

  /// AÇILIŞTA okunan hüküm: bugün bu anahtarla tur yapılmış mı; `null` →
  /// henüz okunmadı. Kendi turumuzun yazdığı işaret bunu DEĞİŞTİRMEZ —
  /// değiştirseydi tur ilk geçişte kendi kapısını kapatır, ikinci karta
  /// hiç gitmezdi (ölçüldü: tek geçişten sonra düğme kalkıyordu).
  bool? _bugunYapildi;

  /// Bu örnek bugünü işaretledi mi (yazma bir kez).
  bool _isaretlendi = false;
  bool _tercihOkunuyor = false;
  bool _gecisSuruyor = false;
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
      _turBitti = true;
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
    _sonraDegerlendir();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) =>
      _sonraDegerlendir();

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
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

  bool get _turSerbest =>
      widget.otomatik != null && !_turBitti && _bugunYapildi == false;

  String get _bugun => DateTime.now().toIso8601String().substring(0, 10);

  String get _tercihAnahtari => 'kartRayi.tur.${widget.otomatik!.anahtar}';

  String get _tercihDegeri => '$_bugun|${widget.otomatik!.surum}';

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

  Future<void> _tercihleriOku() async {
    if (_tercihOkunuyor) return;
    _tercihOkunuyor = true;
    bool yapildi;
    try {
      final t = await SharedPreferences.getInstance();
      yapildi = t.getString(_tercihAnahtari) == _tercihDegeri;
    } catch (_) {
      // Depo okunamıyorsa tur YOK: emin olunamayan bir günde ikinci tur
      // kullanıcıya hareket dayatır, eksik tur kimseye zarar vermez.
      yapildi = true;
    }
    if (!mounted) return;
    _bugunYapildi = yapildi;
    _degerlendir();
  }

  Future<void> _bugunuIsaretle() async {
    if (widget.otomatik == null || _isaretlendi || _bugunYapildi == true) {
      return;
    }
    _isaretlendi = true;
    final anahtar = _tercihAnahtari;
    final deger = _tercihDegeri;
    try {
      final t = await SharedPreferences.getInstance();
      await t.setString(anahtar, deger);
    } catch (_) {
      // Kayıt düşerse en kötü hâl yarın değil bugün bir tur daha.
    }
  }

  void _degerlendir() {
    if (!mounted || _gecisSuruyor) return;
    final bekleyen = _bekleyenIndeks;
    if (bekleyen != null && _geo != null) {
      _bekleyenIndeks = null;
      _kartaGit(bekleyen);
      return;
    }
    final dugmeOnce = _dugmeGorunur;
    if (widget.otomatik != null && !_turBitti && _bugunYapildi == null) {
      if (_kosullarUygun()) _tercihleriOku();
      return;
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
      if (_duraklatildi || _parmakta) {
        _bekleme.stop();
      } else if (!_bekleme.isAnimating) {
        if (_bekleme.value == 0) {
          _bekleme.duration = widget.otomatik!.bekleme(_durak);
        }
        _bekleme.forward();
      }
    }
    if (dugmeOnce != _dugmeGorunur) setState(() {});
  }

  bool get _dugmeGorunur => _turSerbest && _sahip;

  void _beklemeDurumu(AnimationStatus durum) {
    if (durum == AnimationStatus.completed) _ilerle();
  }

  Future<void> _ilerle() async {
    final geo = _geo;
    if (geo == null || !mounted) return;
    final hedef = _durak + 1;
    if (hedef > geo.sonDurak) {
      _turuBitir();
      return;
    }
    // İlk GERÇEK geçişte işaretlenir: tur başlamadan sekmeden çıkan
    // kullanıcı bir şey görmedi, hakkı yanmaz.
    _bugunuIsaretle();
    _gecisSuruyor = true;
    _bekleme.value = 0;
    // Geçiş sırasında kartlara dokunuş YUTULUR (`DrivenScrollActivity`
    // işaretçiyi yok sayar): altından kayan karta basan, niyet etmediği
    // kartı açmaz.
    await konumaGit(_kaydirma, context, geo.ofset(hedef));
    if (!mounted) return;
    _gecisSuruyor = false;
    if (hedef >= geo.sonDurak) {
      _turuBitir();
    } else {
      _degerlendir();
    }
  }

  void _turuBitir() {
    if (_turBitti) return;
    _turBitti = true;
    _bekleme.stop();
    _bekleme.value = 0;
    _bugunuIsaretle();
    if (_sahip) _turSahibi.value = null;
    if (mounted) setState(() {});
  }

  void _kartaGit(int indeks) {
    _turuBitir();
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
    setState(() => _duraklatildi = !_duraklatildi);
    _degerlendir();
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
      return Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: _kYan,
          vertical: RythoSpace.xs,
        ),
        child: IntrinsicHeight(child: kartlar.single),
      );
    }

    return LayoutBuilder(
      builder: (context, kisit) {
        final geo = _olc(kisit.maxWidth, kartlar.length, olcek);
        _geo = geo;
        if (_durak > geo.sonDurak) _durak = geo.sonDurak;

        if (geo.sigiyor) {
          return Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: _kYan,
              vertical: RythoSpace.xs,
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
          );
        }

        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // Rayda DOKUNUŞ ya da YATAY kaydırma turu KALICI bitirir: kullanıcı
            // kartlarla ilgilenmeye başladı. Rayın üstünden başlayan DİKEY
            // kaydırma bitirmez — sayfayı kaydırmak için parmak çoğu zaman
            // tam buraya iner; o yalnız bekletir (dış liste kayarken kapı
            // kapalı). `translucent`: geçiş sırasında iç kaydırıcı işaretçiyi
            // yok sayarken de dokunuş buraya ulaşmalı.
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
                  _turuBitir();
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
                  if (n.dragDetails != null) _turuBitir();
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
                    0,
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
            _gosterge(geo),
          ],
        );
      },
    );
  }

  Widget _gosterge(_Geometri geo) {
    final l10n = AppLocalizations.of(context);
    final adet = geo.sonDurak + 1;
    return SizedBox(
      height: _kGostergeYuksekligi,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: _kYan - RythoSpace.xxs),
        child: Row(
          children: [
            SizedBox(
              width: adet * _kBolmeGenisligi,
              child: AnimatedBuilder(
                animation: _bekleme,
                builder: (context, _) => BolmeliGosterge(
                  adet: adet,
                  konum: _durak,
                  // Tur sürerken bölme okuma süresiyle dolar; tur yokken
                  // gösterge yalnız konum söyler (buraya kadar dolu).
                  oran: _bekleme.isAnimating || _duraklatildi || _parmakta
                      ? _bekleme.value
                      : 1,
                  renk: widget.renk,
                  yatayDolgu: 0,
                  onTap: _kartaGit,
                ),
              ),
            ),
            const Spacer(),
            if (widget.otomatik != null)
              SizedBox.square(
                dimension: _kGostergeYuksekligi,
                // WCAG 2.2.2: kendiliğinden hareket eden içeriğin durdurma
                // düğmesi. Etiket DURUMU değil EYLEMİ söyler (hikâyeyle aynı).
                child: _dugmeGorunur
                    ? IconButton(
                        tooltip: _duraklatildi
                            ? l10n.storyPlay
                            : l10n.storyPause,
                        padding: EdgeInsets.zero,
                        visualDensity: VisualDensity.compact,
                        icon: Icon(
                          _duraklatildi
                              ? Icons.play_arrow_rounded
                              : Icons.pause_rounded,
                          semanticLabel: _duraklatildi
                              ? l10n.storyPlay
                              : l10n.storyPause,
                          color: RythoColors.parchmentDim,
                        ),
                        onPressed: _oynatDuraklat,
                      )
                    : null,
              ),
          ],
        ),
      ),
    );
  }
}

/// Raydaki kartın madalyonu: renkle tonlanmış daire, içinde çizgi ikon.
///
/// Gökyüzü kartında tema rengini, Atlas karosunda lilayı taşır. İki ekran
/// ayrı daire çizseydi boyutları ilk değişiklikte ayrışırdı ("aynı kavram
/// için TEK bileşen", sahip kuralı 2026-10-10). Çap yazı ölçeğiyle büyür:
/// yanındaki iki satırlık başlıkla aynı boyda kalsın.
///
/// İki sunuş (sahip kararı 2026-12-20, "karma"): [isikli] tema kartının
/// madalyonu — renkli disk, koyu çizgi, ışıma; varsayılan çizgi sunuşu
/// Atlas karoları ve küçük yüzeyler için — tonlu halka, açık çizgi. Yedi
/// parlayan disk yan yana gelince (Atlas) hiçbiri öne çıkmazdı; ışık yalnız
/// tek başına duran tema kartında.
class KartMadalyonu extends StatelessWidget {
  const KartMadalyonu({
    super.key,
    required this.ikon,
    required this.renk,
    this.isikli = false,
  });

  final RythoIkon ikon;
  final Color renk;
  final bool isikli;

  @override
  Widget build(BuildContext context) {
    final cap = MediaQuery.textScalerOf(context)
        .scale(isikli ? _kIsikliCap : _kMadalyonCapi);
    // İkon madalyon çapının ~%55'i: tuvaldeki madalyonlarla aynı oran.
    final ikonBoyu = cap * 0.55;
    if (isikli) {
      return Container(
        width: cap,
        height: cap,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [Color.lerp(renk, Colors.white, 0.5)!, renk],
          ),
          boxShadow: [
            BoxShadow(color: renk.withValues(alpha: 0.45), blurRadius: 18),
          ],
        ),
        // Koyu çizgi: diskin rengi her temada açık, ikon onun koyusu.
        // Hesaplandı (WCAG oranı, 2026-12-20): beyaz çizgi altın ve yeşil
        // diskte 1,3–1,7:1 (görünmez); koyu çizgi dört temada 4,75–10,5:1.
        child: RythoIkonu(ikon,
            boyut: ikonBoyu,
            kalinlik: 1.9,
            renk: Color.lerp(renk, RythoColors.ink, 0.8)),
      );
    }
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
const double _kIsikliCap = 38;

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
