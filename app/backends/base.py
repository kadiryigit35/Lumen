from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from ..i18n import tr

HINT = "Bir video sürükleyip bırak\n\nCtrl+O  dosya aç    ·    Ctrl+V  bağlantı yapıştır"


class NativeVideoWidget(QWidget):
    """mpv / VLC'nin içine çizim yapacağı, kendi pencere kimliği (winId) olan siyah alan."""

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_NativeWindow, True)
        self.setAttribute(Qt.WA_DontCreateNativeAncestors, True)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setMinimumSize(320, 180)

        self._message = None

    def set_message(self, text=None):
        """Video penceresi açılana kadar görünen yazı ('Yükleniyor…' gibi). None: karşılama yazısı."""
        self._message = text
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#000000"))
        p.setPen(QColor("#9a9aa8" if self._message else "#6b6b7a"))
        f = p.font()
        f.setPointSize(12 if self._message else 11)
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, tr(self._message or HINT))


class PlayerBackend(QObject):
    """Tüm motorların uyduğu ortak arayüz."""

    name = "base"

    position_changed = Signal(float)   # saniye
    duration_changed = Signal(float)   # saniye
    state_changed = Signal(str)        # "playing" | "paused" | "idle"
    ended = Signal()
    title_changed = Signal(str)
    loaded = Signal()           # dosya açıldı (durum değişmese bile her yüklemede)
    mouse_action = Signal(str)  # click | dblclick | mid | wheel_up | wheel_down
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = "idle"
        self.fast_start = True

    @property
    def state(self) -> str:
        return self._state

    def _set_state(self, s: str):
        if s != self._state:
            self._state = s
            self.state_changed.emit(s)

    # --- her motorun uygulaması gerekenler ---
    def widget(self) -> QWidget:
        raise NotImplementedError

    def load(self, url: str, start: float = 0.0, audio=None, headers=None, use_ytdl=None, title=None):
        raise NotImplementedError

    def play(self):
        raise NotImplementedError

    def pause(self):
        raise NotImplementedError

    def stop(self):
        raise NotImplementedError

    def seek(self, seconds: float, fast: bool = False):
        raise NotImplementedError

    def set_volume(self, volume: int):  # 0-100
        raise NotImplementedError

    def set_muted(self, muted: bool):
        raise NotImplementedError

    def set_speed(self, speed: float):
        raise NotImplementedError

    # --- isteğe bağlı ---
    def osd(self, text: str, ms: int = 1200):
        pass

    def message(self, text=None):
        pass

    # --- genel erişim (motor özelliklerine) ---
    def prop(self, name: str, default=None):
        return default

    def set_prop(self, name: str, value):
        pass

    def command(self, *args):
        pass

    def tracks(self, kind: str):
        return []  # [{id, lang, title, selected, external}]

    def media_info(self):
        return []  # [(etiket, değer)]

    def add_subtitle(self, path: str, title: str = None, lang: str = None) -> bool:
        return False

    def http_headers(self) -> list:
        """Son yüklenen akışın HTTP başlıkları ("Anahtar: değer" listesi); harici dosya indirmede kullanılır."""
        return []

    # --- altyazı (isteğe bağlı) ---
    def subtitle_tracks(self):
        return []  # [{id, lang, title, selected, external}]

    def set_subtitle_track(self, track_id: int):  # 0 = kapalı
        pass

    def sub_visible(self) -> bool:
        return True

    def set_sub_visible(self, visible: bool):
        pass

    def sub_delay(self) -> float:
        return 0.0

    def set_sub_delay(self, seconds: float):
        pass

    def apply_subtitle_style(self, options: dict):
        pass

    def toggle_pause(self):
        if self._state == "playing":
            self.pause()
        else:
            self.play()

    def shutdown(self):
        pass
