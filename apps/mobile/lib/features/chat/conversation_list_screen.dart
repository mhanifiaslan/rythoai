/// Konu listesi — sohbetin yeni giriş kapısı (Revize R4).
///
/// Kullanıcının isteği birebir: "mesajlar konu konu en yeniden eskiye göre
/// sıralanmalı, kaldığı yerden devam edebilmeli veyahut yeni bir konu ile
/// yeni mesajlaşmalar yapılabilmeli." Satıra dokun → kaldığı yerden;
/// alt-sağdaki düğme → yeni konu. Konu 30 gün kullanılmazsa sunucu temizler.
///
/// Görünüm bir mesajlaşma uygulamasının gelen kutusu (sahip, 2026-12-21:
/// "önceki konuşmaların görünümü hoş durmuyor … daha iştah açıcı"): her
/// konu çerçeveli bir kart değil, ince çizgiyle ayrılan düz bir satır;
/// solda Rytho'nun amblemi, sağ üstte son hareketin zamanı, konular
/// "Bugün / Dün / Son 7 gün / Daha önce" bölümlerinde. Kart yığını göze
/// bir menü gibi geliyordu; satır dizisi "sürüp giden konuşmalar" der.
///
/// Satırda son mesajın ÖNİZLEMESİ YOK: konu belgesi son mesajı taşımıyor
/// (`title`, `updatedAt`, `messageCount`, `openedBy`); onu çekmek konu
/// başına ayrı bir okuma demek. Olmayan veri uydurulmaz — tek ikinci
/// satır, ölçülen bir durum: Rytho'nun açıp cevabını beklediği konu.
library;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api.dart' show apiProvider, friendlyError;
import '../../core/conversations.dart';
import '../../l10n/app_localizations.dart';
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/atlas_widgets.dart';
import '../../widgets/common.dart';
import '../../widgets/cosmic_scaffold.dart';
import '../../widgets/glass.dart';
import '../../widgets/nebula_widgets.dart' show Pressable;
import '../../widgets/motion.dart';
import 'chat_screen.dart';
import 'sohbet_zamani.dart';

/// FAB'ın liste üzerinde kapladığı dikey alan.
///
/// Düğme yüksekliği (dokunma hedefi tabanı) + `Scaffold`'un FAB kenar payı
/// + bir nefes. Liste alt boşluğuna EKLENİR: son kart düğmenin altında
/// kalırsa kullanıcı o konuya hiç dokunamaz.
const double _fabAlani =
    kMinInteractiveDimension + RythoSpace.xl + RythoSpace.lg;

/// Satırdaki amblem: başlık iki satıra sararken bile satırın yüksekliğini
/// taşıyan boy — mesajlaşma uygulamalarının kişi fotoğrafı ölçüsü.
const double _kSatirAvatari = 44;

class ConversationListScreen extends ConsumerWidget {
  const ConversationListScreen({super.key});

  void _ac(BuildContext context, {String? conversationId}) {
    Navigator.of(context).push(MaterialPageRoute(
      builder: (_) => ChatScreen(conversationId: conversationId),
    ));
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final konular = ref.watch(conversationsProvider);

    return CosmicScaffold(
      appBar: AppBar(title: Text(l10n.chatTitle)),
      // Yeni konu eylemi sağ üstten ALT-SAĞA indi (cihaz bulgusu: sağ üst
      // köşedeki ikona uzanmak için telefonu ikinci ele almak gerekiyordu).
      // Sağ üstteki ikon KALDIRILDI, kopyalanmadı: aynı eylem iki yerde
      // dururken göz yine önce yukarıyı bulur, şikâyet sürerdi.
      //
      // Düğme YALNIZ dolu listede çıkar. Boş durumda ekranın ortasındaki
      // `GoldButton` zaten tek ve net eylem; ikisi birden aynı ekranda iki
      // birincil CTA demek olurdu.
      floatingActionButton: konular.maybeWhen<Widget?>(
        data: (liste) => liste.isEmpty
            ? null
            : YeniKonuFab(onPressed: () => _ac(context)),
        orElse: () => null,
      ),
      body: SafeArea(
        child: konular.when(
          // Satır iskeletleri (R12-B3): liste geleceği yerde liste hacmi —
          // tek iskelet bileşeni, dört eşit satır.
          loading: () => const SkeletonList(
              heights: [64, 64, 64, 64],
              padding: EdgeInsets.only(top: RythoSpace.md)),
          // Akış sağlayıcısı hatada DURUR: Firestore dinleyicisi düşünce
          // kendiliğinden yeniden bağlanmaz. Tek çıkış elle tazeleme —
          // "Tekrar dene"siz hata kartı kullanıcıyı ekranı kapatıp açmaya
          // mahkûm ediyordu.
          error: (e, _) => Padding(
            padding: const EdgeInsets.all(RythoSpace.xl),
            child: ErrorCard(
              message: friendlyError(e, l10n),
              onRetry: () => ref.invalidate(conversationsProvider),
              screen: 'chat',
            ),
          ),
          data: (liste) => liste.isEmpty
              ? EmptyState(
                  emoji: '✦',
                  title: l10n.chatEmptyTitle,
                  // Sohbetin boş-durum cümlesi ("aklından geçeni sor")
                  // burada eksik kalıyordu: bu ekran konuşmaların DURDUĞU
                  // yer ve kullanıcı ilk kez geldiğinde bunu bilmiyor.
                  description: l10n.chatListEmptyBody,
                  action: GoldButton(
                    text: l10n.newConversation,
                    onPressed: () => _ac(context),
                  ),
                )
              : _KonuListesi(
                  konular: liste,
                  onAc: (id) => _ac(context, conversationId: id),
                ),
        ),
      ),
    );
  }
}

