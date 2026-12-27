# Rytho Mağaza Yayın Rehberi

Bu doküman; Android imzalama, Play Console iç test, App Check, mağaza
politika notları, monetizasyon ve bildirim altyapısını içerir. **Buradaki adımların çoğu
konsol/hesap işlemi gerektirir ve uygulama sahibi tarafından yapılmalıdır.**

## 1. Android imzalama anahtarı

Yükleme anahtarını üret (bir kez; dosyayı ASLA repoya koyma, yedeğini al):

```powershell
keytool -genkey -v -keystore c:\keys\rytho-upload.jks -storetype JKS `
  -keyalg RSA -keysize 2048 -validity 10000 -alias rytho-upload
```

`apps/mobile/android/key.properties` oluştur (bu dosya .gitignore'da olmalı):

```properties
storePassword=<parola>
keyPassword=<parola>
keyAlias=rytho-upload
storeFile=c:/keys/rytho-upload.jks
```

`app/build.gradle.kts` release bloğu imzalamaya BAĞLI (2026-08-07'den
beri kurulu; `key.properties` yoksa build-aab.ps1 artık THROW eder —
KT4 kapısı). Referans yapılandırma:

```kotlin
signingConfigs {
    create("release") {
        val props = java.util.Properties()
        file("../key.properties").inputStream().use { props.load(it) }
        keyAlias = props.getProperty("keyAlias")
        keyPassword = props.getProperty("keyPassword")
        storeFile = file(props.getProperty("storeFile"))
        storePassword = props.getProperty("storePassword")
    }
}
buildTypes {
    release {
        signingConfig = signingConfigs.getByName("release")
    }
}
```

App Bundle üretimi: **`infra/build-aab.ps1`** — düz `flutter build appbundle --release` KULLANILMAZ. 2026-08-16'da 1.5.0+17 öyle üretildi ve satın almalar sessizce öldü: RevenueCat anahtarı `--dart-define-from-file` ile giriyor, düz komut onu geçirmiyor. Betik ayrıca imzayı, yetki kimliğini, kullanılmayan izinleri ve kameranın zorunlu olmadığını paketten doğruluyor

## 2. Play Console iç test adımları

1. https://play.google.com/console → geliştirici hesabı aç (25 USD, tek sefer).
2. "Uygulama oluştur" → ad: Rytho, dil: Türkçe, tür: Uygulama, ücretsiz
   (uygulama içi satın alma var).
3. **Uygulama içeriği** bölümü:
   - Gizlilik politikası URL'si. Metin uygulama içinde
     (`apps/mobile/lib/features/profile/legal_texts.dart`) ama mağaza bir URL
     ister — bir web adresinde yayınlanmalı (Firebase Hosting yeterli).
   - **Veri güvenliği formu:** `docs/store-privacy-labels.md` §3'teki tabloyu
     birebir gir. Konum yok, biyometrik veri yok. DİKKAT: rehber erişimi
     "yok" DEĞİL — isteğe bağlı rehber eşleşmesi VAR (yalnız numara
     özetleri, saklanmaz; labels §1'e bak). Veri silme URL'si:
     `https://rytho.app/legal/hesap-silme.html`.
   - İçerik derecelendirmesi anketi: Teen/13+ hedefleniyor
     (`docs/store-privacy-labels.md` §5).
4. **Test → İç test** → yeni sürüm → `.aab` yükle → test kullanıcısı
   e-postalarını ekle → yayınla.
5. Play App Signing'i kabul et (Google imzalama anahtarını yönetir; senin
   ürettiğin anahtar "upload key" olur).

## 2b. Kapalı test (closed testing) — KT-turu kontrol listesi

İç testten farkı: daha geniş testçi havuzu, "Uygulama içeriği" bölümünün
TAMAMI zorunlu, ve üretim davranışının birebir provası. Sıra:

1. **ÖNCE Firebase imzaları** (yapılmadan mağaza paketinde Google girişi
   ve SMS ÖLÜR): Play Console → Setup → App integrity → **App signing key
   certificate**'ın SHA-1 VE SHA-256'sını kopyala → Firebase Console →
   Project settings → Android app → ikisini de ekle →
   **google-services.json'u yeniden indir** ve
   `apps/mobile/android/app/`'e koy → AAB'yi bundan SONRA üret.
2. **Ürünler**: yukarıdaki "Kalan konsol işleri" 1-4 (abonelik
   DENEMESİZ + 3 paket + RevenueCat bağlama + webhook).
3. **License testing**: Play Console → Settings → License testing →
   testçi e-postaları. Bu hesaplar test kartıyla öder (gerçek tahsilat
   yok) ve abonelik yenilemesi dakikalara hızlanır (aylık ≈ 5 dk) —
   yenileme/iade senaryoları böyle koşulur.
4. **Uygulama içeriği** (hepsi zorunlu): Veri güvenliği formu
   (labels §3 + veri silme URL'si `…/legal/hesap-silme.html` +
   **AD_ID beyanı**: **HAYIR** — izin 2026-09-18'de manifest'ten
   kaldırıldı; uygulamada reklam yok, "evet" demek mağaza listesine
   "reklam kimliği kullanıyor" yazdırırdı), İçerik derecelendirme
   anketi, Hedef kitle 13+, "Reklam içermiyor" beyanı, Gizlilik
   politikası URL'si.
5. **Mağaza kaydı varlıkları**: 512×512 ikon, 1024×500 feature graphic,
   en az 2 telefon ekran görüntüsü, kısa/uzun açıklama.
6. **Test → Kapalı test** → kanal oluştur → AAB yükle → testçi listesi
   ya da Google Grubu ekle → sürüm notu (şablon aşağıda) → yayınla →
   katılım bağlantısını testçilere gönder.
7. Yayın sonrası ilk gün: Panel → Sistem'de webhook/bildirim sağlığı;
   `revenueEvents`'e ilk gerçek kayıt düştüğünde test-raporu B2 kapanır.

Sürüm notu şablonu (kanal başına kopyala/uyarla). Geri bildirim yolu
profilin dört satıra indiği turdan (2026-12-13) sonraki derlemeler için;
daha eski bir paketin (ör. App Store Connect'teki iOS 1.20.0 (54),
`6a4c47c`) notunda "Profil → Geri bildirim" yazılır — satır orada
profilin üst düzeyinde:

```
Rytho kapalı test {SÜRÜM}
• Yeni: {1-3 madde, kullanıcı diliyle}
• Düzeltme: {varsa}
Bilinen sınırlar: deneme 3 gün, kart istemez.
Sorun görürsen uygulama içinden yaz: Profil → Hesap → Geri bildirim gönder.
Panelden okuyup yanıtlıyoruz; yanıt telefonuna bildirim olarak gelir.
```

## 3. Firebase App Check (Play Integrity)

