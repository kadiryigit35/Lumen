"""Özel pencere çerçevesi: sürüklenebilir başlık çubuğu, kenardan boyutlandırma, çerçevesiz diyalog."""
import time

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QToolButton, QVBoxLayout,
    QWidget,
)

from .i18n import tr
from .i18n_widgets import QLabel, QToolButton
from .icons import icon

GRIP = 5      # boyutlandırma şeridinin kalınlığı (px)
CORNER = 16   # köşe boyutlandırma bölgesi (px)


class ResizeFrame(QWidget):
    """Pencerenin kenarındaki ince şeridi tutar; sürükleyince sistem boyutlandırmasını başlatır.
    (Video penceresi fare olaylarını yuttuğu için şerit videonun dışında bırakılır.)"""

    def __init__(self, window):
        super().__init__()
        self._win = window
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_StyledBackground, True)

    def _edges(self, pos):
        if self._win.isMaximized() or self._win.isFullScreen():
            return Qt.Edge(0)
        w, h = self.width(), self.height()
        x, y = pos.x(), pos.y()
        e = Qt.Edge(0)
        if y < GRIP:
            e |= Qt.TopEdge
        elif y >= h - GRIP:
            e |= Qt.BottomEdge
        if x < GRIP:
            e |= Qt.LeftEdge
        elif x >= w - GRIP:
            e |= Qt.RightEdge
        # köşe kolaylığı: şeridin köşeye yakın kısmı iki kenarı birden tutar
        if e & (Qt.TopEdge | Qt.BottomEdge):
            if x < CORNER:
                e |= Qt.LeftEdge
            elif x >= w - CORNER:
                e |= Qt.RightEdge
        if e & (Qt.LeftEdge | Qt.RightEdge):
            if y < CORNER:
                e |= Qt.TopEdge
            elif y >= h - CORNER:
                e |= Qt.BottomEdge
        return e

    @staticmethod
    def _shape(e):
        horiz = bool(e & (Qt.LeftEdge | Qt.RightEdge))
        vert = bool(e & (Qt.TopEdge | Qt.BottomEdge))
        if horiz and vert:
            same = bool(e & Qt.LeftEdge) == bool(e & Qt.TopEdge)
            return Qt.SizeFDiagCursor if same else Qt.SizeBDiagCursor
        return Qt.SizeHorCursor if horiz else Qt.SizeVerCursor

    def mouseMoveEvent(self, ev):
        e = self._edges(ev.position().toPoint())
        if e:
            self.setCursor(self._shape(e))
        else:
            self.unsetCursor()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            e = self._edges(ev.position().toPoint())
            h = self._win.windowHandle()
            if e and h:
                h.startSystemResize(e)


class DragBar(QFrame):
    """Başlık çubuğu: sürükleyerek taşır, çift tıkla büyütür/küçültür."""

    def __init__(self, window, maximizable=True):
        super().__init__()
        self._win = window
        self._max = maximizable
        self._press = None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.globalPosition().toPoint()

    def mouseMoveEvent(self, e):
        if self._press is None:
            return
        if (e.globalPosition().toPoint() - self._press).manhattanLength() < 4:
            return
        self._press = None
        if self._max and self._win.isMaximized():
            ratio = e.position().x() / max(1, self.width())
            self._win.showNormal()
            g = self._win.frameGeometry()
            self._win.move(int(e.globalPosition().x() - g.width() * ratio), int(e.globalPosition().y() - 16))
        h = self._win.windowHandle()
        if h:
            h.startSystemMove()

    def mouseReleaseEvent(self, e):
        self._press = None

    def mouseDoubleClickEvent(self, e):
        if self._max and e.button() == Qt.LeftButton:
            self._win.showNormal() if self._win.isMaximized() else self._win.showMaximized()


def window_button(kind, tip, slot, color, close=False):
    b = QToolButton()
    b.setObjectName("winclose" if close else "winbtn")
    b.setIcon(icon(kind, color))
    b.setIconSize(QSize(16, 16))
    b.setToolTip(tip)
    b.setFocusPolicy(Qt.NoFocus)
    b.clicked.connect(slot)
    return b


