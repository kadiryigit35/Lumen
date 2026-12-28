import configparser
import os

from . import paths

CONFIG_VERSION = 2
INSTALLER_LANGS = {"turkish": "tr", "english": "en"}

DEFAULTS = {
    "config_version": 0,
    "language": "",           # tr | en
    "installer_stamp": "",    # en son uygulanan kurulum dil seçimi
    # görsel efektler (ilk açılışta donanıma göre yazılır)
    "fx_splash": False, "fx_ui_anim": False, "fx_glow": False, "fx_button_anim": False,
    "fx_panel_anim": False, "fx_snow": False, "fx_reduce_motion": False,
    "fx_glow_strength": 50,   # 0-100
    "fx_anim_speed": 100,     # %50-200
    # renkler: basit mod = theme + accent; gelişmiş mod bunların üstüne bölge renkleri (JSON) uygular
    "color_mode": "simple",   # simple | advanced
    "colors_advanced": "{}",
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
    "check_updates": True,
    "last_update_check": 0,
    "scan_folder": True,
    "volume": 80,
    # altyazı
    "sub_size": 55, "sub_color": "#FFFFFF", "sub_border": 3.0, "sub_bold": False,
    "sub_font": "", "sub_box": False, "sub_pos": 100,
    "sub_codepage": "utf8:cp1254", "sub_lang": "tr", "sub_auto": True,
    "controls_alpha": True,   # kontrol paneli ve başlık çubuğu yarı saydam
    "sub_panel_alpha": True, # gecikme paneli yarı saydam
    "mini_alpha": True,      # mini ses oynatıcı yarı saydam
    "mini_pinned": True,     # mini ses oynatıcı her zaman üstte
    "lyrics_warned": False,  # şarkı sözü donanım uyarısı bir kez gösterildi
    "keymap": "{}",           # değiştirilen kısayollar (JSON: varsayılan tuş -> yeni tuş)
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
        self._recover_corrupt()
        self._migrate()
        self._apply_installer_language()

    def _recover_corrupt(self):
        """Bozuk settings.ini: .bak olarak sakla, varsayılanlarla devam et."""
        self._s.sync()
        if self._s.status() != self._s.Status.FormatError:
            return
        path = self._s.fileName()
        del self._s
        try:
            os.replace(path, path + ".bak")
        except OSError:
            pass
        self._s = paths.make_qsettings()

    def _migrate(self):
        """Yalnızca yeni anahtar ekler; eski ayarlar korunur ve eski sürümler de okumaya devam eder."""
        if self.get("config_version") >= CONFIG_VERSION:
            return
        existing = bool(self._s.allKeys())
        from .effects import hardware_defaults
        for key, value in hardware_defaults().items():
            if not self._s.contains(key):
                self.set(key, value)
        if not self._s.contains("language"):
            if existing:
                lang = "tr"      # eski sürüm yalnızca Türkçeydi
            else:
                from PySide6.QtCore import QLocale
                lang = "tr" if QLocale.system().name().startswith("tr") else "en"
            self.set("language", lang)
            if not existing and lang == "en":
                self.set("auto_tr_lang", "en")
                self.set("sub_lang", "en")
        self.set("config_version", CONFIG_VERSION)

    def _apply_installer_language(self):
        """Kurulum sihirbazında seçilen dil bir kez uygulanır; sonraki uygulama içi seçim korunur."""
        ini = configparser.ConfigParser(interpolation=None)
        try:
            ini.read(paths.app_dir() / "installed.ini", encoding="mbcs" if os.name == "nt" else "utf-8")
            section = ini["Lumen"]
            lang = INSTALLER_LANGS.get(section.get("Language", "").lower())
            stamp = f"{section.get('LanguageStamp', '')}:{lang}"
        except (OSError, KeyError, configparser.Error, UnicodeError):
            return
        if lang and stamp != self.get("installer_stamp"):
            self.set("language", lang)
            self.set("installer_stamp", stamp)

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
