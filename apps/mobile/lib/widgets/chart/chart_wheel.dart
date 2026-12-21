/// Etkileşimli çark (HI-turu HA6) — NatalWheel'in varisi.
///
/// Jest ve çizim AYNI [WheelLayout] nesnesini tüketir: dokunduğun şey
/// çizilen şeydir (eski çarkın "Venüs'e dokun, Merkür açılsın" kusuru
/// sınıf olarak öldü). Pinch-zoom kendi durumumuzla yapılır —
/// InteractiveViewer BİLEREK yok: raster katmanı büyüttüğü için metin
/// 4x'te bulanıyor (bilinen #88467 ölçek sıçraması da cabası); burada
/// zoom "geometriyi büyüt" demek, metin her ölçekte NET kalır.
///
/// Serbest DÖNDÜRME yok: Asc-solda konvansiyonu çarkı okunur kılan
/// şeydir; hiçbir profesyonel yazılım döndürmez.
///
/// Yakınlaştırma görünür düğmelerle de yapılabilir ([CarkDenetleyici]):
/// iki parmak hareketi keşfedilmeyen bir jestti ve tek elle, ekran
/// okuyucuyla ya da büyütme açıkken hiç yapılamıyordu.
library;

import 'dart:ui' as ui;

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';

import '../../l10n/app_localizations.dart';
import '../../theme/rytho_tokens.dart';
import '../motion.dart';
import 'chart_data.dart';
import 'chart_palette.dart' show kCarkZemini;
import 'wheel_layout.dart';
import 'wheel_painter.dart';

class ChartWheel extends StatefulWidget {
  const ChartWheel({
    super.key,
    required this.data,
    required this.size,
    this.onPlanetTap,
    this.onAspectTap,
    this.onTap,
    this.filter = WheelAspectFilter.all,
    this.maxOrb = 8.0,
    this.showMinors = false,
    this.selection = WheelSelection.none,
    this.interactive = true,
    this.animate = true,
    this.zemin = false,
    this.denetleyici,
  });

  final ChartData data;
  final double size;

  final void Function(GlyphPlacement placement)? onPlanetTap;
  final void Function(ChartAspect aspect)? onAspectTap;

  /// SALT ÖNİZLEME: verilirse çarkın neresine dokunulursa dokunulsun
  /// gezegen/açı çözümlemesi YAPILMAZ, yalnız bu çağrılır (gömülü çark
  /// Harita İnceleme'yi açar). Çark o zaman erişilebilirlikte DÜĞME olur.
  ///
  /// NEDEN: gömülü çark iki etkileşim modeli taşıyordu — gezegene dokun
  /// alt-sayfa, altındaki düğme İnceleme. Aynı yüzeyde iki fiil; dokunan
  /// kişi hangisini aldığını önceden bilemiyordu. Alt-sayfa artık yalnız
  /// İnceleme'de. Varsayılan null: `onPlanetTap`/`onAspectTap` eski
  /// davranışıyla çalışır, öteki tüketiciler kendi turunda göçer.
  final VoidCallback? onTap;

  final WheelAspectFilter filter;
  final double maxOrb;
  final bool showMinors;
  final WheelSelection selection;

  /// false: gömülü küçük çark (zoom/pan kapalı). Dokunma [onTap] varsa
  /// ona, yoksa gezegen/açı geri çağrılarına gider.
  final bool interactive;

  /// false: dışa aktarım/kayıt kipi — süpürme animasyonu YOK, ilk kare
  /// TAM çizilir (renderCard progress≈0'da boş kare yakalıyordu).
  final bool animate;

  /// true: çark jant içi düz koyu plakanın ([kCarkZemini]) üstünde çizilir.
  ///
  /// Varsayılan KAPALI çünkü paylaşım kartı kendi koyu degradesini çiziyor
  /// ve görüntüsü bu turda değişmemeli; ekrandaki çarklar (kalkık kart ya
  /// da hareketli yıldız alanı üstünde duranlar) açar.
  final bool zemin;

