"""Klip al / kırp aracı: kırpma + hız (ağır / hızlı çekim) + kalite seçimi TEK bir FFmpeg komutunda birleşir.

- Kaynak: yerel dosya, doğrudan video bağlantısı ya da çözülmüş (yt-dlp) çevrim içi akış (video + ayrı ses).
- Arayüz: ana pencerenin altında açılan çekmece (ClipPanel). Video tam boyutta görünür; aralık, videonun başından
  sonuna giden zaman çubuğundan ya da süre kutularından seçilir.
- Giriş aramaları (-ss / -t) kaynakta yapılır; hız efekti filter_complex içinde trim → setpts/atempo → concat ile
  uygulanır. Ara dosya yoktur; işlem ayrı bir iş parçacığında çalışır, arayüz donmaz.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve, QPointF, QRectF, QSize, QThread, QTimer, QUrl, QVariantAnimation, Qt, Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QProgressBar, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from . import effects, resolver
from .i18n_widgets import QCheckBox, QComboBox, QFileDialog, QLabel, QProgressBar, QPushButton, QToolButton
from .icons import icon
from .playlists import safe_name
from .subtrans.probe import NOWIN

MIN_CLIP = 0.1                      # en kısa klip (sn)
EPS = 1e-6
OUT_EXTS = {".mp4", ".mkv", ".mov", ".m4v"}
SAVE_FILTER = "Video (*.mp4 *.mkv *.mov);;Tüm dosyalar (*)"

# (etiket, anahtar, ipucu)
QUALITIES = [
    ("Orijinal kopya (çok hızlı)", "copy",
     "Yeniden kodlamaz; kesim en yakın anahtar kareye oturur. Hız değişince kullanılamaz."),
    ("Kayıpsız", "lossless", "CRF 0 — çok büyük dosya."),
    ("Yüksek kalite", "high", "CRF 18"),
    ("Dengeli", "balanced", "CRF 23"),
    ("Küçük dosya", "small", "CRF 28"),
]
_CRF = {"high": (18, "medium"), "balanced": (23, "medium"), "small": (28, "fast")}
_ABR = {"lossless": "320k", "high": "256k", "balanced": "160k", "small": "128k"}

# (etiket, çarpan) — tek bir açılır menü: Normal / Ağır çekim / Hızlı çekim
SPEED_CHOICES = [
    ("Normal (1×)", 1.0),
    ("Ağır çekim — 0,75×", 0.75),
    ("Ağır çekim — 0,5×", 0.5),
    ("Ağır çekim — 0,25×", 0.25),
    ("Hızlı çekim — 1,5×", 1.5),
    ("Hızlı çekim — 2×", 2.0),
    ("Hızlı çekim — 3×", 3.0),
    ("Hızlı çekim — 4×", 4.0),
]

_PROGRESS_LINE = re.compile(r"^([A-Za-z_0-9]+)=(.*)$")


# ------------------------------------------------------------------ saf yardımcılar
def parse_time(text: str) -> float:
    """'83.5', '1:23.5', '01:02:03' → saniye. Geçersizse ValueError."""
    t = (text or "").strip().replace(",", ".")
    if not t:
        raise ValueError("boş")
    parts = t.split(":")
    if len(parts) > 3:
        raise ValueError("çok fazla bölüm")
    secs = 0.0
    for p in parts:
        secs = secs * 60 + float(p)
    if not math.isfinite(secs) or secs < 0:
        raise ValueError("geçersiz")
    return secs


def fmt_clock(t: float) -> str:
    t = max(0.0, float(t))
    h, rest = divmod(t, 3600)
    m, s = divmod(rest, 60)
    return f"{int(h)}:{int(m):02d}:{s:06.3f}" if h else f"{int(m):02d}:{s:06.3f}"


def build_segments(start: float, end: float, speed: float, fx):
    """[(a, b, hız)] — fx=(a, b) verilirse hız yalnızca o aralığa uygulanır, dışı 1× kalır."""
    if fx is None:
        return [(start, end, speed)]
    fa, fb = fx
    segs = []
    if fa - start > 0.001:
        segs.append((start, fa, 1.0))
    segs.append((fa, fb, speed))
    if end - fb > 0.001:
        segs.append((fb, end, 1.0))
    return segs


def out_duration(segs) -> float:
    return sum((b - a) / s for a, b, s in segs)


def _atempo(speed: float) -> str:
    """atempo yalnızca 0.5–2.0 arasını (eski FFmpeg'lerde) kabul eder: zincirle."""
    if abs(speed - 1.0) < EPS:
        return "anull"
    parts = []
    while speed > 2.0:
        parts.append("atempo=2.0")
        speed /= 2.0
    while speed < 0.5:
        parts.append("atempo=0.5")
        speed /= 0.5
    parts.append(f"atempo={speed:.6f}")
    return ",".join(parts)


def _hdr_args(headers):
    hs = [str(h).strip() for h in (headers or []) if ":" in str(h)]
    return ["-headers", "".join(h + "\r\n" for h in hs)] if hs else []


@dataclass
class ClipSpec:
    inputs: list                      # [video(+ses) kaynağı] ya da [video, ses]
    headers: list
    start: float
    end: float
    speed: float
    fx: tuple | None
    quality: str
    mute: bool
    output: str
    audio_only: bool = False           # müzik kırpma: yalnız kes, hız / kalite yok


def probe_has_audio(spec: ClipSpec) -> bool:
    if len(spec.inputs) > 1:
        return True                   # ayrı ses akışı var
    src = spec.inputs[0]
    cmd = ["ffprobe", "-v", "error"]
    if resolver.is_url(src):
        cmd += _hdr_args(spec.headers)
    cmd += ["-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", src]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60, creationflags=NOWIN)
    except (OSError, subprocess.TimeoutExpired):
        return True                   # belirsiz: FFmpeg gerçek hatayı bildirsin
    return bool(r.stdout.strip())


