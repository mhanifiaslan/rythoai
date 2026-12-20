/// Rytho'nun kendi çizgi ikonları.
///
/// ## Neden var
/// Sahip, 2026-12-20: tema kartlarındaki ve Atlas karolarındaki emojiler
/// "çok sıradan". Emojiyi her telefon kendi çizer (iPhone, Android, Samsung
/// üç ayrı görüntü) ve rengi paletten gelmez; uygulamanın kimliği o
/// noktada sistemin kimliğine devrediliyordu. Çizimler tasarım tuvalinde
/// onaylandı ("Gökyüzü üst bar, kart ve ikon yönleri", İkonlar panosu);
/// burada AYNI yol verisi duruyor, yani tuval ile uygulama tek kaynaktan
/// konuşur. `yuzOkuma`, `iching` ve `dogumHaritasi` panoda yoktu, aynı
/// dilde sonradan çizildi.
///
/// ## Neden yol verisi + küçük ayrıştırıcı
/// Pakette SVG okuyucu yok (`flutter_svg`/`path_parsing` bağımlılıkta
/// değil) ve 17 ikon için yeni bağımlılık eklemek, ikonları elle `Path`
/// çağrılarına çevirmekten daha çok risk taşır: el çevirisi tuvaldeki
/// çizimden sessizce ayrışırdı. Ayrıştırıcı yalnız bu dosyadaki yolların
/// kullandığı komutları tanır (M L H V C S A Z, büyük/küçük); tanımadığı
/// harfte FIRLATIR — yeni bir ikon desteklenmeyen komutla eklenirse test
/// kızarır, ekranda boş ikon çıkmaz.
library;

import 'package:flutter/widgets.dart';

import '../theme/rytho_theme.dart';

/// 24×24 tuvalde çizilmiş ikonlar. Noktalar `h.01` ile çizilir: yuvarlak
/// uçlu sıfıra yakın çizgi, kalınlık kadar bir daire bırakır.
enum RythoIkon {
  kariyer('M4 18l5-5 3 3 7-8M15 8h4v4M5.5 3.5v3M4 5h3'),
  iliskiler('M4 12a5 5 0 1 0 10 0a5 5 0 1 0 -10 0'
      'M10 12a5 5 0 1 0 10 0a5 5 0 1 0 -10 0'),
  icDunya('M16 4.5A8 8 0 1 0 19.5 16 6.5 6.5 0 0 1 16 4.5zM10.5 12h.01'),
  para('M6 7a6 2.5 0 1 0 12 0a6 2.5 0 1 0 -12 0'
      'M6 7v5c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5V7'
      'M6 12v5c0 1.4 2.7 2.5 6 2.5s6-1.1 6-2.5v-5'),
  kisilik('M8.5 9a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0 -7 0'
      'M5 20c1.4-3.6 4-5.2 7-5.2s5.6 1.6 7 5.2M19 3.5v3M17.5 5h3'),
  gezegenler('M7 12a5 5 0 1 0 10 0a5 5 0 1 0 -10 0'
      'M4.2 16.2c-1.3-1.6 2.3-4.5 7.8-6.3s10.3-1.6 9.8.3'),
  acilar('M12 6l6.5 11.5h-13z'
      'M10.4 6a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0 -3.2 0'
      'M16.9 17.5a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0 -3.2 0'
      'M3.9 17.5a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0 -3.2 0'),
  yilHaritasi('M8 12a4 4 0 1 0 8 0a4 4 0 1 0 -8 0M12 3v2M12 19v2M3 12h2'
      'M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4'),
  icMevsim('M5 12a7 7 0 1 0 14 0a7 7 0 1 0 -14 0M12 5v14M12 5a7 7 0 0 1 0 14'),
  bazi('M4 5h16M4 19h16M6.5 5v14M10.2 5v14M13.8 5v14M17.5 5v14'),
  heksagram('M5 5h14M5 7.8h5.5M13.5 7.8H19M5 10.6h14M5 13.4h5.5M13.5 13.4H19'
      'M5 16.2h14M5 19h5.5M13.5 19H19'),
  gunluk('M3.5 6.5c3-1.2 5.6-1 8.5 1 2.9-2 5.5-2.2 8.5-1v12'
      'c-3-1.2-5.6-1-8.5 1-2.9-2-5.5-2.2-8.5-1zM12 7.5v12'),
  plusKilidi('M5.5 11h13v9h-13zM8.5 11V8a3.5 3.5 0 0 1 7 0v3M12 14.5v2.5'),
  kredi('M12 3.5l6.5 6-6.5 11-6.5-11zM5.5 9.5h13M9.5 9.5L12 20.5l2.5-11'
      'M9.5 9.5L12 3.5l2.5 6'),
  yuzOkuma('M4 8V5.5A1.5 1.5 0 0 1 5.5 4H8M16 4h2.5A1.5 1.5 0 0 1 20 5.5V8'
      'M20 16v2.5a1.5 1.5 0 0 1 -1.5 1.5H16M8 20H5.5A1.5 1.5 0 0 1 4 18.5V16'
      'M9.5 10h.01M14.5 10h.01M9.5 14.5c1.5 1.2 3.5 1.2 5 0'),
  iching('M3.8 8a3.2 3.2 0 1 0 6.4 0a3.2 3.2 0 1 0 -6.4 0'
      'M13.8 8a3.2 3.2 0 1 0 6.4 0a3.2 3.2 0 1 0 -6.4 0'
      'M8.8 16a3.2 3.2 0 1 0 6.4 0a3.2 3.2 0 1 0 -6.4 0'
      'M6.2 7.2h1.6v1.6H6.2zM16.2 7.2h1.6v1.6h-1.6zM11.2 15.2h1.6v1.6h-1.6z'),
  dogumHaritasi('M4 12a8 8 0 1 0 16 0a8 8 0 1 0 -16 0'
      'M8 12a4 4 0 1 0 8 0a4 4 0 1 0 -8 0M12 4v4M12 16v4M4 12h4M16 12h4');