/// Bölümlü konu listesi: başlık → satırlar, satır aralarında ince çizgi.
class _KonuListesi extends ConsumerWidget {
  const _KonuListesi({required this.konular, required this.onAc});

  final List<Conversation> konular;
  final ValueChanged<String> onAc;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final simdi = DateTime.now();
    // Düz öğe dizisi: bölüm başlığı (`ZamanBolumu`) ya da konu. Liste
    // sunucudan en yeniden eskiye gelir; başlık, bölüm değiştiği yerde
    // bir kez girer. Zamanı olmayan konu (sunucu damgası henüz inmemiş
    // yerel yazım) başlık DOĞURMAZ, bulunduğu bölümde kalır — hangi güne
    // ait olduğu bilinmiyor, bir bölüme atamak tahmin olurdu.
    final ogeler = <Object>[];
    ZamanBolumu? acik;
    for (final konu in konular) {
      final z = konu.updatedAt;
      if (z != null) {
        final bolum = zamanBolumu(z, simdi);
        if (bolum != acik) {
          ogeler.add(bolum);
          acik = bolum;
        }
      }
      ogeler.add(konu);
    }
    var sira = 0;
    final siralar = <Conversation, int>{
      for (final o in ogeler)
        if (o is Conversation) o: sira++,
    };
    return ListView.builder(
      // Alt boşluk FAB'ı da hesaba katar; yoksa son satır düğmenin altında
      // kalırdı.
      padding: const EdgeInsets.fromLTRB(
          RythoSpace.lg, 0, RythoSpace.lg, RythoSpace.xxl + _fabAlani),
      itemCount: ogeler.length,
      itemBuilder: (_, i) {
        final oge = ogeler[i];
        if (oge is ZamanBolumu) {
          return Padding(
            padding: EdgeInsets.only(
                top: i == 0 ? RythoSpace.sm : RythoSpace.xl,
                bottom: RythoSpace.xs),
            child: Semantics(
              header: true,
              child: Text(bolumEtiketi(l10n, oge), style: RythoType.label),
            ),
          );
        }
        final konu = oge as Conversation;
        // Çizgi yalnız iki konu ARASINDA: başlığın üstünde ya da listenin
        // sonunda kalan çizgi bölümü ikiye bölmüş gibi görünür.
        final cizgi = i + 1 < ogeler.length && ogeler[i + 1] is Conversation;
        // Kademeli giriş (R12-C3); uzun listede stagger borcu birikmesin
        // diye gecikme 8. satırda sabitlenir.
        return RythoReveal(
          index: siralar[konu]!.clamp(0, 7),
          child: Dismissible(
            key: ValueKey(konu.id),
            direction: DismissDirection.endToStart,
            background: Container(
              alignment: Alignment.centerRight,
              padding: const EdgeInsets.only(right: RythoSpace.xl),
              decoration: BoxDecoration(
                color: RythoColors.madder.withValues(alpha: 0.25),
                borderRadius: BorderRadius.circular(RythoRadius.card),
              ),
              child: const Icon(Icons.delete_outline_rounded,
                  color: RythoColors.madder),
            ),
            // Silme SUNUCUDAN; başarısızsa satır geri gelir — ekrandan
            // kaybolup arşivde yaşamaya devam eden bir konu, "sildim
            // sanmıştım" sürprizi doğururdu.
            confirmDismiss: (_) async {
              try {
                await deleteConversation(ref.read(apiProvider), konu.id);
                return true;
              } catch (e) {
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(content: Text(friendlyError(e, l10n))));
                }
                return false;
              }
            },
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                KonuSatiri(
                  konu: konu,
                  simdi: simdi,
                  onTap: () => onAc(konu.id),
                ),
                if (cizgi)
                  // Çizgi amblemin hizasından başlar (mesajlaşma
                  // uygulamalarının ayracı): satırlar metin sütunuyla
                  // ayrılır, amblem sütunu kesintisiz akar.
                  const Divider(
                    height: 1,
                    thickness: 1,
                    indent: _kSatirAvatari + RythoSpace.md,
                    color: RythoColors.line,
                  ),
              ],
            ),
          ),
        );
      },
    );
  }
}

