"""Ayar penceresi için hafif modern bileşenler: açma/kapama anahtarı ve kartlar."""
from PySide6.QtCore import QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPalette
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


def switch_class(base):
    """Verilen QCheckBox sınıfından (çeviri desteğiyle) anahtar görünümlü sınıf üretir."""
    class Switch(base):
        accent = "#7c5cff"
        animate = True

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._knob = None          # None: durumu doğrudan izle
            self._anim = None
            self.setCursor(Qt.PointingHandCursor)
            self.setAttribute(Qt.WA_Hover, True)
            self.toggled.connect(self._slide)

        def _slide(self, on):
            if not (self.animate and self.isVisible()):
                self._knob = None
                return self.update()
            if self._anim is None:
                self._anim = QVariantAnimation(self)
                self._anim.setDuration(150)
                self._anim.valueChanged.connect(self._step)
                self._anim.finished.connect(self.sync)   # bitince yine gerçek durumu izle
            start = self._knob if self._knob is not None else float(not on)
            self._anim.stop()
            self._anim.setStartValue(float(start))
            self._anim.setEndValue(float(on))
            self._anim.start()

        def sync(self):
            """Görünümü gerçek durumla eşitle."""
            self._knob = None
            self.update()

        def _step(self, v):
            self._knob = float(v)
            self.update()

        def sizeHint(self):
            return QSize(46 + self.fontMetrics().horizontalAdvance(self.text()) + 4, 24)

        minimumSizeHint = sizeHint

        def hitButton(self, pos):
            return self.rect().contains(pos)

        def paintEvent(self, _e):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            if not self.isEnabled():
                p.setOpacity(0.45)
            k = self._knob if self._knob is not None else float(self.isChecked())
            off, on = QColor(128, 128, 145, 105), QColor(self.accent)
            track = QColor(*[int(a + (b - a) * k) for a, b in zip(off.getRgb(), on.getRgb())])
            y = (self.height() - 20) / 2
            p.setPen(Qt.NoPen)
            if self.underMouse() or self.hasFocus():      # çok hafif parlama
                glow = QColor(self.accent)
                glow.setAlpha(55)
                p.setBrush(glow)
                p.drawRoundedRect(QRectF(0, y - 2, 40, 24), 12, 12)
            p.setBrush(track)
            p.drawRoundedRect(QRectF(2, y, 36, 20), 10, 10)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QRectF(4 + 16 * k, y + 2, 16, 16))
            p.setPen(self.palette().color(QPalette.WindowText))
            p.drawText(self.rect().adjusted(46, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())

    return Switch


def cardify(layout):
    """Dikey yerleşimi kartlara böler: her 'title' etiketi yeni bir kart başlatır."""
    items = []
    while layout.count():
        items.append(layout.takeAt(0))
    card = None
    for item in items:
        widget, sub, spacer = item.widget(), item.layout(), item.spacerItem()
        if spacer is not None:
            if spacer.expandingDirections() & Qt.Vertical:
                layout.addStretch(1)
                card = None
            continue           # sabit boşluklar: kart aralığı onların yerini tutar
        if card is None or (isinstance(widget, QLabel) and widget.objectName() == "title"):
            frame = QFrame(objectName="card")
            card = QVBoxLayout(frame)
            card.setContentsMargins(14, 10, 14, 10)
            card.setSpacing(6)
            layout.addWidget(frame)
        if widget is not None:
            card.addWidget(widget)
        elif sub is not None:
            card.addLayout(sub)
    layout.setSpacing(8)
