"""Video oynarken altyazı gecikmesini ayarlayan küçük yüzen panel."""
from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

from . import keys
from .i18n_widgets import QLabel, QPushButton

ALPHA = 0.82
STYLE = """
QFrame#subbody { background:#17171d; border:1px solid #3a3a48; border-radius:10px; }
QLabel { color:#eeeef2; background:transparent; }
QLabel#subvalue { font-size:22px; font-weight:bold; }
QPushButton { color:#eeeef2; background:#2a2a35; border:none; border-radius:6px; padding:6px 8px; }
QPushButton:hover { background:#3a3a4a; }
QPushButton:pressed { background:#4a4a60; }
"""


class SubDelayPanel(QFrame):
    def __init__(self, window):
        super().__init__(window, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self._win = window
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)   # yuvarlak köşelerin dışı beyaz kalmasın
        self.setStyleSheet("SubDelayPanel { background:transparent; border:none; }" + STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QFrame(objectName="subbody")
        outer.addWidget(body)
        lay = QVBoxLayout(body)

        head = QHBoxLayout()
        head.addWidget(QLabel("Altyazı gecikmesi"), 1)
        head.addWidget(self._button("✕", self.hide))
        lay.addLayout(head)

        self.value = QLabel(objectName="subvalue")
        self.value.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.value)

        row = QHBoxLayout()
        for delta in (-0.5, -0.1, 0.1, 0.5):
            b = self._button(f"{delta:+.1f}", lambda _=False, d=delta: window._sub_delay(d))
            b.setAutoRepeat(True)
            row.addWidget(b)
        lay.addLayout(row)
        self.reset = self._button("Sıfırla", lambda: window._sub_delay(0))
        lay.addWidget(self.reset)

        self.hint = QLabel()
        self.hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.hint)

    def _button(self, text, slot):
        b = QPushButton(text)
        b.setFocusPolicy(Qt.NoFocus)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def refresh(self):
        cfg = self._win.cfg
        self.setWindowOpacity(ALPHA if cfg.get("sub_panel_alpha") else 1.0)
        k = lambda d: keys.key_for(cfg, d) or "—"
        self.hint.setText(f"{k('Z')} / {k('X')}: ∓0.1 sn\n{k('Shift+Z')} / {k('Shift+X')}: ∓0.5 sn\n"
                          f"{k('C')}: sıfırla · {k('G')}: aç / kapat")
        self.value.setText(f"{self._win.backend.sub_delay():+.1f} sn")

    def place(self):
        """Videonun sağ üst köşesi: altyazıyı ve kontrol çubuğunu kapatmaz."""
        self.adjustSize()
        video = self._win.video
        self.move(video.mapToGlobal(QPoint(video.width() - self.width() - 16, 56)))

    def toggle(self):
        if self.isVisible():
            self.hide()
            return
        self.refresh()
        self.place()
        self.show()
        self.raise_()
