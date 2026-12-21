/// Sohbet arşivi — istemci okuma katmanı (Revize R4).
///
/// Yazma tarafı tamamen SUNUCUDA (`backend/services/chat_history.py`):
/// istemci `conversations` altına yazamaz (rules `write: false`), yalnızca
/// kendi konularını okur. Silme bile uçtan (`DELETE /chat/conversations`).
///
/// Desen `friends.dart`'taki stream sağlayıcılarının aynısı: oturum
/// değişince akış kapanır, açıkken Firestore canlı dinlenir.
library;

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'providers.dart' show authStateProvider;

/// Konu özeti — liste ekranının satırı.
class Conversation {
  const Conversation({
    required this.id,
    required this.title,
    this.updatedAt,
    this.messageCount = 0,
    this.rythoActi = false,
  });

  final String id;
  final String title;
  final DateTime? updatedAt;
  final int messageCount;

  /// Konuyu RYTHO açtı mı (akşam bildirimi sorusu; sunucu `openedBy:
  /// 'rytho'` yazar). Yeni bir okuma DEĞİL: aynı dokümandaki var olan alan.
  final bool rythoActi;

  /// Rytho'nun sorusu hâlâ cevapsız mı — gelen kutusundaki "seni bekliyor"
  /// işareti bundan çizilir.
  ///
  /// Ölçüt sunucunun kendi ölçütüyle AYNI (`chat_history.prepare`,
  /// `seed_pending`): konuyu Rytho açtı ve içinde yalnız onun mesajı var.
  /// Kullanıcı cevap verdiği an `write_turn` sayacı 3'e çeker ve işaret
  /// kendiliğinden söner; istemcinin ayrıca "okundu" tutmasına gerek yok.
  bool get cevapBekliyor => rythoActi && messageCount <= 1;
}

/// Arşivlenmiş tek mesaj.
class ArchivedMessage {
  const ArchivedMessage(
      {required this.sender, required this.text, this.createdAt});

  final String sender; // USER | AI
  final String text;

  /// Sunucunun turu arşive yazdığı an (`write_turn`). Kullanıcı mesajı için
  /// bu, GÖNDERİM anı değil turun KAYIT anıdır (cevap geldikten saniyeler
  /// sonra); dakika çözünürlüğündeki saat etiketinde fark görünmez. Alan
  /// yoksa (eski kayıt) `null` kalır ve ekran saat UYDURMAZ.
  final DateTime? createdAt;
}

/// Konular — en yeniden eskiye (kullanıcının istediği sıralama).
final conversationsProvider =
    StreamProvider.autoDispose<List<Conversation>>((ref) {
  final user = ref.watch(authStateProvider).value;
  if (user == null) return Stream.value(const []);

  return FirebaseFirestore.instance
      .collection('users')
      .doc(user.uid)
      .collection('conversations')
      .orderBy('updatedAt', descending: true)
      .limit(20)
      .snapshots()
      .map((s) => [
            for (final d in s.docs)
              Conversation(
                id: d.id,
                title: (d.data()['title'] as String?) ?? '…',
                updatedAt: (d.data()['updatedAt'] as Timestamp?)?.toDate(),
                messageCount:
                    (d.data()['messageCount'] as num?)?.toInt() ?? 0,
                rythoActi: d.data()['openedBy'] == 'rytho',
              ),
          ]);
});

/// Bir konunun mesajları — TEK SEFERLİK okuma, stream DEĞİL.
///
/// Bilinçli: sohbet ekranı mesajları yerelde biriktiriyor ve sunucu aynı
/// turu saniyeler sonra arka planda arşive yazıyor. Canlı dinleseydik her
/// tur ekranda İKİ KEZ belirirdi (yerel + arşivden gelen kopya). Arşiv
/// yalnızca AÇILIŞTA tohum verir; sonrası yerel.
Future<List<ArchivedMessage>> loadConversation(String uid, String id) async {
  final kar = await FirebaseFirestore.instance
      .collection('users')
      .doc(uid)
      .collection('conversations')
      .doc(id)
      .collection('messages')
      .orderBy('createdAt')
      .get();
  return [
    for (final d in kar.docs)
      ArchivedMessage(
        sender: (d.data()['sender'] as String?) ?? 'AI',
        text: (d.data()['text'] as String?) ?? '',
        createdAt: (d.data()['createdAt'] as Timestamp?)?.toDate(),
      ),
  ];
}

/// Silme istekleri SIRAYA girer — paralel değil.
///
/// Kullanıcı listede birkaç konuyu peş peşe kaydırınca istekler aynı anda
/// çıkıyordu; sunucunun dakikalık penceresi bunu ani bir sel gibi görüp
/// "yoğun talep" (429) döndürüyor ve konular silinmemiş kalıyordu. Sıra,
/// aynı saniyeye yığılmayı tek satırda bitiriyor; kullanıcı açısından
/// gecikme farkı yok (silme birkaç yüz milisaniye).
Future<void> _silmeKuyrugu = Future<void>.value();

/// Konuyu sunucu üzerinden siler (istemcinin yazma izni yok).
Future<void> deleteConversation(Dio dio, String id) {
  final sonraki = _silmeKuyrugu.then(
      (_) => dio.delete('/api/v1/chat/conversations/$id'));
  // Kuyruk hatada KIRILMAMALI: bir silme düşse bile sıradaki denenmeli.
  _silmeKuyrugu = sonraki.then((_) {}, onError: (_) {});
  return sonraki;
}
