import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../core/api.dart';
import '../../l10n/app_localizations.dart';
import '../../theme/rytho_theme.dart';
import '../../theme/rytho_tokens.dart';
import '../../widgets/atlas_widgets.dart';
import '../../widgets/basis_sheet.dart'
    show kThemeColors, kThemeIcons, kThemeLabel, temaBaslikRengi;
import '../../widgets/common.dart';
import '../../widgets/cosmic_scaffold.dart';
import '../../widgets/nebula_widgets.dart';
import '../../widgets/onay.dart' show onayla;
import '../../widgets/rytho_ikon.dart';

/// GÜNLÜĞÜM (R2-G1): tek satırlık, tarih damgalı kayıtlar.
///
/// "Astrolojik günlük" fikri (analiz maddeleri 13-14): kullanıcı yaşadığını
/// tek cümleyle bırakır; kayıtlar sohbetin hafıza fısıltısına girer ve
/// "son ayda ne oldu?" sorusu bu kayıtlar + o günlerin gökyüzüyle
/// cevaplanır. Ham sohbet metni saklanmaz; buradaki her satır kullanıcının
/// KENDİ yazdığı cümledir ve tek tek silinebilir.
///
/// Görünüm bir DEFTER (sahip, 2026-12-21: "not tutulan bir alan gibi daha
/// profesyonel"): üstte çizgili yazma sayfası, altında girişler ay ay ve
/// gün damgasıyla. Eski hâl cam kart içinde tek satırlık bir form ve
/// altında monospace tarihli bir dökümdü — kayıt tutuluyordu ama defter
/// gibi okunmuyordu. Sözleşme (uçlar, gövde, silme onayı) değişmedi.
class DiaryScreen extends ConsumerStatefulWidget {
  const DiaryScreen({super.key});

  @override
  ConsumerState<DiaryScreen> createState() => _DiaryScreenState();
}

class _DiaryScreenState extends ConsumerState<DiaryScreen> {
  final _controller = TextEditingController();

