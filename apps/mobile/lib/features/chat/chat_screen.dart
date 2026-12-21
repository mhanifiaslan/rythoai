import 'package:dio/dio.dart' show DioException;
import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:firebase_auth/firebase_auth.dart';

import '../../core/api.dart';
import '../../core/conversations.dart';
import '../../core/discovery.dart';
import '../../core/friends.dart';
import '../../core/people.dart';
import '../../core/sound.dart';
import '../../core/tr_metin.dart' show trBuyuk;
import '../people/person_form_screen.dart' show relationEmoji, relationLabel;
import '../share/share_card.dart' show shareReportCard;
import 'mention.dart';
import 'sohbet_zamani.dart';
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/atlas_widgets.dart';
import '../../widgets/common.dart' show ErrorCard;
import '../../widgets/cosmic_scaffold.dart';
import '../../widgets/liste_satiri.dart';
import '../../widgets/markdown_text.dart' show MarkdownText, markdownToPlain;
import '../../widgets/alt_sayfa.dart' show showRythoSheet;
import '../../widgets/motion.dart'
    show RythoReveal, kapili, konumaGit, reduceMotion;
import '../../widgets/nebula_widgets.dart';
import '../../widgets/okuma_kabi.dart' show bugununEtiketi;
import '../../widgets/kota_bekleme.dart';
import '../../widgets/token_chip.dart';
import '../paywall/bedel_rozeti.dart' show bedelOku;
import '../paywall/ozellik_katalogu.dart' show PlusOzellik;
import '../../core/wallet.dart' show walletProvider;
import '../../l10n/app_localizations.dart';

/// Rytho AI sohbeti — v4 (Revize R4): KONU bazlı.
///
/// [conversationId] verilirse konuşma arşivden tohumlanır ve kaldığı
/// yerden sürer; verilmezse ilk mesajla yeni konu açılır (kimliği sunucu
/// döndürür, buradan izlenir).
///
/// Yerleşim bir mesajlaşma uygulamasınınki (sahip, 2026-12-21: "daha
/// kullanışlı, daha pratik, mesajlaşma uygulamalarına benzer"): liste
/// ALTA yaslı — en yeni mesaj giriş kutusunun hemen üstünde, kısa
/// konuşmada boşluk üstte kalır; klavye açılınca son mesajlar görünür
/// kalır. Kullanıcı sağda marka degradesinde, Rytho solda sakin koyu
/// yüzeyde ve grubunun dibinde küçük amblemiyle; uzun cevap doygun
/// degradede göz yoruyordu.
///
/// [initialText] giriş alanını ÖN-DOLDURUR, göndermez (R2-S2): sinyal
/// kartından gelen soru kullanıcının önüne yazılmış gelir, son söz onun.
///
/// [friendUid] (R4-2): sohbet bir ARKADAŞ bağlamında açıldıysa arkadaşın
/// kimliği. Bu konuşmadaki HER mesajla sunucuya gider; sunucu arkadaşlığı
/// doğrular ve ölçülen ilişki eksenlerini prompt'a fısıldar — takip
/// soruları da bağlamı korur. Ham doğum verisi hiçbir yönde taşınmaz.
///
/// [personId] (P-turu): sohbet KULLANICININ EKLEDİĞİ bir kişi bağlamında
/// açıldıysa o kişinin kimliği. Aynı fısıltı mekanizması; farkı yetki
/// kapısı (arkadaşlık değil sahiplik) ve kişinin adıyla değil ilişkisiyle
/// anılması — sunucu o adı zaten bilmiyor.

/// Sohbet satırının türü.
///
/// NEDEN dört tür: eski model yalnız `sender` dizesi taşıyordu ve HER
/// hata Rytho'nun ağzından bir balon olarak basılıyordu — "Bağlantı
/// kurulamadı" cümlesi mor degradede, Rytho'nun sözü gibi; üstelik bir
/// sonraki mesajla birlikte GEÇMİŞ olarak sunucuya gidiyordu (model kendi
/// "cevabı" sanıp ona göre devam ediyordu). Tür ayrılınca ekrana ne
/// çizileceği ve tele ne gideceği aynı yerden okunur.
enum MesajTuru {
  /// Kullanıcının yazdığı — tel üstünde `USER`.
  kullanici,

  /// Rytho'nun cevabı ya da açılış sorusu — tel üstünde `AI`.
  rytho,

  /// Gönderim düştü: ekranda kalır, sunucuya GİTMEZ, "Tekrar dene" taşır.
  hata,

  /// Ekranın kendi notu (arşiv tohumu yüklenemedi): ekranda kalır,
  /// sunucuya GİTMEZ.
  sistem,
}

/// Tek sohbet satırı.
class SohbetMesaji {
  const SohbetMesaji(this.tur, this.text, {this.zaman});

  final MesajTuru tur;
  final String text;

  /// Mesajın GERÇEK anı — balonun altındaki saat ve gün ayırıcısı bundan
  /// çizilir. Üç kaynak, üçü de ölçüm: bu oturumda gönderilen mesajda
  /// gönderim anı, gelen cevapta varış anı, arşivden tohumlananda
  /// sunucunun `createdAt`'i. Bildirim yedeği (`seedFallback`) ve eski
  /// kayıtlar damgasız gelir: `null` kalır, saat UYDURULMAZ. Tele gitmez —
  /// [chatHistoryPayload] yalnız gönderen ve metni taşır.
  final DateTime? zaman;

  /// Bu satır sunucuya geçmiş olarak gider mi? Hata ve sistem satırları
  /// ekranın kendi notlarıdır; modele "konuşmanın parçası" diye verilmez.
  bool get sunucuyaGider =>
      tur == MesajTuru.kullanici || tur == MesajTuru.rytho;

  /// Balon olarak mı çizilir? Bugün [sunucuyaGider] ile aynı küme ama
  /// soru farklı: biri tel sözleşmesi, öteki yerleşim (gruplama, saat).
  bool get balonMu => tur == MesajTuru.kullanici || tur == MesajTuru.rytho;

  /// Arşivdeki `sender` dizesinden tür. `AI` dışındaki her şey kullanıcı:
  /// arşiv yalnız `USER`/`AI` yazar, tanınmayan değerde emniyetli taraf
  /// "bunu kullanıcı yazdı"dır (Rytho'ya söylemediği söz yüklenmez).
  static MesajTuru turuCoz(String sender) =>
      sender == 'AI' ? MesajTuru.rytho : MesajTuru.kullanici;
}

/// Sunucunun gördüğü bağlam penceresi (sunucu zaten son 20 turla
/// sınırlıyor; uzun arşivli konuda tamamını taşımak boşuna bant genişliği).
const int kSohbetPenceresi = 20;

/// Sunucuya giden geçmiş — SAF, test edilebilir.
///
/// [mesajlar] gönderilmekte olan mesaj HARİÇ ekrandaki satırlar. Hata ve
/// sistem satırları dışarıda kalır; tel üstündeki sözleşme eskisiyle
/// birebir: `{'sender': 'USER'|'AI', 'text'}`. Pencere SÜZDÜKTEN SONRA
/// uygulanır ki bir dizi hata satırı gerçek turları pencereden itmesin.
List<Map<String, String>> chatHistoryPayload(Iterable<SohbetMesaji> mesajlar,
    {int pencere = kSohbetPenceresi}) {
  final gecmis = [
    for (final m in mesajlar)
      if (m.sunucuyaGider)
        {
          'sender': m.tur == MesajTuru.rytho ? 'AI' : 'USER',
          'text': m.text,
        },
  ];
  return gecmis.length > pencere
      ? gecmis.sublist(gecmis.length - pencere)
      : gecmis;
}

