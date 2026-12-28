"""İsteğe bağlı görsel efektler. Hepsi ayrı ayrı kapatılabilir; kapalıyken mevcut sade görünüm aynen kalır."""
import ctypes
import math
import os
import random
import sys
import time

from PySide6.QtCore import (
    QEasingCurve, QEvent, QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation,
)
from PySide6.QtGui import QColor, QCursor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QCheckBox, QDialog, QRadioButton, QWidget,
)

from . import i18n, profiles
from .frost import FrostPatch
from .icons import icon
from .snowman import draw_snowman

FX_KEYS = ("fx_splash", "fx_ui_anim", "fx_glow", "fx_button_anim", "fx_panel_anim", "fx_snow")
AFK_SECONDS = 300  # bu kadar süre klavye / fare kullanılmazsa kardan adam gelir
VISIT_CHANCE = 0.0001    # her saniye %0,01 ihtimalle selam ziyareti (ortalama ~2,8 saatte bir)


class _LastInput(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint), ("tick", ctypes.c_uint)]


def idle_seconds() -> float:
    """Son klavye / fare hareketinden beri geçen süre (yalnız Windows; diğerlerinde 0)."""
    if not sys.platform.startswith("win"):
        return 0.0

    info = _LastInput(ctypes.sizeof(_LastInput), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    return ((ctypes.windll.kernel32.GetTickCount() - info.tick) & 0xFFFFFFFF) / 1000.0


def os_reduce_motion() -> bool:
    """Windows 'Animasyon efektleri' kapalıysa True."""
    if not sys.platform.startswith("win"):
        return False
    try:
        enabled = ctypes.c_int(1)
        ok = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
        return bool(ok) and not enabled.value
    except Exception:
        return False


def hardware_defaults() -> dict:
    """İlk açılışta bir kez: 6+ iş parçacığı ve yaklaşık 8 GB+ RAM varsa efektler açık."""
    capable = (os.cpu_count() or 2) >= 6 and (profiles.total_ram_gb() or 0) >= 7.5
    reduce = os_reduce_motion()
    values = {k: capable and not reduce for k in FX_KEYS}
    values["fx_glow"] = capable       # hareket içermez
    # kar, tam pencere katmanını sürekli çizdiği için en ağır efekt: yalnız daha güçlü bilgisayarda açık gelir
    values["fx_snow"] = values["fx_snow"] and (os.cpu_count() or 2) >= 8 and (profiles.total_ram_gb() or 0) >= 11.5
    values["fx_reduce_motion"] = reduce
    return values


def enabled(cfg, key) -> bool:
    if key != "fx_glow" and cfg.get("fx_reduce_motion"):
        return False
    return cfg.get(key)


def duration(cfg, base_ms) -> int:
    return int(base_ms * 100 / max(50, min(200, cfg.get("fx_anim_speed"))))


def in_snow_season() -> bool:
    t = time.localtime()
    return (t.tm_mon == 12 and t.tm_mday >= 15) or (t.tm_mon == 1 and t.tm_mday <= 7)


def _fade(widget, ms):
    target = widget.property("fx_alpha") or 1.0   # yarı saydam panel: belirme bu değerde biter
    widget.setWindowOpacity(0.0)
    a = QVariantAnimation(widget)
    a.setStartValue(0.0)
    a.setEndValue(float(target))
    a.setDuration(ms)
    a.valueChanged.connect(lambda v: widget.setWindowOpacity(float(v)))
    a.finished.connect(a.deleteLater)
    a.start()


def swap_icon(button, old, new, ms):
    """Simge geçişi: eskisi dönerek küçülür, yenisi hafif sekerek gelir. ms=0: animasyonsuz."""
    running = getattr(button, "_swap", None)
    if running is not None:      # art arda basışta önceki geçiş yenisini ezmesin
        running.stop()
        running.deleteLater()
        button._swap = None
    if ms <= 0:
        button.setIcon(new)
        return
    pixmaps = old.pixmap(96, 96), new.pixmap(96, 96)

    def step(value):
        t = float(value)
        if t < 0.35:             # eski simge çıkıyor
            u = t / 0.35
            pm, scale, angle, alpha = pixmaps[0], 1 - 0.6 * u, 60 * u, 1 - u
        else:                    # yeni simge geliyor (hedefi hafif aşıp oturur)
            u = (t - 0.35) / 0.65
            back = 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2
            pm, scale, angle, alpha = pixmaps[1], 0.4 + 0.6 * back, -60 * (1 - back), min(1.0, u * 2)
        canvas = QPixmap(96, 96)
        canvas.fill(Qt.transparent)
        p = QPainter(canvas)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(alpha)
        p.translate(48, 48)
        p.rotate(angle)
        p.scale(scale, scale)
        p.drawPixmap(QRectF(-48, -48, 96, 96), pm, QRectF(pm.rect()))
        p.end()
        button.setIcon(QIcon(canvas))

    a = button._swap = QVariantAnimation(button)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setDuration(ms)
    a.valueChanged.connect(step)
    a.finished.connect(lambda: button.setIcon(new))
    a.start()


class Splash(QWidget):
    """Ana pencereden ÖNCE ekranın ortasında kısa logo; bitince on_done pencereyi açar."""

    def __init__(self, window, cfg, accent, on_done=None):
        super().__init__(window, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._on_done = on_done
        self._pm = icon("logo", accent).pixmap(256, 256)
        self.resize(220, 220)
        self.move(window.screen().availableGeometry().center() - QPoint(110, 110))
        self._v = 0.0
        a = QVariantAnimation(self)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setDuration(duration(cfg, 1000))
        a.valueChanged.connect(self._step)
        a.finished.connect(self.close)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.show()
        a.start()

    def _step(self, v):
        self._v = float(v)
        self.update()

    def paintEvent(self, _e):
        v = self._v
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(max(0.0, min(1.0, v * 4, (1.0 - v) * 4)))
        grow = 1.0 - (1.0 - min(1.0, v * 1.6)) ** 3   # yumuşak yavaşlayan büyüme
        size = 96 + 36 * grow
        p.drawPixmap(QRectF((220 - size) / 2, (220 - size) / 2, size, size), self._pm, QRectF(self._pm.rect()))

    def mousePressEvent(self, _e):
        self.close()

    def closeEvent(self, e):
        done, self._on_done = self._on_done, None
        if done:
            done()
        super().closeEvent(e)


class Ripple(QWidget):
    def __init__(self, button, pos, color, ms):
        super().__init__(button)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setGeometry(button.rect())
        self._pos, self._color, self._v = QPointF(pos), QColor(color), 0.0
        a = QVariantAnimation(self)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setDuration(ms)
        a.valueChanged.connect(self._step)
        a.finished.connect(self.deleteLater)
        self.show()
        a.start()

    def _step(self, v):
        self._v = float(v)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        if self.parentWidget().objectName() == "play":
            clip.addEllipse(QRectF(self.rect()))
        else:
            clip.addRoundedRect(self.rect(), 8, 8)   # dalga köşeli taşmasın
        p.setClipPath(clip)
        t = 1.0 - (1.0 - self._v) ** 3           # hızlı başla, yumuşak bit
        c = QColor(self._color)
        c.setAlpha(int(110 * (1.0 - self._v)))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        r = 4 + t * math.hypot(self.width(), self.height())
        p.drawEllipse(self._pos, r, r)


class Glow(QWidget):
    """Düğmenin İÇİNE çizilen ışık: ebeveyn kenarlarında kesilmez, her zaman simetriktir."""

    def __init__(self, button):
        super().__init__(button)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.color, self.level = QColor(), 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def fade(self, target, ms):
        self._anim.stop()
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self._anim.setStartValue(float(self.level))
        self._anim.setEndValue(float(target))
        self._anim.setDuration(ms)
        self._anim.start()

    def _step(self, v):
        self.level = float(v)
        self.update()

    def paintEvent(self, _e):
        if self.level <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(self.color)
        a = self.color.alphaF() * self.level
        if isinstance(self.parentWidget(), (QCheckBox, QRadioButton)):
            # yazılı seçenek: kutu ışıltısı yerine yazının altına soldan uzayan ince çizgi
            end = min(self.width(), self.parentWidget().sizeHint().width()) - 2
            c.setAlphaF(min(1.0, self.level))
            p.setPen(QPen(c, 2, Qt.SolidLine, Qt.RoundCap))
            left = 46 if hasattr(self.parentWidget(), "_knob") else 24   # anahtar / normal onay kutusu
            p.drawLine(QPointF(left, self.height() - 1),
                       QPointF(left + max(0, end - left) * self.level, self.height() - 1))
            return
        if self.parentWidget().objectName() == "play":
            # yuvarlak düğme: kenar boyunca kendini çizen açık renk halka (vurgu zeminde vurgu rengi görünmez)
            side = min(self.width(), self.height())
            circle = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, int(28 * self.level)))
            p.drawEllipse(circle)
            p.setBrush(Qt.NoBrush)
            for inset, width, alpha in ((2.0, 2.0, 230), (4.0, 3.0, 60)):
                p.setPen(QPen(QColor(255, 255, 255, int(alpha * self.level)), width, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(circle.adjusted(inset, inset, -inset, -inset), 90 * 16, int(-360 * 16 * self.level))
            return
        c.setAlphaF(a * 0.18)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)
        p.setBrush(Qt.NoBrush)
        # kenardan içeri sönen halkalar: dört yanda eşit, neon kenar ışığı
        for inset, k in ((1, 0.9), (2, 0.45), (3, 0.22), (4, 0.10)):
            c.setAlphaF(a * k)
            p.setPen(QPen(c, 1.2))
            p.drawRoundedRect(self.rect().adjusted(inset, inset, -inset, -inset), 9 - inset, 9 - inset)


def _flake_images(ratio):
    """Uzakta ince taneler, yakında odak dışı yumuşak taneler. Kare başına yalnızca kopyalanır."""
    images = []
    for i in range(12):
        depth = i / 11
        radius = 1.05 + 3.8 * depth ** 2
        center = QPointF(5, 5)
        glow = QRadialGradient(center, radius)
        alpha = int(156 + 82 * math.sin(depth * math.pi))
        glow.setColorAt(0, QColor(249, 253, 255, alpha))
        glow.setColorAt(0.38, QColor(227, 241, 255, int(alpha * (0.9 - 0.45 * depth))))
        glow.setColorAt(1, QColor(204, 229, 255, 0))
        pm = QPixmap(round(10 * ratio), round(10 * ratio))
        pm.setDevicePixelRatio(ratio)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.fillRect(0, 0, 10, 10, glow)
        p.end()
        images.append(pm)
    return images


class Snow(QWidget):
    """Fareye saydam, ayrı bir katman (mpv'nin yerel penceresinin üstünde de çizilebilir)."""

    def __init__(self, window):
        super().__init__(window, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowTransparentForInput
                         | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.level = 0.0      # görünürlük 0-1 (yumuşak belirip kaybolur)
        self._pile = []       # sütun başına biriken kar (px)
        self._man = 0.0       # kardan adamın görünürlüğü 0-1
        self._man_age = 0.0   # belirdiğinden beri geçen süre (animasyon zamanı)
        self._asking = False  # True: "Hâlâ orada mısın?", False: "Merhaba!"
        self.frost = 0.0      # buzlanmanın süresi (sn): her yama kendi zamanında başlar
        self.seed = random.getrandbits(32)
        self._ice, self._ratio = {}, None
        self.visiting = False  # kısa selam ziyareti (video oynarken de olabilir)
        self._cursor_x = 0    # süpürme yönü için önceki imleç konumu
        self._bits = []       # dağılan parçalar [x, y, vx, vy, ömür]
        self._ground = 0.0
        self._time = 0.0
        self.restart()

    def restart(self):
        """Taneler ekranın üstünde bekler: yağış bir anda değil, yavaş yavaş başlar."""
        self._pile = []       # eski birikinti geri gelmesin
        self._drift = None
        self._drift_key = None
        self._drift_until = 0.0
        self._bits = []
        # [x (0-1), y (0-1), derinlik (0-1), salınım fazı]
        self._flakes = [[random.random(), -random.random(), random.random(), random.uniform(0, 6.28)]
                        for _ in range(110)]

    def _column(self, x):
        return max(0, min(len(self._pile) - 1, int(x / 6)))

    def advance(self, seconds, ground, idle=0.0):
        """Geçen gerçek süreye göre ilerler. ground: karın biriktiği yükseklik (kontrol çubuğunun üstü)."""
        w, h = max(1, self.width()), max(1, self.height())
        cols = w // 6 + 1
        if len(self._pile) != cols:     # pencere boyutu değişti: birikintiyi yeni genişliğe yay
            old = self._pile or [0.0]
            self._pile = [old[i * len(old) // cols] for i in range(cols)]
        self._ground = ground
        self._time += seconds
        weather = self.level > 0     # yalnız selam ziyaretinde kar / buz ilerlemez
        if weather:
            self.frost = min(900.0, self.frost + seconds)
        afk = weather and idle >= AFK_SECONDS     # video izlerken girdi olmaması "uzakta" sayılmaz
        if afk or self.visiting:
            self._asking = afk and not self.visiting
            self._man = min(1.0, self._man + seconds / 0.45)
        else:
            self._man = max(0.0, self._man - seconds / 0.35)
        self._man_age = self._man_age + seconds if self._man > 0 else 0.0
        wind = 0.6 * math.sin(self._time * 0.13) + 0.4 * math.sin(self._time * 0.37 + 1.7)
        for f in self._flakes if weather else ():
            f[0] = (f[0] + wind * 0.02 * (0.3 + f[2]) * seconds) % 1.0
            old_y = f[1] * h
            f[1] += (0.03 + 0.08 * f[2]) * seconds
            f[3] += (0.6 + f[2]) * seconds
            x, y = f[0] * w, f[1] * h
            col = self._column(x)
            landed = old_y <= ground + 8 and y >= ground - self._pile[col]
            if landed:
                for d, amount in ((-1, 0.9), (0, 1.8), (1, 0.9)):
                    i = max(0, min(cols - 1, col + d))
                    self._pile[i] = self._pile[i] + amount * (1.3 - i / cols)

            if landed or f[1] > 1.02:
                f[0], f[1] = random.random(), random.uniform(-0.15, -0.02)
        if weather:
            self._play_with_cursor()
            self._settle(seconds)
        for b in self._bits:
            b[0] += b[2] * seconds
            b[1] += b[3] * seconds
            b[3] += 320 * seconds
            b[4] -= seconds
        self._bits = [b for b in self._bits if b[4] > 0]
        self.update()

    def _man_base(self):
        x = self.width() * 0.84
        pile = self._pile[self._column(x)] if self.level > 0 else 0.0
        return x, self._ground - pile * 0.5

    def _burst(self, x, y, count):
        self._bits += [[x, y, random.uniform(-90, 90), random.uniform(-150, -20), random.uniform(0.4, 0.9)]
                       for _ in range(count)]

    def _settle(self, seconds):
        """Yığın fiziği: dik yamaç yana kayar; boyla orantılı yavaş erime sert bir sınır olmadan denge kurar."""
        pile = self._pile
        for i in range(len(pile) - 1):
            diff = pile[i] - pile[i + 1]
            if abs(diff) > 2.0:
                move = math.copysign((abs(diff) - 2.0) * 0.25, diff)
                pile[i] -= move
                pile[i + 1] += move
        keep = max(0.0, 1.0 - 0.003 * seconds)
        # Kalınlaşan tabaka daha hızlı erir, uzun bekleyişlerde resmi örtmez.
        limit = max(1.0, min(58.0, self._ground * 0.11))
        melt = 0.006 * seconds / (limit * limit)
        self._pile = [height * max(0.0, keep - melt * height * height) for height in pile]

    def _play_with_cursor(self):
        """Katman fareye saydam; imleç konumu okunarak kar gidiş yönüne doğru itilir."""
        pos = self.mapFromGlobal(QCursor.pos())
        x, y = pos.x(), pos.y()
        previous, self._cursor_x = self._cursor_x, x
        if x == previous or not 0 <= x <= self.width():
            return
        col = self._column(x)
        if not self._ground - self._pile[col] - 12 < y < self._ground + 4:
            return
        push = 6 if x > previous else -6
        swept = False
        for i in range(max(0, col - 3), min(len(self._pile), col + 4)):
            if self._pile[i] > 3:
                moved = self._pile[i] * 0.4
                self._pile[i] -= moved
                self._pile[max(0, min(len(self._pile) - 1, i + push))] += moved * 0.9
                swept = True
        if swept:
            self._drift_until = 0.0
            self._burst(x, y, 2)

    def paintEvent(self, _e):
        if not self._pile:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.level <= 0:
            self._paint_snowman(p)
            return
        p.setOpacity(self.level)
        ratio = min(1.5, self.devicePixelRatioF())
        if self._ratio != ratio:
            self._ice.clear()
            self._sprites = _flake_images(ratio)
            self._ratio = ratio
        self._paint_frost(p)
        p.setPen(Qt.NoPen)
        w, h = self.width(), self.height()
        for x, y, depth, phase in self._flakes:
            if y * h >= -5:
                pos = QPointF(x * w + math.sin(phase) * (4 + 10 * depth) - 5, y * h - 5)
                p.drawPixmap(pos, self._sprites[round(depth * 11)])
        self._paint_drift(p)
        for x, y, _vx, _vy, life in self._bits:
            p.setBrush(QColor(255, 255, 255, int(255 * min(1.0, life * 2))))
            p.drawEllipse(QPointF(x, y), 2.2, 2.2)
        p.setOpacity(1.0)
        self._paint_snowman(p)

    def _paint_drift(self, p):
        # Yığın tanelerden çok daha yavaş değişir. Yalnız alt şeridi yenile.
        key = (self.size(), self._ratio)
        if self._time >= self._drift_until or self._drift_key != key:
            self._drift_key = key
            self._drift_until = self._time + 0.25
            self._drift = self._drift_image()
        if self._drift is not None:
            p.drawPixmap(QPointF(0, self._ground - self._drift.deviceIndependentSize().height()), self._drift)

    def _drift_image(self):
        depth = max(self._pile)
        if depth < 0.5:
            return None
        ratio = self._ratio
        pm = QPixmap(math.ceil(self.width() * ratio), math.ceil((depth + 3) * ratio))
        pm.setDevicePixelRatio(ratio)
        pm.fill(Qt.transparent)
        g = pm.deviceIndependentSize().height()
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        ridge = QPainterPath(QPointF(0, g - self._pile[0]))
        previous = self._pile[0]
        for i, height in enumerate(self._pile):
            ridge.lineTo(i * 6, g - (previous + height) * 0.5)
            previous = height
        ridge.lineTo(self.width(), g - self._pile[-1])
        bank = QPainterPath(ridge)
        bank.lineTo(self.width(), g + 1)
        bank.lineTo(0, g + 1)
        shade = QLinearGradient(0, g - depth, 0, g)
        shade.setColorAt(0, QColor(228, 242, 255, 235))
        shade.setColorAt(0.55, QColor(186, 209, 232, 228))
        shade.setColorAt(1, QColor(131, 162, 195, 195))
        p.fillPath(bank, shade)
        p.strokePath(ridge, QPen(QColor(243, 250, 255, 175), 1.0))
        p.end()
        return pm

    def _paint_frost(self, p):
        if self.frost <= 40 or self.level <= 0:
            return
        w, h = self.width(), self.height()
        scale = min(1.0, w / 860, h / 510)
        # Karşı köşeler farklı zamanlarda ve farklı yönlerde büyür. Orta alan açık kalır.
        building = False
        for i, (delay, duration, right, bottom, sx, sy, alpha) in enumerate((
                (40, 360, False, False, 1.0, 1.0, 0.78),
                (220, 390, True, True, 0.84, 0.64, 0.67),
                (460, 340, True, False, 0.36, 0.77, 0.54))):
            if self.frost <= delay:
                break
            if i not in self._ice:
                if building:
                    break   # Oynatma sonrasında bütün köşeleri aynı karede başlatma.
                self._ice[i] = FrostPatch(self.seed + i, self._ratio)
                building = True
            patch = self._ice[i]
            image = patch.image(min(1.0, (self.frost - delay) / duration))
            if self.seed % 2:
                right = not right
            p.save()
            p.setOpacity(alpha * self.level)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.translate(w if right else 0, h if bottom else 0)
            p.scale((-1 if right else 1) * scale * sx, (-1 if bottom else 1) * scale * sy)
            p.drawPixmap(0, 0, image)
            p.restore()

    def _paint_snowman(self, p):
        if self._man <= 0:
            return
        x, base = self._man_base()
        if i18n.language() == "en":
            text = "Are you still there?" if self._asking else "Hi there!"
        else:
            text = "Hâlâ orada mısın?" if self._asking else "Merhaba!"
        draw_snowman(p, x, base, self._man_age, self._man, text, self.width())


class Effects(QObject):
    """Uygulama genelindeki olay süzgeci; hiçbir efekt açık değilse kurulu kalmaz."""

    def __init__(self, window, cfg):
        super().__init__(window)
        self._win, self._cfg = window, cfg
        self._installed = False
        self._snow = None
        self._snow_wait = 0.0     # video durduktan sonra geçen süre
        self._visit_until = 0.0
        self._snow_timer = QTimer(self)
        self._snow_timer.setInterval(200)
        self._frost_seed = random.getrandbits(32)
        self._frost_age = 0.0
        self._next_visit = time.monotonic() + random.expovariate(VISIT_CHANCE)
        self._snow_last = time.monotonic()
        self._snow_timer.timeout.connect(self._tick_snow)
        window.backend.state_changed.connect(self._wake_snow)
        self.apply()

    def on(self, key):
        return enabled(self._cfg, key)

    def apply(self):
        """Ayar değişince çağrılır."""
        need = any(self.on(k) for k in ("fx_ui_anim", "fx_glow", "fx_button_anim", "fx_panel_anim"))
        app = QApplication.instance()
        if need and not self._installed:
            app.installEventFilter(self)
        elif not need and self._installed:
            app.removeEventFilter(self)
        self._installed = need
        if not self.on("fx_glow"):
            for w in app.allWidgets():
                if isinstance(w, Glow):
                    w.hide()
                    w.level = 0.0
        if self.on("fx_snow") and in_snow_season():
            self._snow_timer.start(200)
        else:
            self.shutdown()

    def _wake_snow(self, state):
        if self._snow_timer.isActive():
            self._snow_last = time.monotonic()
            self._snow_timer.start(40 if self._snow is not None else 200)

    def _release_snow(self):
        if self._snow is not None:
            self._frost_age = self._snow.frost
            self._snow.hide()
            self._snow.deleteLater()
            self._snow = None

    def shutdown(self):
        self._snow_timer.stop()
        self._snow_wait = 0.0
        self._visit_until = 0.0
        self._release_snow()
        self._frost_age = 0.0

    def _tick_snow(self):
        w = self._win
        if not in_snow_season():
            self.shutdown()
            return
        now = time.monotonic()
        step = min(0.25, now - self._snow_last)
        self._snow_last = now
        if not w.isVisible() or w.isMinimized():
            self._snow_wait = self._visit_until = 0.0
            self._release_snow()
            self._snow_timer.setInterval(1000)
            return

        dialog = QApplication.activeModalWidget() is not None
        playing = w.state == "playing"
        self._snow_wait = self._snow_wait + step if not playing and not dialog else 0.0
        falling = self._snow_wait >= 5.0
        # Selam ziyaretinin zamanını bir kez seç. Oynatırken her karede zar atmaya gerek yok.
        if now >= self._next_visit:
            self._visit_until = now + 0.45 + random.uniform(2, 3)
            self._next_visit = self._visit_until + random.expovariate(VISIT_CHANCE)
        if dialog:
            self._visit_until = 0.0
        visiting = now < self._visit_until
        if self._snow is None:
            if not (falling or visiting):
                if playing:
                    # Duraklatma ve durdurma sinyalleri beklemeyi hemen keser.
                    self._snow_timer.setInterval(max(200, min(3600000, int((self._next_visit - now) * 1000))))
                else:
                    self._snow_timer.setInterval(200)
                return
            self._snow = Snow(w)
            self._snow.seed, self._snow.frost = self._frost_seed, self._frost_age
        elif falling and self._snow.level <= 0:
            self._snow.restart()
        snow = self._snow
        snow.visiting = visiting
        if falling and snow.level <= 0:
            snow.frost *= 0.6     # videodan sonra buz bir miktar çözülmüş olur
        fade = step * 3 if dialog else step
        snow.level = min(1.0, snow.level + step / 2) if falling else max(0.0, snow.level - fade)
        if snow.level <= 0 and snow._man <= 0 and not visiting:
            self._release_snow()
            self._snow_timer.setInterval(200)
            return

        # Katman yalnız oynatma alanını kaplar. Liste, başlık ve kontroller açık kalır.
        video = w.video
        top = w.titlebar.height() if w.titlebar.isVisible() else 0
        pos = video.mapToGlobal(QPoint(0, top))
        height = max(1, video.height() - top)
        if w.controls.isVisible():
            ground = w.controls.mapToGlobal(QPoint(0, 0)).y() - pos.y()
            if ground > 0:
                height = min(height, ground)
        snow.setGeometry(pos.x(), pos.y(), video.width(), height)
        pixels = video.width() * height * video.devicePixelRatioF() ** 2
        interval = 66 if pixels > 3000000 else 50 if pixels > 1600000 else 40
        if self._snow_timer.interval() != interval:
            self._snow_timer.setInterval(interval)
        if not snow.isVisible():
            snow.show()
            if QApplication.applicationState() == Qt.ApplicationActive:
                snow.raise_()
        snow.advance(step * self._cfg.get("fx_anim_speed") / 100.0, height, idle_seconds())

    def eventFilter(self, obj, event):
        t = event.type()
        if t == QEvent.Show:
            if isinstance(obj, QDialog) and self.on("fx_panel_anim"):
                _fade(obj, duration(self._cfg, 200))
            elif isinstance(obj, QWidget) and obj.objectName() in ("toast", "hud") and self.on("fx_ui_anim"):
                _fade(obj, duration(self._cfg, 180))
        elif t in (QEvent.Enter, QEvent.Leave, QEvent.MouseButtonPress, QEvent.MouseButtonRelease) \
                and isinstance(obj, QAbstractButton):
            self._button(obj, t, event)
        return False

    def _button(self, b, t, event):
        if b.objectName() in ("winbtn", "winclose"):
            return   # pencere düğmeleri kendi renginde kalsın (çarpı: kırmızı)
        if t == QEvent.Enter and b.isEnabled() and self.on("fx_glow"):
            glow = b.findChild(Glow) or Glow(b)
            glow.color = QColor(self._win._accent)
            glow.color.setAlpha(int(40 + self._cfg.get("fx_glow_strength") * 1.3))
            glow.fade(1.0, duration(self._cfg, 160))
        elif t == QEvent.Leave:
            glow = b.findChild(Glow)
            if glow is not None:
                glow.fade(0.0, duration(self._cfg, 380))   # menü / pencere açılınca yumuşakça söner
        elif t == QEvent.MouseButtonPress and self.on("fx_button_anim") and event.button() == Qt.LeftButton:
            Ripple(b, event.position(), self._win._accent, duration(self._cfg, 340))
            # oynat düğmesinin kendi simge geçişi var (swap_icon): üstüne zıplama bindirme
            if b.objectName() != "play" and not b.icon().isNull() and not b.property("fx_busy"):
                self._bounce(b)

    def _bounce(self, b):
        """Küçülüp geri gelme tek animasyon: menü 'bırakma' olayını yutsa da yarım kalmaz."""
        size = b.iconSize()
        b.setProperty("fx_busy", True)
        low, high = b.minimumSize(), b.maximumSize()
        b.setFixedSize(b.size())   # ikon küçülürken komşu düğmeler kaymasın
        a = QVariantAnimation(b)
        a.setStartValue(size)
        a.setKeyValueAt(0.3, QSize(int(size.width() * 0.78), int(size.height() * 0.78)))
        a.setKeyValueAt(0.7, QSize(size.width() + 2, size.height() + 2))
        a.setEndValue(size)
        a.setDuration(duration(self._cfg, 320))
        a.valueChanged.connect(b.setIconSize)
        a.finished.connect(lambda: (b.setIconSize(size), b.setMinimumSize(low), b.setMaximumSize(high),
                                    b.setProperty("fx_busy", False), a.deleteLater()))
        a.start()
