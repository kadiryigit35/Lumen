from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider

from .i18n_widgets import QLabel, QPushButton
from .ui_chrome import StyledDialog


class AdjustDialog(StyledDialog):
    """Parlaklık / kontrast / doygunluk / gama / ton — değişiklik videoda canlı görünür."""

    ITEMS = [("Parlaklık", "brightness"), ("Kontrast", "contrast"), ("Doygunluk", "saturation"),
             ("Gama", "gamma"), ("Ton", "hue")]

    def __init__(self, parent, backend):
        super().__init__(parent, "Görüntü ayarları")
        self.setModal(False)  # video arkada görünsün
        self.setMinimumWidth(440)
        self._b = backend
        self._sliders = {}
        for label, prop in self.ITEMS:
            row = QHBoxLayout()
            name = QLabel(label)
            name.setFixedWidth(90)
            s = QSlider(Qt.Horizontal)
            s.setRange(-100, 100)
            try:
                s.setValue(int(backend.prop(prop, 0) or 0))
            except (TypeError, ValueError):
                s.setValue(0)
            val = QLabel(str(s.value()))
            val.setFixedWidth(36)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            s.valueChanged.connect(lambda v, p=prop, l=val: (l.setText(str(v)), backend.set_prop(p, int(v))))
            row.addWidget(name)
            row.addWidget(s, 1)
            row.addWidget(val)
            self.body.addLayout(row)
            self._sliders[prop] = s
        row = QHBoxLayout()
        reset = QPushButton("Sıfırla")
        reset.clicked.connect(lambda: [s.setValue(0) for s in self._sliders.values()])
        close = QPushButton("Kapat")
        close.clicked.connect(self.close)
        row.addStretch(1)
        row.addWidget(reset)
        row.addWidget(close)
        self.body.addLayout(row)


class InfoDialog(StyledDialog):
    """Medya bilgisi: codec, çözünürlük, donanım çözümleme, atlanan kareler (performans teşhisi için canlı)."""

    def __init__(self, parent, backend, extra=None):
        super().__init__(parent, "Medya bilgisi")
        self.setModal(False)
        self.setMinimumWidth(520)
        self._b = backend
        self._extra = extra
        self.label = QLabel(wordWrap=True)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body.addWidget(self.label)
        close = QPushButton("Kapat")
        close.clicked.connect(self.close)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        self.body.addLayout(row)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()

    def refresh(self):
        media = self._b.media_info()
        if not media:
            self.label.setText("Şu an oynatılan bir video yok (yükleme başarısız olduysa mpv hiçbir şey çözmemiştir).")
            return
        rows = media + (self._extra() if self._extra else [])
        if not rows:
            self.label.setText("Şu an oynatılan bir video yok.")
            return
        self.label.setText("\n".join(f"{k}:  {v}" for k, v in rows))

    def closeEvent(self, e):
        self._timer.stop()
        super().closeEvent(e)
