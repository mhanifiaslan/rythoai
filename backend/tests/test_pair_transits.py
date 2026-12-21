"""Çift-transit ölçümü bekçileri (GT-turu).

Korunan değişmezler:

1. İlişki katmanının TEK tarih-farkındalı ölçümü bu: gün-anahtarlı
   önbellek, aynı gün tek hesap, ertesi gün taze.
2. Süzgeç doktrini `chart_context.filter_transit_hits`ten gelir — Ay'sız
   gezenler, majör açı, orb ≤ 3.0, yavaş-önce (iki kopya iki doktrine
   ayrışırdı).
3. Fısıltı/uç/dyad üçü de aynı ölçümü kullanır; kişi yolunda yan etiketi
   İLİŞKİ etiketidir — gerçek ad sunucuda YOK.

Çalıştırma:  .venv\\Scripts\\python.exe -m pytest tests/test_pair_transits.py -q
"""
from __future__ import annotations

import datetime as dt

import pytest

from services import chart_context, prompts, synastry_service


KARSI = synastry_service.Counterpart(
    key="u1-p9-abc", label="eşin", sun_sign="Balık", relation="partner",
    birth={"name": "e", "year": 1992, "month": 3, "day": 4, "hour": 10,
           "minute": 15, "city": "Izmir", "nation": "TR",
           "hour_known": True})

ME = {"birthDate": "1987-02-05", "birthTime": "06:00",
      "birthCity": "Siverek", "birthNation": "TR"}


@pytest.fixture
def bellek(monkeypatch):
    import core.cache as cache_mod
    depo: dict = {}
    monkeypatch.setattr(cache_mod, "get", depo.get)
    monkeypatch.setattr(
        cache_mod, "set",
        lambda k, v, ttl_seconds=0, owner_uid=None, **_: depo.update({k: v}))
    return depo


@pytest.fixture
def sahte_ortam(monkeypatch, bellek):
    """Profil + eksenler + transit motoru sahtelenir; sayaç dönülür."""
    from services import astro_service, profile_service

    monkeypatch.setattr(profile_service, "get_profile", lambda uid: dict(ME))
    monkeypatch.setattr(chart_context, "has_birth_data", lambda p: True)
    monkeypatch.setattr(profile_service, "birth_kwargs", lambda p: {
        "name": "t", "year": 1987, "month": 2, "day": 5, "hour": 6,
        "minute": 0, "city": "Siverek", "nation": "TR", "hour_known": True})
    # Eksen dayanağında Neptün (kullanıcı tarafı p1) — kişisel kümede yok,
    # basis birleşimiyle İLGİLİ sayılmalı.
    monkeypatch.setattr(synastry_service, "axes_for", lambda uid, other: {
        "axes": [{"axis": "bond", "basis": [
            {"p1": "Neptune", "p2": "Jupiter", "aspect": "trine",
             "orb": 1.0, "supportive": True}]}]})

    sayac = {"n": 0}

    def sahte_transit(**kw):
        sayac["n"] += 1
        return {"aspects_to_natal": [
            # GİRMELİ: yavaş gezen, kişisel nokta, dar orb.
            {"p1": "Saturn", "p2": "Venus", "aspect": "square",
             "orbit": 0.8, "movement": "applying"},
            # GİRMELİ: basis birleşimi sayesinde Neptün natal noktası.
            {"p1": "Jupiter", "p2": "Neptune", "aspect": "trine",
             "orbit": 1.2, "movement": "separating"},
            # DÜŞMELİ: gezen Ay (doktrin).
            {"p1": "Moon", "p2": "Sun", "aspect": "conjunction",
             "orbit": 0.1, "movement": "applying"},
            # DÜŞMELİ: minör açı.
            {"p1": "Saturn", "p2": "Sun", "aspect": "quintile",
             "orbit": 0.2, "movement": "applying"},
            # DÜŞMELİ: geniş orb.
            {"p1": "Pluto", "p2": "Moon", "aspect": "square",
             "orbit": 3.5, "movement": "applying"},
            # DÜŞMELİ: alakasız natal nokta (kümede yok).
            {"p1": "Saturn", "p2": "Lilith", "aspect": "square",
             "orbit": 0.3, "movement": "applying"},
            # Hızlı gezen — yavaşlardan SONRA sıralanmalı.
            {"p1": "Mercury", "p2": "Moon", "aspect": "sextile",
             "orbit": 0.1, "movement": "applying"},
        ]}

    monkeypatch.setattr(astro_service, "get_transits", sahte_transit)
    return sayac


