"""Mini oynatıcı: ana pencere gizliyken aynı oynatıcıyı yöneten küçük pencere (ikinci bir motor yok)."""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPainter
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QSlider, QVBoxLayout, QWidget

from .i18n_widgets import QLabel, QToolButton
from .icons import icon
from .menus import fmt_time

ALPHA = 0.90
WIDTH, HEIGHT = 360, 118      # müzik: kontrol paneli
VIDEO_W, VIDEO_H = 400, 225   # video: yalnız görüntü (16:9)


class VideoOverlay(QWidget):
    """İmleç videonun üstündeyken beliren düğmeler. mpv'nin yerel penceresinin üstüne ancak ayrı bir
    pencere çizilebilir (Toast gibi)."""

    def __init__(self, mini, seek_slider):
        super().__init__(mini, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._mini = mini
        self.drag = None
        o = mini._o

        v = QVBoxLayout(self)
        v.setContentsMargins(8, 6, 8, 8)
        top = QHBoxLayout()
        top.addStretch(1)
        self.btn_pin = mini._button("Sabitle (her zaman üstte)", mini.btn_pin.click)
        self.btn_back = mini._button("Ana pencereye dön", mini.restore)
        self.btn_min = mini._button("Küçült", mini.showMinimized)
        self.btn_x = mini._button("Kapat", mini.close)
        for b in (self.btn_pin, self.btn_back, self.btn_min, self.btn_x):
            top.addWidget(b)
        v.addLayout(top)
        v.addStretch(1)
        mid = QHBoxLayout()
        mid.addStretch(1)
        self.btn_prev = mini._button("Önceki dosya (PgUp)", o._prev)
        self.btn_play = mini._button("Oynat / Duraklat (Boşluk)", o._toggle_play)
        self.btn_next = mini._button("Sonraki dosya (PgDown)", o._next)
        for b, size in ((self.btn_prev, 26), (self.btn_play, 38), (self.btn_next, 26)):
            b.setIconSize(QSize(size, size))
            mid.addWidget(b)
            mid.addSpacing(10)
        mid.addStretch(1)
        v.addLayout(mid)
        v.addStretch(1)
        self.seek = seek_slider()
        self.seek.setFocusPolicy(Qt.NoFocus)
        self.seek.sliderReleased.connect(lambda: mini._seek_released(self.seek))
        v.addWidget(self.seek)

    def paintEvent(self, _e):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 110))   # düğmeler her görüntüde seçilsin

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag = e.globalPosition().toPoint() - self._mini.pos()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self._mini.move(e.globalPosition().toPoint() - self.drag)
            self.move(self._mini.pos())

    def mouseReleaseEvent(self, e):
        self.drag = None

    def mouseDoubleClickEvent(self, e):
        self.drag = None
        self._mini.restore()

    def wheelEvent(self, e):
        self._mini.wheelEvent(e)