  /// Görünür yakınlaştırma düğmeleri için (yalnız [interactive] çarkta
  /// etkili). Verilmezse jestler yine çalışır.
  final CarkDenetleyici? denetleyici;

  @override
  State<ChartWheel> createState() => _ChartWheelState();
}

/// Yakınlaştırmanın sınırları ve düğme adımı. Jest de düğme de AYNI
/// sınırlara bağlı: düğmeyle varılan ölçek parmakla aşılamaz ve tersi.
const double kCarkZoomEnAz = 1.0;
const double kCarkZoomEnCok = 4.0;

/// Düğme başına çarpan: 1 → 1,5 → 2,25 → 3,4 → 4. Derece etiketleri
/// küçük çarkta 1,5'te geri gelir ([kDereceEtiketiZoomEsigi]) — ilk
/// basış onları açar, dakikalar (zoom ≥ 2) ikinci basışta gelir.
const double kCarkZoomAdimi = 1.5;

/// Çarkın yakınlaştırmasını dışarıdan süren ve durumunu yayan denetleyici.
///
/// Durum çarkın KENDİSİNDE kalır (jestler oraya yazıyor); denetleyici
/// yalnız komut iletir ve değişince dinleyicilerini uyarır. Böylece
/// düğmenin "yakınlaştırılamaz" hâli parmakla varılan ölçeği de görür —
/// iki ayrı sayaç tutulsaydı biri ötekinden habersiz kalırdı.
class CarkDenetleyici extends ChangeNotifier {
  _ChartWheelState? _cark;

  /// Şu anki ölçek; bağlı çark yoksa 1.
  double get zoom => _cark?._zoom ?? kCarkZoomEnAz;

  /// Eşitlik değil eşik: çarpım adımları kayan noktada tam 4'e oturmaz.
  bool get yakinlasabilir => zoom < kCarkZoomEnCok - 1e-6;
  bool get uzaklasabilir => zoom > kCarkZoomEnAz + 1e-6;

  void yakinlastir() => _cark?._adimla(kCarkZoomAdimi);
  void uzaklastir() => _cark?._adimla(1 / kCarkZoomAdimi);
  void sifirla() => _cark?._resetZoom();

  void _bagla(_ChartWheelState cark) => _cark = cark;

  void _coz(_ChartWheelState cark) {
    if (identical(_cark, cark)) _cark = null;
  }

  void _bildir() => notifyListeners();
}

