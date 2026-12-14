// Rytho+ teklif KARAR tablosu (D2, teklif önerisi §3–§4, §8, §10).
//
// En ağır hata ABONEYE TEKLİF. Bu dosya saf kararı ([oturumIsteminiSec])
// ve hesap başına kaydı (göç dahil) tutar; ekran akışı ve davet sayfası
// `plus_davet_test.dart`ta.
//
// Tablo bilerek KAPSAYICI: abone ve bilinmiyor için tek tek örnek değil,
// diğer bütün girdilerin kartezyen çarpımı denenir — bir hücrede teklif
// sızarsa o hücre adıyla kırmızı olur.
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:rytho/core/oturum.dart';
import 'package:rytho/core/plus_teklif.dart';
import 'package:rytho/core/subscription.dart' show PlusTeklifKitlesi;
import 'package:shared_preferences/shared_preferences.dart';

/// Öğle: yerel gün anahtarı saatten etkilenmesin.
final simdi = DateTime(2026, 12, 14, 12);

/// [simdi]den [n] gün önceki yerel gün anahtarı.
String gunOnce(int n) {
  final g = DateTime(simdi.year, simdi.month, simdi.day - n);
  return '${g.year.toString().padLeft(4, '0')}-'
      '${g.month.toString().padLeft(2, '0')}-'
      '${g.day.toString().padLeft(2, '0')}';
}

/// Teklif almaya hazır, ilk günü geride kalmış kayıt.
PlusTeklifKaydi kayit({
  int ilk = 30,
  int? son,
  int basamak = 0,
  bool tanitim = true,
  bool deneme = false,
  bool denemeDaveti = false,
  bool abone = false,
}) =>
    PlusTeklifKaydi(
      ilkGun: gunOnce(ilk),
      sonOtomatikGun: son == null ? null : gunOnce(son),
      basamak: basamak,
      tanitimGoruldu: tanitim,
      denemeGoruldu: deneme,
      denemeDavetiGoruldu: denemeDaveti,
      aboneGoruldu: abone,
    );

OturumIstemi sec({
  required PlusTeklifKitlesi kitle,
  int? denemeGunu,
  PlusTeklifKaydi? k,
  bool kayitYok = false,
  OturumButcesi butce = const OturumButcesi(),
  bool izinSoruldu = true,
  DateTime? sonPara,
  DateTime? sonSatin,
  bool surecte = false,
}) =>
    oturumIsteminiSec(
      kitle: kitle,
      denemeGunuKaldi: denemeGunu,
      kayit: kayitYok ? null : (k ?? kayit()),
      butce: butce,
      izinSoruldu: izinSoruldu,
      simdi: simdi,
      sonParaEkrani: sonPara,
      sonSatinAlma: sonSatin,
      surecteSatinAlindi: surecte,
    );

