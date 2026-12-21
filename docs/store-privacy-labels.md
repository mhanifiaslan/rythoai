# Gizlilik Etiketleri — App Privacy ve Data Safety

Bu tablo **koddan çıkarıldı**, tahminle doldurulmadı. Her satırın yanında
verinin nerede toplandığı yazıyor; beyanı değiştirmeden önce o dosyaya bakın.

> Yanlış beyan, eksik beyandan daha büyük bir sorundur: mağaza beyanı ile
> uygulamanın davranışı ayrışırsa bu, uygulamanın kaldırılma sebebidir.
> Kod değişirse **bu dosya da değişmeli**.

**Toplanan hiçbir veri reklam veya izleme (tracking) amacıyla kullanılmıyor.**
Üçüncü taraf reklam SDK'sı yok, veri satışı yok, veri komisyonculuğu yok.

---

## 1. Toplanan veriler

| Veri | Nerede | Amaç | Kullanıcıya bağlı | Zorunlu |
|---|---|---|---|---|
| E-posta adresi | Firebase Auth (Apple ile Giriş — yalnız iOS —, Google ile veya e-posta) | Hesap kimliği | Evet | Evet |
| Ad / görünen ad | `users/{uid}.displayName` | Hesap, arkadaş listesinde görünürlük | Evet | Evet |
| Profil fotoğrafı (URL) | `users/{uid}.photoUrl` — Google hesabından YA DA kullanıcının yüklediği görsel (Storage `avatars/{uid}/avatar.png`, `avatar_editor.dart`); kopyası `publicProfiles/{uid}`de: kural kartı, kimliğini bilen her oturumlu kullanıcıya açar (`allow get: if signedIn()`; kimlik kullanıcı adından çözülebilir). Uygulamada arkadaşlara, gelen/giden istek satırlarına ve rehber eşleşmesinde arkadaş olmayan eşleşen kullanıcıya gösterilir (`api/contacts.py` `match`) | Arayüz, arkadaş kartı | Evet | Hayır |
| **Doğum tarihi, saati ve şehri** | `users/{uid}` — onboarding | Natal harita, BaZi ve günlük okuma hesabı | Evet | Evet |
| Cinsiyet | `users/{uid}.gender` | BaZi şans sütunu yönü (yöntem gereği) | Evet | Evet |
| Kullanıcı adı | `usernames/{username}` | Arkadaş ekleme | Evet | Hayır |
| Arkadaşlıklar | `users/{uid}/friends` | Arkadaş katmanı | Evet | Hayır |
| Hazır tepkiler | `users/{uid}/nudges` | Arkadaş etkileşimi (kapalı küme, serbest metin yok) | Evet | Hayır |
| Günlük seri | `users/{uid}.streakCount`, `lastSeenDaily` | Alışkanlık takibi | Evet | Hayır |
| **Sohbet mesajları (konu arşivi)** | `users/{uid}/conversations/{id}/messages` — yalnız sunucu yazar, istemci kuralında yalnız sahibi okur (işletme Admin SDK ile salt okuma ölçümü yapıyor: `tools/sohbet_olc.py`). 20 konu (yenisi açılırken en eskisi silinir), konu başına 400 mesaj (dolunca devam konusu); KULLANICI mesajı 2000 karaktere kırpılır, Rytho'nun cevabı kırpılmaz. 30 gün YENİ MESAJ yazılmayan konu gece temizliğinde silinir (`rytho-cleanup` 03:20 UTC, koşu başına en çok 300 konu; konuyu açıp okumak süreyi uzatmaz); cevaplanmayan Rytho soru konusu 2 gün. Konu tek tek silinebilir. Kriz turu arşivlenmez; yasak-alan turu `blocked` damgasıyla arşivlenir. Yanıt üretimi için Gemini'ye gider (`chat_history.py`, `api/chat.py`) | Konuşmayı sürdürme + yanıt üretimi | Evet | Hayır |
| **Kullanıcı hafızası (damıtılmış olgular)** | `users/{uid}/private/memory` — kapalı 8 kategori, en çok 40 olgu × 240 karakter, sağlık kategorisi yok; çıkarım günde en çok 1 — akşam sorusuna (check-in) ya da Rytho'nun açtığı soru konusuna verilen cevapta tur eşiği atlanır ve o günün kotası 2'ye çıkar (`memory_extractor.py` `extract_and_store`, `kota = DAILY_EXTRACTIONS + 1`), kriz turunda yok. Aynı dokümanda `moodTrail` (ruh hâli izi, gün başına bir kayıt, en çok 30; son 5'i prompta girer) ve `toneHint` alanı (en çok 200 karakter; bugün dolduran kod yok — `set_tone_hint`in depoda çağıranı yok) (`memory_service.py`, `memory_extractor.py`) | Kişiselleştirme | Evet | Hayır |
| Abonelik durumu | `users/{uid}/private/subscription` — RevenueCat webhook'u | Yetkilendirme | Evet | Hayır |
| Token cüzdanı | `users/{uid}/private/wallet` — yalnızca sunucu yazar | Kullanım hakkı muhasebesi | Evet | Hayır |
| **Telefon numarası (isteğe bağlı)** | Firebase Auth (numara); `phoneHashes/{sha256}` + `users/{uid}/private/phone` (yalnızca özet) | Numara-hesap eşleşmesi; açılırsa rehber eşleşmesi | Evet | Hayır |
| **Rehber (isteğe bağlı, varsayılan KAPALI)** | SAKLANMAZ — numaralar cihazda SHA-256'lanır, ağa yalnız özetler gider (`/api/v1/contacts/match`, istek başına en çok 2000), özet listesi eşleştirme sonrası atılır. Kişi ADLARI cihazda okunur (listede Rytho'daki kişiyi tanıtmak için) ama ağa gönderilmez; eklenti rehberi `withProperties: true` ile çektiği için diğer alanlar da cihaz belleğine gelir, kod yalnız ad + numarayı kullanır (`contact_match.dart`) | Karşılıklı arkadaş önerisi | Hayır (geçici işleme) | Hayır |
| **Eklenen kişilerin doğum verisi (isteğe bağlı)** | `users/{uid}/people/{id}` — yalnızca sunucu yazar, yalnızca sahibi okur | Kullanıcının yakınlarının haritası ve ilişki ölçümü | Evet (ekleyene bağlı) | Hayır |
| **Eklenen kişilerin ADI** | **Kişi kaydında SAKLANMAZ** — etiket yalnızca cihazda (`SharedPreferences`); sunucuda yalnız ilişki türü (`partner`/`child`/…) durur. İSTİSNA: kullanıcı adı sohbet mesajına kendisi yazarsa (ya da `@` ile seçerse) ad mesajın parçası olarak konu arşivine girer | Arayüzde tanıma | Sohbette yazılırsa evet | Hayır |
| Cihaz tanımlayıcısı (rastgele, donanım DEĞİL) | `users/{uid}/private/device` | Tek cihaz kilidi (yalnız ÜCRETLİ abonelikte devrede; deneme ve ücretsiz hesap kilitlenmez — `core/device.py` `_paid_subscriber`) | Evet | Hayır |
| Bildirim kimliği (FCM token) | `users/{uid}.fcmToken` | Bildirim gönderimi | Evet | Hayır |
| Saat dilimi (IANA adı) | `users/{uid}.timezone` | Bildirimin yerel sabaha denk gelmesi | Evet | Hayır |
| Arayüz dili | `users/{uid}.language` | Bildirim dilinin seçimi | Evet | Hayır |
| **Yüz oranları ve hareket ölçümü (türetilmiş sayılar)** | SAKLANMAZ — istek gövdesinde gelir (`POST /api/v1/face/reading`), yalnız o okumanın promptuna ve kaynak arama sorgusuna girer; önbellek anahtarında yalnız oranların SHA-256 özetinin 16 hanesi durur. (Burada bir tur boyunca `users/{uid}/private/firasa` yazıyordu; o yola yazan kod yok.) | Firaset okuması | Evet (istek anında) | Hayır |
| Üretilen yüz okuması metni | `aiCache` — 24 sa geçerli (`expiresAt`), `ownerUid` ile kullanıcıya bağlı (`report_service.py` firasa önbelleği). Belgeyi süre dolunca `aiCache.expiresAt` TTL politikası siler (kurulu olduğu `docs/konsol-gorevleri.md` §5'te yazılı; bu turda ölçülmedi, silmenin süre dolduktan ne kadar sonra yapıldığı da ölçülmedi). Hesap silinince hepsi silinir (`account_service._delete_owned_cache`). Rıza geri alınınca silinir (`consent_service.delete_face_readings`) — sınırla: silme `ownerUid` sorgusunu 200'lük sayfalarla yürütür ve bir sayfada yalnız firaset DIŞI kayıt kalınca durur; kullanıcının firaset dışı kişiye özel önbellek kaydı en az 200 ise, sorgu sırasında onlardan sonra gelen firaset kayıtları kalabilir ve ancak TTL ya da hesap silmeyle gider (`consent_service.py` `delete_face_readings`; olasılığı ölçülmedi) | Aynı gün yeniden üretmemek | Evet | Hayır |
| Yüz okuma rızası | `users/{uid}.faceConsent` — yalnızca sunucu yazar | İspat kaydı (GDPR Md.7/1) | Evet | Hayır |
| Çökme kayıtları | Firebase Crashlytics | Kararlılık | Hayır (anonim) | Hayır |
| Kullanım olayları | Firebase Analytics | Ürün ölçümü | Evet | Hayır |
| **Günlük notları (serbest metin, isteğe bağlı)** | `users/{uid}/private/memory.diary` — kullanıcı "Günlüğüm"e yazar; yalnız kendi sohbet/okuma bağlamına girer, tek tek silinebilir | Yorumların yaşantıya bağlanması | Evet | Hayır |
| **AI kullanım telemetrisi (KENDİ sunucumuz — Analytics DEĞİL)** | `usageEvents` — uid + özellik adı + token sayıları + tahmini maliyet + gecikme; her LLM çağrısında (AP-turu) | Maliyet/kalite gözlemi, işletme paneli | Evet | Hayır |
| Jeton hareket defteri | `users/{uid}/private/wallet/ledger` — kredi/harcama/iade kayıtları (AP-turu debit dahil) | Bakiye izlenebilirliği, destek | Evet | Hayır |
| Platform adı (`iOS`/`android`) ve uygulama derleme numarası | `users/{uid}.platform` + `appBuild` — kimlikli istekte sürüm aynası sunucu yazar (`core/app_gate.py` `remember_build`, U29; depoda — canlı backend bu commit'ten eski, CLAUDE.md §6). Cihaz kaydı da kendi platformunu `private/device`de tutar | İstatistik kırılımı, zorunlu güncelleme eşiği | Evet | Hayır |

> Sunucu-operasyon koleksiyonları `notifyRuns` (bildirim koşu sayıları)
> ve `adminAudit` (yönetici eylem izi) kullanıcı İÇERİĞİ taşımaz; audit
> kayıtları hedef uid + eylem parametresi tutar (destek/denetim amacı).
> Hesap silmede bilerek KALANLAR (`account_service.py`
> `_SAKLANAN_KOLEKSIYONLAR`, 2026-12-21'den beri beş): `revenueEvents`
> (satın alma/iade olayları, uid'li), `adminAudit`, şikâyetler (`reports`,
> kullanıcının gönderdiği VE onun hakkında yapılan), inceleme notları
> (`reportReviews`) ve ortaklık ödülü kaydı (`partnerQualifications`).
> Uygulamadaki silme ekranı (`deleteAccountKeeps`) artık beşini de anıyor
> (A4c, sahip onayı 2026-12-21 — `docs/sahip-kararlari-2026-12-20.md` madde
> 12); bekçi `test_gizlilik_kopyalari.py`
> `test_silmede_kalan_kayit_her_yuzeyde_adiyla_yazili`. Kimlik doğrulama
> istek günlükleri (e-posta, varsa telefon) silmeden sonra da 30 gün
> Google Cloud'da kalır (B5).

> ⚠️ SAHİP KARARI (2026-12-20): Hukuk metni sohbet arşivini kodla çelişen iki sözle anlatıyor. (1) Süre: kodda `expireAt` yalnız yeni mesaj YAZILINCA 30 gün ileri itilir (`chat_history.py` `write_turn`; konuyu açmak/okumak uzatmaz), metin ise açılışa bağlıyor — `legal_texts.dart` TR "30 gün boyunca hiç açılmayan konular", EN "topics untouched for 30 days" (belirsiz); `web/legal/gizlilik.html` "30 gün boyunca açılmayan" ve "son açılıştan 30 gün sonra"; `web/en/legal/privacy.html` "not opened for 30 days" ve "30 days after last open"; hesap silme sayfaları `web/legal/hesap-silme.html` "30 gün açılmayan", `web/en/legal/delete-account.html` "not opened for 30 days" (sözler HEAD `1d517cb`'den okundu; o web dosyaları çalışma ağacında başka bir işte değişiyor). (2) Görünürlük: "yalnızca sana görünür" / "visible only to you" (`legal_texts.dart` TR+EN); işletme Admin SDK ile okuyabiliyor (`tools/sohbet_olc.py`). Metin mi kod mu değişecek, sahibin; `docs/store-review-notes.md` §3 madde 2'nin altındaki işaret ve iki taslağı aynı karara bağlı.

### Toplanmayanlar — açıkça

- **Konum.** Hiçbir konum izni istenmiyor. Saat dilimi cihazın bildirdiği
  IANA adıdır (`Europe/Istanbul`), koordinat değildir.
- **Rehber içeriği (ad/soyad, e-posta, notlar).** Rehber eşleşmesi (isteğe
  bağlı, varsayılan KAPALI) yalnızca telefon NUMARALARINI cihazda özetler ve
  ağa yalnız özetleri gönderir; özet listesi eşleştirme sonrası atılır
  (yukarıdaki tabloya bakın). Kişi ADLARI cihazda okunur — liste Rytho'daki
  kişiyi tanıtabilsin diye — ama hiçbir ad ya da başka rehber alanı ağa
  gitmez (`contact_match.dart`; uygulama içi gizlilik metni de böyle
  söylüyor). (Burada bir tur boyunca "ad/soyad dahil başka hiçbir alan
  okunmaz" yazıyordu; yanlıştı.) Ayar kapalıyken rehbere hiç erişilmez.
- **Yüz görüntüsü / fotoğraf.** Yüz okuma canlı kamerayla ya da galeriden
  seçilen fotoğrafla çalışır; iki yolda da görüntü cihazdan çıkmaz, buluta
  yüklenmez. Kamera yolunda fotoğraf hiç çekilmez, kare bellekte işlenip
  atılır; galeri yolunda uygulamaya verilen kopya bellekte işlenir ve işlem
  bitince silinir. Hem landmark tespiti (ML Kit) hem saç çizgisi ölçümü
  (MediaPipe Selfie Multiclass, cihaz üstü TFLite) yerelde çalışır.
  **Görüntü toplanmadığı için "Photos" ya da "Sensitive Info → biometric"
  beyan edilmez.**

  Sunucuya giden şey iki ondalığa yuvarlanmış ORANLARDIR (ör. `0.34`;
  `face_geometry.dart`), üst ölçümün saç çizgisinden mi kafatası tepesinden
  mi alındığını söyleyen bir 0/1 bayrağı (yalnız alın ölçülebildiyse) ve —
  yalnız kamera yolunda, ölçüm güvenilirse — üç ondalığa
  yuvarlanmış üç baş hareketi değeri (hareket hızı, durgunluk, örnek süresi;
  `face_motion.dart`, `face_capture_screen.dart`). Galeri yolunda hareket
  gönderilmez. Bunlar sunucuda saklanmaz (tabloya bakın). Bu sayılar kişiyi
  tanımaya yaramaz — GDPR Md.9 anlamında "benzersiz
  tanımlamaya izin veren" işleme değildir. Yine de ürün bunu **ayrı ve açık
  rıza** ile çalıştırır; temkinli taraf budur.

  Yüz tanıma, kimlik doğrulama veya kişi eşleştirme YAPILMAZ.
- **Ödeme bilgisi.** Satın alma mağaza tarafından yürütülür; kart bilgisi
  uygulamaya hiç ulaşmaz.
- **Takvim, mikrofon.** Hiç erişilmez. Kamera YALNIZCA yüz okuma sırasında
  ve yalnızca canlı önizleme için kullanılır; kayıt yapılmaz. Galeriye
  erişim yalnızca kullanıcı yüz okuma için fotoğraf SEÇTİĞİNDE, sistem
  seçicisi üzerinden olur; galeri taranmaz.

> Bu listede bir tur boyunca "**Ham sohbet transkripti saklanmaz**" maddesi
> duruyordu; yanlıştı ve aynı belgenin tablosuyla çelişiyordu — konuşmalar
> konu konu saklanıyor. Arşiv ve hafıza artık §1 tablosundaki iki satırda
> (sohbet mesajları, kullanıcı hafızası) sınırlarıyla birlikte yazılı.

---

## 2. Apple — App Privacy (App Store Connect)

Her madde için "Bu veriyi topluyor musunuz?" → aşağıdaki gibi işaretleyin.
**"Used for Tracking" hiçbir maddede işaretlenmez.**

### Data Linked to You

| App Privacy kategorisi | İşaretlenecek türler | Amaç |
|---|---|---|
| Contact Info | Email Address, Name | App Functionality |
| Sensitive Info | *(bkz. not)* | App Functionality |
| User Content | Other User Content — sohbet mesajları ve damıtılmış olgular | App Functionality, Personalization |
| Identifiers | User ID | App Functionality |
| Usage Data | Product Interaction | Analytics |
| Purchases | Purchase History — abonelik durumu ve kredi paketi satın almaları (`private/subscription`, cüzdan defteri, `revenueEvents`) | App Functionality |
| Other Data | Doğum tarihi/saati/yeri, saat dilimi, dil | App Functionality, Personalization |

> ⚠️ SAHİP KARARI (2026-12-20): Apple tablosu §1 ve Play tablosunda toplanan üç veriyi saymıyor — yüklenen profil fotoğrafı (`avatar_editor.dart` → Storage), isteğe bağlı telefon numarası (Firebase Auth) ve tek cihaz kilidinin rastgele cihaz kimliği (`private/device`); App Privacy'ye eklenip eklenmeyeceği (yeni beyan) sahibin.

> **Sensitive Info notu:** Apple bu kategoriyi ırk, cinsel yönelim, gebelik,
> din, siyasi görüş, biyometrik ve sağlık verisi için tanımlıyor. Uygulama
> bunların hiçbirini toplamıyor. **Cinsiyet** alanı BaZi hesabında yön
> belirlemek için isteniyor; Apple'ın "Sensitive Info" tanımına girmiyor ancak
> beyanda "Other Data" altında açıklanması dürüst olan yoldur.
>
> **Doğum tarihi ayrı bir hassasiyet taşır** (kimlik doğrulama sorularında
> kullanılır). Bu yüzden Firestore'da `users/{uid}` dokümanı yalnızca
> sahibine okunabilir ve arkadaşlar bu dokümanı hiç göremez
> (`infra/firestore.rules`).

### Data Not Linked to You

| Kategori | Tür |
|---|---|
| Diagnostics | Crash Data, Performance Data (Crashlytics) |

---

## 3. Google Play — Data Safety

| Bölüm | Cevap |
|---|---|
| Veri toplanıyor mu? | Evet |
| Veri paylaşılıyor mu (üçüncü taraflara)? | Evet — yalnızca işleyiciler; aşağıya bakın |
| Aktarımda şifreleniyor mu? | Evet (HTTPS/TLS) |
| Kullanıcı silme talep edebilir mi? | **Evet — uygulama içinden** (Profil → Hesap → Hesabı sil; `hesap_ekrani.dart`, 2026-12-14'ten beri — eski yol "Profil → Hesabı sil" bayattı) |

### Toplanan veri türleri

| Play kategorisi | Tür | Toplanıyor | Paylaşılıyor | Zorunlu | Amaç |
|---|---|---|---|---|---|
| Personal info | Name | Evet | Hayır | Evet | Uygulama işlevi |
| Personal info | Email address | Evet | Hayır | Evet | Uygulama işlevi, hesap yönetimi |
| Personal info | User IDs | Evet | Hayır | Evet | Uygulama işlevi |
| Personal info | Other info (doğum verisi, cinsiyet, saat dilimi) | Evet | Hayır | Evet | Uygulama işlevi, kişiselleştirme |
| Messages | Other in-app messages | Evet | **Evet** (Google — Gemini) | Hayır | Uygulama işlevi |
| App activity | App interactions | Evet | Hayır | Hayır | Analitik |
| App info & performance | Crash logs, Diagnostics | Evet | Hayır | Hayır | Analitik |
| Financial info | Purchase history | Evet | Hayır | Hayır | Uygulama işlevi |
| Personal info | Other info (yüz oranları ve kamera yolunda hareket ölçümü — türetilmiş sayılar; sunucuda saklanmaz, yalnız üretilen metin önbellekte — 24 sa GEÇERLİLİK, saklama süresi değil; bkz. §1 "Üretilen yüz okuması metni" satırı) | Evet | Hayır | Hayır | Uygulama işlevi |
| Messages | Other in-app messages (günlük notları — kullanıcı yazar, yalnız kendi bağlamında) | Evet | **Evet** (Google — Gemini, sohbet bağlamı olarak) | Hayır | Uygulama işlevi |
| App activity | Other user-generated content? HAYIR — kullanıcılar-arası içerik yok (tepkiler kapalı küme) | — | — | — | — |
| Device or other IDs | Device or other IDs (tek cihaz kilidi için üretilen rastgele kimlik + Analytics'in uygulama kurulumu kimliği) | Evet | Hayır | Hayır | Analitik, tek cihaz kilidi |
| Personal info | Phone number | Evet | Hayır | Hayır | Hesap doğrulama; isteğe bağlı rehber eşleşmesi (sunucuda ham numara DEĞİL, SHA-256 özeti) |
| **Photos and videos** | **Photos** | **Evet** | Hayır | Hayır | **Profil fotoğrafı: kullanıcı galeriden seçerse Cloud Storage'a YÜKLENİR** (yüz okumadan farklı — orada görüntü hiç yüklenmez) |
| Messages | Other in-app messages (uygulama içi geri bildirim — kullanıcının yazdığı serbest metin + ekran adı/sürüm/platform) | Evet | Hayır | Hayır | Uygulama işlevi, destek |
| App activity | App interactions (yapay zeka kullanım kaydı: özellik, model, kelime birimi, süre — SORU/CEVAP METNİ YOK) | Evet | Hayır | Hayır | Analitik, maliyet takibi |
| App activity | App interactions (telefon doğrulama denemeleri: aşama, ülke kodu, maskeli numara) | Evet | Hayır | Hayır | Uygulama işlevi, teşhis |

> ⚠️ SAHİP KARARI (2026-12-20): Yukarıdaki "Other user-generated content? HAYIR" satırı ve §5'teki "KULLANICILAR ARASI içerik paylaşımı: hayır" UGC kararına (U37) bağlı. Başka kullanıcıların gördüğü kart (`publicProfiles/{uid}`: görünen ad, kullanıcı adı, profil fotoğrafı, güneş burcu; seri sayısı da kartta — arayüz onu yalnız `streakVisible` açıkken gösteriyor ama `syncPublicProfile` `streakCount`ı her zaman yazıyor, `core/friends.dart`) uygulamada arkadaş listesinde, gelen ve giden istek satırlarında (`core/friends.dart` `friendsProvider`) ve rehber eşleşmesinde ARKADAŞ OLMAYAN eşleşen kullanıcıya da gösteriliyor (`backend/api/contacts.py` `match`: karşı tarafın `contactMatch`ı açıksa kart döner; `contacts_screen.dart`). Kural kartı, kimliğini bilen her oturumlu kullanıcıya açıyor (`infra/firestore.rules` `publicProfiles` `allow get: if signedIn()`) ve kimlik kullanıcı adından her oturumlu kullanıcıca çözülebiliyor (`usernames` `allow get: if signedIn()`). `docs/store-review-notes.md` §2.4 ile birlikte karar verilir.

> ⚠️ SAHİP KARARI (2026-12-20): Yüz oranları ve hareket ölçümü okuma metni üretilsin diye Gemini'ye gidiyor (`report_service.py` firasa promptu; §4 tablosu), ama yukarıdaki "Personal info → Other info (yüz oranları …)" satırı "Paylaşılıyor: Hayır" diyor; "Messages" satırları aynı işleyici için "Evet" işaretli — satırların hangi ölçüyle hizalanacağı (yeni beyan) sahibin.

> **Reklam Kimliği (AD_ID) beyanı: HAYIR (2026-09-18).** Play Console'un
> "Reklam Kimliği" formu kapalı testi durdurmuştu: paket
> `com.google.android.gms.permission.AD_ID` iznini taşıyordu ve form
> "ya Evet de ya da izni kaldır" diyordu. İzin `firebase_analytics` →
> `play-services-measurement-api` üzerinden ÖRTÜK geliyordu; uygulamada
> tek satır reklam yok. **İzin manifest'ten kaldırıldı** (üçü birden:
> `AD_ID`, `ACCESS_ADSERVICES_AD_ID`, `ACCESS_ADSERVICES_ATTRIBUTION`),
> formda **Hayır** işaretlenir ve mağaza listesinde "reklam kimliği
> kullanıyor" yazmaz. `infra/build-aab.ps1` izin kapısı bunların geri
> gelmesini engelliyor — geri gelirse beyan yalan olur.

> **Yüz okuma neden "Photos and videos" altında DEĞİL — ama profil
> fotoğrafı ALTINDA:** Play bu kategoriyi uygulamanın fotoğraf/video
> *topladığı* durumlar için istiyor.
>
> *Yüz okuma:* kamerayı yalnızca canlı önizleme için kullanıyor; kare
> çekilmiyor, saklanmıyor, gönderilmiyor. Toplanan şey görüntüden
> TÜRETİLMİŞ sayılar, o yüzden "Personal info → Other info" doğru kategori.
>
> *Profil fotoğrafı AYRI BİR AKIŞTIR ve toplanır.* Kapalı test denetiminde
> (2026-09-14) bulundu: `avatar_editor.dart` galeriden seçilen fotoğrafı
> kırpıp `FirebaseStorage` `avatars/{uid}/avatar.png` yoluna YÜKLÜYOR ve
> URL'yi `users/{uid}.photoUrl` + `publicProfiles`'a yazıyor. Bu, Play'in
> "Photos and videos → Photos" tanımına birebir uyuyor. Formu doldururken
> bu satır İŞARETLENMELİ — "yüz okuma fotoğraf toplamıyor" cümlesi bu
> akışı kapsamaz.
>
> Aynı sebeple Apple tarafında "Sensitive Info → biometric data" da
> işaretlenmiyor: gönderilen sayılar kişiyi tanımaya yaramıyor.
>
> **Değişirse:** görüntü herhangi bir sebeple sunucuya gitmeye başlarsa bu
> beyanın ikisi de yanlış olur ve düzeltilmesi ŞART. Bunu kod tarafında
> `apps/mobile/test/legal_texts_test.dart` bekçiliyor: politika "diske
> yazılmaz" derken kodda fotoğraf çağrısı olmadığını doğruluyor.

> **"Messages" satırındaki paylaşım kutusu neden işaretli:** Sohbet mesajı
> yanıt üretmek için Google'ın Gemini API'sine gönderiliyor. Bu bir işleyici
> ilişkisi; yine de Play, uygulama dışına giden veriyi "paylaşım" sayıyor.
> İşaretlememek eksik beyan olurdu.

### Güvenlik uygulamaları

- [x] Veri aktarımda şifreleniyor
- [x] Kullanıcı verisinin silinmesini talep edebiliyor (uygulama içinden)
- [ ] Bağımsız güvenlik denetiminden geçildi — **hayır**, işaretlemeyin

---

## 4. Alt işleyiciler (her iki konsolda da beyan edilir)

| Sağlayıcı | Hizmet | İşlenen veri |
|---|---|---|
| Google LLC | Firebase Auth, Cloud Firestore, Cloud Run, Cloud Storage, FCM, Crashlytics, Analytics | Hesap, profil, doğum verisi, hafıza, bildirim kimliği |
| Google LLC | Gemini API | Sohbet mesajı, türetilmiş harita konumları, hafıza bağlamı (olgular, ruh hâli izi, son 6 günlük notu — `memory_service.py`), yüz okumada oranlar ve hareket ölçümü (`report_service.py`), I Ching sorusu (`report_service.iching_question_verdict`) |
| RevenueCat, Inc. | Abonelik yönetimi | Kullanıcı kimliği, abonelik durumu |

Veri **AB ve Türkiye dışına aktarılıyor** (Google Cloud `us-central1`).
Gizlilik politikasında yazılı.

---

## 5. Yaş derecelendirmesi

| Mağaza | Hedef | Gerekçe |
|---|---|---|
| App Store | **12+** | "Infrequent/Mild Horror or Fear Themes" **hayır**; astroloji/fal içeriği için 12+ güvenli taraf. Şiddet, cinsellik, kumar, alkol içeriği yok. |
| Google Play | **Teen / 13+** | Kullanım şartlarındaki 13 yaş sınırıyla tutarlı. Kullanıcılar arası **serbest metin yok** (kapalı tepki kümesi) — bu, sosyal özellik beyanını basitleştirir. |

Her iki formda da:

- KULLANICILAR ARASI içerik paylaşımı: **hayır** — diğer kullanıcılara
  serbest metin gösterilmez (tepkiler 12'lik kapalı küme —
  `core/friends.dart kReactions`). Kullanıcının KENDİNE yazdığı serbest
  metin VARDIR (sohbet + günlük) ve §1'de beyanlıdır; "hiç serbest metin
  yok" cümlesi kurulMAZ.
- Kullanıcılar arası etkileşim: **evet, sınırlı** — yalnızca sabit tepki kümesi (12)
- Konum paylaşımı: **hayır**
- Dijital satın alma: **evet** (aylık abonelik + üç kredi paketi; paketler
  yalnız Rytho+ erişimi olan hesaba satılıyor)

### Çocuk verisi duruşu (P-turu)

Kullanıcı "çocuğum" türünde bir kişi ekleyebiliyor. Bu, uygulamayı
**çocuklara yönelik yapmaz** ve Families programına sokmaz:

- Çocuk için hesap açılmaz, oturum yoktur, bildirim gönderilmez, hiçbir
  şekilde uygulamanın kullanıcısı olmaz.
- Veriyi giren ve gören taraf yalnızca ebeveyn/veli olan yetişkin
  kullanıcıdır; kayıt onun hesabının altında ve yalnız ona açıktır.
- Uygulamanın hedef kitlesi 13+/12+ olarak kalır; mağaza formundaki
  "hedef yaş grubu" beyanı DEĞİŞMEZ.
- Toplanan alan yalnızca doğum tarihi/saati/şehri ve yakınlık türüdür;
  **ad sunucuya hiç gitmez** (etiket cihazda kalır).

---

## 6. Değiştirmeden önce

Bu dosya kodun aynası. Aşağıdakilerden biri değişirse beyanı güncelleyin:

- `infra/firestore.rules` — `users/{uid}` alan listesi
- `backend/services/memory_service.py` — `CATEGORIES` + diary + `moodTrail`
- `backend/services/chat_history.py` — konu arşivi sınırları ve süresi
- `backend/services/report_service.py` + `core/cache.py` — yüz okuma
  önbelleği (süre, `ownerUid`)
- `apps/mobile/lib/core/notifications.dart` — profile yazılan alanlar
- `backend/main.py` — kayıtlı router listesi
- `backend/services/usage_service.py` — AI telemetri alanları (uid'li!)
- `backend/api/account.py` — diary uçları
- `backend/api/admin.py` + `services/admin_service.py` — adminAudit ve
  panelin gördüğü kullanıcı alanları
- `backend/core/wallet.py` — ledger türleri
- `apps/mobile/lib/features/face/` — yüz okuma; görüntünün cihazdan
  çıkmadığının kaynağı. `face_capture_screen.dart` fotoğraf ÇEKMİYOR;
  `face_segmentation.dart` modeli cihazda çalıştırıyor
- `apps/mobile/lib/features/profile/legal_texts.dart` — gizlilik politikası

**Yayın öncesi bir hukukçuya baktırın.** Buradaki tablo mühendislik
envanteridir, hukuki görüş değildir.
