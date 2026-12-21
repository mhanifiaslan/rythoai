import 'package:flutter/material.dart';

import '../theme/rytho_theme.dart';
import '../theme/rytho_tokens.dart';

/// Bir kartın görsel teması: köşe ışığının iki tonu ve köşedeki amblem.
///
/// NEDEN tek tablo (sahip isteği 2026-12-20, "kartlarda hiç görsel yok"):
/// Gökyüzü'nün dört tema kartı ve Atlas'ın dokuz karosu aynı dili konuşur.
/// Renk ve amblem ekranlara dağılsaydı aynı temanın iki yüzeyde iki ayrı
/// tonu olurdu.
///
/// ⚠️ Renk ve amblem KONUYU söyler, hükmü değil: "para" amblemi kazanç,
/// "ilişkiler" amblemi uyum vaat etmez (bkz. `kThemeColors`). Amblemler
/// dekordur; ekran okuyucuya okunmaz, ölçülmüş bir şey iddia etmez.
///
/// Amblemler Nano Banana 3 ile üretildi; istemler ve seçilen varyantlar
/// `docs/design/kart-gorselleri.md`, paket dönüşümü
/// `tools/kart_gorseli_isle.py`.
class KartTemasi {
  const KartTemasi({
    required this.renk,
    required this.ikinciRenk,
    required this.gorsel,
  });

  /// Işığın köşedeki tonu. Kontur da bu renkte; gölge yalnız
  /// `GlassPanel`de (sinyal kartı) bu renkte — Atlas karosunun gölgesi
  /// nötr (yan yana dokuz renkli gölge rafı boyardı).
  final Color renk;

  /// Işığın ikinci tonu (köşeden uzaklaştıkça geçtiği renk).
  final Color ikinciRenk;

  /// Amblemin varlık yolu.
  final String gorsel;

  // --- Gökyüzü sinyal temaları (anahtarlar `kThemeColors` ile aynı) ---
  static const kariyer = KartTemasi(
      renk: RythoColors.gold,
      ikinciRenk: RythoColors.amber,
      gorsel: 'assets/kart/tema_kariyer.webp');
  static const iliskiler = KartTemasi(
      renk: RythoColors.magenta,
      ikinciRenk: RythoColors.violet,
      gorsel: 'assets/kart/tema_iliskiler.webp');
  static const icDunya = KartTemasi(
      renk: RythoColors.lilac,
      ikinciRenk: RythoColors.azure,
      gorsel: 'assets/kart/tema_ic_dunya.webp');
  static const para = KartTemasi(
      renk: RythoColors.celadon,
      ikinciRenk: RythoColors.teal,
      gorsel: 'assets/kart/tema_para.webp');

  // --- Atlas: Bana dair ---
  static const kisilik = KartTemasi(
      renk: RythoColors.magenta,
      ikinciRenk: RythoColors.gold,
      gorsel: 'assets/kart/kisilik.webp');
  static const gezegenler = KartTemasi(
      renk: RythoColors.azure,
      ikinciRenk: RythoColors.violet,
      gorsel: 'assets/kart/gezegenler.webp');
  static const acilar = KartTemasi(
      renk: RythoColors.gold,
      ikinciRenk: RythoColors.lilac,
      gorsel: 'assets/kart/acilar.webp');

  // --- Atlas: Zaman ---
  static const yilHaritasi = KartTemasi(
      renk: RythoColors.gold,
      ikinciRenk: RythoColors.amber,
      gorsel: 'assets/kart/yil_haritasi.webp');
  static const icMevsim = KartTemasi(
      renk: RythoColors.lilac,
      ikinciRenk: RythoColors.azure,
      gorsel: 'assets/kart/ic_mevsim.webp');

  // --- Atlas: Diğer sistemler ---
  static const yuzOkuma = KartTemasi(
      renk: RythoColors.magenta,
      ikinciRenk: RythoColors.lilac,
      gorsel: 'assets/kart/yuz_okuma.webp');
  static const iChing = KartTemasi(
      renk: RythoColors.celadon,
      ikinciRenk: RythoColors.teal,
      gorsel: 'assets/kart/i_ching.webp');
  static const bazi = KartTemasi(
      renk: RythoColors.amber,
      ikinciRenk: RythoColors.magenta,
      gorsel: 'assets/kart/bazi.webp');
  static const dogumKapisi = KartTemasi(
      renk: RythoColors.violet,
      ikinciRenk: RythoColors.magenta,
      gorsel: 'assets/kart/dogum_kapisi.webp');

