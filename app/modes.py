"""Dosya türüne göre arayüz: her türde hangi kontrollerin gizleneceği tek yerde."""
import ctypes
import sys

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCursor

from . import media

TIMELINE = ("lbl_pos", "seek", "lbl_dur", "lbl_hover")
IMAGE_ONLY = ("img_label", "btn_rotate", "btn_fit", "btn_info")
HIDDEN = {
    media.VIDEO: IMAGE_ONLY,
    media.AUDIO: IMAGE_ONLY + ("btn_sub",),
    media.IMAGE: TIMELINE + ("btn_play", "btn_back", "btn_fwd", "btn_stop", "btn_shuffle", "btn_repeat",
                             "speed_combo", "btn_sub", "btn_more", "btn_mute", "vol", "btn_mini"),
}
SWITCHED = tuple(sorted(set().union(*HIDDEN.values())))
ZOOM_STEP = 0.25                  # mpv video-zoom log2 ölçeğinde: tekerleğin bir tıkı ≈ %19
ZOOM_MIN, ZOOM_MAX = -2.0, 4.0    # %25 – %1600
# görselde her zoom adımı büyük resmi yeniden ölçekler: takılmaması için profilin ağır ölçekleyicileri kapatılır
IMAGE_SCALING = {
    "scale": "bilinear", "cscale": "bilinear", "dscale": "bilinear", "correct-downscaling": "no",
    "linear-downscaling": "no", "sigmoid-upscaling": "no", "deband": "no", "interpolation": "no",
    "video-sync": "audio",
}


class ModeMixin:
    def _apply_mode(self, kind):
        previous, self.kind = self.kind, kind
        if (kind == media.IMAGE) != (previous == media.IMAGE):
            self._apply_profile()        # görsele girerken hafif ölçekleme, çıkarken profil ayarları geri gelir
        if kind == media.IMAGE and self.mini.isVisible():
            self.mini.restore()          # görsel mini pencerede gösterilemez: ana pencere geri gelmeli
        for name in SWITCHED:
            getattr(self, name).setVisible(name not in HIDDEN[kind])
        # görselde sol etiket ve sağdaki boşluk birlikte esner: önceki / sonraki düğmeleri ortaya gelir
        self._controls_row.setStretch(0, 1 if kind == media.IMAGE else 0)

        # görsel döndürmesi ve boyut seçimi dosyaya özel: sonraki dosyaya taşınmaz
        if media.IMAGE in (kind, previous):
            self._rot = 0
            self.backend.set_prop("video-rotate", 0)
            self._set_zoom(0.0)
        self._fit_other = False
        # görsel: küçükse kendi boyutunda (büyütüp bozma), büyükse pencereye sığdır
        self.backend.set_prop("video-unscaled", "downscale-big" if kind == media.IMAGE else "no")
        self._apply_repeat()

        if kind == media.IMAGE:
            row = self._find_row(self.source)
            name = self._display_name(self.source)
            text = f"{row + 1} / {self.playlist.count()}  ·  {name}" if row >= 0 else name
            self.img_label.setText(text)
            self.img_label.setToolTip(name)

    def _set_zoom(self, value):
        self._zoom = max(ZOOM_MIN, min(ZOOM_MAX, value))
        self.backend.set_prop("video-zoom", self._zoom)
        if self._zoom == 0.0:
            self._set_pan(0.0, 0.0)
        else:
            QTimer.singleShot(50, self._clamp_pan)   # mpv yeni boyutu hesaplasın

    def _set_pan(self, x, y):
        self._pan = (x, y)
        self.backend.set_prop("video-pan-x", x)
        self.backend.set_prop("video-pan-y", y)

    def _scaled_size(self):
        """Görselin ekrandaki (genişlik, yükseklik) ve görüntü alanının boyutu; hepsi fiziksel piksel."""
        d = self.backend.prop("osd-dimensions") or {}
        w, h = d.get("w", 0), d.get("h", 0)
        return w - d.get("ml", 0) - d.get("mr", 0), h - d.get("mt", 0) - d.get("mb", 0), w, h

    def _clamp_pan(self, x=None, y=None):
        """Görsel pencereden taşan kadar kaydırılabilir; taşmayan eksen ortada kalır."""
        sw, sh, w, h = self._scaled_size()
        x = self._pan[0] if x is None else x
        y = self._pan[1] if y is None else y
        mx = max(0.0, (sw - w) / (2 * sw)) if sw > 0 else 0.0
        my = max(0.0, (sh - h) / (2 * sh)) if sh > 0 else 0.0
        self._set_pan(max(-mx, min(mx, x)), max(-my, min(my, y)))

    def _start_pan(self):
        """Sol tuş basılı kaldıkça görseli imleçle birlikte sürükler. mpv penceresi fare hareketini Qt'ye
        iletmediği için imleç ve tuş durumu yoklanır (yalnız Windows)."""
        if not sys.platform.startswith("win"):
            return
        if getattr(self, "_pan_timer", None) is None:
            self._pan_timer = QTimer(self, interval=16)
            self._pan_timer.timeout.connect(self._drag_pan)
        self._pan_from = QCursor.pos(), self._pan
        self._pan_timer.start()

    def _drag_pan(self):
        if self.kind != media.IMAGE or not ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000:
            self._pan_timer.stop()
            return
        start, (px, py) = self._pan_from
        delta = QCursor.pos() - start
        sw, sh = self._scaled_size()[:2]
        if sw > 0 and sh > 0 and not delta.isNull():
            ratio = self.video.devicePixelRatioF()
            self._clamp_pan(px + delta.x() * ratio / sw, py + delta.y() * ratio / sh)

    def _zoom_step(self, direction):
        self._set_zoom(self._zoom + direction * ZOOM_STEP)
        self.backend.osd(f"Yakınlaştırma: %{round(2 ** self._zoom * 100)}")

    def _toggle_fit(self):
        """Varsayılan görünüm ile diğeri arasında geçer: küçük resim pencereye büyür, büyük resim gerçek boyuta."""
        size = self.backend.prop("video-params") or {}
        ratio = self.video.devicePixelRatioF()
        big = (size.get("w", 0) > self.video.width() * ratio
               or size.get("h", 0) > self.video.height() * ratio)
        self._fit_other = not self._fit_other
        self._set_zoom(0.0)
        mode = ("yes" if big else "no") if self._fit_other else "downscale-big"
        self.backend.set_prop("video-unscaled", mode)
        actual = mode == "yes" or (mode == "downscale-big" and not big)
        self.backend.osd("Gerçek boyut" if actual else "Pencereye sığdır")