/// Konu listesinin tek satırı: amblem · başlık · zaman.
///
/// Başlıkta ELLIPSIS YOK (design-system §9b): konu başlığının ayırt edici
/// kısmı çoğu zaman sondadır ve "…" tam onu keserdi; iki satıra sarar.
/// Zaman sağ üstte, mesajlaşma uygulamalarının dilinde: bugünse saat,
/// dünse "Dün", daha eskiyse gün ve ay (`konuZamanEtiketi`). Zaman yoksa
/// (yerel yazım, damga inmemiş) yer boş kalır — uydurulmaz.
///
/// Rytho'nun açıp cevabını beklediği konu (`cevapBekliyor`) okunmamış
/// sohbet gibi işaretlenir: amblemde lila nokta, zaman lila, altında tek
/// satır açıklama. Bildirimden gelmeyip listeden dönen kullanıcı, Rytho'nun
/// bir soru sorduğunu başka hiçbir yerden göremiyordu.
class KonuSatiri extends StatelessWidget {
  const KonuSatiri({
    super.key,
    required this.konu,
    required this.onTap,
    this.simdi,
  });

  final Conversation konu;
  final VoidCallback onTap;

  /// "Şimdi" — test sabit gün verebilsin diye; yoksa saatin kendisi.
  final DateTime? simdi;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final z = konu.updatedAt;
    final zamanMetni = z == null
        ? null
        : konuZamanEtiketi(z, simdi ?? DateTime.now(),
            Localizations.localeOf(context).toLanguageTag());
    final bekliyor = konu.cevapBekliyor;
    return Pressable(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: RythoSpace.md),
        child: Row(children: [
          SizedBox.square(
            dimension: _kSatirAvatari,
            child: Stack(clipBehavior: Clip.none, children: [
              const RythoAvatari(boyut: _kSatirAvatari),
              if (bekliyor)
                Positioned(
                  top: 0,
                  right: 0,
                  child: Container(
                    width: RythoSpace.md,
                    height: RythoSpace.md,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: RythoColors.lilac,
                      // Zemin rengi halka: nokta amblemin degradesinden
                      // ayrılsın.
                      border: Border.all(color: RythoColors.ink, width: 2),
                    ),
                  ),
                ),
            ]),
          ),
          const SizedBox(width: RythoSpace.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Expanded(
                    child: Text(konu.title,
                        maxLines: 2,
                        style: RythoText.body(15, w: FontWeight.w600)),
                  ),
                  if (zamanMetni != null) ...[
                    const SizedBox(width: RythoSpace.sm),
                    Padding(
                      // Başlığın ilk satırıyla aynı taban çizgisine yakın.
                      padding: const EdgeInsets.only(top: RythoSpace.xxs),
                      child: Text(zamanMetni,
                          style: bekliyor
                              ? RythoType.caption
                                  .copyWith(color: RythoColors.lilac)
                              : RythoType.caption),
                    ),
                  ],
                ]),
                if (bekliyor) ...[
                  const SizedBox(height: RythoSpace.xxs),
                  Text(l10n.chatListRythoAsked,
                      style:
                          RythoType.caption.copyWith(color: RythoColors.lilac)),
                ],
              ],
            ),
          ),
        ]),
      ),
    );
  }
}

