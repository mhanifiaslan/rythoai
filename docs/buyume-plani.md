# Rytho büyüme planı: organik yolla 100.000 gerçek kullanıcı

Tarih: 2026-12-27 · Durum: **taslak, sahiple konuşulacak**. Hiçbir hesap
açılmadı, metin ya da kod değişmedi, para harcanmadı.

Hedef (sahip, 2026-12-27): reklam satın almak değil, **gerçek kullanıcıya
organik ulaşmak**. İlk taslak reklam bütçesi üzerine kuruluydu; bu sürüm onun
yerine geçer.

## 1. Kısa cevap

Bu kategoride reklamsız büyüyen örnekler var ve ortak noktaları aynı:
**kullanıcı, uygulamanın kendisi hakkında söylediği şeyi arkadaşına
gösteriyor.**

| Örnek | Ne oldu | Ders |
|---|---|---|
| [The Pattern](https://time.com/6083293/astrology-apps-personalized/) | Kurucusuna göre pazarlamaya hiç para harcamadı; 25 arkadaşla paylaşılan deneme sürümü 30.000 kullanıcıya, 2021'de 15 milyona ulaştı. Uygulamada astroloji terimi yok. | Sade dil ve "bu tam benim" hissi |
| [Co-Star](https://time.com/6083293/astrology-apps-personalized/) | Şirkete göre 2021'e kadar pazarlama harcaması olmadan 20 milyon indirme, "neredeyse tamamen kulaktan kulağa". | Arkadaş ekleme ve uyum |
| [Co-Star bildirimleri](https://dailydot.com/unclick/co-star-astrology-app-push-notifications-memes) | Kısa ve sivri günlük bildirimler ekran görüntüsü olarak yayıldı. | Bir cümle, uzun okumadan çok paylaşılıyor |
| [Faladdin](https://bmag.com.tr/haber/sertac-tasdelen-sirada-copcatanlik-var) | Türkiye'de 13 milyon indirme. Ama 2019 için 1 milyon doları aşan reklam bütçesi ayırdığını da söylüyor. | Talep var; bu hız yalnız organik gelmedi |

Rakamlar şirketlerin kendi beyanı. Bunlar başaranlar; aynı yolu deneyip
başaramayanlar haber olmuyor. 100.000 mümkün, garanti değil.

## 2. Bugün organik büyümeyi ne engelliyor

27 Aralık'ta mağazaya, siteye ve koda bakarak buldum. **Bunlar düzelmeden
içerik üretmek delik kovaya su taşımaktır.**

| # | Sorun | Kanıt |
|---|---|---|
| 1 | **Play sayfasındaki site ve e-posta bize ait görünmüyor.** Sayfada `www.rytho.ai` ve `info@rytho.ai` yazıyor. O adreste "Music Agent OS" adlı, Çince bir müzik ürünü var. Bizim site `rytho.app`. Destek yazan kullanıcı yabancıya yazıyor olabilir. **27 Aralık 2026'da düzeltildi:** `https://rytho.app` ve `info@rytho.app`. Açık kalan: `rytho.app` için MX kaydı yoktu, kutu Hostinger'da açılmalı. | Play sayfası + `rytho.ai` açıldı |
| 2 | **Mağaza aramasında görünmüyoruz.** "doğum haritası" ve "astroloji" aramalarının ilk 29-30 sonucunda Rytho yok. Uygulama çok yeni, bu kısmen normal; ama adımız yalnız "Rytho AI" ve kimsenin aradığı bir kelime taşımıyor. | Play araması, Türkiye |
| 3 | **Paylaşılan kartta indirme adresi yok.** Kartta yalnız "RYTHO" yazıyor, yanındaki metinde de bağlantı yok. Kartı gören kişi uygulamayı nereden bulacağını bilmiyor. | `share_card.dart`, `shareText` |
| 4 | **Site aranacak bir şey sunmuyor.** Ana sayfa, ortaklık ve hukuk sayfaları var; hesaplama aracı ya da bilgi sayfası yok. | `web/sitemap.xml` |
| 5 | **Değerlendirme istemi yok, puan yok.** Rakiplerin puanı çoğunlukla 4,3-4,9. | Kod + Play sayfası |
| 6 | **Kullanıcının nereden geldiği ölçülmüyor** (ortak kodu dışında). | `analytics.dart`, `partner_referrer.dart` |

Rakip durumu iyi haber: "doğum haritası" aramasında 1.000+ indirmeli Mira
ikinci, 10.000+ indirmeli AstroKey üçüncü sırada çıktı. **Üst sıralar yalnız
devlerin değil.** İkisinin de ortak yanı: adında "Doğum Haritası" geçiyor.

## 3. Strateji: beş organik kanal

### Kanal 1 — Mağaza araması

Google, sıralamada [puan, yorum ve indirmelerin](https://support.google.com/googleplay/android-developer/answer/4448378?hl=en)
birlikte rol oynadığını söylüyor.

- Uygulama adına aranan kelimeyi eklemek. Öneri (30 karakter sınırı):
  **"Rytho: AI Doğum Haritası, Burç"**.
- Kısa açıklamada ne yaptığını söylemek: "Doğum haritanı çıkar, bugünün
  gökyüzünü kendi haritanda gör."
- Play'in önerdiği aramaları metinde doğal biçimde karşılamak: "doğum
  haritası hesaplama", "yorumlama", "ücretsiz", "analizi".
- Birkaç gün düzenli kullanan **herkese** mağazanın kendi değerlendirme
  istemini göstermek. Memnun olanı seçmek yok.
- Her ay bir görsel ya da metin denemesi (Play'in kendi A/B aracı).
- App Store'da aynı iş **inceleme bittikten sonra**.

### Kanal 2 — Sitede ücretsiz hesaplama araçları

Türkiye'de insanlar bunu Google'da arıyor: "doğum haritası hesaplama"
aramasında hesaplama.net, Astro-Seek ve küçük astroloji siteleri çıkıyor.
Bizde hesap motoru zaten var.

1. Yükselen burç hesaplama
2. Doğum haritası çıkarma
3. Ay burcu hesaplama
4. İki kişinin haritasını karşılaştırma
5. Gökyüzü takvimi: retro, tutulma, dolunay tarihleri

Sonuç sayfada **tam ve ücretsiz** görünür; "devamı uygulamada" diye
gizlenmez. Altında tek davet: "Bu haritanın bugünkü hâlini uygulamada gör."
Google'da sonuç genelde aylar sürer, bu yüzden erken başlanmalı.

Yapılacak iş: bugünkü harita ucu giriş istiyor; girişsiz, istek sınırı olan ve
doğum verisini saklamayan ayrı bir uç gerekir. Gizlilik metnine etkisi önce
sana sorulur.

### Kanal 3 — Kullanıcının kullanıcı getirmesi

En ucuz ve en güçlü kanal. Şu an en zayıf olduğumuz yer.

- Her paylaşım kartına `rytho.app` adresi ve QR, metne site bağlantısı
  (27 Aralık 2026'da kodda yapıldı; kullanıcıya yeni sürümle ulaşır).
- **Tek cümlelik kart:** okumanın en vurucu cümlesi, hikâye boyutunda. Uzun
  rapor kartı kalır, ama paylaşılan şey genelde tek cümledir.
- **"İkimiz" kartı:** iki kişinin bağı tek görselde. Diğer kişi kendi
  haritasını görmek için uygulamayı açar.
- Davet edilen kişi gelince boş ekran değil, davet edenle ortak ilk okuma.
- Davete para ya da kredi ödülü **vermiyorum**: ödül peşindeki hesapları
  çeker, gerçek kullanıcı hedefini bozar.

### Kanal 4 — Kısa video ve sosyal hesaplar

Kullanıcı orada: Türkiye'de sosyal medyada
[haftada 25 saat](https://www.dailysabah.com/turkiye/turkiye-leads-global-social-media-use-with-41-hours-weekly/news)
geçiyor. Instagram, TikTok ve YouTube Shorts; aynı video üç yerde.

Dört dizi, her biri tek bir duyguya:

1. **"Bugün gökyüzünde"**: 15 saniye, günün tek olayı.
2. **"Haritanda bu varsa"**: tek yerleşim, tek tanıdık davranış.
   "Ay'ın Oğlak'taysa üzüldüğünde önce ortalığı toplarsın."
3. **"İki harita"**: iki kişi neden aynı konuda sürekli takılıyor.
4. **"Yanlış biliyorsun"**: "Doğum saatini bilmiyorsan yükselenin
   hesaplanamaz, uyduran uygulamaya inanma."

- Tempo: haftada 5 video. 30 videoda bir karar: en iyi iki dizi kalır.
- Yüz: mümkünse gerçek bir kişi (sen ya da biri) kamera karşısında. Olmazsa
  ekran kaydı + ses. Yapay zekâ karakteri kullanılırsa açıkça yazılır.
- Yorumlara Rytho adıyla, gerçek cevap. Soranın sorusu bir sonraki video olur.
- Ölçü izlenme değil, mağazaya geçiş. Milyonlarca izlenmenin indirme
  getirmediği örnekler var.

### Kanal 5 — Topluluk ve basın

- Ekşi Sözlük, Reddit, Facebook grupları, Discord: **kim olduğumuzu
  söyleyerek** ("Rytho'yu yapan kişiyim, sorunuz varsa cevaplarım").
- Yerli girişim basınına hikâye: Türkiye'den çıkan, hesaplamadığını
  söylemeyen yapay zekâ uygulaması.
- Üniversite toplulukları ve küçük astroloji sayfalarına ücretsiz deneme;
  paylaşım şartı yok.

## 4. 2027 gökyüzü takvimi: hazır gündem

İnsanlar bu günlerde zaten arıyor. Tarihleri kendi hesap kütüphanemizle
çıkardım (Türkiye saati).

| Tarih | Olay | Ne yaparız |
|---|---|---|
| 9 Şubat - 3 Mart | Merkür retrosu | İlk büyük deneme: "Retro senin haritanda nereye denk geliyor?" |
| 11 Haziran - 5 Temmuz | Merkür retrosu | Aynı sayfa, geliştirilmiş |
| **2 Ağustos, öğlen** | **Güneş tutulması; Türkiye'den parçalı görünüyor.** İstanbul'da 12.39'da yaklaşık %59, Antalya'da %71 örtülme | **Yılın en büyük fırsatı.** "Şehrinde tutulma kaçta?" aracı mayısta yayında olmalı |
| 7 - 28 Ekim | Merkür retrosu | Üçüncü tur |

2 Ağustos tutulması [şimdiden haber oluyor](https://www.ntv.com.tr/yasam/galeri-1-yil-sonra-gerceklesecek-turkiyeden-de-izlenebilecek-1737490).
Araçta güneşe korumasız bakılmaması uyarısı da bulunur.

## 5. 100.000'e nasıl varılır

12 ayda 100.000, günde ortalama 274 indirme demek. Aşağıdakiler **hedef,
tahmin değil**; ilk 60 günün gerçek verisiyle değişecek.

| Kanal | 12 aylık hedef | Bunun için gereken (varsayım) |
|---|---|---|
| Mağaza araması | 35.000 | Ana aramalarda ilk 5, 500+ gerçek puan |
| Kullanıcı daveti ve kart | 25.000 | Doğrudan gelen her 3 kişi 1 kişi getirir |
| Site araçları | 20.000 | 400.000 ziyaret, %5'i indirir |
| Kısa video | 15.000 | 10 milyon izlenme, binde 1,5'i indirir |
| Basın, topluluk, tutulma | 5.000 | 2-3 büyük haber |

| Dönem | Hedef (toplam) | Devam şartı |
|---|---|---|
| Ocak - Şubat | 1.000 | §2'deki altı sorun kapandı, kaynak ölçülüyor |
| Mart - Mayıs | 10.000 | 7. günde dönen kullanıcı en az %15 |
| Haziran - Ağustos | 40.000 | Kart ve davetten gelen pay en az %15 |
| Eylül - Aralık | 100.000 | En iyi iki kanala yoğunlaşma |

**Kullanıcı geri gelmiyorsa büyütme durur, ürün düzeltilir.** Kalmayan
kullanıcı ne puan verir ne arkadaş getirir.

Gider: araçların büyük bölümü yapay zekâ çağrısı istemez. Deneme kullanıcısı
en çok ~0,06 $, 100.000 kişide en çok ~6.000 $ (`maliyet-calismasi.md`).
Gemini bakiyesi sıfırlanınca bütün yapay zekâ özellikleri durduğu için
otomatik yükleme önceden açık olmalı.

## 6. Hukuk: planı durdurmuyor, ama çözülmeli

- [Yönetmelik m.27/3](https://www.lexpera.com.tr/mevzuat/yonetmelikler/ticari-reklam-ve-haksiz-ticari-uygulamalar-yonetmeligi)
  "falcı, medyum, astrolog ve benzerlerinin" hizmet reklamını yasaklıyor.
- **"Biz yapay zekâyız" tek başına bizi ayırmıyor:** Faladdin'in kurucusu da
  uygulamasını ["algoritmik yapay zeka uygulaması"](https://bmag.com.tr/haber/sertac-tasdelen-sirada-copcatanlik-var)
  diye anlatıyordu ve [ceza aldı](https://ticaret.gov.tr/data/5d1c9edd13b87615344cd4c8/_341_Reklam_Kurulu_Basin_Bulteni.pdf).
  O dosyada Instagram, web sitesi ve mağaza sayfaları da reklam sayıldı; yani
  "organik" olması da tek başına koruma değil.
- **Gerçek farkımız:** falcı yok, astronomik hesap var, kesin gelecek vaadi
  yok. Bunun yetip yetmediğini reklam hukuku bilen bir hukukçu söyler.
- Kendimize "kişisel astroloğun" ve "AI astrolog" demek bu farkı zayıflatıyor.
  Ne yaptığımızı anlatan metin (doğum haritası, gökyüzü takvimi, günlük) hem
  daha doğru hem daha çok aranıyor.

**Görüş beklemeden yapılabilecekler:** §2'deki düzeltmeler, ölçüm,
değerlendirme istemi, araçların hazırlanması. **Görüşten sonra yayımlanması
daha güvenli olanlar:** marka hesaplarındaki düzenli tanıtım ve iş birlikleri.
Önce yayımlamak istersen karar senin; risk 2026'da internet reklamı için
[yaklaşık 1,08-10,8 milyon TL](https://cimensurerhukuk.com/tuketici-hukuku/6502-idari-para-cezasi-uzlasma-itiraz/)
(hukuk bürosu tablosu, resmî tebliğden teyit edilmedi).

Hukukçuya üç soru: Rytho m.27/3 kapsamında mı? Mağaza sayfası, site araçları
ve marka hesabı reklam sayılır mı? Hangi kelimeleri kullanmamalıyız?

## 7. İlk 30 gün

| Gün | Ben | Sen |
|---|---|---|
| 1-2 | Yeni mağaza adı ve metni taslağı | **`info@rytho.app` kutusunu aç** (Play'deki site ve e-posta düzeltildi) |
| 2-7 | Kartlara adres, QR ve bağlantı; değerlendirme istemi; kaynak ölçümü | Metin ve sürüm onayı; hukukçuya üç soru |
| 7-20 | Yükselen burç ve doğum haritası aracı | Gizlilik etkisine karar |
| 10-20 | İlk 12 videonun metni, görseli ve kurgusu | Instagram, TikTok, YouTube hesaplarını aç; yüz kim olacak? |
| 20-30 | Şubat retrosu sayfası, ilk ölçüm raporu | Yayın onayları |

Hesapları sen açarsın, şifreleri bana yazmazsın; oturum açık tarayıcıda ben
çalışırım. Her yayını önce sana gösteririm.

## 8. Doğrulanmayanlar

- "Doğum haritası hesaplama" gibi aramaların aylık hacmi (veri aracının
  kredisi yetmedi).
- §5'teki dönüşüm oranları ve kanal payları.
- Rytho'nun gerçek 7. gün dönüş oranı (konsollara bakılmadı).
- `rytho.ai` alan adının kayıtlı sahibi; `info@rytho.ai` kutusunu kimin
  okuduğu.
- Topluluk sitelerinin tanıtım kuralları; her biri paylaşımdan önce okunur.