def _encoder_args(quality: str, ext: str):
    if quality == "lossless":
        v = ["-c:v", "libx264", "-preset", "medium", "-crf", "0"]
    else:
        crf, preset = _CRF[quality]
        v = ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p"]
    if quality == "lossless" and ext == ".mkv":
        a = ["-c:a", "flac"]
    else:
        a = ["-c:a", "aac", "-b:a", _ABR[quality]]
    return v, a


def build_command(spec: ClipSpec, has_audio: bool) -> list:
    """Kırpma + hız + kalite için tek FFmpeg komutu."""
    length = spec.end - spec.start
    ext = Path(spec.output).suffix.lower()
    if spec.audio_only:
        # kapak resmi dışarıda (-vn), etiketler korunur. FLAC kopyada süre bilgisi bozuk kalıyor: kayıpsız yeniden kodla
        codec = "flac" if ext == ".flac" else "copy"
        return [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostdin", "-y", "-v", "error", "-nostats",
                "-progress", "pipe:1", "-ss", f"{spec.start:.3f}", "-t", f"{length:.3f}", "-i", spec.inputs[0],
                "-map", "0:a:0", "-vn", "-c:a", codec, spec.output]
    use_audio = has_audio and not spec.mute
    audio_ref = "1:a:0" if len(spec.inputs) > 1 else "0:a:0"

    cmd = [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostdin", "-y", "-v", "error", "-nostats",
           "-progress", "pipe:1"]
    for src in spec.inputs:
        if resolver.is_url(src):
            cmd += _hdr_args(spec.headers) + ["-reconnect", "1", "-reconnect_streamed", "1",
                                              "-reconnect_delay_max", "5"]
        cmd += ["-ss", f"{spec.start:.3f}", "-t", f"{length:.3f}", "-i", src]   # giriş araması: hızlı

    if spec.quality == "copy":
        cmd += ["-map", "0:v:0"]
        if use_audio:
            cmd += ["-map", audio_ref]
        cmd += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
    else:
        segs = build_segments(spec.start, spec.end, spec.speed, spec.fx)
        n = len(segs)
        g = []
        if n > 1:
            g.append("[0:v:0]split=%d%s" % (n, "".join(f"[sv{i}]" for i in range(n))))
            if use_audio:
                g.append(f"[{audio_ref}]asplit={n}" + "".join(f"[sa{i}]" for i in range(n)))
        labels = []
        for i, (a, b, s) in enumerate(segs):
            ra, rb = a - spec.start, b - spec.start      # giriş araması zamanı sıfırladı: göreli kes
            vin = f"[sv{i}]" if n > 1 else "[0:v:0]"
            g.append(f"{vin}trim=start={ra:.6f}:end={rb:.6f},setpts=(PTS-STARTPTS)/{s:.6f}[v{i}]")
            labels.append(f"[v{i}]")
            if use_audio:
                ain = f"[sa{i}]" if n > 1 else f"[{audio_ref}]"
                g.append(f"{ain}atrim=start={ra:.6f}:end={rb:.6f},asetpts=PTS-STARTPTS,{_atempo(s)}[a{i}]")
                labels.append(f"[a{i}]")
        g.append("".join(labels) + f"concat=n={n}:v=1:a={1 if use_audio else 0}[vc]" + ("[a]" if use_audio else ""))
        # yuv420p + libx264 çift boyut ister (kayıpsızda özgün piksel biçimi korunur)
        g.append("[vc]" + ("null" if spec.quality == "lossless" else "scale=trunc(iw/2)*2:trunc(ih/2)*2") + "[v]")
        v_args, a_args = _encoder_args(spec.quality, ext)
        cmd += ["-filter_complex", ";".join(g), "-map", "[v]"]
        if use_audio:
            cmd += ["-map", "[a]"]
        cmd += v_args + (a_args if use_audio else [])
    if ext in (".mp4", ".m4v", ".mov"):
        cmd += ["-movflags", "+faststart"]
    cmd.append(spec.output)
    return cmd