**Kod tarafı BİTTİ (1.15.8+43, 2026-09-15).** `firebase_app_check`
eklendi; `main.dart` açılışta Play Integrity ile etkinleştiriyor
(hata ayıklamada debug sağlayıcı, istisna yutuluyor — App Check
kurulamazsa uygulama yine açılır).

**Neden aciliyet kazandı:** Firebase Auth ucu internete açık ve API
anahtarı gizli değil; üstelik Android anahtarını paket + SHA-1 ile
kısıtlamak burada zayıf kalır, çünkü SHA-1 parmak izimiz App Links için
`/.well-known/assetlinks.json` ile ZATEN yayında. Bir bot çiftliği bunu
kullanıp uygulamayı hiç kurmadan 39 hesap açtı (hiçbirinin Firestore
profili yoktu: sunucumuza tek istek bile gelmemiş, doğrudan Google'ın
kimlik ucuna vurulmuştu). Hesaplar silindi.

Konsol tarafı — SIRA ÖNEMLİ:

1. Firebase Console → rhytoai → **App Check** → Apps → Android
   uygulaması (`ai.rytho`) → sağlayıcı **Play Integrity** → Save.
2. ⚠️ **Zorlamayı hemen AÇMA.** Önce 1.15.8+43 (ya da üstü) testçilerin
   telefonuna inmeli. App Check → APIs ekranında her servis için
   "verified / unverified" istek sayısı görünür; unverified sıfıra
   yaklaşınca aç. Erken açarsan eski paketi olan testçiler giremez.
3. Hazır olunca **Enforce**: `Firebase Authentication` ve
   `Cloud Firestore`.
4. API anahtarlarını da kısıtla (ayrı ve tamamlayıcı iş): Google Cloud
   Console → Credentials → *Android key* → paket `ai.rytho` + **iki
   SHA-1 birden** (debug ve Play App Signing); *Browser key* → HTTP
   referrers `rytho.app/*`, `rhytoai.web.app/*`,
   `rhytoai.firebaseapp.com/*`. Play SHA-1'ini unutursan mağazadan inen
   paket giriş yapamaz.
5. Backend doğrulaması istenirse `firebase_admin.app_check.verify_token`
   ile bir middleware eklenebilir (ayrı iş, henüz yapılmadı).

## 4. Mağaza politika notları

Ayrıntılı savunma ve inceleme notu: **`docs/store-review-notes.md`**.
Burada yalnızca konsol tarafını ilgilendiren özet var.

### Apple App Store

| Kural | Durum |
|---|---|
| **4.3 — Spam / duplicate** | En yüksek risk. Ayırt edici unsurlar ve kanıtları `store-review-notes.md` §2'de; inceleme notu §3'te kopyalanabilir hâlde. |
| **5.1.1(v) — Hesap silme** | Karşılanıyor: **Profil → Hesap → Hesabı sil** (`profile_screen.dart:290` → `account_screen.dart:313` `showDeleteAccountSheet`); yazılı onaylı, Apple yetkisi iptali silmeden önce deneniyor (U15), backend ucu canlı (kimliksiz `DELETE /api/v1/account/me` → 401). *(Düzeltildi 2026-10-23: burada "Profil → Hesabı sil" yazıyordu; ara adım "Hesap" eksikti.)* |
| **1.2 — UGC** | Kullanıcılar arası **serbest metin yok**, yalnızca 12 maddelik kapalı tepki kümesi (`core/friends.dart kReactions`); kullanıcının KENDİNE yazdığı sohbet/günlük metni başka kullanıcıya gösterilmez. **Ama görünen ad ve profil fotoğrafı başka kullanıcılara görünüyor** — UGC sayılabilir (U37). Engelle + Şikâyet et uygulamada var (`core/safety.dart`), fakat engellemenin sunucu kapılarının canlıda olmadığı çıkarım (canlı backend `/ai-consent` yolunu taşımıyor, yani U17 öncesi kod), canlı Firestore kuralları ölçülemedi (U17 ek); ikisi birlikte deploy edilir (`docs/mac-devir.md` §4 "Deploy bağımlılıkları" 1). Şikâyetler panelde görünmüyor (U37). Yaş anketinde Messaging and Chat = Hayır (sahip kararı 2026-12-27: kullanıcılar birbirine yazamaz; eski öneri "Evet"ti), hedef 13+ (U37). *(Düzeltildi 2026-10-23: burada "Uygulanmıyor" yazıyordu; U37 bunu çürüttü. Düzeltildi 2026-10-24: "engelleme kuralları ve sunucu kapıları canlıda değil" kesin dille yazılmıştı; biri çıkarım, öteki ölçülemedi.)* |
| **5.3.1 — Kumar/piyango** | Uygulanmıyor. I Ching para atma animasyonu bir kehanet ritüelidir; ödül, bahis veya şans oyunu mekaniği yok. Açıklamada netleştir. |
| **3.1.1 — Uygulama içi satın alma** | Aylık abonelik (`rytho_plus_monthly`) **+ üç tüketilebilir kredi paketi** (`rytho_tokens_small/medium/large`); fiyatların hepsi mağazadan, harici ödeme bağlantısı yok, satın alınan kredi yanmaz (`backend/core/wallet.py`). *(Düzeltildi 2026-10-23: burada "Tek aylık abonelik" yazıyordu; paketler 5. bölümde zaten vardı.)* |
| **3.1.2 — Otomatik yenilenen abonelik** | Paywall'da geri yükleme, yenileme/iptal metni, Koşullar + Gizlilik bağlantıları var (U02 ek). Açık karar: **EULA** — Apple'ın standart EULA'sı + açıklamada Koşullar bağlantısı mı, Koşullar özel EULA mı (`docs/mac-devir.md` §4 C5). Koşullar'da bugün "EULA" ya da Apple standart EULA bağlantısı yok (ölçüldü 2026-10-23). |
| **5.1.2(i) — Üçüncü taraf yapay zeka** | Onay kurulumun ilk adımında ayrı, zorunlu ikinci kutuyla (U06). Sahip kararı (CLAUDE.md §7): kutu sağlayıcı adını bilerek taşımaz, sağlayıcı gizlilik politikasında adıyla; 53'ten gelen hesaplara bir şey sorulmaz. Kalan risk: Apple sağlayıcıyı adıyla anan ekran bekleyebilir. **Sahip kararı 2026-10-24: risk kabul edildi** — kutu adsız kalır; Apple itiraz ederse o gün yeniden konuşulur. İnceleme yanı: kurulumu bitmiş demo hesapla inceleyici kutuyu hiç görmez — demo hesap kurulumdan geçirilerek açılır (U06 ek, U18 ek). *(Düzeltildi 2026-10-24: burada "Kalan risk ve karar" yazıyordu; karar verilmişti.)* |
| **2.1 — Uygulama bütünlüğü** | İnceleme süresince yapay zeka ayakta olmalı: Gemini ön ödemeli bakiye sıfırlanırsa her çağrı 402 alır (CLAUDE.md "CANLI KESİNTİ 2") — AI Studio → Billing → Auto-reload (`docs/mac-devir.md` §4 C12; açık olduğu ölçülemedi). |