  /// Sunucunun da kestiği tavan (`MAX_DIARY_CHARS`); sayaç bunu gösterir.
  static const _kAzami = 200;
  List<Map<String, dynamic>> _entries = const [];
  String? _theme;
  String? _error;
  bool _busy = true;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    // Kaydet düğmesi metne göre açılıp kapanır; dinleyici olmadan boş
    // metinde "açık ama basınca hiçbir şey olmayan" bir düğme kalıyordu.
    _controller.addListener(() => setState(() {}));
    _load();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final dio = ref.read(apiProvider);
      final response = await dio.get('/api/v1/account/diary');
      final data = Map<String, dynamic>.from(response.data['data']);
      if (!mounted) return;
      setState(() => _entries = [
            for (final e in (data['entries'] as List? ?? const []))
              Map<String, dynamic>.from(e as Map),
          ]);
    } catch (e) {
      if (mounted) {
        setState(() =>
            _error = friendlyError(e, AppLocalizations.of(context)));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save() async {
    final metin = _controller.text.trim();
    if (metin.isEmpty || _saving) return;
    setState(() => _saving = true);
    try {
      final dio = ref.read(apiProvider);
      final response = await dio.post('/api/v1/account/diary',
          data: {'text': metin, if (_theme != null) 'theme': _theme});
      final giris =
          Map<String, dynamic>.from(response.data['data'] as Map);
      if (!mounted) return;
      setState(() {
        _entries = [giris, ..._entries];
        _controller.clear();
        _theme = null;
      });
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(friendlyError(e, AppLocalizations.of(context)))));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _delete(Map<String, dynamic> giris) async {
    final l10n = AppLocalizations.of(context);
    // Onay sorusu TEK kalıp (`onayla`): buradaki elle kurulmuş `AlertDialog`
    // kopyası kalktı. Onay etiketi Material'ın "Tamam"ı: silmeye özel bir
    // ARB anahtarı yok (ARB bu dalgada kilitli), eski hâl de onu kullanıyordu.
    final onay = await onayla(
      context,
      title: l10n.diaryDeleteTitle,
      // "Tamam" silmeyi söylemiyordu (D5 dikişi): eylemin adı düğmede.
      confirmLabel: l10n.delete,
      destructive: true,
    );
    if (!onay || !mounted) return;
    try {
      final dio = ref.read(apiProvider);
      await dio.delete('/api/v1/account/diary/${giris['id']}');
      if (!mounted) return;
      setState(() =>
          _entries = _entries.where((e) => e['id'] != giris['id']).toList());
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(l10n.diaryDeleted)));
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(friendlyError(e, l10n))));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final yazilabilir = _controller.text.trim().isNotEmpty && !_saving;
    final dil = Localizations.localeOf(context).toLanguageTag();

    return CosmicScaffold(
      appBar: AppBar(title: Text(l10n.diaryTitle)),
      // Tek kaydırılan sayfa: eski `Column` + `Expanded` düzeninde klavye
      // açılınca liste sıfıra eziliyordu; burada yazma sayfası da girişler
      // de aynı akışta, klavye sürüklemeyle iner.
      body: ListView(
        keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
        padding: EdgeInsets.fromLTRB(
          RythoSpace.lg,
          RythoSpace.sm,
          RythoSpace.lg,
          RythoSpace.xxl + MediaQuery.paddingOf(context).bottom,
        ),
        children: [
          _yazmaSayfasi(context, l10n, yazilabilir),
          const SizedBox(height: RythoSpace.lg),
          ..._girisler(l10n, dil),
        ],
      ),
    );
  }

  /// Yazma sayfası: çizgili kâğıt + tema çipleri + sayaç ve Kaydet.
  Widget _yazmaSayfasi(
      BuildContext context, AppLocalizations l10n, bool yazilabilir) {
    final stil = RythoType.reading;
    // Satır aralığı STRUT ile sabit (`forceStrutHeight`): çizgiler metnin
    // satırlarıyla aynı adımda durur. Yazı ölçeği strut'u da büyütür,
    // çizgi adımı aynı ölçekten hesaplanır — ikisi birlikte büyür.
    final satir = MediaQuery.textScalerOf(context).scale(stil.fontSize!) *
        stil.height!;
    final uzunluk = _controller.text.characters.length;
    return Container(
      decoration: BoxDecoration(
        gradient: RythoColors.yuzeyDegrade,
        borderRadius: BorderRadius.circular(RythoRadius.card),
        border: Border.all(color: Colors.white.withValues(alpha: 0.08)),
        boxShadow: const [RythoColors.kartGolgesi],
      ),
      padding: const EdgeInsets.fromLTRB(
          RythoSpace.md, RythoSpace.sm, RythoSpace.md, RythoSpace.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          CustomPaint(
            painter: _CizgiliKagit(
              satir: satir,
              ust: RythoSpace.xs,
              kenar: _kKenarCizgisi,
            ),
            child: TextField(
              controller: _controller,
              maxLength: _kAzami,
              minLines: 4,
              maxLines: 8,
              style: stil,
              strutStyle:
                  StrutStyle.fromTextStyle(stil, forceStrutHeight: true),
              textCapitalization: TextCapitalization.sentences,
              decoration: InputDecoration(
                isCollapsed: true,
                hintText: l10n.diaryHint,
                hintStyle: stil.copyWith(color: RythoColors.parchmentDim),
                counterText: '',
                // Temanın dolgulu, konturlu giriş kutusu KAPALI: dolgu
                // çizgili kâğıdı örtüyordu (simülatörde görüldü). Tema
                // `enabledBorder`/`focusedBorder` da veriyor; `border`
                // tek başına onları ezmez.
                filled: false,
                border: InputBorder.none,
                enabledBorder: InputBorder.none,
                focusedBorder: InputBorder.none,
                disabledBorder: InputBorder.none,
                // Metin kenar çizgisinin sağında başlar: defter kenarı.
                contentPadding: const EdgeInsets.fromLTRB(
                    _kKenarCizgisi + RythoSpace.md,
                    RythoSpace.xs,
                    RythoSpace.xs,
                    RythoSpace.xs),
              ),
              onSubmitted: (_) => _save(),
            ),
          ),
          const SizedBox(height: RythoSpace.md),
          // Tema çipleri `Wrap` içinde: sayıları artınca ya da büyük yazı
          // ölçeğinde alt satıra inerler. Çip TEK bileşen
          // (`SuggestionChip.selected`) ve ETİKETLİ: yalnız emoji taşıyan
          // eski çipte 🪙 üç anlama geliyordu (kredi / İ Ching / finans).
          Wrap(spacing: RythoSpace.sm, runSpacing: RythoSpace.sm, children: [
            for (final tema in kThemeIcons.keys)
              SuggestionChip(
                text: '${kThemeIcons[tema]} ${kThemeLabel(l10n, tema)}',
                selected: _theme == tema,
                onTap: () =>
                    setState(() => _theme = _theme == tema ? null : tema),
              ),
          ]),
          const SizedBox(height: RythoSpace.md),
          Row(children: [
            // Sayaç yalnız yazarken: boş sayfada "0/200" bir şey söylemez.
            if (uzunluk > 0)
              Text('$uzunluk/$_kAzami',
                  style: RythoType.dataSmall.copyWith(
                      color: uzunluk >= _kAzami
                          ? RythoColors.gold
                          : RythoColors.parchmentDim)),
            const Spacer(),
            // Kaydet sayfanın sağ altında, kendi genişliğinde: tam genişlik
            // düğme yazma sayfasını bir forma çeviriyordu. Tek CTA dili
            // yine `GoldButton` (K5).
            SizedBox(
              width: _kKaydetGenisligi,
              child: GoldButton(
                text: l10n.diarySave,
                busy: _saving,
                onPressed: yazilabilir ? _save : null,
              ),
            ),
          ]),
        ],
      ),
    );
  }

  /// Girişler: ay başlığı + gün damgalı satırlar; aynı günün ikinci
  /// girişinde damga tekrar basılmaz (defterde tarih günün ilk satırına bir
  /// kez yazılır). Sıra sunucunun (yeniden eskiye).
  List<Widget> _girisler(AppLocalizations l10n, String dil) {
    if (_busy) {
      return const [
        Padding(
          padding: EdgeInsets.all(RythoSpace.xl),
          child: Center(child: AstrolabeSpinner()),
        ),
      ];
    }
    final error = _error;
    if (error != null) {
      return [ErrorCard(message: error, onRetry: _load)];
    }
    final dipnot = Padding(
      padding: const EdgeInsets.only(top: RythoSpace.xl),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Padding(
          padding: EdgeInsets.only(top: RythoSpace.xxs),
          child: Icon(Icons.lock_outline,
              size: 14, color: RythoColors.parchmentDim),
        ),
        const SizedBox(width: RythoSpace.sm),
        Expanded(child: Text(l10n.diaryFootnote, style: RythoType.caption)),
      ]),
    );
    if (_entries.isEmpty) {
      return [_BosDefter(metin: l10n.diaryEmpty), dipnot];
    }
    final ogeler = <Widget>[];
    String? sonAy;
    String? sonGun;
    for (final e in _entries) {
      final ham = e['date'] as String?;
      final tarih = ham == null ? null : DateTime.tryParse(ham);
      if (tarih != null) {
        final ay = DateFormat('MMMM y', dil).format(tarih);
        if (ay != sonAy) {
          ogeler.add(Padding(
            padding: EdgeInsets.only(
                top: sonAy == null ? 0 : RythoSpace.lg,
                bottom: RythoSpace.xs),
            child: Text(ay, style: RythoType.label),
          ));
          sonAy = ay;
        }
      }
      final gunBasi = ham != sonGun;
      sonGun = ham;
      ogeler.add(_GirisSatiri(
        tarih: tarih,
        hamTarih: ham ?? '',
        gunBasi: gunBasi,
        tema: e['theme'] as String?,
        metin: e['text'] as String? ?? '',
        onDelete: () => _delete(e),
      ));
    }
    ogeler.add(dipnot);
    return ogeler;
  }
}

