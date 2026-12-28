from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialogButtonBox, QFontComboBox,
    QFormLayout, QGridLayout, QHBoxLayout, QKeySequenceEdit, QLabel, QMessageBox, QProgressBar, QPushButton,
    QSlider, QTabWidget, QVBoxLayout, QWidget,
)

import json
import os
import time

from . import i18n, keys, paths, profiles, subtitles
from .effects import FX_KEYS, in_snow_season
from .i18n import tr
from .i18n_widgets import QCheckBox, QComboBox, QLabel, QMessageBox, QProgressBar, QPushButton, QTabWidget
from .modern import cardify, switch_class
from .subtrans.langs import TARGETS
from .subtrans.model_manager import SIZE_TEXT
from .theme import ACCENTS, REGIONS, THEMES, parse_overrides
from .ui_chrome import StyledDialog

QCheckBox = switch_class(QCheckBox)   # bu penceredeki tüm onay kutuları açma/kapama anahtarı

FX_LABELS = {
    "fx_splash": "Açılış animasyonu",
    "fx_ui_anim": "Genel arayüz animasyonları",
    "fx_glow": "Düğme ışıltısı (glow)",
    "fx_button_anim": "Düğme animasyonları (basma / dalga)",
    "fx_panel_anim": "Panel animasyonları (liste, pencereler, klip çekmecesi)",
    "fx_snow": "Kar animasyonları",
}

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
    lay.setContentsMargins(12, 12, 12, 12)
    lay.setSpacing(10)
    return w, lay


