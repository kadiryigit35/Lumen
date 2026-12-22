from . import paths

DEFAULTS = {
    "profile": "auto",        # auto | low | mid | high
    "online_quality": "profile",  # profile | 360 | 480 | 720 | 1080 | max
    "hwdec": True,
    "theme": "Gece",
    "accent": "#7c5cff",
    "hide_delay": 3.5,        # fare hareketsiz kalınca kontrollerin kaybolma süresi (sn)
    "hide_in_window": True,   # pencere modunda da (tam ekrandaki gibi) kontrolleri otomatik gizle
    # fare hareketleri
    "wheel_volume": True,     # tekerlek: ses seviyesi
    "click_play": True,       # tek tıklama: oynat / duraklat
    "dbl_fullscreen": True,   # orta bölgeye çift tıklama: tam ekran
    "dbl_seek": True,         # sol / sağ bölgeye çift tıklama: geri / ileri sar
    "dbl_seek_secs": 10,      # sarma süresi (sn)
    "auto_next": True,
    "notifications": True,
    "scan_folder": True,
    "volume": 80,
    # altyazı
    "sub_size": 55, "sub_color": "#FFFFFF", "sub_border": 3.0, "sub_bold": False,
    "sub_font": "", "sub_box": False, "sub_pos": 100,
    "sub_codepage": "utf8:cp1254", "sub_lang": "tr", "sub_auto": True,
    "sub_avoid_hud": True,    # tam ekranda kontrol paneli açılınca altyazı panelin üstüne kayar
    # otomatik çeviri (sesten: faster-whisper + NLLB-200)
    "auto_translate": "fallback",   # always | fallback (altyazı yoksa) | never
    "auto_tr_lang": "tr",           # otomatik çevirinin hedef dili
    "stt_model": "auto",            # auto (GPU: small, CPU: base) | base | small
    "stt_mode": "",                 # ilk kullanımda seçilir: full | live
    # oynatma
    "repeat": "off",          # off | all | one
    "shuffle": False,
    "resume_on": True,        # kaldığı yerden devam
    "fast_start": True,       # ağ videoları için kısa analiz
    "audio_norm": False,
    "resume": "{}", "recent": "[]",
}


class Config:
    def __init__(self):
        # .exe'de: exe klasöründeki data/settings.ini (taşınabilir); geliştirmede: kayıt defteri
        self._s = paths.make_qsettings()

    def get(self, key):
        default = DEFAULTS[key]
        v = self._s.value(key, default)
        try:
            if isinstance(default, bool):
                return v in (True, "true", "1", 1)
            if isinstance(default, int):
                return int(v)
            if isinstance(default, float):
                return float(v)
        except (TypeError, ValueError):
            return default
        return str(v)

    def set(self, key, value):
        self._s.setValue(key, value)
