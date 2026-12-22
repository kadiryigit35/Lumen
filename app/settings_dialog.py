from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialogButtonBox, QFontComboBox,
    QFormLayout, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QTabWidget,
    QVBoxLayout, QWidget,
)

from . import profiles, subtitles
from .subtrans.langs import TARGETS
from .subtrans.model_manager import SIZE_TEXT
from .theme import ACCENTS, THEMES
from .ui_chrome import StyledDialog

QUALITIES = [("Profile göre", "profile"), ("360p", "360"), ("480p", "480"),
             ("720p", "720"), ("1080p", "1080"), ("En yüksek", "max")]
HIDE_DELAYS = [("2 sn", 2.0), ("3,5 sn", 3.5), ("5 sn", 5.0), ("8 sn", 8.0)]
SEEK_SECS = [("5 sn", 5), ("10 sn", 10), ("15 sn", 15), ("20 sn", 20), ("30 sn", 30)]
AUTO_TR_MODES = [
    ("Sadece sesten çevir", "always"),
    ("Önce altyazı, altyazı yoksa ses", "fallback"),
    ("Sadece altyazıdan çevir", "never"),
]
STT_MODELS = [("Otomatik (kurulu modeller arasından seç)", "auto"),
              ("Hafif — base (~145 MB, hızlı)", "base"),
              ("Daha doğru — small (~485 MB)", "small")]


def _page():
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(16, 16, 16, 16)
    lay.setSpacing(10)
    return w, lay


def _combo(items, current):
    c = QComboBox()
    for label, data in items:
        c.addItem(label, data)
    c.setCurrentIndex(max(0, c.findData(current)))
    return c