class _ChartWheelState extends State<ChartWheel>
    with SingleTickerProviderStateMixin {
  late final AnimationController _sweep =
      AnimationController(vsync: this, duration: RythoMotion.sweep);

  double _zoom = 1.0;
  Offset _pan = Offset.zero;
  double _zoomBasi = 1.0;

  WheelLayout? _layout;
  ui.Picture? _static;
  final _textCache = GlyphTextCache();
  Object? _layoutKey;

  @override
  void initState() {
    super.initState();
    widget.denetleyici?._bagla(this);
    if (widget.animate) {
      _sweep.forward();
    } else {
      _sweep.value = 1.0;
    }
  }

  @override
  void didUpdateWidget(ChartWheel eski) {
    super.didUpdateWidget(eski);
    if (!identical(eski.denetleyici, widget.denetleyici)) {
      eski.denetleyici?._coz(this);
      widget.denetleyici?._bagla(this);
    }
  }

  @override
  void dispose() {
    widget.denetleyici?._coz(this);
    _sweep.dispose();
    _static = null;
    super.dispose();
  }

  /// Geometri yalnız (veri, boyut, zoom) değişince yeniden hesaplanır;
  /// statik katman da onunla birlikte kaydedilir (zemin de onun parçası).
  WheelLayout _ensureLayout() {
    final key = (widget.data, widget.size, _zoom, widget.zemin);
    if (_layout == null || _layoutKey != key) {
      _layoutKey = key;
      _layout = WheelLayout.compute(
          Size.square(widget.size * _zoom), widget.data,
          zoom: _zoom);
      _static = recordStaticLayer(_layout!, _textCache,
          zemin: widget.zemin ? kCarkZemini : null);
    }
    return _layout!;
  }

  Offset _toScene(Offset local) => local - _pan;

  void _onTapUp(TapUpDetails d) {
    if (widget.onTap != null) {
      widget.onTap!();
      return;
    }
    final hit = _ensureLayout().hitTest(_toScene(d.localPosition));
    if (hit == null) return;
    if (hit.placement != null) {
      widget.onPlanetTap?.call(hit.placement!);
    } else if (hit.segment != null) {
      widget.onAspectTap?.call(hit.segment!.aspect);
    }
  }

  void _onScaleStart(ScaleStartDetails d) {
    _zoomBasi = _zoom;
  }

  void _onScaleUpdate(ScaleUpdateDetails d) {
    if (!widget.interactive) return;
    final onceki = _zoom;
    setState(() {
      final yeniZoom =
          (_zoomBasi * d.scale).clamp(kCarkZoomEnAz, kCarkZoomEnCok);
      _odakliOlcekle(yeniZoom, d.localFocalPoint);
      _pan = _clampPan(_pan + d.focalPointDelta);
    });
    if (_zoom != onceki) widget.denetleyici?._bildir();
  }

  /// Odak sabit kalsın: [odak] (yerel) ölçek sonrası da aynı yerel
  /// konuma düşer. Jest parmakların ortasını, düğme seçimi verir.
  void _odakliOlcekle(double yeniZoom, Offset odak) {
    if (yeniZoom == _zoom) return;
    _pan = odak - (odak - _pan) * (yeniZoom / _zoom);
    _zoom = yeniZoom;
  }

  /// Düğme adımı. Odak seçili gezegen (ya da seçili açının orta noktası):
  /// "Güneş'e bak, büyüt" denince Güneş yerinde kalır, kaçmaz. Seçim
  /// yoksa görünür alanın ortası — çark kenara kaymadan büyür.
  void _adimla(double carpan) {
    if (!widget.interactive) return;
    final yeniZoom = (_zoom * carpan).clamp(kCarkZoomEnAz, kCarkZoomEnCok);
    if (yeniZoom == _zoom) return;
    setState(() {
      _odakliOlcekle(yeniZoom, _secimOdagi() ?? Offset(widget.size / 2,
          widget.size / 2));
      _pan = _clampPan(_pan);
    });
    widget.denetleyici?._bildir();
  }

  /// Seçimin YEREL (kaydırılmış) konumu; seçim yoksa ya da çizimde
  /// bulunamazsa null.
  Offset? _secimOdagi() {
    final secim = widget.selection;
    if (secim.isEmpty) return null;
    final layout = _ensureLayout();
    if (secim.pointName != null) {
      for (final halka in layout.placements) {
        for (final g in halka) {
          if (secim.isPoint(g)) return g.center + _pan;
        }
      }
      return null;
    }
    for (final s in layout.segments) {
      final a = s.aspect;
      if (a.p1 == secim.aspect!.p1 &&
          a.p2 == secim.aspect!.p2 &&
          a.kind == secim.aspect!.kind) {
        return Offset.lerp(s.a, s.b, 0.5)! + _pan;
      }
    }
    return null;
  }

  Offset _clampPan(Offset p) {
    final tasma = widget.size * (_zoom - 1);
    return Offset(p.dx.clamp(-tasma, 0.0), p.dy.clamp(-tasma, 0.0));
  }

  void _resetZoom() {
    if (!widget.interactive) return;
    if (_zoom == kCarkZoomEnAz && _pan == Offset.zero) return;
    setState(() {
      _zoom = kCarkZoomEnAz;
      _pan = Offset.zero;
    });
    widget.denetleyici?._bildir();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final hareketsiz = reduceMotion(context);
    if (hareketsiz && _sweep.value < 1.0) _sweep.value = 1.0;

    final layout = _ensureLayout();

    final cizim = ClipRect(
      child: SizedBox(
        width: widget.size,
        height: widget.size,
        child: AnimatedBuilder(
          animation: _sweep,
          builder: (_, _) => CustomPaint(
            size: Size.square(widget.size),
            painter: _PannedPainter(
              pan: _pan,
              inner: RythoWheelPainter(
                layout: layout,
                staticLayer: _static!,
                textCache: _textCache,
                progress: hareketsiz
                    ? 1.0
                    : Curves.easeOutCubic.transform(_sweep.value),
                filter: widget.filter,
                maxOrb: widget.maxOrb,
                showMinors: widget.showMinors,
                selection: widget.selection,
              ),
            ),
          ),
        ),
      ),
    );

    return Semantics(
      label: l10n.chartWheelSemantics(
          layout.data.rings.length, layout.data.aspects.length),
      // Salt önizlemede çark tek bir eylemin yüzeyi: ekran okuyucu onu
      // düğme olarak duyar ve etkinleştirince İnceleme açılır.
      button: widget.onTap != null,
      onTap: widget.onTap,
      child: ExcludeSemantics(
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTapUp: _onTapUp,
          // Çift dokunuş yalnız yakınlaştırılabilen çarkta: salt
          // önizlemede sıfırlanacak zoom yok, ama kayıtlı bir çift-dokunuş
          // tanıyıcısı her tekli dokunuşu ~300 ms bekletiyordu —
          // İnceleme'yi açan dokunuş gecikmeli hissediliyordu.
          onDoubleTap: widget.interactive ? _resetZoom : null,
          child: widget.interactive ? _olcekJesti(context, cizim) : cizim,
        ),
      ),
    );
  }

  /// Pinch + sürükleme. `GestureDetector`ın `onScale*`ı yerine ayrı bir
  /// tanıyıcı çünkü eşiği ölçeğe göre değişiyor:
  ///
  /// Yakınken (zoom > 1) tek parmak sürüklemesi SAYFANIN değil çarkın
  /// olmalı. Varsayılan eşiklerde ölçek tanıyıcısı kaydırmayı 36 px'te
  /// (`kPanSlop`) kabul ediyor, sayfanın dikey sürüklemesi 18 px'te
  /// (`kTouchSlop`) — yani yakınlaştırılmış çarkı yukarı/aşağı gezmek
  /// isteyen parmak sayfayı kaydırıyordu; yalnız yatay sürükleme çarka
  /// gidiyordu. Yakınken eşik 12 px'e iner ve çark yarışı önce kazanır.
  /// Zoom 1'de varsayılan kalır: kaydırılacak bir şey yok, dikey sürükleme
  /// sayfanındır. Dokunuş eşiği (18 px) bu ayardan etkilenmez — ayar
  /// yalnız bu tanıyıcıya verilir.
  Widget _olcekJesti(BuildContext context, Widget child) {
    final yakin = _zoom > kCarkZoomEnAz;
    final varsayilan = MediaQuery.maybeGestureSettingsOf(context);
    return RawGestureDetector(
      gestures: {
        ScaleGestureRecognizer:
            GestureRecognizerFactoryWithHandlers<ScaleGestureRecognizer>(
          () => ScaleGestureRecognizer(debugOwner: this),
          (t) => t
            ..onStart = _onScaleStart
            ..onUpdate = _onScaleUpdate
            ..gestureSettings = yakin
                ? const DeviceGestureSettings(touchSlop: kCarkYakinSurukleEsigi)
                : varsayilan,
        ),
      },
      child: child,
    );
  }
}

/// Yakın çarkta ölçek tanıyıcısının dokunma eşiği; kaydırma eşiği bunun
/// iki katı (12 px) — sayfanın dikey sürükleme eşiğinin (18 px) altında.
const double kCarkYakinSurukleEsigi = 6.0;

/// Pan kaydırmasını uygular; isabet testi [_ChartWheelState._toScene] ile
/// AYNI dönüşümü kullanır — çizim ve dokunma yine tek kaynaktan.
class _PannedPainter extends CustomPainter {
  _PannedPainter({required this.pan, required this.inner});

  final Offset pan;
  final RythoWheelPainter inner;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.translate(pan.dx, pan.dy);
    inner.paint(canvas, size);
    canvas.restore();
  }

  @override
  bool shouldRepaint(_PannedPainter old) =>
      old.pan != pan || old.inner.shouldRepaint(inner);
}
