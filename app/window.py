import ctypes
import hashlib
import math
import os
import re
import shutil
import sys
import time

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QSize, Qt, QTimer, QUrl, QVariantAnimation, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractSlider, QApplication, QComboBox, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton,
    QSizePolicy, QSlider, QSplitter, QStyle, QToolButton, QVBoxLayout,
)

from . import effects, i18n, media, paths, profiles, resolver, subtitles
from . import keys
from .i18n_widgets import QComboBox, QFileDialog, QLabel, QMenu, QMessageBox, QPushButton, QToolButton
from .backends.mpv_backend import DOUBLE_CLICK_MS, MpvBackend
from .clip_tool import ClipMixin, ClipPanel
from .config import Config
from .dialogs import AdjustDialog, InfoDialog
from .icons import icon
from .media import MEDIA_FILTER
from .menus import MenusMixin, fmt_time
from .menus import _short as _short_label
from .mini import MiniPlayer
from .modes import IMAGE_ONLY, IMAGE_SCALING, ModeMixin
from .mousehook import VideoMouseHook, root_hwnd_at
from .playback import PlayOrder
from .playlists import PlaylistMixin
from .settings_dialog import SettingsDialog
from .store import Store
from .sub_panel import SubDelayPanel
from .streams import COMBINED_FORMAT, StreamResolver, expects_video
from . import ytproxy
from .subtrans.langs import ISO_TO_NLLB, TARGETS as TR_TARGETS
from .subtrans.stt import installed_model
from .subtrans.model_service import ModelService
from .subtrans.service import SubtitleTranslateService
from .theme import build_qss, parse_overrides
from .ui_chrome import GRIP, DragBar, LinkDialog, ResizeFrame, Toast, window_button
from .update_ui import UpdateChecker

APP_NAME = "Lumen"
SUB_FILTER = "Altyazı (*.srt *.ass *.ssa *.vtt *.sub);;Tüm dosyalar (*)"
SPEEDS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 3.0]
SEEK_RANGE = 1000000    # ince çözünürlük: 10000'de 2 saatlik videoda adım ~0.7 sn idi (çubukta 1-2 sn kayma)
MAX_VOLUME = 130
SEEK_HOLD = 1.0         # yerel arama sonrası mpv'nin eski konumunu yok sayma süresi (sn)
SEEK_HOLD_NET = 2.5     # ağ/online arama sonrası mpv'nin eski konumunu yok sayma süresi (sn)
SEEK_BUSY_EXTRA = 12.0  # mpv hala arıyor / tamponluyorsa tutma süresine eklenebilecek en fazla süre (sn)
SEEK_TOLERANCE = 1.5    # mpv'nin hedefe ulaştığı kabul edilecek fark (sn)
SEEK_CHECK_MS = 1500    # yalnızca bekleyen çevrimiçi aramalar için
SEEK_TIMEOUT = 15.0     # seçilen konuma geçilemezse bağlantıyı yenile (sn)
LONG_VIDEO_SECS = 600   # bundan uzun videoda çubuk bırakılınca anahtar kareye gidilir (tam kare arama donduruyor)
MARK_ROLE = Qt.UserRole + 3   # liste öğesine en son uygulanan "şimdi çalıyor" biçimi
WD_FIRST_MS = 4500      # online aramadan sonra sesin oturması için bekleme süresi (ms)
WD_CHECK_MS = 1200      # ilk ölçümle karşılaştırma ölçümü arası (ms)
CLICK_DELAY_MS = DOUBLE_CLICK_MS + 40   # tek tıklama, çift tıklama gelmediği anlaşılana dek bekler (ms)
TR_WAIT_MSG = "Altyazı çevriliyor… Uzun videolarda bu işlem biraz zaman alabilir."
SIDE_ZONE = 0.33     # video alanının sol / sağ üçte biri: çift tıklayarak sarma bölgeleri
WHEEL_STEP = 5      # fare tekerleği bir tıkında ses değişimi (%)
SUB_MARGIN_Y = 22   # mpv'nin varsayılan altıyazı alt boşluğu (720p ölçeğinde)
SUB_HUD_GAP = 14    # altıyazı ile kontrol paneli arasındaki boşluk (px)
SUB_ANIM_MS = 200   # altıyazının kayma süresi (ms)
REPEAT_LABELS = {"off": "Tekrar: kapalı", "all": "Tekrar: tüm liste", "one": "Tekrar: bu dosya"}

MPV_DOWNLOAD_URL = "https://github.com/shinchiro/mpv-winbuild-cmake/releases"
# libmpv-2.dll'nin aranacağı klasör: .exe'de exe'nin yanı, geliştirmede proje kökü
APP_DIR = str(paths.app_dir())


def show_mpv_help(err):
    """libmpv bulunamadığında ne yapılacağını anlatan pencere."""
    box = QMessageBox(QMessageBox.Warning, APP_NAME, "Oynatma motoru (libmpv) bulunamadı.")
    win = sys.platform.startswith("win")
    if win:
        box.setInformativeText(
            "1) İndirme sayfasını aç, 'mpv-dev-x86_64-…7z' dosyasını indir\n"
            "   (v3 OLMAYAN olanı; eski bilgisayarlarda da çalışır).\n"
            "2) 7-Zip ile aç ve içindeki libmpv-2.dll dosyasını şu klasöre kopyala:\n"
            f"   {APP_DIR}\n"
            "3) Lumen'i yeniden başlat.\n\n"
            "Python'un 64 bit olması gerekir.")
    else:
        box.setInformativeText("Kurulum: sudo apt install libmpv2  (eski sürümlerde libmpv1)")
    box.setDetailedText(str(err))
    open_btn = box.addButton("İndirme sayfasını aç", QMessageBox.ActionRole) if win else None
    box.addButton("Kapat", QMessageBox.RejectRole)
    box.exec()
    if open_btn is not None and box.clickedButton() is open_btn:
        QDesktopServices.openUrl(QUrl(MPV_DOWNLOAD_URL))


def fmt(t: float) -> str:
    return fmt_time(t)


def _friendly_error(msg: str) -> str:
    """mpv/ffmpeg'in ham hata satırını anlaşılır bir cümleye çevir."""
    low = msg.lower()
    if "private video" in low:
        return "Bu video özel; oynatılamaz."
    if "your country" in low or "geo restrict" in low or "geo-restrict" in low:
        return "Bu video bulunduğun bölgede izlenemiyor (bölge kısıtlaması)."
    if "confirm your age" in low or "age-restricted" in low or "age restricted" in low:
        return "Bu video yaş sınırlı: izlemek için YouTube girişi (tarayıcı çerezi) gerekiyor."
    if "not a bot" in low or "sign in to confirm" in low:
        return "YouTube doğrulama istiyor. Bağlantıyı tarayıcıda kontrol et."
    if "format is not available" in low or "javascript" in low:
        return "YouTube akışı bulunamadı. Lumen ve Deno'nun güncel olduğunu kontrol et."
    if "403" in low or "forbidden" in low:
        return "Sunucu erişimi reddetti (bağlantının süresi dolmuş olabilir)."
    if msg == "YouTube görüntü akışı bulunamadı.":
        return msg
    if any(k in low for k in ("connection reset", "error in the pull", "timed out", "stream ends prematurely",
                              "connection refused", "failed to resolve", "unreachable")):
        return "Bağlantı koptu ya da sunucuya ulaşılamıyor."
    # Ham mpv günlükleri imzalı akış adresleri ve kişisel dosya yolları içerebilir.
    return "Medya açılamadı."


class SeekSlider(QSlider):
    """Tıklanan yere atlayan, üzerine gelince zaman gösteren ilerleme çubuğu."""

    hovered = Signal(float, object)  # oran (0-1), ekran konumu
    unhovered = Signal()
    PAD = 6  # tutamacın yarı genişliği: uçlarda tıklama konumu tutamaçla hizalı olsun

    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.setRange(0, SEEK_RANGE)
        self.setPageStep(SEEK_RANGE // 100)
        self.setSingleStep(SEEK_RANGE // 1000)
        self.setMouseTracking(True)

    def _value_at(self, x):
        w = max(1, self.width() - 2 * self.PAD)
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(x - self.PAD), w)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(e.position().x()))
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.isSliderDown() and e.buttons() & Qt.LeftButton:
            self.setSliderPosition(self._value_at(e.position().x()))
            e.accept()
            return
        if self.isEnabled():
            self.hovered.emit(self._value_at(e.position().x()) / SEEK_RANGE, e.globalPosition().toPoint())
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.isSliderDown():
            self.setSliderPosition(self._value_at(e.position().x()))
            self.setSliderDown(False)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def leaveEvent(self, e):
        self.unhovered.emit()
        super().leaveEvent(e)


class ClickLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()