class SubtitlePreview(QWidget):
    """Altyazı stilinin canlı önizlemesi (mpv'ye benzer: kontur / arka plan kutusu / konum)."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(120)
        self.style_ = dict(size=55, color="#FFFFFF", border=3.0, bold=False, font="", box=False, pos=100)

    def set_style(self, **kw):
        self.style_.update(kw)
        self.update()

    def paintEvent(self, _e):
        st = self.style_
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), self.height())
        g.setColorAt(0, QColor("#4b5563")); g.setColorAt(1, QColor("#1f2937"))
        p.fillRect(self.rect(), g)

        f = QFont(st["font"] or self.font().family())
        f.setPixelSize(max(8, int(st["size"] * 0.38)))
        f.setBold(st["bold"])
        fm = QFontMetrics(f)
        lines = ["Örnek altyazı metni", "Türkçe: ğ ü ş ı ö ç İ"]
        total = fm.height() * len(lines)
        bottom = self.height() * st["pos"] / 100.0 - 8
        top = bottom - total
        for i, line in enumerate(lines):
            w = fm.horizontalAdvance(line)
            x = (self.width() - w) / 2
            y = top + fm.height() * (i + 1) - fm.descent()
            if st["box"]:
                p.fillRect(QRectF(x - 6, y - fm.ascent() - 1, w + 12, fm.height() + 2), QColor(0, 0, 0, 176))
            path = QPainterPath()
            path.addText(x, y, f, line)
            if st["border"] > 0 and not st["box"]:
                p.setPen(QPen(QColor("#000000"), st["border"] * 0.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(st["color"]))
            p.drawPath(path)


class SettingsDialog(StyledDialog):
    apply_requested = Signal()

    def __init__(self, parent, cfg, tab=None, model_service=None):
        super().__init__(parent, "Tercihler")
        self.setMinimumWidth(580)
        self.accent = cfg.get("accent")
        self.model_service = model_service

        tabs = QTabWidget()
        self.body.addWidget(tabs)

        # ---- Performans
        page, lay = _page()
        lay.addWidget(QLabel("Performans profili", objectName="title"))
        self.profile = _combo([(profiles.LABELS[k], k) for k in ("auto", "low", "mid", "high")], cfg.get("profile"))
        self.profile_desc = QLabel(wordWrap=True, objectName="muted")
        self.profile.currentIndexChanged.connect(self._update_profile_desc)
        lay.addWidget(self.profile)
        lay.addWidget(self.profile_desc)
        lay.addWidget(QLabel(profiles.auto_profile()[1], wordWrap=True, objectName="muted"))
        self.hwdec = QCheckBox("Donanım çözümlemeyi kullan (ekran kartı)")
        self.hwdec.setChecked(cfg.get("hwdec"))
        lay.addWidget(self.hwdec)
        lay.addWidget(QLabel("Video takılıyor, bozuluyor ya da çöküyorsa bunu kapatmayı dene.", objectName="muted"))
        self.fast_start = QCheckBox("Hızlı başlatma (internet videoları için kısa analiz)")
        self.fast_start.setChecked(cfg.get("fast_start"))
        lay.addWidget(self.fast_start)
        lay.addWidget(QLabel("Videolar daha çabuk açılır; nadir bir akışta ses/görüntü geç algılanırsa kapat.", objectName="muted"))
        lay.addSpacing(6)
        lay.addWidget(QLabel("Online video kalitesi (YouTube vb.)", objectName="title"))
        self.quality = _combo(QUALITIES, cfg.get("online_quality"))
        lay.addWidget(self.quality)
        lay.addStretch(1)
        tabs.addTab(page, "Performans")
        self._update_profile_desc()

        # ---- Görünüm
        page, lay = _page()
        lay.addWidget(QLabel("Temel renkler", objectName="title"))
        self.theme = _combo([(n, n) for n in THEMES], cfg.get("theme"))
        lay.addWidget(self.theme)
        lay.addSpacing(6)
        lay.addWidget(QLabel("Vurgu rengi", objectName="title"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self._swatches = []
        for name, hexc in ACCENTS.items():
            self._add_swatch(row, hexc, name, custom=False)
        presets = {h.lower() for h in ACCENTS.values()}
        self._custom_hex = self.accent if self.accent.lower() not in presets else "#888888"
        self._custom = self._add_swatch(row, self._custom_hex, "Özel renk…", custom=True)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(QLabel("Renkler Tamam'a basınca uygulanır.", objectName="muted"))
        lay.addStretch(1)
        tabs.addTab(page, "Görünüm")
        self._sync_swatches()

        # ---- Altyazı
        page, lay = _page()
        self.preview = SubtitlePreview()
        lay.addWidget(self.preview)
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(8)
        self.sub_size = _combo(subtitles.SIZES, cfg.get("sub_size"))
        self.sub_color = _combo(subtitles.COLORS, cfg.get("sub_color"))
        self.sub_border = _combo(subtitles.OUTLINES, cfg.get("sub_border"))
        self.sub_pos = _combo(subtitles.POSITIONS, cfg.get("sub_pos"))
        self.sub_font_default = QCheckBox("Varsayılan")
        self.sub_font_default.setChecked(not cfg.get("sub_font"))
        self.sub_font = QFontComboBox()
        if cfg.get("sub_font"):
            self.sub_font.setCurrentFont(QFont(cfg.get("sub_font")))
        self.sub_font.setEnabled(not self.sub_font_default.isChecked())
        font_row = QHBoxLayout()
        font_row.addWidget(self.sub_font, 1)
        font_row.addWidget(self.sub_font_default)
        self.sub_bold = QCheckBox("Kalın yazı")
        self.sub_bold.setChecked(cfg.get("sub_bold"))
        self.sub_box = QCheckBox("Arka plan kutusu (kontur yerine)")
        self.sub_box.setChecked(cfg.get("sub_box"))
        self.sub_codepage = _combo(subtitles.CODEPAGES, cfg.get("sub_codepage"))
        self.sub_lang = _combo(subtitles.LANGS, cfg.get("sub_lang"))
        self.sub_auto = QCheckBox("Videoyla aynı adlı altyazı dosyasını otomatik yükle")
        self.sub_auto.setChecked(cfg.get("sub_auto"))
        self.sub_avoid_hud = QCheckBox("Tam ekranda kontrol paneli açılınca altyazıyı panelin üstüne kaydır")
        self.sub_avoid_hud.setChecked(cfg.get("sub_avoid_hud"))
        form.addRow("Boyut", self.sub_size)
        form.addRow("Renk", self.sub_color)
        form.addRow("Kontur", self.sub_border)
        form.addRow("Konum", self.sub_pos)
        form.addRow("Yazı tipi", font_row)
        form.addRow("", self.sub_bold)
        form.addRow("", self.sub_box)
        form.addRow("Karakter kodlaması", self.sub_codepage)
        form.addRow("Dil önceliği", self.sub_lang)
        form.addRow("", self.sub_auto)
        form.addRow("", self.sub_avoid_hud)
        lay.addLayout(form)
        lay.addWidget(QLabel("Stilli (ASS/SSA) altyazılarda yazı stili dosyanın kendisinden gelir. "
                             "Türkçe karakterler bozuk görünüyorsa kodlamayı değiştir.",
                             wordWrap=True, objectName="muted"))
        tabs.addTab(page, "Altyazı")
        for w in (self.sub_size, self.sub_color, self.sub_border, self.sub_pos):
            w.currentIndexChanged.connect(self._update_preview)
        self.sub_font.currentFontChanged.connect(self._update_preview)
        for w in (self.sub_bold, self.sub_box, self.sub_font_default):
            w.toggled.connect(self._update_preview)
        self.sub_font_default.toggled.connect(lambda on: self.sub_font.setEnabled(not on))
        self._update_preview()

        # ---- Davranış
        page, lay = _page()
        lay.addWidget(QLabel("Kontrolleri otomatik gizle", objectName="title"))
        self.hide_delay = _combo(HIDE_DELAYS, cfg.get("hide_delay"))
        lay.addWidget(self.hide_delay)
        lay.addWidget(QLabel("Fare bu kadar süre hareketsiz kalınca üst ve alt çubuklar kaybolur; fare kımıldayınca geri gelir.",
                             wordWrap=True, objectName="muted"))
        self.hide_in_window = QCheckBox("Pencere modunda da gizle (kapalıysa yalnızca tam ekranda)")
        self.hide_in_window.setChecked(cfg.get("hide_in_window"))
        lay.addWidget(self.hide_in_window)
        lay.addSpacing(6)
        self.auto_next = QCheckBox("Video bitince listedeki sonrakine geç")
        self.auto_next.setChecked(cfg.get("auto_next"))
        self.scan_folder = QCheckBox("Dosya açınca aynı klasördeki videoları listeye ekle")
        self.scan_folder.setChecked(cfg.get("scan_folder"))
        self.resume_on = QCheckBox("Videoyu kaldığı yerden sürdür")
        self.resume_on.setChecked(cfg.get("resume_on"))
        lay.addWidget(self.auto_next)
        lay.addWidget(self.scan_folder)
        lay.addWidget(self.resume_on)
        self.notifications = QCheckBox("Ekranın üstünde bildirim göster")
        self.notifications.setChecked(cfg.get("notifications"))
        lay.addWidget(self.notifications)
        lay.addStretch(1)
        tabs.addTab(page, "Davranış")

        # ---- Hareketler (fare)
        page, lay = _page()
        lay.addWidget(QLabel("Fare ve tıklama hareketleri", objectName="title"))
        self.wheel_volume = QCheckBox("Fare tekerleği ile ses seviyesini değiştir")
        self.wheel_volume.setChecked(cfg.get("wheel_volume"))
        self.click_play = QCheckBox("Tek tıklama: oynat / duraklat")
        self.click_play.setChecked(cfg.get("click_play"))
        self.dbl_fullscreen = QCheckBox("Çift tıklama (orta bölge): tam ekrana geç / tam ekrandan çık")
        self.dbl_fullscreen.setChecked(cfg.get("dbl_fullscreen"))
        self.dbl_seek = QCheckBox("Çift tıklama (sol / sağ bölge): geri / ileri sar")
        self.dbl_seek.setChecked(cfg.get("dbl_seek"))
        self.dbl_seek_secs = _combo(SEEK_SECS, cfg.get("dbl_seek_secs"))
        secs_row = QHBoxLayout()
        secs_row.addWidget(QLabel("Sarma süresi"))
        secs_row.addWidget(self.dbl_seek_secs)
        secs_row.addStretch(1)
        for w in (self.wheel_volume, self.click_play, self.dbl_fullscreen, self.dbl_seek):
            lay.addWidget(w)
        lay.addLayout(secs_row)
        lay.addWidget(QLabel("Video alanı üçe bölünür: soldaki üçte bir geri, sağdaki üçte bir ileri sarar, ortası tam ekrandır. "
                             "Çift tıklama özelliklerinden biri açıkken tek tıklama çift tıklamayı ayırt etmek için kısa bir an bekler.",
                             wordWrap=True, objectName="muted"))
        lay.addStretch(1)
        tabs.addTab(page, "Hareketler")

        # ---- Çeviri (NLLB-200 modeli: yalnızca isteyince indirilir)
        page, lay = _page()
        lay.addWidget(QLabel("Çeviri modelleri", objectName="title"))
        self.managed_model = _combo([("NLLB-200 · çeviri", "nllb"),
                                     ("Whisper base · ses tanıma", "base"),
                                     ("Whisper small · ses tanıma", "small")], "nllb")
        lay.addWidget(self.managed_model)
        self.model_status = QLabel(wordWrap=True)
        lay.addWidget(self.model_status)
        self.model_bar = QProgressBar()
        self.model_bar.setRange(0, 100)
        self.model_bar.hide()
        lay.addWidget(self.model_bar)
        mrow = QHBoxLayout()
        self.btn_model_dl = QPushButton("İndir")
        self.btn_model_rm = QPushButton("Kaldır")
        for b in (self.btn_model_dl, self.btn_model_rm):
            b.setFocusPolicy(Qt.NoFocus)
            mrow.addWidget(b)
        mrow.addStretch(1)
        lay.addLayout(mrow)
        lay.addSpacing(10)
        lay.addWidget(QLabel("Oto Çeviri kaynağı", objectName="title"))
        self.auto_translate = _combo(AUTO_TR_MODES, cfg.get("auto_translate"))
        lay.addWidget(self.auto_translate)
        sform = QFormLayout()
        sform.setHorizontalSpacing(16)
        sform.setVerticalSpacing(8)
        self.auto_tr_lang = _combo([(n, c) for c, (n, _x) in TARGETS.items()], cfg.get("auto_tr_lang"))
        self.stt_model = _combo(STT_MODELS, cfg.get("stt_model"))
        self.stt_mode = _combo([("Tüm videoyu çevir", "full"), ("Oynarken canlı çevir", "live")],
                               cfg.get("stt_mode"))
        if not cfg.get("stt_mode"):
            self.stt_mode.setPlaceholderText("İlk kullanımda seçilir")
            self.stt_mode.setCurrentIndex(-1)
        sform.addRow("Hedef dil", self.auto_tr_lang)
        sform.addRow("Ses tanıma modeli", self.stt_model)
        sform.addRow("Ses çevirisi modu", self.stt_mode)
        self.stt_mode.setToolTip("Canlı çeviri arka planda güç tüketir. Takılma olursa tüm video moduna geçebilirsin.")
        lay.addLayout(sform)
        lay.addStretch(1)
        tabs.addTab(page, "Çeviri")
        self.managed_model.currentIndexChanged.connect(self._refresh_model_ui)
        self.btn_model_dl.clicked.connect(self._model_download_clicked)
        self.btn_model_rm.clicked.connect(self._model_remove_clicked)
        if self.model_service is not None:
            self.model_service.progress.connect(self._on_model_progress)
            self.model_service.state_changed.connect(self._refresh_model_ui)
            self.model_service.failed.connect(self._on_model_failed)
        self._refresh_model_ui()

        if tab:
            for i in range(tabs.count()):
                if tabs.tabText(i) == tab:
                    tabs.setCurrentIndex(i)

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.Apply)
        apply_button = box.button(QDialogButtonBox.Apply)
        apply_button.setText("Uygula")
        apply_button.clicked.connect(self.apply_requested.emit)
        box.button(QDialogButtonBox.Ok).setText("Tamam")
        box.button(QDialogButtonBox.Cancel).setText("İptal")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self.body.addWidget(box)

    # ---- çeviri modeli
    def _refresh_model_ui(self):
        ms = self.model_service
        if ms is None:
            self.model_status.setText("Çeviri servisi kullanılamıyor.")
            self.btn_model_dl.setEnabled(False)
            self.btn_model_rm.setEnabled(False)
            return
        active = ms.active_model
        if active and self.managed_model.currentData() != active:
            self.managed_model.setCurrentIndex(self.managed_model.findData(active))
            return
        model = self.managed_model.currentData()
        busy, installed = ms.busy, ms.installed(model)
        self.managed_model.setEnabled(not busy)
        self.btn_model_dl.setText("İptal" if busy else "İndir")
        self.btn_model_dl.setEnabled(busy or not installed)
        self.btn_model_rm.setEnabled(installed and not busy)
        self.model_bar.setVisible(busy)
        if busy:
            self.model_status.setText("Model indiriliyor…")
        elif installed:
            self.model_status.setText(f"Kurulu · {ms.size_text(model)}\n{ms.path(model)}")
        else:
            size = {"nllb": SIZE_TEXT, "base": "yaklaşık 145 MB", "small": "yaklaşık 485 MB"}[model]
            self.model_status.setText(f"Kurulu değil. İndirme boyutu {size}.")

    def _on_model_progress(self, pct, msg):
        self.model_bar.setValue(pct)
        self.model_status.setText(f"Model indiriliyor… {msg}")

    def _on_model_failed(self, msg):
        self.model_status.setText(f"Hata: {msg}")

    def _model_download_clicked(self):
        ms = self.model_service
        if ms is None:
            return
        if ms.busy:
            ms.cancel()
        else:
            self.model_bar.setValue(0)
            ms.download(self.managed_model.currentData())

    def _model_remove_clicked(self):
        ms = self.model_service
        if ms is None or ms.busy:
            return
        ans = QMessageBox.question(self, "Çeviri modelleri",
                                   f"{self.managed_model.currentText()} diskten silinsin mi?")
        if ans == QMessageBox.Yes:
            ms.remove(self.managed_model.currentData())

    def done(self, r):
        ms = self.model_service
        if ms is not None:      # pencere kapanınca sinyal bağlantılarını kes (indirme arka planda sürebilir)
            for sig, slot in ((ms.progress, self._on_model_progress), (ms.state_changed, self._refresh_model_ui),
                              (ms.failed, self._on_model_failed)):
                try:
                    sig.disconnect(slot)
                except (RuntimeError, TypeError):
                    pass
        super().done(r)

    # ---- yardımcılar
    def _update_profile_desc(self):
        self.profile_desc.setText(profiles.DESCRIPTIONS[self.profile.currentData()])

    def _font_family(self):
        return "" if self.sub_font_default.isChecked() else self.sub_font.currentFont().family()

    def _update_preview(self, *_):
        self.preview.set_style(
            size=self.sub_size.currentData(), color=self.sub_color.currentData(),
            border=self.sub_border.currentData(), bold=self.sub_bold.isChecked(),
            font=self._font_family(), box=self.sub_box.isChecked(), pos=self.sub_pos.currentData())

    def _add_swatch(self, row, hexc, tip, custom):
        b = QPushButton("＋" if custom else "")
        b.setCheckable(True)
        b.setFixedSize(28, 28)
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setProperty("hex", hexc)
        self._style_swatch(b, hexc)
        b.clicked.connect(lambda _=False, bb=b, c=custom: self._pick(bb, c))
        row.addWidget(b)
        self._swatches.append(b)
        return b

    @staticmethod
    def _style_swatch(b, hexc):
        b.setStyleSheet(
            f"QPushButton{{background:{hexc};border:2px solid transparent;border-radius:14px;"
            f"padding:0;color:white;font-size:14px;}}"
            f"QPushButton:checked{{border:2px solid palette(text);}}")

    def _pick(self, btn, custom):
        if custom:
            col = QColorDialog.getColor(QColor(self._custom_hex), self, "Vurgu rengi")
            if col.isValid():
                self._custom_hex = col.name()
                self._custom.setProperty("hex", self._custom_hex)
                self._style_swatch(self._custom, self._custom_hex)
                self.accent = self._custom_hex
        else:
            self.accent = btn.property("hex")
        self._sync_swatches()

    def _sync_swatches(self):
        presets = {h.lower() for h in ACCENTS.values()}
        for b in self._swatches:
            if b is self._custom:
                b.setChecked(self.accent.lower() not in presets)
            else:
                b.setChecked(b.property("hex").lower() == self.accent.lower())

    def values(self):
        return {
            "profile": self.profile.currentData(),
            "online_quality": self.quality.currentData(),
            "hwdec": self.hwdec.isChecked(),
            "fast_start": self.fast_start.isChecked(),
            "resume_on": self.resume_on.isChecked(),
            "theme": self.theme.currentData(),
            "accent": self.accent,
            "hide_delay": self.hide_delay.currentData(),
            "hide_in_window": self.hide_in_window.isChecked(),
            "wheel_volume": self.wheel_volume.isChecked(),
            "click_play": self.click_play.isChecked(),
            "dbl_fullscreen": self.dbl_fullscreen.isChecked(),
            "dbl_seek": self.dbl_seek.isChecked(),
            "dbl_seek_secs": self.dbl_seek_secs.currentData(),
            "sub_avoid_hud": self.sub_avoid_hud.isChecked(),
            "auto_next": self.auto_next.isChecked(),
            "notifications": self.notifications.isChecked(),
            "scan_folder": self.scan_folder.isChecked(),
            "sub_size": self.sub_size.currentData(),
            "sub_color": self.sub_color.currentData(),
            "sub_border": self.sub_border.currentData(),
            "sub_pos": self.sub_pos.currentData(),
            "sub_font": self._font_family(),
            "sub_bold": self.sub_bold.isChecked(),
            "sub_box": self.sub_box.isChecked(),
            "sub_codepage": self.sub_codepage.currentData(),
            "sub_lang": self.sub_lang.currentData(),
            "sub_auto": self.sub_auto.isChecked(),
            "auto_translate": self.auto_translate.currentData(),
            "auto_tr_lang": self.auto_tr_lang.currentData(),
            "stt_model": self.stt_model.currentData(),
            "stt_mode": self.stt_mode.currentData() or "",
        }
