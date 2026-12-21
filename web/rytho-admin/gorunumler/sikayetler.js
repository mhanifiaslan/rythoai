/* Şikayetler (U37): uygulamadaki "Şikayet et" kayıtları. Uygulamada iki
   giriş var ve ikisi aynı kaydı yazar (`core/safety.dart` submitReport):
   Çevrem'de bir kişinin sayfasındaki menü (`friend_detail_screen.dart`) ve
   Çevrem'deki "Gelen davetler" kartının menüsü (`friends_screen.dart`
   GelenIstekKarti → showFriendSafetySheet) — ikincisinde davet KABUL
   EDİLMEDEN de şikayet edilebilir, yani şikayet edilen kişi şikayet edenin
   çevresinde olmayabilir. Eskiden burada yalnız "profilden" yazıyordu ve
   davetten gelen kaydı okuyan, olmayan bir arkadaşlık arardı.
   Liste + yan panelde ayrıntı; durum (Açık / Çözüldü), çözüm kodu ve iç
   not. Sahip ve destek aynı yetkiyle çalışır.

   Uygulama kullanıcıya "Şikayetin ekibimiz tarafından incelenir" diyor
   (app_tr.arb reportNote). Bu ekrandan önce şikayetleri görmenin tek yolu
   Firebase konsoluydu ve dikkat zili onları hiç saymıyordu.

   Bu görünüm hesaba DOKUNMAZ. Devre dışı bırakma ve silme Kullanıcı 360'ta
   (sahip yetkisi, ön-izli denetim izi) duruyor; buradan oraya bağlantı
   verilir. Ad/fotoğraf sıfırlama gibi bir moderasyon eylemi henüz YOK —
   o yüzden çözüm listesinde de yok (ölçülmeyen söylenmez).

   Rotalar:
   - #/sikayetler?status → liste. status ∈ open (varsayılan) | resolved |
     all. Süzgeç adres çubuğuna SESSİZ yazılır.
   - #/sikayetler/{id} → liste + o kaydın yan paneli açık.

   Uçlar (hepsi /api/v1/admin, yanıtlar {status:'ok', …} sargılı):
   - GET   /reports?status&limit≤100&cursor → {items:[{id, createdAt,
     reason, targetType, status, resolution, resolvedAt, updatedAt,
     noteCount, reporter:{uid, displayName, username, exists, gecersiz?},
     target:{uid, displayName, username, exists, gecersiz?, authDisabled,
     photoUrl, hasPhoto}}], nextCursor, scanCapped}
     `gecersiz: true` → kayıttaki kimlik geçerli bir kullanıcı kimliği
     değil (değiştirilmiş bir istemci "/" içeren bir yol yazabilir). Böyle
     bir hesap olamaz; ne ad ne 360 bağlantısı verilir — bağlantı, kimliği
     bir hesapmış gibi sunardı.
   - GET   /reports/{id} → satır + notes + targetReportCount +
     reporterReportCount
   - PATCH /reports/{id} {status?, resolution?, note?} → güncel satır
   Dikkat zili: {tur:'openReports', sayi, rota:'#/sikayetler'}.

   E-posta bu ekranda BİLEREK yok: moderasyon için gerekmiyor ve şikayet
   kaydı hesap silmede de kalıyor (asgari veri). Gerekirse Kullanıcı 360. */