/// Defter kenar çizgisinin sayfa içindeki yeri (dp).
const double _kKenarCizgisi = RythoSpace.lg;

/// Kaydet düğmesinin genişliği: 1,3 yazı ölçeğinde "Kaydet"/"Save" sığar.
const double _kKaydetGenisligi = 132;

/// Gün damgası sütunu: iki haneli gün + kısa gün adı ("Pzt", "Mon").
const double _kGunSutunu = 48;

/// Çizgili kâğıt: her satırın dibinde ince bir çizgi + solda altın kenar.
///
/// Çizgiler METİN çizmez, yalnız zemin: yazılan satır sayısından bağımsız,
/// alanın boyu kadar. Adım [satir] = strut yüksekliği; ilk çizgi [ust]
/// dolgusundan bir satır aşağıda.
class _CizgiliKagit extends CustomPainter {
  _CizgiliKagit({
    required this.satir,
    required this.ust,
    required this.kenar,
  });

  final double satir;
  final double ust;
  final double kenar;

  @override
  void paint(Canvas canvas, Size size) {
    if (satir <= 0) return;
    final cizgi = Paint()
      ..color = RythoColors.lilac.withValues(alpha: 0.12)
      ..strokeWidth = 1;
    for (var y = ust + satir; y < size.height; y += satir) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), cizgi);
    }
    final kenarCizgisi = Paint()
      ..color = RythoColors.gold.withValues(alpha: 0.35)
      ..strokeWidth = 1;
    canvas.drawLine(Offset(kenar, 0), Offset(kenar, size.height), kenarCizgisi);
  }

  @override
  bool shouldRepaint(_CizgiliKagit eski) =>
      eski.satir != satir || eski.ust != ust || eski.kenar != kenar;
}

