import 'package:flutter/material.dart';

import '../theme/rytho_theme.dart';
import '../theme/rytho_tokens.dart';

/// İlerleme bölmesinin dokunma hedefi yüksekliği. Çubuk 3 px kalınlığında
/// çiziliyordu ve dokunma hedefi de 3 px'ti — parmakla bölme atlamak
/// şansa kalıyordu. Çubuk aynı kalınlıkta, hedef Material tabanının
/// yarısında (24 dp): tam 48 başlığı aşağı iterdi, 24 ise şeridin ritmini
/// bozmadan vurulabilir.
const double kBolmeHedefi = 24;

/// Bölmeli ilerleme çubuğu: geçilenler dolu, içinde bulunulan **dolmakta**,
/// gelecekler boş — Instagram'daki gibi.
///
/// Burç hikâyesinin üst çubuğuydu (`_IlerlemeCubugu`); kart rayı aynı dili
/// konuşsun diye buraya çıktı. İki kopya kalsaydı dokunma hedefi ve ekran
/// okuyucu rolü (ikisi de bir kez ölçülüp onarıldı) ilk değişiklikte
/// ayrışırdı.
class BolmeliGosterge extends StatelessWidget {
  const BolmeliGosterge({
    super.key,
    required this.adet,
    required this.konum,
    required this.oran,
    required this.renk,
    required this.onTap,
    this.yatayDolgu = RythoSpace.md,
  });

  final int adet;
  final int konum;

  /// İçinde bulunulan bölmenin doluluğu, 0–1.
  final double oran;
  final Color renk;
  final ValueChanged<int> onTap;

  /// Çubuğun iki yan boşluğu. Hikâye ekran kenarına yakın durur; ray
  /// göstergesi kartların kenar hizasına oturur.
  final double yatayDolgu;

  @override
  Widget build(BuildContext context) {
    // Dikey dolgu bölme hedefinin İÇİNE alındı: hedef 3 → 24 dp büyüdü,
    // çubuk aynı yerde kalsın diye dıştaki üst/alt nefes düştü.
    return Padding(
      padding: EdgeInsets.symmetric(horizontal: yatayDolgu),
      child: Row(
        children: [
          for (var i = 0; i < adet; i++)
            Expanded(
              // Bölme dekoratif değil, atlama düğmesi: TalkBack "i/adet"
              // duymalı. Çıplak `GestureDetector` rol vermiyordu.
              child: Semantics(
                button: true,
                label: '${i + 1}/$adet',
                excludeSemantics: true,
                onTap: () => onTap(i),
                child: GestureDetector(
                  onTap: () => onTap(i),
                  behavior: HitTestBehavior.opaque,
                  child: SizedBox(
                    height: kBolmeHedefi,
                    child: Center(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                            horizontal: RythoSpace.xxs),
                        child: ClipRRect(
                          borderRadius:
                              BorderRadius.circular(RythoRadius.pill),
                          child: LinearProgressIndicator(
                            value: i < konum
                                ? 1
                                : i == konum
                                    ? oran
                                    : 0,
                            minHeight: 3,
                            backgroundColor: RythoColors.parchment
                                .withValues(alpha: 0.22),
                            valueColor: AlwaysStoppedAnimation(renk),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