  const RythoIkon(this.yol);

  /// SVG yol verisi, 24×24 tuval.
  final String yol;
}

/// Yol verisinden [Path] — ayrıştırma ikon başına BİR kez (önbellek).
Path rythoIkonYolu(RythoIkon ikon) =>
    _onbellek.putIfAbsent(ikon, () => svgYolu(ikon.yol));

final _onbellek = <RythoIkon, Path>{};

/// Bu dosyadaki yolların kullandığı SVG alt kümesini çözer.
///
/// Görünür olması test içindir: her ikonun yolu çözülebilmeli ve 24×24
/// tuvalden taşmamalı (`rytho_ikon_test.dart`).
Path svgYolu(String d) {
  final parcalar = RegExp(r'[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)')
      .allMatches(d)
      .map((m) => m.group(0)!)
      .toList();
  final yol = Path();
  var i = 0;
  var komut = '';
  double x = 0, y = 0, basX = 0, basY = 0;
  // Son kübik eğrinin ikinci kontrol noktası — `S` onu yansıtır. Bir
  // önceki komut C/S değilse yansıma yok, kontrol noktası mevcut nokta.
  double? sonKx, sonKy;

  bool harfMi(String s) => RegExp(r'^[A-Za-z]$').hasMatch(s);
  double say() => double.parse(parcalar[i++]);

  while (i < parcalar.length) {
    if (harfMi(parcalar[i])) {
      komut = parcalar[i++];
    } else if (komut.isEmpty || komut == 'Z' || komut == 'z') {
      throw FormatException('Komutsuz sayı', d, i);
    }
    // SVG komutu tek ASCII harf: küçük harf göreli. `toUpperCase` yerine
    // kod noktası — dil duyarlı dönüşüm burada anlamsız ve
    // `turkce_harf_test` çıplak çağrıyı yasaklıyor.
    final kod = komut.codeUnitAt(0);
    final goreli = kod >= 0x61;
    final ox = goreli ? x : 0.0, oy = goreli ? y : 0.0;
    var kubik = false;
    switch (String.fromCharCode(goreli ? kod - 0x20 : kod)) {
      case 'M':
        x = basX = say() + ox;
        y = basY = say() + oy;
        yol.moveTo(x, y);
        // Ardışık sayı çiftleri örtük çizgi komutudur (SVG kuralı).
        komut = goreli ? 'l' : 'L';
      case 'L':
        x = say() + ox;
        y = say() + oy;
        yol.lineTo(x, y);
      case 'H':
        x = say() + ox;
        yol.lineTo(x, y);
      case 'V':
        y = say() + oy;
        yol.lineTo(x, y);
      case 'C':
        final k1x = say() + ox, k1y = say() + oy;
        final k2x = say() + ox, k2y = say() + oy;
        x = say() + ox;
        y = say() + oy;
        yol.cubicTo(k1x, k1y, k2x, k2y, x, y);
        sonKx = k2x;
        sonKy = k2y;
        kubik = true;
      case 'S':
        final k1x = sonKx != null ? 2 * x - sonKx : x;
        final k1y = sonKy != null ? 2 * y - sonKy : y;
        final k2x = say() + ox, k2y = say() + oy;
        x = say() + ox;
        y = say() + oy;
        yol.cubicTo(k1x, k1y, k2x, k2y, x, y);
        sonKx = k2x;
        sonKy = k2y;
        kubik = true;
      case 'A':
        final rx = say(), ry = say(), donus = say();
        final buyuk = say() != 0, saatYonu = say() != 0;
        x = say() + ox;
        y = say() + oy;
        // SVG'nin "sweep=1"i y-aşağı tuvalde saat yönüdür; Flutter'ın
        // `clockwise`i aynı anlam.
        yol.arcToPoint(Offset(x, y),
            radius: Radius.elliptical(rx, ry),
            rotation: donus,
            largeArc: buyuk,
            clockwise: saatYonu);
      case 'Z':
        yol.close();
        x = basX;
        y = basY;
      default:
        throw FormatException('Desteklenmeyen komut "$komut"', d, i);
    }
    if (!kubik) {
      sonKx = null;
      sonKy = null;
    }
  }
  return yol;
}

