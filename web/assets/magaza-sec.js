/* iPhone'da tek düğmeli yerleri (başlık, mobil menü, altbilgi) App Store'a çevirir.
 *
 * NEDEN: o yerlerde iki mağazaya yer yok ve düğme statik olarak Google Play'e
 * gidiyor; iPhone'daki kişi kuramayacağı bir mağazaya düşerdi. İki düğmenin
 * yan yana durduğu alanlara (.magaza) dokunulmaz.
 *
 * Betik koşmazsa bağlantı Play'de kalır ve etiketi de onu söyler: adres ile
 * etiket BİRLİKTE değişir, ayrışamaz.
 *
 * Algılama /i/ ve /r/ ile aynı: yalnız iPhone/iPod, iPad masaüstü sayılır.
 */
(function () {
  'use strict';
  if (!/iPhone|iPod/.test(navigator.userAgent)) return;
  var baglantilar = document.querySelectorAll('a[data-ios-adres][data-ios-etiket]');
  for (var i = 0; i < baglantilar.length; i++) {
    var a = baglantilar[i];
    a.setAttribute('href', a.getAttribute('data-ios-adres'));
    a.textContent = a.getAttribute('data-ios-etiket');
  }
})();