class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen(
      {super.key,
      this.conversationId,
      this.initialText,
      this.friendUid,
      this.personId,
      this.source,
      this.seedFallback});

  final String? conversationId;
  final String? initialText;
  final String? friendUid;
  final String? personId;

  /// SS-turu: Rytho'nun bu konuşmayı açarken sorduğu soru.
  ///
  /// Normalde soru ARŞİVDEN gelir (`_seed`). Bu alan yalnız arşiv boş
  /// dönerse devreye girer: bildirim ile Firestore yazımının görünürlüğü
  /// arasında saniyelik bir pencere var ve kullanıcı o anda dokunursa
  /// ekran bomboş kalırdı — Rytho'nun sorduğu soru kaybolmuş gibi.
  /// Metin zaten FCM yükünde geliyor, ek maliyeti yok.
  final String? seedFallback;

  /// KA-turu: konuşmanın nereden açıldığı ("checkin" = akşam bildirimi).
  /// Sunucu bunu hafıza çıkarımında kullanır: check-in cevabı tek mesajlık
  /// olsa da işlenir.
  final String? source;

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

/// Rytho amblemi balonun yanında — başlıktakinden küçük, satır yüksekliği
/// civarında: amblem kişiyi tanıtır, metinle yarışmaz.
const double _kBalonAvatari = 28;

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final List<SohbetMesaji> _messages = [];
  final _controller = TextEditingController();
  final _scrollController = ScrollController();
  final _odak = FocusNode();
  bool _busy = false;

  /// Kullanıcı en yeni mesajdan yarım ekrandan fazla yukarıda mı — "en
  /// yeniye in" düğmesi bunu dinler. Ayrı bir bildirici: kaydırmanın her
  /// karesinde bütün ekranı yeniden kurmak (setState) uzun konuşmada
  /// markdown balonlarını boşuna yeniden dizerdi.
  final _altaUzak = ValueNotifier<bool>(false);

  /// Giriş animasyonunu henüz OYNATMAMIŞ mesajlar (kimlikle).
  ///
  /// NEDEN: liste tembel kuruluyor; yukarı kaydırılıp geri gelinen her
  /// balon yeniden doğuyor ve animasyonu baştan oynuyordu, arşivden açılan
  /// konuşmada da görünür bütün geçmiş aynı anda zıplıyordu. Mesajlaşma
  /// uygulamasında geçmiş YERİNDE durur; yalnız şimdi gelen satır belirir.
  /// Bu oturumda eklenen satır buraya girer, animasyonu bitince çıkar.
  final Set<SohbetMesaji> _girisBekleyen = Set.identity();

  /// Bu oturumda ekrana yeni giren satır: giriş animasyonu sırasına alınır.
  SohbetMesaji _canli(SohbetMesaji m) {
    _girisBekleyen.add(m);
    return m;
  }

  /// Liste hücrelerinin anahtarları — MESAJ indeksi başına SABİT.
  ///
  /// NEDEN: cevap gelince uzun cevabın BAŞI üstte olsun diye hücre
  /// `ensureVisible` ile getiriliyor ve o bir BuildContext ister. Anahtar
  /// balonun kendisine konamaz: balon giriş animasyonu ve hücre morph'u
  /// (noktalar → balon) ölçek/kaydırma DÖNÜŞÜMÜ taşıyor, animasyonun ilk
  /// karesinde ölçülen konum son konumdan sapar ve cevabın ilk satırları
  /// görünür alanın üstünde kalırdı. Hücrenin kökü (`AnimatedSwitcher`)
  /// dönüşümsüzdür. Anahtar hücre İÇERİĞİNE değil mesajın listedeki
  /// indeksine bağlı: noktaların durduğu hücre cevabın gireceği indeksin
  /// anahtarını taşır, cevap aynı anahtarla gelir, `AnimatedSwitcher`
  /// durumu korunur ve morph oynar. Liste TERS kurulduğu için kurucu
  /// indeksi her yeni mesajda kayar; anahtar mesaj indeksinde durduğu için
  /// hücre durumu (ve oynamış animasyonu) kaymayla birlikte taşınır.
  final Map<int, GlobalKey> _hucreler = {};
  GlobalKey _hucreAnahtari(int i) => _hucreler.putIfAbsent(i, GlobalKey.new);

  /// Sürdürülen konunun kimliği; ilk yanıtta sunucudan gelir.
  String? _conversationId;

  /// Arşiv tohumu yükleniyor mu (yalnızca var olan konu açılırken).
  bool _seeding = false;

  /// Tohum yüklemesi. `_send` geçmişi kurmadan ÖNCE bunu bekler: kullanıcı
  /// hızlı cevap yazarsa Rytho'nun sorusu geçmişten düşer ve model neye
  /// cevap verdiğini göremezdi.
  Future<void>? _seedFuture;

  /// Widget'tan gelen bağlam STATE'e taşınır: "+" ile yeni konu açılınca
  /// üçü birlikte sıfırlanmalı, yoksa eski ekranın kişisi/arkadaşı yeni
  /// konuya sızar.
  String? _friendUid;
  String? _personId;

  /// @-bahsetme durumu (GT6): mesaj başına TEK bağlam; ikinci seçim
  /// ilkini değiştirir; ✕ temizler; başarılı gönderimde sıfırlanır.
  /// Metinden adı elle silmek çipi otomatik DÜŞÜRMEZ (✕ kaçış yolu —
  /// belgelenen davranış).
  String? _mentionPersonId;
  String? _mentionFriendUid;
  String? _mentionName;
  MentionToken? _activeMention;

  @override
  void initState() {
    super.initState();
    _conversationId = widget.conversationId;
    _friendUid = widget.friendUid;
    _personId = widget.personId;
    if (_conversationId != null) _seedFuture = _seed();
    final tohum = widget.initialText;
    if (tohum != null && tohum.isNotEmpty) _controller.text = tohum;
    // Dinleyici girece hareketlerini de yakalar — FocusNode gerekmez.
    _controller.addListener(_onTextChanged);
    _scrollController.addListener(_kaydirmaDegisti);
  }

  /// Liste ters: ofset 0 en yeni mesaj, yukarı kaydırdıkça büyür. Eşik
  /// yarım ekran — birkaç satır geri bakan kullanıcıya düğme çıkmaz, bir
  /// ekran geçmişe giden kullanıcı tek dokunuşla döner.
  void _kaydirmaDegisti() {
    if (!_scrollController.hasClients) return;
    final konum = _scrollController.position;
    _altaUzak.value = konum.pixels > konum.viewportDimension / 2;
  }

  void _onTextChanged() {
    final secim = _controller.selection;
    final belirtec = secim.isCollapsed
        ? activeMentionToken(_controller.text, secim.end)
        : null;
    if (belirtec?.start != _activeMention?.start ||
        belirtec?.query != _activeMention?.query) {
      setState(() => _activeMention = belirtec);
    }
  }

  void _selectMention(MentionCandidate aday) {
    final belirtec = _activeMention;
    if (belirtec == null) return;
    HapticFeedback.selectionClick();
    final metin = _controller.text;
    final girece = _controller.selection.end;
    final yeni = metin.replaceRange(belirtec.start, girece,
        '${aday.display} ');
    _controller.value = TextEditingValue(
      text: yeni,
      selection: TextSelection.collapsed(
          offset: belirtec.start + aday.display.length + 1),
    );
    setState(() {
      _mentionPersonId = aday.personId;
      _mentionFriendUid = aday.friendUid;
      _mentionName = aday.display;
      _activeMention = null;
    });
  }

  void _clearMention() {
    setState(() {
      _mentionPersonId = null;
      _mentionFriendUid = null;
      _mentionName = null;
    });
  }

  /// Arşivden TEK SEFERLİK tohum. Stream değil — sunucu her turu saniyeler
  /// sonra arka planda arşive yazıyor; canlı dinleseydik her mesaj ekranda
  /// iki kez belirirdi (yerel + arşiv kopyası).
  Future<void> _seed() async {
    final uid = FirebaseAuth.instance.currentUser?.uid;
    final id = _conversationId;
    if (uid == null || id == null) return;
    setState(() => _seeding = true);
    try {
      final gecmis = await loadConversation(uid, id);
      if (!mounted) return;
      setState(() {
        if (gecmis.isNotEmpty) {
          // Arşiv [_canli]'ya GİRMEZ: geçmiş yerinde durur, belirmez.
          _messages.insertAll(
              0,
              gecmis.map((m) => SohbetMesaji(
                  SohbetMesaji.turuCoz(m.sender), m.text,
                  zaman: m.createdAt)));
          return;
        }
        // SS-turu: arşiv BOŞ döndü. Rytho'nun sorduğu soru bildirimin
        // yükünde de var; ekranı boş bırakmak yerine onu çiziyoruz.
        // Koşul "boş döndü"; İSTİSNA değil — okuma hata verdiyse konu
        // muhtemelen duruyor ve tekrar açılışta gerçek metniyle gelir,
        // yedeği o yola koymak balonu ikizlerdi.
        // Başa eklenir, "liste boşsa" diye sorulmaz: kullanıcı tohum
        // yüklenirken hızlıca yazdıysa mesajı zaten 0'da durur ve soru
        // onun ÜSTÜNE girmelidir. `_seed` bir kez koştuğu için ikizleme
        // riski yok. Yedek bir HATA değil, Rytho'nun kendi sorusu: türü
        // `rytho`, geçmişe de o sıfatla girer.
        final yedek = widget.seedFallback;
        if (yedek != null && yedek.isNotEmpty) {
          _messages.insert(0, SohbetMesaji(MesajTuru.rytho, yedek));
        }
      });
      _scrollDown();
    } catch (e) {
      debugPrint('Konu tohumu yüklenemedi: $e');
      if (!mounted) return;
      // Eskiden yalnız log'a düşüyordu ve ekran BOŞ kalıyordu: kullanıcı
      // konusunun silindiğini sanırdı. Sistem satırı ne olduğunu söyler ve
      // yeniden deneme yolu verir; sunucuya gitmez.
      setState(() => _messages.add(_canli(SohbetMesaji(
          MesajTuru.sistem, AppLocalizations.of(context).chatSeedFailed))));
    } finally {
      if (mounted) setState(() => _seeding = false);
    }
  }

  /// Sistem satırının "Tekrar dene"si: satır kalkar, tohum yeniden yüklenir.
  void _tohumuYenidenDene(SohbetMesaji satir) {
    if (_seeding) return;
    setState(() => _messages.remove(satir));
    _seedFuture = _seed();
  }

  /// Yeni konu: yerel durum sıfırlanır; ilk mesaj sunucuda yeni konu açar.
  ///
  /// "+" ikonunun İŞLEVİ bu. Eski sürümde ikon çıplak bir Container'dı —
  /// handler'ı hiç yoktu, dokununca ripple bile vermiyordu. Kaldırmak
  /// yerine tam da eksik olan işlev verildi (kullanıcının sorusuna cevap).
  void _newConversation() {
    HapticFeedback.selectionClick();
    setState(() {
      _messages.clear();
      _girisBekleyen.clear();
      _conversationId = null;
      _seedFuture = null;
      _friendUid = null;
      _personId = null;
    });
    // Liste ağaçtan iner ve kaydırma bildirimi kesilir; bayrak elle
    // sıfırlanmazsa yeni konunun ilk mesajında düğme açık doğardı.
    _altaUzak.value = false;
  }

  /// Öneri çipleri dile göre üretildiği için const olamaz.
  List<String> _suggestions(AppLocalizations l10n) => [
        l10n.suggestCareer,
        l10n.suggestLove,
        l10n.suggestMonth,
        l10n.suggestFinance,
        l10n.suggestMarriage,
      ];

  Future<void> _send([String? preset]) async {
    final text = (preset ?? _controller.text).trim();
    if (text.isEmpty || _busy) return;
    _controller.clear();
    HapticFeedback.lightImpact();
    SoundFx.send();
    final mesaj =
        _canli(SohbetMesaji(MesajTuru.kullanici, text, zaman: DateTime.now()));
    setState(() {
      _messages.add(mesaj);
      _busy = true;
    });
    _scrollDown();
    await _gonder(mesaj);
  }

  /// Hata satırının "Tekrar dene"si: satır kalkar, ondan önceki kullanıcı
  /// mesajı yeniden gönderilir. Yeni balon eklenmez — mesaj ekranda zaten
  /// duruyor; ikinci kopyası "iki kez sordum" görüntüsü verirdi.
  Future<void> _tekrarDene(SohbetMesaji hata) async {
    if (_busy) return;
    final hi = _messages.indexOf(hata);
    if (hi < 0) return;
    final ki = _messages.lastIndexWhere(
        (m) => m.tur == MesajTuru.kullanici, hi - 1);
    if (ki < 0) return;
    final mesaj = _messages[ki];
    HapticFeedback.lightImpact();
    setState(() {
      _messages.removeAt(hi);
      _busy = true;
    });
    await _gonder(mesaj);
  }

  /// [mesaj] ekranda duran kullanıcı satırı; geçmiş ondan BAŞKA her şeyden
  /// kurulur. Kimlikle (indeksle değil) ayıklanıyor: `_seedFuture` beklenirken
  /// tohum listenin BAŞINA giriyor ve indeksler kayıyor.
  Future<void> _gonder(SohbetMesaji mesaj) async {
    final text = mesaj.text;
    try {
      // SS-turu: tohum yüklemesi bitmeden geçmiş KURULMAZ. Kullanıcı
      // bildirime dokunup hemen cevap yazarsa Rytho'nun sorusu henüz
      // arşivden gelmemiş olur ve model neye cevap verildiğini göremezdi.
      await _seedFuture;
      final dio = ref.read(apiProvider);
      final son20 = chatHistoryPayload(
          _messages.where((m) => !identical(m, mesaj)));
      // KA6: ekrandan bağlam gelmediyse mesaj cihazdaki kişi adlarına
      // karşı taranır — "Ayşe'yle aram nasıl?" ana sekmeden sorulsa da
      // doğru kişinin ölçümü sohbete girer. Ad sunucuya GİTMEZ, yalnız
      // kimlik gider (gizlilik kuralı: etiket cihazda kalır).
      // GT6: @-bahsetme her şeyi döver — açık niyet sezgiden önce gelir.
      String? adEslesen;
      if (_friendUid == null && _personId == null &&
          _mentionPersonId == null && _mentionFriendUid == null) {
        final kisiler = ref.read(peopleProvider).value ?? const <Person>[];
        adEslesen = matchPersonIdByLabel(text, kisiler);
      }
      final response = await dio.post('/api/v1/chat', data: {
        'history': son20,
        'message': text,
        'conversation_id': _conversationId,
        // R4-2/GT6: bağlam alanları tek yerde kurulur (test edilebilir
        // saf fonksiyon); öncelik: bahsetme > ekran > ad eşlemesi.
        ...chatContextFields(
          mentionPersonId: _mentionPersonId,
          mentionFriendUid: _mentionFriendUid,
          widgetPersonId: _personId,
          widgetFriendUid: _friendUid,
          labelMatch: adEslesen,
        ),
        // KA-turu: check-in cevabı tek mesajlık da olsa hafızaya işlensin.
        if (widget.source != null) 'source': widget.source,
      });
      if (!mounted) return;
      if (_mentionName != null) _clearMention();
      // OB4: başarılı sohbet turu keşif halkasının ikinci dilimi.
      ref.read(discoveryProvider.notifier).mark(DiscoveryTask.chat);
      final veri = response.data as Map;
      final cevapIndeksi = _messages.length;
      setState(() {
        _messages.add(_canli(SohbetMesaji(
            MesajTuru.rytho, (veri['reply'] as String?) ?? '',
            zaman: DateTime.now())));
        // Yeni konunun kimliği ilk yanıtla gelir; sonraki mesajlar aynı
        // konuya yazılır ve liste ekranında görünür.
        _conversationId =
            (veri['conversation_id'] as String?) ?? _conversationId;
      });
      SoundFx.receive();
      _cevabinBasinaKaydir(cevapIndeksi);
    } on DioException catch (e) {
      if (!mounted) return;
      if (e.response?.statusCode == kPaywallStatus) {
        // 402'nin TEK yolu mağaza/paywall ve onu interceptor zaten açtı
        // (core/api.dart). Eskiden sunucunun `detail` cümlesi bir de
        // Rytho balonu olarak düşüyordu ve kullanıcının yazdığı metin
        // gönderimden önce silindiği için KAYBOLUYORDU. Gönderilmemiş
        // mesaj ekrandan kalkar ve giriş alanına geri yazılır: bakiye
        // dolunca tek dokunuşla gider (emsal: iching_tab 402 dalı).
        setState(() => _messages.remove(mesaj));
        _controller.text = text;
        return;
      }
      setState(() => _messages.add(_canli(SohbetMesaji(
          MesajTuru.hata, friendlyError(e, AppLocalizations.of(context))))));
      _scrollDown();
    } catch (e) {
      if (!mounted) return;
      setState(() => _messages.add(_canli(SohbetMesaji(
          MesajTuru.hata, friendlyError(e, AppLocalizations.of(context))))));
      _scrollDown();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    // Sızıntı düzeltmesi: her açılış/kapanışta iki controller askıda
    // kalıyordu.
    _controller.removeListener(_onTextChanged);
    _controller.dispose();
    _scrollController.removeListener(_kaydirmaDegisti);
    _scrollController.dispose();
    _odak.dispose();
    _altaUzak.dispose();
    super.dispose();
  }

  /// En yeni mesaja: kullanıcının kendi mesajı, "yazıyor" noktaları ve
  /// "en yeniye in" düğmesi için.
  ///
  /// Liste TERS kurulu, yani "en alt" kaydırma ofseti 0'dır. Fiil
  /// `konumaGit`: `animateTo` sıfır süreyi reddeder (bkz. motion.kapili),
  /// o yardımcı hareket azaltmada kendiliğinden atlamaya düşer.
  void _scrollDown() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      konumaGit(_scrollController, context, 0,
          sure: RythoMotion.base, curve: RythoMotion.enter);
    });
  }

  /// Rytho'nun cevabı geldiğinde cevabın BAŞI görünür alanın üstüne gelir.
  ///
  /// NEDEN en alta değil: uzun bir cevapta "en alta kaydır" kullanıcıyı
  /// cevabın SONUNA bırakıyordu; okumaya başlamak için yukarı kaydırması
  /// gerekiyordu. Kısa cevapta `ensureVisible` uç sınırda durur (listenin
  /// sonundan öteye kaydıramaz), yani kısa cevap en altta görünür. Hücre
  /// henüz çizilmemişse (ekran dışı) en alta düşülür.
  ///
  /// `alignment: 1`: liste ters (eksen YUKARI) olduğu için hizalamanın
  /// 0 ucu görünür alanın ALT kenarıdır, 1 ucu ÜST kenarı (SDK
  /// `RenderViewport.getOffsetToReveal`, `AxisDirection.up`). Düz listedeki
  /// `alignment: 0` ile aynı yer: hücrenin tepesi ekranın tepesinde.
  void _cevabinBasinaKaydir(int indeks) {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final hucre = _hucreler[indeks]?.currentContext;
      if (hucre == null) {
        _scrollDown();
        return;
      }
      Scrollable.ensureVisible(hucre,
          alignment: 1,
          duration: kapili(context, RythoMotion.base),
          curve: RythoMotion.enter);
    });
  }

  /// Uzun basış: mesajlaşma uygulamasının mesaj menüsü — Kopyala, Rytho
  /// cevabında ayrıca Paylaş.
  ///
  /// Eskiden uzun basış Rytho balonunu DOĞRUDAN paylaşım kartına basıyordu
  /// ve kopyalamanın hiçbir yolu yoktu: kullanıcı bir cevabı not almak ya
  /// da bir arkadaşına yazmak için ekran görüntüsü alıyordu.
  Future<void> _mesajSecenekleri(SohbetMesaji m) {
    HapticFeedback.mediumImpact();
    final l10n = AppLocalizations.of(context);
    return showRythoSheet<void>(
      context,
      builder: (sayfa) => Padding(
        padding: const EdgeInsets.fromLTRB(
            RythoSpace.lg, RythoSpace.sm, RythoSpace.lg, RythoSpace.lg),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          ListeSatiri(
            leading: const Icon(Icons.content_copy_rounded,
                size: 20, color: RythoColors.lilac),
            title: l10n.chatCopy,
            // Chevron YOK: satır bir yere götürmez, eylemi orada yapar.
            trailing: const SizedBox.shrink(),
            onTap: () {
              Navigator.of(sayfa).pop();
              _kopyala(m);
            },
          ),
          // Kullanıcının kendi mesajı paylaşılmaz (bkz. [_paylas]).
          if (m.tur == MesajTuru.rytho)
            ListeSatiri(
              leading: const Icon(Icons.ios_share_rounded,
                  size: 20, color: RythoColors.lilac),
              title: l10n.shareReading,
              trailing: const SizedBox.shrink(),
              onTap: () {
                Navigator.of(sayfa).pop();
                _paylas(m.text);
              },
            ),
        ]),
      ),
    );
  }

  /// Panoya: Rytho'nun metni markdown işaretlerinden arınmış gider —
  /// yapıştırılan yerde `**` görünmesin. Kullanıcının yazdığı OLDUĞU gibi
  /// gider: onun yıldızı yıldızdır (balondaki kuralın aynısı).
  Future<void> _kopyala(SohbetMesaji m) async {
    final metin = m.tur == MesajTuru.rytho ? markdownToPlain(m.text) : m.text;
    await Clipboard.setData(ClipboardData(text: metin));
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(AppLocalizations.of(context).chatCopied)));
  }

  /// Rytho cevabını paylaşım kartına basar (mesaj menüsünden).
  ///
  /// Kullanıcının kendi mesajı paylaşılmaz: kart "Rytho ile sohbetimden"
  /// diyor ve sohbetin sorusu çoğu zaman kişisel. Gövde markdown'dan
  /// arındırılır; tarih kartın ÜRETİM günü (doğum verisi değil).
  Future<void> _paylas(String metin) {
    return shareReportCard(
      context,
      title: AppLocalizations.of(context).chatShareCardTitle,
      body: markdownToPlain(metin),
      dateLabel: bugununEtiketi(),
      glyph: '✦',
    );
  }

  /// Satırın giriş animasyonu — balon dili (hafif taşmalı canlılık).
  /// Hareket azaltmada çocuk çıplak döner.
  ///
  /// [m] verilirse animasyon YALNIZ o satır [_girisBekleyen]deyken oynar;
  /// değilse satır son karesinde (değer 1) kurulur. Sarmalayıcı iki hâlde
  /// de AYNI: oynayan bir animasyonu yarıda kesen bir yeniden kurulum
  /// ağacın biçimini değiştirmesin diye — `Animate` değer değişince son
  /// kareye zaten oturur.
  Widget _belir(Widget child, {SohbetMesaji? m, bool olcek = false}) {
    if (reduceMotion(context)) {
      // Oynamayacak animasyonun sırası da tutulmaz: hareket sonradan
      // açılırsa eski satırlar bir anda belirmesin.
      if (m != null) _girisBekleyen.remove(m);
      return child;
    }
    final oynat = m == null || _girisBekleyen.contains(m);
    var zincir = child
        .animate(
          autoPlay: oynat,
          value: oynat ? null : 1,
          onComplete: m == null ? null : (_) => _girisBekleyen.remove(m),
        )
        .fadeIn(duration: RythoMotion.base)
        .slideY(begin: 0.2, curve: RythoMotion.pop);
    if (olcek) {
      zincir = zincir.scale(
          begin: const Offset(0.92, 0.92),
          curve: RythoMotion.pop,
          duration: RythoMotion.base);
    }
    return zincir;
  }

  /// İki satır aynı balon grubunda mı: aynı gönderen, aynı gün.
  ///
  /// Grup, mesajlaşma uygulamalarının ardışık mesajları birbirine
  /// yapıştırdığı küme: aralarında dar boşluk, amblem ve saat yalnız
  /// grubun dibinde. Gün değişiyorsa araya ayırıcı girer ve grup orada
  /// biter. Damgası olmayan satırda gün bilinmez; o yüzden yalnız gönderen
  /// belirler (gün uydurulmaz).
  bool _ayniGrup(SohbetMesaji? a, SohbetMesaji? b) {
    if (a == null || b == null || !a.balonMu || a.tur != b.tur) return false;
    final za = a.zaman, zb = b.zaman;
    return za == null || zb == null || ayniTakvimGunu(za, zb);
  }

  /// [k]. satırın üstüne gün ayırıcısı gerekiyorsa o günün anı.
  ///
  /// Ayırıcı, damgalı bir satırın günü ondan önceki SON DAMGALI satırın
  /// gününden farklıysa ya da o satır konuşmanın ilk damgalı satırıysa
  /// çıkar. Damgasız satır ayırıcı doğurmaz.
  DateTime? _ayiriciGunu(int k) {
    final z = _messages[k].zaman;
    if (z == null) return null;
    for (var j = k - 1; j >= 0; j--) {
      final once = _messages[j].zaman;
      if (once != null) return ayniTakvimGunu(once, z) ? null : z;
    }
    return z;
  }

  /// Listenin [k]. mesajının hücresi: (varsa) gün ayırıcısı + satır.
  Widget _hucre(int k) {
    final m = _messages[k];
    final n = _messages.length;
    final ayiriciGunu = _ayiriciGunu(k);
    final onceki = k > 0 ? _messages[k - 1] : null;
    final grupBasi = ayiriciGunu != null || !_ayniGrup(onceki, m);
    // Noktalar her zaman YENİ bir Rytho grubu açar: son satır kullanıcının
    // mesajı ve grubu orada biter.
    final grupSonu = k == n - 1
        ? true
        : _ayiriciGunu(k + 1) != null || !_ayniGrup(m, _messages[k + 1]);
    final ust = k == 0
        ? 0.0
        : (grupBasi || !m.balonMu ? RythoSpace.md : RythoSpace.xs);
    return Padding(
      padding: EdgeInsets.only(top: ust),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (ayiriciGunu != null) _GunAyirici(gun: ayiriciGunu),
          _belir(_satir(m, grupBasi: grupBasi, grupSonu: grupSonu),
              m: m, olcek: true),
        ],
      ),
    );
  }

  Widget _satir(SohbetMesaji m,
      {required bool grupBasi, required bool grupSonu}) {
    switch (m.tur) {
      case MesajTuru.hata:
        // Hata kartı TEK bileşen (ErrorCard): madder ikon + metin + Tekrar
        // dene. "Bu ekranı bildir" kapalı — her düşen mesajın altında iki
        // düğme sohbeti forma çevirirdi; bildirim yolu profilde duruyor.
        return ErrorCard(
          message: m.text,
          onRetry: () => _tekrarDene(m),
          reportable: false,
        );
      case MesajTuru.sistem:
        return ErrorCard(
          message: m.text,
          onRetry: () => _tohumuYenidenDene(m),
          screen: 'chat',
        );
      case MesajTuru.kullanici:
      case MesajTuru.rytho:
        final mine = m.tur == MesajTuru.kullanici;
        final balon = SohbetBalonu(
          text: m.text,
          mine: mine,
          grupBasi: grupBasi,
          grupSonu: grupSonu,
          onLongPress: () => _mesajSecenekleri(m),
        );
        final zaman = m.zaman;
        // Saat grubun dibinde, tek kez: her balonun altında tekrar eden
        // aynı dakika satırları sohbeti tabloya çevirirdi.
        final saat = grupSonu && zaman != null
            ? Text(
                mesajSaati(zaman,
                    Localizations.localeOf(context).toLanguageTag()),
                style: RythoType.dataSmall)
            : null;
        if (mine) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              balon,
              if (saat != null)
                Padding(
                  padding: const EdgeInsets.only(
                      top: RythoSpace.xs, right: RythoSpace.xs),
                  child: saat,
                ),
            ],
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                // Amblem grubun DİBİNDE (son balonun yanında): noktalar da
                // orada durur ve cevaba dönüşürken amblem yerinden oynamaz.
                if (grupSonu)
                  const RythoAvatari(boyut: _kBalonAvatari)
                else
                  const SizedBox(width: _kBalonAvatari),
                const SizedBox(width: RythoSpace.sm),
                // Esner: 320 dp'de amblem + boşluk + balonun tavanı
                // satırı aşabiliyordu.
                Flexible(child: balon),
              ],
            ),
            if (saat != null)
              Padding(
                padding: const EdgeInsets.only(
                    top: RythoSpace.xs,
                    left: _kBalonAvatari + RythoSpace.sm + RythoSpace.xs),
                child: saat,
              ),
          ],
        );
    }
  }

  /// Rytho yazıyor: amblem + noktalar, cevabın gireceği yerde.
  Widget _yaziyorSatiri() => const Padding(
        padding: EdgeInsets.only(top: RythoSpace.md),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            RythoAvatari(boyut: _kBalonAvatari),
            SizedBox(width: RythoSpace.sm),
            TypingDots(),
          ],
        ),
      );

  /// Mesaj listesi — TERS: kurucunun 0. öğesi en yeni satır (ya da
  /// "yazıyor" noktaları), liste giriş kutusuna yaslanır.
  ///
  /// NEDEN ters: düz listede kısa konuşma ekranın TEPESİNDEN başlıyor,
  /// giriş kutusunun üstünde büyük bir boşluk kalıyordu; klavye açılınca
  /// da kaydırma ofseti tepeden sabit kaldığı için son mesajlar klavyenin
  /// altına gömülüyordu. Ters listede ofset 0 en yeni mesajdır: ikisi de
  /// kendiliğinden çözülür ve liste tembel kalır (konu 400 mesaja kadar
  /// uzayabiliyor).
  Widget _mesajListesi() {
    final n = _messages.length;
    final noktalar = _busy ? 1 : 0;
    return Stack(children: [
      ListView.builder(
        controller: _scrollController,
        reverse: true,
        // Geçmişe kaydıran kullanıcı klavyeyi de indirmiş olur — okumak
        // için ekranın yarısını klavyeye bırakmasın.
        keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
        padding: const EdgeInsets.fromLTRB(
            RythoSpace.lg, RythoSpace.md, RythoSpace.lg, RythoSpace.md),
        itemCount: n + noktalar,
        // Yeni satır kurucu indekslerini bir kaydırıyor; hücreyi anahtarıyla
        // yeni yerine TAŞIMAK (yeniden kurmak yerine) giriş animasyonunun
        // ve morph'un durumunu kaydırmada korur.
        findChildIndexCallback: (anahtar) {
          for (final e in _hucreler.entries) {
            if (!identical(e.value, anahtar)) continue;
            final k = e.key;
            if (k == n) return noktalar == 1 ? 0 : null;
            return k < n ? n - 1 - k + noktalar : null;
          }
          return null;
        },
        itemBuilder: (_, i) {
          // Dots → balon morph'u (R12-C2): yanıt geldiğinde "yazıyor"
          // noktalarının durduğu hücreye AI balonu gelir — noktalar
          // cevabın gireceği mesaj indeksinin anahtarını taşır, hücre
          // AnimatedSwitcher içinde olduğundan noktalar sönerken balon
          // AYNI köşeden büyür. Sarmalayıcı HER hücrede sabit durur;
          // koşullu sarmak komşu hücrelerin durumunu düşürürdü.
          final int mesajIndeksi;
          final Key anahtar;
          final Widget icerik;
          if (i < noktalar) {
            mesajIndeksi = n;
            anahtar = const ValueKey('dots');
            icerik = _belir(_yaziyorSatiri());
          } else {
            mesajIndeksi = n - 1 - (i - noktalar);
            anahtar = ValueKey('m-$mesajIndeksi');
            icerik = _hucre(mesajIndeksi);
          }
          return AnimatedSwitcher(
            key: _hucreAnahtari(mesajIndeksi),
            duration: kapili(context, RythoMotion.base),
            // Sönen ve gelen çocuk SOL ALTA yaslanır: liste alttan
            // büyüdüğü için noktalar ile cevabın amblemi aynı köşede
            // buluşur (varsayılan ortalama noktaları cevabın ortasına
            // taşıyordu).
            layoutBuilder: (simdiki, oncekiler) => Stack(
              alignment: Alignment.bottomLeft,
              children: [...oncekiler, ?simdiki],
            ),
            transitionBuilder: (child, anim) => FadeTransition(
              opacity: anim,
              child: ScaleTransition(
                scale: Tween(begin: 0.9, end: 1.0).animate(CurvedAnimation(
                    parent: anim, curve: RythoMotion.settle)),
                alignment: Alignment.bottomLeft,
                child: child,
              ),
            ),
            child: KeyedSubtree(key: anahtar, child: icerik),
          );
        },
      ),
      Positioned(
        right: RythoSpace.lg,
        bottom: RythoSpace.sm,
        child: _EnYeniyeIn(gorunur: _altaUzak, onTap: _scrollDown),
      ),
    ]);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    // Konu henüz başlamadı: öneri çipleri yalnız burada, "yeni konu"
    // düğmesi burada YOK (zaten yeni bir konudasın; dokununca hiçbir şey
    // olmayan bir düğme, olmayan bir düğmeden kötü).
    final bos = _messages.isEmpty && !_seeding;
    return CosmicScaffold(
      appBar: AppBar(
        // Mesajlaşma başlığı: amblem + ad, geri okunun hemen yanında.
        centerTitle: false,
        title: Row(mainAxisSize: MainAxisSize.min, children: [
          const RythoAvatari(boyut: 32),
          const SizedBox(width: RythoSpace.sm),
          // Başlık esnemiyordu: `AppBar` eylemleri (bakiye çipi) yer
          // aldıktan sonra kalan darlıkta uzun çeviri + büyük ölçekte
          // başlık sağdan kırpılıyordu.
          Flexible(child: Text(l10n.chatTitle)),
        ]),
        actions: const [
          // Bakiye çipi TEK bileşen (`TokenChip`): üç hâli, düşük bakiye
          // eşiği ve hedefi (mağaza) orada. Sohbetin kendi çipi ✦ simgesi,
          // elle 30 eşiği ve ayrı rotasıyla ondan üç yerde ayrışmıştı.
          Padding(
            padding: EdgeInsets.only(right: RythoSpace.md),
            child: TokenChip(),
          ),
        ],
      ),
      body: Column(children: [
        Expanded(
          child: _seeding
              ? const Center(child: AstrolabeSpinner())
              : _messages.isEmpty
                  ? const _EmptyState()
                  : _mesajListesi(),
        ),
        // Öneri çipleri — aktif '@' varken bant WhatsApp-tarzı DİKEY
        // aday listesine dönüşür (OB1; GT6'daki yatay çip "IconData(U+…)"
        // hatasıyla birlikte gitti). Mesaj listesi Expanded'da olduğu
        // için Overlay gerekmez: bant büyür, giriş satırı klavyenin
        // üstünde sabit kalır.
        //
        // Çipler YALNIZ boş konuda: konuşma başlayınca genel başlangıç
        // soruları ("Kariyer", "Aşk hayatı") bağlamdan kopuk kalıyor ve
        // her ekranda mesaj alanından bir şerit yiyordu.
        if (_activeMention != null)
          ConstrainedBox(
            constraints: const BoxConstraints(maxHeight: 220),
            child: _MentionBand(
              query: _activeMention!.query,
              onSelect: _selectMention,
            ),
          )
        else if (bos)
          SizedBox(
            height: 40,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: RythoSpace.lg),
              itemCount: _suggestions(l10n).length,
              separatorBuilder: (_, _) => const SizedBox(width: RythoSpace.sm),
              itemBuilder: (_, i) => Center(
                child: SuggestionChip(
                  text: _suggestions(l10n)[i],
                  ince: true,
                  onTap: () => _send(_suggestions(l10n)[i]),
                ),
              ),
            ),
          ),
        // Ekli bağlam çipi: bahsedilen kişi/arkadaş bu MESAJA iliştirildi.
        if (_mentionName != null)
          Padding(
            padding: const EdgeInsets.fromLTRB(
                RythoSpace.lg, RythoSpace.xs, RythoSpace.lg, 0),
            child: Align(
              alignment: Alignment.centerLeft,
              child: Container(
                padding: const EdgeInsets.symmetric(
                    horizontal: RythoSpace.sm, vertical: RythoSpace.xs),
                decoration: BoxDecoration(
                  color: RythoColors.lilac.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(RythoRadius.pill),
                  border: Border.all(
                      color: RythoColors.lilac.withValues(alpha: 0.34)),
                ),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  // Çipin metni KULLANICI ADI içeriyor (uzunluğu bizim
                  // denetimimizde değil) ve esnemiyordu; uzun adda kapatma
                  // ikonu ekran dışına taşıyordu. `Flexible` sarmasına
                  // izin verir — ad kırpılmaz.
                  Flexible(
                    child: Text(l10n.chatMentionAttached(_mentionName!),
                        style: RythoType.dataSmall
                            .copyWith(color: RythoColors.lilac)),
                  ),
                  const SizedBox(width: RythoSpace.xs),
                  Pressable(
                    onTap: _clearMention,
                    child: Tooltip(
                      message: l10n.chatMentionClearTooltip,
                      child: const Icon(Icons.close_rounded,
                          size: 14, color: RythoColors.lilac),
                    ),
                  ),
                ]),
              ),
            ),
          ),
        const SizedBox(height: RythoSpace.xs),
        // 429 notu: sunucunun söylediği bekleme bitene kadar geri sayar;
        // yoksa hiç çizilmez (`kota_bekleme.dart`).
        const KotaBeklemeNotu(),
        // Giriş satırı: [yeni konu] + hap (metin + bütünleşik gönder).
        Padding(
          padding: const EdgeInsets.fromLTRB(
              RythoSpace.md, RythoSpace.xs, RythoSpace.md, RythoSpace.sm),
          child: SafeArea(
            top: false,
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                if (!bos) ...[
                  _YeniKonuDugmesi(onTap: _newConversation),
                  const SizedBox(width: RythoSpace.xs),
                ],
                Expanded(child: _girisHapi(l10n)),
              ],
            ),
          ),
        ),
      ]),
    );
  }

  /// Giriş kutusu: hap biçimi, gönder düğmesi içinde.
  ///
  /// Eski hâl üç ayrı parçaydı (çerçeveli kutu + dışarıda degrade daire +
  /// "+" dairesi); gönder düğmesi kutudan kopuk durunca göz iki hedef
  /// arıyordu. Odakta kontur lilaya döner — klavye açıkken nereye
  /// yazıldığı belli olsun.
  Widget _girisHapi(AppLocalizations l10n) {
    final kose = BorderRadius.circular(kMinInteractiveDimension / 2);
    return ListenableBuilder(
      listenable: _odak,
      builder: (context, child) => AnimatedContainer(
        duration: kapili(context, RythoMotion.fast),
        constraints:
            const BoxConstraints(minHeight: kMinInteractiveDimension),
        decoration: BoxDecoration(
          color: RythoColors.inkLighter,
          borderRadius: kose,
          border: Border.all(
              color: _odak.hasFocus
                  ? RythoColors.lilac.withValues(alpha: 0.55)
                  : RythoColors.glassStroke),
        ),
        child: child,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          Expanded(
            child: TextField(
              controller: _controller,
              focusNode: _odak,
              style: RythoType.body,
              minLines: 1,
              maxLines: 4,
              textCapitalization: TextCapitalization.sentences,
              decoration: InputDecoration(
                hintText: l10n.chatHint,
                hintStyle:
                    RythoType.body.copyWith(color: RythoColors.parchmentDim),
                // Kabı hap çiziyor; temanın dolgu ve çerçevesi kapanır.
                filled: false,
                isDense: true,
                border: InputBorder.none,
                enabledBorder: InputBorder.none,
                focusedBorder: InputBorder.none,
                contentPadding: const EdgeInsets.fromLTRB(RythoSpace.lg,
                    RythoSpace.md, RythoSpace.xs, RythoSpace.md),
              ),
              onSubmitted: (_) => _send(),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(RythoSpace.xs),
            child: ValueListenableBuilder<TextEditingValue>(
              valueListenable: _controller,
              builder: (context, deger, _) {
                // Boş metinde ya da cevap beklenirken düğme sönük: `_send`
                // o hâllerde zaten hiçbir şey göndermiyor, parlak düğme
                // gönderilecekmiş gibi vaat ediyordu.
                final hazir = deger.text.trim().isNotEmpty && !_busy;
                // İkon-tek düğme: ekran okuyucu etiketi `Pressable`dan.
                return Pressable(
                  onTap: _send,
                  semanticLabel: l10n.chatSend,
                  child: AnimatedContainer(
                    duration: kapili(context, RythoMotion.fast),
                    width: 40,
                    height: 40,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      // K5: ikon taşıyan dolu düğme → kontrastı ölçülü CTA
                      // degradesi.
                      gradient: hazir ? RythoColors.ctaGradient : null,
                      color: hazir ? null : RythoColors.inkLight,
                    ),
                    child: Icon(Icons.arrow_upward_rounded,
                        size: 20,
                        color: hazir
                            ? RythoColors.onGradient
                            : RythoColors.parchmentDim),
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}

/// "+" = YENİ KONU. Bir dönem handler'sız çıplak Container'dı — dokununca
/// hiçbir şey olmuyordu (kullanıcı fark etti). Hap ile aynı yükseklikte
/// 48 dp dokunma alanı; görünen daire daha küçük, giriş kutusuyla yarışmaz.
class _YeniKonuDugmesi extends StatelessWidget {
  const _YeniKonuDugmesi({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Pressable(
      onTap: onTap,
      semanticLabel: l10n.newConversation,
      child: Tooltip(
        message: l10n.newConversation,
        child: SizedBox.square(
          dimension: kMinInteractiveDimension,
          child: Center(
            child: Container(
              width: 40,
              height: 40,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: RythoColors.inkLight,
                border: Border.all(color: RythoColors.glassStroke),
              ),
              child: const Icon(Icons.add_comment_outlined,
                  size: 19, color: RythoColors.lilac),
            ),
          ),
        ),
      ),
    );
  }
}

/// "En yeniye in" — kullanıcı geçmişe yarım ekrandan fazla kaydırınca
/// listenin sağ altında belirir.
class _EnYeniyeIn extends StatelessWidget {
  const _EnYeniyeIn({required this.gorunur, required this.onTap});

  final ValueListenable<bool> gorunur;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return ValueListenableBuilder<bool>(
      valueListenable: gorunur,
      builder: (context, acik, _) => IgnorePointer(
        // Gizliyken ne dokunuş ne ekran okuyucu: ölçeği sıfır bir düğme
        // hâlâ dokunulabilir ve duyurulabilir kalırdı.
        ignoring: !acik,
        child: ExcludeSemantics(
          excluding: !acik,
          child: AnimatedScale(
            scale: acik ? 1 : 0,
            duration: kapili(context, RythoMotion.fast),
            curve: RythoMotion.settle,
            child: Pressable(
              onTap: onTap,
              semanticLabel: l10n.chatScrollToLatest,
              child: Container(
                width: 40,
                height: 40,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: RythoColors.inkLighter,
                  border: Border.all(color: RythoColors.glassStroke),
                  boxShadow: const [RythoColors.kartGolgesi],
                ),
                child: const Icon(Icons.keyboard_arrow_down_rounded,
                    size: 24, color: RythoColors.lilac),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Gün ayırıcısı: "Bugün", "Dün", "20 Aralık" — ortada küçük cam hap.
class _GunAyirici extends StatelessWidget {
  const _GunAyirici({required this.gun});

  final DateTime gun;

  @override
  Widget build(BuildContext context) {
    final etiket = gunAyiriciEtiketi(AppLocalizations.of(context), gun,
        DateTime.now(), Localizations.localeOf(context).toLanguageTag());
    return Padding(
      padding: const EdgeInsets.only(bottom: RythoSpace.md),
      child: Center(
        child: Container(
          padding: const EdgeInsets.symmetric(
              horizontal: RythoSpace.md, vertical: RythoSpace.xs),
          decoration: BoxDecoration(
            color: RythoColors.inkLight,
            borderRadius: BorderRadius.circular(RythoRadius.pill),
            border: Border.all(color: RythoColors.glassStroke),
          ),
          child: Text(etiket, style: RythoType.caption),
        ),
      ),
    );
  }
}

/// Rytho'nun yuvarlak amblemi — sohbet başlığında, Rytho balonunun yanında
/// ve konu listesinin satırında. TEK çizim: üç yerde ayrı yazılsaydı boyut
/// ile degrade ayrışırdı. Amblem DEKORATİF (K5): `primaryGradient`te
/// kalır; ekran okuyucuya bir şey söylemez — adı yanındaki metin taşır,
/// ✦ ise "dört köşeli yıldız" diye okunurdu.
class RythoAvatari extends StatelessWidget {
  const RythoAvatari({super.key, required this.boyut});

  final double boyut;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: Container(
          width: boyut,
          height: boyut,
          alignment: Alignment.center,
          decoration: const BoxDecoration(
            shape: BoxShape.circle,
            gradient: RythoColors.primaryGradient,
          ),
          // Glif dairenin boyuyla ölçeklenir: üç boyutta aynı oran.
          child: Text('✦',
              style: RythoText.glyph(boyut * 0.46,
                  color: RythoColors.onGradient)),
        ),
      );
}

/// Sohbet balonu: kullanıcı sağda marka degradesinde (beyaz metin), Rytho
/// solda sakin koyu yüzeyde (parşömen metin).
///
/// Sahip, 2026-12-21: Rytho balonu genişliğin büyük kısmını kaplayan
/// doygun mor→pembe degradeydi ve uzun cevapta göz yoruyordu. Okunan
/// metin artık kartlarla aynı kalkık yüzeyde; marka rengi kullanıcının
/// kısa sözüne geçti — mesajlaşma uygulamalarında da vurgu "benim"
/// tarafımdadır. Kontrast: degrade her durakta beyazla ≥ 4,5:1 (K5,
/// `kontrast_test`); koyu yüzey parşömenle çok üstünde.
///
/// Rytho'nun metni `MarkdownText` ile çizilir: model `**kalın**` ve madde
/// işareti üretiyor ve düz `Text` onları ham işaret olarak basıyordu.
/// Kullanıcının metni düz kalır — onun yazdığı yıldız yıldızdır.
///
/// Köşeler gruplamayı taşır: göndericinin tarafındaki köşeler küçük
/// ([grupBasi] değilse üst, her zaman alt) — ardışık balonlar birbirine
/// yapışık, grubun dibindeki balon amblemin/kenarın yanında kuyruklu.
/// [onLongPress]: uzun basış mesaj menüsü (kopyala / paylaş).
class SohbetBalonu extends StatelessWidget {
  const SohbetBalonu({
    super.key,
    required this.text,
    required this.mine,
    this.onLongPress,
    this.grupBasi = true,
    this.grupSonu = true,
  });

  final String text;
  final bool mine;
  final VoidCallback? onLongPress;
  final bool grupBasi;
  final bool grupSonu;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    const genis = Radius.circular(RythoRadius.card);
    const dar = Radius.circular(RythoRadius.xs);
    final ustTaraf = grupBasi ? genis : dar;
    // Grubun dibi kuyruk (dar), ortası da dar: ardışık balonlar yapışık.
    const altTaraf = dar;
    final govde = Container(
      // Dolgu iki balonda da simetrik: `MarkdownText` son paragrafın alt
      // dolgusunu kendisi sıfırlıyor; balon da sıfırlarsa son satır kenara
      // yapışıyordu (eski yorum, MarkdownText düzelmeden önceki hâli
      // anlatıyordu).
      padding: const EdgeInsets.symmetric(
          horizontal: RythoSpace.lg, vertical: RythoSpace.md),
      constraints: BoxConstraints(
          maxWidth: MediaQuery.of(context).size.width * (mine ? 0.75 : 0.82)),
      decoration: BoxDecoration(
        gradient: mine ? RythoColors.ctaGradient : RythoColors.yuzeyDegrade,
        border: mine ? null : Border.all(color: RythoColors.glassStroke),
        borderRadius: BorderRadius.only(
          topLeft: mine ? genis : ustTaraf,
          topRight: mine ? ustTaraf : genis,
          bottomLeft: mine ? genis : altTaraf,
          bottomRight: mine ? altTaraf : genis,
        ),
        // Parıltı yalnız markanın balonunda ve ölçülü; Rytho'nun yüzeyi
        // sakin — uzun cevabın etrafında ışık halesi dikkati metinden
        // çalıyordu.
        boxShadow: mine
            ? const [
                BoxShadow(
                    color: RythoColors.goldGlow,
                    blurRadius: 10,
                    offset: Offset(0, 2)),
              ]
            : null,
      ),
      child: mine
          ? Text(text,
              style: RythoType.body.copyWith(color: RythoColors.onGradient))
          : MarkdownText(text, baseStyle: RythoType.body),
    );
    if (onLongPress == null) return govde;
    // `Pressable` uzun basış bilmez (basma tepkisi + tek dokunuş); balon
    // dokununca hiçbir şey yapmaz, yalnız uzun basışta mesaj menüsünü
    // açar. Ekran okuyucu için eylem `Semantics.onLongPress` ile duyurulur
    // — görünmez bir jest tek başına keşfedilemez.
    return Semantics(
      onLongPress: onLongPress,
      onLongPressHint: l10n.chatMessageOptions,
      child: GestureDetector(
        onLongPress: onLongPress,
        child: govde,
      ),
    );
  }
}

class _EmptyState extends ConsumerWidget {
  const _EmptyState();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    // Mesaj bedeli HARCAMADAN ÖNCE (D7): sohbetin bedeli bir tur boyunca
    // yalnız mağazanın toplu cümlesinde yazıyordu. Sayı cüzdanın `costs`
    // haritasından; okunamadıysa satır yok.
    final bedel =
        bedelOku(ref.watch(walletProvider).value, PlusOzellik.chat);
    // Klavye açılınca alan daralır (küçük telefonda ~200 px); ortalanmış
    // sabit sütun o zaman taşıyordu. Kaydırılabilir kap, alan yeterken
    // içeriği yine ortada tutar.
    return LayoutBuilder(
      builder: (context, alan) => SingleChildScrollView(
        child: ConstrainedBox(
          constraints: BoxConstraints(minHeight: alan.maxHeight),
          child: Center(
            child: RythoReveal(
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: RythoSpace.lg),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Builder(builder: (context) {
                      // Boş-durum küresi DEKORATİF: `primaryGradient`'ta
                      // kalır (K5 yalnız metin taşıyan yüzeyleri
                      // koyulaştırır).
                      final hero = Container(
                        width: 76,
                        height: 76,
                        alignment: Alignment.center,
                        decoration: const BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: RythoColors.primaryGradient,
                          boxShadow: [
                            BoxShadow(
                                color: RythoColors.magentaGlow,
                                blurRadius: 34),
                          ],
                        ),
                        child: Text('✦',
                            style: RythoText.glyph(32,
                                color: RythoColors.onGradient)),
                      );
                      // OT5 sürüklenme onarımı: bu nabız reduceMotion
                      // kapısı OLMAYAN tek döngülü animasyondu. Süresi dock
                      // merkezinin nefesiyle aynı token: iki "nefes" iki
                      // hızda atmasın.
                      if (reduceMotion(context)) return hero;
                      return hero
                          .animate(onPlay: (c) => c.repeat(reverse: true))
                          .scale(
                              begin: const Offset(1, 1),
                              end: const Offset(1.06, 1.06),
                              duration: RythoMotion.breath,
                              curve: Curves.easeInOut);
                    }),
                    const SizedBox(height: RythoSpace.lg),
                    // Marka başlığı ARB'den (`chatTitle` = "Rytho AI",
                    // AppBar'la aynı kaynak): literal beşinci kopya olurdu.
                    Text(l10n.chatTitle, style: RythoType.heroSmall),
                    const SizedBox(height: RythoSpace.sm),
                    Padding(
                      padding: const EdgeInsets.symmetric(
                          horizontal: RythoSpace.xxl),
                      child: Text(
                        l10n.chatEmptyBody,
                        textAlign: TextAlign.center,
                        style: RythoType.bodyDim,
                      ),
                    ),
                    if (bedel != null) ...[
                      const SizedBox(height: RythoSpace.sm),
                      Text(l10n.chatCostNote(bedel),
                          style: RythoType.caption),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Aktif '@' sorgusuna göre bahsetme adayları bandı (GT6).
///
/// Öneri çipi bandının yerine geçer (aynı 42px yükseklik) — Overlay yok,
/// klavye ve girece dokunulmaz. Kişiler önce (ilişki ikonuyla), sonra
/// kabul edilmiş arkadaşlar ('@' önekiyle).
class _MentionBand extends ConsumerWidget {
  const _MentionBand({required this.query, required this.onSelect});

  final String query;
  final ValueChanged<MentionCandidate> onSelect;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final kisiler = ref.watch(peopleProvider).value ?? const <Person>[];
    final arkadaslar = ref.watch(friendsProvider).value ?? const <Friend>[];
    final adaylar = mentionCandidates(
      query, kisiler, arkadaslar,
      (k) => k.label ?? relationLabel(l10n, k.relation),
    );
    return MentionCandidateList(candidates: adaylar, onSelect: onSelect);
  }
}

/// WhatsApp-tarzı dikey aday listesi (OB1) — SAF: provider bilmez,
/// doğrudan test edilir (GT6'daki "IconData(U+…)" hatası bandı çizen
/// tek bir test olmadığı için sızmıştı).
///
/// Satır `ListeSatiri` (D3 tek liste satırı): 34px daire (kişide ilişki
/// EMOJİSİ — IconData değil; arkadaşta baş harf), ad, soluk alt satır
/// (kişi: burç ya da ilişki adı; arkadaş: @kullanıcıadı · burç).
class MentionCandidateList extends StatelessWidget {
  const MentionCandidateList(
      {super.key, required this.candidates, required this.onSelect});

  final List<MentionCandidate> candidates;
  final ValueChanged<MentionCandidate> onSelect;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    if (candidates.isEmpty) {
      return SizedBox(
        height: 42,
        child: Center(
          child: Text(l10n.chatMentionEmpty,
              style: RythoType.dataSmall
                  .copyWith(color: RythoColors.parchmentDim)),
        ),
      );
    }
    return ListView.builder(
      shrinkWrap: true,
      padding: const EdgeInsets.symmetric(
          horizontal: RythoSpace.lg, vertical: RythoSpace.xs),
      itemCount: candidates.length,
      itemBuilder: (_, i) {
        final aday = candidates[i];
        final burc = localizedSignName(l10n, aday.sunSign);
        final altSatir = aday.relation != null
            ? (burc.isNotEmpty ? burc : relationLabel(l10n, aday.relation!))
            : [
                if (aday.username != null) '@${aday.username}',
                if (burc.isNotEmpty) burc,
              ].join(' · ');
        return ListeSatiri(
          leading: Container(
            width: 34,
            height: 34,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: RythoColors.lilac.withValues(alpha: 0.14),
            ),
            child: aday.relation != null
                ? Text(relationEmoji(aday.relation!),
                    style: RythoText.emoji(16))
                // Baş harf Türkçe büyütülür: "ilknur" → "İ", "I" değil.
                : Text(
                    aday.display.isEmpty ? '@' : trBuyuk(aday.display[0]),
                    style: RythoType.body.copyWith(
                        color: RythoColors.lilac, fontWeight: FontWeight.w700)),
          ),
          title: aday.display,
          subtitle: altSatir.isEmpty ? null : altSatir,
          // Chevron YOK: seçim bir yere götürmez, adı metne ekler.
          trailing: const SizedBox.shrink(),
          onTap: () => onSelect(aday),
        );
      },
    );
  }
}
