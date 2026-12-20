import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';

import '../theme/rytho_theme.dart';
import '../theme/rytho_tokens.dart';
import 'atlas_widgets.dart' show AstrolabeSpinner;

/// Hareket yardımcıları (R12-A0).
///
/// Bu dosyadan önce beş ekran aynı stagger yardımcısını kopyalayıp farklı
/// adımlarla (40/60/70/130/140ms) çalıştırıyordu ve sistemin "animasyonları
/// azalt" tercihi hiçbir yerde okunmuyordu. Giriş animasyonunun tek varisi
/// [RythoReveal], uzun bekleyişlerin tek sahnesi [StagedWaiting], erişilebilir
/// hareketin tek kapısı [reduceMotion] artık burada.

/// Sistem "animasyonları azalt" diyor mu — merkezi kapı.
///
/// Sürekli dönen animatörler (yıldız alanı, usturlap, nefes butonu) bu kapı
/// açıkken TEK statik karede durur; giriş animasyonları hiç kurulmaz.
/// Vestibüler rahatsızlığı olan kullanıcı için bu bir süs tercihi değil,
/// kullanılabilirlik şartı.
bool reduceMotion(BuildContext context) =>
    MediaQuery.of(context).disableAnimations;

/// Örtük animatörler için kapı: `AnimatedScale`, `AnimatedOpacity`,
/// `AnimatedCrossFade` gibi süre alan her çağrı süresini buradan alır —
/// hareket azaltma açıkken `Duration.zero` (anında).
///
/// NEDEN: [reduceMotion] yalnız `.animate()` zincirlerini kapatıyordu;
/// örtük animatörler çıplak süreyle kapısız çalışıyordu (ölçüldü: dock
/// ölçeği 320 ms, sekme geçişi 280 ms, hikâye sayfa kaydırması). Kapı tek
/// satır olunca çağrı yerinde gerekçe aramak gerekmiyor.
///
/// ⚠️ `animateToPage` BU KAPIYLA DOĞRUDAN BESLENMEZ: sıfır süreyi assert ile
/// reddeder (`DrivenScrollActivity`, `duration > Duration.zero`) — hareket
/// azaltan kullanıcı ilk sayfa geçişinde takılırdı (ölçüldü 2026-10-10,
/// sihirbaz_adimlar_test). Sayfa geçişi için [sayfayaGit] kullanılır; o,
/// sıfırda doğru fiile (`jumpToPage`) düşer.
Duration kapili(BuildContext context, Duration sure) =>
    reduceMotion(context) ? Duration.zero : sure;

/// Sayfa geçişi: hareket açıkken kaydırma, azaltılmışken anında atlama.
///
/// NEDEN iki fiil: `animateToPage` sıfır süreyi KABUL ETMEZ (bkz. [kapili]).
/// İki ekran (onboarding sihirbazı, burç hikâyesi) aynı kararı ayrı ayrı
/// veriyordu ve hikâye vermiyordu — çıplak `animateToPage` hareket
/// azaltmada fırlardı. Karar tek yerde; çağıran yalnız hedefi söyler.
void sayfayaGit(
  PageController sayfa,
  BuildContext context,
  int hedef, {
  Duration? sure,
  Curve curve = Curves.easeOutCubic,
}) {
  final s = kapili(context, sure ?? RythoMotion.route);
  if (s == Duration.zero) {
    sayfa.jumpToPage(hedef);
  } else {
    sayfa.animateToPage(hedef, duration: s, curve: curve);
  }
}

/// Serbest kaydırma (sayfasız): [sayfayaGit]in `ScrollController` hâli.
///
/// NEDEN ayrı fiil gerekmiyor: `ScrollPosition.moveTo` süre sıfırsa kendisi
/// `jumpTo`ya düşüyor, `animateTo` ise sıfırı [sayfayaGit]teki gibi assert
/// ile reddediyor (`DrivenScrollActivity`). Yani doğru fiil `moveTo` ve
/// kapı süreyi verir; çağıran `animateTo` yazarsa hareket azaltan kullanıcı
/// ilk geçişte takılırdı. Hedef kenarlara kıstırılır: kart rayının son
/// durağı kaydırma sınırıdır, hesaplanan ofset onu aşabilir.
Future<void> konumaGit(
  ScrollController kaydirma,
  BuildContext context,
  double hedef, {
  Duration? sure,
  Curve curve = Curves.easeOutCubic,
}) {
  if (!kaydirma.hasClients) return Future.value();
  return kaydirma.position.moveTo(hedef,
      duration: kapili(context, sure ?? RythoMotion.route), curve: curve);
}

/// Dakikada okunan kelime — Türkçe için ölçülen aralığın alt ucu (200-250).
/// Alt uç bilinçli: hızlı okuyan zaten kaydırır, yavaş okuyanın metni
/// altından kaymamalı.
const int kKelimeDakika = 200;

