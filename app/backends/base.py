from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPolygonF
from PySide6.QtWidgets import QWidget

from ..i18n import tr

HINT = "Bir medya dosyası sürükleyip bırak\n\nCtrl+O  dosya aç    ·    Ctrl+V  bağlantı yapıştır"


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
        self._audio_title = None
        self._accent = "#7c5cff"

    @property
    def shows_audio(self):
        return self._audio_title is not None

    def set_audio(self, title=None, accent="#7c5cff"):
        """Görüntüsü olmayan ses için kapak yerine geçen çizim; kapak varsa mpv üstüne çizer. None: kapalı."""
        self._audio_title, self._accent = title, accent
        self.update()

    def _paint_audio(self, p):
        p.setRenderHint(QPainter.Antialiasing)
        side = max(96, min(220, min(self.width(), self.height()) // 3))
        box = QRectF((self.width() - side) / 2, (self.height() - side) / 2 - 20, side, side)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#17171f"))
        p.drawRoundedRect(box, side * 0.12, side * 0.12)
        p.save()
        p.translate(box.topLeft())
        p.scale(side / 100, side / 100)       # nota 100x100'lük alanda çizilir
        p.setBrush(QColor(self._accent))
        p.drawEllipse(QRectF(25, 62, 20, 15))
        p.drawEllipse(QRectF(57, 55, 20, 15))
        p.drawRect(QRectF(40, 32, 5, 38))
        p.drawRect(QRectF(72, 25, 5, 38))
        p.drawPolygon(QPolygonF([QPointF(40, 31), QPointF(77, 23), QPointF(77, 34), QPointF(40, 42)]))
        p.restore()
        f = p.font()
        f.setPointSize(12)
        p.setFont(f)
        p.setPen(QColor("#c9c9d3"))
        area = QRectF(24, box.bottom() + 16, self.width() - 48, 30)
        text = p.fontMetrics().elidedText(self._audio_title, Qt.ElideMiddle, int(area.width()))
        p.drawText(area, Qt.AlignCenter, text)

    def set_message(self, text=None):
        """Video penceresi açılana kadar görünen yazı ('Yükleniyor…' gibi). None: karşılama yazısı."""
        self._message = text
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#000000"))
        if not self._message and self.shows_audio:
            self._paint_audio(p)
            return
        p.setPen(QColor("#9a9aa8" if self._message else "#6b6b7a"))
        f = p.font()
        f.setPointSize(12 if self._message else 11)
        p.setFont(f)
        p.drawText(self.rect().adjusted(16, 0, -16, 0), Qt.AlignCenter | Qt.TextWordWrap, tr(self._message or HINT))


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