class TestOlcum:
    def test_suzgec_ve_siralama(self, sahte_ortam):
        sonuc = synastry_service.pair_transits("u1", KARSI)
        vuruslar = sonuc["hits"]
        gezenler = [(v["side"], v["transit"], v["natal"]) for v in vuruslar]
        # Ay/minör/geniş-orb/alakasız yok; iki taraf da temsil ediliyor.
        assert all(v["transit"] != "Moon" for v in vuruslar)
        assert ("user", "Saturn", "Venus") in gezenler
        assert ("user", "Jupiter", "Neptune") in gezenler  # basis birleşimi
        assert len(vuruslar) <= synastry_service.PAIR_TRANSIT_CAP
        # Yavaş-önce: Merkür (varsa) en sonda.
        yavaslar = [chart_context.is_slow_mover(v["transit"])
                    for v in vuruslar]
        assert yavaslar == sorted(yavaslar, reverse=True)
        # movement taşınır — "güçleniyor/sönüyor" dili buradan.
        assert vuruslar[0]["movement"] in ("applying", "separating")

    def test_mix_hizli_gezene_yer_ayirir(self):
        """OT1.6: saf yavaş-önce sıralama + tavan 4, aynı 4 vuruşu
        haftalarca gösteriyordu ("yorumlar değişmiyor" cihaz bulgusu).
        Artık ≥4 yavaş vuruş olsa bile EN DAR hızlı vuruş listeye girer —
        hızlılar günde ~1° yol aldığı için şerit her gün değişir."""
        yavaslar = [
            {"transit": "Pluto", "natal": "Sun", "aspect": "trine",
             "orb": 0.2},
            {"transit": "Saturn", "natal": "Moon", "aspect": "square",
             "orb": 0.5},
            {"transit": "Neptune", "natal": "Venus", "aspect": "sextile",
             "orb": 0.9},
            {"transit": "Jupiter", "natal": "Mars", "aspect": "trine",
             "orb": 1.1},
        ]
        hizlilar = [
            {"transit": "Venus", "natal": "Sun", "aspect": "conjunction",
             "orb": 0.4},
            {"transit": "Mars", "natal": "Moon", "aspect": "square",
             "orb": 1.8},
        ]
        secilen = synastry_service._mix_hits(yavaslar + hizlilar)
        assert len(secilen) == synastry_service.PAIR_TRANSIT_CAP
        assert any(v["transit"] == "Venus" for v in secilen)  # en dar hızlı
        # En dar yavaşlar korunur; kurban en genis orb'lu yavaş olur.
        assert any(v["transit"] == "Pluto" for v in secilen)
        assert not any(v["transit"] == "Jupiter" for v in secilen)
        # Az vuruşlu çiftte davranış değişmez.
        assert synastry_service._mix_hits(yavaslar[:2]) == sorted(
            yavaslar[:2], key=lambda v: v["orb"])

    def test_taraf_basina_ust_sinir(self, sahte_ortam):
        sonuc = synastry_service.pair_transits("u1", KARSI)
        from collections import Counter
        taraf = Counter(v["side"] for v in sonuc["hits"])
        assert all(n <= synastry_service.PAIR_TRANSIT_PER_SIDE
                   for n in taraf.values())

    def test_gun_anahtarli_onbellek(self, sahte_ortam, bellek):
        gun = dt.date(2099, 1, 1)
        synastry_service.pair_transits("u1", KARSI, today=gun)
        synastry_service.pair_transits("u1", KARSI, today=gun)
        # Aynı gün: iki taraf için toplam 2 motor koşusu, tekrar YOK.
        assert sahte_ortam["n"] == 2
        anahtarlar = [k for k in bellek if k.startswith("pair-transits-")]
        assert anahtarlar == [
            f"pair-transits-{synastry_service.SYNASTRY_CALC_VERSION}"
            f"-{KARSI.key}-2099-01-01"]
        # Ertesi gün: yeniden hesap.
        synastry_service.pair_transits("u1", KARSI,
                                       today=dt.date(2099, 1, 2))
        assert sahte_ortam["n"] == 4

    def test_dogum_verisi_yoksa_none(self, monkeypatch, bellek):
        from services import profile_service
        monkeypatch.setattr(profile_service, "get_profile", lambda uid: None)
        assert synastry_service.pair_transits("u1", KARSI) is None

    def test_taraf_hatasi_digerini_dusurmez(self, sahte_ortam, monkeypatch):
        from services import astro_service
        asil = astro_service.get_transits
        durum = {"ilk": True}

        def yarim(**kw):
            if durum["ilk"]:
                durum["ilk"] = False
                raise RuntimeError("efemeris")
            return asil(**kw)

        monkeypatch.setattr(astro_service, "get_transits", yarim)
        sonuc = synastry_service.pair_transits("u1", KARSI)
        assert sonuc is not None
        assert all(v["side"] == "other" for v in sonuc["hits"])


