"""Basit vektörel ikonlar (QPainter ile çizilir, ek dosya gerekmez)."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def _poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


def icon(kind: str, color: str = "#e6e6ea") -> QIcon:  # color: tema metin rengi
    size = 256 if kind == "logo" else 48
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24, size / 24)
    c = QColor(color)
    fill = lambda: (p.setBrush(c), p.setPen(Qt.NoPen))
    stroke = lambda: (p.setBrush(Qt.NoBrush),
                      p.setPen(QPen(c, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)))

    thin = lambda: (p.setBrush(Qt.NoBrush),
                    p.setPen(QPen(c, 1.6, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin)))

    if kind == "logo":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(1, 1, 22, 22), 5, 5)
        p.setBrush(QColor("white"))
        p.drawPolygon(_poly((7, 5), (11, 5), (11, 15), (19, 15), (16, 19), (7, 19)))
    elif kind == "min":
        thin(); p.drawLine(QPointF(6, 12), QPointF(18, 12))
    elif kind == "max":
        thin(); p.drawRect(QRectF(6.5, 6.5, 11, 11))
    elif kind == "restore":
        thin(); p.drawRect(QRectF(5.5, 8.5, 10, 10))
        path = QPainterPath()
        path.moveTo(8.5, 8.5); path.lineTo(8.5, 5.5); path.lineTo(18.5, 5.5)
        path.lineTo(18.5, 15.5); path.lineTo(15.5, 15.5)
        p.drawPath(path)
    elif kind == "close":
        thin(); p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5)); p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))
    elif kind in ("repeat", "repeat_one"):
        stroke()
        a = QPainterPath(); a.moveTo(6, 13); a.lineTo(6, 10); a.quadTo(6, 7, 9, 7); a.lineTo(18, 7); p.drawPath(a)
        a = QPainterPath(); a.moveTo(15.5, 4.5); a.lineTo(18, 7); a.lineTo(15.5, 9.5); p.drawPath(a)
        a = QPainterPath(); a.moveTo(18, 11); a.lineTo(18, 14); a.quadTo(18, 17, 15, 17); a.lineTo(6, 17); p.drawPath(a)
        a = QPainterPath(); a.moveTo(8.5, 14.5); a.lineTo(6, 17); a.lineTo(8.5, 19.5); p.drawPath(a)
        if kind == "repeat_one":
            a = QPainterPath(); a.moveTo(10.8, 10.9); a.lineTo(12.5, 9.6); a.lineTo(12.5, 14.4); p.drawPath(a)
    elif kind == "shuffle":
        stroke()
        for pts in (((4, 7), (8, 7), (15, 17), (18, 17)), ((4, 17), (8, 17), (10.2, 14)),
                    ((12.2, 11), (15, 7), (18, 7)), ((16, 5), (18, 7), (16, 9)), ((16, 15), (18, 17), (16, 19))):
            a = QPainterPath(); a.moveTo(*pts[0])
            for q in pts[1:]:
                a.lineTo(*q)
            p.drawPath(a)
    elif kind == "more":
        fill()
        for x in (6, 12, 18):
            p.drawEllipse(QPointF(x, 12), 1.9, 1.9)
    elif kind == "cc_off":
        stroke(); p.drawRoundedRect(QRectF(3, 6, 18, 12), 2.5, 2.5)
        p.drawArc(QRectF(6.5, 9.5, 4, 5), 45 * 16, 270 * 16); p.drawArc(QRectF(13, 9.5, 4, 5), 45 * 16, 270 * 16)
        p.setPen(QPen(c, 2, Qt.SolidLine, Qt.RoundCap)); p.drawLine(QPointF(4, 20), QPointF(20, 4))
    elif kind == "cc":
        stroke(); p.drawRoundedRect(QRectF(3, 6, 18, 12), 2.5, 2.5)
        p.drawArc(QRectF(6.5, 9.5, 4, 5), 45 * 16, 270 * 16); p.drawArc(QRectF(13, 9.5, 4, 5), 45 * 16, 270 * 16)
    elif kind == "play":
        fill(); p.drawPolygon(_poly((8, 5), (19, 12), (8, 19)))
    elif kind == "pause":
        fill(); p.drawRoundedRect(QRectF(6, 5, 4, 14), 1, 1); p.drawRoundedRect(QRectF(14, 5, 4, 14), 1, 1)
    elif kind == "stop":
        fill(); p.drawRoundedRect(QRectF(6, 6, 12, 12), 2, 2)
    elif kind == "back":
        fill(); p.drawPolygon(_poly((12, 6), (4, 12), (12, 18))); p.drawPolygon(_poly((20, 6), (12, 12), (20, 18)))
    elif kind == "prev":
        fill(); p.drawRoundedRect(QRectF(5, 5, 2.5, 14), 1, 1); p.drawPolygon(_poly((19, 5), (9, 12), (19, 19)))
    elif kind == "next":
        fill(); p.drawRoundedRect(QRectF(16.5, 5, 2.5, 14), 1, 1); p.drawPolygon(_poly((5, 5), (15, 12), (5, 19)))
    elif kind == "fwd":
        fill(); p.drawPolygon(_poly((12, 6), (20, 12), (12, 18))); p.drawPolygon(_poly((4, 6), (12, 12), (4, 18)))
    elif kind in ("volume", "mute"):
        fill(); p.drawPolygon(_poly((3, 9), (7, 9), (12, 4.5), (12, 19.5), (7, 15), (3, 15)))
        stroke()
        if kind == "volume":
            p.drawArc(QRectF(9, 7, 8, 10), -50 * 16, 100 * 16)
            p.drawArc(QRectF(7, 3.5, 14, 17), -50 * 16, 100 * 16)
        else:
            p.drawLine(QPointF(16, 9), QPointF(22, 15)); p.drawLine(QPointF(22, 9), QPointF(16, 15))
    elif kind == "fullscreen":
        stroke()
        path = QPainterPath()
        for pts in (((4, 9), (4, 4), (9, 4)), ((15, 4), (20, 4), (20, 9)),
                    ((20, 15), (20, 20), (15, 20)), ((9, 20), (4, 20), (4, 15))):
            path.moveTo(*pts[0]); path.lineTo(*pts[1]); path.lineTo(*pts[2])
        p.drawPath(path)
    elif kind == "folder":
        stroke()
        path = QPainterPath()
        path.moveTo(3, 6.5); path.lineTo(9, 6.5); path.lineTo(11, 9); path.lineTo(21, 9)
        path.lineTo(21, 19); path.lineTo(3, 19); path.closeSubpath()
        p.drawPath(path)
    elif kind == "gear":
        stroke()
        p.translate(12, 12)
        p.drawEllipse(QPointF(0, 0), 6, 6)
        p.drawEllipse(QPointF(0, 0), 2.3, 2.3)
        for _ in range(8):
            p.rotate(45)
            p.drawLine(QPointF(0, -7.5), QPointF(0, -10))
    elif kind == "list":
        fill()
        p.drawRoundedRect(QRectF(4, 5, 16, 2), 1, 1)
        p.drawRoundedRect(QRectF(4, 11, 16, 2), 1, 1)
        p.drawRoundedRect(QRectF(4, 17, 10, 2), 1, 1)
    elif kind == "plus":
        stroke(); p.drawLine(QPointF(12, 5), QPointF(12, 19)); p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif kind == "save":   # yer imi: listeyi kaydet
        stroke()
        path = QPainterPath()
        path.moveTo(7, 4); path.lineTo(17, 4); path.lineTo(17, 20); path.lineTo(12, 16); path.lineTo(7, 20)
        path.closeSubpath()
        p.drawPath(path)
    elif kind == "trash":
        stroke()
        p.drawLine(QPointF(5, 7), QPointF(19, 7))
        path = QPainterPath()
        path.moveTo(9, 7); path.lineTo(9, 4.5); path.lineTo(15, 4.5); path.lineTo(15, 7)
        path.moveTo(7, 7); path.lineTo(8, 19.5); path.lineTo(16, 19.5); path.lineTo(17, 7)
        p.drawPath(path)
    elif kind == "mini":
        stroke(); p.drawRoundedRect(QRectF(3, 5, 18, 14), 2, 2)
        fill(); p.drawRoundedRect(QRectF(11.5, 11.5, 7.5, 5.5), 1, 1)
    elif kind == "pin":
        fill(); p.drawPolygon(_poly((8, 4), (16, 4), (15, 11), (18, 14), (6, 14), (9, 11)))
        stroke(); p.drawLine(QPointF(12, 14), QPointF(12, 21))
    elif kind == "rotate":
        stroke()
        p.drawArc(QRectF(5, 5, 14, 14), 90 * 16, -290 * 16)
        p.drawLine(QPointF(12, 5), QPointF(15, 2.5)); p.drawLine(QPointF(12, 5), QPointF(15, 7.5))
    elif kind == "fit":
        stroke()
        p.drawRoundedRect(QRectF(3, 5, 18, 14), 2, 2); p.drawRect(QRectF(8.5, 9.5, 7, 5))
    elif kind == "info":
        stroke(); p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(QPointF(12, 11), QPointF(12, 16)); p.drawPoint(QPointF(12, 8))
    p.end()
    return QIcon(pm)