/// Bir [RythoIkon]u çizer. Renk verilmezse çevredeki `IconTheme` rengi.
///
/// Semantik düğüm YOK: ikon her kullanım yerinde yanındaki metinle ya da
/// kabın etiketiyle anlatılıyor; kendi etiketi ekran okuyucuda ikinci kez
/// okunurdu.
class RythoIkonu extends StatelessWidget {
  const RythoIkonu(
    this.ikon, {
    super.key,
    this.boyut = 24,
    this.renk,
    this.kalinlik = 1.6,
  });

  final RythoIkon ikon;
  final double boyut;
  final Color? renk;

  /// Çizgi kalınlığı, 24'lük tuval biriminde (boyutla birlikte ölçeklenir).
  final double kalinlik;

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      size: Size.square(boyut),
      painter: _IkonBoyayici(
        yol: rythoIkonYolu(ikon),
        renk: renk ?? IconTheme.of(context).color ?? RythoColors.parchment,
        kalinlik: kalinlik,
      ),
    );
  }
}

class _IkonBoyayici extends CustomPainter {
  _IkonBoyayici({
    required this.yol,
    required this.renk,
    required this.kalinlik,
  });

  final Path yol;
  final Color renk;
  final double kalinlik;

  @override
  void paint(Canvas canvas, Size size) {
    final olcek = size.shortestSide / 24;
    canvas.save();
    canvas.scale(olcek);
    canvas.drawPath(
      yol,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = kalinlik
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round
        ..color = renk
        ..isAntiAlias = true,
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(_IkonBoyayici eski) =>
      eski.yol != yol || eski.renk != renk || eski.kalinlik != kalinlik;
}