class TestSatirlar:
    HITS = [{"side": "user", "transit": "Saturn", "natal": "Venus",
             "aspect": "square", "orb": 0.8, "movement": "applying"},
            {"side": "other", "transit": "Jupiter", "natal": "Moon",
             "aspect": "trine", "orb": 1.2, "movement": None}]

    def test_tr_satirlar_yan_etiketli(self):
        satirlar = synastry_service.pair_transit_lines(self.HITS, "eşin",
                                                       "tr")
        assert satirlar[0].startswith("sende: Satürn → Venüs Kare")
        assert "yaklaşıyor" in satirlar[0]
        assert satirlar[1].startswith("eşin tarafında: Jüpiter")
        assert "(1.2°)" in satirlar[1]  # movement yoksa parantez sade

    def test_localize_gercek_ad_tasimaz(self):
        """Kişi yolunda yan etiket İLİŞKİ etiketidir; sunucu zaten adı
        bilmez — bu test yapıyı kilitler."""
        y = prompts.localize_pair_transits(
            "tr", {"date": "2099-01-01", "hits": self.HITS}, "eşin")
        assert y["hits"][0]["side_label"] == "sende"
        assert y["hits"][1]["side_label"] == "eşin tarafında"
        assert y["hits"][1]["supportive"] is True
        assert y["hits"][0]["supportive"] is False
        assert "Satürn" in y["hits"][0]["text"]

    def test_whisper_bugunu_tasir(self, sahte_ortam):
        metin = synastry_service.whisper_for("u1", KARSI, "tr")
        p = prompts.get("tr")
        assert p.PAIR_TODAY_LABEL in metin
        assert "Satürn" in metin
        assert len(metin) <= 900

    def test_whisper_olcum_dusse_de_yasar(self, sahte_ortam, monkeypatch):
        monkeypatch.setattr(
            synastry_service, "pair_transits",
            lambda uid, other, today=None: (_ for _ in ()).throw(
                RuntimeError))
        metin = synastry_service.whisper_for("u1", KARSI, "tr")
        assert "İletişim" in metin or "Ortak zemin" in metin or metin
        assert prompts.get("tr").PAIR_TODAY_LABEL not in metin


