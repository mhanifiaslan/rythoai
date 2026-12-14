/// Oturum ve oturum bütçesi — "kullanıcıyı bu açılışta en çok BİR kez
/// kes" kuralının tek defteri.
///
/// ## Neden var
/// Uygulamanın kendiliğinden açtığı katmanlar (Büyük Üçlü perdesi, bildirim
/// niyetiyle açılan ekran, 402 paywall'ı, tanıtım, bildirim izni, Rytho+
/// daveti) birbirinden habersizdi: tanıtımla bildirim izni arasındaki sırayı
/// tek bir ekran (`sky_screen`) elle kuruyordu, geri kalanı aynı açılışta
/// üst üste binebiliyordu. Daveti eklemek dördüncü bir habersiz katman
/// demekti. Defter tek: kim keserse yazar, alttakiler o oturumda bekler.
///
/// ## "Oturum" ne demek
/// Soğuk açılış YA DA uygulama en az [kOturumEsigi] arka planda kaldıktan
/// sonra öne dönüş. Kısa bir uygulama değiştirme (fotoğraf seçmek, bildirim
/// merkezine bakmak) yeni oturum DEĞİL: her öne dönüşü oturum saymak davetin
/// sıklığını kullanıcının telefonu kullanma biçimine bağlardı. Eşik bir ürün
/// sabiti; ölçülmüş bir davranıştan türetilmedi.
library;

import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/legacy.dart'
    show StateNotifier, StateNotifierProvider;

/// Arka planda bu kadar kalan uygulama öne döndüğünde yeni oturum başlar.
const Duration kOturumEsigi = Duration(minutes: 30);

/// Bu oturumu kim kesti? Öncelik sırası teklif önerisinin §8'i: Büyük
/// Üçlü > bildirim niyeti > para ekranı (402 dahil) > tanıtım > bildirim
/// izni > davet.
///
/// Defter bu sırayı KARŞILAŞTIRMAZ — ilk yazan kazanır. Öncelik zamanlamadan
/// doğuyor: perde ve niyet kabuğun ilk karesinde, 402 ilk istekle yazılır;
/// tanıtım, izin ve davet ise Gökyüzü'nün ilk değerinden bir saniye SONRA
/// karar verir ve o an dolu bütçeyi görüp susar.
///
/// Kök değişimi (zorunlu güncelleme, cihaz çakışması, davet bağlantısı)
/// burada YOK: o kapılar ya `_Gate`in kökünü değiştiriyor ya da sekmeyi
/// Gökyüzü'nden alıyor; teklif akışı Gökyüzü sekmesi önde ve rotası en
/// üstteyken koşar, yani o hâllerde zaten koşmaz.
enum Kesinti {
  buyukUclu,
  bildirimNiyeti,

  /// Paywall ya da kredi mağazası açıldı — kim açtırdıysa (402, kilit
  /// kartı, hap, tanıtımın/davetin kendisi).
  paraEkrani,
  tanitim,
  bildirimIzni,
  davet,
}

/// Açılış oturumunun numarası. Süreç bu oturumda doğdu: açılışta okunan
/// her önbellek (abonelik dahil) bu oturumun kendi okuması.
const int kIlkOturum = 1;

/// Bu oturumun bütçesi.
@immutable
class OturumButcesi {
  const OturumButcesi(
      {this.oturum = kIlkOturum, this.kesinti, this.kutlama = false});

  /// Süreç başından beri kaçıncı oturum. Soğuk açılış 1.
  final int oturum;

  /// Bu oturumu ilk kesen. `null` = bütçe boş.
  final Kesinti? kesinti;

  /// Bu oturumda bir kutlama snackbar'ı çıktı (keşif halkası 3/3). Bütçeyi
  /// DOLDURMAZ — yalnız daveti atlatır: az önce kutlanan kullanıcının önüne
  /// satış koymak kutlamayı satışa çevirir.
  final bool kutlama;