/// Boş defter: altın günlük simgesi + ne işe yaradığını söyleyen cümle.
class _BosDefter extends StatelessWidget {
  const _BosDefter({required this.metin});

  final String metin;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: RythoSpace.lg),
        child: Column(children: [
          Container(
            width: 64,
            height: 64,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: RythoColors.gold.withValues(alpha: 0.08),
              border: Border.all(
                  color: RythoColors.gold.withValues(alpha: 0.4)),
            ),
            child: const RythoIkonu(RythoIkon.gunluk,
                boyut: 28, renk: RythoColors.gold),
          ),
          const SizedBox(height: RythoSpace.md),
          Text(metin, textAlign: TextAlign.center, style: RythoType.bodyDim),
        ]),
      );
}

/// Tek giriş: solda gün damgası, sağda not kartı (metin + tema etiketi +
/// sil). Damga günün ilk girişinde basılır ([gunBasi]).
class _GirisSatiri extends StatelessWidget {
  const _GirisSatiri({
    required this.tarih,
    required this.hamTarih,
    required this.gunBasi,
    required this.metin,
    required this.onDelete,
    this.tema,
  });

  /// Ayrıştırılmış gün; ayrıştırılamazsa null ve ham metin basılır —
  /// tarih uydurulmaz.
  final DateTime? tarih;
  final String hamTarih;
  final bool gunBasi;
  final String metin;
  final String? tema;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final dil = Localizations.localeOf(context).toLanguageTag();
    final tarih = this.tarih;
    final tema = this.tema;
    final renk = tema == null ? null : kThemeColors[tema];
    final ikon = tema == null ? null : kThemeIcons[tema];

    return Padding(
      padding: EdgeInsets.only(top: gunBasi ? RythoSpace.md : RythoSpace.sm),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        SizedBox(
          width: _kGunSutunu,
          child: !gunBasi
              ? null
              : tarih == null
                  ? Text(hamTarih, style: RythoType.dataSmall)
                  : Column(children: [
                      Text(DateFormat('d', dil).format(tarih),
                          style: RythoType.heroSmall
                              .copyWith(color: RythoColors.gold)),
                      Text(DateFormat('EEE', dil).format(tarih),
                          style: RythoType.caption),
                    ]),
        ),
        const SizedBox(width: RythoSpace.sm),
        Expanded(
          child: Container(
            padding: const EdgeInsets.fromLTRB(
                RythoSpace.md, RythoSpace.sm, RythoSpace.xxs, RythoSpace.sm),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.04),
              borderRadius: BorderRadius.circular(RythoRadius.card),
              border: Border.all(color: Colors.white.withValues(alpha: 0.07)),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Padding(
                    padding: const EdgeInsets.only(top: RythoSpace.xs),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(metin, style: RythoType.body),
                        if (renk != null && ikon != null && tema != null) ...[
                          const SizedBox(height: RythoSpace.sm),
                          // Tema etiketi: emoji + ad, temanın renginde.
                          // Yalnız emoji üç anlama geliyordu (bkz. çipler).
                          Container(
                            padding: const EdgeInsets.symmetric(
                                horizontal: RythoSpace.sm,
                                vertical: RythoSpace.xxs),
                            decoration: BoxDecoration(
                              color: renk.withValues(alpha: 0.14),
                              borderRadius:
                                  BorderRadius.circular(RythoRadius.pill),
                            ),
                            child: Text('$ikon ${kThemeLabel(l10n, tema)}',
                                style: RythoType.caption.copyWith(
                                    color: temaBaslikRengi(renk))),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
                IconButton(
                  onPressed: onDelete,
                  tooltip: MaterialLocalizations.of(context)
                      .deleteButtonTooltip,
                  visualDensity: VisualDensity.compact,
                  icon: const Icon(Icons.delete_outline,
                      size: 18, color: RythoColors.parchmentDim),
                ),
              ],
            ),
          ),
        ),
      ]),
    );
  }
}