class TestDyadVeUc:
    def test_dyad_sablonu_iki_dilde_slotu_tanir(self):
        for lang in ("tr", "en"):
            p = prompts.get(lang)
            p.DYAD.format(name_a="A", name_b="B", today="2099-01-01",
                          moon_name="x", moon_emoji="e", illumination=50,
                          retros="-", aspects="-", axes="-", rag="-",
                          pair_transits="- sende: test")

    def test_dyad_promptu_cift_satirlarini_tasir(self, monkeypatch):
        from services import report_service
        yakalanan = {}

        def sahte(cache_key, prompt, fallback, **kw):
            yakalanan["prompt"] = prompt
            return {"text": "ok"}

        monkeypatch.setattr(report_service, "_cached_generate", sahte)
        monkeypatch.setattr(report_service, "retrieve_context",
                            lambda *a, **k: "-")
        import core.cache as cache_mod
        monkeypatch.setattr(cache_mod, "get", lambda k: None)
        report_service.dyad_reading(
            "u1", "cift", "A", "B",
            {"aspects": [], "person1": {}, "person2": {}},
            {"moon_phase": {}, "retrogrades": []}, lang="tr",
            today=dt.date(2099, 1, 1),
            pair_transits="- sende: Satürn → Venüs Kare (0.8°)")
        assert "sende: Satürn → Venüs Kare" in yakalanan["prompt"]

    def test_uc_ucretsiz_kullaniciya_today_doner(self, monkeypatch,
                                                 sahte_ortam):
        pytest.importorskip("fastapi")
        try:
            from main import app
        except Exception as exc:  # pragma: no cover
            pytest.skip(f"uygulama içe aktarılamadı: {exc}")
        from fastapi.testclient import TestClient
        from api import reports
        from core import entitlements
        from services import profile_service

        monkeypatch.setattr(entitlements, "FORCE_PLUS", False)
        monkeypatch.setattr(reports.entitlements, "is_subscriber",
                            lambda uid: False)
        monkeypatch.setattr(reports.entitlements, "user_local_date",
                            lambda uid: dt.date(2099, 1, 1))
        monkeypatch.setattr(profile_service, "are_friends",
                            lambda a, b: True)
        arkadas = synastry_service.Counterpart(
            key="u1-f1", label="Erkan", sun_sign="Boğa", relation=None,
            birth=KARSI.birth)
        monkeypatch.setattr(synastry_service, "friend_counterpart",
                            lambda uid, fuid: arkadas)
        with TestClient(app) as client:
            yanit = client.post(
                "/api/v1/reports/relationship",
                json={"friend_uid": "f1"},
                headers={"Authorization": "Bearer test-gt"})
        assert yanit.status_code == 200, yanit.text
        veri = yanit.json()["data"]
        assert veri.get("reading_locked") is True
        assert veri.get("today", {}).get("hits"), "ücretsiz katman ölçümü görmeli"