# ------------------------------------------------------------------ arka plan işçisi
class ClipWorker(QThread):
    progress = Signal(int)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, spec: ClipSpec, parent=None):
        super().__init__(parent)
        self.spec = spec
        self._proc = None
        self._cancel = False

    def cancel(self):
        self._cancel = True
        p = self._proc
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except OSError:
                pass

    def _cleanup(self):
        try:
            if os.path.exists(self.spec.output):
                os.remove(self.spec.output)
        except OSError:
            pass

    def run(self):
        spec = self.spec
        if spec.quality == "copy":
            total = spec.end - spec.start
        else:
            total = out_duration(build_segments(spec.start, spec.end, spec.speed, spec.fx))
        total = max(total, 0.001)
        tail = []
        try:
            has_audio = probe_has_audio(spec)
            cmd = build_command(spec, has_audio)
            self._proc = subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
            for line in self._proc.stdout:
                line = line.strip()
                m = _PROGRESS_LINE.match(line)
                if m:
                    key, val = m.groups()
                    if key in ("out_time_us", "out_time_ms") and val.lstrip("-").isdigit():
                        pct = int(max(0, int(val)) / 1e6 / total * 100)   # her iki anahtar da mikrosaniyedir
                        self.progress.emit(min(99, pct))
                elif line:
                    tail.append(line)
                    del tail[:-8]
            code = self._proc.wait()
        except OSError as e:
            self.failed.emit(f"FFmpeg başlatılamadı: {e}")
            return
        if self._cancel:
            self._cleanup()
            self.failed.emit("Klip iptal edildi.")
            return
        if code != 0 or not os.path.exists(spec.output) or os.path.getsize(spec.output) == 0:
            self._cleanup()
            self.failed.emit("Klip oluşturulamadı: " + (" | ".join(tail[-3:])[:300] or f"FFmpeg çıkış kodu {code}"))
            return
        self.progress.emit(100)
        self.finished_ok.emit(spec.output)


# ------------------------------------------------------------------ arayüz
def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