/// Bir metnin kendiliğinden geçen bir yüzeyde ekranda kalma süresi —
/// burç hikâyesinin sayfası ve kart rayının kartı aynı kuralla bekler.
///
/// Alt sınır kısa metnin bir anda geçip gitmesini, üst sınır da uzun metnin
/// akışı durmuş gibi göstermesini engelliyor. Hikâyeden buraya taşındı:
/// ikinci okuyucusu (kart rayı) doğunca kural iki yerde yaşamasın.
Duration okumaSuresi(String metin) {
  final kelime = metin.trim().isEmpty
      ? 0
      : metin.trim().split(RegExp(r'\s+')).length;
  final saniye = kelime * 60 / kKelimeDakika;
  return Duration(milliseconds: (saniye.clamp(6, 30) * 1000).round());
}

/// Kademeli giriş — kopyala-yapıştır stagger sayaçlarının tek varisi.
///
/// `RythoReveal(index: i, child: ...)`: öğe [index] sırasına göre
/// `RythoMotion.stagger` katıyla gecikir, `slow` sürede belirir ve
/// [slide] kadar aşağıdan `enter` eğrisiyle yerine oturur.
/// Reduce-motion açıkken çocuk çıplak döner — gecikme dahil hiçbir şey yok
/// (geciken görünmezlik, animasyonsuzluktan daha rahatsız edicidir).
class RythoReveal extends StatelessWidget {
  const RythoReveal({
    super.key,
    required this.child,
    this.index = 0,
    this.slide = 0.06,
  });

  final Widget child;

  /// Stagger sırası: 0 ilk blok, 1 bir adım gecikir...
  final int index;

  /// slideY başlangıcı (yükseklik oranı). 0 verilirse yalnız fade.
  final double slide;

  @override
  Widget build(BuildContext context) {
    if (reduceMotion(context)) return child;
    var zincir = child
        .animate(delay: RythoMotion.stagger * index)
        .fadeIn(duration: RythoMotion.slow);
    if (slide != 0) {
      zincir = zincir.slideY(begin: slide, curve: RythoMotion.enter);
    }
    return zincir;
  }
}

/// Aşama metinli bekleme sahnesi — `_FirasaWaiting`'in genelleştirilmiş hâli
/// (Revize R5'te yüz okuma için bulunan çözüm, R12'de tüm uzun bekleyişlere).
///
/// Usturlap döner, altında [stages] metinleri [interval] arayla değişir ve
/// SON aşamada DURUR: dönüp başa saran metin "takıldı" hissi verir. Uydurma
/// yüzde çubuğu yok — sürecin süresi LLM'e bağlı ve bilinmiyor; bilmediğimiz
/// şeyi biliyormuş gibi göstermiyoruz.
class StagedWaiting extends StatefulWidget {
  const StagedWaiting({
    super.key,
    required this.stages,
    this.interval = RythoMotion.asamaAraligi,
    this.spinnerSize = 44,
    this.visual,
  });

  /// Sırayla gösterilecek aşama metinleri (en az 1).
  final List<String> stages;

  /// İki aşama arasındaki süre.
  final Duration interval;

  final double spinnerSize;

  /// Usturlap yerine geçen sahne (PBZ): BaZi luopan kare dizisi gibi.
  /// Düz alan, varsayılan yok — kurucu `const` kalsın; null ise
  /// `AstrolabeSpinner(size: spinnerSize)`.
  final Widget? visual;

  @override
  State<StagedWaiting> createState() => _StagedWaitingState();
}

class _StagedWaitingState extends State<StagedWaiting> {
  int _asama = 0;
  Timer? _sayac;

  @override
  void initState() {
    super.initState();
    _sayac = Timer.periodic(widget.interval, (t) {
      if (!mounted) return;
      if (_asama >= widget.stages.length - 1) {
        t.cancel();
        return;
      }
      setState(() => _asama++);
    });
  }

  @override
  void dispose() {
    _sayac?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          widget.visual ?? AstrolabeSpinner(size: widget.spinnerSize),
          const SizedBox(height: 20),
          AnimatedSwitcher(
            duration: RythoMotion.slow,
            transitionBuilder: (child, anim) => FadeTransition(
              opacity: anim,
              child: SlideTransition(
                position:
                    Tween(begin: const Offset(0, 0.3), end: Offset.zero)
                        .animate(CurvedAnimation(
                            parent: anim, curve: RythoMotion.enter)),
                child: child,
              ),
            ),
            child: Text(
              widget.stages[_asama],
              key: ValueKey(_asama),
              textAlign: TextAlign.center,
              style: RythoText.body(14, color: RythoColors.parchmentDim),
            ),
          ),
        ],
      ),
    );
  }
}
