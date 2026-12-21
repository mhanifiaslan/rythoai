import 'dart:ui' show ImageFilter;

import 'package:flutter/material.dart';

import '../theme/rytho_theme.dart';
import '../theme/rytho_tokens.dart';

/// Ekranın altına sabitlenmiş eylem çubuğu (2026-12-21).
///
/// NEDEN var: satın alma ekranında "Rytho+ ile devam et" dokuz satırlık
/// özellik listesinin ve plan kutularının ALTINDAydı — kaydırmayan kullanıcı
/// düğmeyi hiç görmüyordu. Sahibin sözüyle: "Biz adama aldırmaya
/// çalışıyoruz ama alma linkini ya da butonunu gizliyormuşuz gibi."
/// Sayfa kayar, çubuk yerinde durur.
///
/// Kullanım: gövde `Column(children: [Expanded(liste), SabitEylemCubugu(...)])`.
/// Liste çubuğun ÜSTÜNDE biter; içerik çubuğun arkasına girmez, yani son
/// satırlar (yasal bağlantılar) hiçbir zaman örtülmez.
///
/// Alttaki güvenli alan (ev çubuğu) çubuğun kendi dolgusuna eklenir: çubuk
/// ekranın dibine kadar uzanır, düğme ev çubuğunun üstünde kalır.
class SabitEylemCubugu extends StatelessWidget {
  const SabitEylemCubugu({super.key, required this.children});

  /// Yukarıdan aşağı: isteğe bağlı özet satırı / hata, sonra düğme.
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final alt = MediaQuery.paddingOf(context).bottom;
    return ClipRect(
      child: BackdropFilter(
        // Aynı bulanıklık dock'ta (`CosmicDock`): iki sabit yüzey aynı
        // malzemeden görünsün.
        filter: ImageFilter.blur(sigmaX: 16, sigmaY: 16),
        child: DecoratedBox(
          decoration: BoxDecoration(
            color: RythoColors.ink.withValues(alpha: 0.82),
            border: const Border(
                top: BorderSide(color: RythoColors.glassStroke)),
          ),
          child: Padding(
            padding: EdgeInsets.fromLTRB(RythoSpace.lg, RythoSpace.md,
                RythoSpace.lg, (alt > 0 ? alt : RythoSpace.md)),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: children,
            ),
          ),
        ),
      ),
    );
  }
}