class MiniPlayer(QWidget):
    def __init__(self, owner, seek_slider):
        # ana pencereye bağlı değil (o gizlenince kaybolmasın); görev çubuğunda görünür, arkaya atılabilir
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self._o = owner
        self._placed = False
        self._shown_icons = None
        self._has_video = False
        self.setWindowTitle("Lumen")
        self.setFixedSize(WIDTH, HEIGHT)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, owner.cfg.get("mini_pinned"))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self._outer = outer
        self._panel = panel = QFrame(objectName="controls")
        outer.addWidget(panel)
        v = QVBoxLayout(panel)
        v.setContentsMargins(10, 6, 10, 8)
        v.setSpacing(4)

        top = QHBoxLayout()
        self.title = QLabel("")
        self.title.setMinimumWidth(1)
        self.btn_pin = self._button("Sabitle (her zaman üstte)", self._toggle_pin)
        self.btn_pin.setCheckable(True)
        self.btn_pin.setChecked(owner.cfg.get("mini_pinned"))
        self.btn_back = self._button("Ana pencereye dön", self.restore)
        self.btn_min = self._button("Küçült", self.showMinimized)
        self.btn_x = self._button("Kapat", self.close)
        top.addWidget(self.title, 1)
        for b in (self.btn_pin, self.btn_back, self.btn_min, self.btn_x):
            top.addWidget(b)
        v.addLayout(top)

        mid = QHBoxLayout()
        self.lbl_pos = QLabel("00:00", objectName="muted")
        self.lbl_dur = QLabel("00:00", objectName="muted")
        self.seek = seek_slider()
        self.seek.sliderReleased.connect(lambda: self._seek_released(self.seek))
        mid.addWidget(self.lbl_pos)
        mid.addWidget(self.seek, 1)
        mid.addWidget(self.lbl_dur)
        v.addLayout(mid)

        low = QHBoxLayout()
        self.btn_prev = self._button("Önceki dosya (PgUp)", owner._prev)
        self.btn_play = self._button("Oynat / Duraklat (Boşluk)", owner._toggle_play)
        self.btn_next = self._button("Sonraki dosya (PgDown)", owner._next)
        self.btn_mute = self._button("Sessiz (M)", owner._toggle_mute)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, owner.vol.maximum())
        self.vol.setFixedWidth(100)
        self.vol.valueChanged.connect(owner.vol.setValue)
        for b in (self.btn_prev, self.btn_play, self.btn_next):
            low.addWidget(b)
        low.addStretch(1)
        low.addWidget(self.btn_mute)
        low.addWidget(self.vol)
        v.addLayout(low)
        for w in (self.seek, self.vol):
            w.setFocusPolicy(Qt.NoFocus)

        self._timer = QTimer(self, interval=250)    # yalnızca pencere açıkken çalışır
        self._timer.timeout.connect(self._sync)
        self.overlay = VideoOverlay(self, seek_slider)
        self._hover = QTimer(self, interval=120)    # mpv fare olaylarını yuttuğu için imleç yoklanır
        self._hover.timeout.connect(self._tick_hover)

    def _button(self, tip, slot):
        b = QToolButton()
        b.setIconSize(QSize(18, 18))
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(lambda _=False: slot())
        return b

    # --- açma / kapama
    def open(self):
        color = self._o._text_color
        for b, kind in ((self.btn_back, "restore"), (self.btn_min, "min"), (self.btn_x, "close"),
                        (self.btn_prev, "prev"), (self.btn_next, "next")):
            b.setIcon(icon(kind, color))
        self._paint_pin()
        for b, kind in ((self.overlay.btn_back, "restore"), (self.overlay.btn_min, "min"),
                        (self.overlay.btn_x, "close"), (self.overlay.btn_prev, "prev"),
                        (self.overlay.btn_next, "next")):
            b.setIcon(icon(kind, "#ffffff"))
        self._shown_icons = None
        self._apply_opacity()
        if not self._placed:
            area = self._o.screen().availableGeometry()
            self.move(area.right() - self.width() - 20, area.bottom() - self.height() - 20)
            self._placed = True
        self._show_video(self._o.kind == "video")
        self._o.hide()
        self.show()
        self.activateWindow()

    def _apply_opacity(self):
        # video hiç saydamlaştırılmaz; saydamlık ayarı yalnız müzik paneli için
        see_through = self._o.cfg.get("mini_alpha") and not self._has_video
        self.setWindowOpacity(ALPHA if see_through else 1.0)

    def _show_video(self, on):
        """Ana penceredeki görüntü alanını buraya taşır / geri verir (aynı widget: oynatma kesilmez)."""
        if on == self._has_video:
            return
        self._has_video = on
        video, splitter = self._o.video, self._o.splitter
        before = int(video.winId())
        bottom, right = self.y() + self.height(), self.x() + self.width()
        if on:
            self._sizes = splitter.sizes()
            self._panel.hide()
            self._outer.insertWidget(0, video, 1)
        else:
            self.overlay.hide()
            splitter.insertWidget(0, video)
            splitter.setStretchFactor(0, 1)
            splitter.setSizes(self._sizes)
            self._panel.show()
        video.show()
        self.setFixedSize(*((VIDEO_W, VIDEO_H) if on else (WIDTH, HEIGHT)))
        self._apply_opacity()
        self.move(max(0, right - self.width()), max(0, bottom - self.height()))   # sağ alt köşe yerinde kalsın
        if int(video.winId()) != before:
            self._o.backend.rebind_window()

    def _tick_hover(self):
        over = (self._has_video and not self.isMinimized()
                and (self.overlay.drag is not None or self.geometry().contains(QCursor.pos())))
        if not over:
            self.overlay.hide()
        elif not self.overlay.isVisible():
            self.overlay.setGeometry(self.geometry())
            self._sync()
            self.overlay.show()

    def restore(self):
        self.hide()
        self._show_video(False)
        self._o.show()
        self._o.raise_()
        self._o.activateWindow()

    def showEvent(self, e):
        self._sync()
        self._timer.start()
        self._hover.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._timer.stop()
        self._hover.stop()
        self.overlay.hide()
        super().hideEvent(e)

    def closeEvent(self, e):
        e.accept()
        self.hide()
        self._show_video(False)
        self._o.close()          # konum / ayarlar ana pencerenin kapanışında kaydedilir
        QApplication.quit()

    def _paint_pin(self):
        color = self._o._accent if self.btn_pin.isChecked() else self._o._muted_color
        self.btn_pin.setIcon(icon("pin", color))
        self.overlay.btn_pin.setIcon(icon("pin", self._o._accent if self.btn_pin.isChecked() else "#ffffff"))

    def _toggle_pin(self):
        on = self.btn_pin.isChecked()
        self._o.cfg.set("mini_pinned", on)
        self._paint_pin()
        pos = self.pos()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)   # bayrak değişince pencere gizlenir: yeniden göster
        self.move(pos)
        self.show()

    # --- durum
    def _sync(self):
        o = self._o
        self._show_video(o.kind == "video")     # sıradaki dosya ses / video olabilir
        text = o.title_lbl.text()
        self.title.setText(self.title.fontMetrics().elidedText(text, Qt.ElideRight, self.title.width()))
        self.title.setToolTip(text)
        if not self.seek.isSliderDown():
            frac = o.position / o.duration if o.duration > 0 else 0
            self.seek.setValue(int(max(0.0, min(1.0, frac)) * self.seek.maximum()))
            self.lbl_pos.setText(fmt_time(o.position))
        frac = max(0.0, min(1.0, o.position / o.duration)) if o.duration > 0 else 0.0
        if not self.overlay.seek.isSliderDown():
            self.overlay.seek.setValue(int(frac * self.overlay.seek.maximum()))
        self.overlay.seek.setEnabled(o.duration > 0)
        self.overlay.btn_play.setIcon(icon("pause" if o.state == "playing" else "play", "#ffffff"))
        self.seek.setEnabled(o.duration > 0)
        self.lbl_dur.setText(fmt_time(o.duration))
        state = (o.state == "playing", o.muted or o.volume == 0)
        if state != self._shown_icons:
            self._shown_icons = state
            self.btn_play.setIcon(icon("pause" if state[0] else "play", o._text_color))
            self.btn_mute.setIcon(icon("mute" if state[1] else "volume", o._text_color))
        self.vol.blockSignals(True)
        self.vol.setValue(o.volume)
        self.vol.blockSignals(False)

    def _seek_released(self, slider):
        if self._o.duration > 0:
            self._o._do_seek(slider.value() / slider.maximum() * self._o.duration, fast=False)

    # --- fare / klavye
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.windowHandle():
            self.windowHandle().startSystemMove()

    def wheelEvent(self, e):
        step = 5 if e.angleDelta().y() > 0 else -5
        self._o.vol.setValue(self._o.vol.value() + step)

    def keyPressEvent(self, e):
        actions = {Qt.Key_Space: self._o._toggle_play, Qt.Key_Escape: self.restore,
                   Qt.Key_Left: lambda: self._o._seek_step(-1), Qt.Key_Right: lambda: self._o._seek_step(1)}
        if e.key() in actions:
            actions[e.key()]()