void main() {
  group('KİLİT 1 — abone ve bilinmiyor HİÇBİR hücrede teklif almaz', () {
    for (final kitle in [
      PlusTeklifKitlesi.abone,
      PlusTeklifKitlesi.bilinmiyor,
    ]) {
      test('${kitle.name}: kartezyen tablo', () {
        final sizanlar = <String>[];
        for (final denemeGunu in [null, 1, 2, 3]) {
          for (final tanitim in [false, true]) {
            for (final abone in [false, true]) {
              for (final basamak in [0, 1, 4]) {
                for (final son in [null, 1, 3, 40]) {
                  for (final izin in [false, true]) {
                    for (final kutlama in [false, true]) {
                      final istem = sec(
                        kitle: kitle,
                        denemeGunu: denemeGunu,
                        k: kayit(
                            ilk: 60,
                            son: son,
                            basamak: basamak,
                            tanitim: tanitim,
                            abone: abone,
                            deneme: true),
                        izinSoruldu: izin,
                        butce: OturumButcesi(kutlama: kutlama),
                      );
                      if (istem.teklif) {
                        sizanlar.add('gün=$denemeGunu tanıtım=$tanitim '
                            'abone=$abone basamak=$basamak son=$son '
                            'izin=$izin kutlama=$kutlama → $istem');
                      }
                    }
                  }
                }
              }
            }
          }
        }
        expect(sizanlar, isEmpty);
      });
    }

    test('bilinmiyor iken bildirim izni yine sorulur (eski akış)', () {
      expect(
          sec(kitle: PlusTeklifKitlesi.bilinmiyor, izinSoruldu: false),
          OturumIstemi.bildirimIzni);
    });

    test('kayıt okunamadıysa (null) teklif yok', () {
      for (final kitle in PlusTeklifKitlesi.values) {
        expect(sec(kitle: kitle, kayitYok: true, denemeGunu: 1).teklif,
            isFalse,
            reason: kitle.name);
      }
    });
  });

  group('oturum ve gün tavanları', () {
    test('bütçe doluysa HİÇBİR şey (izin dahil)', () {
      for (final k in Kesinti.values) {
        expect(
            sec(
                kitle: PlusTeklifKitlesi.ucretsiz,
                k: kayit(tanitim: false),
                izinSoruldu: false,
                butce: OturumButcesi(kesinti: k)),
            OturumIstemi.yok,
            reason: k.name);
      }
    });

    test('kaydın İLK gününde otomatik teklif yok', () {
      expect(
          sec(kitle: PlusTeklifKitlesi.ucretsiz, k: kayit(ilk: 0, tanitim: false)),
          OturumIstemi.yok);
      expect(
          sec(
              kitle: PlusTeklifKitlesi.eskiAbone,
              k: kayit(ilk: 0, abone: true)),
          OturumIstemi.yok);
      expect(
          sec(
              kitle: PlusTeklifKitlesi.deneme,
              denemeGunu: 1,
              k: kayit(ilk: 0)),
          OturumIstemi.yok);
    });

    test('ilk günde izin sorulmamışsa izin sorulur (teklif değil)', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(ilk: 0, tanitim: false),
              izinSoruldu: false),
          OturumIstemi.bildirimIzni);
    });

    test('günde en çok bir otomatik teklif', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(son: 0, tanitim: false)),
          OturumIstemi.yok);
      expect(
          sec(kitle: PlusTeklifKitlesi.eskiAbone, k: kayit(son: 0, abone: true)),
          OturumIstemi.yok);
    });
  });

  group('sıra: tanıtım > bildirim izni > davet', () {
    test('ücretsiz + tanıtım görülmedi → tanıtım (izin sorulmamış olsa da)',
        () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(tanitim: false),
              izinSoruldu: false),
          OturumIstemi.tanitim);
    });

    test('tanıtım YALNIZ ücretsize: deneme ve eski abone tanıtım görmez', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.deneme,
              denemeGunu: 2,
              k: kayit(tanitim: false)),
          OturumIstemi.yok);
      expect(
          sec(kitle: PlusTeklifKitlesi.eskiAbone, k: kayit(tanitim: false)),
          isNot(OturumIstemi.tanitim));
    });

    test('davet hakkı varken izin sorulmamışsa ÖNCE izin', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(son: 3),
              izinSoruldu: false),
          OturumIstemi.bildirimIzni);
    });

    test('kutlama çıkan oturumda davet atlanır', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(son: 3),
              butce: const OturumButcesi(kutlama: true)),
          OturumIstemi.yok);
    });
  });

  group('ücretsiz merdiveni 3 → 7 → 14 → 30 → 30', () {
    const beklenen = [3, 7, 14, 30, 30, 30];
    for (var basamak = 0; basamak < beklenen.length; basamak++) {
      final aralik = beklenen[basamak];
      test('basamak $basamak: $aralik gün', () {
        expect(
            sec(
                kitle: PlusTeklifKitlesi.ucretsiz,
                k: kayit(son: aralik - 1, basamak: basamak)),
            OturumIstemi.yok,
            reason: 'erken');
        expect(
            sec(
                kitle: PlusTeklifKitlesi.ucretsiz,
                k: kayit(son: aralik, basamak: basamak)),
            OturumIstemi.davet(
                DavetKipi.ucretsiz, basamak + 1 > 5 ? 5 : basamak + 1));
      });
    }

    test('tanıtım görülmeden davet yok (önce tanıtım)', () {
      expect(
          sec(kitle: PlusTeklifKitlesi.ucretsiz, k: kayit(son: 40, tanitim: false)),
          OturumIstemi.tanitim);
    });

    test('taban yoksa (hiç otomatik teklif olmadı) ilk gün sayılır', () {
      // Göçle tanıtımı "görülmüş" sayılan hesap: son otomatik gün yok.
      expect(
          sec(kitle: PlusTeklifKitlesi.ucretsiz, k: kayit(ilk: 2)),
          OturumIstemi.yok);
      expect(
          sec(kitle: PlusTeklifKitlesi.ucretsiz, k: kayit(ilk: 3)),
          const OturumIstemi.davet(DavetKipi.ucretsiz, 1));
    });
  });

  group('eski abone merdiveni', () {
    test('düşüşü bu cihaz gördüyse ilk uygun oturumda "sona erdi"', () {
      expect(
          sec(kitle: PlusTeklifKitlesi.eskiAbone, k: kayit(ilk: 1, abone: true)),
          const OturumIstemi.davet(DavetKipi.sonaErdi, 1));
    });

    test('sonra 7 → 14 → 30', () {
      for (final (basamak, aralik) in [(1, 7), (2, 14), (3, 30), (6, 30)]) {
        expect(
            sec(
                kitle: PlusTeklifKitlesi.eskiAbone,
                k: kayit(son: aralik - 1, basamak: basamak, abone: true)),
            OturumIstemi.yok,
            reason: 'basamak $basamak erken');
        expect(
            sec(
                kitle: PlusTeklifKitlesi.eskiAbone,
                k: kayit(son: aralik, basamak: basamak, abone: true))
                .tur,
            IstemTuru.davet,
            reason: 'basamak $basamak');
      }
    });

    test('düşüşü görmediyse (yeniden kurulum) 7. günden başlar', () {
      expect(
          sec(kitle: PlusTeklifKitlesi.eskiAbone, k: kayit(ilk: 6)),
          OturumIstemi.yok);
      expect(
          sec(kitle: PlusTeklifKitlesi.eskiAbone, k: kayit(ilk: 7)),
          const OturumIstemi.davet(DavetKipi.sonaErdi, 1));
    });
  });

  group('deneme: yalnız son 24 saat, bir kez', () {
    test('trialDaysLeft == 1 → davet; 2 ve 3 → yok', () {
      expect(
          sec(kitle: PlusTeklifKitlesi.deneme, denemeGunu: 1, k: kayit()),
          const OturumIstemi.davet(DavetKipi.denemeSonu, 1));
      for (final g in [2, 3, null]) {
        expect(sec(kitle: PlusTeklifKitlesi.deneme, denemeGunu: g, k: kayit()),
            OturumIstemi.yok,
            reason: 'gün $g');
      }
    });

    test('gösterildiyse bir daha yok', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.deneme,
              denemeGunu: 1,
              k: kayit(denemeDaveti: true)),
          OturumIstemi.yok);
    });
  });

  group('para ekranı sessizliği (72 saat, denemede 24)', () {
    test('ücretsiz: 72 saat dolmadan yok', () {
      final k = kayit(son: 10);
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: k,
              sonPara: simdi.subtract(const Duration(hours: 71))),
          OturumIstemi.yok);
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: k,
              sonPara: simdi.subtract(const Duration(hours: 72))),
          const OturumIstemi.davet(DavetKipi.ucretsiz, 1));
    });

    test('tanıtım da sessizliğe uyar (arka arkaya iki paywall yok)', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(tanitim: false),
              sonPara: simdi.subtract(const Duration(hours: 5))),
          OturumIstemi.yok);
    });

    test('deneme: 24 saat', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.deneme,
              denemeGunu: 1,
              sonPara: simdi.subtract(const Duration(hours: 23))),
          OturumIstemi.yok);
      expect(
          sec(
              kitle: PlusTeklifKitlesi.deneme,
              denemeGunu: 1,
              sonPara: simdi.subtract(const Duration(hours: 24))),
          const OturumIstemi.davet(DavetKipi.denemeSonu, 1));
    });

    test('gelecekteki damga (saat geri alındı) pencerenin İÇİNDE sayılır', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(son: 10),
              sonPara: simdi.add(const Duration(days: 30))),
          OturumIstemi.yok);
    });
  });

  group('KİLİT 3 — satın alma sessizliği (7 gün + süreç bayrağı)', () {
    test('bu cihazda 7 gün içinde satın alma → otomatik teklif yok', () {
      for (final kitle in [
        PlusTeklifKitlesi.ucretsiz,
        PlusTeklifKitlesi.eskiAbone,
        PlusTeklifKitlesi.deneme,
      ]) {
        expect(
            sec(
                kitle: kitle,
                denemeGunu: 1,
                k: kayit(son: 40, tanitim: false, abone: true),
                sonSatin: simdi.subtract(const Duration(days: 6, hours: 23)))
                .teklif,
            isFalse,
            reason: kitle.name);
      }
    });

    test('7 gün dolunca serbest', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.eskiAbone,
              k: kayit(son: 40, basamak: 3, abone: true),
              sonSatin: simdi.subtract(const Duration(days: 7))),
          const OturumIstemi.davet(DavetKipi.sonaErdi, 4));
    });

    test('süreç bayrağı tek başına yeter (damga okunamasa da)', () {
      expect(
          sec(
              kitle: PlusTeklifKitlesi.ucretsiz,
              k: kayit(son: 40, tanitim: false),
              surecte: true)
              .teklif,
          isFalse);
    });
  });

  group('kitleyi kayda işleme', () {
    test('deneme görüldü işaretlenir', () {
      final k = kitleyiIsle(kayit(), PlusTeklifKitlesi.deneme);
      expect(k.denemeGoruldu, isTrue);
    });

    test('abone görülünce merdiven sıfırlanır', () {
      final k = kitleyiIsle(kayit(basamak: 3), PlusTeklifKitlesi.abone);
      expect(k.aboneGoruldu, isTrue);
      expect(k.basamak, 0);
    });

    test('bilinmiyor kaydı DEĞİŞTİRMEZ', () {
      final k = kayit(basamak: 2);
      expect(kitleyiIsle(k, PlusTeklifKitlesi.bilinmiyor), k);
    });
  });

  group('takvim günü farkı', () {
    test('yaz saati geçişinde gün yutulmaz', () {
      expect(gunFarki('2026-03-28', '2026-03-30'), 2);
      expect(gunFarki('2026-10-24', '2026-10-26'), 2);
    });

    test('dün akşam → bu sabah = 1 gün (saat farkı değil)', () {
      expect(gunFarki('2026-12-13', '2026-12-14'), 1);
    });
  });

  group('hesap başına kayıt ve göç', () {
    test('kayıt yoksa BUGÜN doğar; tanıtım görülmedi', () async {
      SharedPreferences.setMockInitialValues({});
      final k = await plusTeklifKaydiniOku('u1', simdi: simdi);
      expect(k, isNotNull);
      expect(k!.ilkGun, gunOnce(0));
      expect(k.tanitimGoruldu, isFalse);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getString(plusTeklifAnahtari('u1')), isNotNull,
          reason: 'ilk gün kaydın İLK görüldüğü gün olmalı');
    });

    test('uid ayrımı: bir hesabın kaydı ötekine geçmez', () async {
      SharedPreferences.setMockInitialValues({});
      await plusTeklifKaydiniYaz(
          'u1', kayit(tanitim: true, basamak: 3, abone: true));
      final b = await plusTeklifKaydiniOku('u2', simdi: simdi);
      expect(b!.tanitimGoruldu, isFalse);
      expect(b.basamak, 0);
      expect(b.aboneGoruldu, isFalse);
      final a = await plusTeklifKaydiniOku('u1', simdi: simdi);
      expect(a!.basamak, 3);
    });

    test('GÖÇ: eski genel bayrak true → İLK okuyan hesap görmüş sayılır, '
        'anahtar silinir, ikinci hesap görmemiş', () async {
      SharedPreferences.setMockInitialValues({kEskiTanitimAnahtari: true});
      final ilk = await plusTeklifKaydiniOku('u1', simdi: simdi);
      expect(ilk!.tanitimGoruldu, isTrue);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.containsKey(kEskiTanitimAnahtari), isFalse);
      final ikinci = await plusTeklifKaydiniOku('u2', simdi: simdi);
      expect(ikinci!.tanitimGoruldu, isFalse);
      // Tekrar okuma göçü geri almaz.
      final yine = await plusTeklifKaydiniOku('u1', simdi: simdi);
      expect(yine!.tanitimGoruldu, isTrue);
    });

    test('GÖÇ: eski bayrak false → silinir, tanıtım görülmedi', () async {
      SharedPreferences.setMockInitialValues({kEskiTanitimAnahtari: false});
      final k = await plusTeklifKaydiniOku('u1', simdi: simdi);
      expect(k!.tanitimGoruldu, isFalse);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.containsKey(kEskiTanitimAnahtari), isFalse);
    });

    test('mevcut kaydı olan hesap da göçle tanıtımı görmüş sayılır', () async {
      SharedPreferences.setMockInitialValues({
        kEskiTanitimAnahtari: true,
        plusTeklifAnahtari('u1'): jsonEncode(kayit(tanitim: false).toJson()),
      });
      final k = await plusTeklifKaydiniOku('u1', simdi: simdi);
      expect(k!.tanitimGoruldu, isTrue);
      expect(k.ilkGun, gunOnce(30), reason: 'ilk gün korunur');
    });

    test('bozuk kayıt yeniden doğar ve tanıtım GÖRÜLMÜŞ sayılır', () async {
      for (final bozuk in ['{bozuk', '[]', '{"ilkGun": 5}', '{"ilkGun":"x"}']) {
        SharedPreferences.setMockInitialValues(
            {plusTeklifAnahtari('u1'): bozuk});
        final k = await plusTeklifKaydiniOku('u1', simdi: simdi);
        expect(k!.tanitimGoruldu, isTrue, reason: bozuk);
        expect(k.ilkGun, gunOnce(0), reason: bozuk);
      }
    });

    test('JSON gidiş-dönüş kaydı korur', () {
      final k = kayit(
          son: 4,
          basamak: 2,
          tanitim: true,
          deneme: true,
          denemeDaveti: true,
          abone: true);
      expect(PlusTeklifKaydi.fromJson(jsonDecode(jsonEncode(k.toJson()))), k);
    });
  });
}