def _columns():
    """Yan yana iki sütunlu sekme: kaydırma gerekmeden sığsın."""
    page, outer = _page()
    row = QHBoxLayout()
    row.setSpacing(12)
    outer.addLayout(row)
    left, right = QVBoxLayout(), QVBoxLayout()
    for col in (left, right):
        col.setSpacing(8)
        row.addLayout(col, 1)
    return page, left, right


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
            line = tr(line)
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
        t0 = time.perf_counter()
        super().__init__(parent, "Tercihler")
        self.setMinimumWidth(900)
        self.cfg = cfg
        self.accent = cfg.get("accent")
        QCheckBox.accent = self.accent
        QCheckBox.animate = cfg.get("fx_ui_anim") and not cfg.get("fx_reduce_motion")
        self.model_service = model_service
        # Uygula: ayarlar kaydedildikten sonra anahtarları yeni renge ve gerçek duruma göre yeniden çiz
        self.apply_requested.connect(lambda: QTimer.singleShot(0, self._sync_switches))

        tabs = QTabWidget()
        tabs.setUsesScrollButtons(False)
        self.body.addWidget(tabs)

        # ---- Performans
        page, lay = _page()
        lay.addWidget(QLabel("Performans profili", objectName="title"))
        self.profile = _combo([(profiles.LABELS[k], k) for k in ("auto", "low", "mid", "high")], cfg.get("profile"))
        self.profile_desc = QLabel(wordWrap=True, objectName="muted")
        self.profile.currentIndexChanged.connect(self._update_profile_desc)
        lay.addWidget(self.profile)
        lay.addWidget(self.profile_desc)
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

        # ---- Görünüm (solda renkler, sağda efektler)
        page, lay, fx_column = _columns()
        lay.addWidget(QLabel("Dil", objectName="title"))
        self.language = _combo(i18n.LANGUAGES, i18n.language())
        for i, (native_name, _code) in enumerate(i18n.LANGUAGES):   # dil adları çevrilmez
            self.language.setItemData(i, None, i18n.ITEM_ROLE)
            self.language.setItemText(i, native_name)
        self.language.currentIndexChanged.connect(self._on_language)
        lay.addWidget(self.language)
        lay.addSpacing(6)
        lay.addWidget(QLabel("Renk modu", objectName="title"))
        self.color_mode = _combo([("Basit", "simple"), ("Gelişmiş", "advanced")], cfg.get("color_mode"))
        lay.addWidget(self.color_mode)
        lay.addWidget(QLabel("Temel renkler"))
        self.theme = _combo([(n, n) for n in THEMES], cfg.get("theme"))
        lay.addWidget(self.theme)
        lay.addSpacing(6)
        lay.addWidget(QLabel("Vurgu rengi"))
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
        self._adv = parse_overrides(cfg.get("colors_advanced"))
        self.adv_box = QWidget()
        grid = QGridLayout(self.adv_box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(4)
        self._region_btns = {}
        for i, (key, label) in enumerate(REGIONS):
            b = QPushButton()
            b.clicked.connect(lambda _=False, k=key: self._pick_region(k))
            self._region_btns[key] = b
            grid.addWidget(QLabel(label), i // 2, i % 2 * 2)
            grid.addWidget(b, i // 2, i % 2 * 2 + 1)
        reset_regions = QPushButton("Bölge renklerini sıfırla")
        reset_regions.clicked.connect(self._reset_regions)
        grid.addWidget(reset_regions, (len(REGIONS) + 1) // 2, 0, 1, 4)
        self._paint_regions()
        lay.addWidget(self.adv_box)
        self.adv_box.setVisible(cfg.get("color_mode") == "advanced")
        self.color_mode.currentIndexChanged.connect(
            lambda _: self.adv_box.setVisible(self.color_mode.currentData() == "advanced"))
        # ---- Efektler (Görünüm sekmesinin sağ sütunu)
        lay.addStretch(1)
        lay = fx_column
        lay.addWidget(QLabel("Efektler", objectName="title"))
        self.fx = {}
        self.fx_sliders = {}
        for key in FX_KEYS:
            box = QCheckBox(FX_LABELS[key])
            box.setChecked(cfg.get(key))
            if key == "fx_snow" and not in_snow_season():
                box.setEnabled(False)      # values() kilitli kutuyu yazmaz: kayıtlı tercih korunur
                box.hide()                 # mevsim dışı: ayar hiç görünmez
            self.fx[key] = box
            lay.addWidget(box)
            if key == "fx_glow":
                self._add_slider(lay, "fx_glow_strength", "Işıltı şiddeti", 0, 100)
        self._add_slider(lay, "fx_anim_speed", "Animasyon hızı", 50, 200)
        self.reduce_motion = QCheckBox("Hareketi azalt (tüm hareketli efektleri durdurur)")
        self.reduce_motion.setChecked(cfg.get("fx_reduce_motion"))
        lay.addWidget(self.reduce_motion)
        plain = QPushButton("Mevcut Sade Görünüme Sıfırla / Tüm Efektleri Kapat")
        plain.clicked.connect(self._plain_look)
        lay.addWidget(plain)
        lay.addSpacing(10)
        lay.addWidget(QLabel("Saydamlık (kasarsa kapat)", objectName="title"))
        self.controls_alpha = QCheckBox("Kontrol paneli yarı saydam")
        self.controls_alpha.setChecked(cfg.get("controls_alpha"))
        lay.addWidget(self.controls_alpha)
        self.sub_panel_alpha = QCheckBox("Altyazı gecikme paneli yarı saydam")
        self.sub_panel_alpha.setChecked(cfg.get("sub_panel_alpha"))
        lay.addWidget(self.sub_panel_alpha)
        self.mini_alpha = QCheckBox("Mini oynatıcı yarı saydam")
        self.mini_alpha.setChecked(cfg.get("mini_alpha"))
        lay.addWidget(self.mini_alpha)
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
        # yazı tipi listesi tüm sistem fontlarını tarar (yavaş): yalnızca Altyazı sekmesi açılınca kurulur
        self.sub_font = None
        font_row = QHBoxLayout()
        self._font_slot = QHBoxLayout()
        font_row.addLayout(self._font_slot, 1)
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
        subtitle_page = page
        tabs.currentChanged.connect(lambda i: tabs.widget(i) is subtitle_page and self._load_fonts())
        for w in (self.sub_size, self.sub_color, self.sub_border, self.sub_pos):
            w.currentIndexChanged.connect(self._update_preview)
        for w in (self.sub_bold, self.sub_box, self.sub_font_default):
            w.toggled.connect(self._update_preview)
        self.sub_font_default.toggled.connect(lambda on: self.sub_font and self.sub_font.setEnabled(not on))
        self._update_preview()

        # ---- Davranış (solda oynatma, sağda fare hareketleri)
        page, lay, mouse_column = _columns()
        lay.addWidget(QLabel("Kontrolleri otomatik gizle", objectName="title"))
        self.hide_delay = _combo(HIDE_DELAYS, cfg.get("hide_delay"))
        lay.addWidget(self.hide_delay)
        lay.addWidget(QLabel("Fare bu kadar süre hareketsiz kalınca üst ve alt çubuklar kaybolur; fare kımıldayınca geri gelir.",
                             wordWrap=True, objectName="muted"))
        self.hide_in_window = QCheckBox("Pencere modunda da gizle (kapalıysa yalnızca tam ekranda)")
        self.hide_in_window.setChecked(cfg.get("hide_in_window"))
        lay.addWidget(self.hide_in_window)
        lay.addSpacing(6)
        self.auto_next = QCheckBox("Oynatma bitince listedeki sonrakine geç")
        self.auto_next.setChecked(cfg.get("auto_next"))
        self.scan_folder = QCheckBox("Dosya açınca aynı klasördeki aynı türden dosyaları listeye ekle")
        self.scan_folder.setChecked(cfg.get("scan_folder"))
        self.resume_on = QCheckBox("Kaldığı yerden sürdür")
        self.resume_on.setChecked(cfg.get("resume_on"))
        lay.addWidget(self.auto_next)
        lay.addWidget(self.scan_folder)
        lay.addWidget(self.resume_on)
        self.notifications = QCheckBox("Ekranın üstünde bildirim göster")
        self.notifications.setChecked(cfg.get("notifications"))
        lay.addWidget(self.notifications)
        self.check_updates = QCheckBox("GitHub'da yeni sürümleri otomatik denetle")
        self.check_updates.setChecked(cfg.get("check_updates"))
        lay.addWidget(self.check_updates)
        lay.addStretch(1)

        # ---- Hareketler (fare)
        lay = mouse_column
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
        tabs.addTab(page, "Davranış")

        # ---- Kısayollar
        page, lay = _page()
        lay.addWidget(QLabel("Kutuya tıkla ve yeni tuşa bas. Başka eylemde kullanılan tuş oradan kaldırılır.",
                             wordWrap=True, objectName="muted"))
        self.key_warning = QLabel(wordWrap=True)
        self.key_warning.setStyleSheet("color:#e8a33d;")
        self.key_warning.hide()
        lay.addWidget(self.key_warning)
        form = QGridLayout()
        form.setHorizontalSpacing(10)
        self.key_edits = {}
        self._key_prev = {}   # uyarıda geri dönmek için kutudaki son geçerli tuş
        rows = (len(keys.ACTIONS) + 2) // 3   # üç sütun: kaydırma gerekmez
        for i, (default, label) in enumerate(keys.ACTIONS):
            edit = QKeySequenceEdit(QKeySequence(keys.key_for(cfg, default)))
            edit.setFixedWidth(100)
            edit.editingFinished.connect(lambda d=default: self._on_key(d))
            self.key_edits[default] = edit
            self._key_prev[default] = edit.keySequence()
            form.addWidget(QLabel(label), i % rows, i // rows * 2)
            form.addWidget(edit, i % rows, i // rows * 2 + 1)
        lay.addLayout(form)
        reset_keys = QPushButton("Varsayılan kısayollara dön")
        reset_keys.clicked.connect(self._reset_keys)
        lay.addWidget(reset_keys)
        tabs.addTab(page, "Kısayollar")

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
                if tabs.tabText(i) == tr(tab):
                    tabs.setCurrentIndex(i)
        if tabs.currentWidget() is subtitle_page:
            self._load_fonts()

        for i in range(tabs.count()):     # ayar gruplarını kartlara al (iki sütunlu sekmede her sütun ayrı)
            outer = tabs.widget(i).layout()
            row = outer.itemAt(0).layout()
            if isinstance(row, QHBoxLayout) and row.count() == 2:
                for j in range(2):
                    cardify(row.itemAt(j).layout())
            else:
                cardify(outer)

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.Apply)
        apply_button = box.button(QDialogButtonBox.Apply)
        apply_button.setText("Uygula")
        apply_button.clicked.connect(self.apply_requested.emit)
        box.button(QDialogButtonBox.Ok).setText("Tamam")
        box.button(QDialogButtonBox.Cancel).setText("İptal")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self.body.addWidget(box)
        self._timing = [(time.perf_counter() - t0) * 1000, t0]

    def _sync_switches(self):
        self.accent = self.cfg.get("accent")
        QCheckBox.accent = self.accent
        QCheckBox.animate = self.cfg.get("fx_ui_anim") and not self.cfg.get("fx_reduce_motion")
        for box in self.findChildren(QWidget):
            if isinstance(box, QCheckBox):
                box.sync()

    def showEvent(self, e):
        super().showEvent(e)
        if os.environ.get("LUMEN_PERF"):
            QTimer.singleShot(0, self._log_open)    # ilk çizimden sonra

    def _log_open(self):
        built, t0 = self._timing
        with open(paths.user_root() / "perf.log", "a", encoding="utf-8") as f:
            f.write(f"ayarlar: kurulum {built:.0f} ms, ekrana gelene kadar {(time.perf_counter() - t0) * 1000:.0f} ms\n")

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

    # ---- dil / efekt / bölge renkleri
    def _on_language(self, _index):
        code = self.language.currentData()
        self.cfg.set("language", code)
        i18n.set_language(code)      # anında uygulanır (İptal'den bağımsız)

    def _add_slider(self, lay, key, label, low, high):
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        s = QSlider(Qt.Horizontal)
        s.setRange(low, high)
        s.setValue(self.cfg.get(key))
        row.addWidget(s, 1)
        lay.addLayout(row)
        self.fx_sliders[key] = s

    def _plain_look(self):
        for box in self.fx.values():
            box.setChecked(False)
        self.cfg.set("fx_snow", False)      # kilitliyken de "tümünü kapat" geçerli olsun
        self.color_mode.setCurrentIndex(self.color_mode.findData("simple"))   # bölge renkleri saklanır
        self.apply_requested.emit()

    def _pick_region(self, key):
        col = QColorDialog.getColor(QColor(self._adv.get(key, self.accent)), self)
        if col.isValid():
            self._adv[key] = col.name()
            self._paint_regions()

    def _reset_regions(self):
        self._adv.clear()
        self._paint_regions()

    def _paint_regions(self):
        for key, b in self._region_btns.items():
            color = self._adv.get(key)
            b.setText(color or "Seç…")
            b.setStyleSheet(f"border:2px solid {color};" if color else "")

    # ---- yardımcılar
    def _update_profile_desc(self):
        self.profile_desc.setText(profiles.DESCRIPTIONS[self.profile.currentData()])

    def _load_fonts(self):
        if self.sub_font is not None:
            return
        self.sub_font = QFontComboBox()
        if self.cfg.get("sub_font"):
            self.sub_font.setCurrentFont(QFont(self.cfg.get("sub_font")))
        self.sub_font.setEnabled(not self.sub_font_default.isChecked())
        self.sub_font.currentFontChanged.connect(self._update_preview)
        self._font_slot.addWidget(self.sub_font)

    def _font_family(self):
        if self.sub_font_default.isChecked():
            return ""
        return self.sub_font.currentFont().family() if self.sub_font else self.cfg.get("sub_font")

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

    def _on_key(self, default):
        edit = self.key_edits[default]
        seq = edit.keySequence()
        if seq.isEmpty():
            return
        first = QKeySequence(seq[0])   # tek tuş birleşimi: ardışık diziler alınmaz
        if any(first == QKeySequence(k) for k in keys.RESERVED):
            edit.setKeySequence(self._key_prev[default])
            self._warn_key(f"“{first.toString()}” programa ayrılmış, atanamaz.")
            return
        edit.setKeySequence(first)
        if first == self._key_prev[default]:
            return      # tuş değişmedi: önceki uyarı ekranda kalsın
        self._key_prev[default] = first
        self.key_warning.hide()
        labels = dict(keys.ACTIONS)
        for other, e in self.key_edits.items():
            if other != default and e.keySequence() == first:
                e.clear()
                self._key_prev[other] = QKeySequence()
                self._warn_key(f"“{first.toString()}” tuşu kullanılıyordu: “{labels[other]}” eyleminden alındı.")

    def _warn_key(self, text):
        self.key_warning.setText(text)
        self.key_warning.show()

    def _reset_keys(self):
        for default, edit in self.key_edits.items():
            edit.setKeySequence(QKeySequence(default))
            self._key_prev[default] = edit.keySequence()
        self.key_warning.hide()

    def _changed_keys(self):
        current = {d: e.keySequence().toString() for d, e in self.key_edits.items()}
        return {d: k for d, k in current.items() if QKeySequence(d).toString() != k}

    def values(self):
        return {
            "keymap": json.dumps(self._changed_keys(), sort_keys=True),
            "controls_alpha": self.controls_alpha.isChecked(),
            "sub_panel_alpha": self.sub_panel_alpha.isChecked(),
            "mini_alpha": self.mini_alpha.isChecked(),
            **{key: box.isChecked() for key, box in self.fx.items() if box.isEnabled()},
            **{key: s.value() for key, s in self.fx_sliders.items()},
            "fx_reduce_motion": self.reduce_motion.isChecked(),
            "color_mode": self.color_mode.currentData(),
            "colors_advanced": json.dumps(self._adv, sort_keys=True),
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
            "check_updates": self.check_updates.isChecked(),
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