(function () {
  'use strict';

  var RY = window.RY;
  RY.gorunumler = RY.gorunumler || {};

  var SAYFA = 50;
  var NOT_MAX = 300;          // = backend ReportPatch.note max_length
  var SEBEP_KIRP = 60;        // bilinmeyen (ham) sebep metni kırpılır

  // Adlar sözlükte (sozluk.js): denetim izi de report.update kaydını aynı
  // adla gösteriyor. Burada yalnız sıra ve rozet rengi.
  var DURUMLAR = [
    { deger: 'open', etiket: RY.sozluk.SIKAYET_DURUM.open, rozet: 'uyari' },
    { deger: 'resolved', etiket: RY.sozluk.SIKAYET_DURUM.resolved, rozet: 'notr' }
  ];
  var DURUM_ADI = {}, DURUM_ROZET = {};
  DURUMLAR.forEach(function (d) { DURUM_ADI[d.deger] = d.etiket; DURUM_ROZET[d.deger] = d.rozet; });
  var COZUMLER = Object.keys(RY.sozluk.SIKAYET_COZUM).map(function (k) {
    return { deger: k, etiket: RY.sozluk.SIKAYET_COZUM[k] };
  });

  function yol(id) { return '/api/v1/admin/reports/' + encodeURIComponent(id); }

  function hataToast(h) {
    var m = RY.hataMetni(h);
    if (m) RY.b.toast(m, 'hata');
  }

  function kirp(metin, n) {
    var s = String(metin == null ? '' : metin).replace(/\s+/g, ' ').trim();
    return s.length > n ? s.slice(0, n - 1) + '…' : s;
  }

  function durumRozeti(b, s) { return b.rozet(DURUM_ADI[s] || String(s || '—'), DURUM_ROZET[s] || 'notr'); }

  /* Sebep: bilinen kod sözlük etiketiyle; bilinmeyen ham dizge (kural
     yalnız ≤500 karakter diyor) kaçışlanıp kırpılarak ve "kayıtlı değer"
     işaretiyle — değiştirilmiş bir istemcinin yazdığı metin etiket gibi
     görünmesin. */
  function sebepHtml(b, k) {
    var r = k.reason;
    if (r == null || r === '') return '<span class="dipnot">—</span>';
    if (Object.prototype.hasOwnProperty.call(RY.sozluk.SIKAYET_SEBEP, String(r))) {
      return b.e(RY.sozluk.sikayetSebepAdi(r));
    }
    return '<span class="mono" title="Kayıtlı değer (bilinen bir sebep kodu değil): ' + b.e(kirp(r, 300)) + '">' +
      b.e(kirp(r, SEBEP_KIRP)) + '</span>';
  }

  /* Kişi: `exists` true → ad + @kullanıcı adı + 360 bağlantısı; false →
     "silinmiş hesap" (uid durur, iz sürülebilsin); null → okunamadı;
     `gecersiz` → kimlik bir hesap kimliği bile değil. `gecersiz` ÖNCE
     bakılır: o kayıtta `exists` bir hesabın durumunu anlatmaz; "Okunamadı"
     ya da "Silinmiş hesap" yazmak ortada bir hesap varmış gibi gösterirdi. */
  function kisiAdi(p) {
    if (!p || !p.uid) return '—';
    if (p.gecersiz === true) return 'Geçersiz kayıt';
    if (p.exists === false) return 'Silinmiş hesap';
    if (p.exists == null) return 'Okunamadı';
    return p.displayName || (p.username ? '@' + p.username : 'Adsız');
  }

  var GECERSIZ_IPUCU = 'Kayıttaki kimlik geçerli bir kullanıcı kimliği değil';

  function kisiHucresi(b, p) {
    p = p || {};
    if (!p.uid) return '<span class="dipnot">—</span>';
    var ad = kisiAdi(p);
    var alt = p.exists && p.username && p.displayName ? '@' + p.username : p.uid;
    var rozet = p.authDisabled ? ' ' + b.rozet('devre dışı', 'notr') : '';
    if (p.gecersiz === true) {
      return '<span class="gb-kisi" title="' + b.e(GECERSIZ_IPUCU) + '"><span class="dipnot">' + b.e(ad) +
        '</span><span class="mono">' + b.e(kirp(p.uid, 60)) + '</span></span>';
    }
    if (p.exists === false) {
      return '<span class="gb-kisi"><span class="dipnot">' + b.e(ad) + '</span><span class="mono">' + b.e(p.uid) + '</span></span>';
    }
    return '<a href="' + b.e(RY.rotaBagi('kullanicilar', [p.uid])) + '" class="gb-kisi" title="Kullanıcı ayrıntısı">' +
      b.e(ad) + rozet + '<span class="mono">' + b.e(alt) + '</span></a>';
  }

  function sayimMetni(n) {
    var s = Number(n);
    return isFinite(s) && s >= 0 ? RY.b.sayi(s) : '—';
  }

  /* ---------------- Rota durumu ---------------- */

  function durumOku(params) {
    params = params || {};
    var status = String(params.status || 'open');
    if (status !== 'all' && !DURUM_ADI[status]) status = 'open';
    return { status: status };
  }

  function paramsTemizle(d) {
    var p = {};
    if (d.status && d.status !== 'open') p.status = d.status;
    return p;
  }

  /* =====================================================================
     Yan panel — ayrıntı
     ===================================================================== */

  function detayAc(id, satir, sec) {
    var b = RY.b;
    sec = sec || {};
    var doc = satir || { id: id };
    var govde = b.el('<div class="sutun gb-detay"></div>');
    var panel = b.yanPanel({
      baslik: 'Şikayet', icerik: govde, genislik: 600, sinif: 'gb-panel',
      odak: '#sk-durum-form select',
      onKapat: function () { if (sec.onKapat) sec.onKapat(); }
    });

    var durumF = null, notF = null;
    // Durum formuna en son YAZILAN sunucu değerleri, formun kendi geri
    // okuduğu biçimde (`degerler()`): seçenekte olmayan bir çözüm kodu
    // select'te '' okunur; ham değerle kıyaslansaydı form hep "değişmiş"
    // sayılır ve bir daha hiç eşitlenmezdi.
    var durumTaban = null;
    // Başarılı her PATCH'te artar; `tamYukle` bayat cevabı bununla tanır.
    var yazimSayaci = 0;

    function durumKirli() {
      if (!durumF || !durumTaban) return false;
      var d = durumF.degerler();
      return d.status !== durumTaban.status || d.resolution !== durumTaban.resolution;
    }

    /* Durum formunu kayda eşitler — ama kaydedilmemiş bir seçimi EZMEDEN.
       Eskiden her yenileme formu yeniden yazıyordu: Durum'u "Çözüldü"ye
       alıp Kaydet'e basmadan not ekleyen yöneticinin seçimi sessizce
       "Açık"a dönüyor, geç gelen tam kayıt (tamYukle) da aynısını
       yapıyordu. Zorla yazım yalnız durum PATCH'inden sonra: o an formdaki
       değer zaten sunucuya gitmiş ve sunucunun cevabı onun yerini alır. */
    function durumFormunuEsitle(zorla) {
      if (!durumF) return;
      if (!zorla && durumKirli()) return;
      durumF.ayarla({ status: doc.status || 'open', resolution: doc.resolution || '' });
      var d = durumF.degerler();
      durumTaban = { status: d.status, resolution: d.resolution };
    }

    function yenile(yeni, durumZorla) {
      if (yeni && typeof yeni === 'object') {
        doc = Object.assign({}, doc, yeni);
        if (sec.onDegis) sec.onDegis(doc);
      }
      var bas = govde.querySelector('#sk-bas');
      var odakIcerde = bas.contains(document.activeElement);
      bas.innerHTML = basHtml();
      if (odakIcerde) panel.el.focus();
      govde.querySelector('#sk-notlar').innerHTML = notlarHtml();
      var sayac = govde.querySelector('#sk-not-sayac');
      sayac.innerHTML = Array.isArray(doc.notes) ? b.etiket(String(doc.notes.length)) : '';
      durumFormunuEsitle(!!durumZorla);
    }

    /* Hedefin fotoğrafı: sunucu yalnız bilinen iki kaynaktan (Storage,
       Google hesap fotoğrafı) gelen https bağlantısını veriyor; öteki
       durumda `photoUrl` null, `hasPhoto` true → "fotoğraf var, burada
       gösterilmiyor". `referrerpolicy` panel adresini dışarı taşımasın. */
    function fotoHtml(p) {
      if (p && p.photoUrl) {
        return '<img class="avatar buyuk" src="' + b.e(p.photoUrl) + '" alt="Şikayet edilen kişinin profil fotoğrafı" ' +
          'referrerpolicy="no-referrer" loading="lazy" style="object-fit: cover;">';
      }
      return '<div class="avatar buyuk" aria-hidden="true">' + b.e(b.basHarfler(p && p.displayName, p && p.username)) + '</div>';
    }

    function kisiBolumu(baslik, p, hedefMi) {
      p = p || {};
      var gecersiz = p.gecersiz === true;
      var satirlar = '<b>' + b.e(kisiAdi(p)) + '</b>' +
        (!gecersiz && p.exists && p.username ? '<span class="mono">@' + b.e(p.username) + '</span>' : '') +
        (gecersiz
          ? '<span class="mono dipnot" title="' + b.e(GECERSIZ_IPUCU) + '">' + b.e(kirp(p.uid, 60)) + '</span>'
          : '<span class="mono dipnot" title="Kullanıcı kimliği">' + b.e(p.uid || '—') + '</span>');
      var ek = '';
      if (hedefMi && !gecersiz && p.exists) {
        ek = '<div class="rozet-grup">' +
          (p.authDisabled ? b.rozet('Hesap devre dışı', 'notr') : b.rozet('Hesap etkin', 'aktif')) +
          (p.hasPhoto && !p.photoUrl ? ' ' + b.rozet('fotoğraf var · bilinmeyen kaynak, gösterilmiyor', 'uyari') : '') +
          '</div>';
      }
      return '<section class="gb-kimlik" aria-label="' + b.e(baslik) + '">' +
        (hedefMi && !gecersiz ? fotoHtml(p) : '<div class="avatar" aria-hidden="true">' +
          b.e(gecersiz ? '?' : b.basHarfler(p.displayName, p.username)) + '</div>') +
        '<div class="gb-kim"><span class="dipnot">' + b.e(baslik) + '</span>' + satirlar + ek + '</div>' +
        // Okunamayan (exists null) hesapta da bağlantı var: hesap büyük
        // olasılıkla duruyor, 360 kendi okumasını yapar. Silinmişte ve
        // geçersiz kimlikte yok: ikisinde de açılacak bir hesap yok.
        (p.uid && !gecersiz && p.exists !== false ? '<a class="buton ikincil kucuk" href="' + b.e(RY.rotaBagi('kullanicilar', [p.uid])) + '">' +
          b.ik('kullanici', 14) + 'Ayrıntı</a>' : '') +
        '</section>';
    }

    function basHtml() {
      var cozum = doc.resolution ? RY.sozluk.sikayetCozumAdi(doc.resolution) : '—';
      return kisiBolumu('Şikayet edilen', doc.target, true) +
        kisiBolumu('Şikayet eden', doc.reporter, false) +
        '<div class="rozet-grup">' + durumRozeti(b, doc.status) + '</div>' +
        '<dl class="alan-liste">' +
        '<dt>Sebep</dt><dd>' + sebepHtml(b, doc) + '</dd>' +
        '<dt>Tarih</dt><dd>' + b.e(b.tarih(doc.createdAt, true)) + ' · ' + b.e(b.goreliZaman(doc.createdAt)) + '</dd>' +
        '<dt>Bu kişi hakkında</dt><dd>' + b.e(sayimMetni(doc.targetReportCount)) + ' şikayet (toplam)</dd>' +
        '<dt>Şikayet edenin gönderdiği</dt><dd>' + b.e(sayimMetni(doc.reporterReportCount)) + ' şikayet</dd>' +
        '<dt>Çözüm</dt><dd>' + b.e(cozum) +
          (doc.resolvedAt ? ' · ' + b.e(b.tarih(doc.resolvedAt, true)) : '') + '</dd>' +
        '<dt>Kayıt</dt><dd class="mono">' + b.e(doc.id || id) + '</dd>' +
        '</dl>' +
        '<p class="dipnot">Şikayetin kendisi (sebep, taraflar, tarih) değiştirilmez; durum, çözüm ve notlar ayrı ' +
        'bir kayıtta tutulur. Hesabı devre dışı bırakmak ya da silmek için Kullanıcı 360\'taki eylemleri kullan; ' +
        'sonra burada çözümü işaretle.</p>';
    }

    function notlarHtml() {
      var notlar = Array.isArray(doc.notes) ? doc.notes.slice() : null;
      if (!notlar) return b.iskelet('modul');
      if (!notlar.length) return b.bosDurum('Henüz iç not yok.', { ikon: 'kalem' });
      notlar.sort(function (x, y) {
        var tx = b.tarihNesnesi(x.at), ty = b.tarihNesnesi(y.at);
        return (ty ? ty.getTime() : 0) - (tx ? tx.getTime() : 0);
      });
      return '<div class="liste">' + notlar.map(function (n) {
        return '<div class="satir"><span class="satir-ikon">' + b.ik('kalem', 18) + '</span>' +
          '<span class="metin gb-not">' + b.e(n.text || '') +
          '<span>' + b.e(n.adminEmail || n.adminUid || '—') + ' · ' + b.e(b.tarih(n.at, true)) + '</span></span></div>';
      }).join('') + '</div>';
    }

    function ciz() {
      govde.innerHTML = '<div id="sk-bas" class="sutun"></div>' +
        b.modul('Durum', '<div id="sk-durum-form"></div>', '', { kimlik: 'sk-m-durum', alt: 'denetim izine yazılır' }) +
        b.modul('İç notlar', '<div id="sk-notlar"></div><div id="sk-not-form"></div>',
          '<span id="sk-not-sayac"></span>', { kimlik: 'sk-m-not', alt: 'yalnız panelde görünür' });
      formlariBagla();
      yenile(null);
    }

    function formlariBagla() {
      durumF = b.form({
        alanlar: [
          { ad: 'status', etiket: 'Durum', tur: 'select', deger: doc.status || 'open',
            secenekler: DURUMLAR.map(function (d) { return { deger: d.deger, etiket: d.etiket }; }) },
          { ad: 'resolution', etiket: 'Çözüm', tur: 'select', deger: doc.resolution || '',
            yardim: 'Yalnız "Çözüldü" ile kaydedilir. Hesap eylemi Kullanıcı 360\'ta yapılır; burası yalnız kayıt.',
            secenekler: [{ deger: '', etiket: '— seçilmedi —' }].concat(COZUMLER) }
        ],
        gonderMetin: 'Kaydet',
        onGonder: function (d) {
          var govdeP = {};
          // Panel adresten açılıp kayıt ilk sayfada yokken `doc` yalnız
          // `{id}`dir ve tam kayıt gelene dek `status` taşımaz; form o arada
          // "Açık" gösterir. Ham `doc.status` ile kıyas, o arada basılan
          // Kaydet'te "Açık"ı değişiklik sayıp çözülmüş bir kaydı sessizce
          // yeniden AÇARDI. Formun gösterdiği varsayılanla kıyaslanır.
          if (d.status !== (doc.status || 'open')) govdeP.status = d.status;
          // Yeniden açmada seçili kalan eski çözüm gönderilmez: sunucu
          // yeniden açılan kaydın çözümünü siliyor (çelişkili kayıt kalmasın).
          if (d.status === 'resolved' && d.resolution && d.resolution !== doc.resolution) govdeP.resolution = d.resolution;
          if (!Object.keys(govdeP).length) { b.toast('Değişiklik yok.', 'bilgi'); return null; }
          return RY.patch(yol(id), govdeP).then(function (res) {
            yazimSayaci++;
            var yeni = (res && (res.item || res)) || {};
            b.toast('Şikayet güncellendi: ' + (DURUM_ADI[yeni.status || d.status] || ''), 'basari');
            yenile(yeni && yeni.id ? yeni : { status: d.status, resolution: d.status === 'open' ? null : (d.resolution || doc.resolution) }, true);
            if (RY.dikkat && RY.dikkat.yukle) RY.dikkat.yukle();
          });
        }
      });
      govde.querySelector('#sk-durum-form').appendChild(durumF.el);

      notF = b.form({
        alanlar: [{ ad: 'note', etiket: 'Yeni not', tur: 'textarea', zorunlu: true, max: NOT_MAX, satir: 2,
          yardim: 'Kullanıcı görmez; yönetici e-postası ve zamanla saklanır. Kısa tut: kayıt hesap silinse de kalır.',
          dogrula: function (v) {
            var n = v.trim().length;
            return n < 2 ? 'En az 2 karakter.' : (n > NOT_MAX ? 'En fazla ' + NOT_MAX + ' karakter.' : null);
          } }],
        gonderMetin: 'Not ekle',
        onGonder: function (d) {
          return RY.patch(yol(id), { note: d.note.trim() }).then(function (res) {
            yazimSayaci++;
            b.toast('Not eklendi.', 'basari');
            notF.ayarla({ note: '' });
            var yeni = res && (res.item || res);
            if (yeni && yeni.id) yenile(yeni);
          });
        }
      });
      govde.querySelector('#sk-not-form').appendChild(notF.el);
    }

    ciz();
    panel.ac();

    /* Panel açılırken başlayan tam okuma, araya giren bir PATCH'in
       cevabından SONRA dönebilir (iki sayım sorgusu taşıdığı için yavaş).
       Okuması yazımdan önce yapıldıysa bayattır: `doc`un üstüne yazılsaydı
       az önce çözülen kayıt rozette ve formda yeniden "Açık" görünür,
       eklenen not listeden düşerdi. PATCH cevabı tam kaydı (notlar +
       sayımlar) taşıdığı için o durumda okuma atılır; cevap tam kayıt
       değilse (yedek dal) yalnız henüz hiç gelmemiş parçalar alınır. */
    function tamYukle() {
      var bas = yazimSayaci;
      return RY.get(yol(id)).then(function (res) {
        if (!panel.acikMi()) return;
        var tam = res && typeof res === 'object' ? (res.item || res) : {};
        if (!Array.isArray(tam.notes)) tam.notes = [];
        if (yazimSayaci !== bas) {
          if (Array.isArray(doc.notes)) return;
          tam = { notes: tam.notes, targetReportCount: tam.targetReportCount,
                  reporterReportCount: tam.reporterReportCount };
        }
        yenile(tam);
      });
    }
    tamYukle().catch(function (h) {
      if (!panel.acikMi()) return;
      var kap = govde.querySelector('#sk-notlar');
      if (kap) kap.innerHTML = b.hataDurum(RY.hataMetni(h) || 'Kayıt alınamadı.', { kimlik: 'sk-not-tekrar' });
      var t = govde.querySelector('#sk-not-tekrar');
      if (t) t.addEventListener('click', function () {
        kap.innerHTML = b.iskelet('modul');
        tamYukle().catch(hataToast);
      });
    });

    return panel;
  }

  /* =====================================================================
     Liste
     ===================================================================== */

  async function liste(icerik, params, acikId, baglam) {
    var b = RY.b;
    var durum = durumOku(params);
    var imlec = null, istek = null, sayfaObj = null, acikPanel = null;
    var yeniIstek = b.tazeleyici(baglam);

    icerik.innerHTML =
      b.sayfaBaslik({ baslik: 'Şikayetler',
        alt: 'Uygulamada Çevrem\'deki bir kişinin sayfasından ya da "Gelen davetler"deki bir davetten ' +
          '(kabul edilmeden de) "Şikayet et" ile gelenler. Uygulama kullanıcıya şikayetin incelendiğini söylüyor.' }) +
      '<div id="sk-filtre"></div>' +
      b.modul('Kayıtlar', '<div id="sk-tablo"></div>', '<span class="dipnot" id="sk-sayac"></span>',
        { alt: 'En yeni üstte · ayrıntı için satıra dokun' }) +
      '<p class="dipnot">Durum, çözüm ve not değişiklikleri denetim izine yazılır. Hesap eylemleri ' +
      '(devre dışı bırak, sil) Kullanıcı 360\'ta.</p>';

    var sayacEl = icerik.querySelector('#sk-sayac');

    /* Ayarlar nesnesi elde tutulur: tablonun boş metni (`bosMetin`) her
       çizimde BURADAN okunur. Sayfa gelmeden önce metin değiştirilir —
       sonradan `vt.durum('bos', …)` çağırmak "Daha fazla" çubuğunu da
       gizler (bilesenler.js `durum`), tarama tavanında boş dönen ama
       devamı olan sayfada çubuk kaybolurdu. */
    var vtAyar = {
      kimlik: 'sk-vt', etiket: 'Şikayetler', yogunluk: 'sik',
      sutunlar: [
        { ad: 'createdAt', baslik: 'Tarih', bicim: function (k) {
          return '<span class="mono" title="' + b.e(b.tarih(k.createdAt, true)) + '">' + b.e(b.goreliZaman(k.createdAt)) + '</span>';
        } },
        { ad: 'target', baslik: 'Şikayet edilen', bicim: function (k) { return kisiHucresi(b, k.target); } },
        { ad: 'reason', baslik: 'Sebep', bicim: function (k) { return sebepHtml(b, k); } },
        { ad: 'reporter', baslik: 'Şikayet eden', bicim: function (k) { return kisiHucresi(b, k.reporter); } },
        { ad: 'status', baslik: 'Durum', bicim: function (k) {
          return durumRozeti(b, k.status) +
            (k.resolution ? ' <span class="dipnot">' + b.e(RY.sozluk.sikayetCozumAdi(k.resolution)) + '</span>' : '') +
            (Number(k.noteCount) > 0 ? ' <span class="dipnot" title="iç not">' + b.ik('kalem', 12) + b.e(String(k.noteCount)) + '</span>' : '');
        } }
      ],
      anahtar: function (k) { return k.id; },
      satirHref: function (k) { return RY.rotaBagi('sikayetler', [k.id], paramsTemizle(durum)); },
      satirSinif: function (k) { return k.status === 'resolved' ? 'durum-pasif' : ''; },
      onSirala: function () { /* sunucu sıralı */ },
      bosMetin: 'Şikayet yok.',
      onTekrar: function () { yukle(false); }
    };
    var vt = b.veriTablosu(vtAyar);
    icerik.querySelector('#sk-tablo').appendChild(vt.el);

    /* Boş liste metni ETKİN süzgeci söyler (geri bildirimdeki ders:
       varsayılan süzgeçte boş liste "hiç kayıt yok" sanılıyordu). */
    function bosMetni() {
      if (durum.status === 'all') {
        return 'Şikayet yok — uygulamada Çevrem\'de bir kişinin sayfasından ya da "Gelen davetler"deki bir ' +
          'davetten "Şikayet et" ile gelir.';
      }
      return '"' + DURUM_ADI[durum.status] + '" durumunda şikayet yok. Öteki kayıtlar için Durum: Tümü\'nü seç.';
    }

    /* Sunucu durum süzgecini bellekte, bir TARAMA TAVANIYLA uyguluyor:
       tavana kadar taranan kayıtların hiçbiri süzgece uymadıysa sayfa boş
       ama imleç dolu döner. O an "şikayet yok" demek, taranmamış kayıtlar
       dururken listenin bittiğini söylemek olurdu. */
    var TARAMA_BOS = 'Bu taramada süzgece uyan kayıt çıkmadı — kalan kayıtlar için "Daha fazla"ya bas.';

    function urlYaz(id) {
      RY.rotaYaz('sikayetler', id ? [id] : [], paramsTemizle(durum), { sessiz: true });
      RY.kirinti(RY.kirintiSaglayici.sikayetler(id ? [id] : []));
    }

    function satirGuncelle(doc) {
      var bulundu = false;
      var yeni = vt.satirlar().map(function (k) {
        if (k.id !== doc.id) return k;
        bulundu = true;
        return Object.assign({}, k, { status: doc.status, resolution: doc.resolution,
          noteCount: Array.isArray(doc.notes) ? doc.notes.length : (doc.noteCount != null ? doc.noteCount : k.noteCount) });
      });
      if (bulundu) vt.guncelle(yeni, sayfaObj);
    }

    /* Panel açılınca `satirGuncelle` listeyi yeniden çiziyor; paneli açan
       satır bağlantısı belgeden düşünce bilesenler.js odağı ona geri
       veremiyor ve kapanışta odak sayfa başına (body) iniyordu — klavyeyle
       gezen yönetici listedeki yerini kaybediyordu (ölçüldü 2026-12-21,
       tarayıcıda, sahte uçlu düzenekle). Odak gerçekten boşa düştüyse
       aynı kaydın YENİ satırının bağlantısına döner; başka bir yere
       gitmişse (ör. 360 bağlantısı) dokunulmaz. */
    function satiraOdakDondur(id) {
      var ae = document.activeElement;
      if (ae && ae !== document.body) return;
      var satirlar = vt.el.querySelectorAll('tr[data-id]');
      for (var i = 0; i < satirlar.length; i++) {
        if (satirlar[i].getAttribute('data-id') !== id) continue;
        var bag = satirlar[i].querySelector('a[href]');
        if (bag) bag.focus();
        return;
      }
    }

    function panelAc(id, satir) {
      if (acikPanel && acikPanel.acikMi()) acikPanel.kapat();
      urlYaz(id);
      acikPanel = detayAc(id, satir, {
        onDegis: satirGuncelle,
        onKapat: function () {
          acikPanel = null;
          // Panel rota değiştiği için de kapanır (yönlendirici, bilesenler.js
          // `diyaloglariKapat`); o an bağlam ölüdür ve adres ARTIK yeni
          // rotanındır: `urlYaz(null)` onu sessizce "#/sikayetler"e çevirip
          // yönlendiricinin `mevcut` kaydını da bozardı. Rota ADI bunu
          // ayırmaz: paletin "Açık şikayetler"i ya da geri tuşu yine
          // 'sikayetler'e gidebilir ve eski görünümün süzgeci yeni adresin
          // üstüne yazılırdı.
          if (!baglam || baglam.aktif()) urlYaz(null);
          // Rota değiştiyse eski satırlar birazdan gidecek; odak yeni
          // sayfanındır.
          if (!baglam || baglam.aktif()) satiraOdakDondur(id);
        }
      });
    }

    vt.el.addEventListener('click', function (ev) {
      if (ev.target.closest('a.gb-kisi')) return;             // 360 bağlantısı kendi yoluna gider
      var tr = ev.target.closest('tr[data-id]');
      if (!tr || tr.classList.contains('vt-durum') || tr.classList.contains('vt-iskelet')) return;
      ev.preventDefault();
      var id = tr.getAttribute('data-id');
      var satir = vt.satirlar().filter(function (k) { return k.id === id; })[0];
      panelAc(id, satir || null);
    });

    function yukle(devam) {
      if (!devam) { imlec = null; vt.durum('yukleniyor'); istek = yeniIstek(); }
      var bu = istek;
      var p = { status: durum.status, limit: SAYFA, cursor: devam ? imlec : null };
      return RY.sorgu('/api/v1/admin/reports', p, { sinyal: bu.sinyal }).then(function (res) {
        if (!bu.gecerli()) return;
        var satirlar = Array.isArray(res && res.items) ? res.items : [];
        imlec = (res && res.nextCursor) || null;
        sayfaObj = { daha: !!imlec, onDaha: function () { return yukle(true); } };
        // Tarama tavanında sayfa boş dönebilir ama devamı vardır: "yok"
        // deme. Metin çizimden ÖNCE seçilir (gerekçe `vtAyar` yorumunda);
        // `ekle` de boş tablodayken `guncelle`ye düşüp aynı metni okur.
        vtAyar.bosMetin = imlec ? TARAMA_BOS : bosMetni();
        if (devam) vt.ekle(satirlar, sayfaObj); else vt.guncelle(satirlar, sayfaObj);
        var n = vt.satirlar().length;
        sayacEl.textContent = (n ? b.sayi(n) + ' kayıt' : '') + (imlec ? (n ? ' · ' : '') + 'devamı var' : '');
        if (acikId && !devam) {
          var hedef = satirlar.filter(function (k) { return k.id === acikId; })[0] || null;
          var id = acikId; acikId = null;
          panelAc(id, hedef);
        }
      }).catch(function (h) {
        if (!bu.gecerli() || (h && h.iptal)) return;
        if (devam) hataToast(h); else vt.durum('hata', RY.hataMetni(h));
      });
    }

    var cipler = b.filtreCipleri({
      etiket: 'Süzgeçler',
      filtreler: [
        { ad: 'status', etiket: 'Durum', altin: true,
          secenekler: DURUMLAR.map(function (d) { return { deger: d.deger, etiket: d.etiket }; })
            .concat([{ deger: 'all', etiket: 'Tümü' }]) }
      ],
      deger: { status: durum.status },
      onDegis: function (d) {
        // Durum çipi kapatılınca varsayılana (Açık) döner; "Tümü" açıkça süzgeçsizdir.
        durum.status = d.status || 'open';
        if (!d.status) cipler.ayarla({ status: durum.status });
        urlYaz(null);
        yukle(false);
      }
    });
    icerik.querySelector('#sk-filtre').appendChild(cipler);

    yukle(false);
  }

  /* =====================================================================
     Rota, kırıntı, palet
     ===================================================================== */

  RY.gorunumler.sikayetler = async function (icerik, args, params, baglam) {
    args = args || [];
    return liste(icerik, params, args[0] || null, baglam);
  };

  RY.kirintiSaglayici.sikayetler = function (args) {
    args = args || [];
    if (!args.length) return [{ metin: 'Yönetim', href: '#/genel' }, { metin: 'Şikayetler' }];
    return [{ metin: 'Yönetim', href: '#/genel' }, { metin: 'Şikayetler', href: '#/sikayetler' },
            { metin: 'Kayıt' }];
  };

  RY.palet.eylemEkle({ ad: 'sikayetler-acik', etiket: 'Açık şikayetler',
    aciklama: 'İnceleme bekleyen kullanıcı şikayetleri', ikon: 'bayrak',
    calistir: function () { RY.rotaYaz('sikayetler', [], {}); } });
})();