- iOS derlemesi macOS gerektirir; TestFlight için Apple Developer Program
  (99 USD/yıl). Mağaza paketi düz `flutter build ipa` ile değil
  `infra/build-ipa.sh` ile çıkar (CLAUDE.md §4, U05). *(Eklendi 2026-10-24.)*
- **Sahibin sıralı Apple adımları** (cihazda Debug → iç TestFlight → App
  Store incelemesi; tam konsol yollarıyla): `docs/mac-devir.md` §4. Uyum
  kaydı (U01…U56): `docs/ios-uyum-denetimi.md`. *(Eklendi 2026-10-23.)*
- Üyelik ücretli ve etkin (sahip teyidi 2026-10-22); takım `292WJ9TP74`,
  türü **Individual** (Xcode'dan ölçüldü 2026-10-23) — mağazada satıcı
  olarak kişi adı görünür (Apple politikasından çıkarım, ölçülmedi).
- **Apple fiyatı Play mantığıyla girilmez.** Play Console'a fiyat KDV
  HARİÇ giriliyor ve Play %20 ekliyor (`docs/konsol-gorevleri.md`
  "KDV (B3)", CLAUDE.md §6); Apple
  fiyat noktaları ise alıcıya görünen, vergi dahil tutardır ve %15 oranı
  App Store Small Business Program başvurusu ister — ikisi de Apple
  belgesine dayanır, ölçülmedi. Fiyat ve Aile Paylaşımı kararları
  `docs/mac-devir.md` §4 "Sahibin kararları"nda. *(Eklendi 2026-10-23.)*
- Mağaza açıklamasında **sağlık iddiası ("iyileştirir", "şifa") ve kesin
  kehanet dili kullanılmamalı.**

### Mağaza metinleri — iki mağaza, tek metin (2026-12-21)

Sahip kararı (2026-12-21): Play ve App Store AYNI görselleri ve AYNI
metni kullanır; dil sıcak, samimi, konuşur gibi, akademik değil. Bu
bölüm iki eski kopyanın yerine geçti (Play: Eylül KT/KL turu; App Store:
2026-12-20). İkisi de sahibin deyişiyle "AI kokuyordu": "hazır şablonla
değil" karşıtlığı, uzun çizgiyle eklenen ara söz, "DÜRÜSTLÜK / Ölçülmeyen
söylenmez" başlığı. Sonuncusu lifestyle kararıyla da çelişiyordu
(CLAUDE.md §6: dayanağı GÖSTER, disiplini ÖVME). Yeni metin görsellerin
başlık cümlelerini kullanır, böylece galeri ile açıklama aynı sesle
konuşur.

Açıklamada mağaza adı geçmez ("mağaza hesabın"): aynı metin iki mağazaya
girer. Ödeme paragrafı Apple 3.1.2'nin standart bildirimidir, Play'de de
doğrudur. Kullanım Şartları bağlantısı açıklamada çünkü EULA kararı (C5)
açık: (a) seçilirse bu satır yeter, (b) seçilirse App Store'da EULA alanı
ayrıca doldurulur.

**Kısa açıklama** (Play, sınır 80; bu 67). Öne çıkan grafiğin alt
satırıyla harfi harfine aynı (`infra/magaza-gorselleri.py` `ONE_CIKAN`);
biri değişirse ikisi birlikte değişir, grafik de yeniden basılır:

```
Doğum haritanı bilen, gökyüzünü her gün izleyen kişisel astroloğun.
```

**Uzun açıklama** (Play "Tam açıklama" + App Store "Açıklama", sınır
4000; bu 2648):

```
Rytho, doğum haritanı bilen ve gökyüzünü her gün senin için izleyen kişisel astroloğun. Haritan, gezegenlerin doğduğun andaki gerçek konumlarından hesaplanır. Rytho her gün bugünün gökyüzüne bakar ve sana özel birkaç cümle yazar.

HER GÜN SANA ÖZEL
• Bugün senin için ne var? İç dünya, ilişkiler, iş gibi konularda kısa ve sade kartlar.
• Merak edersen nedenini de gör: her kartın hangi gezegene, hangi açıya dayandığını tek dokunuşla açabilirsin.
• Günlük burç yorumları, hikâye görünümü ve arkadaşlarınla paylaşabileceğin kartlar.

DOĞUM HARİTAN
• Çark, yerleşimler ve açılar Swiss Ephemeris ile hesaplanır.
• Her açı önce sade bir cümleyle anlatılır, derecesi hemen altında durur.
• Ateş, toprak, hava ve su haritanda nasıl dağılmış, bir bakışta görürsün.
• Şu an gökyüzünde neler olduğunu da izleyebilirsin: ay evresi, retrolar, günün açıları.
• Doğum saatini bilmiyorsan yükselen burcun ve evlerin hesaplanmaz. Bunu sana açıkça söyleriz.

RYTHO'YA SOR
Aklındakini sor. Rytho doğum haritanı ve daha önce konuştuklarınızı bildiği için sana göre cevap verir.

ZAMAN VE ÇİN'İN İKİ GELENEĞİ (Rytho+)
• Yıl haritası (güneş dönüşü) ve iç mevsim (ilerlemiş Ay ve yaşam yayı).
• BaZi ve I Ching, doğum haritanın hemen yanında. Doğum heksagramın da burada.
• Yüz okuma: fotoğrafın sunucuya gönderilmez, yalnız cihazında ölçülen oranlar kullanılır.

ARKADAŞLARIN VE YAKINLARIN
Arkadaşlarınla seri tut, hazır tepkilerle selamlaş. Serbest mesajlaşma yok. Eşini, çocuğunu, yakınlarını ekle; aranızdaki bağın nerede kolay aktığını, nerede emek istediğini gör. Kimseye puan verilmez.

ÜCRETSİZ
Günlük burç yorumları, günün içgörüleri, canlı gökyüzü, doğum haritanın çarkı, yerleşimleri ve açıları, arkadaş listesi, seri ve hazır tepkiler, günde 5 sohbet mesajı ve bir kişi ekleme hakkı. Hesap açman yeterli.

RYTHO+ (aylık abonelik)
Kişiye özel günlük okuma, tam natal rapor, yıl haritası, iç mevsim, BaZi, I Ching, doğum heksagramı, yüz okuma, arkadaşınla günlük ikili okuma, 10 kişilik çevre ve ayda 100 kredi. Derin okumalar kredi kullanır; satın aldığın ek krediler yanmaz.
Yeni hesaplar Rytho+'ı ilk 3 gün kart bilgisi vermeden dener. Deneme bitince otomatik ücretlendirme olmaz.
Ödeme, satın almayı onayladığında mağaza hesabından alınır. Abonelik, dönem bitmeden en az 24 saat önce kapatılmazsa kendiliğinden yenilenir. Aboneliğini mağaza hesap ayarlarından yönetebilir ve iptal edebilirsin.

Rytho'nun yorumları eğlence ve kendini tanımak içindir; tıbbi, hukuki, finansal ya da psikolojik tavsiye yerine geçmez. Uygulamada reklam yok.

Kullanım Şartları: https://rytho.app/legal/kullanim.html
Gizlilik Politikası: https://rytho.app/legal/gizlilik.html
```

Doğrulananlar (2026-12-21, kod okundu): ücretsiz sohbet günde 5
(`entitlements.py` `FREE_CHAT_PER_DAY`), deneme 3 gün (`TRIAL_DAYS`),
ayda 100 kredi (`MONTHLY_TOKEN_ALLOWANCE`, `test_belge_tarifesi`), Plus
kapıları `require_plus` ile (`api/reports.py`, `api/face_reading.py`); günün içgörüleri `api/astrology.py`'de ve kapısız,
yani ücretsiz. Ücretsiz/Plus ayrımı `docs/ozellikler.md` §8, yüz
görüntüsü §10. Yazılmayanlar ve nedeni: "bedel harcamadan önce görünür"
(`test_honesty` `TestJetonIddialari`), "NASA" ve "bilimsel" (§12b),
"fal" (U19, 4.3(b)), "tarot" (uygulamada yok). Sağlık iddiası
("iyileştirir/tedavi/şifa") ve kesin kehanet dili yok.

### Mağaza metinleri — İngilizce

Play'in İngilizce (en-US) girişi için; App Store listesi yalnız Türkiye
ve Türkçe (2026-11-09). Türkçenin kelime kelime çevirisi DEĞİL, aynı
disiplinle yazılmış hâli: aynı iddialar, aynı sınırlar.

> **Play'in "Yapay zeka ile çevirileri içe aktarın" düğmesini KULLANMA.**
> Makine çevirisi deneme cümlesini ve ücretsiz/Plus listesini kolayca
> kaydırır; beyan ile kodun ayrışması kaldırılma sebebidir.

**App name:** `Rytho AI` (dillerde aynı — marka tutarlılığı)

**Short description** (Play sınırı 80; bu 73):

```
A personal astrologer who knows your chart and follows the sky every day.
```

**Full description** (bu 2856):

```
Rytho is a personal astrologer who knows your birth chart and follows the sky for you every day. Your chart is calculated from where the planets really were the moment you were born. Each day, Rytho looks at today's sky and writes a few lines just for you.

EVERY DAY, JUST FOR YOU
• What's in the sky for you today? Short, simple cards about your inner world, relationships, work and more.
• Curious why? Tap any card to see which planet and which aspect it's based on.
• Daily horoscopes, a story view and cards you can share with friends.

YOUR BIRTH CHART
• The wheel, placements and aspects are calculated with Swiss Ephemeris.
• Each aspect starts with a plain sentence, with the exact degree right below.
• See at a glance how fire, earth, air and water are spread across your chart.
• Follow what's happening in the sky right now: moon phase, retrogrades, today's aspects.
• Don't know your birth time? Then your rising sign and houses aren't calculated, and Rytho tells you so.

ASK RYTHO
Ask what's on your mind. Rytho knows your birth chart and what you've talked about before, so its answers are about you.

TIME, AND TWO CHINESE TRADITIONS (Rytho+)
• Your year chart (solar return) and inner season (progressed Moon and life arc).
• BaZi and I Ching, right next to your birth chart, along with your birth hexagram.
• Face reading: your photo isn't sent to our servers; only the proportions measured on your device are used.

FRIENDS AND FAMILY
Keep streaks with friends and send quick reactions. There's no free-form messaging. Add your partner, your child, the people close to you, and see where things flow easily between you and where they take effort. Nobody gets a score.

FREE
Daily horoscopes, today's insights, the live sky, your birth chart wheel, placements and aspects, your friends list, streaks and quick reactions, 5 chat messages a day and one person in your circle. All you need is an account.

RYTHO+ (monthly subscription)
Your personal daily reading, the full natal report, year chart, inner season, BaZi, I Ching, birth hexagram, face reading, a daily reading with a friend, a 10-person circle and 100 AI credits a month. Deeper readings use credits; extra credits you buy never expire.
New accounts try Rytho+ for the first 3 days without entering card details. When the trial ends, nothing is charged automatically.
Payment is charged to your store account when you confirm the purchase. The subscription renews automatically unless it's turned off at least 24 hours before the current period ends. You can manage or cancel it in your store account settings.

Rytho's readings are for entertainment and self-reflection; they are not medical, legal, financial or psychological advice. There are no ads in the app.

Terms of Use: https://rytho.app/en/legal/terms.html
Privacy Policy: https://rytho.app/en/legal/privacy.html
```

### Yasak dil — kazanç vaadi (OP-turu)

Sağlık iddiası ve kesin kehanet dilinin yanına **üçüncü bir yasak** eklendi.
Kapsamı mağaza metinleriyle sınırlı değil: ortaklık programını anlatan her
yüzey de buna tabidir — `web/ortaklik.html`, `web/en/partners.html` ve ortak
adayına yazılan e-posta.

**Yasak ifadeler:** "Ayda X TL kazan", "pasif gelir", "kolay para", "gelir
garanti edilir", "kesin kazanç", "herkes kazanıyor" ve bunların İngilizce
karşılıkları ("passive income", "easy money", "guaranteed earnings").

Gerekçe iki katmanlı ve ikisi de ölçülebilir:

1. **Beyan yanlış olur.** Kazanç, getirilen kişilerin abone olup olmamasına
   bağlıdır ve bu sayı önceden bilinemez. "Ölçülmeyen söylenmez" ilkesi,
   ürün metni ile ortaklık metni arasında ayrım yapmaz.
2. **Ödül tutarı ortak başına ayarlanır** (`partners/{id}.rewardTry`). Sayfaya
   tek bir rakam yazmak, farklı tutar anlaşılan ortağa karşı **yanlış
   beyandır**. Bu yüzden iki tanıtım sayfasında da hiçbir rakam yok; tutar
   "anlaşmada belirlenir" diye geçiyor.

Hukuki taraf ayrıca var: gelir taahhüdü yanıltıcı ticari uygulama sayılabilir
ve para kazandırma vaadi olan bir program mağaza politikalarında da ayrı
incelenir. İtibari tarafı ise geri dönüşsüz — bir kez "kolay para" diye
duyulan program, sonradan dürüst anlatılsa bile o adla hatırlanır.

Doğru dil, sayfadan BİREBİR: *"Kazanılan her abone için tek bir sabit tutar
ödenir."* · *"Tutar anlaşmada belirlenir ve kaydına yazılır."* · *"Kazanç,
getirdiğin kişilerin abone olup olmamasına bağlıdır; önceden bir tutar
taahhüt edilmez."*

Aynı gerekçe bir sözcüğü de dışarıda bırakıyor: **"pay"**. Türkçede yüzde
payını çağrıştırıyor, oysa ödül sabit tutar — yüzde hesabı (`sharePercent`)
kodda kullanım dışı. Sayfanın ilk hâli başlıkta ve iki paylaşım
açıklamasında "pay" diyordu; paylaşım kartında gövde metni görünmediği için
ortak yalnız o adı okuyup abonelik fiyatından bir yüzde bekleyebilirdi.

> ⚠️ Bu kuralı bir bekçiyle zorlarsan taramayı **`web/` altındaki sayfalara**
> bağla, bu dosyaya değil: yukarıdaki paragraf yasak ifadelerin kendisini
> içeriyor ve tarama buraya girerse bekçi kendi gerekçesine takılır. Depoda
> bu tuzağa iki kez düşüldü (build kapısı kendi manifest yorumuna, davet
> sayfası testi kendi HTML yorumuna).

### Mağaza görselleri — iki mağaza, tek tasarım (2026-12-21)

Sahip kararı (2026-12-21): App Store ve Play AYNI görsellerle çıkar. Tek
üretici: `backend/.venv/bin/python infra/magaza-gorselleri.py --dil tr|en` (macOS; Chrome
başsız + ffmpeg). Başlık PT Serif (macOS'ta kurulu, OFL; yoksa betik
durur), alt satır uygulamanın kendi Manrope'u, marka adı Sora. Zemin
açık, sıcak kâğıt tonu; tasarım ve dil kuralları betiğin başında. Ham
kareler iPhone 17 Pro Max simülatöründen, iOS 26.5, `simctl status_bar`
ile **19:41** / tam pil (karşılama kartı saate göre "İyi akşamlar" der,
çubuk onunla çelişmesin diye; yedi App Store karesinin hepsi aynı saat),
**1.20.0 (59)** tasarımı, demo hesap; git dışı
`store/app-store/raw/2026-12-21-59/` (TR) ve `…/2026-12-21-59-en/` (EN).
59'da raylar kendiliğinden kayıyor: Gökyüzü rayı ilk kartta, Atlas
dizininin "Diğer sistemler" rayı I Ching + BaZi sayfasında elle
durdurularak yakalandı (çubukta ▶ görünür). Büyütme bölgeleri (`cikinti`)
58 karelerinde ölçüldü; dayanak, Kişilik ve Açılar ekranlarının yerleşimi
59'da değişmediği için aynı bölgeler tutuyor (karelere bakıldı).

| Çıktı | Ölçü | Nereye |
|---|---|---|
| `store/app-store/ekran/6.3/` | 1206×2622, 7 kare | App Store, iPhone 6.3" — **ZORUNLU** grup |
| `store/app-store/ekran/6.9/` | 1320×2868, 7 kare | App Store, iPhone 6.9" — isteğe bağlı |
| `store/play/ekran/tr/` | 1080×1920, 7 kare | Play, Türkçe (tr-TR) giriş — telefon ekran görüntüleri |
| `store/play/ekran/en/` | 1080×1920, 6 kare | Play, İngilizce (en-US) giriş |
| `store/play/feature-graphic-{tr,en}.png` | 1024×500 | Play öne çıkan grafik, dil başına; betik aynısını sitenin paylaşım kartına kopyalar (`web/assets/paylasim/onizleme-{tr,en}.png`, bekçi `test_web_paylasim_gorseli`) |
| `store/play/app-icon-512.png` | 512×512 | Play simgesi — DEĞİŞMEDİ (launcher ikonunun aynısı) |

Play kuralları (Play Console Yardım, "Önizleme varlıkları", okundu
2026-12-21): 2–8 telefon ekran görüntüsü; alfasız JPEG ya da 24 bit PNG;
kenar 320–3840 px; uzun kenar kısa kenarın en çok 2,3 katı; 8 MB'a kadar.
Öne çıkarılmaya uygun olmak için en az 4 kare, 9:16 dikey, en az
1080×1920. Öne çıkan grafik 1024×500, alfasız. App Store kareleri (2,17:1)
Play'de de geçerdi; 9:16 önerildiği için Play'e aynı tasarımın 9:16
tuvali üretiliyor. Sayfa, kendi karesi olmayan dilin varsayılan dile
düşüp düşmediğini söylemiyor — EN girişe EN kareleri ayrıca yüklenir.

**Play karesinde iPhone durum çubuğu YOK.** Yakalamalar iPhone'dan; ham
kare üstten 160 px kırpılıyor (saat, simgeler ve Dynamic Island 150 px'te
bitiyor), yerine karenin kendi zemin renginde bir şerit ve nötr bir ön
kamera deliği geliyor. Arayüz iki platformda aynı Flutter kodu; değişen
yalnız işletim sisteminin çubuğu. Bu kırpmadır, uygulama arayüzünün
hiçbir pikseli değişmiyor.

Sıra ve başlıklar (ilk üç kare arama sonucunda görünür):

| # | TR kare | TR başlık | EN kare | Ham yakalama |
|---|---|---|---|---|
| 1 | `01-gokyuzu` | Bugün senin için *ne var?* | `01-sky` | Gökyüzü, karşılama kartı + içgörü rayı |
| 2 | `02-dayanak` | Merak edersen, *nedenini de gör* | `02-basis` | "Neye dayanıyor?" alt sayfası, ölçüm tablosu büyütülmüş |
| 3 | `03-dogum-haritasi` | Doğduğun anın *gök haritası* | `03-birth-chart` | Atlas çarkı |
| 4 | `04-sohbet` | Aklındakini *Rytho'ya sor* | — | Sohbet: "Bu ay beni ne bekliyor?" ve cevabı |
| 5 | `05-acilar` | Haritandaki açılar *sana ne anlatıyor?* | `04-aspects` | Açılar, ilk kart büyütülmüş |
| 6 | `06-kisilik` | Sende hangi element *ağır basıyor?* | `05-personality` | Kişilik, Toprak satırı büyütülmüş |
| 7 | `07-atlas` | Batı astrolojisi *ve Çin'in iki geleneği* | `06-atlas` | Atlas dizini (Plus karoları kilit + kredi rozetiyle) |

Başlıklar ve alt satırların tam metni (TR + EN) betikte (`KARELER`);
burada kopyası yok. İki başlık sahip düzeltmesiyle değişti (2026-12-21):
"Batı astrolojisi, BaZi ve I Ching" BaZi'yi Batı'nın bir türü gibi
okutuyordu, başlık artık kökeni söyler; "Doğduğun anın gökyüzü" eksik
kalıyordu, "gök haritası" oldu ("an", çünkü harita saate göre de değişir).

Kural: **piksel ELLE DÜZENLENMEZ** — mağaza karesi gerçek bir yakalama;
metni sonradan resme yazmak savunulamaz. Ham kare çerçeveye yalnız
ÖLÇEKLENEREK ve KIRPILARAK girer; başlık arka plana yazılır, "büyütme"
aynı karenin değiştirilmemiş bir parçasıdır. Koddaki bir metin düzeltmesi
kareye ancak yeniden yakalamayla yansır.

Sohbet karesi: soruyu sahip simülatörde kendisi yazdı (2026-12-20; ücretsiz
günlük haktan düştü, kredi harcanmadı); 2026-12-21'de aynı konuşma
geçmişten yeniden açılıp yakalandı, yeni mesaj gönderilmedi. Cevap modelin
o anki üretimidir. "Haritanı ve bugünün gökyüzünü bilerek" iddiasının
dayanağı `prompt_composer.compose_chat_message` (hafıza + harita +
gökyüzü). **EN sette sohbet karesi YOK:** demo hesabın sohbet geçmişi
Türkçe; İngilizce bir konuşma kurmak hesaba yeni mesaj yazdırmak demek.

İngilizce Açılar karesi 58'in düzeltmesini gösteriyor: 58'den önceki her
pakette İngilizce arayüz özel noktaları ham kod adıyla basıyordu
("True_North_Lunar_Node", "Medium_Coeli"; görsel çekilirken görüldü,
düzeltme `kNoktaAdiEn`, bekçi `test/nokta_adi_en_test.dart`). Android 57
(`645c6b2`) bu düzeltmeyi TAŞIMAZ.

Bilerek ALINMAYANLAR: yüz okuma (yalnız cihazda çalışır), Çevrem (başka
kişilerin adı ve doğum verisi). Ekim yakalamaları (`raw/24-sohbet.png`
vb.) ESKİ kredi ikonunu taşıyor. Karelerdeki ad ve doğum haritası
simülatördeki DEMO hesaba ait: sahip kararı (2026-12-20) — ad jenerik,
kullanılabilir. Ad 2026-12-21'de profilden "Meltem Doğan" olarak
düzeltildi (önce "Meltem DOGAN"dı) ve adın göründüğü kareler (TR + EN
01, 02) yeniden yakalandı.

Eski Play seti (`shot-1…5`, Eylül yakalaması, İngilizce arayüz) ve
üreticileri (`infra/store-screenshots.py`, `infra/store-graphics.py`,
`infra/app-store-gorselleri.py`) 2026-12-21'de kaldırıldı; geçmişte
dururlar. Sitenin kendi ekran kopyaları (`web/assets/screens/shot-*`)
AYRI dosyalar ve hâlâ Eylül setini gösteriyor — hosting kilitli olduğu
için bu turda dokunulmadı.

### App Store (iOS) — metaveri (2026-12-20)

**Metaveri — Türkçe** (birincil dil; karakter sayıları ölçüldü):

| Alan | Sınır | Metin |
|---|---|---|
| Ad | 30 | `Rytho` (kayıtlı ad, 2026-11-09) |
| Alt başlık | 30 | `Haritanı bilen astroloğun` (25; 2026-12-21, öne çıkan grafikle aynı ses) |
| Anahtar kelimeler | 100 | `astroloji,doğum haritası,burç,yükselen,natal,transit,bazi,i ching,ay evresi,horoskop,yıldız` |
| Destek URL'si | — | `https://rytho.app` |
| Gizlilik politikası URL'si | — | `https://rytho.app/legal/gizlilik.html` |

Anahtar kelimelerde ad ve alt başlıktaki kelimeler (Rytho, haritanı,
astroloğun) TEKRARLANMAZ — Apple onları zaten dizinler. "Fal"
yazılmaz (U19, 4.3(b) savunması); "tarot" yazılmaz (uygulamada yok).

**Tanıtım metni** (170; bu 143; sürüm incelemesi olmadan değiştirilebilir):

```
Her gün sana özel birkaç cümle. Merak ettiğin yorumun hangi gezegene dayandığını tek dokunuşla gör. Yeni hesaplar Rytho+'ı 3 gün kartsız dener.
```

**Açıklama:** yukarıdaki "Mağaza metinleri — iki mağaza, tek metin"
bölümünün uzun açıklaması, BİREBİR. Kopyası burada TUTULMAZ: aynı metnin
iki kopyası ayrışır (CLAUDE.md §5, hukuk metninin beş kopyası dersi);
2026-12-20'de burada ayrı bir App Store metni vardı ve Play'inkinden
ayrışmıştı ("iç takvim" / "iç mevsim", "firaset" / "yüz okuma").

**"Yenilikler"** alanı ilk sürümde YOKTUR (App Store yalnız güncellemede
sorar).

**TestFlight "What to Test" — 1.20.0 (56):**

```
Yeni tasarım: Gökyüzü'nde karşılama kartı (adın, Rytho+ ve kredi aynı yerde), tema ışıklı içgörü kartları ve kaydırılabilir kart rayları; Atlas'ta yeni çizgi ikonlar ve kalkık karolar. Bakılacaklar: başlıkta Rytho+ ve kredi aynı satırda mı, kartlar kaydırılınca gölge kesiliyor mu, günlük düğmesi sağ üstte mi, metinler taşıyor mu.
```

### Google Play

- Kategori: **Yaşam Tarzı** (KL-turu kararı — kategori standardı;
  Sağlık/Tıp ASLA seçilmez, `safety_rules` sağlık sorularını reddettiği
  için beyanla çelişirdi). Etiketler: Yıldız Falı, Kişisel gelişim,
  Yaşam Tarzı, Eğlence.
- İçerik derecelendirmesinde astroloji/fal içeriğini doğru beyan et; yanlış
  beyan kaldırma sebebidir.
- Sosyal özellik beyanı: kullanıcılar arası etkileşim **var ama sınırlı**
  (sabit tepki kümesi), kullanıcı üretimi içerik paylaşımı **yok**. Şikayet
  ve engelleme akışları yine de mevcut (`apps/mobile/lib/core/safety.dart`).
- Veri güvenliği formunda **hesap silmenin uygulama içinden yapılabildiğini**
  işaretle — Play bunu ayrıca soruyor.

## 5. Monetizasyon (uygulandı — Revize R1: abonelik + kredi)

Altyapı **kodda mevcut**: RevenueCat (`purchases_flutter`) + webhook ile
sunucu tarafı yetkilendirme + kredi cüzdanı (`backend/core/wallet.py`).

| Katman | İçerik |
|---|---|
| **Ücretsiz** | Burç yorumu (**yalnız günlük** — haftalık/aylık ucu istemciden erişilemiyor, bkz. not), gerçek gökyüzü, günde 5 sohbet mesajı, doğum haritası çarkı ve yerleşimleri, arkadaş listesi, seri ve hazır tepkiler, **1 kişi ekleme** (harita + ilişki ÖLÇÜMÜ; yorum kilitli). **Yeni hesap ilk 3 gün tüm Rytho+ özelliklerini kartsız dener** (+30 karşılama kredisi, tek sefer — OT6). |
| **Rytho+** (aylık; **yıllık** ürün Console'da açıldığı an paket teklifte GÖRÜNÜR — kod `kOfferedPackageTypes=[monthly, annual]`, aylık önseçili, yıllığın yanında yalnız ölçülmüş "%N tasarruf" rozeti, K8) | Kişiye özel günlük okuma + **10 kişi kontenjanı** (eş, çocuk, yakın) + **aylık 100 kredi** hakkı. Krediyle: sohbet (1), I Ching (2), ikili dinamik (3), natal/BaZi/sinastri/yüz okuma (5). Aylık hak dönem sonunda yenilenir, DEVRETMEZ. |
> **Not (1.7.0):** ücretsiz katmandan "günde 1 I Ching çekimi" SİLİNDİ — kod `require_plus("iching")` diyor, yani I Ching Rytho+ içinde. Mağaza metninin koda uymayan tek satırı buydu.

| **Kredi paketleri** (consumable) | `rytho_tokens_small` 50 · `rytho_tokens_medium` 100 · `rytho_tokens_large` 200 (₺80 / ₺140 / ₺250; 2026-10-14, eski 100/300/1000). Tekrar tekrar alınabilir, bakiye aya DEVREDER. ⚠️ **Yalnız aboneye satılır** (K2) — abone olmayana kredi mağazasında hiç gösterilmez (ölçüldü: `token_store_screen.dart` aboneliği ÜÇ hâlli okuyor ve `!abone` dalında paket listesi yerine `_PaketlerPlusaOzel` çiziliyor). Gerekçe: `charge_metered` tüm depoda tek yerden çağrılıyor (`api/chat.py`), yani abone olmayanın aldığı kredinin TEK kullanım yolu "günün 6. sohbet mesajı"; ekranın kendi bedel listesinde sayılan I Ching, ikili dinamik ve derin raporlar `require_plus` arkasında. Mağaza, parasını alıp karşılığını büyük ölçüde vermediği bir ürün gösteriyordu. ⚠️ Denemedeki kullanıcı ABONE SAYILIR ve paket onun için ayrıca anlamlıdır: `get_wallet` denemeye `allowance: 0` veriyor, yani yalnız `purchased` bakiyesinden harcıyor. |

> ⚠️ **Yukarıdaki üç tablo satırı da koddan ölçüldü (2026-10-02), elle
> yazılmadı.** Aylık hak sayısı ÜÇ yük taşıyan yerde birbirinden bağımsız
> duruyor: sunucu sabiti `backend/core/wallet.py`
> `MONTHLY_TOKEN_ALLOWANCE` (**100**), uygulamanın paywall'da gösterdiği
> dize `app_tr.arb`/`app_en.arb` `benefitChatTitle`, ve Play Console'a
> ELLE kopyalanan bu belgedeki mağaza metni. İlk ikisi 100'e inerken bu
> belge **300** yazmaya devam etti ve hiçbir test düşmedi; mağaza metnini
> tutan yer burası olduğu için fark edilmemesi yanlış sayının mağaza
> listesine girmesi demekti. Üçünü birbirine bağlayan bekçi:
> `backend/tests/test_belge_tarifesi.py` (mutasyonla sınandı).
>
> ⚠️ **Haftalık/aylık burç yorumu VAAT EDİLEMEZ.** Sunucu ucu üç `period`
> değeri kabul ediyor (`api/reports.py` `daily|weekly|monthly`) ama
> uygulama hiçbirini göndermiyor — `lib/` genelinde `period=` sıfır kez
> geçiyor, `providers.dart` düz `/reports/horoscope/{burç}` çağırıyor.
> Hesap var, ona açılan kapı yok; ayrıntı `docs/ozellikler.md` §3.

Kurallar:
- Kredi yalnızca **yeni üretimde** düşer; önbellekten tekrar okuma ücretsiz.
- LLM yanıt üretemezse bedel iade edilir.
- Kilit sunucuda: 402 + (kredi bitiminde) `X-Paywall-Reason: tokens` başlığı;
  istemci başlığa göre paywall ya da kredi mağazası açar.
- `RYTHO_TOKENS_ENFORCE=1` — CANLI (K5 kapanışı; kuru çalışma dönemi
  bitti). Denemedeki kullanıcı günlük ücretsiz hakkını KORUR (KT2).

### Yayın bölgesi: ÖNCE TÜRKİYE (2026-09-20 kararı)

Uygulama **yalnız Türkiye'de** yayınlanır; ürün olgunlaşınca dünyaya açılır.
Gerekçe teknik: telefon doğrulaması Firebase'de `allowlistOnly: ["TR"]` ile
sınırlı ve istemcide `phone_verify_screen.dart` `_smsBolgeleri = {'TR'}`
kapısı var. +90 dışı bir numarada SMS **hiç gönderilmiyor**, dürüst mesaj
çıkıyor (`phoneRegionUnsupported`) — yani dünyaya açılsa kayıt akışı
diğer ülkelerde yarım kalırdı.

Dünyaya açarken yapılacaklar (hepsi ayrı iş):
Firebase SMS bölge listesini genişlet **ve** `_smsBolgeleri` kümesini
birlikte güncelle (iki yer aynı gerçeği söylemeli) · reCAPTCHA Enterprise'ı
aç (SMS toll-fraud) · Play ülke listesi · fiyatlandırma/para birimi ·
hukuk metinlerinin dil/yetki alanı.

### Mağaza ürün adları uygulamanın SÖZLÜĞÜNE uymalı

Play Console'daki ürün adı ve temel plan kimliği **makbuza basılıyor** ve
kullanıcının satın alma kaydında kalan tek metin o. 2026-09-20'de test
makbuzları okundu, bugünkü adlar şunlar:

| Makbuzda görünen | Uygulama ne diyor | Durum |
|---|---|---|
| `Test: Aylık Plus` | `paywallTitle` = **"Rytho+"**, plan adı **"Aylık"** | marka adı eksik |
| `Test: 1000 Jeton` | `tokenPackAmount` = **"{count} kredi"**, ekran **"Kredi Mağazası"** | **"Jeton" yanlış kelime** |

"Jeton" kullanıcıya gösterilen sözlükten R2-F2 kararıyla çıkarıldı ("AI
kredisi"). Makbuzda durması, uygulamanın hiç kullanmadığı bir kelimeyle
ödeme kaydı bırakmak demek.

Play Console → Kazanç sağlama → Ürünler'de düzeltilecek (ad alanı;
kimlikler `rytho_plus_monthly`, `rytho_tokens_*` **DEĞİŞMEZ** — kimlik
değişirse mevcut satın almalar kopar):

| Ürün kimliği | Ad (TR) | Ad (EN) |
|---|---|---|
| `rytho_plus_monthly` | Rytho+ Aylık | Rytho+ Monthly |
| `rytho_tokens_small` | 50 AI Kredisi | 50 AI Credits |
| `rytho_tokens_medium` | 100 AI Kredisi | 100 AI Credits |
| `rytho_tokens_large` | 200 AI Kredisi | 200 AI Credits |

⚠️ Uygulama normalde KENDİ adlarını çiziyor (`paywall_screen.dart` plan
adını `l10n.planMonthly`'den, `token_store_screen.dart` miktarı
`l10n.tokenPackAmount`'tan alır) — ama ikisinin de **yedek dalı
`product.title`**, yani mağaza adı. Paket kimliği tanınmazsa Play
Console'daki metin uygulamanın İÇİNDE görünür. Bu yüzden iki taraf da
aynı sözlüğü konuşmalı.

### Kalan konsol işleri — uygulama sahibinin

1. **App Store Connect** ve **Play Console**'da abonelik ürününü oluştur:
   kimlik `rytho_plus_monthly`. **MAĞAZA DENEMESİ EKLEME (KT kararı):**
   3 günlük deneme SUNUCU tarafında zaten var (kartsız, hesap yaşına
   bağlı — OT6); mağazaya da deneme koymak 3+3 gün çakışması, paywall
   geri sayımıyla çelişki ve "otomatik ücretlendirme" beklentisi
   yaratırdı. Hukuk metinleri sunucu-denemesi diline göre yazıldı.
2. Aynı konsollarda ÜÇ **consumable** ürün oluştur — kimlikler birebir:
   `rytho_tokens_small`, `rytho_tokens_medium`, `rytho_tokens_large`
   (önerilen fiyatlar: $1,99 / $4,99 / $12,99). RevenueCat'te bu ürünleri
   içeri aktar; entitlement'a BAĞLAMA (consumable — webhook cüzdana yükler).
3. RevenueCat panelinde abonelik ürününü `RhytoAI Pro` yetkisine bağla.
   Yetki kimliği koddaki `RYTHO_PLUS_ENTITLEMENT` ile birebir aynı olmalı;
   farklıysa satın alma sonrası yetki açılmaz.
3b. **OFFERING KUR — atlanırsa paywall BOŞ açılır.** `Product catalog →
   Offerings` → `default` teklifi → `$rc_monthly` paketi → içine
   `rytho_plus_monthly` → teklifi **Current** yap. Gerekçe kodda:
   `apps/mobile/lib/core/subscription.dart:184` `Purchases.getOfferings()`
   → `offerings.current?.availablePackages` okuyor; teklif yoksa liste
   boş döner. **Kredi paketleri için Offering GEREKMEZ** — onlar
   `wallet.dart:95-101`'de `Purchases.getProducts(kTokenPackIds,
   productCategory: nonSubscription)` ile doğrudan kimlikle çekiliyor.
4. RevenueCat webhook'unu şu adrese kur:
   `https://<cloud-run-url>/api/v1/billing/revenuecat`
   Authorization başlığına Secret Manager'daki `REVENUECAT_WEBHOOK_SECRET`
   değerini **ham hâliyle** yaz (Bearer öneki YOK — `billing.py:174`
   `compare_digest` birebir eşitlik arıyor). Anahtar tanımsızken uç 503
   döner ve **hiçbir kullanıcı abone olarak işaretlenemez** — bu bilinçli.
   **Environment: production VE sandbox** seçili olmalı; kapalı testteki
   lisanslı satın almalar sandbox sayılır ve yalnız-production ayarıyla
   hiç düşmez.
5. `test_` önekli RevenueCat anahtarlarını gerçek anahtarlarla değiştir
   (`apps/mobile/dart_defines.local.json`; dosya .gitignore'da).

> RevenueCat **TRANSFER** olayı işleniyor: kullanıcı oturum açmadan satın alma
> yaparsa kayıt anonim kimliğe gider, sonradan giriş yapınca devredilir.
> Devir işlenmeseydi ödeme yapmış kullanıcı kilitli kalırdı.

## 6. Bildirim altyapısı (uygulandı)

Cloud Scheduler saatte bir toplu gönderim ucunu tetikler; kime gideceğine
sunucu karar verir (yerel saat + sessiz saat + tercih + tekrar koruması).

Kurulum tek komut:

```powershell
cd infra
./create-scheduler.ps1
./deploy-backend.ps1
```

Betik gizli anahtarı üretir, servis hesabına okuma izni verir ve iki saatlik
işi kurar. **Anahtarı döndürmek için:** `$env:RYTHO_ROTATE_SCHEDULER_SECRET=1`
ile çalıştır.

Duman testi (yayın sonrası "gerçekten gidiyor mu"):

```powershell
$A = gcloud secrets versions access latest --secret NOTIFY_SCHEDULER_SECRET --project rhytoai
curl -X POST -H "Authorization: $A" "<url>/api/v1/notify/run?type=daily&dry_run=true"
```

`dry_run` hiçbir şey göndermez ve kaydetmez; kime gideceğini ve neden
atlandığını döner. Gerçek bir test gönderimi için `force=true` (hedef saati
atlar) ve gerekirse `ignore_dedupe=true` eklenir. **Sessiz saat ve kullanıcı
tercihi hiçbir bayrakla atlanmaz.**

## 7. Yayın öncesi kritik hatırlatmalar

- **Swiss Ephemeris ticari lisansı**: kerykeion/pyswisseph AGPLv3'tür; kapalı
  kaynak mağaza yayını ÖNCESİ Astrodienst AG'den ticari lisans alınmalı
  (~750 CHF, tek seferlik): https://www.astro.com/swisseph/
  Kod bu maddeyi kapatamaz; lisans satın alınmadan checklist işareti
  konulmamalı.
- Hukuki metinler bir web adresinde yayınlanmalı (mağaza formları URL ister).
- Hukuki metinler **bir hukukçuya baktırılmalı** — mühendislik taslağıdır.
- ~~release bloğu debug anahtarıyla imzalıyor~~ — **ÇÖZÜLDÜ.**
  `app/build.gradle.kts:60-68` `key.properties` varsa gerçek release
  yapılandırmasını kullanıyor, yoksa debug'a düşüyor. `infra/build-aab.ps1`
  bu düşüşü ARTEFAKTTAN yakalıyor: `key.properties` yoksa derleme hiç
  başlamıyor, bittikten sonra da keytool ile imza "Android Debug" mı diye
  ölçülüyor. 2026-09-18'de doğrulandı.
- Cloud Run `--max-instances 3`; lansman trafiğine göre gözden geçir.
- Tam kontrol listesi: `docs/production-checklist.md`