class TestYonluCiftKaydi:
    """Doğrulama turu (2026-12-21): arkadaş çiftinde çift transiti
    anahtarı simetrikti, içerik isteyene göreydi — aynı gün ikinci açan
    arkadaş ilk açanın gezegenini "sende" diye görüyordu. Artık eksen ve
    çift transiti anahtarı YÖNLÜ (`_yonlu_cift`)."""

    @pytest.fixture
    def iki_kisi(self, monkeypatch, bellek):
        from services import astro_service, profile_service

        profiller = {"a": {"y": 1980}, "b": {"y": 1990}}
        monkeypatch.setattr(profile_service, "get_profile",
                            lambda uid: dict(profiller[uid]))
        monkeypatch.setattr(chart_context, "has_birth_data", lambda p: True)
        monkeypatch.setattr(profile_service, "birth_kwargs", lambda p: {
            "name": "t", "year": p["y"], "month": 1, "day": 1, "hour": 6,
            "minute": 0, "city": "X", "nation": "TR", "hour_known": True})
        monkeypatch.setattr(synastry_service, "axes_for",
                            lambda uid, other: {"axes": []})
        # Her doğum yılı FARKLI bir natal noktaya vuruş üretir: a'nın
        # Venüs'ü, b'nin Ay'ı. Kimin noktasının "sende" basıldığı böylece
        # ölçülebilir.
        nokta = {1980: "Venus", 1990: "Moon"}
        monkeypatch.setattr(
            astro_service, "get_transits",
            lambda **kw: {"aspects_to_natal": [
                {"p1": "Saturn", "p2": nokta[kw["year"]],
                 "aspect": "square", "orbit": 0.5,
                 "movement": "applying"}]})
        monkeypatch.setattr(
            astro_service, "subject_kwargs",
            lambda b: {k: v for k, v in b.items() if k != "hour_known"})
        monkeypatch.setattr(astro_service, "hour_is_known", lambda b: True)

    def test_her_taraf_kendi_natalini_sende_gorur(self, iki_kisi):
        gun = dt.date(2099, 1, 1)
        kayit = {}
        for ben, o in (("a", "b"), ("b", "a")):
            karsi = synastry_service.friend_counterpart(ben, o)
            vuruslar = synastry_service.pair_transits(ben, karsi,
                                                      today=gun)["hits"]
            kayit[ben] = {v["side"]: v["natal"] for v in vuruslar}
        assert kayit["a"] == {"user": "Venus", "other": "Moon"}
        # İkinci açan (b) ilk açanın kaydını DEVRALMAMALI.
        assert kayit["b"] == {"user": "Moon", "other": "Venus"}

    def test_yonlu_anahtar_eski_simetrik_bicimle_cakismaz(self):
        karsi = synastry_service.Counterpart(
            key="a-b", birth={}, label="x", arkadas_uid="b")
        assert synastry_service._yonlu_cift("a", karsi) == "d-a-b"
        # Sıralı ikili "a-b" isteyen önce gelince yönlüyle AYNI olurdu;
        # önek olmasa b'nin hesapladığı eski kayıt a'ya okunurdu.
        assert synastry_service._yonlu_cift("a", karsi) != karsi.key

    def test_kiside_anahtar_degismez(self):
        assert synastry_service._yonlu_cift("u1", KARSI) == KARSI.key
        assert synastry_service.cift_kaydi_alani("u1", KARSI) == {}


def test_cift_kaydi_pairUids_tasir(monkeypatch):
    """Firestore kaydı iki uid'i sıralı yazar — hesap silmede karşı tarafın
    açtığı kayıt `array_contains` ile buradan bulunur."""
    from core import cache as cache_mod
    from core import config

    yazilan = {}

    class _Ref:
        def set(self, kayit):
            yazilan.update(kayit)

    monkeypatch.setattr(config, "CACHE_BACKEND", "firestore")
    monkeypatch.setattr(cache_mod, "_cache_doc", lambda k: _Ref())
    assert cache_mod.set("k", {"x": 1}, ttl_seconds=60, owner_uid="b",
                         pair_uids=("b", "a"))
    assert yazilan["pairUids"] == ["a", "b"]
    assert yazilan["ownerUid"] == "b"
    yazilan.clear()
    cache_mod.set("k2", {"x": 1}, ttl_seconds=60, owner_uid="b")
    assert "pairUids" not in yazilan


def test_cift_yazanlari_pairUids_gecirir(monkeypatch):
    """Arkadaş çiftine yazan HER yol iki uid'i geçirmeli; biri unutursa o
    kayıt eski arkadaş silindiğinde bulunamaz (mutasyonla ölçüldü: eksen
    yazımından alan düşürülünce takımın geri kalanı yeşil kalıyordu)."""
    from core import cache as cache_mod
    from services import astro_service, profile_service

    yazimlar = []
    monkeypatch.setattr(cache_mod, "get", lambda k: None)
    monkeypatch.setattr(
        cache_mod, "set",
        lambda k, v, **kw: yazimlar.append((k, kw.get("pair_uids"))) or True)
    monkeypatch.setattr(profile_service, "get_profile", lambda uid: {"y": 1})
    monkeypatch.setattr(chart_context, "has_birth_data", lambda p: True)
    monkeypatch.setattr(profile_service, "birth_kwargs", lambda p: {})
    monkeypatch.setattr(astro_service, "get_synastry", lambda a, b: {})
    monkeypatch.setattr(synastry_service, "relationship_axes",
                        lambda ham: {"axes": []})
    monkeypatch.setattr(astro_service, "get_transits",
                        lambda **kw: {"aspects_to_natal": []})
    monkeypatch.setattr(astro_service, "subject_kwargs", lambda b: {})
    monkeypatch.setattr(astro_service, "hour_is_known", lambda b: True)
    karsi = synastry_service.Counterpart(
        key="a-b", birth={}, label="x", arkadas_uid="b")
    synastry_service.pair_transits("a", karsi, today=dt.date(2099, 1, 1))
    onekler = {k.split("-")[0] + "-" + k.split("-")[1] for k, _ in yazimlar}
    assert onekler == {"rel-axes", "pair-transits"}, onekler
    assert all(p == ("a", "b") for _, p in yazimlar), yazimlar


