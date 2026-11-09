"""İstemci açılış yapılandırması — kimliksiz, hafif.

Tek tüketicisi mobil uygulamanın açılış kapısı: giriş ekranından ÖNCE
çağrıldığı için kimlik istemez. Bu uçtan asla kullanıcıya özgü veri
dönülmez.

Sözleşme (PBZ): eşik `core.app_gate.current_min_build(platform)`'dan gelir
(varsayılan: env tabanı + `config/app.minBuild`; `X-Device-Platform: iOS`:
`config/app.minBuildIos` — U29; 60 s memo) ve uç FAIL-OPEN kalır —
okuma fırlatırsa 0 döner, kimse bu uç yüzünden kilitlenmez. Asıl zorlama
artık sunucuda (`AppGateMiddleware`, 426); istemci bu değeri son bilinen
eşik olarak saklar ve çevrimdışıyken de kilitler
(bkz. apps/mobile/lib/core/app_config.dart).
"""
from fastapi import APIRouter, Header, Response

from core import app_gate

router = APIRouter()


@router.get("/app")
def app_config(response: Response,
               x_device_platform: str | None = Header(default=None)):
    """Zorunlu güncelleme eşiği — İSTEYEN PLATFORMUN eşiği.

    `min_build`: derleme numarası (pubspec `+N`; Android versionCode, iOS
    CFBundleVersion). İstemcinin build'i bundan küçükse ForceUpdateScreen'e
    kilitlenir. 0 = kapı kapalı. Platform başlığı middleware'deki 426 ile
    AYNI anahtardan okunur: burada başka, 426'da başka eşik dönseydi
    istemci açılışta kilitlenip ilk istekte açılırdı (ya da tersi).
    Başlıksız istek (≤53 istemciler) varsayılan eşiği alır — U29 öncesiyle
    aynı.

    `Cache-Control: no-store`: panelden çekilen eşik ara önbelleklerde
    (Cloud Run ön yüzü, cihaz HTTP önbelleği) bayat kalmasın.
    """
    try:
        min_build = app_gate.current_min_build(x_device_platform)
    except Exception:
        # app_gate zaten fırlatmaz; bu kemer yine de durur — uç fail-open
        # SÖZLEŞMESİ veriyor, iç modülün davranışına güvenmiyor.
        min_build = 0
    response.headers["Cache-Control"] = "no-store"
    return {"status": "success", "data": {
        "min_build": min_build,
    }}
