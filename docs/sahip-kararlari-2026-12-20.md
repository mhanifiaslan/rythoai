# Sahip kararları — site, hukuk metinleri ve inceleme (2026-12-20)

> **Bu belge ne.** Buradaki metinlerin hepsi TASLAK; hiçbiri yürürlükte
> değil, hiçbiri sitede ya da uygulamada yayında değil. Bağlayıcı metinler
> yalnız şunlar: `web/legal/*.html` (site, Türkçe), `web/en/legal/*.html`
> (site, İngilizce) ve `apps/mobile/lib/features/profile/legal_texts.dart`
> (uygulama içi, TR + EN). Onayladığınız bir madde, o metnin bütün
> kopyalarına (gizlilik politikasında dört, Kullanım Şartları'nda beş)
> aynı değişiklikte birlikte işlenir; tek kopyaya işlenmez. Bu belge bir
> hukuk metni kopyası DEĞİLDİR: yalnız taslak ve kanıt taşır, hiçbir metin
> buradan kopyalanıp yayımlanmaz.

**Kelimeler.** *Site yayını*: Android paketinin yayın günündeki site
dağıtımı (`firebase deploy --only hosting`; A + C kararınızla o güne
kilitli, bütün `web/` klasörünü birlikte taşır). *Sunucu dağıtımı*:
Windows'tan `infra/deploy-backend.ps1`. *58*: mobilin bir sonraki paket
numarası. Mobil kod Android 57 derlenene kadar dondurulmuş (Android 57 ile
iOS 57 aynı içerik olmalı), yani uygulama içi metin en erken 58'de değişir.
*(2026-12-21, B1 kararıyla: Android 57 `645c6b2`'den derlenir, depo
ilerleyebilir; uygulama içi metin yine en erken 58'le canlı olur.)*

**Kimlikler.** `U` ile başlayan kimlikler (U17, U32, U35…) uyum kaydının
(`docs/ios-uyum-denetimi.md`) kayıtlarıdır ve orada izlenebilir. Öteki
kimlikler (H01…H19, PP3…PP12, HUKUK-09, IOS-07, IOS-10, PANEL-1) ile
"okuma turu karar N" ve "doğrulayıcı eki" göndermeleri bu oturumun inceleme
çıktısıdır: depoda kaydı yok, yalnız bu belgede geçer. Bu yüzden olgu
taşıyan her cümlenin kanıtı ayrıca dosya:satır olarak verildi; kimlik tek
başına kanıt değildir.

Satır numaraları HEAD `1d517cb`'ye göredir (aksi yazılmadıkça).
**Çalışma ağacı** — başka işlerin commit'lenmemiş değişiklikleri; bir
sonraki site ya da kural dağıtımıyla canlıya çıkarlar:
- şikayet paneli (sunucu + panel dosyaları → E7);
- Firestore kurallarında şikayet oluşturma kuralının sıkılaşması ve yeni
  `reportReviews` bloğu (`infra/firestore.rules` → E7);
- davet sayfasının iPhone dalı ve "Google Play'den indir" etiketleri (→ E1);
- sitenin güvenlik ve önbellek başlıkları (`firebase.json`);
- altı hukuk sayfasında (gizlilik, silme, Koşullar; TR ve EN) iletişim
  e-posta adresinin tıklanabilir bağlantıya çevrilmesi — metin değişmedi,
  tarih satırı ilerlemez;
- iki mağaza belgesindeki "SAHİP KARARI (2026-12-20)" işaretleri. Hangisi
  hangi maddede: `docs/store-privacy-labels.md` :59 → B11, :125 ve :179 →
  E13, :177 → E6; `docs/store-review-notes.md` :136 ve :227 → E6, :327 →
  E5 ve E6, :208 → B11, :238 ve :241 → E4, :273, :284, :299, :302, :305,
  :308 → E11, :310 → E3.

**Her maddede geçerli kural:** onay sürümleri (`kTermsConsentVersion`,
`kAiConsentVersion`) metin değişti diye ARTIRILMAZ; artış, yeni metni hiç
görmemiş mevcut hesaplar adına kabul kaydı yazdırır
(`apps/mobile/lib/core/consent.dart:21-26`). Koşullar'ı değiştiren
maddeler (C1–C4, E3, E5 (a)) için mevcut kullanıcıların yeni metni kabul
edip etmeyeceği ayrı bir sorudur; C4'te soruldu.

---

## Önce bunlar

Sıra (2026-12-07 kararınız): iç test → görsel/metin/video → herkese açık
dış test → App Store. Bugün iOS 57 iç TestFlight'ta. İlk listede dış
testten önce düzelmesi gerekenler var. Ötekilerin site kısmı da (A1, C1,
C2) aynı site yayınıyla gidebilir; App Store'dan önce ise en geç orada
olmalı.

**Herkese açık TestFlight'tan önce**

Bu listedeki maddelerin uygulama içi yarısı (B2'nin tamamı; A4a, B4 ve
C4'ün uygulama kopyaları) yalnız 58'le gelir. Liste olduğu gibi kalırsa
herkese açık dış test iOS 58 ile açılır; 57 ile açılırsa bu yarılar dış
test boyunca eski kalır (karar: E12 soru 3).

1. **B1** — Düzeltmelerin sırası: diğer bütün metin maddelerinin hangi gün canlı olacağı buna bağlı.
2. **E12** — Dış test site yayınından sonraya: Apple belgesine göre dış test için gizlilik politikası adresi gerekli (incelemenin onu okuduğu ölçülmedi) ve canlı metin eski.
3. **B4** — Web politikası başkalarına görünen bilgileri eksik sayıp "yalnızca" diyor. Bu cümle bugün de sitede yayında (17 Ekim metni); site yayını düzeltmezse aynı cümleyi yeniden yayımlar.
4. **B5** — "Ham telefon numaraları saklanmaz" mutlak cümlesi. O da bugün sitede yayında (gizlilik ve Koşullar); site yayını düzeltmezse yeniden yayımlar.
5. **B3** — "1.20.0+54" cümlesi; site yayını günü Android okuru hiç yayınlanmamış bir sürüm numarası okur.
6. **B2** — Dış testçi uygulama içinde Apple ile Giriş'i anmayan politika okur (yalnız 58'le düzelir).
7. **A2, A3** — Dış testçi Apple ile girip hesabını silebilir; sayfa o yolu anlatmıyor.
8. **C4** — Ad ve fotoğraf başkalarına görünüyor, Koşullar'da sıfır tolerans maddesi yok.
9. **E1 (1. aşama), E2** — Davet sayfası ve site iPhone testçisini çıkmaz sokağa götürüyor.
10. **D1** — Site yayınıyla iPhone'daki ortak bağlantısı yolu açılıyor; "yalnız Android" ortak metni o gün yanlışa döner.
11. **E4** — Dış test bilgi formu demo hesap istiyor (Apple belgesine göre; ölçülmedi).
12. **E7, A4a** — Şikayetler bugün yalnız Firebase konsolundan görülebiliyor; üretimde kaç şikayet olduğu sayılmadı. E7 onaylanırsa A4a aynı site yayınında olmak zorunda: panel, hukuk metinlerinin anmadığı ve hesap silmede silinmeyen yeni bir kayıt (inceleme notları) üretmeye başlar.

**App Store'a göndermeden önce (üsttekilere ek, zorunlu)**

1. **A1** — Hesabını silen iPhone abonesi iptal yerini bulamaz; gerçek tahsilat App Store yayınıyla başlar (ucuz, site yayınına alınabilir).
2. **C1** — Koşullar'da iPhone'da iptal yeri ve iade sonucu yok; iade cümlesi sunucu dağıtımından sonra yazılabilir.
3. **C2** — Web Koşullar otomatik yenilemeyi söylemiyor; mağaza kaydındaki Koşullar bağlantısı bu sayfa olacak.
4. **C3** — Apple lisans (EULA) seçimi; konsolda yapılır.
5. **E3** — Tek cihaz kuralı inceleyiciye takılabilir (3.1.2(a)); notlar ve Koşullar buna göre yazılır.
6. **E5** — Şikayete yanıt süresi sözü.
7. **E6** — Kullanıcı içeriği (UGC) beyanı, Play'deki UGC satırı ve yaş anketi.
8. **E13** — App Privacy'de eksik üç veri ve yüz oranlarının paylaşım satırı; form gönderimden önce konsolda doldurulur.
9. **E1 (2. aşama)** — App Store günü değişecek site listesi.
10. **E11** — İnceleme notlarındaki anlatım kararları.

Acelesi olmayanlar (A4b, A4c, B6–B11, C5, E8–E10): B1'de seçilen tek
hukuk değişikliğine girerlerse ayrıca yayın gerektirmez. Girmezlerse
bedeli şu: gizlilik metnine dokunanlar (A4b, B6–B11, E9'un yaş bölümü,
E10 (b)) dört kopyanın tarihi bekçiyle birlikte ilerlemek zorunda olduğu
için (B1) ayrıca bir mobil paket (59) ister; A4c ve E9'un kutu metinleri
zaten yalnız pakettir; C5 yayımlanmaz.

### Verilen kararlar — 2026-12-21 (sahip yetkisiyle)

Sahip 2026-12-21'de "Herkese açık TestFlight'tan önce" listesinin "uygun
olan şekilde" çözülmesini istedi. Uygulanan kural: öneri olan her yerde
öneri seçildi; öneri olmayan ya da önerinin sahibin kendi bilgisini
istediği yerde (A3, A4a'nın ortaklık kaydı) yeni söz doğurmayan ve
davranış değiştirmeyen yol seçildi; E4'te ölçülemeyen önerinin yerine bu
turda ölçülen yol seçildi. Metinler bu değişiklikte depoya işlendi;
**hiçbiri canlı değil** (site kopyaları site yayınıyla, uygulama
kopyaları 58'le).

1. **B1 → (a).** Android 57, `645c6b2`'den derlenir: o commit'in
   `apps/mobile`'ı iOS 57'nin `13ac059`'u ile aynı (`git diff --stat
   13ac059 645c6b2 -- apps/mobile` boş, ölçüldü 2026-12-21). (a)'nın şartı
   ("57, bu değişiklik depoya girmeden derlenir") böylece değişiklik
   depoya girdikten sonra da tutuyor. Windows'un adımları CLAUDE.md §6
   devir notunda (adım 6). Tarihler birlikte ilerledi, hepsi 21 Aralık
   2026: gizlilik dört kopyada, Koşullar beş kopyada, silme sayfası iki
   kopyada.
2. **E12 → (1) evet, (2) (a), (3) (a).** Herkese açık TestFlight ve App
   Store gönderimi site yayınından sonra; kilit erken kırılmaz; herkese
   açık dış test iOS 58 ile açılır (iOS 58 ve Android 58 aynı commit'ten).
3. **B4 → evet**, taslaklar olduğu gibi: web 1a, 1d, §3 ("dosya
   depolama"); uygulamada "Doğum verisi"nin görünürlük cümlesi. Taslakta
   olmayan bir ek: uygulama içi alt işleyici satırına "Cloud Storage" girdi
   — web §3'teki "dosya depolama"nın karşılığı, iki kopya aynı şeyi
   saysın diye. "(açtıysan serin de)" E10'a kadar korundu; doğrulama
   turunda web 1d'ye de girdi (web listesi seriyi saymıyordu, iki kopya
   farklı beyan veriyordu).
4. **B5 → evet; istek kaydı (b), süre ölçüldü: 30 gün.** Ölçüm (salt
   okuma, 2026-12-21): `gcloud logging buckets list --project rhytoai` →
   `_Default` 30 gün (`_Required` 400 gün, kilitli); projede yalnız bu iki
   yönlendirici var ve kimlik sisteminin istek kaydı
   (`identitytoolkit.googleapis.com/requests`) `_Default`'a düşüyor.
   ⚠️ **Taslaktan geniş:** aynı ölçüm, son 30 günün 60 kaydında
   (değerler yazdırılmadan, yalnız alan adları sayılarak) telefon
   numarasının yalnız doğrulama isteğinde değil, telefonu bağlı hesabın
   hesap bilgisi isteklerinde de durduğunu, giriş e-postasının da giriş,
   kayıt ve hesap bilgisi isteklerinde durduğunu gösterdi. Taslağın
   "Doğrulama isteklerinin teknik kayıtları, numara dahil" cümlesi bu
   yüzden "Kimlik doğrulama isteklerinin teknik kayıtları" oldu ve aynı
   cümle e-posta için "Hesap bilgileri" bölümüne de girdi (web TR/EN 1a,
   uygulama TR/EN). Yalnız ölçüleni yazar; günlük kaydı açık kalıyor, hiçbir
   davranış değişmedi. Uygulama içi telefon bölümünde "Sunucularımızda" →
   "Kendi veritabanımızda" ve deneme öneki cümlesi. Koşullar §6 ÜÇ
   kopyada değişti (web TR/EN, md) — uygulama Koşullar'ında telefon
   cümlesi yok. Taslağın "yalnız özeti durur" sözü doğrulama turunda
   "numaranın özeti ve doğrulama denemelerinde ülke kodu ile operatör öneki
   durur" oldu: aynı gün yazılan gizlilik 1e ve `phone_service._maske_kirp`
   öneki de tutuyor, "yalnız" iki hukuk metnini çelişkiye sokuyordu.
5. **B3 → (a)** "1.20.0+53'ten sonraki sürümlerle eklendi", dört kopyada
   ve bekçide (`_GECIS`).
6. **B2 → evet**, web "l) Teknik veriler"e de (siz diliyle).
7. **A2 → evet**, iki silme sayfasında adımların altına. **A3 → (b)**,
   metin değişmez: (a) sizin kendi doğrulama yönteminizi istiyor ve yeni
   bir söz (dönüş) doğuruyor — yetkiyle yazılamaz. Yöntemi söylediğiniz
   gün (a) iki sayfaya ve gizlilik §5'e girer.
8. **C4 → evet; yeniden onay (a)**: istenmez, yeni metin tarihle yürürlüğe
   girer; onay sürümleri artırılmadı. Uygulama kopyası "sen" diliyle.
   Yasaklar listesi (web ve md §3) korundu, eski yaptırım cümlesinin yerine
   taslak paragraf girdi.
9. **E1 (1. aşama) → onay** (çalışma ağacındaki iPhone dalı `645c6b2`'de).
   İsteğe bağlı `web/r/` ayrımı YAPILMADI: "Uygulamada aç"ı App Store
   kimliğinden ayırmak kurulu iPhone'da kodu saydırır — bu D1'in ikinci,
   henüz ölçülmemiş cümlesi. **E2 → (a)**: bağlantı doğunca uygulanır
   (`docs/mac-devir.md` §4 dış test maddesi).
10. **D1 → (a)**, ilk cümle şimdi: `web/ortaklik.html`, `web/en/partners.html`,
    `web/affiliate/ortak.js` dipnotları (önbellek `?v=4`, doğrulama turundan
    sonra `?v=5`); paneldeki
    App Links notuna iPhone yolu "site yayınında açılır, cihazda
    ölçülmedi" diye girdi (`ortaklar.js` `?v=5`). İkinci cümle 4.10
    cihaz ölçümünden sonra (`mac-devir.md` §4.10 yayın günü listesi 2.
    madde). `web/r/`'nin "şimdilik yalnız Android kurulumlarında
    sayılıyor" notu değişmedi: o sayfayı yalnız uygulaması açılmayan
    ziyaretçi görür ve onun için cümle doğru. Panelin dönüşüm notu
    ("atıf yalnız Android kurulumlarında yazılıyor") da kurulum için doğru,
    değişmedi.
11. **E4 → (a) sandbox satın alma** (+ yeni hesabın 3 günlük erişimi
    tabanı). Gerekçe ölçüm (üretim Firestore, salt okuma, 2026-12-21): App
    Store sandbox'ındaki tek abonelik zinciri 2026-12-11 06:52Z ilk alım,
    ardından **24 saat arayla 9 yenileme** (12-12 → 12-20), 12-13'teki
    TRANSFER'den sonra da sürdü; hedef hesabın `private/subscription`'ı
    `active`, `expiresAt` 2026-12-21 06:52Z, `lastEvent RENEWAL`. Yani
    kontrol listesinin istediği "`active` ve `expiresAt` yazdığı ölçüldü"
    bu yol için karşılandı; Apple'ın "birkaç yenilemeden sonra kapanır"
    sözü bu zincirde 9. yenilemeye dek gerçekleşmedi, kaçıncıda kapandığı
    yine bilinmiyor. (b) ölçülmedi, ölçmek RevenueCat panelinde sizin elinizi
    istiyor ve sunucuda promosyona özgü bir olay dalı yok. Notlara "active
    Rytho+" yazılmaz (zincir inceleme sırasında kapanabilir); onun yerine
    `docs/store-review-notes.md`'deki cümle. Tek cihaz kilidi "son giriş
    kazanır" (`backend/core/device.py`): inceleyici girince cihazı
    kendiliğinden devralır; inceleme boyunca demo hesaba başka cihazdan
    girilmez (kontrol listesindeki madde).
12. **E7 → (1) evet; (3) (a), ölçüldü.** Firestore emülatöründe (v1.22.0,
    `tools/sikayet_kural_deneme.py`, uygulamanın `safety.dart` yazımının
    birebir taklidi): **yeni kural 11/11** — uygulamanın gerçek yazımı
    kabul; altıncı alan, istemci saati, başkasının `reporterId`'si, `/`
    içeren ve 129 karakterlik hedef, `post` türü, oturumsuz yazım red;
    şikayet okuma ve `reportReviews` okuma/yazma red. **Canlıdaki eski
    kural (`2d0bfeb`) 7/11**: yeni kuralın reddettiği dört bozuk belgeyi
    (altıncı alan, istemci saati, `/`, 129 karakter) kabul ediyor. Gerçek
    yazımı ikisi de kabul ediyor → kural dağıtımından sonra 53 ve 57
    şikayet göndermeye devam eder. Emülatör üretim değil: dağıtımdan sonra
    cihazda bir "Şikayet et" denemesi yine yapılır. **A4a → evet; ortaklık
    kaydı (a)**: saklanır, "mali kayıt" diye yazıldı. (a) davranış
    değiştirmiyor (kayıt bugün de silinmiyor, artık yazılı); (b) ortağa
    ödemeyi keserdi — para kararı, yetkiyle verilmedi. Sunucu:
    `account_service.py` baş notu ve `_SAKLANAN_KOLEKSIYONLAR` (`reports`,
    `reportReviews`, `partnerQualifications`). **A4c da girdi.** Yetki
    listesinde değildi (yukarıda "acelesi olmayanlar" arasında); gerekçe:
    A4a şikayetin iki yönünü ve ortaklık kaydını silme sayfasına yazdırınca
    uygulamanın silme ekranı (`deleteAccountKeeps` TR/EN) aynı kayıtları
    eksik sayacaktı. **Sahip 2026-12-21'de onayladı** ("ideal olan
    şekliyle").

**Doğrulama turu (2026-12-21, bağımsız 8 ajan, bulgular ayrıca
çürütülmeye çalışıldı; 36 bulgudan 30'u doğrulandı).** Yukarıdaki
kararların metninde yapılan düzeltmeler — hepsi aynı kararların içinde,
yeni bir söz doğurmadan ya da fazla olan bir sözü geri çekerek:

- **Kod (silme açığı):** okumayı ARKADAŞ açtıysa çift önbelleğinin
  (eksenler, ilişki/ikili okuma, çift transiti) sahibi arkadaştı ve hesap
  silme ona girmiyordu — silinen kişinin haritasından türetilmiş veri ve
  adını taşıyan okuma 30 güne kadar kalıyordu, metin ise silmede kalanları
  tek tek sayıp bunu saymıyordu. Metin değil kod düzeltildi
  (`synastry_service.cift_onbellegini_dusur`, bekçisi
  `test_arkadasin_cift_onbellegi_silinen_kisiyi_tasimaz`, mutasyonla
  kızardığı ölçüldü). Backend deploy'uyla canlı. İkinci doğrulama turu
  ilk sürümde üç açık buldu ve üçü de kapandı (her biri mutasyonla
  kızarıyor): gün aralığı −1…+1 yaşayan T−2 kaydını kaçırıyordu (artık
  −2…+1); yer tutucunun sahibi arkadaş yazılıyordu ve kayıtları silmenin
  fiziksel silme adımından kaçırıyordu (artık silinen kişi); rapor
  yazılamayanı da "düşürüldü" sayıyordu.
- **A2:** taslağın "Bu onayı kapatırsanız hesabınız silinmez" cümlesi
  düştü: Apple sayfası kapatma'yı `unknown` (1000) olarak da döndürebiliyor
  ve kod o durumda silmeyi sürdürüyor (`delete_account.dart`; uygulamanın
  kendi uyarısı bu yüzden bilerek söz vermiyor). "iPhone'da" → "iPhone ya
  da iPad'de".
- **B4:** görünürlük cümlesine üçüncü yol girdi: arkadaş sohbette Rytho'ya
  sizinle ilgili soru sorduğunda da (`chat.py` arkadaş fısıltısı) haritadan
  hesaplanan eksenler yapay zekaya gidiyor ve cevap ona gösteriliyor.
  Dört kopyada.
- **B5:** (1) "geri döndürülemez özet" sıfatı dört kopyada düştü — özet
  tuzsuz SHA-256 ve telefon numarası uzayı küçük, yani taranabilir; söz
  fazlaydı. Rehber özetlerinin cümlesi de aynı sıfatı taşıyordu, o da
  düştü. (2) Web 1e "Ne" satırı numaranın kendisini ve deneme önekini de
  sayıyor. (3) Günlüklerin hesap silindikten sonra da 30 gün kaldığı
  gizlilik §4/§5'e, iki silme sayfasına ve uygulamanın Saklama süresi
  bölümüne girdi — 1a/1e'de 30 gün yazarken silme bölümleri "kalıcı olarak
  kaldırılır" diyordu. (4) Telefon doğrulama ekranındaki "numaran hiçbir
  zaman açık şekilde saklanmaz ve kimseyle paylaşılmaz" (`phoneVerifyBody`,
  B5'in düzelttiği mutlak cümlenin aynı sınıfı) "kendi veritabanımızda
  numaranın kendisi değil özeti tutulur; numaran başka kullanıcılara
  gösterilmez" oldu. (5) Koşullar §6 yukarıda (madde 4).
- **A4a:** satın alma kaydının "ürün, tutar ve tarihten ibarettir" sözü
  `billing.py`'nin yazdığı alanlarla çelişiyordu (hesap kimliği, mağaza,
  para birimi, ülke, işlem türü, iptal nedeni, ortak kimliği…); dört
  kopyada "işlem bilgileridir (… gibi)" oldu.
- **D1:** pano dipnotu bilgisayarı da "App Store'da yok" gerekçesine
  bağlıyordu; bilgisayar ayrı cümleye, kendi gerekçesine (kurulum
  yönlendirmesi taşımaz) taşındı (`ortak.js` `?v=5`).
- **Bekçiler:** saklanan beş koleksiyonun metin kopyalarında adıyla
  geçmesi, Koşullar'ın sıfır tolerans maddesi ve beş Koşullar / iki silme
  sayfası tarihinin eşitliği, mutlak telefon cümlesinin geri gelmemesi,
  deneme önekinin kırpılması ve `build-ipa.sh` tabanının geçiş cümlesine
  bağlılığı artık testli (`test_gizlilik_kopyalari.py`,
  `test_honesty.py`, `test_account_deletion.py`, `test_build_ipa.py`).

Doğrulama turlarının bulduğu ve sahibin 2026-12-21'de "ideal olan
şekliyle" onayladığı üç iş (hepsi bu depoda; kod backend deploy'uyla,
metin 58'le canlı):

- **Uygulama Koşullar'ına iki yasak girdi** (TR/EN "Davranış
  kuralları"): tepki bombardımanıyla taciz ve başkalarının kişisel
  verisini izinsiz kullanmak — web/md §3'te vardı, uygulamada kabul edilen
  şartlarda yoktu. Bekçi `test_honesty.py`
  `test_bes_kopya_da_iki_yasagi_tasir`. Tarih zaten 21 Aralık.
- **Eski arkadaşın çift kaydı artık silmede bulunuyor.** Her arkadaş
  çifti kaydı iki uid'i `pairUids` alanında taşıyor; hesap silme
  `array_contains` ile karşı tarafın açtığı kayıtları da siliyor —
  silmeden önce engellenen ya da çıkarılan kişininkiler dahil. Sınır:
  bu alandan ÖNCE yazılmış eski arkadaş kaydı TTL'iyle (en çok 30 gün)
  düşer; ona ulaşan yol yok.
- **"Sende" etiketi düzeldi (önceden vardı).** Eksen ve çift transiti
  anahtarı artık kişiye özel (yönlü): her arkadaş kendi natalini "sende"
  görüyor. İlişki ve ikili okuma bilerek ORTAK kaldı — ikisi de iki adı
  açıkça taşıyor. Bedel: eksen hesabı çift başına iki kez (LLM'siz,
  efemeris); öğle bildirimi yalnız kişinin KENDİ açtığı çift ölçümünü
  anabilir.
- Bu iş sırasında testin yakaladığı bir kusur: `core/cache.py` içinde
  `set` adı modülün kendi işlevi; ilk yazılan `set(...)` her çift
  yazımını sessizce düşürürdü. Düzeltildi, bekçili.

**Dördüncü soru** (tanıtım satış ekranı kaydın ilk günü açılmıyor,
`a4ca44d`'nin yan etkisi): sahip 2026-12-21 "Kalsın böyle. Şimdilik." —
davranış değişmedi.

**Bu kararların dışında kalan her şey açık:** "App Store'a göndermeden
önce" listesinin on maddesi ve acelesi olmayanlar (A4b, B6–B11, C5,
E8–E10). Bu değişikliğe girmedikleri için gizlilik metnine dokunanlar 59
ister (B1 eki).

---

## A) Hesap silme sayfası

### A1 · Abonelik iptali yalnız Google Play'de anlatılıyor
*(H01 · PP3 · HUKUK-09 · U35)*

**Sorun.** Web silme sayfası "aboneliği Google Play aboneliklerinden iptal
edin" diyor (`web/legal/hesap-silme.html:55-57`;
`web/en/legal/delete-account.html:54-56`). iPhone abonesi aboneliği orada
bulamaz; hesap silmek Apple tahsilatını durdurmaz. Uygulamanın kendi silme
ekranı zaten mağazadan bağımsız (`app_tr.arb:695`), Koşullar iki mağazayı
anıyor (`web/legal/kullanim.html:78-79`).

**Öneri.** Cümle iki mağazayı ve uygulamanın zaten açtığı iki adresi taşısın
(`subscription_screen.dart:67-68`, `:77`); tarih satırı ilerlesin. Menü
adları cihazda doğrulanmadı: yayından önce bir iPhone'da ve bir Android'de
bakılır.

> **TR:** Mağaza aboneliğiniz varsa onu ayrıca, satın aldığınız mağazada iptal etmelisiniz — hesap silmek mağaza tahsilatını durdurmaz. iPhone ve iPad'de: Ayarlar → [adınız] → Abonelikler ya da apps.apple.com/account/subscriptions. Android'de: Google Play Store → profil → Ödemeler ve abonelikler → Abonelikler ya da play.google.com/store/account/subscriptions.
>
> **EN:** If you have a store subscription, cancel it separately in the store you bought it from — deleting the account does not stop store billing. On iPhone and iPad: Settings → [your name] → Subscriptions, or apps.apple.com/account/subscriptions. On Android: Google Play Store → profile → Payments & subscriptions → Subscriptions, or play.google.com/store/account/subscriptions.

**Değişecek:** `web/legal/hesap-silme.html`, `web/en/legal/delete-account.html`
(uygulama ekranı değişmez). **Canlı:** site yayını (erken dar yayın seçeneği → E12).

### A2 · iPhone'da Apple onay adımı sayfada yok
*(H06 · U35 isteğe bağlı kısım)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** evet (madde 7) — "Verilen kararlar". Taslağın "Bu onayı kapatırsanız hesabınız silinmez" cümlesi doğrulama turunda düştü (kod 1000'de silmeyi sürdürüyor).

**Sorun.** Apple ile giriş yapmış hesapta uygulama silmeden önce Apple'ın
kendi onay sayfasını açıyor; sayfa kapatılırsa silme durur
(`core/auth_service.dart:216-317`, `delete_account.dart:123`; uygulamadaki
uyarı `app_tr.arb:701`). Web sayfası Apple ile Giriş'i hiç anmıyor
(`hesap-silme.html:40-46`).

**Öneri.** Uygulamadaki uyarının karşılığı adımların altına girsin.

> **TR:** iPhone'da Apple ile giriş yaptıysanız, silmeden önce Apple kendi sayfasında bir onay ister; bu, Rytho'nun Apple ile Giriş yetkisini kaldırmak içindir. Bu onayı kapatırsanız hesabınız silinmez. Silmeden sonra Rytho, Ayarlar → [adınız] → Oturum Açma ve Güvenlik → Apple ile Giriş listesinde hâlâ görünüyorsa oradan kaldırabilirsiniz.
>
> **EN:** If you signed in with Apple on iPhone, Apple asks you to confirm on its own page before deletion; this removes Rytho's Sign in with Apple access. If you close that page, your account is not deleted. If Rytho still appears under Settings → [your name] → Sign-In & Security → Sign in with Apple afterwards, you can remove it there.

**Değişecek:** iki web silme sayfası. **Canlı:** site yayını.

### A3 · E-postasını gizleyen kullanıcı için "erişemiyorum" yolu
*(PP11 · H06)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (b), metin değişmez (madde 7) — "Verilen kararlar".

**Sorun.** Sayfa "uygulamaya erişemiyorsanız kayıtlı e-posta adresinizden
yazın" diyor (`hesap-silme.html:71-76`). Apple ile girişte e-postasını
gizleyen kullanıcının kayıtlı adresi Apple'ın aktarıcı adresi; oradan
kendiliğinden yazıp yazamayacağı ve sizin hangi kanıtı kabul edeceğiniz
ölçülmedi (`docs/ios-uyum-denetimi.md` U22 Ek).

**Öneri.** (a) Doğrulama yönteminizi bir cümleyle siz belirleyin, metin onu
anlatır **[öneri]**; (b) metin değişmez, bu kullanıcılar uygulama içinden
silmeye yönlendirilir.

> **TR (a):** Apple ile girişte e-postanızı gizlediyseniz kayıtlı adresiniz Apple'ın aktarıcı adresidir. Bu durumda herhangi bir adresinizden yazın ve uygulamadaki kullanıcı adınızı belirtin; kimliğinizi doğrulamak için size dönüş yaparız. — **yeni söz** (dönüş ve doğrulama)
>
> **EN (a):** If you hid your e-mail when signing in with Apple, your registered address is Apple's relay address. In that case, write from any address and include your username in the app; we will reply to verify your identity. — **new commitment**

**Değişecek:** iki web silme sayfası (gizlilik §5'teki aynı cümle de).
**Canlı:** site yayını.

### A4 · Silinmeyen ve geciken kayıtlar eksik sayılıyor — üç ayrı karar
*(doğrulayıcı ekleri: silme-şikayet ve silme-6-saat · H17 4. alt madde)*

Üç ayrı konu; her biri ayrı onaylanır (A4a, A4b, A4c).

#### A4a · Saklanan şikayet kayıtları, inceleme notları ve ortaklık ödülü kaydı

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** evet; ortaklık kaydı (a) (madde 12) — "Verilen kararlar".

**Sorun.** (1) Silme sayfası "üç kayıt saklanır" diye kapalı bir liste
veriyor ve yalnız *gönderdiğiniz* şikayetleri sayıyor
(`hesap-silme.html:59-69`); sizin *hakkınızda* yapılmış şikayetler de
silinmiyor. Silme akışı (`backend/services/account_service.py:295-360`)
`reports`'a hiç dokunmuyor; dosyanın baş notu bunu bilinçli istisna
olarak yazıyor (`:12-15`) ama `reports` `:71`'deki bilerek saklananlar
listesinde (`revenueEvents`, `adminAudit`) yok. (2) Bu turda depoya
yazılan panel her şikayetin durumunu ve yönetici notunu ayrı bir kayıtta
tutuyor (`reportReviews`, `admin_service.py` `reports_update`, çalışma
ağacı). Silme akışı ona da hiç dokunmuyor ve o da `:71` listesinde yok:
bilinçli bir saklama değil, açık kalmış bir boşluk. Saklamayı
onaylarsanız iki koleksiyon `:71` listesine ve `:12-15` notuna eklenir
(sunucu işi). (3) Bir ortak bağlantısıyla abone olan kişinin ödül kaydı
(`partnerQualifications/{uid}`: ortak, kod, ürün, satın alma tarihi, ödül
tutarı; `backend/services/partner_service.py:14-16`, `:483`) hesap
silmede silinmiyor; `account_service.py`'de adı hiç geçmiyor. Kayıt
ortağa ödemenin dayanağı: olgunlaşma işi (`partner_service.py:649`
`mature_qualifications`, sorgu `:678`) ve ortağın panosundaki hakediş
tutarı ile bekleyen/kesinleşen sayıları (`:1036-1050`) bu kayıttan
okunuyor.

**Öneri.** Liste genişlesin; saklama süresi yazılmaz (bugün süreleri yok —
süre koymak isterseniz ayrıca söyleyin). Ortaklık kaydı için iki yol:
(a) saklanır ve listeye "mali kayıt" olarak girer; (b) silme akışına
eklenir — bedeli: olgunlaşmamış ödül hiç kesinleşmez, ortağın panosundaki
sayılar ve hakediş tutarı düşer. Ortağa ödemeyi etkilediği için öneri yok, karar sizin.

> **TR:** (silme sayfası, liste) Gönderdiğiniz ve hakkınızda yapılmış şikayet kayıtları ile bunların inceleme notları — başkalarının güvenliğiyle ilgilidir. [(a) seçilirse:] Bir ortak bağlantısıyla abone olduysanız ortağa ödenecek ödülün kaydı — mali kayıttır. (listenin girişi, sayı yerine) Şu kayıtlar bilerek saklanır ve bunu burada açıkça yazıyoruz:
>
> **EN:** Reports you filed or that were filed about you, and their review notes — they concern the safety of other people. [If (a):] If you subscribed through a partner link, the record of the reward owed to that partner — it is a financial record. / The following records are kept on purpose, and we say so here:

**Değişecek:** iki web silme sayfası; web gizlilik TR/EN §4–§5;
`legal_texts.dart` saklama bölümü (TR `:334-339`); sunucu:
`account_service.py` `:12-15` ve `:71` (saklama onaylanırsa), (b)'de
silme akışı. **Canlı:** site yayını (E7 paneli ile aynı gün) + 58; sunucu
kısmı sunucu dağıtımıyla; gizlilik tarihi → B1. **E7 onaylanırsa A4a
aynı site yayınında olmak zorunda.**

#### A4b · Silme "anında" değil: arkadaşın açtığı okumaların önbelleği

**Sorun.** Silme sayfası "Silme işlemi anında ve kalıcıdır" diyor
(`hesap-silme.html:47`). Silme yalnız sahibi silinen kişi olan önbellek
kayıtlarını siliyor (`account_service.py:231-256`, `ownerUid == uid`).
Arkadaşın açtığı ve sahibi o arkadaş olan kayıtlar, silinen kişinin
adını içerebilen okuma metnini ya da haritasından hesaplanmış açıları
taşıyor ve süresi dolana kadar duruyor: ikili günlük okuma 24 saat
(`report_service.py:455-460`), ikili transitler 36 saat
(`synastry_service.py:343`, `:407`), ilişki eksenleri 30 gün
(`synastry_service.py:299-307`), ilişki okuması 30 gün
(`report_service.py:511`, `:543-550`). Bu kayıtların anahtarı çift için
simetrik (`synastry_service.py:248`; ilişki eksenleri `:299`, ikili
transitler `:372`, ilişki okuması `report_service.py:511` ve ikili okuma
`api/reports.py:590-591` + `report_service.py:378` bu çift anahtarını
taşıyor): çiftin tek kaydı var ve sahibi onu üreten kişi (ikili okumada
"isteyen taraf yazılır", `report_service.py:455`; önbellekten okuma sahibi
değiştirmez, `core/cache.py:147-169` yalnız yazımda). Üreten silinen
kişiyse kayıt siliniyor, arkadaşsa kalıyor. Arkadaşlık bağı silindiği için bu kayıtlar
ekrandan açılamıyor (`api/reports.py:556`, `:656` arkadaşlık kapısı) ama
veritabanında duruyor; süresi dolan kaydı TTL politikası siler
(`docs/konsol-gorevleri.md:583`; ne kadar sonra sildiği ölçülmedi).

Politikadaki "yalnız arkadaşlarınızın sohbetinde önbellekte kalmış adınız
ve burcunuz en geç 6 saat içinde düşer" parantezi (`gizlilik.html:256-258`,
EN `privacy.html:267`, `legal_texts.dart:310`, EN `:723`) yapay zekaya
YENİ GÖNDERİM hakkında ve o kapsamda doğru: sohbet çevresi önbelleği
silmede düşürülüyor (`account_service.py:186-195`), 6 saat yalnız başka
sunucu kopyalarının belleğinde kalan sınır (`circle_context.py:30`,
`:44-50`). Yani o cümle değişmez; eksik olan, silme sayfasının "anında"
sözü ve politikanın §5'teki "kalıcı olarak kaldırılır" cümlesi
(`gizlilik.html:306-308`, EN `privacy.html:319`).

**Seçenekler.** (a) Kod: bu kayıtlar hesap silmede de silinir (sunucu işi,
tasarlanmadı); yapılırsa "anında" sözü kalabilir. (b) Metin ölçülene iner
**[öneri: (b) şimdi; (a) ayrıca kararınızla]**.

> **TR (b):** (silme sayfası, ilk paragrafın sonu; gizlilik §5'e de) Arkadaşlarınızın açtığı ilişki ve ikili okumaların önbelleğinde adınız ve haritanızdan hesaplanmış bilgiler kalabilir; bunlar ekrandan açılamaz ve en geç 30 gün içinde süresi dolar.
>
> **EN (b):** Cached relationship and pair readings that your friends opened may still hold your name and information calculated from your chart; they cannot be opened in the app and expire within 30 days at most.

**Değişecek:** iki web silme sayfası; web gizlilik TR/EN §5; `legal_texts.dart`
saklama bölümü TR/EN; (a)'da sunucu. **Canlı:** site yayını + 58;
gizlilik tarihi → B1.

#### A4c · Uygulamanın silme ekranı denetim izini saymıyor

> ✅ **Karar 2026-12-21 (sahip):** evet — yetki listesinde değildi, uygulandıktan sonra sahip onayladı (madde 12).

**Sorun.** Uygulamanın silme ekranı "İkisi bilerek kalır" deyip denetim
izini saymıyor (`app_tr.arb:694`, EN `app_en.arb:683`); web silme sayfası
ve uygulama içi politika denetim izini sayıyor (`hesap-silme.html:59-69`;
`legal_texts.dart:334-339`). Taslak web ile aynı kalemleri sayar; A4a'da
karar verilen kalemler buraya da girer.

> **TR:** Şunlar bilerek kalır: satın alma ve iade kayıtların (mali belge, beş yıl), yöneticinin hesabın üzerindeki işlemlerinin denetim izi ve gönderdiğin ya da hakkında yapılmış şikayet kayıtları ile bunların inceleme notları[; A4a (a) seçilirse: bir ortak bağlantısıyla abone olduysan ortağa ödenecek ödülün kaydı].
>
> **EN:** These stay on purpose: your purchase and refund records (financial documents, five years), the audit trail of admin actions on your account, and reports you filed or that were filed about you, with their review notes[; if A4a (a): if you subscribed through a partner link, the record of the reward owed to that partner].

**Değişecek:** `app_tr.arb` / `app_en.arb` `deleteAccountKeeps`. A4a
reddedilirse taslak yalnız denetim izini ekler. **Canlı:** 58.

---

## B) Gizlilik politikası

### B1 · Düzeltmelerin sırası: 57'yi bozmadan nasıl?
*(H04)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (a); Android 57 `645c6b2`'den (madde 1) — "Verilen kararlar".

**Sorun.** Gizlilik politikasının dört kopyasının tarihi bir bekçiyle
birbirine bağlı (`backend/tests/test_gizlilik_kopyalari.py:244-261`): web
gizlilik metnine dokunan her düzeltme uygulama içindeki iki tarih sabitini
de değiştirir (`legal_texts.dart:35-36`), yani mobil paketi değiştirir.
Bugün Android 57 = iOS 57 (`git diff --stat 13ac059 HEAD -- apps/mobile`
boş). Koşullar ve silme sayfası tarihleri hiçbir bekçiye bağlı değil.

**Seçenekler.**
- **(a) [öneri]** Android 57 bugünkü içerikle derlenir; ARDINDAN bütün hukuk düzeltmeleri tek değişiklikte dört (Koşullar'da beş) kopyaya işlenir, tarihler birlikte ilerler. Site kopyaları Android yayın günündeki site yayınıyla, uygulama kopyaları 58'le canlı olur. Bedeli: 58'e kadar uygulama içi metin (23 Ekim) web metninden eski kalır, canlıda iki tarih yan yana durur. Şartı: Windows 57'yi bu değişiklik depoya girmeden derler (devir notundaki boş-fark kontrolü bunu yakalar).
- **(b)** Android 57 hiç çıkmaz; Android 58 bu değişiklikten derlenir, iOS 58 aynı değişiklikten. Bedeli: Android yayını metin onayına bağlanır.
- **(c)** Android 57 ve site yayını bugünkü metinle çıkar, düzeltmeler sonraki ayrı bir site yayınına kalır. Bedeli: B4 ve B5'teki yanlış cümleler bugün de canlıda (17 Ekim metni, `e8cc253`: `gizlilik.html:88`, `:97`; `kullanim.html:101`); Android günündeki site yayını onları düzeltmeden yeniden yayımlar ve bir sonraki site yayınına kadar kalırlar.

**Ek: (a)'ya girmeyen madde 59 ister.** (a)'nın tek hukuk değişikliğine
girmeyen ve gizlilik metnine dokunan her madde, tarih bekçisi yüzünden
ayrıca bir mobil paket (59) ister: web kopyası tek başına değişse bile
uygulama içi tarih sabiti onunla birlikte ilerlemek zorunda. Koşullar'ın ya
da silme sayfasının yalnız site kopyasına dokunan madde bunu istemez
(o tarihler bekçiye bağlı değil); uygulama içi kopyası değişen her madde
ise zaten bir paket ister.

**Değişecek / Canlı:** karar maddesi; metin yok.

### B2 · Uygulama içi politika Apple ile Giriş'i ve iPhone'un reklam kimliğini anmıyor
*(H07 · PP5 · U28)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** evet, web "l)" dahil (madde 6) — "Verilen kararlar".

**Sorun.** Uygulama içi "Hesap bilgileri" yalnız "Google ile veya e-posta
ile giriş" diyor (`legal_texts.dart:59`; EN `:465`); web kopyası Apple'ı
anıyor (`gizlilik.html:51-52`). Reklam kimliği güvencesi yalnız Android
diliyle (`legal_texts.dart:167-170`; EN `:591-594`). iPhone tarafı ölçülü:
paket reklam kimliği desteği olmadan derleniyor (`ios/Podfile:31`), izleme
izni anahtarı yok (`Info.plist`'te 0).

**Öneri.** İki cümle uygulama içinde değişsin. Web hiç reklam kimliği
cümlesi taşımıyor; aynı cümle web'in "l) Teknik veriler" bölümüne de
girsin **[öneri: evet]**.

> **TR:** Google, Apple ya da e-posta ile giriş yaptığında adın, e-posta adresin ve varsa profil fotoğrafın işlenir. / Uygulama reklam göstermez ve cihazının reklam kimliğini (Android'de Advertising ID, iPhone ve iPad'de IDFA) KULLANMAZ: Android'de bu izin uygulama paketinden çıkarıldı, iPhone ve iPad sürümü reklam kimliği desteği olmadan derlenir ve izleme izni istemez; olaylar yalnızca uygulama kurulumuna özel bir kimlikle eşlenir.
>
> **EN:** When you sign in with Google, Apple or e-mail we process your name, e-mail address and profile photo if you have one. / The app shows no ads and does NOT use your device's advertising identifier (Advertising ID on Android, IDFA on iPhone and iPad): on Android that permission was removed from the app package; the iPhone and iPad version is built without advertising-identifier support and never asks for tracking permission; events are tied only to an identifier specific to your app installation.

**Değişecek:** `legal_texts.dart` TR/EN; isteğe bağlı web gizlilik TR/EN
"l)". **Canlı:** 58; web kısmı site yayını (B1).

### B3 · "1.20.0+54 sürümüyle eklendi" cümlesi
*(H10 · PP10)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (a) (madde 5) — "Verilen kararlar".

**Sorun.** Dört kopya "Bu ayrı kutu 1.20.0+54 sürümüyle eklendi" diyor
(`gizlilik.html:223-226`, `privacy.html:231-233`, `legal_texts.dart:282-284`
ve `:694-696`). iOS'ta doğru (kutulu ilk iOS paketi 54); Android'de 54 hiç
yayınlanmadı. Cümle sizin birebir metniniz ve bekçide çivili
(`test_gizlilik_kopyalari.py` `_GECIS`; aynı değişiklikte güncellenir).

**Seçenekler.** (a) iki platformda da doğru kalan sınır: "53'ten sonraki
sürümler" (53 = son kutusuz Android paketi, canlıda) **[öneri]**; (b)
platform başına numara — Android numarası B1'e göre 57 ya da 58 olacağı için
yeniden bayatlayabilir.

> **TR (a):** Bu ayrı kutu 1.20.0+53'ten sonraki sürümlerle eklendi. Daha önce kurulumu tamamlayan hesaplar, Gemini aktarımını anlatan önceki Gizlilik Politikası'nı kabul ederek devam etti.
>
> **EN (a):** This separate checkbox was added in the versions after 1.20.0+53. Accounts that completed setup earlier continued by accepting the previous Privacy Policy, which described the transfer to Gemini.

**Değişecek:** dört kopya + bekçideki `_GECIS`. **Canlı:** site yayını + 58 (B1).

### B4 · Başkalarına görünen bilgiler eksik ve "yalnızca" diye kesin
*(H02)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** evet (madde 3) — "Verilen kararlar". Doğrulama turunda düzeltildi — "Verilen kararlar" sonundaki liste.

**Sorun.** Web 1d "diğer kullanıcılara yalnızca yukarıdaki sınırlı bilgiler
görünür" diyor; görünen adı, profil fotoğrafını, güneş burcunu saymıyor
(`gizlilik.html:83-92`). Arkadaş kartı bunları taşıyor (`friends.dart:194-205`)
ve kart, kullanıcı adınızı bilen girişli her kullanıcıya açık
(`firestore.rules:369`, `:386`); rehber eşleşmesi de fotoğrafı gösteriyor
(`features/friends/contacts_screen.dart:322`). Uygulamada yüklenen fotoğraf (Cloud Storage)
web 1a'da ve alt işleyici satırında yok (`gizlilik.html:265-266`); uygulama
içi kopya yüklemeyi anlatıyor (`legal_texts.dart:62-68`) ama görünürlüğü
yalnız arkadaşa bağlıyor ve fotoğrafı saymıyor (`:96-97`, EN `:502-503`).
Bu "yalnızca" cümlesi bugün de sitede yayında (`e8cc253`
`gizlilik.html:88`).

Taslağın eski "Doğum veriniz hiçbir kullanıcıya görünmez" cümlesi de
fazla kesindi: ham tarih, saat ve yer görünmüyor, ama arkadaşınız sizinle
ilişki ya da ikili okuması açınca sunucu sizin doğum verinizle haritanızı
hesaplıyor (`synastry_service.py:239-251`), ekranda iki harita
arasındaki açılar dereceleriyle görünüyor
(`features/friends/relationship_screen.dart:483-484`) ve yapay zeka
yorumu bunlardan üretiliyor. Bu okumalar yalnız arkadaşa açık
(`api/reports.py:556`, `:656`).

> **TR:** (1a'ya) Profil fotoğrafınızı uygulamada değiştirirseniz seçtiğiniz fotoğraf bulut depolamamıza (Google Cloud Storage) yüklenir ve profil kartınızda görünür; fotoğrafı istediğiniz an değiştirebilir, hesabınızı silerek kaldırabilirsiniz. (1d Ne) Görünen adınız, kullanıcı adınız, profil fotoğrafınız, güneş burcunuz, günlük seri sayınız, arkadaşlık ilişkileriniz ve kapalı bir kümeden seçilen hazır tepkiler. (1d Neden, "yalnızca" cümlesinin yerine) Görünen adınız, kullanıcı adınız, profil fotoğrafınız ve güneş burcunuz; sizi kullanıcı adınızla bulan, arkadaş listesinde gören ya da rehber eşleşmesinde karşısına çıktığınız kullanıcılara görünür. Doğum tarihiniz, saatiniz ve yeriniz hiçbir kullanıcıya görünmez; bir arkadaşınız sizinle ilişki ya da ikili okuması açarsa, haritanızdan hesaplanan bilgiler (örneğin iki harita arasındaki açılar) ve bunlardan üretilen yorum ona gösterilir. (§3) Google Firebase (kimlik doğrulama, veritabanı, dosya depolama, bildirim, analitik, çökme raporları).
>
> **EN:** If you change your profile photo in the app, the photo you pick is uploaded to our cloud storage (Google Cloud Storage) and appears on your profile card; you can change it at any time or remove it by deleting your account. / What: your display name, username, profile photo, sun sign, daily streak count, friend relationships, and reactions chosen from a fixed closed set. / Your display name, username, profile photo and sun sign are visible to users who find you by username, see you in a friends list or are shown you in a contact match. Your birth date, time and place are never visible to other users; if a friend opens a relationship or pair reading with you, information calculated from your chart (for example the aspects between the two charts) and the reading produced from it are shown to them. / Google Firebase (authentication, database, file storage, notifications, analytics, crash reports).

Uygulama içi kopya ("Doğum verisi" bölümü, `legal_texts.dart:96-97`;
EN `:502-503`; "açtıysan serin" kısmı E10 kararına bağlı):

> **TR:** Adın, kullanıcı adın, profil fotoğrafın ve güneş burcun (açtıysan serin de) seni kullanıcı adınla bulan, arkadaş listesinde gören ya da rehber eşleşmesinde karşısına çıktığın kullanıcılara görünür. Doğum tarihin, saatin ve yerin hiçbir kullanıcıya görünmez; bir arkadaşın seninle ilişki ya da ikili okuması açarsa, haritandan hesaplanan bilgiler (örneğin iki harita arasındaki açılar) ve bunlardan üretilen yorum ona gösterilir.
>
> **EN:** Your name, username, profile photo and sun sign (and your streak, if you enable it) are visible to users who find you by username, see you in a friends list or are shown you in a contact match. Your birth date, time and place are never visible to other users; if a friend opens a relationship or pair reading with you, information calculated from your chart (for example the aspects between the two charts) and the reading produced from it are shown to them.

**Değişecek:** web gizlilik TR/EN (1a, 1d, §3); `legal_texts.dart` "Doğum
verisi" bölümündeki görünürlük cümlesi TR/EN (seri cümlesi E10 kararına
bağlı). **Canlı:** site yayını + 58.

### B5 · "Ham telefon numaraları saklanmaz" mutlak cümlesi
*(H03)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** evet; (b), 30 gün ölçüldü, cümle ölçülen içeriğe genişletildi (madde 4) — "Verilen kararlar". Doğrulama turunda düzeltildi — "Verilen kararlar" sonundaki liste.

**Sorun.** Web politikası ve Koşullar "ham telefon numaraları saklanmaz"
diyor (`gizlilik.html:100`; `kullanim.html:101`; `terms.html:99`;
`docs/legal/kullanim-sartlari.md:63-64`). Cümle bugün de sitede yayında
(`e8cc253`: `gizlilik.html:97`, `kullanim.html:101`; EN `privacy.html:98`,
`terms.html:99`). Oysa numara kimlik sağlayıcısında
(Firebase Authentication) hesaba bağlanıyor — uygulama içi metin bunu
söylüyor (`legal_texts.dart:72-76`); doğrulama denemelerinde de ülke kodu ve
operatör öneki tutuluyor (`phone_service.py:149-153`). Ayrıca kimlik
sisteminin istek kaydı açık ve 2026-12-07 ölçümünde numara o kayıtta açık
duruyordu (CLAUDE.md §7); kaydın saklama süresi ölçülmedi.

**Öneri.** Kimlik sağlayıcısı kısmı kesin, hemen düzelsin. İstek kaydı:
(a) kayıt kapatılır — bedeli: 2026-12-07'deki telefon teşhisini mümkün
kılan yol gider; (b) kayıt açık kalır, süre ölçülüp metne eklenir
**[öneri]** — süre ölçülmeden metne yazılmaz.

> **TR:** (1e Neden) Telefonunuzu doğrularsanız numaranız kimlik sağlayıcımızda (Firebase Authentication) hesabınıza bağlanır. Kendi veritabanımızda numaranın kendisi değil, geri döndürülemez özeti (SHA-256) ve doğrulama denemelerinde yalnız ülke kodu ile operatör öneki tutulur; rehber özetleri yalnızca eşleşme anında geçici olarak işlenir, kaydedilmez. [(b) seçilirse:] Doğrulama isteklerinin teknik kayıtları, numara dahil, Google Cloud günlüklerinde [ölçülecek süre] tutulur. (Koşullar §6) telefon numaranız kendi veritabanımızda saklanmaz, yalnız özeti durur (ayrıntı Gizlilik Politikası'nda)
>
> **EN:** If you verify your phone, the number is linked to your account by our identity provider (Firebase Authentication). Our own database stores not the number itself but an irreversible digest (SHA-256), and for verification attempts only the country code and carrier prefix; contact digests are processed transiently at match time and are not saved. [If (b):] Technical logs of verification requests, including the number, are kept in Google Cloud logs for [period to be measured]. / (Terms §6) your phone number is not stored in our own database; only its digest is kept (details in the Privacy Policy)

**Değişecek:** web gizlilik TR/EN 1e; web Koşullar TR/EN §6;
`docs/legal/kullanim-sartlari.md` §6; (b)'de `legal_texts.dart` telefon
bölümü. **Canlı:** site yayını; uygulama eki 58.

### B6 · Geri bildirim, şikayet, engelleme ve yüz okuma ayrıntısı eksik
*(H08 · H09)*

**Sorun.** Web politikası geri bildirimi yalnız saklama süresinde,
şikayeti yalnız §5'te anıyor, engel listesini hiç anmıyor
(`gizlilik.html:294-295`, `:309`). Şikayet kaydı şikayet edilen hesabı ve
dört seçenekten seçilen sebebi taşıyor (`core/safety.dart` `submitReport`);
engel listesi hesapla siliniyor (`account_service.py:33`). Uygulama içi
metin geri bildirimi "Profil → Geri bildirim" yolundan anlatıyor; satır
artık Profil → Hesap altında, adı "Geri bildirim gönder"
(`legal_texts.dart:151`; `hesap_ekrani.dart:117-120`; `app_tr.arb:1083`).
Web 1c onayın geri çekilebildiğini söylüyor ama yolunu, geri çekince
okumaların silindiğini ve galeriden fotoğraf seçme yolunu anmıyor
(`gizlilik.html:71-81`; uygulama içi `legal_texts.dart:193-211` anlatıyor;
silme `api/face_reading.py:236-249`).

> **TR:** (yeni 1m) Ne: Profil → Hesap → Geri bildirim gönder ile yazdığınız metin ve sorunu tekrar üretebilmek için uygulama sürümü, platform, dil ve bulunduğunuz ekranın adı; bir kullanıcıyı şikayet ederseniz şikayet ettiğiniz hesap ve listeden seçtiğiniz sebep; engellediğiniz kullanıcıların listesi. Neden: Geri bildirimi yanıtlamak, şikayeti incelemek ve engellediğiniz kişinin size istek ya da tepki göndermesini önlemek için. Geri bildirim ve engel listesi hesabınızla silinir; şikayet kayıtları başkalarının güvenliği için saklanır. (1c'ye) Ölçüm canlı kameradan ya da galerinizden seçtiğiniz bir fotoğraftan yapılır; iki yolda da görüntü cihazınızdan çıkmaz. Onayı Profil → Hesap → Gizlilik bölümünden geri çekebilirsiniz; geri çektiğinizde yüz okumalarınız silinir. (uygulama içi) Profil > Hesap > Geri bildirim gönder ile bize yazdığın metin, hesabınla birlikte saklanır.
>
> **EN:** (new 1m) What: the text you send through Profile → Account → Send feedback, with the app version, platform, language and screen name so the problem can be reproduced; if you report a user, the account you reported and the reason you picked from the list; the list of users you blocked. Why: to answer feedback, review reports and stop people you blocked from sending you requests or reactions. Feedback and your block list are deleted with your account; reports are kept for the safety of others. / (1c) The measurement uses the live camera or a photo you pick from your gallery; either way the image never leaves your device. You can withdraw consent under Profile → Account → Privacy; when you do, your face readings are deleted. / (in-app) The text you send us through Profile > Account > Send feedback is stored together with your account.

**Oranlar saklanmıyor — iki kopya tersini söylüyor.** Uygulama içi metin
"Oranlar ve üretilen okuma hesabına bağlı olarak saklanır … Geri
aldığında oranların ve … okumalar silinir" diyor (`legal_texts.dart:207-211`,
EN `:633-637`); web §4 "sunucuda yalnız sayısal oranlar ve metin yorum"
diyor (`gizlilik.html:284-285`, EN `privacy.html:293-295`; bu cümle bugün
de canlıda, `e8cc253` `gizlilik.html:229`). Kod okundu: oranlar istek
gövdesinde gelip yalnız o okumanın promptuna giriyor
(`report_service.py:1152-1158`); önbellek anahtarında yalnız oranların
SHA-256 özetinin 16 hanesi duruyor (`:1140-1145`); önbellek kaydı yalnız
üretilen metni, bitiş anını, anahtarın ilk 200 karakterini ve sahibini
tutuyor (`core/cache.py:147-169`). Mağaza belgesi de "SAKLANMAZ" diyor
(`docs/store-privacy-labels.md:40`). Geri çekmede silinen yalnız kişiye
bağlı okuma önbelleği (`services/consent_service.py:245-268`); silme
200'lük sayfalarla yürüdüğü için bazı okumaların ancak süre dolunca ya da
hesap silmeyle gidebileceği sınırı orada yazılı
(`docs/store-privacy-labels.md:41`, olasılığı ölçülmedi).

> **TR:** (uygulama içi, `:207-211` yerine) Oranlar sunucumuzda saklanmaz: yalnızca okuman üretilirken kullanılır. Üretilen okuma hesabına bağlı, 24 saat geçerli bir önbellekte tutulur ve başka kullanıcılara gösterilmez. Bu özellik ayrı ve açık rızanla çalışır; rızanı Profil > Hesap > Gizlilik bölümünden istediğin an geri alabilirsin. Geri aldığında yüz okumaların silinir. (web §4) Yüz görüntüsü: hiç toplanmaz (ölçüm cihazda; oranlar sunucuda saklanmaz, yalnız üretilen metin yorum 24 saat geçerli bir önbellekte tutulur).
>
> **EN:** (in-app) The ratios are not stored on our servers: they are used only while your reading is produced. The resulting reading is kept against your account in a cache valid for 24 hours and is never shown to other users. The feature runs only with your separate, explicit consent, which you can withdraw at any time from Profile > Account > Privacy. Withdrawing deletes your face readings. / (web §4) Face imagery: never collected (measurement is on-device; the ratios are not stored on the server, only the text reading is kept in a cache valid for 24 hours).

24 saat önbelleğin geçerlilik süresidir (`report_service.py:1166-1169`);
süresi dolan kaydı TTL politikasının ne kadar sonra sildiği ölçülmediği
için (`docs/store-privacy-labels.md:41`) taslak "en çok 24 saat tutulur"
demiyor.

**Değişecek:** web gizlilik TR/EN (1c, yeni 1m, §4);
`legal_texts.dart` TR `:151`, EN `:575`, TR `:207-211`, EN `:633-637`.
**Canlı:** site yayını + 58. ⚠️ Engel listesi cümlesi ("engellediğiniz
kişinin size istek ya da tepki göndermesini önlemek için") ancak kural ve
sunucu dağıtımından sonra doğru: canlı kurallarda (`2d0bfeb`) `blocked`
yalnız bir alt koleksiyon, hiçbir kural ona bakmıyor; HEAD bakıyor
(`infra/firestore.rules:306`, `:308`, `:322`, `:326`, `:356`) ve uyum
kaydı da Engellenenler sözlerinin ancak kural + sunucu dağıtımından sonra
doğru olduğunu yazıyor (`docs/ios-uyum-denetimi.md:497`). Windows sırası
bunu sağlıyor (kurallar adım 3, site adım 8); sıra değişirse bu cümle
beklemeli.

### B7 · Sürüm numarası ve cihaz türü saklanıyor, metinde yok
*(PP12 · U32 okuma turu karar 2)*

**Sorun.** Sunucu hesabınıza uygulama sürüm numarasını ve (U29'dan beri)
cihaz türünü yazıyor (`backend/core/app_gate.py:509-574`); abonelik cihaz
kaydı da cihaz türünü tutuyor (`backend/core/device.py:74-78`, `:185-192`).
Web'in "l) Teknik veriler" bölümü bunları
saymıyor (`gizlilik.html:200-207`); aynı sınıftaki saat dilimi ve dil ise
"j)"de tek tek yazılı (`:154-157`).

**Amaç ölçüldü — eski taslak yanlış amacı yazıyordu.** Zorunlu güncelleme
kapısı her istekte istemcinin gönderdiği başlıkla çalışıyor, profildeki
alanla değil (`app_gate.py:34-38`, `:286` `current_min_build`). Profildeki
sürüm ve cihaz türünü okuyanlar: eşik yazılmadan önce o sürümün o
platformda gerçekten görüldüğünü doğrulamak ve eşiğin altında kaç kişi
kaldığını saymak (`app_gate.py:373-484`), paneldeki sürüm/platform
kırılımı (`stats_service.py:226-235`; çalışma ağacında `:290-301`) ve
paneldeki kullanıcı süzgeçleri (`admin_service.py:271-328`, çalışma
ağacı).

> **TR:** (i Ne) Cihazınızda rastgele üretilmiş bir tanımlayıcı saklanır ve isteklerinizle birlikte, cihazınızın türüyle (iOS ya da Android) gönderilir. (l Ne'ye) Hesabınızda kullandığınız uygulamanın sürüm numarası ve cihaz türü (iOS ya da Android) tutulur; kullanıcıların hangi sürümde ve hangi platformda olduğunu görmek ve eski sürümler için zorunlu güncelleme kararından önce kaç kişinin etkileneceğini saymak için.
>
> **EN:** (i What) A randomly generated identifier is stored on your device and sent with your requests, together with your device type (iOS or Android). (l What) Your account stores the version number of the app you use and your device type (iOS or Android), so that we can see which versions and platforms are in use and count how many people a mandatory update for old versions would affect before deciding on it.

**Not.** Cihaz türü bugün de profile yazılıyor: canlı sunucu (`439af06`)
yalnız cihaz sahiplenen ücretli hesaplarda yazıyor
(`git show 439af06:backend/core/device.py`, `:220-232`); sunucu
dağıtımından sonra her kimlikli hesapta, sürüm numarasıyla aynı yazımda
(`app_gate.py:68-72`, `:509`). Yani metin eksikliği bugünden geçerli;
dağıtım kapsamı genişletir. İstemci cihaz türünü başlıkta 36'dan beri
gönderiyor (`core/device.py:196`). B7 bölüm başlığı değiştirmez (başlıklar
bekçide çivili, `test_gizlilik_kopyalari.py:275-288`); "Abonelik ve tek
cihaz" başlığının kendisi E3 soru 6'ya bağlı. **Değişecek:** web gizlilik TR/EN (i, l);
`legal_texts.dart` "Abonelik ve tek cihaz" + "Ölçüm ve çökme kayıtları".
**Canlı:** site yayını + 58.

### B8 · Küçük ayrışmalar (gizlilik + Koşullar)
*(H17 1., 2., 3. ve 5. alt maddeler)*

**Sorun.** (1) Haklar listesi web'de "itiraz", uygulamada "kısıtlama"
diyor (`gizlilik.html:304-305`; `legal_texts.dart:343`). (2) Alt
işleyiciler iki kopyada farklı: web dosya depolamayı, uygulama analitik /
çökme / bildirim / depolamayı saymıyor (`legal_texts.dart:317-318`). (3)
GeoNames lisans atfı yalnız uygulama içi Koşullar'da
(`legal_texts.dart:407-408`). (4) İngilizce sitede "My Diary"
(`privacy.html:119`) ve "diary notes" (`delete-account.html:48`);
uygulamadaki ad "My Journal" (`app_en.arb:999`). İngilizce 1b'deki "solely"
(`privacy.html:64`) Türkçede yok. (5) Koşullar'ın uygulama içi kopyası
web'den bölüm bölüm ayrışmış. Beş kopyayı bağlayan bekçi
(`test_honesty.py:406-412`) yalnız ortaklık maddesinin çapalarını arıyor
(`:417-421`); öteki bölümleri hiçbir test karşılaştırmıyor. Web'de olup uygulamada
olmayanlar: yasak davranışlar listesi ve yaptırım (`kullanim.html` §3),
kredi paketleri ve cayma hakkı (§4), "Veri ve gizlilik" (§6), §7'nin
hizmet değişikliği ve tüketici hakları cümleleri (sorumluluk sınırı
uygulamada da var), "Fesih" (§8); uygulama içi Koşullar'ın bölümleri
yalnız "İçgörü amaçlıdır", "Astroloji hakkında dürüst not", "Hesap ve yaş
sınırı", "Abonelik", "Davranış kuralları", "Fikri mülkiyet", "Sorumluluk
sınırı", "Ortaklık programı", "İletişim" (`legal_texts.dart:370-448`).
Uygulamada olup web'de olmayanlar: sağlık, hastalık, hamilelik, ölüm ve
yatırım konularında öngörünün açıkça reddi (`legal_texts.dart:372-375`;
web §1'de yalnız genel "uzmana danışın" var, `kullanim.html` §1) ve
astroloji hakkında dürüst not (`:378-382`). Deneme cümlesinin ayrışması
C2'de, yaş cümlesi E9'da.

**(5) için öneri:** iki yönde tamamlanır **[öneri]** — uygulama içi
Koşullar web'in §3, §4 (kredi paketleri, cayma), §6, §7 ve §8 maddelerini
web'deki metinle alır; web §1 uygulamanın iki cümlesini alır (aşağıda).
§7'deki "önceden duyurularak" sözü B10'daki mekanizmasız sözle aynı
sınıftan; uygulamaya B10'un kararıyla birlikte taşınır. §6'nın "ham telefon
numaraları saklanmaz" cümlesi B5'teki düzeltilmiş hâliyle taşınır.
Uygulama yarısı mobil pakettir (58).

> **TR:** (haklar, iki kopya) erişme, düzeltme, silme, işlemeyi kısıtlama, işlemeye itiraz etme ve taşınabilirlik. (alt işleyici, iki kopya) Google Firebase (kimlik doğrulama, veritabanı, dosya depolama, bildirim, analitik, çökme raporları). (web Koşullar §5) Şehir ve ülke verileri GeoNames'ten (geonames.org) alınmıştır ve CC-BY 4.0 lisansıyla kullanılmaktadır.
>
> **EN:** access, rectify, erase, restrict and object to processing, and port your data. / Google Firebase (authentication, database, file storage, notifications, analytics, crash reports). / City and country data is sourced from GeoNames (geonames.org) and used under the CC-BY 4.0 licence. / "My Diary" → "My Journal", "diary notes" → "journal notes"; "solely" İngilizceden çıkar **[öneri]** (Türkçeye eklemek yeni bir kesinlik iddiası olurdu).
>
> **TR (5, web Koşullar §1'e):** Uygulama sağlık, hastalık, hamilelik, ölüm ve yatırım konularında öngörüde bulunmayı bilinçli olarak reddeder. Gökyüzü hesaplamaları gerçek astronomik veriye dayanır (Swiss Ephemeris); bu konumlardan kişilik veya olay çıkarımı ise geleneksel bir yorum pratiğidir, bilimsel olarak doğrulanmış bir öngörü yöntemi değildir.
>
> **EN (5, web Terms §1):** The app deliberately refuses to make predictions about health, illness, pregnancy, death or investments. Sky calculations rely on real astronomical data (Swiss Ephemeris); inferring personality or events from these positions is a traditional interpretive practice, not a scientifically validated method of prediction.

**Değişecek:** web gizlilik TR/EN, `legal_texts.dart` (gizlilik ve (5)'te
Koşullar TR/EN), web Koşullar TR/EN + md, EN silme sayfası. **Canlı:**
site yayını + 58.

### B9 · Veri sorumlusunun kimliği ve hukuki sebepler yazılı değil
*(H18)*

**Sorun.** Politika kendini KVKK ve GDPR'a dayandırıyor ama veri
sorumlusunun adını ve adresini, işlemenin hukuki sebeplerini yazmıyor
(`gizlilik.html:41-45`); uygulama içinde yalnız hesap bilgileri için
"sözleşmenin ifası" var (`legal_texts.dart:61`). Uygulama içi dosyanın
kendisi yayın öncesi hukukçu incelemesi istiyor (`legal_texts.dart:10-11`).

**Seçenekler.** (a) Hukukçuya gönderilir; hangi veriye hangi sebebin
düştüğünü o yazar **[öneri]**; (b) şimdilik dokunulmaz. Not: (a) adınızı
ve adresinizi herkese açık bir sayfaya koyar.

> **TR (a, iskelet):** Veri sorumlusu: [Ad Soyad], [adres], [iletişim e-postası].
>
> **EN (a, skeleton):** Data controller: [Full name], [address], [contact e-mail].

**Değişecek:** dört gizlilik kopyası. **Canlı:** site yayını + 58.

### B10 · "Uygulama içinden duyurulur" sözünün mekanizması yok
*(doğrulayıcı eki: gizlilik-duyuru)*

**Sorun.** Web §7 "Bu politika güncellendiğinde uygulama içinden duyurulur"
diyor (`gizlilik.html:318-319`; `privacy.html:331`). Bunu yapan bir yol
bulunamadı: paneldeki duyuru mobilde okunmuyor
(`web/rytho-admin/gorunumler/sistem.js:328`), şartlar sürümü bilerek
artırılmıyor (`consent.dart:21-26`). Koşullar §7'deki "önceden duyurularak"
sözü (`kullanim.html:108`) aynı sınıftan; bu turda incelenmedi.

**Seçenekler.** (a) Cümle ölçülene iner **[öneri]**; (b) duyuru akışı
kurulur (mobil iş, en erken 58).

> **TR (a):** Bu politika değiştiğinde sayfanın başındaki "Son güncelleme" tarihi değişir.
>
> **EN (a):** When this policy changes, the "Last updated" date at the top changes.

**Değişecek:** web gizlilik TR/EN (tarih → B1). **Canlı:** site yayını.

### B11 · Sohbet arşivi: silinme süresi ve "yalnızca sana görünür"
*(`docs/store-privacy-labels.md:59` ve `docs/store-review-notes.md:208`
işaretleri, çalışma ağacı)*

**Sorun.** (1) Süre. Metinler konuşmanın silinmesini AÇILMAYA bağlıyor:
web "30 gün boyunca açılmayan konuşmalar" ve "son açılıştan 30 gün sonra"
(`gizlilik.html:110`, `:286`; EN `privacy.html:112`, `:296`), silme
sayfası "30 gün açılmayan" (`hesap-silme.html:84`; EN
`delete-account.html:83`), uygulama içi "30 gün boyunca hiç açılmayan
konular" (`legal_texts.dart:127-128`; EN `:535-536` "untouched", belirsiz).
Kod ise süreyi yalnız yeni mesaj YAZILINCA 30 gün ileri itiyor
(`backend/services/chat_history.py:24`, `:40`, `write_turn` `:204-282`);
konuyu açmak ya da okumak süreyi uzatmıyor (süreyi yazan başka yer yok;
yalnız sabah mesajı tohumu kendi 2 günlük süresini yazıyor, `:298`,
`:355`). Silen iş süresi geçmiş konuları tarıyor (`:388-396`). Yani
silinen şey "30 gün yeni mesaj yazılmayan konu". İki erken silme daha var,
metinlerde yok ve taslak da onları anlatmıyor (daha kısa saklama bir
saklama sözünü çiğnemez; isterseniz ayrıca yazılır): kullanıcının hiç
cevap vermediği sabah/akşam sorusu konusu 2 günde düşüyor (`:293-298`) ve
20 konu dolunca yeni konu açmak en eskisini siliyor (`:37`
`MAX_CONVERSATIONS`, tahliye yalnız `write_turn` içinden). Bu cümle bugün de
canlıda (`e8cc253` `gizlilik.html:107`, `:230`). (2) Görünürlük. Uygulama
içi metin "Bu arşiv yalnızca sana görünür" diyor (`legal_texts.dart:125`;
EN `:533-534`). Başka kullanıcılar göremiyor, ama işletme yönetici
kimliğiyle okuyabiliyor ve okudu: sohbet ölçeri (`tools/sohbet_olc.py:7`,
`:299`) 2026-10-10'da üretimdeki konuşmaları okuyarak S1 ölçümünü çıkardı
(CLAUDE.md §6 S1).

**Seçenekler.** Süre: (a) metin koda iner **[öneri]**; (b) kod metne çıkar
— konuyu açmak da süreyi uzatır (sunucu işi; bugün okuma yolu yazım
yapmıyor). Görünürlük: (a) "yalnızca sana görünür" çıkar, yerine
"başka kullanıcılara gösterilmez" kalır; (b) (a)'ya ek olarak işletmenin
erişimi yazılır **[öneri: (b) — erişim gerçekten kullanıldı]**.

> **TR (süre a):** 30 gün boyunca yeni mesaj yazılmayan konular mesajlarıyla birlikte otomatik silinir. (web saklama listesi) Konuşmalar: son mesajdan 30 gün sonra otomatik silinir. (silme sayfası) 30 gün boyunca yeni mesaj yazılmayan konuşmalar zaten otomatik silinir. **(görünürlük b, uygulama içi)** Bu arşiv başka kullanıcılara gösterilmez, reklam veya profilleme için kullanılmaz. Hizmetin kalitesini ölçmek ve sorunları incelemek için ekibimiz konuşmalara erişebilir.
>
> **EN (duration a):** Topics with no new message for 30 days are deleted automatically together with their messages. / Conversations: deleted automatically 30 days after the last message. / Conversations with no new message for 30 days are already deleted automatically. **(visibility b, in-app)** This archive is never shown to other users and never used for advertising or profiling. Our team may access conversations to measure service quality and investigate problems.

**Değişecek:** web gizlilik TR/EN (1f, §4), iki web silme sayfası,
`legal_texts.dart` sohbet bölümü TR/EN; görünürlük (b)'de web 1f'ye de
aynı cümle; `docs/store-review-notes.md` §3 madde 2'nin süre cümlesi bu
karara bağlı. Süre (b)'de sunucu. **Canlı:** site yayını + 58; gizlilik
tarihi → B1.

---

## C) Kullanım Şartları

### C1 · iPhone'da iptal yeri ve iadenin sonucu yazmıyor
*(H05)*

**Sorun.** Koşullar iki mağazayı adıyla anıyor ama iPhone'da iptalin
nereden yapıldığını, iadenin nereye istendiğini ve sonucunu söylemiyor
(`kullanim.html:77-89`). Depodaki kod: kredi paketi iadesinde krediler
bakiyeden düşülür, bakiye sıfırın altına inmez (`core/wallet.py:874-876`);
abonelik iadesinde erişim mağazanın bildirdiği bitiş tarihine bağlanır;
tarih ileride değilse ya da hiç bildirilmezse erişim hemen kapanır
(`api/billing.py:1395-1405`; `:1393-1394` iadenin geri alınması, erişimi
yeniden açar). Bu iade kodu (U16) depoda, canlıda değil.

**Öneri.** İptal cümlesi hemen; iade sonucu cümlesi ancak sunucu
dağıtımından sonra canlı olabilir (önce yayımlanırsa yanlış beyan).
Devir sırasında sunucu dağıtımı site yayınından önce geldiği için ikisi
aynı gün gidebilir. Menü yolları A1 ile aynı yazıldı ve A1'deki gibi
cihazda doğrulanmadı: yayından önce bir iPhone'da ve bir Android'de
bakılır.

> **TR:** İptal: iPhone ve iPad'de Ayarlar → [adınız] → Abonelikler ya da apps.apple.com/account/subscriptions; Android'de Google Play Store → profil → Ödemeler ve abonelikler → Abonelikler ya da play.google.com/store/account/subscriptions. İade talebi satın aldığınız mağazaya yapılır. Mağaza bir kredi paketini iade ederse o paketin kredileri bakiyenizden düşülür (bakiye sıfırın altına inmez); abonelik iade edilirse Rytho+ erişimi mağazanın bildirdiği tarihte, tarih bildirilmezse hemen sona erer.
>
> **EN:** Cancelling: on iPhone and iPad, Settings → [your name] → Subscriptions, or apps.apple.com/account/subscriptions; on Android, Google Play Store → profile → Payments & subscriptions → Subscriptions, or play.google.com/store/account/subscriptions. Refunds are requested from the store you bought from. If the store refunds a credit pack, that pack's credits are removed from your balance (it never goes below zero); if a subscription is refunded, Rytho+ access ends on the date the store reports, or immediately if the store reports no date.

**Değişecek:** web Koşullar TR/EN §4, md §4, `legal_texts.dart` Koşullar
"Abonelik" (TR `:389-395`). **Canlı:** site yayını (sunucu dağıtımından
sonra) + 58.

### C2 · Otomatik yenileme yazmıyor; deneme üç kopyada üç farklı
*(H11 · doğrulayıcı eki: beşinci kopya)*

**Sorun.** Web Koşullar otomatik yenilemeyi hiç söylemiyor
(`kullanim.html:77-87`); uygulama içi kopya söylüyor
(`legal_texts.dart:391-394`, ödeme ekranından açılıyor:
`paywall_screen.dart:730-735`). Deneme: web "3 günlük deneme kart istemez,
ücretlendirme başlatmaz"; uygulama içi "deneme sunulduysa süre dolmadan
iptal edersen ücret alınmaz"; iç markdown "deneme bitiminde ücretlendirme
mağaza tarafından otomatik başlar" (`docs/legal/kullanim-sartlari.md:48-50`).
Sunucu denemesi kartsız 3 gün (`core/entitlements.py:115`); "mağazaya
deneme ekleme" kararınız var (`docs/store-launch.md:601-603`); mağazada
giriş teklifi tanımlı mı konsolda ölçülmedi.

**"24 saat önce" Apple'ın kuralı; Play'de aynı sürenin geçtiği okunmadı.** Uygulama içi
Koşullar (`legal_texts.dart:391`, EN `:805`) ve ödeme ekranının altındaki
abonelik notu (`subscriptionTerms`, `app_tr.arb:287`, EN `app_en.arb:279`)
bu süreyi iki platformda da gösteriyor. Google Play'in iptal süresi bu
turda okunmadı; bu yüzden ortak metne süre yazılmaz, süre yalnız App
Store'a özgü metinde kalır (`docs/store-launch.md:470`, App Store açıklaması
— orada doğru yerde). Ödeme ekranı notu mobil pakettir (58).

**Seçenekler.** (a) İki konsolda giriş teklifi olmadığı ölçülür, metin tek
modeli anlatır, mağaza denemesi cümleleri düşer **[öneri]**; (b) iki
kaynaklı cümle (mağaza teklifi açılırsa da doğru kalır).

> **TR:** Abonelik, siz iptal edene kadar her dönemin sonunda otomatik yenilenir ve yenileme ücreti mağaza hesabınızdan alınır. Yenilemeyi durdurmak için dönem bitmeden mağaza hesabınızdan iptal edin; satın aldığınız mağazanın son iptal süresi geçerlidir. (ödeme ekranı notu, `subscriptionTerms`) Abonelik, sen iptal edene kadar her dönem sonunda otomatik yenilenir; iptali dönem bitmeden cihazının mağaza hesabı ayarlarından yapabilirsin. (a) Yeni hesaplara Rytho'nun kendisinin sunduğu 3 günlük deneme kart bilgisi istemez ve bitiminde ücretlendirme başlatmaz; deneme bitince hesabınız ücretsiz katmana döner.
>
> **EN:** The subscription renews automatically at the end of each period until you cancel it, and the renewal is charged to your store account. To stop renewal, cancel in your store account before the period ends; the cancellation deadline of the store you bought from applies. (paywall note, `subscriptionTerms`) Your subscription renews automatically at the end of each period until you cancel; you can cancel before the period ends in your device's store account settings. (a) The 3-day trial Rytho itself offers new accounts requires no card details and does not start billing when it ends; your account then returns to the free tier.

**Değişecek:** web Koşullar TR/EN §4, md §4, `legal_texts.dart` Koşullar
"Abonelik" TR/EN, `app_tr.arb` / `app_en.arb` `subscriptionTerms` (deneme
cümlesi de bu karara bağlı). **Canlı:** site yayını + 58.

### C3 · Apple lisansı (EULA) seçimi
*(H12)*

**Sorun.** Koşullar'ın hiçbir kopyasında Apple'ın standart lisansına atıf
yok. Otomatik yenilenen abonelikte Koşullar bağlantısı isteniyor ve seçim
size bırakılmış (`docs/mac-devir.md` C5, `:1040-1049`).

**Seçenekler.** (a) Apple'ın standart lisansı kalır, mağaza açıklamasına
Koşullar bağlantısı yazılır (`mac-devir.md:1358`'deki öneri) **[öneri]**;
(b) Koşullar özel lisans olarak girilir, Apple'ın asgari maddeleri
hukukçuyla eklenir. (a)'da Koşullar'a ekleme zorunlu değil; isteğe bağlı
netleştirme cümlesi:

> **TR:** Uygulamayı App Store'dan indirdiyseniz Apple'ın Standart Lisanslı Uygulama Son Kullanıcı Lisans Sözleşmesi de geçerlidir.
>
> **EN:** If you downloaded the App from the App Store, Apple's standard Licensed Application End User License Agreement also applies.

**Değişecek:** App Store Connect (konsol); cümle eklenirse beş Koşullar
kopyası. **Canlı:** konsol gönderim günü; cümle site yayını + 58.

### C4 · Uygunsuz ad/fotoğraf ve sıfır tolerans maddesi yok
*(H13 · U37 okuma turu kararları)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** evet; yeniden onay (a) (madde 8) — "Verilen kararlar".

**Sorun.** Görünen ad, kullanıcı adı ve profil fotoğrafı başka
kullanıcılara görünüyor (B4). Web Koşullar'ın yasaklar listesi yalnız
taklit eden kullanıcı adı/profil, tepkiyle taciz ve kişisel veriyi izinsiz
kullanmayı sayıyor (`kullanim.html:66-71`); hakaret, nefret ya da cinsel
içerikli ad/fotoğraf ve "sıfır tolerans" beş kopyanın hiçbirinde yok.
Uygulama içi kopyada yasaklar listesi de yok (`legal_texts.dart:396-402`).
Şikayet ve engelleme menüsü iki yerden açılıyor: arkadaş detayı ve gelen
arkadaşlık isteği (`features/friends/friends_screen.dart:730`,
`friend_detail_screen.dart:121`; menünün belgesi `friends_screen.dart:1159-1170`).
Rehber eşleşmesinde ya da kullanıcı adıyla aramada karşınıza çıkan, arkadaş
olmayan ve size istek göndermemiş kullanıcı için menü yok
(`contacts_screen.dart`'ta şikayet/engel yok). Taslak bu yüzden yolu
adıyla söylüyor.
Bugün yönetici hesabı devre dışı bırakabiliyor ya da silebiliyor; adı ya
da fotoğrafı tek başına kaldıran eylem yok
(`web/rytho-admin/gorunumler/sikayetler.js:16-18`, çalışma ağacı).

**Öneri.** Madde eklensin; yaptırım ölçülen eylemle sınırlı ("askıya alma,
kapatma"). "İçerik kaldırılır" ancak E8'deki eylem kurulursa; yanıt süresi
E5'e bağlı, bu taslakta yok.

> **TR:** Görünen adınız, kullanıcı adınız ve profil fotoğrafınız başka kullanıcılara görünür. Rytho uygunsuz içeriğe ve kötüye kullanıma sıfır tolerans uygular: adda, kullanıcı adında ya da fotoğrafta hakaret, nefret söylemi, cinsel ya da şiddet içeren içerik ve başka birini taklit etmek yasaktır. Böyle bir kullanıcıyı arkadaş listenizden ya da size gönderdiği arkadaşlık isteğinden engelleyebilir ve şikayet edebilirsiniz. Kuralları ihlal eden hesapları askıya alabilir ya da kapatabiliriz; ağır ihlallerde bunu önceden bildirmeden yaparız. — **yeni söz** (sıfır tolerans)
>
> **EN:** Your display name, username and profile photo are visible to other users. Rytho has zero tolerance for objectionable content and abusive users: insults, hate speech, sexual or violent content and impersonating someone else are prohibited in names, usernames and photos. You can block and report such a user from your friends list or from a friend request they sent you. We may suspend or close accounts that break these rules, without prior notice for serious violations. — **new commitment**

**Not.** "Önceden bildirmeden" Koşullar §8 ile aynı ("ağır ihlallerde
derhal", `kullanim.html:113-115`). Engellemenin tam etkisi kural ve sunucu
dağıtımından sonra (U17). Rehber eşleşmesine de menü eklenirse (mobil iş,
E6) taslak "uygulama içinden" diye genişler. **Değişecek:** web Koşullar
TR/EN §3, md §3, `legal_texts.dart` "Davranış kuralları" TR/EN. **Canlı:**
site yayını + 58.

**Soru: mevcut kullanıcılar yeni Koşullar'ı kabul edecek mi?** Sıfır
tolerans yeni bir söz ve C1–C3, E3 de Koşullar'ı değiştiriyor. Onay sürümü
artırılırsa mevcut hesaplar adına kayıt yazılır (giriş notu,
`consent.dart:21-26`); yeniden kabul istemek ise yeni bir ekran ve akıştır
(mobil iş, onay akışı değişikliği). Seçenekler: (a) yeniden onay istenmez,
yeni metin tarihle yürürlüğe girer **[öneri: (a); onay akışı değişikliği
sizin kararınız]**; (b) bir sonraki açılışta yeni Koşullar'ı kabul ekranı
gösterilir.

### C5 · Koşullar'ın beşinci kopyası (iç markdown)
*(doğrulayıcı eki: beşinci kopya)*

**Sorun.** `docs/legal/kullanim-sartlari.md` bekçide kopya sayılıyor
(`test_honesty.py:406-412`) ve web'den ayrışmış: deneme maddesi tersini
söylüyor (`:48-50`), telefon cümlesi B5'teki kusuru taşıyor (`:63-64`).
Yayımlanmıyor; risk iç karışıklık (hukukçuya bu dosya gönderilirse).

**Seçenekler.** (a) Gizlilik politikasının md kopyası gibi yönlendirmeye
çevrilir, bekçi listesinden çıkar, "geri doğmaz" bekçisinin eşi kurulur
**[öneri]**; (b) web ile birebir hizalanır, her düzeltme beş kopyaya.

**Değişecek:** `docs/legal/kullanim-sartlari.md`, `backend/tests/test_honesty.py`.
**Canlı:** yayımlanmayan iç belge.

---

## D) Ortaklık programı metinleri

### D1 · "iPhone'dan gelen hiç sayılmaz" beyanı
*(PP4 · IOS-10 ve PP7 hükümlerindeki atlanan kopyalar)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (a), ilk cümle şimdi (madde 10) — "Verilen kararlar".

**Sorun.** Ortaklık sayfası ve ortak panosu iPhone'dan gelenin sayılmadığını
söylüyor (`web/ortaklik.html:265-276`; `web/affiliate/ortak.js:161-164`;
`web/r/index.html:84`). Kod artık iPhone yolunu taşıyor: uygulaması kurulu
ve oturumu açık bir iPhone'da ortak bağlantısına dokunmak kodu hesaba
yazıyor (`core/deep_links.dart:150-159`) ve bu yol site yayınında
bağlantı dosyasına `/r/*` girince açılıyor. Cihazda ölçülmedi
(`mac-devir.md` §4.10). Beta (TestFlight) alımı ödül doğurmuyor
(`api/billing.py:1102`). "Kurulumu başlatabilir" cümlesi bugün yanlış:
uygulama App Store'da yayında değil. Eski taslağın ikinci cümlesi
"sayısına girer" diye koşulsuzdu; sunucu kodu sayacı ancak beş kapıdan
sonra artırıyor: kod var ve etkin, süresi geçmemiş, kullanım sınırı
dolmamış (`backend/services/partner_service.py:403-416`), kullanan ortağın
kendisi değil (`:441-445`) ve o hesap daha önce bir kod kullanmamış
(`:447-451`); sayaç `:453`'te artıyor.

**Seçenekler.** (a) Site yayınında ilk cümle, 4.10 cihaz ölçümünden sonra
ikinci cümle girer **[öneri]**; (b) App Store gününe kadar dokunulmaz —
bedeli: site yayınından sonra iç testçi için metin ölçülenden sapar.

> **TR:** iPhone'da uygulama henüz App Store'da yok; bu yüzden iPhone'dan başlayan kurulum sana atfedilmez. [4.10 ölçümünden sonra:] Uygulaması kurulu ve hesabı açık bir iPhone kullanıcısı bağlantına dokunursa, bağlantın etkin ve süresi ya da kullanım sınırı dolmamışsa ve o hesap daha önce bir ortak bağlantısı kullanmamışsa "Bağlantıyı kullanan" sayısına girer; kendi bağlantın sayılmaz. Beta (TestFlight) alımları ödül doğurmaz.
>
> **EN:** On iPhone the app is not on the App Store yet, so an install that starts on an iPhone is not attributed to you. [After the 4.10 test:] If someone who already has the app and is signed in on an iPhone taps your link, they count towards "Used the link" as long as your link is active, has not expired or reached its usage limit, and that account has not used a partner link before; your own link does not count. Beta (TestFlight) purchases earn no reward.

**Değişecek:** `web/ortaklik.html`, `web/en/partners.html`,
`web/affiliate/ortak.js` (TR/EN dipnot), `web/r/index.html` (iki dil),
`web/rytho-admin/gorunumler/ortaklar.js:811-814` ve `:886-888`,
`docs/ortaklik-programi.md:288-291`, `docs/web-notlari.md` §5;
`mac-devir.md` §4.10 yayın günü listesine bağlanır. **Canlı:** site yayını.

---

## E) Uygulama ve ürün kararları

### E1 · iPhone ziyaretçisinin sitedeki yolu; App Store günü listesi
*(IOS-07 · IOS-10 · doğrulayıcı eki: iPad algılama)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** 1. aşama onay; `web/r/` ayrımı yapılmadı (madde 9) — "Verilen kararlar".

**Sorun.** Sitedeki bütün indirme düğmeleri Play'e gidiyor; App Store
bağlantısız bir "yakında" hapı (`web/index.html:101`, `:344`). HEAD'de davet
sayfası iPhone'luya yalnız Play düğmesi gösterip "uygulama zaten kuruluysa
doğrudan Rytho'da açılır" diyor (`web/i/index.html:48-56`) ve bunu bir
bekçi koruyor (`backend/tests/test_davet_sayfasi.py:64-71`); bağlantı
uygulamayı açmazsa TestFlight kullanıcısının yedeği yok. **Çalışma
ağacında** (commit'lenmemiş) bu düzeltildi: davet sayfasında iPhone dalı
("hazırlanıyor" notu + "Uygulamada aç", App Store düğmesi yalnız sayısal
kimlik girilince), düğme etiketleri "Google Play'den indir", hesap işlemi
sayfası Apple mobil cihazda Play düğmesini saklıyor; davet bekçisi buna
göre yeniden yazıldı. iPad: ortak sayfası iPad'i masaüstü sayıyor (sizin
kararınız 1, `web/r/index.html:203`); uygulama yalnız iPhone hedefli
(`project.pbxproj` `TARGETED_DEVICE_FAMILY = 1`).

**Öneri.** İki aşama. (1) Dış testten önce: çalışma ağacındaki iPhone dalı
olduğu gibi onaylanır (aşağıdaki metin oradan). Ortak sayfası hâlâ "Uygulamada
aç"ı App Store kimliğine bağlıyor (`web/r/index.html:251`); onu ayırmak
kurulu iPhone'da kodu saydırır → D1 aynı gün değişir. (2) App Store günü
tek değişiklik: hap gerçek App Store düğmesine, SSS cümlesi, iki sayfada
App Store kimliği, iPhone'da başlık/altbilgi düğmeleri, Safari uygulama
bandı, D1 metinleri. Ek soru: iPad'e App Store düğmesi gösterilsin mi?

> **TR (1, çalışma ağacından):** Rytho iPhone için hazırlanıyor; şimdilik Android'de, Google Play'de. / Rytho kuruluysa "Uygulamada aç"a dokun.
>
> **EN (1):** Rytho for iPhone is on the way; for now it is on Google Play for Android. / Already have Rytho? Tap "Open in the app".

**Değişecek:** (1) çalışma ağacındaki `web/i/index.html`,
`web/auth/action/index.html`, etiketler ve `test_davet_sayfasi.py`'nin
commit'i; isteğe bağlı `web/r/index.html`. (2) `web/index.html`,
`web/en/index.html`, `web/i/`, `web/r/`; `docs/web-notlari.md` §4; uyum
kaydı U34'e tarihli ek. **Canlı:** (1) site yayını; (2) App Store yayın günü.

### E2 · Herkese açık TestFlight bağlantısı sitede olsun mu
*(PP7)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (a), bağlantı doğunca (madde 9) — "Verilen kararlar".

**Sorun.** Herkese açık TestFlight dönemi için sitede yol yok; iPhone
ziyaretçisi yalnız "yakında" görür (`web/index.html:101`). Bağlantıyı
yayınlamak bir ürün/pazarlama kararı. Ön koşul site yayını: Apple
belgesine göre dış test için gizlilik politikası adresi gerekli
(`mac-devir.md:995-1000`, "ölçülmedi" notuyla); incelemenin o adresi açıp
okuduğu ölçülmedi.

**Seçenekler.** (a) Bağlantı doğunca hap açık "beta" etiketli TestFlight
bağlantısına döner, SSS cümlesi güncellenir; davet ve ortak sayfalarının
iPhone dalı aynı bağlantıyı alır **[öneri]**; (b) sitede yayınlanmaz,
bağlantı elden dağıtılır. "Beta'da satın alma ücretsiz" gibi ölçülmemiş
bir iddia yazılmaz.

> **TR:** iPhone sürümü herkese açık beta olarak TestFlight'ta; App Store sürümü yakında.
>
> **EN:** The iPhone version is available as a public beta on TestFlight; the App Store version is coming soon.

**Değişecek:** `web/index.html`, `web/en/index.html`, `web/i/index.html`,
`web/r/index.html`. **Canlı:** bağlantı doğduktan sonraki ilk site yayını.

### E3 · Cihaz kuralı: bugün tek cihaz, kararınız platform başına bir
*(H14 · U32 · U18 okuma turu karar 7)*

**Sorun.** Bugün Rytho+ aynı anda tek cihazda çalışıyor: yeni cihazda giriş
aboneliği oraya taşır, eski cihazda "Bu cihazda kullan" ile geri alınır;
deneme ve ücretsiz kullanıcı etkilenmez (`backend/core/device.py:1-46`;
`app_tr.arb:878`). Kural gizlilik politikasında yazılı
(`gizlilik.html:142-150`), Koşullar'ın hiçbir kopyasında yok. "Platform
başına bir cihaz" kararınız (`ios-uyum-denetimi.md:34`) kodda yok. Yalnız
sunucu işi, yeni paket gerektirmiyor: istemci cihaz türünü her korumalı
istekte başlıkta 36'dan beri gönderiyor (`backend/core/device.py:196`;
istemci `apps/mobile/lib/core/api.dart:273`, `core/app_config.dart:86`,
`core/device_session.dart:43`), iOS 54–57 dahil.

**Uyum kaydında yanlış kanıt.** U32'nin kanıtı "Sınır Koşullar'da açıkça
yazılı" diyor ve `legal_texts.dart:56-57` ile `:359-360`'ı gösteriyor
(`docs/ios-uyum-denetimi.md:767`). Bugün o satırlarda bu bölüm yok;
"Abonelik ve tek cihaz" bölümü Koşullar'da değil GİZLİLİK politikasında
(`legal_texts.dart:81`, EN `:488`) ve Koşullar'ın hiçbir kopyasında cihaz
sınırı yok (soru 2). Kayıt bu belgenin kapsamı dışında; U32'ye tarihli bir
düzeltme eki gerekir.

**Sorular.** (1) U32 App Store gönderiminden önce gelsin mi — öneri: evet,
ama acil onay kanıtı dağıtımına binmeden, ayrı ve eski kodla karşılaştırmalı
ölçümden sonra. (2) Koşullar'a bugünkü kuralla madde — öneri: evet. (3)
iPad iPhone ile aynı yuvada — öneri: evet. (4) Ara dönem: sunucu gevşek
kuralı paketsiz yayar, metinler 58'e / site yayınına kadar "tek cihaz" der;
kabul mü, yoksa sayısız cümle mi ("aynı anda kullanılabilecek cihaz sayısı
sınırlıdır")? (5) Panelde sıfırlama varsayılanı iki yuva birden — öneri: evet.
(6) U32 sonrası gizlilik bölümünün başlığı "Abonelik ve tek cihaz" /
"Subscription and single device" yerine "Abonelik ve cihaz sınırı" /
"Subscription and device limit" olsun ve gövde aşağıdaki taslakla
değişsin mi? Başlık bekçide çivili (`test_gizlilik_kopyalari.py:275-288`
`_ZORUNLU_BOLUMLER`), aynı değişiklikte güncellenir; gövdenin cihaz türü
cümlesi B7'nin (i) taslağıyla aynıdır, ikisi tek kez yazılır. (7) İnceleme
notunun cümlesi aşağıdaki gibi mi? İnceleyici iki iOS cihazla denerse
çakışma ekranını görür.

> **TR:** (bugün) Rytho+ aboneliği aynı anda tek cihazda kullanılır: başka bir cihazda giriş yaptığınızda abonelik o cihaza geçer; önceki cihazda "Bu cihazda kullan" ile geri alabilirsiniz. Deneme ve ücretsiz katman bu sınırdan etkilenmez. (U32 sonrası) Rytho+ aboneliği aynı anda en çok bir iOS cihazda (iPhone ya da iPad) ve bir Android cihazda kullanılır.
>
> **EN:** (today) A Rytho+ subscription is used on one device at a time: when you sign in on another device the subscription moves there; you can take it back on the previous device with "Use on this device". The trial and the free tier are not affected. (after U32) A Rytho+ subscription works on at most one iOS device (iPhone or iPad) and one Android device at a time.

Soru 6'nın taslağı (U32 sonrası, gizlilik politikasının dört kopyası):

> **TR:** (başlık) Abonelik ve cihaz sınırı. (gövde) Rytho+ aboneliği aynı anda en çok bir iOS cihazda (iPhone ya da iPad) ve bir Android cihazda kullanılır. Bunu sağlamak için cihazında rastgele üretilmiş bir tanımlayıcı saklanır ve isteklerinle birlikte, cihazının türüyle (iOS ya da Android) gönderilir. Bu tanımlayıcı donanım kimliği değildir, reklam veya takip amacıyla kullanılmaz; uygulamayı silip yeniden kurduğunda değişir.
>
> **EN:** (heading) Subscription and device limit. (body) A Rytho+ subscription works on at most one iOS device (iPhone or iPad) and one Android device at a time. To enforce this, a randomly generated identifier is stored on your device and sent with your requests, together with your device type (iOS or Android). It is not a hardware identifier, is never used for advertising or tracking, and changes if you reinstall the app.

Soru 7'nin taslağı (`docs/store-review-notes.md`, U18):

> **TR (anlamı):** Ücretli hesap aynı anda bir iOS ve bir Android cihazla sınırlıdır; ikinci bir iOS cihazda aboneliği oraya almak için "Bu cihazda kullan"a dokunun.
>
> **EN:** A paid account works on one iOS device and one Android device at a time; on a second iOS device, tap "Use on this device" to move the subscription there.

**Değişecek:** beş Koşullar kopyası; U32 sonrası dört gizlilik kopyası
(başlık bekçide çivili, `test_gizlilik_kopyalari.py:275-288`), iki ekran
metni (çakışma), `docs/store-review-notes.md`. **Canlı:** kural sunucu
dağıtımıyla; metin site yayını + 58.

### E4 · Demo hesaba Rytho+ nasıl verilecek
*(U18 okuma turu karar 2)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (a) sandbox satın alma, ölçüldü (madde 11) — "Verilen kararlar".

**Sorun.** İnceleme ve (Apple belgesine göre, ölçülmedi) dış test bilgi
formu demo hesap istiyor (`mac-devir.md:995-998`, C9 `:1202-1206`). Hesap
iOS paketiyle kurulumdan geçirilmeli; kurulumu bitmiş hesap yapay zeka onay
kutusunu hiç görmez (`main.dart:398-410`). Rytho+'nın demo hesaba nasıl
verileceği ölçülmedi; panelde Plus verme yok, yalnız ek kredi var
(`api/admin.py:538-545` `user_credit`; `:420`'deki `plus` yalnız kullanıcı
listesi süzgeci).

**Seçenekler.** (a) Sandbox satın alma — Apple belgesine göre TestFlight'ta
abonelik günlük yenilenir ve birkaç yenilemeden sonra kendiliğinden kapanır;
ikisi de ölçülmedi, kaçıncıda kapandığı da (`mac-devir.md:988-994`); (b)
RevenueCat promosyon yetkisi — sunucuya abonelik kaydı yazıp yazmadığı
ölçülmedi; bir test hesabında ölçülür **[öneri]**; (c) yalnız 3 günlük
deneme + panelden kredi — deneme hesabın açılış anından sayılıyor, incelemenin
başlangıcından değil (`backend/core/entitlements.py:112-115`; hesabın
`createdAt`'inden, `:118-153`; `docs/store-launch.md:601-604` "hesap yaşına bağlı").
Hesap kurulumdan geçirilmek için gönderimden önce açılacağı için inceleme
hesabın açılışından 3 gün sonrasına sarkarsa Plus düşer. Ölçülene kadar notlara "active Rytho+"
yazılmaz.

> **TR (notlar, anlamı):** Demo hesap iOS'ta kurulumdan geçirildi. Ayrı yapay zeka onay kutusunu görmek için Apple ile yeni bir hesap açın.
>
> **EN:** The demo account went through setup on iOS. To see the separate AI-consent checkbox, please create a new account with Sign in with Apple.

**Değişecek:** `docs/store-review-notes.md`; App Store Connect inceleme ve
TestFlight test bilgisi alanları. **Canlı:** konsolda, gönderim günü.

### E5 · Şikayete yanıt süresi (24 saat) sözü
*(U18 · U37 okuma turu karar 6)*

**Sorun.** Uygulama yalnız "Şikayetin ekibimiz tarafından incelenir"
diyor (`app_tr.arb:444`); inceleme notlarında ve Koşullar'da süre yok
(`ios-uyum-denetimi.md` U18). Şikayet listesi panelde depoda hazır ama
canlı değil (E7); yeni şikayette size haber gelmiyor (E8).

**Seçenekler.** (a) "24 saat içinde incelenir" sözü verilir — yalnız E7
canlı ve E8'deki haber yolu kurulduktan sonra; (b) şimdilik süre yazılmaz,
notlar "şikayetler panelden incelenir, ihlalde hesap kapatılır" der
**[öneri, (a)'ya ön koşullar tamamlanınca geçilir]**.

> **TR (a):** Şikayetler 24 saat içinde incelenir; kuralları ihlal eden hesaplar askıya alınabilir ya da kapatılabilir. — **yeni söz**
>
> **EN (a):** Reports are reviewed within 24 hours; accounts that break the rules may be suspended or closed. — **new commitment**

**Değişecek:** `docs/store-review-notes.md` (yeni bölüm); (a)'da C4
maddesine eklenir (beş kopya). **Canlı:** notlar gönderim günü; Koşullar
site yayını + 58.

### E6 · Kullanıcı içeriği (UGC) beyanı ve yaş anketi
*(U37 · C4 · U18 okuma turu karar 3 · U35 okuma turu kararları 6–7 · H15 3. alt madde)*

**Sorun.** İnceleme notları ve mağaza veri etiketi belgesi "kullanıcı
üretimi içerik yok" diyor (`docs/store-review-notes.md` §2.4;
`docs/store-privacy-labels.md` "Other user-generated content? HAYIR"
satırı); iki belge App Store yaşını 12+ planlıyor
(`store-privacy-labels.md:220`; `production-checklist.md:175`), uygulama
13+ istiyor. Oysa görünen ad, kullanıcı adı ve yüklenen fotoğraf başka
kullanıcılara görünüyor (B4).

**Öneri.** C4 planı (`mac-devir.md:1033-1038`): Messaging and Chat = Evet;
yaş 13+; 12+ diyen iki belge düzelir. UGC cevabı: (a) Evet — uyum kaydına
göre bedeli yok **[öneri]**; (b) Hayır — Apple'ın "geniş dağıtım" tanımıyla
savunulur, gerekçe yazılır. Çalışma ağacında iki belgeye bu karara bağlanan
"SAHİP KARARI (2026-12-20)" işaretleri eklendi (`store-review-notes.md` §2.4,
§3 madde 4, §4.2; `store-privacy-labels.md` UGC satırı).

**Soru: Play'deki iki UGC cevabı.** (1) Veri güvenliği formunda "Other
user-generated content" satırı "HAYIR" ve gerekçesi "kullanıcılar-arası
içerik yok (tepkiler kapalı küme)" (`docs/store-privacy-labels.md:169`).
Gerekçe başka bir soruyu cevaplıyor: satır uygulamanın böyle bir veri
TOPLAYIP toplamadığını soruyor, kullanıcılar arası paylaşımı değil. Ad
ve fotoğraf zaten kendi satırlarında beyanlı (`:159`, `:172`). (2) Yaş
derecelendirmesi notu "KULLANICILAR ARASI içerik paylaşımı: hayır" diyor
(`:251`); oysa kart başka kullanıcılara görünüyor (B4; işaret `:177`).
Play'in kendi tanımları bu turda okunmadı, bu yüzden öneri yok:
(a) iki cevap korunur, yalnız (1)'in gerekçesi düzelir; (b) Play'in
tanımları okunup iki cevap yeniden verilir.

> **TR (notlar, anlamı):** Kullanıcılar birbirine yalnız sabit bir kümeden tepki gönderebilir; gönderi, yorum, mesaj ya da biyografi yoktur. Başka bir kullanıcının görebildiği tek kullanıcı içeriği görünen ad, kullanıcı adı ve isteğe bağlı profil fotoğrafıdır; arkadaş listesindeki ya da arkadaşlık isteği gönderen her kullanıcı, menüsünden şikayet edilip engellenebilir.
>
> **EN:** Users can send each other only reactions from a fixed set; there are no posts, comments, messages or bios. The only user-provided content another user can see is a display name, username and optional profile photo; any friend, or anyone who sends a friend request, can be reported and blocked from their menu.

Not: rehber eşleşmesinde görünen, arkadaş olmayan kullanıcı için şikayet
menüsü yok (C4; ekleme E8 soru 5). Eklenmezse notlar "her kullanıcı" demez.

**Değişecek:** `docs/store-review-notes.md`, `docs/store-privacy-labels.md`,
`docs/production-checklist.md`; App Store Connect yaş anketi; Play Console
Veri güvenliği ve içerik derecelendirmesi. **Canlı:** konsolda.

### E7 · Paneldeki şikayet ekranı: tasarım onayı
*(PANEL-1 · U37 okuma turu kararları 8, 10)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (1) evet; (3) (a), emülatörde 11/11 (madde 12) — "Verilen kararlar".

**Sorun.** Şikayet gönderme mobil kodda 2026-07-24 tarihli `a8a2deb`
commit'inden beri var (Dart, iki platformda aynı yol:
`apps/mobile/lib/core/safety.dart:40-53`); hangi paketle yayına çıktığı ve
üretimde kaç şikayet olduğu bu turda sayılmadı. Şikayetler bugün yalnız
Firebase konsolundan görülebiliyor. Bu turda
panele şikayet listesi, durum (açık / çözüldü), kapalı kümeden çözüm kodu
ve 300 karaktere kadar iç not yazıldı — commit'lenmedi, canlı değil
(`gorunumler/sikayetler.js`; `admin_service.py` `reports_*`; uyum kaydı U37
Ek 2026-12-20). Durum ve notlar ayrı bir kayıtta tutuluyor ve hesap
silmede silinmiyor; eski şikayetlere sonradan durum yazılmıyor, durumu
olmayan "açık" sayılıyor.

**Kural değişikliği de var (çalışma ağacı, `infra/firestore.rules`).**
Şikayet oluşturma kuralı sıkılaştı: belge tam beş alan taşımalı
(`reporterId`, `targetType`, `targetId`, `reason`, `createdAt`), hedef
kimliği en çok 128 karakter ve `/` içermemeli, `createdAt` sunucu saatine
eşit olmalı; inceleme kayıtları için kapalı bir `reportReviews` bloğu
eklendi. Uyum kaydının "kural dağıtımı gerekmiyor" notu
(`docs/ios-uyum-denetimi.md:849`) yalnız `reportReviews` bloğu için doğru
(o blok olmasa da kapalıydı). Oluşturma kuralının sıkılaşması bir kural
dağıtımıyla canlıya çıkar; commit'lenirse Windows'un kural adımına
(devir notu adım 3) biner. Uygulamanın yazdığı belge tam bu beş alanı
taşıyor ve `createdAt`'i sunucu saatiyle yazıyor (`safety.dart:46-52`);
kuralın bu belgeyi kabul ettiği emülatörde ölçülmedi. Kural reddederse
kullanıcı yalnız "gönderilemedi" görür (kuralın kendi yorumu).

**Sorular.** (1) Bu tasarım (iç not ≤300, geriye dönük toplu yazım yok)
onaylanıyor mu — öneri: evet. (2) Canlıya çıkış: sunucu dağıtımıyla zilde
"açık şikayet" sayısı eski panelde de görünür, liste ekranı site yayınıyla
(erken çıkış → E12). Silinmeyen notların hukuk metnine girişi → A4a
(aynı site yayınında olmak zorunda). (3) Sıkılaşan şikayet kuralı Windows'un
kural adımına binsin mi: (a) evet, ama önce emülatörde uygulamanın gerçek
yazımıyla bir kabul ve bir red ölçülür **[öneri]**; (b) kural E7'nin geri
kalanından ayrılır, sonraki bir kural dağıtımına kalır.

**Değişecek:** commit'lenmemiş panel, sunucu ve kural dosyaları (git
status). **Canlı:** kural dağıtımı (şikayet kuralı) + sunucu dağıtımı +
site yayını.

### E8 · Moderasyon araçları
*(U37 okuma turu kararları 1, 3, 4, 5, 9)*

**Sorun.** Panelden yalnız hesap devre dışı bırakılabiliyor ya da
silinebiliyor; uygunsuz bir adı ya da fotoğrafı tek başına kaldıran eylem
yok (`sikayetler.js:16-18`, çalışma ağacı; çözüm kodlarında da bilerek yok:
`admin_service.py` `SIKAYET_COZUMLERI`). Şikayet ekranında sahip ve destek
aynı yetkiyle çalışıyor (`sikayetler.js:10`, çalışma ağacı). Yeni şikayette
size haber gelmiyor. Uygulamada rehber önerisi satırında şikayet/engelle yok
(`features/friends/contacts_screen.dart:319-363`).

**Sorular.** (1) Ad/fotoğraf sıfırlama eylemi: (a) kurulur, yetki yalnız
sizde (fotoğraf silimi geri alınamaz) **[öneri]**; (b) kurulur, ad destekte,
fotoğraf sizde; (c) kurulmaz. (2) Kullanıcı adı da kapsama girsin mi? (3)
Sıfırlanan kullanıcıya haber verilsin mi? (4) Yeni şikayette haber: (a)
yalnız panel zili ve menü sayacı (depoda var) **[öneri]**; (b) saatlik
istatistik koşusuna binen, kişisel veri taşımayan bildirim (yönetici
hesabınızla uygulamada oturum gerekir, ölçülmedi); (c) e-posta (yeni
altyapı, gizlilik metni etkisi). (5) Rehber satırına Şikayet/Engelle
(mobil, en erken 58)?

**Değişecek:** sunucu (`api/admin.py`, `admin_service.py`), panel; (5)
`contacts_screen.dart`. (1) kurulursa C4'e "kaldırılabilir" cümlesi.
**Canlı:** sunucu dağıtımı + site yayını; (5) 58.

### E9 · Yaş kutusu "13'ten büyük" diyor, Koşullar "en az 13"
*(H15)*

**Sorun.** Koşullar "en az 13 yaşında olmalısınız" diyor
(`kullanim.html:58`; `legal_texts.dart:386`); kurulum ve kayıt kutuları
"13 yaşından büyüğüm / I am over 13" (`app_tr.arb:9`, `:717`;
`app_en.arb:9`, `:706`) — 13 yaşındaki kullanıcı kutuyu dürüstçe
işaretleyemez. Web politikası "13 yaşından küçük olduğunu öğrendiğimiz
kullanıcıların hesapları silinir" (`gizlilik.html:314-316`), uygulama içi
yalnız "bilerek toplamayız" diyor (`legal_texts.dart:349-351`).

**Öneri.** Koşullar 13 kalır; iki kutu "13 yaşında ya da daha büyüğüm" olur
(onay akışı metni — sizin kararınız; onay sürümü artırılmaz); uygulama içi
yaş bölümü web ile hizalanır.

> **TR:** (kurulum kutusu) Kullanım Şartları'nı ve Gizlilik Politikası'nı okudum, kabul ediyorum. 13 yaşında ya da daha büyüğüm. (kayıt kutusu) 13 yaşında ya da daha büyüğüm (yaş bölümü) Rytho 13 yaşın altındakilere yönelik değildir. 13 yaşından küçük olduğunu öğrendiğimiz kullanıcıların hesapları silinir.
>
> **EN:** I have read and accept the Terms of Use and Privacy Policy. I am 13 or older. / I am 13 years old or older / Rytho is not directed at children under 13. Accounts found to belong to children under 13 are deleted.

**Değişecek:** `app_tr.arb` / `app_en.arb` (`wizardConsentLabel`,
`ageConfirm`), `legal_texts.dart` yaş bölümü TR/EN. **Canlı:** 58.

### E10 · Gizlenen seri sayısı yine de kartta
*(H19)*

**Sorun.** Seriyi gizleyen kullanıcının seri sayısı arkadaş kartına yine
yazılıyor (`friends.dart:200`; "bugün okudu mu" bilgisi ise gizleniyor,
`:203-204`) ve kart girişli her kullanıcıya açık (`firestore.rules:369`).
Arayüz gizli seriyi göstermiyor ama arkadaş listesinde aynı durumdakiler
seri sayısına göre sıralanıyor (`friends.dart:389-391`), yani gizli seri
sıradan sezilebiliyor.
Politika seriyi "açarsanız" görünür sayıyor (`gizlilik.html:86-87`;
`legal_texts.dart:97`).

**Seçenekler.** (a) Kod düzeltilir: gizliyken sayı karta yazılmaz, sıralama
aynı kapıya bağlanır (mobil, en erken 58; eski paketler sayıyı yazmayı
sürdürür); (b) metin ölçülene iner; (c) ikisi birden: (b) şimdi, (a) 58'de
**[öneri]**.

> **TR (b):** Günlük seri sayınız profil kartınızda durur ve arkadaşlarınızın listesinde sıralamayı etkiler; seriyi gizlerseniz sayı uygulamada gösterilmez.
>
> **EN (b):** Your daily streak count is kept on your profile card and affects the order of your friends' lists; if you hide your streak, the app does not show the number.

Eski (b) taslağı sıralamayı anmıyordu; oysa gizli seri arkadaş listesinin
sırasından sezilebiliyor (`friends.dart:389-391`). (b) tek başına seçilirse
bu sızıntı metinde yazılı kalır; (a) gelince cümlenin sıralama kısmı
düşer.

**Değişecek:** (a) `apps/mobile/lib/core/friends.dart`; (b) dört gizlilik
kopyası (B4 ile aynı değişiklik). **Canlı:** (b) site yayını + 58; (a) 58.

### E11 · İnceleme notlarındaki anlatım kararları
*(U38 · U39 · U18 okuma turu kararları 4, 5, 6, 9 · `docs/store-review-notes.md:273`, `:302`, `:308` işaretleri)*

**Sorun.** Notlarda giriş duvarının gerekçesi yok (U39; her şey girişin
arkasında); yeni hesapta 3 günlük sunucu denemesi Plus özelliklerini
mağaza alımı olmadan açıyor (`core/entitlements.py:115`); yapay zeka
sağlayıcısı politikada adıyla geçiyor (`gizlilik.html` §2) ama kutu bilerek
adsız (kararınız 2026-10-24); SMS yalnız +90 (U38).

**Sorular.** (1) Misafir önizleme (girişten önce bugünün gökyüzü) mi,
yalnız notlara gerekçe paragrafı mı — öneri: yalnız paragraf (önizleme iki
platformda ürün değişikliği). (2) Notlarda sunucu denemesi anılsın mı —
öneri: evet (inceleyici yeni hesapta Plus'ı açık görecek); 3.1.1 açısından
değerlendirmesi ölçülmedi. (3) Notlarda sağlayıcı adıyla anılsın mı —
öneri: evet (politika ile aynı söz; kutu adsız kalır). (4) SMS +90 dışına
açılsın mı — öneri: hayır; test numarası yalnız konsol alanına.
(5) Yüz okumanın veri işleyişi (U38, 5.1.2(vi)) notta anlatılsın mı —
taslak `docs/store-review-notes.md:303`'te, ölçülmüş yükü sayıyor. Öneri:
evet, B6 ile aynı sözle: oranlar saklanmaz, okuma metni "24 saat geçerli"
bir önbellekte durur (taslaktaki "cached for 24 hours" geçerlilik
süresidir, silme anı ölçülmedi — işaret `:302`). (6) Telefon doğrulaması
için inceleyiciye test numarası verilsin mi (`:273`)? Numaranın Firebase
konsolunda hâlâ tanımlı ve hiçbir hesaba bağlı olmadığı ölçülmedi; giriş
Apple ile yapılabildiği için zorunlu değil. Öneri: yalnız o ölçümden sonra
ve yalnız App Store Connect notlar alanına (numara ve kod hiçbir belgeye
yazılmaz). (7) Notlara çalışma ağacında eklenen iki kısıt cümlesi kalsın
mı: "kredi paketleri yalnız Rytho+ erişimi olan hesaba sunulur" ve "SMS
kodu şimdilik yalnız +90 numaralara gider" (`:308`; olgu ikisinde de
doğru: paketler yalnız aboneye — K2 kararı, CLAUDE.md §6 — ve
`app_en.arb:848` `phoneRegionUnsupported`)? Öneri: evet —
kalmazsa inceleyici paketleri abone olmadan arayıp bulamaz.

> **TR (1, anlamı):** Hesap gerekiyor, çünkü her kullanıcının doğum haritası, damıtılmış hafızası ve okumaları sunucuda saklanıp cihazlar arasında taşınıyor; Rytho+ ve kredi cüzdanı sunucuda, iPhone'da ve Android'de çalışıyor; arkadaş katmanı kimlik istiyor; yapay zeka kullanımı hesap başına ölçülüyor. Apple ile Giriş bunu tek dokunuş yapar.
>
> **EN (1):** An account is required because each user's birth chart, distilled memory and readings are stored on our servers and follow the user across devices; Rytho+ and the credit wallet live on the server and work on both iPhone and Android; the friends layer needs an identity; and AI usage is metered per account. Sign in with Apple makes this a single tap.

**Değişecek:** `docs/store-review-notes.md`; App Store Connect inceleme
notları. **Canlı:** gönderim günü.

### E12 · Site yayını kilidi ve gönderim günü
*(U35 okuma turu karar 3 · U37 okuma turu karar 7 · U18 okuma turu karar 8)*

> ✅ **Karar 2026-12-21 (sahip yetkisiyle):** (1) evet, (2) (a), (3) (a) (madde 2) — "Verilen kararlar".

**Sorun.** Canlı site (`e8cc253`) eski: gizlilik metni yapay zeka kutusunu
anlatmıyor. Site yayını bütün `web/` klasörünü taşıyor (`firebase.json`
`public: web`), yani tek bir sayfayı olağan yolla göndermek mümkün değil;
A + C kararınızla yayın Android paketinin yayın günü. Apple belgesine
göre dış test için gizlilik politikası adresi gerekli; incelemenin o adresi
açıp okuduğu ölçülmedi (`mac-devir.md:995-1000`, aynı "ölçülmedi" notuyla).

**Sorular.** (1) Herkese açık TestFlight ve App Store gönderimi site
yayınından SONRAYA bağlansın mı — öneri: evet. (2) Silme sayfası (A1) ya da
şikayet paneli (E7) için kilit erken kırılsın mı: (a) hayır, hepsi Android
günü **[öneri]**; (b) canlı ağaca (`e8cc253`) yalnız iki silme sayfasının
farkını ekleyen dar bir yayın — teknik olarak mümkün (iki sayfa ve
`firebase.json` HEAD'de `e8cc253` ile aynı; çalışma ağacında üçü de
değişti), ama ayrı bir dağıtım. Dar yayın şikayet panelini (E7) de
taşırsa A4a'nın silme sayfası cümlesi de aynı yayına girer. (3) Herkese
açık dış test hangi paketle açılsın: (a) iOS 58 — "Önce bunlar" listesinin
uygulama içi yarıları (B2; A4a, B4, C4 kopyaları) dış testçide doğru olur
**[öneri]**; (b) iOS 57 — dış test daha erken açılır, uygulama içi metinler
dış test boyunca 23 Ekim metni kalır (B1).

**Değişecek / Canlı:** karar maddesi; metin yok.

### E13 · Mağaza veri beyanları: Apple'da eksik üç veri, Play'de yüz oranlarının paylaşım satırı
*(`docs/store-privacy-labels.md:125` ve `:179` işaretleri, çalışma ağacı)*

**Sorun.** (1) Apple App Privacy tablosu (`docs/store-privacy-labels.md`
§2, `:113-123`) toplanan üç veriyi saymıyor; üçü de Play tablosunda
beyanlı (`:170-172`) ve gizlilik metinleri anlatıyor: yüklenen profil
fotoğrafı (`apps/mobile/lib/features/profile/avatar_editor.dart:56`,
Cloud Storage `avatars/{uid}/avatar.png`), isteğe bağlı telefon numarası
(Firebase Authentication; B5) ve tek cihaz kilidinin rastgele cihaz kimliği
(`users/{uid}/private/device`; E3). Apple tablosunda yüz oranları da yok;
oranlar saklanmadan yalnız o isteğin okumasına giriyor (B6), Apple'ın
"toplama" tanımına girip girmediği bu turda okunmadı. (2) Play tablosunda
yüz oranları satırı "Paylaşılıyor: Hayır" diyor (`:167`); oysa oranlar
okuma metni üretilsin diye yapay zeka sağlayıcısına gidiyor
(`backend/services/report_service.py:1152-1158`), aynı sağlayıcıya giden
sohbet ve günlük satırları "Evet" işaretli (`:163`, `:168`) ve belgenin
kendi kuralı "uygulama dışına giden veriyi Play paylaşım sayıyor; işaretlememek
eksik beyan olurdu" (`:216-219`).

**Seçenekler.** (1) Apple: (a) üç veri eklenir — aday karşılıklar: Photos
or Videos, Contact Info → Phone Number, Identifiers → Device ID (Apple'ın
tanımlarıyla formda doğrulanır) **[öneri]**; (b) eklenmez, her biri için
gerekçe yazılır. Yüz oranları için öneri yok: Apple'ın tanımı okunup karar
verilir. (2) Play: (a) yüz oranları satırı "Paylaşılıyor: Evet (Google —
Gemini)" olur, Messages satırlarıyla aynı ölçü **[öneri]**; (b) Hayır kalır
ve gerekçesi yazılır.

**Değişecek:** `docs/store-privacy-labels.md` (§2 ve §3 tabloları); App
Store Connect App Privacy formu; Play Console Veri güvenliği formu.
**Canlı:** konsolda; App Privacy App Store gönderiminden önce.

---

## Sizden istenen

Her satıra kısa cevap yeterli; "Evet" taslağın olduğu gibi onayı demek.

"→ 2026-12-21" taşıyan satırlar sahibin yetkisiyle karara bağlandı
("Verilen kararlar"); ötekiler açık.

- **A1** — Taslak + tarih ilerlemesi: Evet / Hayır
- **A2** — Evet / Hayır → 2026-12-21: **Evet**
- **A3** — a / b (a ise doğrulama yönteminiz bir cümleyle) → 2026-12-21: **b** (a için yönteminiz gerekiyor)
- **A4a** — Evet / Hayır · ortaklık ödülü kaydı: a / b (silinmeyen kayıtlara süre isterseniz yazın) → 2026-12-21: **Evet · a**, süre yok
- **A4b** — a / b
- **A4c** — Evet / Hayır → 2026-12-21: **Evet** (sahip, uygulandıktan sonra)
- **B1** — a / b / c → 2026-12-21: **a**
- **B2** — Uygulama içi: Evet / Hayır · web'e reklam kimliği cümlesi: Evet / Hayır → 2026-12-21: **Evet · Evet**
- **B3** — a / b → 2026-12-21: **a**
- **B4** — Evet / Hayır → 2026-12-21: **Evet**
- **B5** — Evet / Hayır · istek kaydı: a / b → 2026-12-21: **Evet · b** (30 gün)
- **B6** — Evet / Hayır (yüz okuma oranları cümlesinin düzeltmesi dahil)
- **B7** — Evet / Hayır
- **B8** — Evet / Hayır · "solely": İngilizceden çıkar / Türkçeye ekle · (5) Koşullar'ın iki yönde tamamlanması: Evet / Hayır
- **B9** — a / b
- **B10** — a / b
- **B11** — süre: a / b · görünürlük: a / b
- **C1** — Evet / Hayır
- **C2** — a / b
- **C3** — a / b · (a)'da netleştirme cümlesi: Evet / Hayır
- **C4** — Evet / Hayır · mevcut kullanıcılardan yeniden onay: a / b → 2026-12-21: **Evet · a**
- **C5** — a / b
- **D1** — a / b → 2026-12-21: **a**
- **E1** — 1. aşama: Evet / Hayır · iPad'e App Store düğmesi: Evet / Hayır → 2026-12-21: 1. aşama **Evet**; iPad sorusu App Store gününe açık
- **E2** — a / b → 2026-12-21: **a**
- **E3** — 1) Evet / Hayır · 2) Evet / Hayır · 3) Evet / Hayır · 4) kabul / sayısız cümle · 5) Evet / Hayır · 6) Evet / Hayır · 7) Evet / Hayır
- **E4** — a / b / c → 2026-12-21: **a** (ölçüldü)
- **E5** — a / b
- **E6** — a / b · Play'deki iki UGC cevabı: a / b
- **E7** — 1) Evet / Hayır · 3) a / b → 2026-12-21: **1) Evet · 3) a** (11/11)
- **E8** — 1) a / b / c · 2) Evet / Hayır · 3) Evet / Hayır · 4) a / b / c · 5) Evet / Hayır
- **E9** — Evet / Hayır
- **E10** — a / b / c
- **E11** — 1) paragraf / önizleme · 2) Evet / Hayır · 3) Evet / Hayır · 4) Evet / Hayır · 5) Evet / Hayır · 6) Evet / Hayır · 7) Evet / Hayır
- **E12** — 1) Evet / Hayır · 2) a / b · 3) a (58) / b (57) → 2026-12-21: **1) Evet · 2) a · 3) a**
- **E13** — 1) a / b · 2) a / b