  /// Pakete giren her tema — varlık bekçisi bunu gezer.
  static const hepsi = [
    kariyer, iliskiler, icDunya, para, //
    kisilik, gezegenler, acilar, //
    yilHaritasi, icMevsim, //
    yuzOkuma, iChing, bazi, dogumKapisi,
  ];
}

/// Sinyal teması anahtarı -> kart teması; `kThemeColors` ile AYNI küme
/// (bekçi: `kart_temasi_test`). Sunucu yeni tema eklerse kart iç dünyanın
/// temasına düşer — boş köşe yerine bilinen bir amblem.
const kSinyalKartTemalari = {
  'career': KartTemasi.kariyer,
  'relationships': KartTemasi.iliskiler,
  'inner': KartTemasi.icDunya,
  'finance': KartTemasi.para,
};

/// Amblemin kartta kapladığı kare (dp). Yazı ölçeğiyle BÜYÜR ama asla
/// küçülmez: küçülseydi metin köşeye yaklaşır, ışıktaki kontrast hesabı
/// (bkz. [kMetinKoseUzakligi]) geçersizleşirdi.
///
///
/// Karolarda (Atlas) 56'nın altına İNİLMEZ (ölçüldü 2026-12-21): karonun
/// soluk alt yazısı amblem + başlığın altında başlar ve 44'te `kisilik`
/// teması 4,12:1, 48'de 4,26:1 verdi (eşik 4,5; `kontrast_test`). Altında
/// soluk metin olmayan sinyal kartı [kKompaktAmblemBoyu] kullanır.
const double kAmblemBoyu = 56;

/// Sinyal kartının amblemi (sahip, 2026-12-21: kartlar "daha slim"). Kartın
/// üst satırı amblem boyundaydı; yanındaki iki satır (tema adı + zamanlama)
/// ~40 pt, yani 56'lık amblem satırı boşuna uzatıyordu. Amblemin altında
/// yalnız parşömen gövde var; o [kKompaktMetinKoseUzakligi]nda ölçülür.
const double kKompaktAmblemBoyu = 44;

/// Kart metninin köşeden en yakın başlangıcı: kart dolgusu + amblem +
/// aradaki boşluk. Metin amblemin ya sağında ya altında başlar; ikisinde de
/// bu mesafe. `kontrast_test` ışığın bu noktadaki değerini ölçer.
const double kMetinKoseUzakligi = RythoSpace.md + kAmblemBoyu + RythoSpace.sm;

/// [kMetinKoseUzakligi]nın kompakt amblemli kart (sinyal) karşılığı.
const double kKompaktMetinKoseUzakligi =
    RythoSpace.md + kKompaktAmblemBoyu + RythoSpace.sm;

/// Kartın köşesindeki amblem. Dekoratif: ekran okuyucu atlar (kartın adı
/// zaten metinde).
class KartAmblemi extends StatelessWidget {
  const KartAmblemi(this.tema, {super.key, this.taban = kAmblemBoyu});

  final KartTemasi tema;

  /// Yazı ölçeği 1'deki boy; ölçekle büyür, altına inmez.
  final double taban;

  @override
  Widget build(BuildContext context) {
    final olcek = MediaQuery.textScalerOf(context).scale(taban);
    final boy = olcek < taban ? taban : olcek;
    return SizedBox.square(
      dimension: boy,
      child: Image.asset(
        tema.gorsel,
        width: boy,
        height: boy,
        fit: BoxFit.contain,
        excludeFromSemantics: true,
        filterQuality: FilterQuality.medium,
        // Kod çözülene kadar yer boş kalır ama KUTU sabittir
        // (`SizedBox.square`): amblem geldiğinde başlık yana kaymaz.
        // `gaplessPlayback` BİLEREK yok: raydaki eleman yeniden
        // kullanılıp tema değişirse eski amblem yeni kartta bir kare
        // daha kalırdı — yanlış amblem, boş kutudan kötü.
      ),
    );
  }
}
