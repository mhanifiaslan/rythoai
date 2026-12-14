"""`revenuecat_hermetik` pininin ANAHTAR ayağı — `.env`ten bağımsız ölçüm.

Pin iki ayaklı (conftest): anahtar/proje kimliği boşaltılır VE modülün
`httpx`i kurulamayan istemciyle değişir. Anahtar ayağının tek bekçisi
`config.REVENUECAT_API_KEY`in boş olduğunu soruyordu; anahtarı `.env`te
OLMAYAN bir makinede (bugün her makine) o soru pin silinse de yeşil kalır —
bekçi yalnız tetiklenmesi gereken gün (biri yerel deneme için `.env`e
gerçek anahtar koyduğunda) kızarırdı.

Burada `.env`in yüklediği değer MODÜL kapsamlı bir fikstürle taklit
edilir. pytest daha geniş kapsamlı fikstürü ÖNCE kurar, yani değer
fonksiyon kapsamlı autouse pinden önce konur; pin onu boşaltmazsa test
kızarır. Fikstür kendi modülüyle sınırlı ve sonunda geri alınır.
"""
from __future__ import annotations

import pytest

from core import config, revenuecat


@pytest.fixture(scope="module")
def env_anahtari_varmis_gibi():
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(config, "REVENUECAT_API_KEY", "sk_env_benzeri_anahtar")
        mp.setattr(config, "REVENUECAT_PROJECT_ID", "proj_env_benzeri")
        yield


@pytest.mark.usefixtures("env_anahtari_varmis_gibi")
def test_pin_env_anahtarini_her_testte_bosaltir():
    assert config.REVENUECAT_API_KEY is None
    assert config.REVENUECAT_PROJECT_ID is None
    assert not revenuecat.yapilandirildi()
    sonuc = revenuecat.guncel_plus_yetkisi("hedef")
    assert (sonuc.durum, sonuc.neden) == ("okunamadi", "anahtar-yok")
