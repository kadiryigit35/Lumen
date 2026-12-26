"""Kardan adam çizimi (yalnız QPainter; durum tutmaz)."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient

OUTLINE = QColor(128, 154, 196)
RED, RED_DARK = QColor(226, 76, 84), QColor(176, 46, 62)
INK = QColor(42, 46, 66)


def _ball(p, x, y, rx, ry):
    shade = QRadialGradient(QPointF(x - rx * 0.35, y - ry * 0.4), rx * 1.7)
    shade.setColorAt(0.0, QColor(255, 255, 255))
    shade.setColorAt(0.55, QColor(240, 246, 255))
    shade.setColorAt(1.0, QColor(178, 201, 236))
    p.setPen(QPen(OUTLINE, 1.4))
    p.setBrush(shade)
    p.drawEllipse(QPointF(x, y), rx, ry)


def _dot(p, x, y, rx, ry, color):
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(x, y), rx, ry)


def _arm(p, start, hand):
    p.setPen(QPen(QColor(124, 86, 62), 3.2, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(start, hand)
    _dot(p, hand.x(), hand.y(), 6, 6.5, RED)                 # eldiven
    _dot(p, hand.x() + 4.5, hand.y() + 1, 2.8, 2.8, RED)     # baş parmak


def _back(u):
    """Hedefi hafif aşıp yerine oturan yumuşatma (0-1)."""
    u -= 1
    return 1 + 2.7 * u ** 3 + 1.7 * u ** 2


def _spring(a, amount, speed=15.0, damp=5.0):
    """Darbeden sonra sönümlenen yaylanma; a: darbeden beri geçen süre."""
    return amount * math.exp(-damp * a) * math.sin(speed * a) if a > 0 else 0.0


def draw_snowman(p, x, base, age, grow, text="", limit=10000):
    """x, base: ayak noktası; age: belirdiğinden beri sn; grow: 0-1 (gelirken artar, giderken azalır)."""
    if grow <= 0:
        return
    rise = _back(min(1.0, grow))              # giderken ters oynar: önce minik hoplar, sonra dalar
    land = age - 0.45
    squash = _spring(land, 0.17) - 0.16 * math.sin(math.pi * min(1.0, grow))   # + basık, - uzun
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    _dot(p, x, base, 30 * max(0.0, rise), 5 * max(0.0, rise), QColor(20, 30, 60, 60))

    # karın içinden fırlarken saçılan taneler
    if age < 0.8:
        u = age / 0.8
        for i in range(12):
            angle = math.pi * (1.05 + 0.9 * i / 11)
            r = 22 + 46 * (1 - (1 - u) ** 3) + (i % 3) * 7
            _dot(p, x + math.cos(angle) * r, base - 6 + math.sin(angle) * r * 0.8 + 30 * u * u,
                 3.2 * (1 - u), 3.2 * (1 - u), QColor(235, 245, 255, int(255 * (1 - u))))

    p.save()
    p.setClipRect(QRectF(x - 80, base - 190, 160, 196))     # yerin altı görünmez
    p.translate(x, base + (1 - rise) * 112)
    p.scale(1 + squash, 1 - squash)
    sway = math.sin(age * 3.1) * 2.5
    p.rotate(sway)

    breathe = math.sin(age * 4.2) * 0.8
    _arm(p, QPointF(-20, -30), QPointF(-37, -20 + _spring(land, -9, 13, 3.5) + breathe))
    _ball(p, 0, -23, 27, 24)
    for by in (-25, -14):
        _dot(p, 0, by, 2.8, 2.8, INK)
    # el sallama: omuzdan yay çizerek; başta kalkar
    lift = _back(min(1.0, max(0.0, age - 0.25) / 0.35))
    angle = math.radians(25 - 80 * lift + 24 * math.sin(age * 11) * min(1.0, lift))
    _arm(p, QPointF(20, -32), QPointF(20 + 31 * math.cos(angle), -32 + 31 * math.sin(angle)))

    # baş gövdeyi gecikmeli izler ve hafif yana yatar
    p.translate(0, -40 + _spring(land - 0.07, 5) + breathe)
    p.rotate(-sway * 1.6 + 6 * math.sin(min(1.0, max(0.0, age - 0.3) / 0.4) * math.pi / 2))
    p.translate(0, 40)
    _ball(p, 0, -58, 23, 21)

    happy = 0.65 < age < 1.6                              # selam verirken gözler ^ ^
    for ex in (-8.5, 8.5):
        if happy:
            p.setPen(QPen(INK, 2.4, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(ex - 4.5, -65, 9, 8), 20 * 16, 140 * 16)
        else:
            blink = 0.15 if age % 2.9 > 2.76 else 1.0
            _dot(p, ex, -62, 3.4, 4.2 * blink, INK)
            if blink == 1.0:
                _dot(p, ex + 1.1, -63.6, 1.3, 1.3, QColor(255, 255, 255))
        _dot(p, ex * 1.6, -54.5, 4.2, 2.6, QColor(255, 130, 140, 140 if happy else 100))
    nose = QPainterPath(QPointF(-2.5, -58.5))
    nose.quadTo(QPointF(9, -57.5), QPointF(11, -54.5))
    nose.quadTo(QPointF(4, -53), QPointF(-2.5, -53.5))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(246, 146, 46))
    p.drawPath(nose)
    p.setPen(QPen(INK, 1.8, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(-7, -55, 14, 9), 200 * 16, 140 * 16)

    # atkı ve sarkan ucu
    p.setPen(QPen(RED_DARK, 1))
    p.setBrush(RED)
    swing = math.sin(age * 5) * 2.5 + _spring(land - 0.05, 8, 12, 3.5)
    tail = QPainterPath(QPointF(-14, -40))
    tail.quadTo(QPointF(-21, -29), QPointF(-19 + swing, -19))
    tail.lineTo(-9 + swing, -21)
    tail.quadTo(QPointF(-10, -31), QPointF(-6, -39))
    p.drawPath(tail)
    band = QPainterPath(QPointF(-19, -45))
    band.quadTo(QPointF(0, -35), QPointF(19, -45))
    band.lineTo(18, -37)
    band.quadTo(QPointF(0, -28), QPointF(-18, -37))
    band.closeSubpath()
    p.drawPath(band)

    # bere: inişte havalanıp geri oturur
    p.save()
    p.translate(0, -abs(_spring(land - 0.1, 13, 11, 4.0)))
    p.rotate(_spring(land - 0.1, 9, 9, 3.0))
    hat = QPainterPath(QPointF(-18, -71))
    hat.cubicTo(QPointF(-18, -94), QPointF(18, -94), QPointF(18, -71))
    hat.closeSubpath()
    p.drawPath(hat)
    p.setBrush(QColor(246, 249, 255))
    p.setPen(QPen(OUTLINE, 1))
    p.drawRoundedRect(QRectF(-20, -75, 40, 8), 4, 4)
    _ball(p, 0, -91, 6.5, 6.5)
    p.restore()
    p.restore()
    p.restore()

    if text and grow > 0.9 and age > 0.5:
        p.save()
        width = p.fontMetrics().horizontalAdvance(text) + 26
        left = max(6.0, min(x - width - 20, limit - width - 6))
        bubble = QRectF(left, base - 114 + math.sin(age * 3) * 1.5, width, 30)
        anchor = QPointF(x - 25, base - 72)
        pop = _back(min(1.0, (age - 0.5) / 0.3))            # balon ucundan büyüyerek açılır
        p.translate(anchor)
        p.scale(pop, pop)
        p.translate(-anchor)
        shape = QPainterPath()
        shape.addRoundedRect(bubble, 14, 14)
        tip = QPainterPath(QPointF(bubble.right() - 24, bubble.bottom() - 1))
        tip.lineTo(anchor)
        tip.lineTo(bubble.right() - 11, bubble.bottom() - 2)
        p.setPen(QPen(OUTLINE, 1.2))
        p.setBrush(QColor(255, 255, 255, 245))
        p.drawPath(shape.united(tip))
        p.setPen(INK)
        p.drawText(bubble, Qt.AlignCenter, text)
        p.restore()