/// Alt-sağdaki genişletilmiş "yeni konu" düğmesi — başparmak bölgesi.
///
/// Uygulamanın hareket dilinde: degrade dolgu, hap biçimi, ölçülü
/// parıltı, basınca 0,96 ölçek ve orta şiddette haptic (`GoldButton` /
/// `Pressable` deseninin aynısı; oradaki hafif dokunuşun bir tık üstü,
/// çünkü bu düğme bir ekran açıyor).
///
/// Sohbet turu (2026-12-21): kalem ikonu (mesajlaşma uygulamalarının
/// "yeni mesaj" işareti) ve daha ince hap — düz satırlı listenin üstünde
/// iri, parlak bir hap listeden çok göze batıyordu. Dolgu `ctaGradient`:
/// düğme METİN taşıyor ve `primaryGradient`ın magenta ucu beyazla AA
/// altında kalıyor (K5, `kontrast_test`); eski hâli dekoratif degradeydi.
///
/// Material'ın `FloatingActionButton`'ı KULLANILMADI: kendi dolgusunu,
/// yükseltisini ve gölgesini tema üzerinden dayatıyor, ikisi de token
/// kümesinin dışında kalıyordu. Konumlandırmayı yine `Scaffold` yapıyor
/// (`CosmicScaffold.floatingActionButton` → `endFloat`): alt güvenli alan,
/// klavye ve SnackBar için kayma hesabı orada zaten doğru ve sağ-sol
/// yönlü dillerde kendiliğinden yer değiştiriyor.
///
/// Kaydırırken GİZLENMEZ: bu ekranda listeler kısa (sunucu 20 konu
/// döndürüyor), gizlemenin maliyeti — kullanıcının düğmeyi geri getirmek
/// için ters yöne kaydırması — faydasından büyük.
class YeniKonuFab extends StatefulWidget {
  const YeniKonuFab({super.key, required this.onPressed});

  final VoidCallback onPressed;

  @override
  State<YeniKonuFab> createState() => _YeniKonuFabState();
}

class _YeniKonuFabState extends State<YeniKonuFab> {
  bool _basili = false;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    // Reduce-motion: basma tepkisi KALIR — dokunuşun karşılığını görmek
    // bir süs değil, geri bildirim. Düşen yalnızca ara kareler: ölçek
    // anında oturur, animasyon kurulmaz.
    final sabit = reduceMotion(context);
    return Semantics(
      button: true,
      label: l10n.newConversation,
      // İçerideki `Text` ayrı bir düğüm açmasın: ekran okuyucu tek düğme
      // duyar, etiketi iki kez okumaz.
      excludeSemantics: true,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTapDown: (_) => setState(() => _basili = true),
        onTapCancel: () => setState(() => _basili = false),
        onTapUp: (_) {
          setState(() => _basili = false);
          HapticFeedback.mediumImpact();
          widget.onPressed();
        },
        child: AnimatedScale(
          scale: _basili ? 0.96 : 1.0,
          duration: sabit ? Duration.zero : RythoMotion.fast,
          curve: RythoMotion.settle,
          child: Container(
            // Dokunma hedefi tabanı: yazı ölçeği küçükken bile 48 dp'nin
            // altına inmez.
            constraints:
                const BoxConstraints(minHeight: kMinInteractiveDimension),
            padding: const EdgeInsets.symmetric(
                horizontal: RythoSpace.lg + RythoSpace.xs,
                vertical: RythoSpace.sm),
            decoration: BoxDecoration(
              gradient: RythoColors.ctaGradient,
              borderRadius: BorderRadius.circular(RythoRadius.pill),
              border: Border.all(color: RythoColors.glassStroke),
              boxShadow: const [
                BoxShadow(
                    color: RythoColors.goldGlow,
                    blurRadius: 16,
                    spreadRadius: -2,
                    offset: Offset(0, 4)),
              ],
            ),
            child: Row(mainAxisSize: MainAxisSize.min, children: [
              const Icon(Icons.edit_rounded,
                  size: 18, color: RythoColors.onGradient),
              const SizedBox(width: RythoSpace.sm),
              // Etiket esner: 320 dp × 1,3 yazı ölçeğinde sarar, taşmaz.
              Flexible(
                child: Text(l10n.newConversation,
                    style: RythoType.button
                        .copyWith(color: RythoColors.onGradient)),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}