def _cagri_govdesi(kaynak: str, cagri: str) -> str:
    assert kaynak.count(cagri) == 1, f"{cagri} sayısı değişti"
    i = kaynak.index(cagri) + len(cagri)
    derinlik = 1
    for j in range(i, len(kaynak)):
        derinlik += {"(": 1, ")": -1}.get(kaynak[j], 0)
        if derinlik == 0:
            return kaynak[i:j]
    raise AssertionError(f"{cagri} kapanmıyor")


def test_uclar_cift_okumasina_iki_uidi_gecirir():
    """İlişki ve ikili okuma `_cached_generate` üzerinden yazılır; uç
    `cift_kaydi_alani`nı geçirmezse okuma `pairUids`siz kalır. Davranışla
    ölçmek uygulamanın tamamını kurmak demek, o yüzden kaynaktan."""
    import pathlib
    kaynak = (pathlib.Path(__file__).resolve().parents[1] / "api"
              / "reports.py").read_text(encoding="utf-8")
    for cagri in ("report_service.dyad_reading(",
                  "report_service.relationship_reading("):
        govde = _cagri_govdesi(kaynak, cagri)
        assert "cift_kaydi_alani(user.uid, karsi)" in govde, cagri


def test_okumalar_iki_uidi_onbellege_tasir(monkeypatch):
    """İkili ve ilişki okuması `pair_uids`i `_cached_generate`e, o da
    `cache.set`e taşımalı — zincirin her halkası (mutasyonla ölçüldü:
    ikili okumada düşürülen alan başka hiçbir testi kızartmıyordu)."""
    from services import report_service
    yakalanan = []

    def sahte(cache_key, prompt, fallback, **kw):
        yakalanan.append(kw.get("pair_uids"))
        return {"text": "communication: x\nemotional: x\nattraction: x\n"
                        "bond: x\ntheme: x"}

    monkeypatch.setattr(report_service, "_cached_generate", sahte)
    monkeypatch.setattr(report_service, "retrieve_context",
                        lambda *a, **k: "-")
    import core.cache as cache_mod
    monkeypatch.setattr(cache_mod, "get", lambda k: None)
    report_service.dyad_reading(
        "a", "a-b", "A", "B", {"aspects": [], "person1": {}, "person2": {}},
        {"moon_phase": {}, "retrogrades": []}, lang="tr",
        today=dt.date(2099, 1, 1), pair_uids=("a", "b"))
    report_service.relationship_reading(
        "a", "a-b", "A", "B", {"axes": [], "calc_version": "4"}, lang="tr",
        pair_uids=("a", "b"))
    assert yakalanan == [("a", "b"), ("a", "b")]

    import pathlib
    kaynak = (pathlib.Path(__file__).resolve().parents[1] / "services"
              / "report_service.py").read_text(encoding="utf-8")
    govde = kaynak[kaynak.index("def _cached_generate("):
                   kaynak.index("\ndef ", kaynak.index("def _cached_generate("))]
    assert "pair_uids" in _cagri_govdesi(govde, "cache.set(")