class Toast(QFrame):
    """Pencerenin üstünde, ortada beliren geçici bildirim.
    Video penceresinin (mpv) üstünde görünebilmesi için ayrı, sahipli bir pencere olarak çizilir."""

    def __init__(self, owner):
        super().__init__(owner, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self._owner = owner
        self.setObjectName("toast")
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 16, 10)
        self.label = QLabel(objectName="toasttext")
        self.label.setTextFormat(Qt.PlainText)
        self.label.setWordWrap(True)
        lay.addWidget(self.label, 1)
        close = QToolButton()
        close.setText("×")
        close.setToolButtonStyle(Qt.ToolButtonTextOnly)
        close.setToolTip("Bildirimi kapat")
        close.setAccessibleName("Bildirimi kapat")
        close.setFocusPolicy(Qt.NoFocus)
        close.clicked.connect(self.hide)
        lay.addWidget(close, 0, Qt.AlignTop)
        self._last = ("", 0.0)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        # başka bir uygulamaya geçilince bildirim diğer pencerelerin üstünde kalmasın
        QApplication.instance().applicationStateChanged.connect(
            lambda s: self.hide() if s != Qt.ApplicationActive else None)

    @staticmethod
    def _breakable(text, limit=220, run=28):
        """Çok uzun metni kısalt; boşluksuz uzun parçalara (yol, link) satır kırma noktası ekle."""
        if len(text) > limit:
            text = text[: limit - 1] + "…"
        out, n = [], 0
        for ch in text:
            n = 0 if ch.isspace() else n + 1
            out.append(ch)
            if n >= run:
                out.append("\u200b")  # sıfır genişlikli boşluk: satır kırılabilir
                n = 0
        return "".join(out)

    def show_message(self, text, ms=3500, level="info", *, replaces=None, persistent=False):
        o = self._owner
        if not text or not o.isActiveWindow() or QApplication.activeModalWidget():
            self.hide()
            return
        now = time.monotonic()
        previous, shown_at = self._last
        if (not persistent and text == previous and now - shown_at < 10
                or self.isVisible() and level == "info" and not self._timer.isActive() and previous != replaces
                or self.isVisible() and level == "info" and now - shown_at < 3 and previous != replaces):
            return
        self._last = text, now
        if self.property("level") != level:
            self.setProperty("level", level)
            self.style().unpolish(self)
            self.style().polish(self)
        text = self._breakable(tr(text))
        maxw = max(260, int(o.width() * 0.7))
        w = min(maxw, self.label.fontMetrics().horizontalAdvance(text) + 64)
        self.label.setText(text)
        self.setFixedWidth(w)
        self.setFixedHeight(self.layout().totalHeightForWidth(w))
        if o.isFullScreen():
            g = o.screen().geometry()
            cx, top = g.center().x(), g.top() + 28
        else:
            tl = o.mapToGlobal(QPoint(0, 0))
            cx, top = tl.x() + o.width() // 2, tl.y() + 52   # başlık çubuğunun hemen altı
        self.move(cx - w // 2, top)
        self.show()
        self._timer.stop()
        if not persistent:
            self._timer.start(min(ms, 5000))

    def dismiss_message(self, *messages):
        if self._last[0] in messages:
            self.hide()


class StyledDialog(QDialog):
    """Sistem çerçevesi olmayan, temalı diyalog tabanı. İçerik self.body içine eklenir."""

    def __init__(self, parent, title):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.setObjectName("dialogFrame")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setModal(True)
        color = getattr(parent, "_text_color", "#e6e6ea")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        bar = DragBar(self, maximizable=False)
        bar.setObjectName("titlebar")
        bar.setFixedHeight(40)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(16, 0, 0, 0)
        bl.setSpacing(0)
        bl.addWidget(QLabel(title, objectName="title"))
        bl.addStretch(1)
        bl.addWidget(window_button("close", "Kapat", self.reject, color, close=True))
        outer.addWidget(bar)

        holder = QWidget()
        self.body = QVBoxLayout(holder)
        self.body.setContentsMargins(18, 16, 18, 16)
        self.body.setSpacing(10)
        outer.addWidget(holder, 1)


class LinkDialog(StyledDialog):
    url_ready = Signal(str)  # geçerli bir bağlantı yazıldı/yapıştırıldı: Enter'a basılmadan önce çözmeye başlanabilir

    def __init__(self, parent, title, text=""):
        super().__init__(parent, title)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(450)
        self._debounce.timeout.connect(self._emit_url)
        self.setMinimumWidth(580)
        self.body.addWidget(QLabel("Video bağlantısı:"))
        self.edit = QLineEdit(text)
        self.edit.setPlaceholderText("https://…")
        self.edit.setClearButtonEnabled(True)
        self.edit.returnPressed.connect(self.accept)
        self.edit.textChanged.connect(lambda _: self._debounce.start())
        self.body.addWidget(self.edit)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Ok).setText("Tamam")
        box.button(QDialogButtonBox.Cancel).setText("İptal")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self.body.addWidget(box)
        self.edit.selectAll()
        self.edit.setFocus()
        if text:
            self._debounce.start()

    def _emit_url(self):
        t = self.text()
        if t.lower().startswith(("http://", "https://")):
            self.url_ready.emit(t)

    def text(self):
        return self.edit.text().strip()