  bool get dolu => kesinti != null;

  @override
  bool operator ==(Object other) =>
      other is OturumButcesi &&
      other.oturum == oturum &&
      other.kesinti == kesinti &&
      other.kutlama == kutlama;

  @override
  int get hashCode => Object.hash(oturum, kesinti, kutlama);
}

/// Oturum defteri. Hiçbir sağlayıcıyı İZLEMEZ: `api.dart` interceptor'ı
/// 402'de buraya yazıyor ve interceptor `apiProvider`ı izleyen bir
/// sağlayıcıya dokunursa `CircularDependencyError` doğar (bulgu B10).
class OturumIstemiDefteri extends StateNotifier<OturumButcesi> {
  OturumIstemiDefteri() : super(const OturumButcesi());

  /// Yeni oturum: bütçe ve kutlama sıfırlanır.
  void yeniOturum() => state = OturumButcesi(oturum: state.oturum + 1);

  /// Bu oturumu [k] kesti. İLK yazan kazanır: tanıtımın açtığı paywall da
  /// "para ekranı" diye yazmaya çalışır ve kaydın "tanıtım" kalması gerekir.
  void kesinti(Kesinti k) {
    if (state.dolu) return;
    state = OturumButcesi(oturum: state.oturum, kesinti: k, kutlama: state.kutlama);
  }

  /// Bu oturumda kutlama snackbar'ı çıktı.
  void kutlama() {
    if (state.kutlama) return;
    state = OturumButcesi(
        oturum: state.oturum, kesinti: state.kesinti, kutlama: true);
  }
}

/// Oturum bütçesi — teklif önerisinin `oturumIstemiProvider`ı.
final oturumIstemiProvider =
    StateNotifierProvider<OturumIstemiDefteri, OturumButcesi>(
        (_) => OturumIstemiDefteri());

/// Öne dönüşü sayan gözcü — `main.dart`'taki gözcü zincirinde yaşar.
///
/// Soğuk açılış ayrıca SAYILMAZ: defterin başlangıç hâli zaten 1. oturum.
/// Açılışta yazmak `initState`ten sağlayıcıya yazmak olurdu ve o an ağacın
/// kurulumu sürüyor (`GunDonumuGozcusu`nun ölçtüğü hata).
class OturumGozcusu extends ConsumerStatefulWidget {
  const OturumGozcusu({super.key, required this.child, this.saat});

  final Widget child;

  /// Test dikişi; üretimde `DateTime.now`.
  final DateTime Function()? saat;

  @override
  ConsumerState<OturumGozcusu> createState() => _OturumGozcusuState();
}

class _OturumGozcusuState extends ConsumerState<OturumGozcusu>
    with WidgetsBindingObserver {
  /// Uygulamanın arka plana geçtiği an; öndeyken `null`.
  DateTime? _arkada;

  DateTime _simdi() => (widget.saat ?? DateTime.now)();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    switch (state) {
      // `inactive` SAYILMAZ: iOS'ta denetim merkezini çekmek, sistem
      // diyaloğu (bildirim izni, mağaza sayfası) bile onu üretir —
      // uygulama arka plana geçmedi. Saat ilk "gerçekten arkada" anında
      // başlar; `hidden` ardından `paused` gelirse ilki kalır.
      case AppLifecycleState.hidden:
      case AppLifecycleState.paused:
        _arkada ??= _simdi();
      case AppLifecycleState.resumed:
        final arkada = _arkada;
        _arkada = null;
        // Saat geri alındıysa fark negatif ve eşiğin altında kalır: yeni
        // oturum SAYILMAZ (bir teklif eksik, fazla değil).
        if (arkada != null && _simdi().difference(arkada) >= kOturumEsigi) {
          ref.read(oturumIstemiProvider.notifier).yeniOturum();
        }
      case AppLifecycleState.inactive:
      case AppLifecycleState.detached:
        break;
    }
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