class MainWindow(ModeMixin, MenusMixin, PlaylistMixin, ClipMixin, QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlag(Qt.FramelessWindowHint, True)  # sistem çerçevesi yok: kendi başlık çubuğumuz
        self.setWindowTitle(APP_NAME)
        self.resize(1120, 700)
        self.setMinimumSize(720, 440)
        self.setAcceptDrops(True)

        self.cfg = Config()
        self.store = Store(self.cfg)
        self.order = PlayOrder(self.cfg.get("shuffle"), self.cfg.get("repeat"))
        self.streams = StreamResolver()
        self.volume = self.cfg.get("volume")
        self.muted = False
        self.speed = 1.0
        self.source = None
        self.kind = media.VIDEO
        self.position = 0.0
        self.duration = 0.0
        self.state = "idle"
        self._seeking = False
        self._seek_target = None
        self._seek_fast = False
        self._seek_until = 0.0
        self._scrub_resume = False      # sürükleme bitince oynatmaya devam edilecek mi
        self._remaining = False
        self._pending_stream = None
        self._pending_start = 0.0
        self._open_timer = QTimer(self)
        self._open_timer.setSingleShot(True)
        self._open_timer.timeout.connect(self._open_timed_out)
        self._track_timer = QTimer(self)
        self._track_timer.setSingleShot(True)
        self._track_timer.timeout.connect(lambda: self._confirm_tracks(final=True))
        self._pending_osd = None
        self._t = {}
        self.last_open_report = ""
        self._status_text = ""
        self._resolved_active = False   # şu an çalan akış yt-dlp ile çözülmüş bir adres mi
        self._recoveries = 0            # bu video için yapılan "adresi yenile" denemeleri
        self._skipped = set()           # bu atlama zincirinde geçersiz çıkan kaynaklar
        self._from_queue = False        # çalan video kullanıcı sırasından mı geldi (Spotify mantığı)
        self._played = []
        self._backtracked = []
        self._ctx_current = None        # çalan listede (playlist / klasör) en son çalınan öğe: sıra bitince buradan devam edilir
        self._ctx_label = ""
        self._combined = False
        self._last_resolved = None
        self._hud = None                # tam ekranda kontrolleri taşıyan, bir kez oluşturulan yüzen pencere
        self._fs_hud_pending = False    # tam ekrana geçildi, yüzen pencere henüz bağlanmadı
        self._seek_t0 = 0.0
        self._aspect, self._rot, self._fill, self._on_top = "-1", 0, False, False
        self._zoom = 0.0                # görselde tekerlekle yakınlaştırma (mpv video-zoom)
        self._pan = (0.0, 0.0)          # yakınlaştırılmış görselin sürükleme konumu (mpv video-pan-x/y)
        self._adjust_dlg = self._info_dlg = None
        self._list_wanted = False
        self._was_maximized = False
        self._controls_shown = True
        self._cursor_hidden = False
        self._last_cursor = QCursor.pos()
        self._last_move = time.monotonic()
        self._icon_btns = []
        self._text_color, self._on_accent = "#e6e6ea", "#ffffff"
        self._accent, self._muted_color = "#7c5cff", "#8a8a99"

        self._apply_theme(refresh=False)

        try:
            self.backend = MpvBackend()
        except Exception as e:
            show_mpv_help(e)
            raise SystemExit(1)

        self._build_ui()
        self.toast = Toast(self)
        self.sub_panel = SubDelayPanel(self)
        self.mini = MiniPlayer(self, SeekSlider)
        self._build_shortcuts()
        b = self.backend
        b.position_changed.connect(self._on_position)
        b.duration_changed.connect(self._on_duration)
        b.state_changed.connect(self._on_state)
        b.loaded.connect(self._on_loaded)
        b.playback_restarted.connect(self._on_playback_restart)
        b.ended.connect(self._on_ended)
        b.error.connect(self._on_error)
        b.title_changed.connect(self._on_title)
        b.mouse_action.connect(self._on_mpv_mouse)
        self.streams.done.connect(self._on_stream_done)
        self.streams.failed.connect(self._on_stream_failed)

        # mpv'nin gömülü video penceresi fare olaylarını yuttuğu için (Qt'ye ulaşmaz) Windows'ta düşük seviyeli
        # bir fare kancasıyla tıklama / çift tıklama / tekerleği dinleriz; kanca yoksa mpv'nin tuş bağlamaları kullanılır.
        # Kanca ilk video açılınca kurulur: açılış sırasında kurulu olursa her fare hareketi Python'un meşgul
        # yorumlayıcısını bekler ve tüm sistemde imleç takılır.
        self._mouse_hook = None
        self._mouse_hook_tried = False

        # Oto Çeviri: model yalnızca kullanıcı isteyince indirilir ve ayrı işlemde yüklenir (boştayken 0 MB)
        self._tr_video = None
        self._live_sub_id = None
        self._live_previous_sub = None
        self._partial_sub_id = None     # çeviri sürerken eklenen ara altyazı parçası
        self._tr_pct = 0                # altyazı menüsündeki ilerleme çubuğu
        self.model_service = ModelService(self)
        self.model_service.finished_ok.connect(self._on_model_ready)
        self.model_service.failed.connect(self._on_model_failed)
        self.sub_service = SubtitleTranslateService(self)
        self.sub_service.progress.connect(self._on_tr_progress)
        self.sub_service.finished_ok.connect(self._on_tr_ready)
        self.sub_service.failed.connect(self._on_tr_failed)
        self.sub_service.live_ready.connect(self._on_live_subtitle)
        self.sub_service.partial_ready.connect(self._on_tr_partial)
        self._live_timer = QTimer(self, interval=500)
        self._live_timer.timeout.connect(self._update_live_translation)

        # İmleç yoklaması: video penceresi fare olaylarını yuttuğu için kontrolleri (tam ekran + pencere modu)
        # otomatik gizlemek üzere sürekli çalışır; işi çok hafiftir.
        self._cursor_timer = QTimer(self)
        self._cursor_timer.setInterval(200)
        self._cursor_timer.timeout.connect(self._tick_cursor)
        self._cursor_timer.start()
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self._toggle_play)
        # Tam ekranda kontrol paneli açılınca altıyazıyı yumuşakça yukarı kaydıran animasyon (mpv sub-pos, %)
        self._sub_pos_sent = int(self.cfg.get("sub_pos"))
        self._sub_anim = QVariantAnimation(self)
        self._sub_anim.setDuration(SUB_ANIM_MS)
        self._sub_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._sub_anim.valueChanged.connect(self._on_sub_anim)

        self._seek_timer = QTimer(self)
        self._seek_timer.setTimerType(Qt.PreciseTimer)
        self._seek_timer.timeout.connect(self._check_seek)
        self._seek_notice = None
        # Online videoda arama sonrası ses akmazsa yeniden eşitlemek için bekçi
        self._wd_timer = QTimer(self)
        self._wd_timer.setSingleShot(True)
        self._wd_timer.timeout.connect(self._audio_watchdog)
        self._wd_tries = 0
        self._wd_ref = None

        self._refresh_icons()
        self._update_chrome()
        b.set_volume(self.volume)
        self._apply_profile()
        self._apply_subtitles()
        self._apply_repeat()
        self._apply_norm()
        QTimer.singleShot(900, self._ensure_hud)   # tam ekran kontrol penceresini boşta önceden oluştur
        QTimer.singleShot(0, self._apply_panel_alpha)
        self.fx = effects.Effects(self, self.cfg)
        self.updates = UpdateChecker(self)
        i18n.on_change(self._retranslate)

    def _retranslate(self):
        """Widget metinleri i18n tarafından değiştirilir; yalnızca elle çizilen / üretilenleri yenile."""
        self._refresh_library()
        self.video.update()

    def _color_overrides(self):
        if self.cfg.get("color_mode") != "advanced":
            return {}
        return parse_overrides(self.cfg.get("colors_advanced"))

    # ---------------------------------------------------------------- tema / profil / altyazı
    def _apply_theme(self, refresh=True):
        qss, t = build_qss(self.cfg.get("theme"), self.cfg.get("accent"), self._color_overrides())
        QApplication.instance().setStyleSheet(qss)
        self._text_color, self._on_accent = t["text"], t["on_accent"]
        self._accent, self._muted_color = t["accent"], t["muted"]
        QApplication.instance().setWindowIcon(icon("logo", self._accent))
        if refresh:
            self._refresh_icons()
            self._mark_current()

    def _apply_profile(self, announce=False):
        key = self.cfg.get("profile")
        self.backend.fast_start = self.cfg.get("fast_start")
        self.backend.apply_profile(key, self.cfg.get("online_quality"), self.cfg.get("hwdec"))
        if self.kind == media.IMAGE:
            for name, value in IMAGE_SCALING.items():
                self.backend.set_prop(name, value)
        if announce:
            self.status(f"Profil: {profiles.LABELS[profiles.effective(key)]}", 3500)

    def _apply_subtitles(self):
        keys = ("sub_size", "sub_color", "sub_border", "sub_bold", "sub_font", "sub_box",
                "sub_pos", "sub_codepage", "sub_lang", "sub_auto")
        options = subtitles.mpv_options({k: self.cfg.get(k) for k in keys})
        color = self._color_overrides().get("subtitle")
        if color:
            options["sub-color"] = color
        self.backend.apply_subtitle_style(options)
        # stil yeniden yazıldı: konum ayardaki değere döndü; tam ekranda panel açıksa tekrar yukarı al
        self._sub_anim.stop()
        self._sub_pos_sent = int(self.cfg.get("sub_pos"))
        self._update_sub_lift(animate=False)

    def _apply_norm(self):
        self.backend.set_prop("af", "dynaudnorm" if self.cfg.get("audio_norm") else "")

    def _open_settings(self, tab=None):
        # Tam ekranda yüzen kontrol çubuğu (her zaman üstte) ayar penceresinin önünde kalmasın
        fs = self.isFullScreen()
        if self._mouse_hook:
            self._mouse_hook.stop()
        if fs:
            self._cursor_timer.stop()
            self._set_controls_visible(False)
            self._show_cursor()
        try:
            dlg = SettingsDialog(self, self.cfg, tab=tab if isinstance(tab, str) else None,
                                 model_service=self.model_service)
            def apply_values():
                values = dlg.values()
                changed = {k for k, v in values.items() if self.cfg.get(k) != v}
                for k in changed:
                    v = values[k]
                    self.cfg.set(k, v)
                if not self.cfg.get("notifications"):
                    self.toast.hide()
                if "check_updates" in changed:
                    self.updates.configure()
                if changed & {"theme", "accent", "color_mode", "colors_advanced"}:
                    self._apply_theme()
                    self._apply_subtitles()
                if any(k.startswith("fx_") for k in changed):
                    self.fx.apply()
                if "dbl_seek_secs" in changed:
                    self._refresh_seek_tips()
                if changed & {"profile", "hwdec", "fast_start", "online_quality"}:
                    self._apply_profile()
                if any(k.startswith("sub_") for k in changed):
                    self._apply_subtitles()
                if "keymap" in changed:
                    self._apply_keys()
                if "controls_alpha" in changed:
                    self._apply_panel_alpha()
                if changed & {"keymap", "sub_panel_alpha"}:
                    self.sub_panel.refresh()
            dlg.apply_requested.connect(apply_values)
            if dlg.exec():
                apply_values()
            dlg.deleteLater()
        finally:
            if self._mouse_hook:
                self._mouse_hook.start()
            if fs and self.isFullScreen():
                self._last_move = time.monotonic()
                self._last_cursor = QCursor.pos()
                self._cursor_timer.start()
                self._set_controls_visible(True)

    def _quick_set(self, key, value):
        self.cfg.set(key, value)
        self._apply_subtitles()
        self.backend.osd("Altyazı stili güncellendi")

    # ------------------------------------------------------------------ UI
    def _tool(self, kind, tip, slot, name=None, size=22):
        b = QToolButton()
        b.setIcon(icon(kind, self._text_color))
        b.setIconSize(QSize(size, size))
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        if name:
            b.setObjectName(name)
        b.clicked.connect(slot)
        self._icon_btns.append((b, kind))
        return b

    def _plain_tool(self, tip, slot=None, size=22, checkable=False):
        """İkonu ayrıca yönetilen düğme (durumuna göre ikon/renk değişenler)."""
        b = QToolButton()
        b.setIconSize(QSize(size, size))
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setCheckable(checkable)
        if slot:
            b.clicked.connect(slot)
        return b

    def _menu_tool(self, kind, tip, menu, size=22):
        b = QToolButton()
        b.setIcon(icon(kind, self._text_color))
        b.setIconSize(QSize(size, size))
        b.setToolTip(tip)
        b.setMenu(menu)
        b.setPopupMode(QToolButton.InstantPopup)
        b.setCursor(Qt.PointingHandCursor)
        self._icon_btns.append((b, kind))
        return b

    def _refresh_icons(self):
        for b, kind in self._icon_btns:
            b.setIcon(icon(kind, self._text_color))
        self.logo.setPixmap(icon("logo", self._accent).pixmap(22, 22))
        self.btn_min.setIcon(icon("min", self._text_color))
        self.btn_close.setIcon(icon("close", self._text_color))
        self._refresh_play_icon()
        self._refresh_mute_icon()
        self._refresh_max_icon()
        self._refresh_mode_icons()
        self._refresh_sub_icon()

    def _build_titlebar(self):
        self.titlebar = DragBar(self, maximizable=True)
        self.titlebar.setObjectName("titlebar")
        self.titlebar.setFixedHeight(40)
        tl = QHBoxLayout(self.titlebar)
        tl.setContentsMargins(12, 0, 0, 0)
        tl.setSpacing(4)

        self.logo = QLabel()
        self.logo.setFixedSize(22, 22)
        tl.addWidget(self.logo)
        tl.addSpacing(8)

        self.open_menu = QMenu(self)
        self.open_menu.aboutToShow.connect(self._rebuild_open_menu)
        self.btn_open = self._menu_tool("folder", "Aç", self.open_menu, 20)
        tl.addWidget(self.btn_open)

        self.title_lbl = QLabel(APP_NAME, objectName="apptitle")
        self.title_lbl.setAlignment(Qt.AlignCenter)
        self.title_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # uzun başlık taşmasın
        tl.addWidget(self.title_lbl, 1)

        self.btn_update = QPushButton(objectName="updateBadge")
        self.btn_update.setToolTip("Yeni sürümü incele")
        self.btn_update.setCursor(Qt.PointingHandCursor)
        self.btn_update.hide()
        tl.addWidget(self.btn_update)

        self.btn_list = QToolButton()
        self.btn_list.setIcon(icon("list", self._text_color))
        self.btn_list.setIconSize(QSize(20, 20))
        self.btn_list.setCheckable(True)
        self.btn_list.setToolTip("Oynatma listesi (P)")
        self.btn_list.setCursor(Qt.PointingHandCursor)
        self.btn_list.clicked.connect(self._toggle_playlist)
        self._icon_btns.append((self.btn_list, "list"))
        tl.addWidget(self.btn_list)
        tl.addWidget(self._tool("gear", "Tercihler (Ctrl+,)", self._open_settings, size=20))
        tl.addSpacing(8)

        c = self._text_color
        self.btn_min = window_button("min", "Küçült", self.showMinimized, c)
        self.btn_max = window_button("max", "Büyüt / Geri al", self._toggle_max, c)
        self.btn_close = window_button("close", "Kapat", self.close, c, close=True)
        for w in (self.btn_min, self.btn_max, self.btn_close):
            tl.addWidget(w)

    def _build_ui(self):
        # dış kabuk: kenardaki ince şerit boyutlandırma için; içindeki "chrome" asıl pencere içeriği
        self.root = ResizeFrame(self)
        self.root.setObjectName("root")
        self.setCentralWidget(self.root)
        self._root_layout = QVBoxLayout(self.root)
        self.chrome = QFrame(objectName="chrome")
        self.chrome.setCursor(Qt.ArrowCursor)  # kenar imleci içeriğe sızmasın
        self._root_layout.addWidget(self.chrome)
        self._chrome_layout = QVBoxLayout(self.chrome)
        self._chrome_layout.setContentsMargins(0, 0, 0, 0)
        self._chrome_layout.setSpacing(0)

        self._build_titlebar()   # yerleşime _dock_window_controls ekler: videonun üstünde yüzer, yer kaplamaz

        # --- video + oynatma listesi
        self.video = self.backend.widget()
        self.playlist_panel = QFrame(objectName="playlist")
        self.playlist_panel.setMinimumWidth(240)
        self.playlist_panel.setMaximumWidth(380)
        self._build_playlist_panel()   # sekmeler: Sıra | Playlistlerim (playlists.py)
        self.playlist_panel.hide()

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.video)
        self.splitter.addWidget(self.playlist_panel)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        stage = QFrame()
        self._video_layers = QGridLayout(stage)
        self._video_layers.setContentsMargins(0, 0, 0, 0)
        self._video_layers.addWidget(self.splitter, 0, 0)
        self._chrome_layout.addWidget(stage, 1)

        # --- klip çekmecesi (video ile kontroller arasında; kapalıyken yer kaplamaz)
        self.clip_panel = ClipPanel(self)
        self._chrome_layout.addWidget(self.clip_panel)

        # --- kontroller (tam ekranda yüzen bir pencereye dönüşür)
        self.controls = QFrame(objectName="controls")
        cl = QVBoxLayout(self.controls)
        cl.setContentsMargins(14, 8, 14, 10)
        cl.setSpacing(4)

        seek_row = QHBoxLayout()
        self.lbl_pos = QLabel("00:00", objectName="muted")
        self.lbl_dur = ClickLabel("00:00", objectName="muted")
        self.lbl_dur.setToolTip("Tıkla: kalan süreyi göster / toplam süreyi göster")
        self.lbl_dur.setCursor(Qt.PointingHandCursor)
        self.lbl_dur.clicked.connect(self._toggle_remaining)
        self.seek = SeekSlider()
        self.seek.setEnabled(False)
        self.seek.sliderPressed.connect(self._on_seek_pressed)
        self.seek.sliderMoved.connect(self._on_seek_moved)
        self.seek.sliderReleased.connect(self._on_seek_released)
        self.seek.hovered.connect(self._on_seek_hover)
        self.seek.unhovered.connect(lambda: self.lbl_hover.clear())
        seek_row.addWidget(self.lbl_pos)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.lbl_dur)
        cl.addLayout(seek_row)

        br = QHBoxLayout()
        br.setSpacing(4)
        # görsel modunda solda "3 / 24 · ad" (modes.py)
        self.img_label = QLabel("", objectName="muted")
        self.img_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        br.addWidget(self.img_label)
        self._controls_row = br
        self.btn_play = self._tool("play", "Oynat / Duraklat (Boşluk)", self._toggle_play, "play", 24)
        br.addWidget(self._tool("prev", "Önceki dosya (PgUp)", self._prev))
        self.btn_back = self._tool("back", "", lambda: self._seek_step(-1))
        br.addWidget(self.btn_back)
        br.addWidget(self.btn_play)
        self.btn_fwd = self._tool("fwd", "", lambda: self._seek_step(1))
        br.addWidget(self.btn_fwd)
        self._refresh_seek_tips()
        br.addWidget(self._tool("next", "Sonraki dosya (PgDown)", self._next))
        self.btn_stop = self._tool("stop", "Durdur", self._stop)
        br.addWidget(self.btn_stop)
        br.addSpacing(8)
        self.btn_shuffle = self._plain_tool("Karıştır (Shift+R)", self._toggle_shuffle)
        self.btn_repeat = self._plain_tool("Tekrar (R)", self._cycle_repeat)
        br.addWidget(self.btn_shuffle)
        br.addWidget(self.btn_repeat)
        br.addSpacing(8)
        # çubuğun üstündeki konumun süresi: ayrı ipucu penceresi açmak video çizimini aksatıyor
        self.lbl_hover = QLabel("", objectName="muted")
        br.addWidget(self.lbl_hover)
        br.addStretch(1)

        self.speed_combo = QComboBox()
        for s in SPEEDS:
            self.speed_combo.addItem(f"{s:g}×", s)
        self.speed_combo.setCurrentIndex(SPEEDS.index(1.0))
        self.speed_combo.setToolTip("Oynatma hızı ( [ ] tuşları )")
        self.speed_combo.currentIndexChanged.connect(self._on_speed)
        br.addWidget(self.speed_combo)

        # altyazı: sol tık aç/kapat, sağ tık hızlı ayarlar
        self.sub_menu = QMenu(self)
        self.btn_sub = self._plain_tool("Altyazı aç/kapat (V) — sağ tık: hızlı ayarlar", self._toggle_sub)
        self.btn_sub.setContextMenuPolicy(Qt.CustomContextMenu)
        self.btn_sub.customContextMenuRequested.connect(self._show_sub_menu)
        br.addWidget(self.btn_sub)

        self.more_menu = QMenu(self)
        self.more_menu.aboutToShow.connect(self._rebuild_more_menu)
        self.btn_more = self._menu_tool("more", "Daha fazla: ses, görüntü, bölümler, ekran görüntüsü…", self.more_menu)
        br.addWidget(self.btn_more)

        self.btn_mute = self._tool("volume", "Sessiz (M)", self._toggle_mute)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, MAX_VOLUME)
        self.vol.setValue(self.volume)
        self.vol.setFixedWidth(100)
        self.vol.valueChanged.connect(self._set_volume)
        br.addWidget(self.btn_mute)
        br.addWidget(self.vol)
        self.btn_rotate = self._tool("rotate", "Döndür (yalnızca görünüm)", self._rotate)
        self.btn_fit = self._tool("fit", "Sığdır / Gerçek boyut", self._toggle_fit)
        self.btn_info = self._tool("info", "Medya bilgisi (I)", self._open_info)
        self.btn_mini = self._tool("mini", "Mini oynatıcı", self._open_mini)
        for w in (self.btn_mini, self.btn_rotate, self.btn_fit, self.btn_info):
            br.addWidget(w)
        for name in IMAGE_ONLY:
            getattr(self, name).hide()
        br.addWidget(self._tool("fullscreen", "Tam ekran (F)", self._toggle_fullscreen))
        cl.addLayout(br)
        self.controls.setAttribute(Qt.WA_NativeWindow)
        self.titlebar.setAttribute(Qt.WA_NativeWindow)   # mpv'nin yerel penceresinin üstünde çizilebilsin
        self._dock_window_controls()

        # Klavye odağını kontroller almasın: Boşluk/ok tuşları sadece kısayollara gitsin.
        # (Odak düğmede kalırsa Boşluk düğmeyi de tetikler ve "basılı" görünüp takılabilir.)
        for holder in (self.controls, self.titlebar):
            for cls in (QAbstractButton, QAbstractSlider, QComboBox):
                for w in holder.findChildren(cls):
                    w.setFocusPolicy(Qt.NoFocus)
            holder.setFocusPolicy(Qt.NoFocus)

    def status(self, msg, ms=0, level="info", *, replaces=None, persistent=False):
        """Arka plan durumunu sakla, süreli bildirimleri tercihe göre göster."""
        self._status_text = msg
        if not msg or not self.cfg.get("notifications"):
            self.toast.hide()
        elif ms or level != "info" or persistent:
            self.toast.show_message(msg, ms or 3500, level, replaces=replaces, persistent=persistent)

    def _set_title(self, text):
        self.title_lbl.setText(text)
        if self.video.shows_audio:
            self.video.set_audio(text, self._accent)
        self.setWindowTitle(f"{text} — {APP_NAME}")
        self.now_playing_lbl.setText(f"Şimdi çalıyor: {text[:35]}" if self.source else "")
        self.now_playing_lbl.setToolTip(text if self.source else "")
        self.now_playing_lbl.setVisible(bool(self.source))
        self._refresh_queue_preview()

    def _build_shortcuts(self):
        def sc(key, fn):
            def run():
                if QApplication.activeModalWidget() is None:  # ayar/diyalog açıkken kısayol çalışmasın
                    fn()
            s = QShortcut(QKeySequence(key), self, activated=run)
            s.setContext(Qt.ApplicationShortcut)  # yüzen kontrol penceresi odaktayken de çalışsın
            if isinstance(key, str):
                self._shortcuts[key] = s    # varsayılan tuş = eylemin kimliği

        self._shortcuts = {}
        sc("Space", self._toggle_play)
        sc("Left", lambda: self._seek_step(-1))
        sc("Right", lambda: self._seek_step(1))
        sc("Shift+Left", lambda: self._seek_rel(-30))
        sc("Shift+Right", lambda: self._seek_rel(30))
        sc("Up", lambda: self.vol.setValue(min(MAX_VOLUME, self.vol.value() + 5)))
        sc("Down", lambda: self.vol.setValue(max(0, self.vol.value() - 5)))
        sc("PgUp", self._prev)
        sc("PgDown", self._next)
        sc("Ctrl+Left", self._prev)
        sc("Ctrl+Right", self._next)
        sc("Media Previous", self._prev)
        sc("Media Next", self._next)
        sc(Qt.Key_MediaTogglePlayPause, self._toggle_play)
        sc(Qt.Key_MediaPlay, self._toggle_play)
        sc(Qt.Key_MediaStop, self._stop)
        sc("M", self._toggle_mute)
        sc("R", self._cycle_repeat)
        sc("Shift+R", self._toggle_shuffle)
        sc("V", self._toggle_sub)
        sc("J", self._cycle_sub)
        sc("Z", lambda: self._sub_delay(-0.1))
        sc("X", lambda: self._sub_delay(+0.1))
        sc("Shift+Z", lambda: self._sub_delay(-0.5))
        sc("Shift+X", lambda: self._sub_delay(+0.5))
        sc("C", lambda: self._sub_delay(0))
        sc("G", self.sub_panel.toggle)
        sc("Ctrl+Z", lambda: self._audio_delay(-0.1))
        sc("Ctrl+X", lambda: self._audio_delay(+0.1))
        sc("A", self._cycle_audio)
        sc("L", self._ab_loop)
        sc(".", lambda: self._frame_step(True))
        sc(",", lambda: self._frame_step(False))
        sc("[", lambda: self._step_speed(-1))
        sc("]", lambda: self._step_speed(+1))
        sc("Backspace", self._reset_speed)
        sc("S", self._screenshot)
        sc("K", self._open_clip_tool)
        sc("T", self._toggle_on_top)
        sc("I", self._open_info)
        sc("F", self._toggle_fullscreen)
        sc("F11", self._toggle_fullscreen)
        sc("Esc", lambda: self._toggle_fullscreen() if self.isFullScreen() else None)
        sc("P", lambda: self.btn_list.click())
        sc("Delete", self._remove_selected)
        sc("Ctrl+O", self._open_file_dialog)
        sc("Ctrl+L", self._open_link_dialog)
        sc("Ctrl+V", self._open_clipboard)
        sc("Ctrl+,", self._open_settings)
        self._apply_keys()

    def _apply_keys(self):
        for default, shortcut in self._shortcuts.items():
            shortcut.setKey(QKeySequence(keys.key_for(self.cfg, default)))

    def _open_mini(self):
        if self.isFullScreen():
            self._exit_fullscreen()
        self.toast.hide()
        self.sub_panel.hide()
        self.mini.open()

    # ------------------------------------------------------------ pencere durumu
    def _toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _refresh_max_icon(self):
        self.btn_max.setIcon(icon("restore" if self.isMaximized() else "max", self._text_color))

    def _update_chrome(self):
        """Büyütülmüş / tam ekranda kenar şeridi ve çerçeve çizgisi kalkar."""
        framed = not (self.isMaximized() or self.isFullScreen())
        m = GRIP if framed else 0
        self._root_layout.setContentsMargins(m, m, m, m)
        self.root.setProperty("framed", framed)
        self.root.style().unpolish(self.root)
        self.root.style().polish(self.root)
        self._refresh_max_icon()

    def _follow_sub_panel(self):
        panel = getattr(self, "sub_panel", None)
        if panel is not None and panel.isVisible():
            QTimer.singleShot(0, panel.place)

    def moveEvent(self, e):
        super().moveEvent(e)
        self._follow_sub_panel()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._follow_sub_panel()
        if hasattr(self, "_sub_anim"):
            QTimer.singleShot(0, self._update_sub_lift)

    def changeEvent(self, e):
        if e.type() == QEvent.WindowStateChange and hasattr(self, "root"):
            self._update_chrome()
        super().changeEvent(e)

    # ----------------------------------------------------------- açma / yükleme
    def open_source(self, src, add=True, resume=True, record=True, queued=False, history=None):
        """queued=True: kullanıcı sırasından çalıyor; çalan listedeki (playlist / klasör) konum değişmez."""
        src = resolver.normalize_url(src)
        if not src:
            return
        if not resolver.is_url(src):
            src = os.path.abspath(os.path.expanduser(src))
            if not os.path.exists(src):
                self._skip_invalid(src, "Dosya bulunamadı", queued=queued)   # sıradaki geçerli medyaya geçer
                return
        row0 = self._find_row(src)
        if row0 >= 0:   # listedeki yazımıyla eşle: PlayOrder dizgi eşitliğine bakar, yoksa sıra hep başa döner (döngü)
            src = self.playlist.item(row0).data(Qt.UserRole)
        self._save_resume()  # önceki videonun konumunu kaydet
        if history is None and self.source and (queued or src != self.source or self._from_queue):
            self._played.append(self._playback_entry())
            self._backtracked.clear()
        self._cancel_translation()  # devam eden çeviriyi iptal et, geçici altyazıları sil
        self.clip_panel.on_source_changed()
        self._t = {"open": time.monotonic()}
        self.last_open_report = ""   # önceki videonun süreleri yenisi için gösterilmesin
        self._recoveries = 0
        self._combined = False
        self.source = src
        self._from_queue = bool(queued)
        if add and not queued:
            self._fill_playlist_for(src)
        if record and not queued and self.order.shuffle:
            self.order.set_shuffle(True)
        if record:
            self.store.recent_add(src)
        row = self._find_row(src)
        if history is not None:
            self._ctx_current = history[2]
        elif not queued:
            self._ctx_current = self.playlist.item(row).data(Qt.UserRole) if row >= 0 else src
        if not queued:
            if row >= 0:
                self.playlist.setCurrentRow(row)
        self._mark_current()
        self.video.set_audio(None)
        self._set_title(self._display_name(src))
        self._apply_mode(media.kind_of(src) or media.VIDEO)
        self.position, self.duration = 0.0, 0.0
        self._update_time_ui()

        start = self.store.resume_get(src) if (resume and self.cfg.get("resume_on")) else 0.0
        self._pending_osd = f"Kaldığın yerden devam: {fmt(start)}" if start > 1 else None
        self._start(src, start)

    def _stream_format(self):
        return profiles.ytdl_format(self.cfg.get("profile"), self.cfg.get("online_quality"))

    def _start(self, src, start, *, external=False):
        self._clear_seek()
        self._pending_stream = None
        self._pending_start = start
        self._track_timer.stop()
        self._open_timer.stop()
        self._resolved_active = False
        self._last_resolved = None
        self._t = {"open": self._t["open"]}
        if resolver.is_url(src):
            self._open_timer.start(45000)
        if resolver.needs_resolver(src) and not external:
            # Çözüm beklenirken önceki dosya bitip sıradaki öğeyi başlatmasın.
            self.backend.stop()
            fmt_ = COMBINED_FORMAT if self._combined else self._stream_format()
            self._pending_stream = (src, fmt_)
            self._loading("Bağlantı çözülüyor…")
            hit = self.streams.request(src, fmt_)
            if hit:
                self._on_stream_done(src, fmt_, hit)
        else:
            if resolver.is_url(src):
                self._loading("Yükleniyor…")
            else:
                self.backend.message(None)
            self._mark("resolved")
            self._mark("load")
            self.backend.load(src, start, use_ytdl=True if external else None)

    def _loading(self, text):
        self.backend.message(text)
        self.status(text)

    def _play_resolved(self, r, start):
        self._open_timer.start(30000)
        self._set_title(r.title)
        row = self._find_row(self.source) if self.source else -1
        if row >= 0:
            self.playlist.item(row).setText(r.title)
        self._loading("Yükleniyor…")
        self._mark("resolved")
        self._mark("load")
        self._resolved_active = True
        self._last_resolved = r

        # googlevideo adreslerini yerel ara sunucudan geçir: YouTube tekli bağlantıyı
        # hız sınırına sokar, ara sunucu 10 MiB'lık Range parçalarıyla indirir → takılma azalır.
        url, audio = r.url, r.audio
        if ytproxy.proxyable(url):
            url = ytproxy.register(url, r.headers)
        if ytproxy.proxyable(audio):
            audio = ytproxy.register(audio, r.headers)
        # Proxy üzerinden giden adreslerde yt-dlp header'larını mpv'ye geçirmeye gerek yok
        # (proxy zaten header'ları kendi ekliyor); proxy dışı adreslerde header geçir.
        hdrs = r.headers if not ytproxy.proxyable(r.url) or (audio and not ytproxy.proxyable(r.audio)) else None
        self.backend.load(url, start, audio=audio, headers=hdrs, use_ytdl=False, title=r.title)

    def _on_stream_done(self, src, fmt_, r):
        if (src, fmt_) == self._pending_stream:
            self._pending_stream = None
            self._play_resolved(r, self._pending_start)

    def _on_stream_failed(self, src, fmt_, err):
        if (src, fmt_) != self._pending_stream:
            return  # önceden çözme (prefetch) hatası: sessizce geç
        self._pending_stream = None
        if expects_video(src) and not self._combined and (
                "format is not available" in err.lower() or err == "YouTube görüntü akışı bulunamadı."):
            self._combined = True
            self._start(src, self._pending_start)
        elif not expects_video(src) or shutil.which("yt-dlp"):
            self._start(src, self._pending_start, external=True)
        else:
            self._playback_failed(_friendly_error(err))

    def _prefetch_next(self):
        """Sıradaki video bir link ise o çalarken arka planda çöz: geçiş anında açılsın."""
        nxt = self._peek_next(auto=True)
        if nxt and nxt != self.source and resolver.needs_resolver(nxt):
            self.streams.request(nxt, self._stream_format())

    def _prefetch_url(self, url):
        """Bağlantı penceresine bir link yazılınca / yapıştırılınca Enter'dan önce çözmeye başla."""
        if resolver.needs_resolver(url):
            self.streams.request(url, self._stream_format())

    def _ask_link(self, title):
        self.streams.warm_up(self._stream_format())   # yt-dlp yalnızca bağlantı kullanılacaksa yüklensin
        clip = QApplication.clipboard().text().strip()
        dlg = LinkDialog(self, title, clip if resolver.is_url(clip) else "")
        dlg.url_ready.connect(self._prefetch_url)
        return dlg.text() if dlg.exec() else ""

    def _open_link_dialog(self):
        link = self._ask_link("Bağlantı aç")
        if link:
            self.open_source(link)

    def _add_link_dialog(self):
        link = self._ask_link("Listeye bağlantı ekle")
        if link:
            self._add_to_playlist(link)

    def _open_clipboard(self):
        lines = QApplication.clipboard().text().strip().splitlines()
        text = resolver.normalize_url(lines[0]) if lines else ""
        if text and (resolver.is_url(text) or os.path.exists(text)):
            self.open_source(text)
        else:
            self.status("Panoda geçerli bir bağlantı ya da dosya yolu yok.", 4000)

    def _open_file_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Dosya aç", "", MEDIA_FILTER)
        if files:
            self.open_source(files[0])
            for f in files[1:]:
                self._add_to_playlist(f)

    # --------------------------------------------------- kaldığı yerden devam
    def _save_resume(self):
        if self.source and "file" in self._t and self.duration > 0:
            self.store.resume_set(self.source, self.position, self.duration)

    # ------------------------------------------------------------ oynatma listesi
    @staticmethod
    def _display_name(src):
        return src if resolver.is_url(src) else os.path.basename(src)

    def _playlist_sources(self):
        return [self.playlist.item(i).data(Qt.UserRole) for i in range(self.playlist.count())]

    @staticmethod
    def _src_key(src):
        """Kaynak karşılaştırma anahtarı: yerel yollarda 'D:/a.mkv' ile 'D:\\a.mkv' aynı dosyadır."""
        if not src or resolver.is_url(src):
            return src
        return os.path.normcase(os.path.abspath(os.path.expanduser(src)))

    def _find_row(self, src):
        key = self._src_key(src)
        for i in range(self.playlist.count()):
            if self.playlist.item(i).data(Qt.UserRole + 2) == key:   # anahtar eklerken bir kez hesaplanır
                return i
        return -1

    def _add_to_playlist(self, src):
        if not resolver.is_url(src):
            src = os.path.abspath(os.path.expanduser(src))   # tek biçim: sıra mantığı düzgün eşleşsin
        row = self._find_row(src)
        if row < 0:
            self._append_playlist_item(src)
            row = self.playlist.count() - 1
        return row

    def _append_playlist_item(self, src):
        it = QListWidgetItem(self._display_name(src))
        it.setData(Qt.UserRole, src)
        it.setData(Qt.UserRole + 2, self._src_key(src))
        it.setToolTip(src)
        self.playlist.addItem(it)

    def _mark_current(self):
        """Çalan videoyu listede vurgula (Spotify'daki 'şimdi çalıyor' gibi)."""
        for i in range(self.playlist.count()):
            it = self.playlist.item(i)
            cur = bool(self.source) and not self._from_queue and it.data(Qt.UserRole) == self.source
            mark = f"{int(cur)}|{self._accent}|{self._text_color}"
            old = it.data(MARK_ROLE)
            if old == mark or (old is None and not cur):
                continue                              # değişmeyen öğeye dokunma (uzun listede gereksiz çizim)
            it.setData(MARK_ROLE, mark)
            f = it.font()
            f.setBold(cur)
            it.setFont(f)
            it.setForeground(QBrush(QColor(self._accent if cur else self._text_color)))

    def _fill_playlist_for(self, src):
        """Yerel dosya açıldıysa aynı klasördeki aynı türden (video / ses / görsel) dosyaları listeye ekler."""
        if resolver.is_url(src):
            self._add_to_playlist(src)
            return
        if self._find_row(src) >= 0:
            return  # zaten listede: listeyi bozma
        self.order.set_shuffle(self.order.shuffle)
        if not self.cfg.get("scan_folder"):
            self.playlist.clear()
            self._add_to_playlist(src)
            self._set_context("")
            return
        src = os.path.abspath(os.path.expanduser(src))
        folder = os.path.dirname(src)
        self.playlist.setUpdatesEnabled(False)   # toplu eklemede ara çizim yapma
        try:
            self.playlist.clear()
            for path in media.siblings(src):
                self._append_playlist_item(path)
        finally:
            self.playlist.setUpdatesEnabled(True)
        self._set_context(f"Klasör: {os.path.basename(folder) or folder}")

    def _playlist_menu(self, pos):
        it = self.playlist.itemAt(pos)
        if not it:
            return
        src = it.data(Qt.UserRole)
        sel = self.playlist.selectedItems()
        items = [(t.data(Qt.UserRole), t.text()) for t in (sel if it in sel else [it])]
        m = QMenu(self)
        m.addAction("Şimdi çal", lambda: self.open_source(src, add=False))
        m.addAction("Sıraya ekle", lambda: self._queue_add_status(items))
        m.addAction("Sıradaki yap", lambda: self._queue_add_status(items, front=True))
        self._fill_add_to_playlist_menu(m.addMenu("Playliste ekle"), it)
        m.addSeparator()
        m.addAction("Listeden kaldır", lambda: self.playlist.takeItem(self.playlist.row(it)))
        m.exec(self.playlist.mapToGlobal(pos))

    def _add_files_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Listeye ekle", "", MEDIA_FILTER)
        for f in files:
            self._add_to_playlist(f)

    def _remove_selected(self):
        if not self.playlist_panel.isVisible():
            return
        q = self.queue_list.selectedItems()
        if q:                                   # seçim sıradaysa sıradan sil
            for it in q:
                self.queue_list.takeItem(self.queue_list.row(it))
            self._queue_changed()
            return
        for it in self.playlist.selectedItems():
            self.playlist.takeItem(self.playlist.row(it))

    def _toggle_playlist(self):
        self._list_wanted = self.btn_list.isChecked()
        show = self._list_wanted and not self.isFullScreen()
        self._finish_list_anim()
        panel = self.playlist_panel
        animate = (effects.enabled(self.cfg, "fx_panel_anim") and self.isVisible() and not self.isFullScreen()
                   and show != panel.isVisible())
        if not animate:
            panel.setVisible(show)
            if self._list_wanted:
                self.splitter.setSizes([self.width() - 300, 300])
            return
        start = 0 if show else panel.width()
        panel.setMinimumWidth(1)
        panel.setMaximumWidth(max(1, start))
        panel.setVisible(True)

        def step(v):
            v = max(1, int(v))
            panel.setMaximumWidth(v)
            self.splitter.setSizes([max(1, self.splitter.width() - v), v])

        a = self._list_anim = QVariantAnimation(self)
        a.setStartValue(float(start))
        a.setEndValue(300.0 if show else 0.0)
        a.setDuration(effects.duration(self.cfg, 180))
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.valueChanged.connect(step)
        a.finished.connect(self._finish_list_anim)
        a.start()

    def _finish_list_anim(self):
        a, self._list_anim = getattr(self, "_list_anim", None), None
        if a is None:
            return
        a.stop()
        a.deleteLater()
        panel = self.playlist_panel
        panel.setMaximumWidth(380)
        panel.setMinimumWidth(240)
        show = self._list_wanted and not self.isFullScreen()
        panel.setVisible(show)
        if show:
            self.splitter.setSizes([self.width() - 300, 300])

    # ---------------------------------------------------- sıra: karıştır / tekrar
    def _refresh_mode_icons(self):
        self._refresh_queue_preview()
        on = self.order.shuffle
        self.btn_shuffle.setIcon(icon("shuffle", self._accent if on else self._muted_color))
        self.btn_shuffle.setToolTip("Karıştır: " + ("açık" if on else "kapalı") + " (Shift+R)")
        rep = self.order.repeat
        self.btn_repeat.setIcon(icon("repeat_one" if rep == "one" else "repeat",
                                     self._muted_color if rep == "off" else self._accent))
        self.btn_repeat.setToolTip(REPEAT_LABELS[rep] + " (R)")

    def _apply_repeat(self):
        # tek video tekrarını mpv'nin kendisi yapar (yeniden yükleme yok, kesintisiz)
        loop = self.order.repeat == "one" or self.kind == media.IMAGE   # hareketli GIF dönsün, sonrakine atlamasın
        self.backend.set_prop("loop-file", "inf" if loop else "no")

    def _cycle_repeat(self):
        modes = ["off", "all", "one"]
        self.order.repeat = modes[(modes.index(self.order.repeat) + 1) % 3]
        self.cfg.set("repeat", self.order.repeat)
        self._apply_repeat()
        self._refresh_mode_icons()
        self.status(REPEAT_LABELS[self.order.repeat], 3000)

    def _toggle_shuffle(self):
        self.order.set_shuffle(not self.order.shuffle)
        self.cfg.set("shuffle", self.order.shuffle)
        self._refresh_mode_icons()
        msg = "Karıştır: açık" if self.order.shuffle else "Karıştır: kapalı"
        self.status(msg, 3000)

    def _next(self):
        if self._play_forward():
            return
        nxt, queued = self._take_next()
        if nxt:
            self.open_source(nxt, add=False, resume=False, record=False, queued=queued)
        else:
            self.status("Sırada / listede sonraki dosya yok.", 3000)

    def _prev(self):
        if self.position > 5 and self.kind != media.IMAGE:  # önce başa sar (uzun GIF'te doğrudan öncekine)
            self._do_seek(0.0)
            return
        if not self._play_history(self._played, self._backtracked):
            prv = self.order.prev(self._playlist_sources(), self._ctx_current or self.source)
            if prv:
                self.open_source(prv, add=False, resume=False, record=False,
                                 history=(prv, False, prv))
            else:
                self.status("Listede önceki dosya yok.", 3000)

    def _playback_entry(self):
        return self.source, self._from_queue, self._ctx_current

    def _play_history(self, entries, opposite):
        while entries:
            entry = entries.pop()
            src, queued, _ = entry
            if resolver.is_url(src) or os.path.isfile(src):
                opposite.append(self._playback_entry())
                self.open_source(src, add=False, resume=False, record=False,
                                 queued=queued, history=entry)
                return True
        return False

    def _play_forward(self):
        return not self.queue_list.count() and self._play_history(self._backtracked, self._played)

    # ----------------------------------------------------------- motor geri çağrıları
    def _mark(self, name):
        self._t[name] = time.monotonic()

    def _report_open(self):
        t = self._t
        try:
            resolve = t["resolved"] - t["open"]
            opening = t["file"] - t["load"]
            frame = t["frame"] - t["file"]
            total = t["frame"] - t["open"]
        except KeyError:
            return
        self.last_open_report = (f"çözme {resolve:.1f} sn · dosyayı açma {opening:.1f} sn · "
                                 f"ilk kare {frame:.1f} sn · toplam {total:.1f} sn")

    def _on_loaded(self):
        if "load" not in self._t:
            return
        # YouTube'da file-loaded yalnızca demuxer'ın açıldığını bildirir.
        # Seçili görüntü çıkışını playback-restart geldiğinde doğrula.
        if not expects_video(self.source):
            self._confirm_tracks()

    def _confirm_tracks(self, final=False):
        if "load" not in self._t or "file" in self._t:
            return
        video = any(t["selected"] and not t.get("albumart") for t in self.backend.tracks("video"))
        audio = any(t["selected"] for t in self.backend.tracks("audio"))
        youtube = expects_video(self.source)
        need_audio = self._last_resolved and self._last_resolved.audio
        missing_video = youtube and (not video or not self.backend.prop("video-params"))
        if (not video and not audio) or missing_video or (youtube and need_audio and not audio):
            # Parça listesi geç gelebilir. Bu sırada müzik ekranına geçme.
            if not final:
                if not self._track_timer.isActive():
                    self._track_timer.start(1500)
                return
            reason = "YouTube ses veya görüntü akışı açılamadı." if youtube else "Medya açılamadı."
            self._playback_failed(reason)
            return
        self._open_timer.stop()
        self._track_timer.stop()
        self._start_mouse_hook()
        self._mark("file")
        self._skipped.clear()
        self.backend.message(None)
        kind = media.VIDEO if video else media.AUDIO
        if video and media.kind_of(self.source) == media.IMAGE:
            kind = media.IMAGE
        self.video.set_audio(self.title_lbl.text() if kind == media.AUDIO else None, self._accent)
        if kind != self.kind:
            self._apply_mode(kind)
        if self._status_text in ("Yükleniyor…", "Bağlantı çözülüyor…") or self._status_text.endswith("yenileniyor…"):
            self.status("")
        self._refresh_sub_icon()
        self._prefetch_next()
        QTimer.singleShot(400, self._update_sub_lift)   # video ölçüleri oturunca

    def _on_playback_restart(self):
        """mpv: arama sonrası görüntü/ses gerçekten yeniden başladı. Aramadan bu yana geçen süreyi yazar
        (konum çubuğu hedefe hemen atladığı için asıl donma süresini ancak bu olay gösterir)."""
        if "load" in self._t and "file" not in self._t:
            self._confirm_tracks()
        if self._seeking:
            return   # sürükleme önizlemesi: burada mpv'den senkron okuma yapma (arayüzü bekletir)
        t = self.backend.prop("time-pos")
        valid_position = isinstance(t, (int, float)) and not isinstance(t, bool)
        if self._seek_target is not None:
            if self._mpv_busy():
                return
            tolerance = 15.0 if self._seek_fast else SEEK_TOLERANCE
            if ((self._seek_timer.isActive() or time.monotonic() < self._seek_until)
                    and (not valid_position or abs(t - self._seek_target) > tolerance)):
                return  # önceki aramadan gelen olay yeni hedefi düşürmemeli
        if self._seek_t0:
            elapsed = time.monotonic() - self._seek_t0
            self._clear_seek()
            if self._is_online() and self.state == "playing":
                print(f"[seek] oynatma {elapsed:.2f} sn sonra yeniden başladı", flush=True)
                self._arm_audio_watchdog()
        # Arama bitti: tutma süresini bekleme, çubuk hemen mpv'nin gerçek konumuna otursun (anahtar kareye inen aramalarda
        # hedefle gerçek konum arasındaki 1-2 sn'lik fark zaman aşımına kadar çubuğu yanıltmasın)
        if valid_position:
            self.position = float(t)
            if not self._seeking:
                self._update_time_ui()

    def _on_position(self, v):
        if "load" not in self._t:
            return
        if "file" in self._t and "frame" not in self._t and self.backend.prop("core-idle", True) is False:
            self._mark("frame")   # oynatma gerçekten ilerlemeye başladı (ilk konum olayı değil)
            self._report_open()
        if self._seek_target is not None:
            # time-pos, ilk kare gelmeden de hedefi gösterebilir.
            if self._seek_timer.isActive():
                return
            # Arama yeni yapıldı: mpv hedefe yaklaşana kadar eski konumları yok say (çubuk geri zıplamasın)
            if abs(v - self._seek_target) <= SEEK_TOLERANCE:
                self._seek_target = None   # hedefe ulaşıldı, normal takibe geç
            elif time.monotonic() < self._seek_until or (
                    time.monotonic() < self._seek_until + SEEK_BUSY_EXTRA and self._mpv_busy()):
                return                     # arama / tamponlama sürüyor, eski konumu yok say
            else:
                self._seek_target = None   # zaman aşımı doldu
        self.position = v
        if not self._seeking:
            self._update_time_ui()

    def _on_duration(self, d):
        if "load" not in self._t:
            return
        self.duration = d
        self._update_time_ui()
        if self._pending_osd:
            self.backend.osd(self._pending_osd, 2500)
            self._pending_osd = None

    def _on_state(self, s):
        self.state = s
        self._refresh_play_icon()
        if s == "playing" and "file" in self._t:
            self.backend.message(None)
        elif s == "paused":
            self._clear_seek()
            self._save_resume()

    def _on_ended(self):
        self._clear_seek()
        if "load" not in self._t:
            return
        if "file" not in self._t:
            self._confirm_tracks(final=True)
            if "file" not in self._t:
                return
        # Akış erken bittiyse (bağlantı koptu / adresin süresi doldu) videoyu bitmiş sayma:
        # yeni adresle kaldığı yerden sürdür.
        if self._resolved_active and self.duration > 0 and self.position < self.duration - 3:
            self._playback_failed("Akış beklenmedik şekilde bitti")
            return
        self.store.resume_set(self.source or "", self.duration, self.duration)  # bitti: kaydı sil
        if not self.cfg.get("auto_next"):
            return
        if self.order.repeat != "one" and self._play_forward():
            return
        nxt, queued = self._take_next(auto=True)
        if nxt:
            self.open_source(nxt, add=False, resume=False, record=False, queued=queued)

    def _on_title(self, title):
        if "load" not in self._t:
            return
        self._set_title(title)
        row = self._find_row(self.source) if self.source else -1
        if row >= 0 and resolver.is_url(self.source):
            self.playlist.item(row).setText(title)

    def _recover(self, reason, *, target=None):
        """Kopan akışı yenile. YouTube açılışında ayrı adresler yerine tek akış dene."""
        if not self._resolved_active or not self.source or self._recoveries >= 3:
            return False
        initial = "file" not in self._t
        resume_at = self._pending_start if initial else max(0.0, self.position - 2)
        if target is not None:
            resume_at = target
        combined = initial and expects_video(self.source) and not self._combined
        external = (initial and not combined) or self._recoveries >= 2
        self.streams.invalidate(self.source)
        if external and not shutil.which("yt-dlp"):
            return False
        self._recoveries += 1
        self._combined |= combined
        self.status(f"{reason} — bağlantı yenileniyor…")
        self._start(self.source, resume_at, external=external)
        return True

    def _open_timed_out(self):
        self._playback_failed("Bağlantı zaman aşımına uğradı.")

    def _on_error(self, msg):
        self._playback_failed(_friendly_error(msg))

    def _playback_failed(self, reason):
        if not self.source or not self._t or self._recover(reason):
            return
        initial = "file" not in self._t
        self._stop()
        self.backend.message(reason)
        if self.kind != media.VIDEO:
            self._apply_mode(media.VIDEO)
        if initial:
            in_list = self._find_row(self.source) >= 0
            if self.queue_list.count() or self.playlist.count() > (1 if in_list else 0):
                self._skip_invalid(self.source, reason)
                return
        self.status(reason, 10000, "error")

    def _on_mouse(self, name):
        """Video penceresindeki fare olayları (mpv'den gelir). Hareketler Tercihler > Hareketler'den ayarlanır."""
        self._reclaim_focus()
        if name == "click":
            if self.kind == media.IMAGE and self.state != "idle":
                self._start_pan()                         # görselde basılı tutup sürükle
                return
            if not self.cfg.get("click_play"):
                return
            if self._double_click_actions():
                self._click_timer.start(CLICK_DELAY_MS)   # çift tıklama gelirse bu iptal edilir
            else:
                self._toggle_play()                        # çift tıklama kapalı: bekleme yok
        elif name == "dblclick":
            self._click_timer.stop()                       # çift tıklamanın ilk tıklaması oynat/duraklat yapmasın
            self._on_double_click()
        elif name == "mid":
            self._toggle_mute()
        elif name in ("wheel_up", "wheel_down") and self.kind == media.IMAGE:
            self._zoom_step(1 if name == "wheel_up" else -1)
        elif name in ("wheel_up", "wheel_down") and self.cfg.get("wheel_volume"):
            step = WHEEL_STEP if name == "wheel_up" else -WHEEL_STEP
            self.vol.setValue(max(0, min(MAX_VOLUME, self.vol.value() + step)))

    def _start_mouse_hook(self):
        if self._mouse_hook_tried:
            return
        self._mouse_hook_tried = True
        hook = VideoMouseHook(self._mouse_accept, DOUBLE_CLICK_MS / 1000.0, self)
        if hook.start():
            hook.action.connect(self._on_mouse, Qt.QueuedConnection)
            self._mouse_hook = hook

    def _on_mpv_mouse(self, name):
        """mpv'nin kendi tuş bağlamalarından gelen olay (ana pencerede yalnız fare kancası yoksa kullanılır)."""
        if self.mini.isVisible():       # mini penceredeki video: çift tıklama ana pencereye döner
            if name == "dblclick":
                self.mini.restore()
            return
        if self._mouse_hook is None:
            self._on_mouse(name)

    def _mouse_accept(self, kind, x, y):
        """Fare kancası sörgüleyicisi (ana iş parçacığında çalışır; (x, y) ekran pikseli).
        click: yalnızca video alanındaki tıklamalar. wheel: oynatıcı penceresinin her yeri (tam ekranda yüzen
        kontrol paneli dahil) — kendi tekerlek davranışı olan ses/ilerleme çubuğu, hız kutusu ve liste hariç."""
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            return False
        root = root_hwnd_at(x, y)
        main = int(self.winId())
        pos = QCursor.pos()
        if kind == "click":
            return root == main and not self._over_hud(pos) and self.video.rect().contains(self.video.mapFromGlobal(pos))
        floating = int(self._hud.winId()) if (self._hud is not None and self._hud.isVisible()) else 0
        if root != main and not (floating and root == floating):
            return False
        w = QApplication.widgetAt(pos)
        own_wheel = (self.vol, self.seek, self.speed_combo, self.playlist_panel, self.clip_panel)
        while w is not None:
            if w in own_wheel:
                return False
            w = w.parentWidget()
        return True

    def _double_click_actions(self):
        return bool(self.cfg.get("dbl_fullscreen") or self.cfg.get("dbl_seek"))

    def _click_zone(self):
        """İmlecin video alanındaki bölgesi: 'left' | 'center' | 'right'."""
        x = self.video.mapFromGlobal(QCursor.pos()).x()
        w = max(1, self.video.width())
        if x < w * SIDE_ZONE:
            return "left"
        if x > w * (1 - SIDE_ZONE):
            return "right"
        return "center"

    def _on_double_click(self):
        zone = self._click_zone()
        if zone != "center" and self.cfg.get("dbl_seek"):
            self._seek_step(-1 if zone == "left" else 1)
        elif self.cfg.get("dbl_fullscreen"):
            self._toggle_fullscreen()

    def _reclaim_focus(self):
        """Windows'ta video penceresine tıklayınca klavye odağı ona geçer; kısayollar çalışsın diye geri al."""
        if sys.platform.startswith("win"):
            try:
                ctypes.windll.user32.SetFocus(int(self.winId()))
            except Exception:
                pass

    # ------------------------------------------------------------------ altyazı
    def _refresh_sub_icon(self):
        on = self.backend.sub_visible()
        self.btn_sub.setIcon(icon("cc" if on else "cc_off", self._text_color if on else self._muted_color))

    def _set_sub_track(self, track_id):
        self.backend.set_subtitle_track(track_id)
        self.backend.osd("Altyazı kapalı" if not track_id else f"Altyazı parçası: {track_id}")
        self._refresh_sub_icon()

    def _toggle_sub(self, *_):
        new = not self.backend.sub_visible()
        self.backend.set_sub_visible(new)
        self.backend.osd("Altyazı: açık" if new else "Altyazı: kapalı")
        self._refresh_sub_icon()

    def _cycle_sub(self):
        tracks = self.backend.subtitle_tracks()
        if not tracks:
            self.backend.osd("Gömülü altyazı yok")
            return
        ids = [0] + [t["id"] for t in tracks]
        cur = next((t["id"] for t in tracks if t["selected"]), 0)
        nxt = ids[(ids.index(cur) + 1) % len(ids)]
        self.backend.set_subtitle_track(nxt)
        label = "kapalı" if not nxt else subtitles.track_label(next(t for t in tracks if t["id"] == nxt))
        self.backend.osd(f"Altyazı: {label}")
        self._refresh_sub_icon()

    def _open_sub_delay(self):
        if not self.sub_panel.isVisible():
            self.sub_panel.toggle()

    def _sub_delay(self, delta):
        if delta == 0:
            self.backend.set_sub_delay(0.0)
            self.backend.osd("Altyazı gecikmesi sıfırlandı")
            self.sub_panel.refresh()
            return
        cur = round(self.backend.sub_delay() + delta, 2)
        self.backend.set_sub_delay(cur)
        self.backend.osd(f"Altyazı gecikmesi: {cur:+.1f} sn")
        self.sub_panel.refresh()

    def _load_subtitle(self, path=None):
        if not self.source:
            self.status("Önce bir video aç.", 4000)
            return
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Altyazı seç", "", SUB_FILTER)
        if path:
            ok = self.backend.add_subtitle(path)
            if ok:
                name = os.path.basename(path)
                self.status(f"Altyazı yüklendi: {name}", 5000)
                self.backend.osd(f"Altyazı: {name}")
                self._refresh_sub_icon()
            else:
                self.status("Altyazı yüklenemedi.", 5000, "error")

    # ------------------------------------------------------- Oto Çeviri (altyazıyı dosya olarak al → çevir → .srt ekle)
    # Bitmap altyazılar (PGS, VobSub, DVB…) OCR gerektirir: çevrilemez, aday sayılmaz
    BITMAP_SUB_CODECS = ("pgs", "dvd_sub", "dvdsub", "dvb_sub", "dvbsub", "xsub", "dvb_teletext", "vobsub")

    def _is_translation_track(self, t):
        return (t.get("title") or "").startswith("Çeviri (")

    def _is_text_track(self, t):
        codec = (t.get("codec") or "").lower()
        return not any(k in codec for k in self.BITMAP_SUB_CODECS)

    def _request_translation(self, lang):
        if not self.source or "file" not in self._t:
            self.status("Önce bir video aç.", 4000)
            return
        mode = self.cfg.get("auto_translate")
        has_subtitle = bool(self._pick_sub_track(lang))
        use_audio = mode == "always" or (mode == "fallback" and not has_subtitle)
        if use_audio and not any(t["selected"] for t in self.backend.tracks("audio")):
            self.status("Seçili ses parçası bulunamadı.", 5000, "warn")
            return

        missing = []
        if not self.model_service.installed("nllb"):
            missing.append("NLLB-200")
        choice = self.cfg.get("stt_model")
        if use_audio and not installed_model(choice):
            missing.append("Whisper base veya small" if choice == "auto" else f"Whisper {choice}")
        if missing:
            QMessageBox.information(self, "Oto Çeviri",
                                    "Önce Tercihler → Çeviri bölümünden şu modelleri indirmelisiniz:\n"
                                    + "\n".join(missing))
            return
        if use_audio:
            self._choose_audio_translation(lang)
        else:
            self._cancel_translation()
            self._translate_subtitles(lang)

    def _choose_audio_translation(self, lang):
        mode = self.cfg.get("stt_mode")
        can_live = (math.isfinite(self.duration) and self.duration > 0
                    and self.backend.prop("seekable", False))
        if mode == "full":
            self._translate_audio(lang)
            return
        if mode == "live":
            if can_live:
                self._translate_audio(lang, live=True)
            else:
                self.status("Canlı çeviri için sarılabilir bir video gerekir. Modu Tercihler → Çeviri'den değiştirebilirsin.",
                            5000, "warn")
            return

        source, timing = self.source, self._t
        box = QMessageBox(QMessageBox.Question, "Sesten çeviri", "Video sesi nasıl çevrilsin?",
                          QMessageBox.Cancel, self)
        full = box.addButton("Tüm videoyu çevir", QMessageBox.AcceptRole)
        live = box.addButton("Oynarken canlı çevir", QMessageBox.ActionRole)
        live.setEnabled(can_live)
        if not live.isEnabled():
            box.setInformativeText("Canlı çeviri için ileri ve geri sarılabilen bir video gerekir.")
        box.exec()
        selected = box.clickedButton()
        if selected == live:
            answer = QMessageBox.warning(
                self, "Canlı ses çevirisi",
                "Arka planda ek güç tüketir. Kasma veya donma olursa Oto Çeviri menüsünden canlı çeviriyi durdur. "
                "İlk altyazı, ilk ses parçası hazır olduğunda görünür.\n\n"
                "Bu ayarı Tercihler → Çeviri bölümünden değiştirebilirsin.",
                QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel)
            if answer != QMessageBox.Ok:
                return
        elif selected == full:
            QMessageBox.information(self, "Sesten çeviri",
                                    "Altyazı, tüm video işlendiğinde görünür.\n\n"
                                    "Bu ayarı Tercihler → Çeviri bölümünden değiştirebilirsin.")
        else:
            return
        self.cfg.set("stt_mode", "live" if selected == live else "full")
        if self.source == source and self._t is timing:
            self._translate_audio(lang, live=selected == live)

    def _translate_audio(self, lang, *, live=False):
        if not self.source:
            self.status("Önce bir video aç.", 4000)
            return
        audio = next((t for t in self.backend.tracks("audio") if t["selected"]), None)
        if not audio:
            self.status("Seçili ses parçası bulunamadı.", 5000, "warn")
            return
        stream = self.backend.prop("stream-open-filename") or self.backend.prop("path") or self.source
        external = audio["external_filename"] if audio["external"] else None
        if audio.get("external") and not external:
            self.status("Harici ses kaynağı bulunamadı.", 5000, "warn")
            return
        self._cancel_translation()
        self._tr_video = self.source
        self._tr_pct = 0
        args = (external or stream, lang, self.backend.http_headers(),
                None if external else audio.get("ff_index"), self.duration, self.cfg.get("stt_model"))
        if live:
            self.sub_service.start_live(*args, position=self.position)
            self.status("Canlı altyazı yükleniyor…", persistent=True)
            self._live_timer.start()
            self._update_live_translation()
        else:
            self.sub_service.start_stt(*args)

    def _update_live_translation(self):
        self.sub_service.update_live(self.position, self.state == "playing")

    def _on_live_subtitle(self, path, lang):
        if not self._tr_video or self.source != self._tr_video:
            return
        first = self._live_sub_id is None
        if first:
            previous_sid = next((t["id"] for t in self.backend.subtitle_tracks() if t["selected"]), 0)
            self._live_previous_sub = previous_sid, self.backend.sub_visible()
            name = TR_TARGETS[lang][0]
            title = f"Çeviri ({name}) · Canlı"
            if self.backend.add_subtitle(path, title, lang):
                self._live_sub_id = next(
                    (t["id"] for t in self.backend.subtitle_tracks() if t["title"] == title), None)
            ok = self._live_sub_id is not None
        else:
            ok = self.backend.command("sub-reload", self._live_sub_id)
        if not ok:
            self._cancel_translation()
            self.status("Canlı altyazı yüklenemedi.", 5000, "error")
            return
        self.btn_sub.setToolTip("Canlı çeviri etkin")
        self._refresh_sub_icon()
        if first:
            self.status("Canlı altyazı yüklendi.", 2500, replaces="Canlı altyazı yükleniyor…")

    def _pick_sub_track(self, target_lang):
        """Çevrilecek altyazı parçası: seçili olan -> İngilizce -> ilk harici -> ilk metin tabanlı parça.
        Daha önce üretilmiş çeviri parçaları, bitmap altyazılar ve (başka parça varsa) hedef dildeki parça atlanır.
        Hiç seçili parça yoksa mevcut akışlardan en mantıklısını (İngilizce varsa onu, yoksa ilk metin akışını) seçer."""
        all_sub = self.backend.subtitle_tracks()
        tracks = [t for t in all_sub
                  if not self._is_translation_track(t) and self._is_text_track(t)]
        if not tracks:
            return None
        tgt = TR_TARGETS[target_lang][1]
        others = [t for t in tracks if ISO_TO_NLLB.get((t["lang"] or "").lower()) != tgt] or tracks

        # 1. Kullanıcının o an seçili tuttuğu altyazı
        selected = next((t for t in others if t["selected"]), None)
        if selected:
            return selected

        # 2. Seçili yoksa: İngilizce parça (forced olmayan ve harici olan öncelikli)
        english = [t for t in others if (t["lang"] or "").lower() in ("en", "eng")]
        if english:
            return sorted(english, key=lambda t: (t["forced"], not t["external"]))[0]

        # 3. Harici (Stremio'nun / web'in attığı) altyazı, 4. ilk metin tabanlı parça
        pool = [t for t in others if not t["forced"]] or others
        return next((t for t in pool if t["external"]), pool[0])

    def _translate_subtitles(self, lang):
        """Oto Çeviri (yerel dosya ve HTTP/HTTPS akışları için ortak).

        Kaynak altyazı bulma öncelik sırası:
          1. mpv track listesinde seçili metin tabanlı altyazı (harici URL ise indir, gömülüyse ffmpeg)
          2. Seçili yoksa: İngilizce / ilk metin tabanlı parça (otomatik seçim + mpv'ye bildir)
          3. mpv'de hiç track yoksa: mpv'nin current-tracks property'sinden URL al
          4. Hâlâ bulunamazsa: tüm harici altyazı URL listesinden ilkini al
          5. Son çare: ffprobe ile video üzerinden gömülü akış tara
        """
        if not self.source:
            self.status("Önce bir video aç.", 4000)
            return
        self._tr_video = self.source
        self._tr_pct = 0
        stream = self.backend.prop("stream-open-filename") or self.backend.prop("path") or self.source
        headers = self.backend.http_headers()
        track = self._pick_sub_track(lang)
        sub_src, sub_lang, ff_index = None, "", None

        if track:
            sub_lang = track.get("lang") or ""
            if not track["selected"]:
                # Altyazı seçili değildi: en mantıklısını biz seçelim ve mpv'ye bildir
                self.backend.set_subtitle_track(track["id"])
                self._refresh_sub_icon()

            ext = track.get("external_filename") or ""

            # Harici altyazı URL'sini daha geniş bir dizi kuralla yakala:
            # http/https, file:// şeması veya erişilebilir yerel dosya yolu
            if track.get("external"):
                if not ext:
                    # mpv track listesinde external_filename boş: current-tracks prop'unu dene
                    ext = self.backend.current_sub_filename()
                # file:// şemasını yerel yola çevir
                if ext.lower().startswith("file://"):
                    from urllib.request import url2pathname
                    from urllib.parse import urlparse as _urlparse
                    ext = url2pathname(_urlparse(ext).path)
                # Kullanılabilir bir kaynak mı?
                usable = (ext.lower().startswith(("http://", "https://"))
                          or (ext and os.path.isfile(ext)))
                if usable:
                    sub_src = ext
                else:
                    # external_filename kullanılamıyor: ff_index ile gömülü dene
                    ff_index = track.get("ff_index")
            else:
                ff_index = track.get("ff_index")

            label = _short_label(subtitles.track_label(track))
            print(f"[Çeviri] track={track['id']} external={track.get('external')} "
                  f"ext='{track.get('external_filename', '')}' sub_src='{sub_src}' "
                  f"ff_index={ff_index}", flush=True)
            if sub_src:
                self.status(f"Harici altyazı bulundu, indiriliyor: {label}")
            else:
                self.status(f"Gömülü altyazı çıkarılıyor: {label}")

        else:
            # mpv track listesinde metin tabanlı altyazı bulunamadı.
            cur_fn = self.backend.current_sub_filename()
            if cur_fn:
                sub_src = cur_fn
                print(f"[Çeviri] track=None, current-tracks/sub/external-filename='{cur_fn}'", flush=True)
                self.status("Aktif altyazı URL'si alındı, indiriliyor…")
            else:
                all_fns = self.backend.all_sub_filenames()
                print(f"[Çeviri] track=None, all_sub_filenames={all_fns}", flush=True)
                if all_fns:
                    sub_src = all_fns[0]
                    self.status("Altyazı bulundu (listeden), indiriliyor…")
                else:
                    # Videoda sadece resim/grafik tabanlı (PGS/VobSub) altyazı mı var kontrol et
                    all_sub = self.backend.subtitle_tracks()
                    bitmap_tracks = [t for t in all_sub if any(k in (t.get("codec") or "").lower() for k in self.BITMAP_SUB_CODECS)]
                    if bitmap_tracks and not any(self._is_text_track(t) for t in all_sub):
                        c_name = bitmap_tracks[0].get("codec", "PGS/Bitmap")
                        t_title = bitmap_tracks[0].get("title", "")
                        label = f"{t_title} ({c_name})" if t_title else c_name
                        self.status(
                            f"Videodaki altyazı ({label}) metin değil grafik/resim (PGS) tabanlıdır. "
                            f"NLLB-200 çevirisi için metin (SRT) gerekir. Lütfen bir .srt dosyasını pencereye sürükleyip bırakın.",
                            12000,
                            "error"
                        )
                        return
                    # Son çare: ffprobe doğrudan video üzerinden tara
                    self.status("Altyazı akışları taranıyor (ffprobe)…")

        self.status(TR_WAIT_MSG, 5000)
        self.sub_service.start(stream, lang, sub_src=sub_src, headers=headers,
                               sub_lang=sub_lang, sub_index=ff_index, position=self.position)

    def _cancel_translation(self):
        self.toast.dismiss_message("Canlı altyazı yükleniyor…", TR_WAIT_MSG)
        self._tr_video = None
        if self._partial_sub_id is not None:     # yarım kalan çeviriyi listeden kaldır
            self.backend.command("sub-remove", self._partial_sub_id)
            self._partial_sub_id = None
            self._refresh_sub_icon()
        self._live_timer.stop()
        if self._live_sub_id is not None:
            selected = any(t["id"] == self._live_sub_id and t["selected"]
                           for t in self.backend.subtitle_tracks())
            self.backend.command("sub-remove", self._live_sub_id)
            if selected:
                previous_sid, previous_visible = self._live_previous_sub
                self.backend.set_subtitle_track(previous_sid)
                self.backend.set_sub_visible(previous_visible)
            self._live_sub_id = self._live_previous_sub = None
            self._refresh_sub_icon()
        self.sub_service.cancel_and_cleanup()
        self.btn_sub.setToolTip("Altyazı")

    def _on_tr_progress(self, pct, msg):
        self._tr_pct = pct
        if self._tr_video:
            label = "Canlı çeviri" if self.sub_service.live else "Oto Çeviri"
            self.btn_sub.setToolTip(f"{label} · %{pct}\n{msg}")

    def _show_translation_track(self, path, lang):
        """Çeviri dosyasını ekler; zaten ekliyse yeniden okutur."""
        title = f"Çeviri ({TR_TARGETS.get(lang, (lang.upper(),))[0]})"
        if self._partial_sub_id is None:
            ok = self.backend.add_subtitle(path, title, lang)
        else:
            ok = self.backend.command("sub-reload", self._partial_sub_id)
        if ok:   # yeniden okuma parça numarasını değiştirebilir
            ids = [t["id"] for t in self.backend.subtitle_tracks() if t["title"] == title]
            self._partial_sub_id = ids[-1] if ids else None
        self._refresh_sub_icon()
        return ok

    def _on_tr_partial(self, path, lang):
        if self._tr_video and self._tr_video == self.source and os.path.exists(path):
            self._show_translation_track(path, lang)

    def _on_tr_ready(self, path, lang):
        print(f"[Çeviri UI Tamamlandı] Altyazı hazır: {path} (Dil: {lang})", flush=True)
        # video bu sırada değişmiş ya da geçici dosya silinmiş olabilir
        if not self._tr_video or self._tr_video != self.source or not os.path.exists(path):
            return
        ok = self._show_translation_track(path, lang)
        self._partial_sub_id = None              # tamamlandı: iptalde artık kaldırılmaz
        self.btn_sub.setToolTip("Altyazı")
        self.status("Çeviri altyazısı yüklendi." if ok else "Çeviri altyazısı yüklenemedi.",
                    4000, "info" if ok else "error", replaces=TR_WAIT_MSG)
        self._refresh_sub_icon()

    def _on_tr_failed(self, msg):
        print(f"[Çeviri UI Hata] {msg}", flush=True)
        if self._tr_video:
            self._cancel_translation()
            self.btn_sub.setToolTip(msg)
            self.status(msg, 10000, "error")

    def _on_model_ready(self):
        self.status("Model indirildi.", 5000)

    def _on_model_failed(self, msg):
        self.status(msg, 10000, "error")

    # ------------------------------------------------- ses / görüntü / oynatma ekstraları
    def _set_audio_track(self, track_id):
        self.backend.set_prop("aid", int(track_id))
        self.backend.osd(f"Ses parçası: {track_id}")

    def _cycle_audio(self):
        tracks = self.backend.tracks("audio")
        if len(tracks) < 2:
            self.backend.osd("Tek ses parçası var")
            return
        ids = [t["id"] for t in tracks]
        cur = next((t["id"] for t in tracks if t["selected"]), ids[0])
        nxt = ids[(ids.index(cur) + 1) % len(ids)]
        self.backend.set_prop("aid", int(nxt))
        self.backend.osd("Ses: " + subtitles.track_label(next(t for t in tracks if t["id"] == nxt)))

    def _audio_delay(self, delta):
        if delta == 0:
            self.backend.set_prop("audio-delay", 0.0)
            self.backend.osd("Ses gecikmesi sıfırlandı")
            return
        cur = round(float(self.backend.prop("audio-delay", 0.0) or 0.0) + delta, 2)
        self.backend.set_prop("audio-delay", cur)
        self.backend.osd(f"Ses gecikmesi: {cur * 1000:+.0f} ms")

    def _toggle_norm(self):
        self.cfg.set("audio_norm", not self.cfg.get("audio_norm"))
        self._apply_norm()
        self.backend.osd("Ses dengeleme: " + ("açık" if self.cfg.get("audio_norm") else "kapalı"))

    def _set_aspect(self, val):
        self._aspect = val
        self.backend.set_prop("video-aspect-override", val)
        self.backend.osd("En/boy oranı: " + ("otomatik" if val == "-1" else val))

    def _rotate(self):
        self._rot = (self._rot + 90) % 360
        self.backend.set_prop("video-rotate", self._rot)
        self.backend.osd(f"Döndür: {self._rot}°")

    def _toggle_fill(self):
        self._fill = not self._fill
        self.backend.set_prop("panscan", 1.0 if self._fill else 0.0)
        self.backend.osd("Ekranı doldur: " + ("açık" if self._fill else "kapalı"))

    def _open_adjust(self):
        if self._adjust_dlg is None or not self._adjust_dlg.isVisible():
            self._adjust_dlg = AdjustDialog(self, self.backend)
        self._adjust_dlg.show()
        self._adjust_dlg.raise_()

    def _open_info(self):
        if self._info_dlg is None or not self._info_dlg.isVisible():
            self._info_dlg = InfoDialog(
                self, self.backend,
                extra=lambda: [("Son açılış süresi", self.last_open_report)] if self.last_open_report else [])
        self._info_dlg.show()
        self._info_dlg.raise_()

    def _ab_loop(self):
        self.backend.command("ab-loop")
        a, b = self.backend.prop("ab-loop-a"), self.backend.prop("ab-loop-b")
        num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
        if num(a) and num(b):
            msg = f"A-B döngüsü: {fmt(a)} → {fmt(b)}"
        elif num(a):
            msg = f"A noktası: {fmt(a)}  (B için tekrar bas)"
        else:
            msg = "A-B döngüsü kapalı"
        self.backend.osd(msg, 2000)

    def _frame_step(self, forward):
        self.backend.command("frame-step" if forward else "frame-back-step")

    def _set_chapter(self, n):
        self.backend.set_prop("chapter", int(n))

    def _step_speed(self, direction):
        i = min(range(len(SPEEDS)), key=lambda k: abs(SPEEDS[k] - self.speed))
        i = max(0, min(len(SPEEDS) - 1, i + direction))
        self.speed_combo.setCurrentIndex(i)

    def _reset_speed(self):
        self.speed_combo.setCurrentIndex(SPEEDS.index(1.0))

    def _screenshot(self):
        if self.state == "idle":
            return
        self.backend.command("screenshot")
        self.status(f"Ekran görüntüsü kaydedildi: {getattr(self.backend, 'screenshot_dir', '')}", 4000)

    def _toggle_on_top(self):
        self._on_top = not self._on_top
        try:
            if sys.platform.startswith("win"):
                # pencereyi yeniden oluşturmadan (mpv penceresi bozulmasın diye) doğrudan sistem çağrısı
                ctypes.windll.user32.SetWindowPos(int(self.winId()), -1 if self._on_top else -2, 0, 0, 0, 0, 0x13)
            else:
                h = self.windowHandle()
                if h:
                    h.setFlag(Qt.WindowStaysOnTopHint, self._on_top)
        except Exception:
            pass
        self.backend.osd("Her zaman üstte: " + ("açık" if self._on_top else "kapalı"))

    # ------------------------------------------------------------------ zaman çubuğu / kontroller
    def _toggle_remaining(self):
        self._remaining = not self._remaining
        self._update_time_ui()

    def _update_time_ui(self):
        # Etiket genişliği sabit: rakamlar değiştikçe çubuk daralıp genişlemesin (titreme)
        widest = re.sub(r"\d", "8", "-" + fmt(self.duration))
        self.lbl_pos.ensurePolished()
        width = self.lbl_pos.fontMetrics().horizontalAdvance(widest) + 4
        if self.lbl_pos.minimumWidth() != width or self.lbl_pos.maximumWidth() != width:
            self.lbl_pos.setFixedWidth(width)
            self.lbl_dur.setFixedWidth(width)
            self.lbl_hover.setFixedWidth(width + self.lbl_hover.fontMetrics().horizontalAdvance("→ "))
        if not self._seeking:   # sürüklerken soldaki süre imlecin hedefini gösterir: ezme
            self.lbl_pos.setText(fmt(self.position))
        if self._remaining and self.duration > 0:
            self.lbl_dur.setText("-" + fmt(self.duration - self.position))
        else:
            self.lbl_dur.setText(fmt(self.duration))
        self.seek.setEnabled(self.duration > 0)  # canlı yayın / henüz yüklenmedi: çubuk kapalı
        if not self._seeking:
            val = int(self.position / self.duration * SEEK_RANGE) if self.duration > 0 else 0
            self.seek.setValue(max(0, min(SEEK_RANGE, val)))

    def _do_seek(self, t, fast=None):
        """fast=None: online videoda otomatik keyframe, yerelde tam kare (hr-seek)."""
        self._clear_seek()
        t = max(0.0, min(self.duration or t, t)) if self.duration > 0 else max(0.0, t)
        online = self._is_online()
        if fast is None:
            fast = online
        self._seek_t0 = time.monotonic()
        self._seek_target = t
        self._seek_fast = fast
        self._seek_until = self._seek_t0 + (SEEK_HOLD_NET if online else SEEK_HOLD)
        self.position = t
        if online and self.state == "playing" and "file" in self._t:
            self._seek_timer.start(SEEK_CHECK_MS)
        self.backend.seek(t, fast=fast, exact=not fast)
        if not self._seeking:
            self._update_time_ui()

    def _clear_seek(self):
        self._seek_timer.stop()
        self._wd_timer.stop()
        self._seek_t0 = 0.0
        self._seek_target = None
        if self._seek_notice:
            self.toast.dismiss_message(self._seek_notice)
            if self._status_text == self._seek_notice:
                self._status_text = ""
            self._seek_notice = None

    def _check_seek(self):
        """Sadece geciken çevrimiçi aramalarda çalışır. Yeni arama eski denemeyi iptal eder."""
        target = self._seek_target
        if (target is None or self._seeking or self.state != "playing" or "file" not in self._t
                or self.backend.prop("pause", False)):
            self._clear_seek()
            return
        if not self._mpv_busy() and not self.backend.prop("core-idle", False):
            # Yeniden başlama olayı gecikmiş veya tamponlama sırasında gelmiş olabilir.
            self._on_playback_restart()
            if self._seek_target is None:
                return
        if time.monotonic() - self._seek_t0 < SEEK_TIMEOUT:
            if self._seek_notice is None:
                self._seek_notice = f"{fmt(target)} konumu yükleniyor…"
                self.status(self._seek_notice, persistent=True)
            return
        self._clear_seek()
        reason = "Seçilen konum yüklenemedi."
        if (self._resolved_active and self._last_resolved and not self._last_resolved.live
                and self._recover(reason, target=target)):
            print(f"[seek] {fmt(target)} için bağlantı yenileniyor", flush=True)
            return
        self.status(reason, 5000, "error")

    def _is_online(self):
        return bool(self.source) and resolver.is_url(self.source)

    def _mpv_busy(self):
        b = self.backend
        return bool(b.prop("seeking", False)) or bool(b.prop("paused-for-cache", False))

    def _arm_audio_watchdog(self, reset=True):
        if not self._is_online():
            return
        if reset:
            self._wd_tries = 0
        self._wd_ref = None
        self._wd_timer.start(WD_FIRST_MS)

    def _audio_watchdog(self):
        """Online videoda (video ve ses ayrı bağlantılardan gelir) arama sonrası görüntü ilerliyor ama
        ses ilerlemiyorsa, mpv'ye aynı konuma yeniden arama yaptırıp iki akışı tekrar eşitler."""
        b = self.backend
        if self.state != "playing" or not b.tracks("audio") or self._mpv_busy():
            self._wd_ref = None   # arama / tamponlama sürüyor: sesi suçlama, yeniden arama yapma
            return
        apts, tpos = b.prop("audio-pts"), b.prop("time-pos")
        if not isinstance(tpos, (int, float)) or not isinstance(apts, (int, float)):
            # Ses veya görüntü konumu henüz sayısal olarak hazır değilse araya girme
            return
        if self._wd_ref is None:            # ilk ölçüm
            self._wd_ref = (apts, tpos)
            self._wd_timer.start(WD_CHECK_MS)
            return
        a0, t0 = self._wd_ref               # ikinci ölçüm: kısa süre sonra karşılaştır
        self._wd_ref = None
        video_moved = tpos - t0 > 1.2
        audio_moved = apts - a0 > 0.3
        if video_moved and not audio_moved and self._wd_tries < 1:
            self._wd_tries += 1
            print(f"[watchdog] video ilerledi ({t0:.1f}->{tpos:.1f}) ama ses takildi ({a0:.1f}->{apts:.1f}), eşitleniyor…", flush=True)
            b.seek(max(0.0, tpos - 0.5), fast=True)   # keyframe: tam kare arıyla yeniden 2-3 sn donma olmasın
            self._wd_timer.start(WD_FIRST_MS)

    def _on_seek_hover(self, frac, global_pos):
        if self.duration > 0:
            text = "→ " + fmt(frac * self.duration)
            if text != self.lbl_hover.text():
                self.lbl_hover.setText(text)

    def _on_seek_pressed(self):
        self._clear_seek()
        self._seeking = True
        self.lbl_hover.clear()
        # yerelde sürüklerken duraklat: hem ses cızırtısı olmaz hem de sona yaklaşınca sonraki videoya atlanmaz
        self._scrub_resume = not self._is_online() and self.state == "playing"
        if self._scrub_resume:
            self.backend.pause()

    def _on_seek_moved(self, val):
        if self.duration <= 0:
            return
        t = val / SEEK_RANGE * self.duration
        self.lbl_pos.setText(fmt(t))
        if self._is_online():
            return                                   # online: her arama ağ isteği; yalnızca bırakınca aranır
        self.backend.scrub(max(0.0, min(t, self.duration - 1.0)))   # beklemez; arama ayrı thread'de

    def _on_seek_released(self):
        self.backend.scrub_end()
        self._seeking = False
        if self.duration > 0:
            fast = self._is_online() or self.duration >= LONG_VIDEO_SECS
            self._do_seek(self.seek.value() / SEEK_RANGE * self.duration, fast=fast)
        if self._scrub_resume:
            self._scrub_resume = False
            self.backend.play()

    def _refresh_seek_tips(self):
        seconds = self.cfg.get("dbl_seek_secs")
        self.btn_back.setToolTip(f"{seconds} sn geri (←)")
        self.btn_fwd.setToolTip(f"{seconds} sn ileri (→)")

    def _seek_step(self, direction):
        if self.kind == media.IMAGE:          # görselde ok tuşları: önceki / sonraki
            self._prev() if direction < 0 else self._next()
            return
        seconds = self.cfg.get("dbl_seek_secs")
        arrow = "«" if direction < 0 else "»"
        self._seek_rel(direction * seconds, f"{arrow} {seconds} sn")

    def _seek_rel(self, delta, label=None):
        if self.duration > 0:
            base = self._seek_target if self._seek_target is not None else self.position
            self._do_seek(base + delta, fast=False)
            location = f"{fmt(self.position)} / {fmt(self.duration)}"
            self.backend.osd(f"{label}   {location}" if label else location)

    def _refresh_play_icon(self):
        kind = "pause" if self.state == "playing" else "play"
        old = getattr(self, "_play_kind", None)
        self._play_kind = kind
        animate = old not in (None, kind) and effects.enabled(self.cfg, "fx_button_anim")
        effects.swap_icon(self.btn_play, icon(old or kind, self._on_accent), icon(kind, self._on_accent),
                          effects.duration(self.cfg, 280) if animate else 0)

    def _refresh_mute_icon(self):
        kind = "mute" if (self.muted or self.volume == 0) else "volume"
        self.btn_mute.setIcon(icon(kind, self._text_color))

    def _toggle_play(self):
        if self.kind == media.IMAGE and self.state != "idle":
            return
        if self.state == "idle" and self.source:
            if not self._pending_stream:
                self.open_source(self.source, add=False, resume=False, record=False, queued=self._from_queue)
        else:
            self.backend.toggle_pause()

    def _stop(self):
        self._save_resume()
        self._clear_seek()
        self._pending_stream = None
        self._pending_osd = None
        self._open_timer.stop()
        self._track_timer.stop()
        self._t = {}
        self._resolved_active = False
        self._last_resolved = None
        self.backend.stop()
        self.video.set_audio(None)
        self.backend.message(None)
        self.status("")
        self.position = self.duration = 0.0
        self._update_time_ui()

    def _on_speed(self):
        self.speed = self.speed_combo.currentData()
        self.backend.set_speed(self.speed)
        self.backend.osd(f"Hız: {self.speed:g}×")

    def _set_volume(self, v):
        self.volume = v
        if self.muted and v > 0:
            self.muted = False
            self.backend.set_muted(False)
        self.backend.set_volume(v)
        self._refresh_mute_icon()
        self.cfg.set("volume", v)
        self.backend.osd(f"Ses: {v}%")

    def _toggle_mute(self):
        self.muted = not self.muted
        self.backend.set_muted(self.muted)
        self._refresh_mute_icon()
        self.backend.osd("Sessiz" if self.muted else f"Ses: {self.volume}%")

    # ---------------------------------------------------------------- tam ekran
    def _ensure_hud(self):
        """Tam ekranda kontrolleri taşıyan yüzen pencere: bir kez oluşturulur (yerel pencere hazır bekler),
        sonraki tam ekranlarda yalnızca gösterilip gizlenir; her geçişte pencere yaratıp yıkmıyoruz."""
        if self._hud is None:
            h = QFrame(self, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
            h.setObjectName("hud")
            h.setAttribute(Qt.WA_ShowWithoutActivating, True)
            lay = QVBoxLayout(h)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(0)
            h.winId()   # yerel pencereyi şimdi oluştur
            self._hud = h
        return self._hud

    def _apply_panel_alpha(self):
        """Kontrol paneli saydamlığı. Tam ekranda yüzen pencereye, pencere modunda yerel alt pencerelere uygulanır."""
        alpha = 0.82 if self.cfg.get("controls_alpha") else 1.0
        floating = self._hud is not None and self.controls.parent() is self._hud
        if self._hud is not None:
            self._hud.setProperty("fx_alpha", alpha)
            self._hud.setWindowOpacity(alpha)
        if not sys.platform.startswith("win"):
            return
        user32 = ctypes.windll.user32
        # yüzerken saydamlığı pencere verir: panele ikinci kez uygulanmasın
        for widget, value in ((self.controls, 1.0 if floating else alpha), (self.titlebar, alpha)):
            hwnd = int(widget.winId())
            style = user32.GetWindowLongW(hwnd, -20)                  # GWL_EXSTYLE
            user32.SetWindowLongW(hwnd, -20, style | 0x80000)         # WS_EX_LAYERED
            user32.SetLayeredWindowAttributes(hwnd, 0, int(255 * value), 2)   # LWA_ALPHA

    def _restyle_controls(self, floating):
        self.controls.setProperty("floating", floating)
        self.controls.style().unpolish(self.controls)
        self.controls.style().polish(self.controls)

    def _reset_control_states(self):
        """Gizlenirken düğmelerde kalan 'basılı' / 'üzerinde' görünümlerini temizler."""
        for b in self.controls.findChildren(QAbstractButton):
            b.setDown(False)
            QApplication.sendEvent(b, QEvent(QEvent.Leave))
        for s in self.controls.findChildren(QAbstractSlider):
            QApplication.sendEvent(s, QEvent(QEvent.Leave))

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self._exit_fullscreen()
        else:
            self._enter_fullscreen()

    def _enter_fullscreen(self):
        self._was_maximized = self.isMaximized()
        # Kontroller yüzen pencereye taşınacak: geçişte boşuna yerleşim hesaplanmasın diye önce gizle,
        # pencere geçişi (mpv yeniden boyutlanır) bitince bir sonraki turda bağla; böylece ana iş parçacığı tek
        # büyük blokta takkılmaz.
        self.controls.hide()
        self.titlebar.hide()
        self._finish_list_anim()
        self.playlist_panel.hide()
        self.clip_panel.suspend()
        self._fs_hud_pending = True
        self.showFullScreen()
        QTimer.singleShot(0, self._attach_hud)

    def _attach_hud(self):
        if not self._fs_hud_pending or not self.isFullScreen():
            return
        self._fs_hud_pending = False
        hud = self._ensure_hud()
        self._video_layers.removeWidget(self.controls)
        hud.layout().addWidget(self.controls)   # aynı pencereye bağlı kalan widget taşıma: yerel pencere oluşmaz
        self._restyle_controls(True)
        self._apply_panel_alpha()
        self._controls_shown = False
        self._last_move = time.monotonic()
        self._last_cursor = QCursor.pos()
        self._set_controls_visible(True)
        self._cursor_timer.start()
        # tam ekran ölçüleri (mpv osd-dimensions) oturunca altıyazı konumunu yeniden hesapla
        QTimer.singleShot(400, self._update_sub_lift)

    def _exit_fullscreen(self):
        self._fs_hud_pending = False
        self._show_cursor()
        self._reset_sub_pos()  # kontrol paneli artık yüzmüyor: altıyazı eski konumuna dönsün
        self._reset_control_states()
        if self._hud is not None:
            self._hud.hide()
            if self.controls.parent() is self._hud:
                self._hud.layout().removeWidget(self.controls)
        self.controls.hide()
        self.controls.setMinimumWidth(0)
        self.controls.setMaximumWidth(16777215)
        self._restyle_controls(False)
        self._dock_window_controls()
        self._apply_panel_alpha()
        self.controls.show()
        self._controls_shown = True
        self._last_move = time.monotonic()
        self._last_cursor = QCursor.pos()
        self.titlebar.show()
        self.playlist_panel.setVisible(self._list_wanted)
        self.clip_panel.resume()
        self.showMaximized() if self._was_maximized else self.showNormal()

    def _place_overlay(self):
        sg = self.screen().geometry()
        w = min(1000, sg.width() - 60)
        self.controls.setFixedWidth(w)
        h = self.controls.sizeHint().height()
        self._hud.setGeometry(sg.x() + (sg.width() - w) // 2, sg.bottom() - h - 36, w, h)

    def _dock_window_controls(self):
        """Pencere modu: başlık ve kontroller videonun üstüne bindirilir; gizlenince yerleşim değişmez."""
        self._video_layers.addWidget(self.titlebar, 0, 0, Qt.AlignTop)
        self._video_layers.addWidget(self.controls, 0, 0, Qt.AlignBottom)
        self.titlebar.raise_()
        self.controls.raise_()
        # liste sekmeleri ve alt düğmeleri çubukların altında kalmasın (video alanını etkilemez)
        self.playlist_panel.layout().setContentsMargins(
            10, self.titlebar.maximumHeight() + 10, 10, self.controls.sizeHint().height() + 10)

    def _set_controls_visible(self, visible):
        """Kontrolleri göster / gizle: tam ekranda yüzen alt panel; pencere modunda üst başlık + alt çubuk."""
        if self._fs_hud_pending and self.isFullScreen():
            return   # yüzen kontrol penceresi henüz bağlanmadı
        if visible == self._controls_shown:
            return
        self._controls_shown = visible
        if not self.isFullScreen():
            if not visible:
                self._reset_control_states()
            self.titlebar.setVisible(visible)
            self.controls.setVisible(visible)
            if visible:
                self.titlebar.raise_()
                self.controls.raise_()
            self._update_sub_lift()
            return
        if visible:
            self._place_overlay()
            self.controls.show()
            self._hud.show()
            self._hud.raise_()
            self._show_cursor()
        else:
            self._reset_control_states()
            self._hud.hide()
            self._hide_cursor()
        self._update_sub_lift()

    def _hide_cursor(self):
        if not self._cursor_hidden:
            QApplication.setOverrideCursor(Qt.BlankCursor)
            self._cursor_hidden = True

    def _show_cursor(self):
        if self._cursor_hidden:
            QApplication.restoreOverrideCursor()
            self._cursor_hidden = False

    def _tick_cursor(self):
        """Video penceresi fare olaylarını yuttuğu için imleci yoklayarak kontrolleri gösterip gizleriz
        (tam ekranda ve — Tercihler'den kapatılmadıysa — pencere modunda)."""
        fs = self.isFullScreen()
        if not fs:
            if self.isMinimized():
                return
            if not self.cfg.get("hide_in_window"):
                self._set_controls_visible(True)
                return
        elif QApplication.applicationState() != Qt.ApplicationActive:
            self._set_controls_visible(False)
            self._show_cursor()
            return
        pos = QCursor.pos()
        now = time.monotonic()
        moved = pos != self._last_cursor
        self._last_cursor = pos
        over_panel = self.sub_panel.isVisible() and self.sub_panel.frameGeometry().contains(pos)
        keep = (over_panel or self._over_hud(pos) or QApplication.activePopupWidget() is not None or self._seeking
                or (self.clip_panel.wanted and not fs))   # klip çekmecesi açıkken çubuklar gizlenmesin
        if not fs:
            moved = moved and self.frameGeometry().contains(pos)   # pencere dışındaki hareket sayılmaz
            # ayar/diğer pencere açıkken ya da hiçbir şey açık değilken çubuklar gizlenmesin
            keep = keep or QApplication.activeModalWidget() is not None or not self.source
            keep = keep or self.kind == media.AUDIO   # müzikte gizlenecek bir görüntü yok
        if moved or keep:
            self._last_move = now
            self._set_controls_visible(True)
        elif now - self._last_move > self.cfg.get("hide_delay"):
            self._set_controls_visible(False)

    def _over_hud(self, pos):
        """İmleç şu an görünür bir kontrol çubuğunun üzerinde mi?"""
        bars = (self.controls,) if self.isFullScreen() else (self.titlebar, self.controls)
        return any(w.isVisible() and w.rect().contains(w.mapFromGlobal(pos)) for w in bars)

    # ------------------------------------------------ tam ekranda altıyazının kontrol panelinin üstüne kayması
    def _sub_target_pos(self):
        """mpv sub-pos (%): tam ekranda panel açıkken metnin alt kenarı panelin hemen üstünde, değilse ayardaki konum."""
        base = int(self.cfg.get("sub_pos"))
        if not (self._controls_shown and self.controls.isVisible() and self.cfg.get("sub_avoid_hud")):
            return base
        height = self.video.height()
        if height <= 0:
            return base
        # Hem pencerede hem tam ekranda: panelin üst kenarı, video alanının yüksekliğine oranla.
        # mpv altyazıyı varsayılan olarak siyah şeritler dahil tüm video alanına göre yerleştirir.
        panel_top = (self.controls.mapToGlobal(QPoint(0, 0)).y()
                     - self.video.mapToGlobal(QPoint(0, 0)).y()) / height
        margin = SUB_MARGIN_Y / 720.0
        y_limit = panel_top - SUB_HUD_GAP / height
        if base / 100.0 - margin <= y_limit:
            return base
        return int(max(0, min(base, (y_limit + margin) * 100)))

    def _set_sub_pos(self, v):
        if v != self._sub_pos_sent:
            self._sub_pos_sent = v
            self.backend.set_prop("sub-pos", v)

    def _on_sub_anim(self, value):
        self._set_sub_pos(int(round(value)))

    def _update_sub_lift(self, animate=True):
        target = self._sub_target_pos()
        self._sub_anim.stop()
        if animate and target != self._sub_pos_sent and effects.enabled(self.cfg, "fx_ui_anim"):
            self._sub_anim.setDuration(effects.duration(self.cfg, SUB_ANIM_MS))
            self._sub_anim.setStartValue(float(self._sub_pos_sent))
            self._sub_anim.setEndValue(float(target))
            self._sub_anim.start()
        else:
            self._set_sub_pos(target)

    def _reset_sub_pos(self):
        self._sub_anim.stop()
        self._set_sub_pos(int(self.cfg.get("sub_pos")))

    # ------------------------------------------------------------ sürükle-bırak / kapanış
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    SUB_EXTS = {".srt", ".ass", ".ssa", ".vtt", ".sub"}

    def dropEvent(self, e):
        items = [u.toLocalFile() if u.isLocalFile() else u.toString() for u in e.mimeData().urls()]
        if not items:
            return
        # Sürüklenen dosya altyazı ise ve video açıksa, altyazı olarak ekle
        first_ext = os.path.splitext(items[0])[1].lower()
        if first_ext in self.SUB_EXTS and self.source:
            for s in items:
                if os.path.splitext(s)[1].lower() in self.SUB_EXTS:
                    self._load_subtitle(s)
            return

        self.open_source(items[0])
        for extra in items[1:]:
            self._add_to_playlist(extra)

    def closeEvent(self, e):
        self._clear_seek()
        self.updates.shutdown()
        self._save_resume()
        self._open_timer.stop()
        self._track_timer.stop()
        self._pending_stream = None
        self._shutdown_clip()
        self._cancel_translation()
        self.model_service.shutdown()
        self._cursor_timer.stop()
        if self._mouse_hook is not None:
            self._mouse_hook.stop()
        self._show_cursor()
        self.controls.hide()
        if self._hud is not None:
            self._hud.hide()
        self.toast.hide()
        self.sub_panel.hide()
        if getattr(self, "_lyrics_dlg", None):
            self._lyrics_dlg.cancel()      # süren söz çıkarma süreci arkada kalmasın
        self.mini.hide()
        self.fx.shutdown()
        self.streams.shutdown()
        self.backend.shutdown()
        self.sub_service.cleanup_all()   # mpv kapandıktan sonra: çevrilmiş altyazı dosyaları artık kilitli değil
        super().closeEvent(e)