class RangeTimeline(QWidget):
    """Videonun başından sonuna giden zaman çubuğu: başlangıç / bitiş tutamaçları + oynatma konumu işareti.
    Boş alana tıklamak / sürüklemek oynatıcıyı o ana götürür. Renkler ana pencerenin temasından okunur."""

    rangeChanged = Signal(float, float)    # tutamaç sürüklenirken (başlangıç, bitiş)
    handleMoved = Signal(str, float)       # 'start' | 'end' | 'seek' — sürükleme sırasında
    handleReleased = Signal(str, float)    # fare bırakılınca

    PAD = 12
    GRAB = 10

    def __init__(self, owner):
        super().__init__()
        self._owner = owner
        self._dur = 0.0
        self._a = 0.0
        self._b = 0.0
        self._play = None
        self._drag = None
        self._grab = 0.0
        self._seek_t = 0.0
        self.setFixedHeight(48)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)

    # -- durum
    def set_duration(self, d):
        self._dur = max(0.0, float(d))
        self.update()

    def set_range(self, a, b):
        if abs(a - self._a) > 1e-6 or abs(b - self._b) > 1e-6:
            self._a, self._b = a, b
            self.update()

    def set_playhead(self, t):
        if t is not None:
            t = max(0.0, min(self._dur, float(t)))
        old = self._play
        if (t is None) != (old is None) or (t is not None and abs(t - old) > 0.02):
            self._play = t
            self.update()

    # -- geometri
    def _span(self):
        return max(1.0, self.width() - 2.0 * self.PAD)

    def _x(self, t):
        return self.PAD + (t / self._dur if self._dur > 0 else 0.0) * self._span()

    def _t(self, x):
        return max(0.0, min(self._dur, (x - self.PAD) / self._span() * self._dur))

    def _hit(self, x):
        if self._dur <= 0:
            return None
        xa, xb = self._x(self._a), self._x(self._b)
        da, db = abs(x - xa), abs(x - xb)
        if min(da, db) > self.GRAB:
            return None
        if abs(da - db) < 1e-6:                 # üst üste: yöne göre seç
            return "start" if x < xa else "end"
        return "start" if da < db else "end"

    # -- çizim
    def paintEvent(self, _):
        o = self._owner
        accent, text = QColor(o._accent), QColor(o._text_color)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cy = self.height() / 2.0
        left, right = self._x(0.0), self._x(self._dur)
        track = QColor(text)
        track.setAlpha(48)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(left, cy - 3, max(0.0, right - left), 6), 3, 3)
        if self._dur <= 0:
            p.end()
            return
        xa, xb = self._x(self._a), self._x(self._b)
        band = QColor(accent)
        band.setAlpha(40)
        p.setBrush(band)
        p.drawRoundedRect(QRectF(xa, cy - 16, max(0.0, xb - xa), 32), 6, 6)
        p.setBrush(accent)
        p.drawRoundedRect(QRectF(xa, cy - 3, max(0.0, xb - xa), 6), 3, 3)
        if self._play is not None:
            x = self._x(self._play)
            p.setPen(QPen(text, 2))
            p.drawLine(QPointF(x, cy - 19), QPointF(x, cy + 19))
        grip = QColor(o._on_accent)
        for t in (self._a, self._b):
            x = self._x(t)
            p.setPen(Qt.NoPen)
            p.setBrush(accent)
            p.drawRoundedRect(QRectF(x - 6, cy - 17, 12, 34), 6, 6)
            p.setPen(QPen(grip, 1.5))
            p.drawLine(QPointF(x - 1.5, cy - 6), QPointF(x - 1.5, cy + 6))
            p.drawLine(QPointF(x + 1.5, cy - 6), QPointF(x + 1.5, cy + 6))
        p.end()

    # -- fare
    def _move_to(self, x):
        t = self._t(x - self._grab)
        if self._drag == "start":
            t = max(0.0, min(t, self._b - MIN_CLIP))
            self._a = t
            self.rangeChanged.emit(self._a, self._b)
        elif self._drag == "end":
            t = min(self._dur, max(t, self._a + MIN_CLIP))
            self._b = t
            self.rangeChanged.emit(self._a, self._b)
        else:
            self._seek_t = t
        self.update()
        self.handleMoved.emit(self._drag, t)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or self._dur <= 0:
            return
        x = e.position().x()
        kind = self._hit(x)
        if kind:
            self._drag = kind
            self._grab = x - self._x(self._a if kind == "start" else self._b)
        else:
            self._drag, self._grab = "seek", 0.0
            self._move_to(x)

    def mouseMoveEvent(self, e):
        x = e.position().x()
        if self._drag:
            self._move_to(x)
        else:
            self.setCursor(Qt.SizeHorCursor if self._hit(x) else Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._drag:
            kind, self._drag = self._drag, None
            t = self._a if kind == "start" else self._b if kind == "end" else self._seek_t
            self.handleReleased.emit(kind, t)


class ClipPanel(QFrame):
    """Ana pencerenin altında açılan klip çekmecesi: video tam boyutta görünür, aralık buradan seçilir."""

    def __init__(self, owner):
        super().__init__()
        self.setObjectName("clipPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.NoFocus)
        self._owner = owner
        self.inputs, self._headers = [], []
        self.src = None
        self.wanted = False                 # kullanıcı açtı (tam ekranda geçici gizlenir)
        self.audio_only = False
        self._worker = None
        self._out = ""
        self._duration = 0.0
        self._a = self._b = 0.0
        self._open_h = 0
        self._closing = False
        self._scrub_t = None
        self._msg, self._msg_err = "", False
        self._edit_btns = []
        self._previewing = False            # seçili aralık oynatıcıda A-B döngüsü olarak önizleniyor
        self._prev_speed = 1.0              # önizleme başlarken oynatıcının hızı (bitince geri yüklenir)

        self._inner = QWidget(self)
        root = QVBoxLayout(self._inner)
        root.setContentsMargins(24, 14, 24, 16)
        root.setSpacing(12)

        # --- başlık + durum + kapat
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(QLabel("Klip al", objectName="title"))
        self.note = QLabel("", objectName="muted")
        self.note.setMinimumHeight(20)
        self.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        head.addWidget(self.note, 1)
        self.btn_x = QToolButton()
        self.btn_x.setIcon(icon("close", owner._text_color))
        self.btn_x.setIconSize(QSize(14, 14))
        self.btn_x.setToolTip("Kapat (K)")
        self.btn_x.setCursor(Qt.PointingHandCursor)
        self.btn_x.clicked.connect(self.close_panel)
        owner._icon_btns.append((self.btn_x, "close"))
        head.addWidget(self.btn_x)
        root.addLayout(head)

        # --- zaman çubuğu (ana ilerleme çubuğunun yerini alır: şu anki konum · çubuk · toplam süre)
        self.timeline = RangeTimeline(owner)
        self.lbl_now = QLabel("00:00.000", objectName="muted")
        self.lbl_total = QLabel("00:00.000", objectName="muted")
        self.lbl_now.setFixedWidth(84)
        self.lbl_total.setFixedWidth(84)
        self.lbl_now.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        trow = QHBoxLayout()
        trow.setSpacing(8)
        trow.addWidget(self.lbl_now)
        trow.addWidget(self.timeline, 1)
        trow.addWidget(self.lbl_total)
        root.addLayout(trow)

        # --- başlangıç / bitiş
        row = QHBoxLayout()
        row.setSpacing(8)
        self.t_start, box = self._time_box("Başlangıç", "start")
        row.addLayout(box)
        row.addStretch(1)
        self.t_end, box = self._time_box("Bitiş", "end")
        row.addLayout(box)
        root.addLayout(row)

        # --- hız / kalite / ses / kaydet
        opt = QHBoxLayout()
        opt.setSpacing(10)
        self.lbl_speed = QLabel("Hız", objectName="muted")
        opt.addWidget(self.lbl_speed)
        self.speed = QComboBox()
        for label, s in SPEED_CHOICES:
            self.speed.addItem(label, s)
        self.speed.setCurrentIndex(0)
        self.speed.setMinimumWidth(170)
        self.speed.setToolTip("Klibin hızı: normal, ağır çekim ya da hızlı çekim")
        opt.addWidget(self.speed)
        opt.addSpacing(6)
        self.lbl_quality = QLabel("Kalite", objectName="muted")
        opt.addWidget(self.lbl_quality)
        self.quality = QComboBox()
        for i, (label, key, tip) in enumerate(QUALITIES):
            self.quality.addItem(label, key)
            self.quality.setItemData(i, tip, Qt.ToolTipRole)
        self.quality.setCurrentIndex(2)
        self.quality.setMinimumWidth(190)
        opt.addWidget(self.quality)
        self.mute = QCheckBox("Sesi kaldır")
        opt.addWidget(self.mute)
        opt.addStretch(1)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedSize(140, 6)
        self.bar.hide()
        opt.addWidget(self.bar, 0, Qt.AlignVCenter)
        self.btn_show = QPushButton("Klasörde göster")
        self.btn_show.hide()
        opt.addWidget(self.btn_show)
        self.btn_preview = QPushButton("Önizle")
        self.btn_preview.setToolTip("Seçili aralığı, seçili hızda oynatıcıda döngü halinde oynat (kaydetmeden kontrol et)")
        opt.addWidget(self.btn_preview)
        self.btn_download = QPushButton("Videoyu indir")
        self.btn_download.setToolTip("Videonun tamamını yeniden kodlamadan doğrudan dosyaya indir "
                                     "(Stremio / yt-dlp / doğrudan bağlantılar)")
        self.btn_download.hide()                  # yalnızca online videolarda görünür
        opt.addWidget(self.btn_download)
        self._edit_btns.append(self.btn_download)
        self.btn_go = QPushButton("Klibi kaydet…")
        self.btn_go.setObjectName("primary")
        opt.addWidget(self.btn_go)
        root.addLayout(opt)

        # Klavye odağını yalnızca süre kutuları alsın (Boşluk / ok kısayolları bozulmasın)
        for cls in (QAbstractButton, QComboBox):
            for w in self._inner.findChildren(cls):
                w.setFocusPolicy(Qt.NoFocus)

        self.timeline.rangeChanged.connect(self._on_timeline_range)
        self.timeline.handleMoved.connect(self._on_moved)
        self.timeline.handleReleased.connect(self._on_released)
        self.speed.currentIndexChanged.connect(self._refresh)
        self.quality.currentIndexChanged.connect(self._refresh)
        self.btn_go.clicked.connect(self._on_go)
        self.btn_preview.clicked.connect(self._toggle_preview)
        self.btn_download.clicked.connect(self._on_download)
        self.btn_show.clicked.connect(self._show_folder)

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(100)
        self._tick_timer.timeout.connect(self._tick)
        self._scrub = QTimer(self)
        self._scrub.setSingleShot(True)
        self._scrub.setInterval(70)
        self._scrub.timeout.connect(self._scrub_tick)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(lambda v: self.setFixedHeight(max(0, int(v))))
        self._anim.finished.connect(self._anim_done)

        self.setFixedHeight(0)
        self.hide()

    # ------------------------------------------------------------ yapı yardımcıları
    @property
    def busy(self):
        return self._worker is not None

    def _time_box(self, label, which):
        box = QHBoxLayout()
        box.setSpacing(6)
        lab = QLabel(label, objectName="muted")
        lab.setMinimumWidth(62)
        edit = QLineEdit()
        edit.setAlignment(Qt.AlignCenter)
        edit.setFixedWidth(112)
        edit.setToolTip("Örnek: 83.5  ya da  1:23.5  — Enter ile uygula")
        edit.editingFinished.connect(lambda w=which: self._edit_done(w))
        edit.returnPressed.connect(edit.clearFocus)
        box.addWidget(lab)
        box.addWidget(edit)
        for txt, sign in (("−", -1), ("+", 1)):
            b = QToolButton()
            b.setObjectName("nudge")
            b.setText(txt)
            b.setToolTip(f"{txt}0,1 sn  (Shift: {txt}1 sn)")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, w=which, s=sign: self._nudge(w, s))
            box.addWidget(b)
            self._edit_btns.append(b)
        box.addSpacing(4)
        now = QPushButton("Şimdiki konum")
        now.setObjectName("chip")
        now.setCursor(Qt.PointingHandCursor)
        now.setToolTip("Oynatıcının şu anki karesini " + ("başlangıç" if which == "start" else "bitiş")
                       + " noktası yap")
        now.clicked.connect(lambda _=False, w=which: self._set_now(w))
        box.addWidget(now)
        self._edit_btns.append(now)
        return edit, box

    def _natural_h(self):
        lay = self._inner.layout()
        lay.activate()
        return lay.sizeHint().height() + 1          # +1: üst kenarlık

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._inner.setGeometry(0, 1, self.width(), max(0, self._open_h - 1))

    def showEvent(self, e):
        self._tick_timer.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._tick_timer.stop()
        super().hideEvent(e)

    # ------------------------------------------------------------ çekmece (aç / kapat / gizle)
    def _slide(self, opening):
        self._anim.stop()
        was_hidden = self.isHidden()
        if opening and was_hidden:
            self.setFixedHeight(0)
            self.show()                              # önce göster: QSS uygulansın, doğal yükseklik doğru ölçülsün
        self._open_h = self._natural_h()
        self._closing = not opening
        cfg = self._owner.cfg
        if not effects.enabled(cfg, "fx_panel_anim"):
            self.setFixedHeight(self._open_h if opening else 0)
            self._anim_done()
            return
        self._anim.setDuration(effects.duration(cfg, 180))
        if opening:
            start, end = (0 if was_hidden else self.height()), self._open_h
        else:
            start, end = self.height(), 0
        self._anim.setStartValue(float(start))
        self._anim.setEndValue(float(end))
        self._anim.start()

    def _anim_done(self):
        if self._closing:
            self.hide()

    def open_for(self, inputs, headers):
        o = self._owner
        self.inputs, self._headers, self.src = list(inputs), list(headers), o.source
        self._duration = float(o.duration or 0.0)
        self._a, self._b = self._initial_range()
        self.timeline.set_duration(self._duration)
        self.lbl_total.setText(fmt_clock(self._duration))
        self.btn_download.setVisible(any(resolver.is_url(i) for i in self.inputs))
        self.audio_only = o.kind == "audio"
        for w in (self.lbl_speed, self.speed, self.lbl_quality, self.quality, self.mute):
            w.setVisible(not self.audio_only)
        self.speed.setCurrentIndex(0)
        self.quality.setCurrentIndex(0 if self.audio_only else 2)
        if self.audio_only:
            self.mute.setChecked(False)
        self.btn_show.hide()
        self.bar.hide()
        self.wanted = True
        self._set_main_bar(False)                    # tek ilerleme çubuğu: ana çubuk gizlenir, klip çubuğu kalır
        self._say("")
        self._sync()
        self._slide(True)

    def close_panel(self):
        self.wanted = False
        self._set_main_bar(True)
        self._stop_preview()
        self._scrub.stop()
        self._scrub_t = None
        for e in (self.t_start, self.t_end):
            e.clearFocus()
        if self._worker is not None:
            self._worker.cancel()
        if not self.isHidden():
            self._slide(False)

    def suspend(self):
        """Tam ekrana geçilirken çekmeceyi geçici gizle (açık kalma isteği korunur)."""
        self._stop_preview()
        self._set_main_bar(True)
        self._anim.stop()
        self._closing = False
        self.hide()

    def resume(self):
        if self.wanted:
            self._open_h = self._natural_h()
            self.setFixedHeight(self._open_h)
            self.show()
            self._set_main_bar(False)

    def on_source_changed(self):
        """Oynatıcıda başka video açıldı: işlem yoksa çekmeceyi kapat."""
        if not self.wanted:
            return
        if self._worker is None:
            self.close_panel()
        else:
            self._set_main_bar(True)                 # işlem sürüyor: panel kalır, yeni videonun çubuğu geri gelir

    def _set_main_bar(self, visible):
        """Ana oynatıcının ilerleme çubuğunu (konum · çubuk · süre) göster / gizle."""
        o = self._owner
        visible = visible and o.kind != "image"      # görselde zaman çubuğu hiç gösterilmez
        for w in (o.lbl_pos, o.seek, o.lbl_dur):
            w.setVisible(visible)

    # ------------------------------------------------------------ aralık mantığı
    def _initial_range(self):
        o, d = self._owner, self._duration
        a, c = o.backend.prop("ab-loop-a"), o.backend.prop("ab-loop-b")
        if _is_num(a) and _is_num(c) and c > a:      # A-B döngüsü varsa onu al
            a = max(0.0, min(float(a), d - MIN_CLIP))
            return a, max(a + MIN_CLIP, min(float(c), d))
        start = max(0.0, min(float(o.position or 0.0), d - MIN_CLIP))
        return start, min(d, start + 10.0)

    def _set_start(self, t):
        d, length = self._duration, self._b - self._a
        t = max(0.0, min(t, d - MIN_CLIP))
        if t > self._b - MIN_CLIP:                   # bitişin ötesine geçti: bitişi uzunluğu koruyarak kaydır
            self._b = min(d, t + max(length, MIN_CLIP))
        self._a = t

    def _set_end(self, t):
        d, length = self._duration, self._b - self._a
        t = min(d, max(t, MIN_CLIP))
        if t < self._a + MIN_CLIP:                   # başlangıcın gerisine geçti: başlangıcı kaydır
            self._a = max(0.0, t - max(length, MIN_CLIP))
        self._b = t

    def _apply(self, which, t, seek=True):
        (self._set_start if which == "start" else self._set_end)(t)
        self._say("")
        self._sync()
        if seek:
            self._owner._do_seek(self._a if which == "start" else self._b)

    def _sync(self):
        """Süre kutularını ve zaman çubuğunu iç duruma eşitle."""
        self.t_start.setText(fmt_clock(self._a))
        self.t_start.setModified(False)
        self.t_end.setText(fmt_clock(self._b))
        self.t_end.setModified(False)
        self.timeline.set_range(self._a, self._b)
        self._update_preview_loop()
        self._refresh()

    def _on_timeline_range(self, a, b):
        self._a, self._b = a, b
        self._say("")
        self._sync()

    def _edit_done(self, which):
        edit = self.t_start if which == "start" else self.t_end
        if not edit.isModified():
            return
        try:
            t = parse_time(edit.text())
        except ValueError:
            edit.setText(fmt_clock(self._a if which == "start" else self._b))
            edit.setModified(False)
            self._say("Süre geçersiz. Örnek: 83.5  ya da  1:23.5", True)
            return
        self._apply(which, t)

    def _nudge(self, which, sign):
        step = 1.0 if bool(QApplication.keyboardModifiers() & Qt.ShiftModifier) else 0.1
        cur = self._a if which == "start" else self._b
        self._apply(which, round(cur + sign * step, 3))

    def _now(self):
        """Oynatıcının şu anki kare konumu (sn); başka video açıksa None."""
        o = self._owner
        if o.source != self.src:
            return None
        if o._seek_target is not None and time.monotonic() < o._seek_until:
            return float(o._seek_target)
        t = o.backend.prop("time-pos")
        return float(t) if _is_num(t) else float(o.position or 0.0)

    def _set_now(self, which):
        o = self._owner
        t = self._now()
        if t is None:
            self._say("Oynatıcıda başka bir video açık; bu panel o video için değil.", True)
            return
        self._apply(which, t, seek=False)
        edge = self._a if which == "start" else self._b
        if o.state != "playing":
            o._do_seek(edge)         # duraklatılmış karede: ekranda tam o kare net görünsün
        o.backend.osd(f"{'Başlangıç' if which == 'start' else 'Bitiş'}: {fmt_clock(edge)}", 1500)

    # ------------------------------------------------------------ zaman çubuğu: önizleme / konum işareti
    def _on_moved(self, kind, t):
        if self._owner._is_online():
            return                                   # online: sürüklerken canlı arama yok, bırakınca aranır
        self._scrub_t = t
        if not self._scrub.isActive():
            self._scrub.start()

    def _scrub_tick(self):
        if self._scrub_t is not None:
            self._owner.backend.seek(self._scrub_t, fast=True)

    def _on_released(self, kind, t):
        self._scrub.stop()
        self._scrub_t = None
        self._owner._do_seek(t)

    def _tick(self):
        o = self._owner
        same = o.source == self.src
        self.timeline.set_playhead(o.position if same else None)
        if same:
            self.lbl_now.setText(fmt_clock(o.position))

    # ------------------------------------------------------------ durum satırı / hız-kalite
    def _speed(self):
        return float(self.speed.currentData())

    def _summary(self):
        length = self._b - self._a
        if self.quality.currentData() == "copy":
            total = length
        else:
            total = out_duration(build_segments(self._a, self._b, self._speed(), None))
        txt = f"Seçili {length:.2f} sn"
        if abs(total - length) > 0.005:
            txt += f"  →  çıktı {total:.2f} sn"
        return txt + f"  ·  toplam {fmt_clock(self._duration)}"

    def _say(self, text="", error=False):
        self._msg, self._msg_err = text, error
        self._paint_note()

    def _paint_note(self):
        if self._msg:
            text, err = self._msg, self._msg_err
        else:
            text, err = self._summary(), False
        self.note.setText(text)
        self.note.setToolTip(text)
        self.note.setStyleSheet("color:#ef4444;" if err else "")

    def _refresh(self, *_):
        on = abs(self._speed() - 1.0) > EPS
        # hız efekti yeniden kodlama gerektirir: "orijinal kopya" seçeneği kapanır
        self.quality.model().item(0).setEnabled(not on)
        if on and self.quality.currentData() == "copy":
            self.quality.setCurrentIndex(2)          # sinyal _refresh'i yeniden çağırır
            return
        if self._previewing:
            self._owner.backend.set_speed(self._speed())   # önizleme sürerken hız menüsü canlı uygulansın
        self._paint_note()

    # ------------------------------------------------------------ önizleme (A-B döngüsü)
    def _toggle_preview(self):
        if self._previewing:
            self._stop_preview()
            return
        o = self._owner
        if o.source != self.src:
            self._say("Oynatıcıda başka bir video açık; bu panel o video için değil.", True)
            return
        self._previewing = True
        self._prev_speed = o.speed
        o.backend.set_speed(self._speed())            # ağır / hızlı çekim de önizlemede görünsün
        self.btn_preview.setText("Önizlemeyi durdur")
        self._update_preview_loop()
        o._do_seek(self._a)
        o.backend.play()

    def _update_preview_loop(self):
        if self._previewing:
            b = self._owner.backend
            b.set_prop("ab-loop-a", float(self._a))
            b.set_prop("ab-loop-b", float(self._b))

    def _stop_preview(self):
        if not self._previewing:
            return
        self._previewing = False
        b = self._owner.backend
        b.set_prop("ab-loop-a", "no")
        b.set_prop("ab-loop-b", "no")
        b.set_speed(self._prev_speed)
        self.btn_preview.setText("Önizle")

    # ------------------------------------------------------------ spec / çıktı yolu
    def _collect(self, output) -> ClipSpec:
        start, end = self._a, self._b
        if self._duration > 0:
            end = min(end, self._duration)
        if end - start < MIN_CLIP:
            raise ValueError("Bitiş, başlangıçtan en az 0,1 sn sonra olmalı.")
        return ClipSpec(self.inputs, self._headers, start, end, self._speed(), None,
                        self.quality.currentData(), self.mute.isChecked(), output, self.audio_only)

    def _default_output(self, start, end, quality, full=False):
        local = [i for i in self.inputs if not resolver.is_url(i)]
        if local:
            src = Path(local[0])
            folder, stem, src_ext = src.parent, src.stem, src.suffix.lower()
        else:
            folder = Path.home() / "Videos"
            if not folder.is_dir():
                folder = Path.home()
            stem, src_ext = safe_name(self._owner.title_lbl.text()) or ("video" if full else "klip"), ""
        if self.audio_only:                           # kaynakla aynı biçim
            return folder / f"{stem[:60]}_klip_{int(start)}-{int(end)}{src_ext}", src_ext
        if full:                                      # tam indirme: yeniden kodlamadan, her akışı kabul eden mkv
            return folder / f"{stem[:80]}.mkv", ".mkv"
        if quality == "lossless":
            ext = ".mkv"
        elif quality == "copy" and src_ext in OUT_EXTS:
            ext = src_ext
        else:
            ext = ".mp4"
        return folder / f"{stem[:60]}_klip_{int(start)}-{int(end)}{ext}", ext

    def _on_go(self):
        if self._worker is not None:           # çalışırken düğme "İptal et" olur
            self._worker.cancel()
            self.btn_go.setEnabled(False)
            return
        self._say("")
        try:
            probe = self._collect("")
        except ValueError as e:
            self._say(str(e), True)
            return
        default, ext = self._default_output(probe.start, probe.end, probe.quality)
        self._save_and_run(default, ext, self._collect, "Klibi kaydet")

    def _on_download(self):
        """Online videonun tamamını yeniden kodlamadan (kopya) doğrudan dosyaya indirir."""
        if self._worker is not None:
            return
        self._say("")
        if self._duration <= 0:
            self._say("Video süresi henüz bilinmiyor; yüklenince tekrar dene.", True)
            return
        default, ext = self._default_output(0.0, self._duration, "copy", full=True)
        self._save_and_run(
            default, ext,
            lambda p: ClipSpec(self.inputs, self._headers, 0.0, self._duration, 1.0, None, "copy", False, p),
            "Videoyu indir")

    def _save_and_run(self, default, ext, make_spec, title):
        allowed = {ext} if self.audio_only else OUT_EXTS
        file_filter = f"Ses (*{ext})" if self.audio_only else SAVE_FILTER
        path, _ = QFileDialog.getSaveFileName(self, title, str(default), file_filter)
        if not path:
            return
        if Path(path).suffix.lower() not in allowed:
            path += ext
        path = os.path.abspath(path)
        if any(os.path.normcase(os.path.abspath(i)) == os.path.normcase(path)
               for i in self.inputs if not resolver.is_url(i)):
            self._say("Çıktı, kaynak dosyanın üzerine yazılamaz. Başka bir ad seç.", True)
            return
        try:
            spec = make_spec(path)
        except ValueError as e:
            self._say(str(e), True)
            return
        self._out = path
        w = self._worker = ClipWorker(spec, self)
        self._set_busy(True)
        w.progress.connect(self.bar.setValue)
        w.finished_ok.connect(self._on_done)
        w.failed.connect(self._on_failed)
        w.finished.connect(self._on_thread_finished)
        w.start()

    def _set_busy(self, busy):
        if busy:
            self._stop_preview()
        self.bar.setVisible(busy)
        if busy:
            self.bar.setValue(0)
            self.btn_show.hide()
            self._say("Klip hazırlanıyor… (tek FFmpeg işlemi)")
        self.btn_go.setText("İptal et" if busy else "Klibi kaydet…")
        self.btn_go.setEnabled(True)
        for w in (self.t_start, self.t_end, self.speed, self.quality, self.mute, self.timeline, self.btn_preview,
                  *self._edit_btns):
            w.setEnabled(not busy)
        if not busy:
            self._refresh()

    def _on_done(self, path):
        self._say(f"Kaydedildi: {path}")
        self.btn_show.show()
        self._owner.status(f"Klip kaydedildi: {os.path.basename(path)}", 6000)

    def _on_failed(self, msg):
        self.bar.hide()
        self._say(msg, True)

    def _on_thread_finished(self):
        w, self._worker = self._worker, None
        if w is not None:
            w.deleteLater()
        self._set_busy(False)

    def _show_folder(self):
        if self._out:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self._out)))

    # --- kapanış: çalışan işlem varsa iptal et
    def stop_worker(self):
        w = self._worker
        if w is not None:
            w.cancel()
            w.wait(5000)


