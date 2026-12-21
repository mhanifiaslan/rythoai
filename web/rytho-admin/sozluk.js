/* Panelin TEK Türkçe sözlüğü: sunucudan gelen her kod (ortam, gelir olayı,
   mağaza, dönem türü, AI özelliği, dil, platform, plan, denetim eylemi,
   dikkat kalemi) ekrana BURADAN geçerek çıkar.

   NEDEN tek modül: aynı sözlükler üç dört görünümde ayrı ayrı yaşıyordu ve
   ayrışmıştı — bildirim türü listesi bir yerde altı, iki yerde dört türdü
   (`circle`/`winback` iki ekranda "—" çiziliyordu); denetim eylemi adları
   Genel'de "Eşik yaz", Sistem'de başka; dikkat kalemleri zilde ve Genel'de
   iki farklı cümleyle. Sahibin şikâyeti tam buydu: aynı şey iki ekranda iki
   adla, üstelik İngilizce kodla yan yana. Kural: görünüm KOD basmaz, bu
   modülün adını basar; bilinmeyen kod (sunucu yeni bir değer eklediyse)
   tek başına görünür ki eksik çeviri fark edilsin, uydurma bir ad almasın.

   Bu dosya görünümlerden ÖNCE yüklenir (index.html) ve yalnız veri taşır;
   DOM'a dokunmaz. */
