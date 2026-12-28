"""Cam kenarında kırağı. Doku küçük parçalar halinde bir kez üretilir."""
import math
import random

from PySide6.QtCore import QLineF, QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient


def _frond(p, rng, x, y, angle, length, bend, spread):
    """Kavisli ana damardan çıkan yassı kristaller ve onların kılcal dalları."""
    angle = math.radians(angle)
    bend = math.radians(bend)
    steps = max(8, int(length / 1.55))
    step = length / steps
    phase = rng.random() * math.tau
    spine, ribs, fine, glints = [], [], [], []
    for i in range(steps):
        t = i / steps
        a = angle + bend * t + 0.032 * math.sin(7 * t + phase)
        dx, dy = step * math.cos(a), step * math.sin(a)
        spine.append(QLineF(x, y, x + dx, y + dy))
        x, y = x + dx, y + dy
        breadth = spread * (1 - t) ** 0.72 * (0.48 + 0.82 * math.sin(t * math.pi))
        for side in (-1, 1):
            # Düzensiz büyüme ve yer yer kopan uçlar, tarak gibi tekdüze çizgileri önler.
            if rng.random() < 0.12:
                continue
            scale = 0.78 + 0.19 * math.sin(18 * t + side * phase) + 0.13 * math.sin(37 * t + phase)
            reach = breadth * scale * rng.uniform(0.6, 1.28)
            direction = a + side * (0.98 - 0.42 * t + rng.uniform(-0.08, 0.08))
            vx, vy = math.cos(direction) * reach, math.sin(direction) * reach
            ribs.append(QLineF(x, y, x + vx, y + vy))
            if rng.random() < 0.19:
                glints.append(QLineF(x + vx * 0.76, y + vy * 0.76, x + vx, y + vy))
            for j in range(int(reach / 2.3)):
                u = (j + rng.random()) * 2.3 / reach
                b = direction + (0.93 if j % 2 else -0.93)
                size = (1 - u) * rng.uniform(0.12, 0.41) * reach
                px, py = x + vx * u, y + vy * u
                fine.append(QLineF(px, py, px + size * math.cos(b), py + size * math.sin(b)))
    for lines, width, color in (
        (ribs, 2.8, (123, 183, 224, 15)),
        (fine, 0.56, (187, 224, 246, 76)),
        (ribs, 0.68, (219, 241, 255, 112)),
        (spine, 2.4, (184, 221, 252, 44)),
        (spine, 0.86, (233, 250, 255, 152)),
        (glints, 0.8, (246, 253, 255, 187)),
    ):
        if lines:
            p.setPen(QPen(QColor(*color), width, Qt.SolidLine, Qt.FlatCap))
            p.drawLines(lines)


def _mist(p, rng):
    """Üst üste binen küçük buğu alanları ve aralarındaki donmuş damlacıklar."""
    p.setPen(Qt.NoPen)
    grains = []
    for _ in range(53):
        x, y = rng.random() ** 2 * 254, rng.random() ** 2 * 176
        if rng.random() < 0.5:
            x *= 0.17
        else:
            y *= 0.16
        radius = rng.uniform(12, 60)
        center = QPointF(x, y)
        g = QRadialGradient(center, radius)
        g.setColorAt(0, QColor(155, 211, 248, rng.randint(9, 38)))
        g.setColorAt(1, QColor(150, 201, 239, 0))
        p.setBrush(g)
        p.drawEllipse(center, radius, radius)
        for _ in range(27):
            grains.append(QPointF(x + rng.gauss(0, radius * 0.35), y + rng.gauss(0, radius * 0.35)))
    p.setPen(QPen(QColor(228, 245, 255, 100), 0.85))
    p.drawPoints(grains)


class FrostPatch:
    """Kenar ölçüleri sabittir. Büyüme maskesi sadece ilerlediğinde değişir."""
    WIDTH, HEIGHT = 324, 234

    def __init__(self, seed, ratio):
        self.rng = random.Random(seed)
        ratio = min(1.5, ratio)
        self.source = QPixmap(round(self.WIDTH * ratio), round(self.HEIGHT * ratio))
        self.source.setDevicePixelRatio(ratio)
        self.source.fill(Qt.transparent)
        self.frame = None
        self.stage = -1
        self.shoots = self._shoots(self.rng)

    @staticmethod
    def _shoots(rng):
        # Önce kenarlardaki ince kristaller, ardından içeri uzanan uzun dallar.
        for _ in range(12):
            yield (rng.uniform(0, 214), -3, rng.uniform(27, 88), rng.uniform(21, 60),
                   rng.uniform(-34, 27), rng.uniform(6, 17))
            yield (-2, rng.uniform(0, 158), rng.uniform(-24, 48), rng.uniform(25, 56),
                   rng.uniform(-30, 26), rng.uniform(8, 15))
        for x, y, angle, length, bend, spread in (
            (0, 20, 46, 192, 33, 36), (21, -4, 66, 167, -49, 39),
            (-4, 47, 15, 158, 34, 29), (42, 0, 12, 236, 18, 39),
            (73, -6, 56, 152, -28, 29), (0, 121, 39, 112, -40, 22),
            (16, 12, 10, 159, 52, 32), (173, 0, 50, 112, -31, 24),
        ):
            yield x, y, angle + rng.uniform(-6, 6), length * rng.uniform(0.83, 1.03), bend, spread

    def _build(self):
        p = QPainter(self.source)
        p.setRenderHint(QPainter.Antialiasing)
        if self.frame is None:
            _mist(p, self.rng)
        else:
            shoot = next(self.shoots, None)
            if shoot:
                _frond(p, self.rng, *shoot)
            else:
                self.shoots = None
        p.end()

    def image(self, growth):
        # İlk çizimde bütün dalları üretip arayüzü bekletme.
        stage = int(growth * 512)
        if self.shoots is not None:
            self._build()
        elif self.stage == stage:
            return self.frame
        self.stage = stage
        if stage >= 512:
            self.frame = self.source
            return self.frame
        self.frame = self.source.copy()
        # Kenar boyunca daha hızlı ilerleyen iki cephe ve içeri uzanan bir dil.
        mask = QPixmap(self.source.size())
        mask.fill(Qt.transparent)
        p = QPainter(mask)
        p.scale(mask.width(), mask.height())
        radius = 0.10 + growth * 1.22
        fade = min(1.0, growth * 12)
        for angle, width, depth in ((5, 1.0, 0.26), (77, 0.85, 0.32), (39, 0.78, 0.24)):
            p.save()
            p.rotate(angle)
            p.scale(width, depth + growth * 0.5)
            g = QRadialGradient(QPointF(0, 0), radius)
            g.setColorAt(0, QColor(0, 0, 0, int(255 * fade)))
            g.setColorAt(0.62, QColor(0, 0, 0, int(250 * fade)))
            g.setColorAt(1, Qt.transparent)
            p.fillRect(-2, -2, 4, 4, g)
            p.restore()
        p.end()
        mask.setDevicePixelRatio(self.source.devicePixelRatioF())
        p = QPainter(self.frame)
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.drawPixmap(0, 0, mask)
        p.end()
        return self.frame
