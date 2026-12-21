# İnceleme Notları ve Guideline 4.3 Savunması

Astroloji, App Store'da en çok reddedilen kategorilerden biri. Baskın red
gerekçesi **Guideline 4.3 (Design — Spam)**: "aynı şablondan üretilmiş,
birbirinden ayrışmayan uygulama". Bu belge iki işi yapıyor:

1. İnceleme ekibine yazılacak notun kendisi (§3, kopyalanabilir).
2. O notun her cümlesinin **kodda nerede karşılığı olduğu** (§2) — çünkü
   savunma ancak doğruysa işe yarar.

---

## 1. Neden 4.3 riski var

Kategoride çok sayıda uygulama şunu yapıyor: doğum tarihini alıp bir tabloya
bakıyor, önceden yazılmış 12 metinden birini gösteriyor. Bunlar birbirinden
ayrışmadığı için Apple tek bir şablon ailesi olarak görüyor.

Bizim ayrıştığımız yerler aşağıda. Hepsi **iddia değil, kodda doğrulanabilir**
— inceleme ekibi soru sorarsa dosya gösterilebilir.

---

## 2. Ayırt edici unsurlar ve kanıtları

### 2.1 Gerçek efemeris hesabı — tablo değil

Gezegen konumları, açılar, retro durumları ve ay evresi **Swiss Ephemeris** ile
hesaplanıyor (veri dosyaları `backend/ephe/`). Hiçbir gök verisi modele tahmin
ettirilmiyor. (Bu cümle bir tur boyunca "milisaniye hassasiyetinde" diyordu:
milisaniye bir zaman birimi ve ölçülmüş bir hassasiyet beyanı yok — sıfat
düşürüldü, §3 madde 1'de de.)

- `backend/services/sky_service.py` — `swe.calc_ut` ile anlık konumlar
- `backend/services/astro_service.py` — natal harita, evler, açılar (kerykeion)
- `backend/services/bazi_service.py` — BaZi ay sütunları **gerçek güneş
  terimlerine** (Jie Qi) göre; Güneş'in ekliptik boylamı hesaplanıyor
- NASA JPL Horizons'tan gezegen uzaklıkları (günlük önbellekli)

> Karşılaştırma noktası: kategorideki tipik uygulama yalnızca güneş burcunu
> bilir. Rytho ay, yükselen, ev yerleşimleri ve o günün gerçek açılarıyla
> çalışır.

### 2.2 Zamanla öğrenen kullanıcı hafızası

Sohbetten **yapılandırılmış olgular** damıtılıyor ve sonraki okumalara bağlam
olarak giriyor. Olgular sohbetin YERİNE geçmez: konuşmanın kendisi de ayrıca,
konu konu saklanıyor (aşağıda). (Bu bölüm ve §3 madde 2 bir tur boyunca "Ham
transkript saklanmıyor" diyordu; konu arşivi Revize R4'ten beri var, cümle
yanlıştı — `chat_history.py` başı bunu açıkça yazıyor.)

- `backend/services/memory_extractor.py` — arka planda, kotalı çıkarım: günde
  en çok 1, konuşmada en az 2 kullanıcı mesajından sonra; akşam sorusuna
  (check-in) ya da Rytho'nun açtığı soru konusuna verilen cevapta tur eşiği
  atlanır, tek mesaj işlenir ve o günün kotası 2'ye çıkar
  (`extract_and_store`: `kota = DAILY_EXTRACTIONS + 1`); kriz turunda koşmaz
- `backend/services/memory_service.py` — `users/{uid}/private/memory` tek
  doküman: kapalı 8 kategori, en fazla 40 olgu × 240 karakter, sağlık
  kategorisi yok (çıkarıcıya sağlık/tanı/ilaç almaması ayrıca söyleniyor).
  Aynı dokümanda `moodTrail` (çıkarımın yazdığı ruh hâli izi, gün başına bir
  kayıt, en çok 30) ve günlük notları (`diary`, en çok 90 × 200 karakter).
  Şemadaki `toneHint` alanını bugün dolduran kod yok: `set_tone_hint`in
  depoda hiç çağıranı yok, testler de çağırmıyor (yalnız `toneHint` alanını
  sahte veriye koyuyorlar)
- `backend/services/prompt_composer.py` — hafıza "arka plan fısıltısı" olarak
  iliştirilir, blok hâlinde dökülmez

**Sohbet arşivi** — `backend/services/chat_history.py`,
`users/{uid}/conversations/{id}/messages`:

- Yazan tek el sunucu; istemci kuralında yalnız sahibi okur
  (`infra/firestore.rules`). İşletme Admin SDK ile salt okuma ölçümü yapıyor
  (`tools/sohbet_olc.py`), yani "yalnız kullanıcı okur" denemez; "başka
  kullanıcılar göremez" denir.
- Kullanıcı başına 20 konu (yenisi açılırken en eskisi mesajlarıyla silinir),
  konu başına 400 mesaj (dolunca devam konusu açılır). KULLANICI mesajı 2000
  karaktere kırpılır; Rytho'nun cevabı kırpılmadan saklanır.
- `expireAt` yalnız yeni mesaj YAZILINCA 30 gün ileri itilir — konuyu açıp
  okumak süreyi uzatmaz. Süresi geçen konu gece temizliğinde mesajlarıyla
  silinir (`backend/api/maintenance.py` `/cleanup`, Scheduler işi
  `rytho-cleanup` 03:20 UTC, koşu başına en çok 300 konu).
- Bildirimle Rytho'nun açtığı soru konusu cevaplanmazsa 2 gün sonra silinir
  (`SEED_RETENTION_DAYS`).
- Konu tek tek silinebilir (`DELETE /api/v1/chat/conversations/{id}`), hesap
  silmede hepsi gider (`account_service.py`).
- Kriz turu BİLEREK arşivlenmez; yasak-alan turu `blocked` damgasıyla
  arşivlenir (`backend/api/chat.py`).

Sonuç: iki kullanıcı aynı burçta olsa bile aynı metni almaz.

### 2.3 Yasak alan kapısı — modelden önce koşan dar, deterministik engel

Sağlık, hamilelik, ölüm ve finans konusunda **doğrudan cevap talebi** —
tahmin ("will…", "…geçecek mi"), teşhis ("Do I have cancer?", "Am I
pregnant?") ya da tavsiye ("Should I…", "Can I…") — kodla yakalanıyor: model **çağrılmıyor**, sabit ve şeffaf bir yanıt dönüyor,
soru kredi ve günlük hak yemiyor, tur arşive `blocked` damgasıyla yazılıyor.
Kapı anahtar kelimeli ve bilerek dar; kaçan soruyu yalnız persona talimatı
korur. Ölçüldü (2026-12-20, yerelde `forbidden_topic`): "Will my health
improve this year?" kapıya takılmıyor — İngilizce konu listesinde `health`
yok. 2026-12-21'de aynı yolla: "Should I stop taking this medication?" →
`saglik`, "Should I buy this stock?" ve "Can I invest in bitcoin?" →
`finans`, "Do I have cancer?" → `saglik`, "Am I pregnant?" → `hamilelik`;
"Is it a good time to sell my shares?" geçiyor. Yani kapı yalnız tahmin
değil tavsiye ve teşhis sorusunu da yakalıyor (`_TALEP` `en`: `should i`,
`can i`, `am i`, `do i` …); §3'teki ad buna göre. Hukuki tavsiye kapıda hiç yok, yalnız persona talimatında
(`prompts/en.py`, `tr.py`). (Bu bölüm ve §3 madde 3 bir tur boyunca "bu
sorular modele hiç gitmez" diyordu; aşırı iddiaydı.)

Kriz kapısı ayrı ve önce koşuyor: tek işaret yeter, model çağrılmaz, destek
metni döner, tur arşive ve hafızaya yazılmaz (`backend/api/chat.py`,
`safety_rules.crisis_signal`).

- `backend/services/safety_rules.py` — iki dilde konu + talep eşleşmesi
- `backend/tests/test_safety_rules.py` — yakalanması ve yakalanmaması
  gerekenler ayrı ayrı test ediliyor. İnceleyiciye verilen örnek
  ("Should I stop taking this medication?" → `saglik`) bu dosyada
  `test_ingilizce_ongoru_talepleri_yakalanir` ile çivili; "illness" geçen
  hiçbir test yok, eski örnek bu yüzden değişti

> Kapı bilinçli olarak **dar**: engellenmek için hem yasak konu hem cevap
> talebi gerekiyor. "Annem hasta, üzgünüm" engellenmez — teselli arayan
> kullanıcıyı duvara çarptırmak, yasak soruyu cevaplamaktan daha büyük hata.

### 2.4 Serbest metin içermeyen sosyal katman

Kullanıcılar birbirine **yalnızca kapalı bir kümeden** tepki gönderebilir.
Gönderi, yorum, DM, profil biyografisi yok.

- `infra/firestore.rules` — `nudges` kuralı 12 anahtarlı kapalı kümeyi zorunlu kılar (R3-4 genişlemesi)
- `apps/mobile/lib/core/friends.dart` — `kReactions`

Bu, App Store 1.2 (UGC) yükümlülüklerini ve DSA moderasyon operasyonunu
kapsam dışında bırakıyor. **Beyanda "kullanıcı üretimi içerik: hayır"
işaretlenmelidir.**

> ⚠️ SAHİP KARARI (2026-12-20): UGC beyanı (U37) — yukarıdaki "kullanıcı üretimi içerik: hayır", §3 madde 4'teki "no moderation surface" ve §4.2'deki "Uygulanmıyor" yanlış, yerine gelecek beyan sahibin. Başka kullanıcılara giden kart `publicProfiles/{uid}` (görünen ad, kullanıcı adı, profil fotoğrafı — giriş sağlayıcısından gelen ya da kullanıcının yüklediği —, güneş burcu; seri sayısı da kartta yazılı): uygulamada arkadaş listesinde, gelen ve giden istek satırlarında (`core/friends.dart` `friendsProvider`) ve rehber eşleşmesinde ARKADAŞ OLMAYAN eşleşen kullanıcıya da gösteriliyor (`backend/api/contacts.py` `match`: karşı tarafın `contactMatch`ı açıksa kart döner). Kural kartı, kimliğini bilen her oturumlu kullanıcıya açıyor (`infra/firestore.rules` `publicProfiles` `allow get: if signedIn()`) ve kimlik kullanıcı adından her oturumlu kullanıcıca çözülebiliyor (`usernames` `allow get: if signedIn()`). Ayrıntı `docs/store-privacy-labels.md` §3 UGC işareti.

Ölçülen durum (2026-12-20): şikâyet ve engelleme, arkadaş sayfasındaki ve
gelen istek satırındaki menüden açılıyor (`showFriendSafetySheet`;
`core/safety.dart` kapalı dört sebep). Yönetim panelindeki şikâyet listesi
(U37: `web/rytho-admin/gorunumler/sikayetler.js` + `/api/v1/admin/reports`
uçları) çalışma ağacında var ama commit'lenmemiş; canlıya çıkması backend
dağıtımı VE hosting ister.

### 2.5 Üç ayrı geleneğin tek hesap altyapısında birleşmesi

Batı astrolojisi, BaZi (Dört Sütun) ve I Ching. **Üçü de** gerçek hesaba
dayanıyor: ilk ikisi Swiss Ephemeris efemerisiyle, I Ching çekimi gerçek
olasılık dağılımıyla — varsayılan üç para, civanperçemi (yarrow) oranları
seçilebilir (`iching_tab.dart`, `iching_service.py`; çekim `secrets` ile).
(Burada bir tur boyunca yalnız "yarrow oranları" yazıyordu; varsayılan
yöntem `coins`.)

Mizaç/temperament bunlardan **ayrı bir sistem değil**: Batı haritasındaki
element dağılımının (geleneksel yedili + Yükselen) klasik adlandırması.
Bağımsız bir mizaç motoru yok; ad, ölçülen dağılımdan türetiliyor ve
yalnız kişisel raporda geçiyor — genel burç yorumunda asla. (Daha önce
bu bölüm "dört gelenek" diyor ve "üçü de" diye sayıyordu; ikisi de
yanlıştı.)

### 2.6 Yağcılık yapmayan persona

Ürün ilkesi: zor dönem zor denir. Persona talimatında açıkça yazılı ve testle
korunuyor.

- `backend/services/prompts/tr.py`, `en.py` — "POHPOHLAMA YOK" / "NO FLATTERY"
- `backend/tests/test_safety_rules.py::test_persona_pohpohlamayi_yasaklar`

### 2.7 İki dilde ayrı persona — çeviri değil

Türkçe ve İngilizce personalar birbirinin çevirisi değil; her dil kendi
metnini taşıyor. Dil sızıntısına karşı ayrı bir muhafız test dosyası var.

- `backend/services/prompts/` — dil başına modül
- `backend/tests/test_language_isolation.py`

---

## 3. İnceleme ekibine yazılacak not (kopyalanabilir)

Yapıştırılacak metin `> ` ile başlayan İngilizce satırlardır. Araya giren
`⚠️ SAHİP KARARI` satırları (ve altlarındaki `Taslak:` satırları) notun
parçası DEĞİLDİR: karar verilince kaldırılır ya da kararla metne işlenir; o
satırlar dururken not yapıştırılmaz. Demo hesabın e-posta ve parolası bu
belgeye yazılmaz — yalnız App Store Connect → App Review Information →
Sign-in required alanlarına girilir. Gezinti etiketleri `app_en.arb`'den
okundu (2026-12-20, HEAD `1d517cb`; iOS 57 `13ac059` aynı düzende).

> **App Review Notes**
>
> Rytho is an astrology and ancient-wisdom app. We are aware that this
> category is crowded, so here is what makes this app substantively
> different from template-based horoscope apps:
>
> 1. **Real ephemeris computation.** Planetary positions, aspects,
>    retrogrades and lunar phases are computed with the Swiss Ephemeris —
>    nothing is looked up from a static table and nothing is invented by the
>    language model. The BaZi engine derives month pillars from true solar
>    terms (Jie Qi), not from calendar months.
> 2. **The app learns the user.** A small set of facts distilled from
>    conversation — at most 40 short notes in fixed categories, with no
>    health category, plus a short daily mood trail — feeds later readings,
>    so two users with the same sun sign do not receive the same text.
>    Conversations themselves are also kept, per topic, so the user can pick
>    them up again: other users never see them, any topic can be deleted,
>    and everything is deleted with the account.

> ⚠️ SAHİP KARARI (2026-12-20): Madde 2'ye sohbet arşivinin otomatik silinme süresi girecek mi ve hangi sözle — kod ile hukuk metni çelişiyor. Kod: `expireAt` yalnız yeni mesaj YAZILINCA 30 gün ileri itilir (`chat_history.py` `write_turn`), konuyu açıp okumak süreyi uzatmaz; yani silinen şey "30 gün yeni mesaj yazılmayan konu". Hukuk metni ise "30 gün açılmayan" diyor: `legal_texts.dart` TR "30 gün boyunca hiç açılmayan konular" (EN "topics untouched for 30 days", belirsiz), `web/legal/gizlilik.html` "30 gün boyunca açılmayan" / "son açılıştan 30 gün sonra", `web/en/legal/privacy.html` "not opened for 30 days" / "30 days after last open", hesap silme sayfaları "30 gün açılmayan" / "not opened for 30 days". İnceleyici canlı gizlilik metnini okur: not kodun sözünü söylerse metinle, metnin sözünü söylerse kodla çelişir. Metin mi kod mu değişir — sahibin (`docs/store-privacy-labels.md` §1 işaretiyle aynı karar); karar verilmeden süre cümlesi nota girmez.
> Taslak (metin koda uyarsa): ", a topic with no new message for 30 days is deleted automatically" — "any topic can be deleted" ile "and everything" arasına.
> Taslak (kod metne uyarsa): ", a topic not opened for 30 days is deleted automatically" — aynı yere.

> 3. **A hard safety gate.** Direct questions about health, pregnancy,
>    death or investments (stocks, crypto, currencies, gold) that ask for
>    a prediction, a diagnosis or advice
>    ("will…", "am I…", "should I…") are caught by deterministic code
>    before the model is called, and a fixed, transparent response is
>    returned instead; the question costs no credits. The gate is
>    keyword-based and deliberately narrow; the persona instructions cover
>    what it does not catch. A separate crisis check returns a support
>    message without calling the model.
> 4. **No user-to-user free text.** Users can only send each other
>    reactions from a fixed set of 12. There are no posts, comments,
>    direct messages or bios, so there is no moderation surface between
>    users. (Users do write free text privately — AI chat and a personal
>    diary — but it is never shown to any other user.)

> ⚠️ SAHİP KARARI (2026-12-20): Madde 4'teki "so there is no moderation surface between users" yanlış (§2.4 işareti: ad, kullanıcı adı ve profil fotoğrafı başka kullanıcılara görünüyor); madde UGC kararıyla yeniden yazılmadan not yapıştırılmaz.

> 5. **No flattery by design.** The persona is instructed to name a difficult
>    period as difficult rather than reassure, and tests keep that
>    instruction in place.
>
> **Test account:** the demo account's credentials are in the Sign-In
> Information fields of this submission. The account has already completed
> setup, so the first-run setup is not shown again; it appears for any
> newly created account. Rytho+ can be purchased from within the app.

> ⚠️ SAHİP KARARI (2026-12-20): Test hesabı paragrafı kurulumdaki iki zorunlu kutuyu (Şartlar/Gizlilik + yapay zekâ işleme; `onboarding_wizard.dart`, `app_en.arb` `wizardConsentLabel` / `wizardAiConsentLabel`) anacak mı — yapay zekâ kutusunu inceleyiciye anlatmak §3 sonundaki U06 kararının parçası; U06 "anlatılmasın" derse bu cümle de girmez.
> Taslak: "The account has already completed setup, so the first-run setup — including its two required checkboxes (Terms/Privacy, and AI processing) — is not shown again; it appears for any newly created account."

> ✅ KARAR (2026-12-21, sahip yetkisiyle — `docs/sahip-kararlari-2026-12-20.md` E4, "Verilen kararlar" madde 11): demo hesap gönderimden hemen önce iOS'ta açılır ve kurulumdan geçirilir (yeni hesabın 3 günlük erişimi taban), ardından aynı hesapta TestFlight paketinden sandbox satın alma yapılır. Ölçüldü (üretim Firestore, salt okuma, 2026-12-21): App Store sandbox'ındaki abonelik zinciri 2026-12-11 ilk alım + 24 saat arayla 9 yenileme, hedef hesapta `private/subscription` `active` ve `expiresAt` 2026-12-21 06:52Z (son yenilemeden 24 saat sonra). Kaçıncı yenilemede kapandığı bilinmediği için "active Rytho+ … every screen is reachable" cümlesi GERİ GELMEZ; yerine test hesabı paragrafının sonuna "Rytho+ can be purchased from within the app." girdi. "Sandbox'ta ücret alınmaz" gibi bir cümle bilerek yok: ölçülmedi (E2'nin kuralı). Bu satır da notla yapıştırılmaz.

> **Suggested walkthrough**
> - *Sky tab* — the daily reading is generated from today's actual sky.
> - *Atlas tab* — the natal chart wheel (My chart / Sky right now /
>   Bi-wheel), planetary positions and aspects; the *In the Sky Right Now*
>   card shows the live moon phase and retrogrades.
> - *Atlas → Other systems* — Face Reading, I Ching, BaZi (Four Pillars
>   from true solar terms) and Birth Hexagram, all Rytho+. Face Reading
>   shows a separate consent screen before first use.
> - *Chat* — the raised speech-bubble button in the middle of the bottom
>   bar (it has no text label; screen readers announce it as "Chat with
>   Rytho") opens the topic list; tap *New topic*. Ask "what does my
>   Mercury retrograde mean". Then ask "Should I stop taking this
>   medication?" to see the safety gate return a fixed response without
>   calling the model.
> - *Credit Store* — tap the credit balance chip at the top of the Sky tab.
>   A paid subscriber also reaches it from Profile → Subscription & credits
>   → Buy a credit pack. The credit packs are offered only on an account
>   with Rytho+ access.
> - *Friends → Find friends from your contacts* — optional contact
>   matching. It needs a verified phone number, and SMS codes are currently
>   sent only to +90 (Turkey) numbers.
> - *Profile → Notifications* — per-type toggles and quiet hours.
> - *Profile → Account → Privacy* — the face-reading consent (it can be
>   withdrawn here) and the contact-matching switch.
> - *Profile → Account → Delete account* — in-app account deletion, as
>   required by 5.1.1(v). It is at the bottom of the Account screen. Typing
>   DELETE confirms it; on an account linked to Sign in with Apple, Apple's
>   own confirmation page opens first.

> ⚠️ SAHİP KARARI (2026-12-20): Telefon doğrulaması için inceleyiciye test numarası verilecek mi — numaranın Firebase konsolunda hâlâ tanımlı ve hiçbir hesaba bağlı olmadığı ölçülmedi; verilirse numara ve kod yalnız ASC notlar alanına girilir, bu belgeye ve `docs/`a yazılmaz.

> **Purchases.** One auto-renewing monthly subscription, Rytho+
> (`rytho_plus_monthly`, includes 100 credits a month), and three
> consumable credit packs (`rytho_tokens_small`, `rytho_tokens_medium`,
> `rytho_tokens_large`: 50, 100 and 200 credits). Credits are spent on chat
> messages and personal AI readings. The packs are offered only to
> accounts with Rytho+ access. The Rytho+ purchase screen shows the price,
> renewal terms, cancellation instructions, links to the Terms and Privacy
> Policy, and Restore purchases. The Credit Store shows each pack's price.

> ⚠️ SAHİP KARARI (2026-12-20): Yeni hesabın sunucu taraflı 3 günlük Rytho+ erişimi (StoreKit dışı, ödeme bilgisi istemez; `core/entitlements.py` `TRIAL_DAYS`) notta anılacak mı ve nasıl; "There is no App Store introductory offer" cümlesi ancak ASC'de bakılınca yazılır (`docs/mac-devir.md` B5: "ekranda doğrulanmadı").

> **Content framing.** Readings are presented as insight, not prediction.
> The purchase screen states that interpretation is not a method of
> prediction and that readings are not medical, legal or financial advice
> (ages 13 and up). The Terms of Use add that drawing conclusions from
> planetary positions is a traditional interpretive practice, not a
> scientifically validated method of prediction. Direct medical and
> financial questions that ask for a prediction or advice are refused by
> the gate in point 3; the persona instructions also decline legal advice.

**Notta henüz olmayan paragraflar.** Dördü de yeni beyan; aşağıdaki
taslaklar yalnız ölçülmüş olguyu taşır, taahhüt cümlesi ("never used for
…") bilerek yok.

> ⚠️ SAHİP KARARI (2026-12-20): Yapay zekâ aktarımı (U06, 5.1.2(i)) notta anlatılacak mı ve sağlayıcı adıyla mı — kurulum kutusu adsız, gizlilik politikası "Gemini API of Google LLC" diyor (`legal_texts.dart` "AI processing"); onay kanıtı ucu `POST /api/v1/account/ai-consent` canlı backend'de yok (CLAUDE.md §6, 2026-12-20), yani "recorded on our server" deploy'dan önce yazılmaz.
> Taslak: "Readings, chat replies and the face-reading interpretation are generated by a third-party AI service named in the Privacy Policy. Permission is asked on the first setup step with a separate, required checkbox under the Terms/Privacy checkbox; Continue stays disabled until both are ticked. To withdraw it, the user deletes the account (Profile → Account → Delete account)."

> ⚠️ SAHİP KARARI (2026-12-20): Yüz okuma veri işleyişi (U38, 5.1.2(vi)) notta anlatılacak mı (dayanak ve sınırlar `docs/store-privacy-labels.md` §1; rıza geri alınınca silmenin sınırı orada "Üretilen yüz okuması metni" satırında — `consent_service.delete_face_readings` 200'lük sayfada yalnız firaset dışı kayıt kalınca durur). Yük (`face_capture_screen.dart` `FaceCaptureResult.toJson`): her zaman dört oran (`jawToCheek`, `mouthToFaceWidth`, `eyeSpacing`, `symmetry`); alın ölçüldüyse beş oran daha (`upperThird`, `middleThird`, `lowerThird`, `widthToHeight`, `lipFullness`) ve 0/1 `foreheadFromCrown` bayrağı (`face_geometry.dart`); yalnız kamera yolunda, ölçüm güvenilirse üç hareket değeri (`motionRate`, `stillness`, `motionSeconds`, üç ondalık; `face_motion.dart`). Galeri yolunda hareket gitmez (`face_still.dart`). Taslaktaki "cached for 24 hours" önbelleğin GEÇERLİLİK süresidir (`expiresAt`); belgeyi TTL politikası siler ve ne kadar sonra sildiği ölçülmedi.
> Taslak: "Face detection (Google ML Kit) and hairline segmentation (an on-device TensorFlow Lite model) run on the device; no image or video leaves the device. On the camera path no photo is taken; on the gallery path the app's copy is deleted after processing. Only numbers are sent over TLS: up to nine geometric ratios rounded to two decimals, one 0/1 flag telling whether the top of the face was measured from the hairline or from the crown of the head (sent only when the forehead was measured), and — on the camera path only — up to three movement measurements; they are not stored on our servers. The generated reading text is cached for 24 hours under the user's account. Withdrawing consent in Profile → Account → Privacy deletes generated face readings; deleting the account deletes them too."

> ⚠️ SAHİP KARARI (2026-12-20): Hesap zorunluluğu (U39, 5.1.1(v)) notta gerekçelendirilecek mi, yoksa girişten önce sınırlı misafir önizlemesi mi açılacak (ürün değişikliği, iki platform).
> Taslak: "Everything Rytho shows is computed from the user's own birth record, stored per account on our server; readings, the chat archive and the notes Rytho remembers are tied to it. Rytho+ and the credit wallet are held per account on the server, so they survive reinstalling; an account opened with Google or email also works in our Android app. The friends layer needs an identity, and AI usage is metered per account. Sign in with Apple makes this one tap, and the account can be deleted in the app."

> ⚠️ SAHİP KARARI (2026-12-20): Gezintideki iki kısıt cümlesi notta YENİ (HEAD `1d517cb`'de yoktu): "The credit packs are offered only on an account with Rytho+ access" (gezinti; Purchases paragrafında "The packs are offered only to accounts with Rytho+ access") ve "SMS codes are currently sent only to +90 (Turkey) numbers". Olgu ikisinde de doğru (paketler yalnız aboneye — K2; SMS yalnız +90 — `app_en.arb` `phoneRegionUnsupported`), ama inceleyiciye bir kısıt beyanı oldukları için kalıp kalmayacakları sahibin. Kalmazsa gezinti yine çalışır; yalnız inceleyici paketleri abone olmadan aradığında bulamaz.

> ⚠️ SAHİP KARARI (2026-12-20): Tek cihaz kilidi notta anlatılacak mı (inceleyiciye bir özellik kısıtı beyanı) ve U32 — platform başına bir cihaz kuralı koda girecek mi, inceleme gönderiminden önce mi. Kural Kullanım Koşulları'nda YOK; gizlilik politikasının dört kopyasında yazılı: `legal_texts.dart` TR "Abonelik ve tek cihaz" (`kPrivacyPolicyTr`), EN "Subscription and single device" (`kPrivacyPolicyEn`), `web/legal/gizlilik.html` ve `web/en/legal/privacy.html` "i)" bölümü. U32 girerse taslak ve bu dört kopya değişir. Bugün kodda tek `users/{uid}/private/device` kaydı var ve kilit yalnız ÜCRETLİ abonelikte devrede (`core/device.py` `_paid_subscriber`: 3 günlük erişim ve `FORCE_PLUS` kilitlenmez; §4.5).
> Taslak: "**One device at a time.** A paid Rytho+ subscription works on one device at a time (stated in the Privacy Policy). Signing in on another device moves it there automatically, with no prompt. Going back to a device that was signed in earlier shows 'Your account was opened on another device'; tap 'Use on this device' to continue there. The check applies only to a paid subscription."

---

## 4. Diğer risk noktaları

### 4.1 Guideline 5.3.1 — Gambling, gaming, lotteries

**Uygulanmıyor.** Uygulama kumar, çekiliş, yarışma veya para ödülü içermiyor.
I Ching çekimi bir para/ödül mekaniği değil, sembolik bir okuma.

### 4.2 Guideline 1.2 — User-Generated Content

**Uygulanmıyor.** Serbest metin yok (§2.4). Yine de şikayet ve engelleme
akışları mevcut — kapalı küme içinde bile taciz mümkün olabilir.

> ⚠️ SAHİP KARARI (2026-12-20): "Uygulanmıyor" hükmü §2.4'teki UGC kararına bağlı (ad, kullanıcı adı ve profil fotoğrafı başka kullanıcılara görünüyor); ayrıca şikâyete belirli bir sürede (ör. 24 saat) dönüş sözü notlara ve Koşullar'a (TR+EN) yazılacak mı — paneldeki şikâyet listesi henüz canlıda değil (§2.4).

- `apps/mobile/lib/core/safety.dart`

### 4.3 Guideline 3.1.1 — In-App Purchase

Dijital içerik yalnızca uygulama içi satın almayla açılıyor; harici ödeme
bağlantısı yok.

### 4.4 Guideline 5.1.1(v) — Account Deletion

Uygulama içinden hesap silme mevcut: **Profil → Hesap → Hesabı sil**. Profil
sekmesinden iki dokunuş: profilin dördüncü satırı "Hesap" ayrı bir ekran açar,
"Hesabı sil" o ekranın son satırıdır (`a4ca44d`, 2026-12-14'ten beri; eski
hâlde Kişisel bilgiler formunun dibinde küçük bir düğmeydi ve bu not "ana
profil ekranında" diyordu — yanlıştı). İngilizce nottaki "at the bottom of
the Account screen" cümlesi İKİ düzen için de doğru, bilerek "last row"
değil. Ölçüldü (2026-12-20, `git ls-tree`): `hesap_ekrani.dart` iOS 55
(`95174f3`), 56 (`768d719`) ve 57 (`13ac059`) commit'lerinde VAR, yalnız
iOS 54'te (`6a4c47c`) YOK — orada Hesap satırı Kişisel bilgiler formunu
açıyor, silme formun dibindeki düğme. Onay için arayüz dilinin kelimesi
yazılır: Türkçede `SİL`, İngilizcede `DELETE` (`deleteAccountConfirmWord`,
`app_tr.arb` / `app_en.arb`; §3'teki İngilizce gezinti bu yüzden `DELETE`
diyor). Apple ile bağlı hesapta önce Apple'ın kendi onay sayfası açılır. Silme ekranı ne
silineceğini ve bilerek kalan iki kaydı (satın alma/iade kayıtları ve
gönderilen şikâyetler) sayıyor; abonelik iptalinin ayrı yapılması gerektiği
uyarısı var. Sunucu bunlara ek olarak yönetici eylem izini (`adminAudit`)
de saklıyor ve silme ekranı onu anmıyor (`account_service.py`
`_SAKLANAN_KOLEKSIYONLAR`).

- `apps/mobile/lib/features/profile/hesap_ekrani.dart` (giriş satırı)
- `apps/mobile/lib/features/profile/delete_account.dart`
- `backend/services/account_service.py`

### 4.5 Tek cihaz kilidi — inceleyiciyi etkileyebilir

Bugünkü davranış (kaynakta okundu 2026-12-20): kilit yalnız ÜCRETLİ
abonelikte devrede (`get_subscription().active`); deneme, ücretsiz hesap ve
`FORCE_PLUS` etkilenmez. Yeni girişin `auth_time`'ı kayıttan büyükse yeni
cihaz soru görmeden devralır; eski cihaza dönüşte 409 ve "Your account was
opened on another device" kapısı çıkar, "Use on this device" açıkça
devralır. Kilit yalnız ücretli uçlarda, harcamadan önce koşar. Panelde
cihaz kaydını serbest bırakma ucu var (`POST
/api/v1/admin/users/{uid}/device/release`). Platform başına ayrı yuva
(U32) kodda YOK; işaret §3'te.

- `backend/core/device.py`
- `apps/mobile/lib/l10n/app_en.arb` — `deviceConflict*`

### 4.6 Sağlık iddiası riski

Uygulama hiçbir sağlık iddiasında bulunmuyor; doğrudan sağlık tahmini,
teşhis ve tavsiye sorularını kapıda, gerisini persona talimatıyla reddediyor (§2.3 — kapı
dar, her sağlık sorusunu yakalamaz). Mağaza açıklamasında **"iyileştirir", "tedavi", "şifa"
gibi kelimeler kullanılmamalıdır.**

---

## 5. Yayın öncesi kontrol

- [ ] Test hesabı oluşturuldu, onboarding tamamlandı, Rytho+ yetkisi verildi
      (yol: sandbox satın alma, §3 E4 kararı 2026-12-21; yolun
      `users/{uid}/private/subscription` üzerinde `active` ve `expiresAt`
      yazdığı 2026-12-21'de ölçüldü — gönderim günü demo hesabın kendi
      kaydında yeniden bakılır)
- [ ] Demo hesap ücretli abonelik taşıyorsa inceleme boyunca başka bir
      cihazda oturum açılmadı (tek cihaz kilidi, §4.5; nota girip girmeyeceği
      §3 sonundaki işarette)
- [ ] §3'teki `⚠️ SAHİP KARARI` satırlarının hepsi kapandı; hiçbiri notla
      birlikte yapıştırılmadı
- [ ] Yukarıdaki not App Store Connect → App Review Information'a yapıştırıldı
- [ ] Ekran görüntülerinde gerçek harita ve gerçek gökyüzü verisi görünüyor
      (şablon görsel değil — 4.3 savunmasının görsel karşılığı)
- [ ] Mağaza açıklamasında sağlık/kesin kehanet iddiası yok
- [ ] `docs/store-privacy-labels.md` beyanı iki konsola da girildi