(function () {
  'use strict';

  var RY = window.RY = window.RY || {};

  /* Haritadan YALNIZ kendi anahtarıyla okur. Düz `HARITA[k]` nesne
     prototipini de okur: sunucudan `constructor` ya da `toString` adlı bir
     kod gelseydi ham kod yerine prototipin fonksiyonu dönerdi: ekrana ad
     yerine `function toString() { [native code] }` ya da (eylem adında)
     tire basılırdı — "bilinmeyen kod ham görünür" kuralı (yukarıda) o
     adlarda çiğnenirdi. Bu modülün her harita okuması buradan geçer. */
  function kendi(harita, k) {
    if (k == null) return undefined;
    var s = String(k);
    return Object.prototype.hasOwnProperty.call(harita, s) ? harita[s] : undefined;
  }

  function adla(sozluk) {
    return function (k, yedek) {
      if (k == null || k === '') return yedek != null ? yedek : '—';
      var v = kendi(sozluk, k);
      if (v == null) v = kendi(sozluk, String(k).toUpperCase());
      if (v == null) v = kendi(sozluk, String(k).toLowerCase());
      return v != null ? (Array.isArray(v) ? v[0] : v) : String(k);
    };
  }

  /* RevenueCat ortamı. "Üretim/Sandbox" sahibe bir şey söylemiyordu; asıl
     soru "bu para gerçek mi" ve ad bunu cevaplıyor. */
  var ORTAM = { PRODUCTION: 'Gerçek alımlar', SANDBOX: 'Test alımları' };

  /* RevenueCat olay türleri — webhook'un gönderdiği tam küme. */
  var OLAY = {
    INITIAL_PURCHASE: 'İlk satın alma', RENEWAL: 'Yenileme', CANCELLATION: 'İptal',
    EXPIRATION: 'Sona erme', BILLING_ISSUE: 'Ödeme sorunu', REFUND: 'İade',
    TRIAL_STARTED: 'Deneme başladı', TRIAL_CONVERTED: 'Denemeden aboneliğe',
    NON_RENEWING_PURCHASE: 'Kredi paketi', PRODUCT_CHANGE: 'Plan değişikliği',
    UNCANCELLATION: 'İptal geri alındı', SUBSCRIPTION_EXTENDED: 'Süre uzatıldı',
    SUBSCRIPTION_PAUSED: 'Abonelik duraklatıldı', TRANSFER: 'Hesap aktarımı',
    TEMPORARY_ENTITLEMENT_GRANT: 'Geçici erişim'
  };

  var MAGAZA = {
    PLAY_STORE: 'Google Play', APP_STORE: 'App Store', MAC_APP_STORE: 'Mac App Store',
    STRIPE: 'Stripe', PROMOTIONAL: 'Promosyon', AMAZON: 'Amazon',
    RC_BILLING: 'Web ödemesi', TEST_STORE: 'Test mağazası', '-': 'Bilinmiyor'
  };

  /* RevenueCat `period_type`. */
  var DONEM_TURU = { NORMAL: 'Normal', TRIAL: 'Deneme', INTRO: 'Tanıtım', PROMOTIONAL: 'Promosyon',
                     PREPAID: 'Ön ödemeli' };

  /* AI özellik anahtarı (usageEvents.feature) → ad. */
  var OZELLIK = {
    chat: 'Sohbet', signal: 'Sinyal paketi', natal: 'Doğum haritası raporu',
    iching: 'I Ching', iching_verdict: 'I Ching hükmü', face: 'Yüz okuma',
    bazi: 'BaZi', dyad: 'İkili dinamik', synastry: 'Sinastri', relationship: 'İlişki',
    birth_hexagram: 'Doğum heksagramı', solar_return: 'Yıl haritası',
    progressions: 'Progresyon', calendar: 'Takvim', daily: 'Günlük okuma',
    horoscope: 'Burç yorumu', memory_extract: 'Hafıza çıkarımı',
    push_daily: 'Sabah bildirimi', unknown: 'Bilinmeyen özellik'
  };

  var DIL = { tr: 'Türkçe', en: 'İngilizce', de: 'Almanca', fr: 'Fransızca',
              es: 'İspanyolca', ar: 'Arapça', ru: 'Rusça' };

  var PLATFORM = { android: 'Android', ios: 'iOS', web: 'Web' };

  var PLAN = { free: 'Ücretsiz', trial: 'Deneme', plus: 'Rytho+' };

  /* Geri bildirim durumu ve türü — denetim izinde (feedback.update) de
     görünüyor, o yüzden görünümün içinde değil burada. */
  var GB_DURUM = { new: 'Yeni', in_review: 'İnceleniyor', closed: 'Kapandı' };
  var GB_TUR = { bug: 'Hata', suggestion: 'Öneri', other: 'Diğer' };

  /* Şikayet sebebi — anahtar uygulamanın yazdığı dilden bağımsız kod
     (`apps/mobile/lib/core/safety.dart` `kReportReasons`), etiket
     uygulamanın Türkçe metniyle AYNI (`app_tr.arb` reportReason*): sahip
     panelde kullanıcının seçtiği cümleyi görür. Küme eşitliğini
     `backend/tests/test_sikayetler.py::test_sebep_kumesi_uygulamayla_ayni`
     tutuyor. Bilinmeyen sebep (eski Türkçe etiketli
     kayıt ya da değiştirilmiş istemcinin serbest metni) ham görünür. */
  var SIKAYET_SEBEP = {
    spam: 'Spam veya yanıltıcı içerik',
    harassment: 'Hakaret veya taciz',
    inappropriate: 'Uygunsuz / rahatsız edici içerik',
    other: 'Diğer'
  };
  /* Şikayet durumu ve çözümü — denetim izinde (report.update) de görünür.
     Küme `admin_service.SIKAYET_DURUMLARI` / `SIKAYET_COZUMLERI`. */
  var SIKAYET_DURUM = { open: 'Açık', resolved: 'Çözüldü' };
  var SIKAYET_COZUM = {
    no_action: 'İşlem gerekmedi',
    account_disabled: 'Hesap devre dışı bırakıldı',
    account_deleted: 'Hesap silindi',
    other: 'Diğer'
  };

  /* Denetim eylemi → [kod, ad, ikon, ikon sınıfı, rozet türü?]. Küme iki
     yazandan: `api/admin.py` `_audit(...)` (yönetici işlemi; ad bir İŞLEM
     adıdır — ne yapıldı) ve `api/billing.py` webhook izi (`adminUid:
     'system'`; ad ELLE YAPILACAK İŞİ söyler, çünkü o kayıt yalnız bir
     insanın bakması gereken durumda yazılır). Webhook izleri sözlükte
     yokken Sistem sekmesinde ham kodla ve gri rozetle görünüyordu: parası
     alınıp kredisi yüklenmemiş kullanıcının izi sıradan bir kayıt gibi
     dururdu. Beşinci öğe denetim rozetinin türü (`sistem.js`
     `eylemTuru`); yoksa rozet koddan tahmin edilir. Kümenin iki yazanla
     eşitliğini `backend/tests/test_panel_sozluk_kapsami.py` tutuyor. */
  var EYLEMLER = [
    ['user.credit', 'Kredi verme', 'jeton', 'altin'],
    ['user.disable', 'Hesabı devre dışı bırakma', 'kilit', 'kirmizi'],
    ['user.enable', 'Hesabı yeniden açma', 'basari', 'yesil'],
    ['user.delete', 'Hesap silme', 'cop', 'kirmizi'],
    ['user.auth_link', 'Giriş bağlantısı üretme', 'anahtar', ''],
    ['device.release', 'Cihaz kilidini sıfırlama', 'cihaz', ''],
    ['config.min_build', 'Zorunlu güncelleme eşiği', 'sistem', 'altin'],
    ['config.notice', 'Panel duyurusu', 'duyuru', ''],
    ['notify.dry_run', 'Bildirim provası', 'zil', ''],
    ['notify.test_send', 'Test bildirimi', 'gonder', ''],
    ['feedback.update', 'Geri bildirim güncelleme', 'geribildirim', ''],
    ['feedback.reply', 'Geri bildirime yanıt', 'gonder', ''],
    ['report.update', 'Şikayet güncelleme', 'bayrak', ''],
    ['partner.create', 'Ortak ekleme', 'ortaklar', 'yesil'],
    ['partner.update', 'Ortak güncelleme', 'ortaklar', ''],
    ['partner.code', 'Ortak bağlantısı üretme', 'ortaklar', 'altin'],
    ['partner.access', 'Ortak panosu erişimi', 'anahtar', ''],
    ['partner.payout', 'Ortak ödemesi', 'gelir', 'altin'],
    ['export.users', 'Kullanıcı listesi indirme', 'indir', ''],
    ['export.revenue', 'Gelir listesi indirme', 'indir', ''],
    ['stats.collect', 'İstatistik toplama', 'yenile', ''],
    ['stats.recompute', 'Geçmiş günleri yeniden hesaplama', 'gelir', ''],
    // Ödeme webhook'u (billing.py). İade geri alması eşleşmediğinde kredi
    // YÜKLENMEDİ; elle iş cüzdanın `durum`una göre değişir ve kimi durumda
    // birbirinin tersidir (`_GERI_ALMA_IZI` yorumu) — o yüzden her ad ayrı.
    ['billing.refund_reversal_untraceable', 'İade geri alması: işlem kimliği yok — kredi yüklenmedi, iadeyi elle bul', 'iade', 'altin', 'uyari'],
    ['billing.refund_reversal_no_debit_for_txn', 'İade geri alması: bu kimlikle iade kaydı yok — kredi yüklenmedi, iade kayıtlarına bak', 'iade', 'altin', 'uyari'],
    ['billing.refund_reversal_already_reversed', 'İade geri alması: iade zaten geri yüklenmiş — elle kredi VERME', 'iade', 'altin', 'uyari'],
    ['billing.refund_reversal_unlinked', 'İade geri alması bağlanamadı — kredi yüklenmedi, düşülen miktara göre elle karar ver', 'iade', 'altin', 'uyari'],
    ['billing.refund_reversal_lookup_failed', 'İade geri alması: iade kaydı aranamadı — kredi yüklenmedi, iade kayıtlarına bak', 'iade', 'altin', 'uyari'],
    ['billing.refund_reversal_unmatched', 'İade geri alması eşleşmedi — kredi yüklenmedi, elle incele', 'iade', 'altin', 'uyari'],
    ['billing.unknown_pack', 'Bilinmeyen paket alımı — para alındı, kredi yüklenmedi; ürün kimliğini denetle', 'jeton', 'altin', 'uyari'],
    // Abonelik devri (TRANSFER) REST yedeği. Hepsi olay+hedef başına TEK
    // doküman ve hep SON sonucun adını taşır (`billing._rest_izi`).
    ['billing.transfer_kaynak_yok', 'Abonelik devri yazılmadı: RevenueCat anahtarı tanımsız — erişimi RevenueCat\'te elle bak', 'kullanici', 'altin', 'uyari'],
    ['billing.transfer_rest_musteri_yok', 'Abonelik devri yazılmadı: RevenueCat hedef hesabı tanımıyor — proje kimliğini denetle', 'kullanici', 'altin', 'uyari'],
    ['billing.transfer_rest_yazilmadi', 'Abonelik devri yazılmadı: yazılabilir Plus yetkisi okunamadı — RevenueCat\'te elle bak', 'kullanici', 'altin', 'uyari'],
    ['billing.transfer_rest_gecici', 'Abonelik devri bekliyor: RevenueCat geçici okunamadı — denemeler biterse elle bak', 'kullanici', 'altin', 'uyari'],
    ['billing.transfer_rest_hatasi', 'Abonelik devri yazılmadı: RevenueCat kalıcı hata — RevenueCat\'te elle bak', 'kullanici', 'altin', 'uyari'],
    // Önceki denemeleri hatalı izin SONUÇLANMIŞ hâli (`_rest_izini_coz`):
    // elle iş yok, sonuç "Sonuç" parametresinde. Uyarı rengi verilseydi
    // çözülmüş kayıt, çözülmemiş gibi sunulurdu.
    ['billing.transfer_rest_cozuldu', 'Abonelik devri sonuçlandı (önceki deneme hatalıydı)', 'kullanici', '', 'notr']
  ];
  var EYLEM = {};
  EYLEMLER.forEach(function (x) { EYLEM[x[0]] = x; });

  /* Denetim kaydı `params` anahtarları → ad. Değerler `parametreDegeri`
     ile ayrıca çevrilir (ortam, tür, durum, iade geri alma sebebi,
     evet/hayır). Küme iki yazanın `params` anahtarlarından (admin.py
     `_audit` + ortak düzeltmesinde `PartnerPatch` alanları, billing.py
     webhook izi); eksik anahtar Sistem'de İngilizce kodla görünürdü.
     Bekçi `test_panel_sozluk_kapsami.py`. Ödeme kimlikleri (`iban`,
     `taxId`) izde değil "<N hane — gizlendi>" işaretiyle durur
     (`admin._ortak_izi_maskele`); ad yalnız alanın DEĞİŞTİĞİNİ söyler. */
  var PARAMETRE = {
    reason: 'Gerekçe', email: 'E-posta', type: 'Tür', force: 'Saat penceresi yok sayıldı',
    filters: 'Süzgeçler', days: 'Gün', env: 'Ortam', amount: 'Miktar', kind: 'Bağlantı türü',
    fid: 'Kayıt', status: 'Durum', pushSent: 'Bildirim gitti', text: 'Metin',
    level: 'Seviye', cleared: 'Duyuru kaldırıldı', min_build: 'Eşik', name: 'Ad', partnerId: 'Ortak', code: 'Kod',
    grant: 'Erişim', from: 'Başlangıç', to: 'Bitiş', date: 'Gün', currency: 'Para birimi',
    rewardTry: 'Ödül (₺)', active: 'Aktif', contact: 'İletişim', uid: 'Hesap',
    // Adlar Ortaklar ekranındaki form etiketleriyle aynı. `sharePercent`
    // dokümanda durur ama hakedişe GİRMEZ (ortaklar.js başlığı): "Pay"
    // diye yazmak hesaba giren bir sayı gibi gösterirdi.
    sharePercent: 'Yüzde payı (hesaba girmez)', notes: 'Not', taxId: 'Vergi kimliği', iban: 'IBAN',
    minPayoutTry: 'Ödeme alt sınırı (₺)', payoutCurrency: 'Ödeme birimi',
    bonusTokens: 'Kullanıcıya ek kredi',
    plan: 'Plan', language: 'Dil', platform: 'Platform', disabled: 'Devre dışı',
    activeSince: 'Şu tarihten beri aktif',
    durum: 'Eşleşmeme sebebi', rid: 'Şikayet', resolution: 'Çözüm',
    hasNote: 'Not eklendi',
    // Webhook izi (billing.py). `neden`/`sonuc` RevenueCat yedeğinin ham
    // sınıf adlarıdır (ör. `musteri-yok`, `aktif/olay-kaydi-guncel`):
    // çevrilmez, uydurma bir Türkçe karşılık ölçülenden fazlasını söylerdi.
    productId: 'Ürün kimliği', eventId: 'Olay kimliği', transactionId: 'İşlem kimliği',
    iadeDusulen: 'İadede düşülen', neden: 'Neden', deneme: 'Deneme sayısı', sonuc: 'Sonuç'
  };
  var SEVIYE = { info: 'Bilgi', warn: 'Uyarı' };
  var BAGLANTI = { reset: 'Şifre sıfırlama', verify: 'E-posta doğrulama' };

  /* Eşleşmeyen iade geri almasının sebebi (`wallet.reverse_refund` `durum`).
     İki yerde görünür: Kullanıcı 360 defter notu ve Sistem sekmesinde
     webhook izinin (`api/billing._GERI_ALMA_IZI`) `durum` parametresi. Tek
     kopya burada; Sistem eskiden ham adı basıyordu ve `dusulmus_iade_yok`
     ("düşülmüş iade yok") ölçülenden fazlasını söylüyordu — ölçülen
     yalnız "bu işlem kimliğini taşıyan iade kaydı yok". Metin ÖLÇÜLENİ
     söyler. Tanınmayan durum ham adıyla döner (iz kaybolmasın); nesne
     prototipindeki adlar (`toString`…) haritadan OKUNMAZ, ham kalır. */
  var GERI_ALMA_DURUMU = {
    islem_kimligi_yok: 'olayda işlem kimliği yok',
    dusulmus_iade_yok: 'bu işlem kimliğiyle iade kaydı yok',
    zaten_geri_alindi: 'bu iade zaten geri yüklenmiş',
    urun_farkli: 'bağlı iade başka ürünün',
    baglanti_yok: 'iade kaydı var, bağlantısı yok',
    olculemedi: 'iade kaydı aranamadı'
  };
  function geriAlmaSebebi(d) {
    if (d == null || d === '') return '';
    var v = kendi(GERI_ALMA_DURUMU, d);
    return v != null ? v : String(d);
  }

  /* Dikkat zili kalemleri (admin_service.attention `tur`). Eski/alternatif
     anahtarlar aynı kaleme bağlanır; rota ve seviye sunucudan gelirse o
     kazanır, buradaki yalnız yedek. */
  var DIKKAT = {
    failedPushesToday: { etiket: 'Başarısız bildirim (bugün)', alt: 'Bugünkü koşularda geçersiz cihaz jetonu', href: '#/bildirimler', tur: 'uyari' },
    billingIssues7d: { etiket: 'Ödeme sorunu (7 gün)', alt: 'Mağazanın bildirdiği tahsilat sorunları · gerçek alımlar', href: '#/gelir', tur: 'uyari' },
    trialsExpiring3d: { etiket: 'Bitmek üzere olan deneme (3 gün)', alt: 'Dönüşüm fırsatı', href: '#/kullanicilar?plan=trial', tur: 'bilgi' },
    // U29: iki eşik, iki sayım. `belowMin` varsayılan eşiğin sayımıdır ve
    // iOS'u DIŞLAR (`app_gate.count_below`); adı "tüm kullanıcılar" derse
    // iOS kalemiyle yan yana aynı kişiler iki kez sayılmış gibi okunurdu.
    belowMin: { etiket: 'Eşik altı sürüm (Android ve platform bildirmeyen)', alt: 'iOS dışındaki uygulamalarda zorunlu güncelleme eşiğinin altındakiler · iOS kendi eşiğiyle ayrı sayılır', href: '#/sistem', tur: 'bilgi' },
    belowMinUnmeasured: { etiket: 'Eşik altı sürüm ölçülemedi', alt: 'Sayım yürütülemedi — veritabanı dizini hazır mı? (Sistem)', href: '#/sistem', tur: 'uyari' },
    belowMinIos: { etiket: 'Eşik altı iOS sürümü', alt: 'iOS\'ta iOS eşiğinin altındaki kullanıcılar', href: '#/sistem', tur: 'bilgi' },
    belowMinIosUnmeasured: { etiket: 'Eşik altı iOS sürümü ölçülemedi', alt: 'iOS sayımı yürütülemedi — veritabanı dizini hazır mı? (Sistem)', href: '#/sistem', tur: 'uyari' },
    disabledTotal: { etiket: 'Devre dışı hesap', alt: 'Girişi kapatılmış hesaplar', href: '#/kullanicilar?disabled=true', tur: 'bilgi' },
    rollupStale: { etiket: 'İstatistik özeti bayat', alt: 'Son toplamadan bu yana geçen saat', href: '#/sistem', tur: 'hata' },
    newFeedback: { etiket: 'Yeni geri bildirim', alt: 'Uygulama içi · yanıt bekliyor', href: '#/geribildirim?status=new', tur: 'bilgi' },
    openReports: { etiket: 'Açık şikayet', alt: 'Kullanıcı şikayetleri · inceleme bekliyor', href: '#/sikayetler', tur: 'uyari' },
    openReportsUnmeasured: { etiket: 'Açık şikayet sayısı ölçülemedi', alt: 'Sayım yürütülemedi · liste için Şikayetler', href: '#/sikayetler', tur: 'uyari' }
  };
  var DIKKAT_TAKMA = {
    failedPush: 'failedPushesToday', pushFailed: 'failedPushesToday',
    billingIssue: 'billingIssues7d', billingIssues: 'billingIssues7d',
    trialExpiring: 'trialsExpiring3d', trialsExpiring: 'trialsExpiring3d',
    belowMinBuild: 'belowMin', belowBuild: 'belowMin',
    disabled: 'disabledTotal', disabledUsers: 'disabledTotal',
    staleRollup: 'rollupStale'
  };
  function dikkat(k) {
    return kendi(DIKKAT, k) || kendi(DIKKAT, kendi(DIKKAT_TAKMA, k)) || null;
  }

  /* Bildirim türleri: liste `bildirimler.js`teki TURLER'dir ve oradan
     kaydedilir. Neden orada: `test_notify_turleri_tek_kaynak` kümeyi O
     dosyadaki literal listeye çiviliyor (sunucunun RUN_TYPES'ıyla aynı
     küme). Listeyi buraya taşımak bekçiyi kör bırakırdı; ikinci bir kopya
     tutmak ise bu modülün var olma sebebini bozardı. Okuyanlar (Sistem,
     Kullanıcı 360) çizim anında okur — o an bütün betikler yüklenmiştir. */
  var bildirimListesi = [];
  var BILDIRIM = {};
  function bildirimTurleriKaydet(liste) {
    bildirimListesi = (liste || []).slice();
    BILDIRIM = {};
    bildirimListesi.forEach(function (t) { BILDIRIM[t.deger] = t.etiket; });
  }

  /* Zamanlanmış bildirim koşusunun son durumu (`notifyRuns.lastStatus`,
     `notify_runner.RunResult.status`). İki "tamamen düştü" adı sunucuda
     uca 503 döndüren kararla aynı — panelde de kırmızı okunmalı. */
  var KOSU_DURUMU = {
    ok: 'tamam', 'dry-run': 'prova',
    'uretim-tamamen-dustu': 'metin üretimi tamamen düştü',
    'gonderim-tamamen-dustu': 'gönderim tamamen düştü'
  };

  function evetHayir(v) { return v === true ? 'evet' : (v === false ? 'hayır' : v); }

  function parametreDegeri(anahtar, v) {
    if (typeof v === 'boolean') return evetHayir(v);
    var s = String(v);
    if (anahtar === 'env') return kendi(ORTAM, s) || s;
    if (anahtar === 'type') return kendi(BILDIRIM, s) || kendi(GB_TUR, s) || kendi(OLAY, s) || s;
    // Durum kodları iki kümede ayrık (new/in_review/closed ↔ open/resolved);
    // aynı `status` anahtarı feedback.update ve report.update izinde ortak.
    if (anahtar === 'status') return kendi(GB_DURUM, s) || kendi(SIKAYET_DURUM, s) || s;
    if (anahtar === 'resolution') return kendi(SIKAYET_COZUM, s) || s;
    if (anahtar === 'level') return kendi(SEVIYE, s) || s;
    if (anahtar === 'kind') return kendi(BAGLANTI, s) || s;
    if (anahtar === 'plan') return kendi(PLAN, s) || s;
    if (anahtar === 'language') return kendi(DIL, s) || s;
    if (anahtar === 'platform') return kendi(PLATFORM, s) || s;
    if (anahtar === 'durum') return geriAlmaSebebi(s);
    return s;
  }

  RY.sozluk = {
    ORTAM: ORTAM, OLAY: OLAY, MAGAZA: MAGAZA, DONEM_TURU: DONEM_TURU, OZELLIK: OZELLIK,
    DIL: DIL, PLATFORM: PLATFORM, PLAN: PLAN, GB_DURUM: GB_DURUM, GB_TUR: GB_TUR,
    SIKAYET_SEBEP: SIKAYET_SEBEP, SIKAYET_DURUM: SIKAYET_DURUM, SIKAYET_COZUM: SIKAYET_COZUM,
    EYLEMLER: EYLEMLER, SEVIYE: SEVIYE, BAGLANTI: BAGLANTI,
    ortamAdi: adla(ORTAM),
    olayAdi: adla(OLAY),
    magazaAdi: adla(MAGAZA),
    donemTuruAdi: adla(DONEM_TURU),
    ozellikAdi: adla(OZELLIK),
    dilAdi: adla(DIL),
    platformAdi: adla(PLATFORM),
    planAdi: adla(PLAN),
    gbDurumAdi: adla(GB_DURUM),
    gbTurAdi: adla(GB_TUR),
    /* `adla` büyük/küçük harf yedeği yapıyor; sebep ham dizge olabildiği
       için burada yalnız tam eşleşme — prototip adları (`toString`) da
       haritadan okunmaz. */
    sikayetSebepAdi: function (k) {
      if (k == null || k === '') return '—';
      var v = kendi(SIKAYET_SEBEP, k);
      return v != null ? v : String(k);
    },
    sikayetDurumAdi: adla(SIKAYET_DURUM),
    sikayetCozumAdi: adla(SIKAYET_COZUM),
    kosuDurumAdi: function (k) { return kendi(KOSU_DURUMU, k) || String(k || '—'); },
    eylemAdi: function (k) { var x = kendi(EYLEM, k); return x ? x[1] : String(k || '—'); },
    eylem: function (k) { return kendi(EYLEM, k) || [k, String(k || '—'), 'denetim', '']; },
    parametreAdi: function (k) { return kendi(PARAMETRE, k) || String(k); },
    parametreDegeri: parametreDegeri,
    geriAlmaSebebi: geriAlmaSebebi,
    evetHayir: evetHayir,
    dikkat: dikkat,
    bildirimTurleriKaydet: bildirimTurleriKaydet,
    bildirimTurleri: function () { return bildirimListesi.slice(); },
    bildirimAdi: function (k) { return kendi(BILDIRIM, k) || String(k || '—'); }
  };
})();