# ------------------------------------------------------------------ MainWindow karışımı
class ClipMixin:
    def _clip_inputs(self):
        """(girişler, başlıklar) ya da None. Yerel dosya / doğrudan bağlantı / çözülmüş çevrim içi akış."""
        src = self.source
        if not resolver.is_url(src):
            return [os.path.abspath(src)], []
        r = self._last_resolved if self._resolved_active else None
        if r is not None and getattr(r, "url", None):
            return [r.url] + ([r.audio] if r.audio else []), list(r.headers or [])
        if resolver.looks_direct(src):
            return [src], list(self.backend.http_headers())
        return None

    def _open_clip_tool(self):
        panel = self.clip_panel
        if panel.wanted:                              # K / menü: açıksa kapat
            if panel.busy:
                self.status("Klip hazırlanıyor… Kapatırsan işlem iptal olur (paneldeki ✕).", 5000, "warn")
            else:
                panel.close_panel()
            return
        if not self.source:
            self.status("Önce bir video aç.", 4000)
            return
        if self.kind == "image" or (self.kind == "audio" and resolver.is_url(self.source)):
            self.status("Klip aracı bu dosyada kullanılamıyor.", 4000)
            return
        if self.duration <= 0:
            self.status("Canlı yayından / süresi bilinmeyen videodan klip alınamaz.", 5000, "warn")
            return
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            self.status("ffmpeg / ffprobe bulunamadı. İkisini Lumen'in yanındaki 'tools' klasörüne koy ya da PATH'e ekle.",
                        9000, "error")
            return
        spec = self._clip_inputs()
        if spec is None:
            self.status("Bu bağlantıdan doğrudan klip alınamıyor (video henüz çözülmemiş olabilir).", 7000, "warn")
            return
        if self.isFullScreen():
            self._exit_fullscreen()                   # çekmece pencere modunda çalışır
        panel.open_for(*spec)

    def _shutdown_clip(self):
        panel = getattr(self, "clip_panel", None)
        if panel is not None:
            try:
                panel.stop_worker()
            except RuntimeError:
                pass
