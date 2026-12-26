"""Oynatma listesi kalıcılığı (JSON, D:\\lumen\\playlists\\) ve bozuk / taşınmış medyayı atlayan akıllı geçiş."""
import json
import os
import re
import time
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QStackedWidget,
    QToolButton, QVBoxLayout, QWidget,
)

from . import paths, resolver
from .i18n import tr
from .i18n_widgets import QFileDialog, QLabel, QMenu, QMessageBox, QPushButton, QToolButton
from .icons import icon
from .ui_chrome import LinkDialog, StyledDialog

MEDIA_FILTER = ("Medya dosyaları (*.mp4 *.mkv *.webm *.avi *.mov *.m4v *.ts *.flv *.wmv "
                "*.mp3 *.flac *.ogg *.wav *.m4a);;Tüm dosyalar (*)")
COVER_FILTER = "Görseller (*.png *.jpg *.jpeg *.webp *.bmp);;Tüm dosyalar (*)"
COVER_PX = 128   # kayıtlı kapak boyutu (kare)
LIST_ICON = 46   # listede gösterilen boyut
FORMAT_VERSION = 1
FILE_FILTER = "Playlist (*.json);;Tüm dosyalar (*)"
FAIL_CHECK_MS = 700     # açılış hatasından sonra mpv'nin gerçekten boşa düştüğünü doğrulama aralığı (ms)
FAIL_MAX_POLLS = 4
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


# ------------------------------------------------------------------ depolama
def folder() -> Path:
    d = paths.playlists_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d


def safe_name(name: str) -> str:
    return _BAD_CHARS.sub("_", name or "").strip(" .")[:80]


def path_for(name: str) -> Path:
    return folder() / f"{safe_name(name)}.json"


def list_saved():
    """[(ad, yol)] — en son kaydedilen en üstte."""
    def mtime(p):
        try:
            return p.stat().st_mtime
        except OSError:
            return 0.0
    try:
        files = [p for p in folder().glob("*.json") if p.is_file()]
    except OSError:
        return []
    files.sort(key=mtime, reverse=True)
    return [(p.stem, p) for p in files]


def save(name: str, items) -> Path:
    """items: [(kaynak, başlık)] — yerel yollar ve çevrim içi / Stremio bağlantıları birlikte kaydedilir."""
    entries = [{"type": "url" if resolver.is_url(src) else "file", "source": src, "title": title or ""}
               for src, title in items]
    data = {"version": FORMAT_VERSION, "name": name,
            "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "items": entries}
    target = path_for(name)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, target)  # yarım yazılmış dosya bırakma
    return target


def load(path):
    """(ad, [(kaynak, başlık)]) döndürür; bozuk dosyada ValueError / OSError fırlatır."""
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    raw = data.get("items") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        raise ValueError("geçersiz playlist biçimi")
    items = []
    for e in raw:
        if isinstance(e, str):
            src, title = e, ""
        elif isinstance(e, dict):
            src = e.get("source") or e.get("path") or e.get("url") or ""
            title = e.get("title") or ""
        else:
            continue
        src = resolver.normalize_url(str(src))
        if src:
            items.append((src, str(title)))
    name = data.get("name") if isinstance(data, dict) else None
    return str(name or Path(path).stem), items


def _trunc(text, n=50):
    return text if len(text) <= n else text[: n - 1] + "…"


def cover_for(path) -> Path:
    """Playlist dosyasının yanındaki isteze bağlı kapak fotoğrafı: <ad>.png"""
    return Path(path).with_suffix(".png")


def square_cover(src):
    """Görseli ortadan kare kesip COVER_PX boyuna indirir; okunamazsa None."""
    img = QImage(src)
    if img.isNull():
        return None
    side = min(img.width(), img.height())
    img = img.copy((img.width() - side) // 2, (img.height() - side) // 2, side, side)
    return img.scaled(COVER_PX, COVER_PX, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


class PlaylistEditDialog(StyledDialog):
    """Kayıtlı playlisti düzenle: ad, kapak, öğe ekle / sil / sırala / başlığı değiştir."""

    def __init__(self, owner, old_name, items, cover_icon):
        super().__init__(owner, "Playlist'i düzenle")
        self._owner, self._old = owner, old_name
        self.cover_image, self.cover_removed = None, False
        self.setMinimumSize(480, 560)
        color = getattr(owner, "_text_color", "#e6e6ea")

        top = QHBoxLayout()
        top.setSpacing(12)
        self.cover_btn = QToolButton()
        self.cover_btn.setIconSize(QSize(72, 72))
        self.cover_btn.setIcon(cover_icon)
        self.cover_btn.setToolTip("Kapak fotoğrafı")
        self.cover_btn.setCursor(Qt.PointingHandCursor)
        cm = QMenu(self)
        cm.addAction("Fotoğraf seç…", self._pick_cover)
        cm.addAction("Kapağı kaldır", self._remove_cover)
        self.cover_btn.setMenu(cm)
        self.cover_btn.setPopupMode(QToolButton.InstantPopup)
        top.addWidget(self.cover_btn)
        col = QVBoxLayout()
        col.addWidget(QLabel("Playlist adı:"))
        self.name_edit = QLineEdit(old_name)
        col.addWidget(self.name_edit)
        top.addLayout(col, 1)
        self.body.addLayout(top)

        self.err = QLabel("")
        self.err.setStyleSheet("color:#ef4444;")
        self.err.hide()
        self.body.addWidget(self.err)

        self.body.addWidget(QLabel("Sürükleyerek sırala · çift tıkla: başlığı değiştir", objectName="muted"))
        self.lst = QListWidget()
        self.lst.setDragDropMode(QAbstractItemView.InternalMove)
        self.lst.setDefaultDropAction(Qt.MoveAction)
        self.lst.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._seen = set()   # tekrar kontrolü: her eklemede listeyi baştan tarama
        for src, title in items:
            self._add(src, title)
        self.body.addWidget(self.lst, 1)

        bar = QHBoxLayout()
        bar.setSpacing(2)
        add_menu = QMenu(self)
        add_menu.addAction("Dosya ekle…", self._add_files)
        add_menu.addAction("Bağlantı ekle…", self._add_link)
        add = QToolButton()
        add.setIcon(icon("plus", color))
        add.setIconSize(QSize(20, 20))
        add.setToolTip("Öğe ekle")
        add.setMenu(add_menu)
        add.setPopupMode(QToolButton.InstantPopup)
        rm = QToolButton()
        rm.setIcon(icon("trash", color))
        rm.setIconSize(QSize(20, 20))
        rm.setToolTip("Seçilenleri listeden çıkar")
        rm.clicked.connect(self._remove_selected)
        self.count_lbl = QLabel("", objectName="muted")
        bar.addWidget(add)
        bar.addWidget(rm)
        bar.addStretch(1)
        bar.addWidget(self.count_lbl)
        self.body.addLayout(bar)

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.button(QDialogButtonBox.Ok).setText("Kaydet")
        box.button(QDialogButtonBox.Cancel).setText("İptal")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self.body.addWidget(box)
        self._update_count()

    # --- öğeler
    def _add(self, src, title=""):
        if src in self._seen:
            return
        self._seen.add(src)
        it = QListWidgetItem(title or self._owner._display_name(src))
        it.setData(Qt.UserRole, src)
        it.setFlags(it.flags() | Qt.ItemIsEditable)
        it.setToolTip(src)
        if not resolver.is_url(src) and not os.path.exists(src):   # taşınmış / silinmiş dosya: kırmızı
            it.setForeground(QBrush(QColor("#ef4444")))
            it.setToolTip(tr(f"Dosya bulunamadı:\n{src}"))
        self.lst.addItem(it)

    def _add_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Playlist'e ekle", "", MEDIA_FILTER)
        for f in files:
            self._add(os.path.abspath(f))
        self._update_count()

    def _add_link(self):
        clip = QApplication.clipboard().text().strip()
        dlg = LinkDialog(self._owner, "Playlist'e bağlantı ekle", clip if resolver.is_url(clip) else "")
        if dlg.exec() and dlg.text():
            self._add(resolver.normalize_url(dlg.text()))
            self._update_count()

    def _remove_selected(self):
        for it in self.lst.selectedItems():
            self._seen.discard(it.data(Qt.UserRole))
            self.lst.takeItem(self.lst.row(it))
        self._update_count()

    def _update_count(self):
        self.count_lbl.setText(f"{self.lst.count()} öğe")

    # --- kapak
    def _pick_cover(self):
        src, _ = QFileDialog.getOpenFileName(self, "Kapak fotoğrafı seç", "", COVER_FILTER)
        if not src:
            return
        img = square_cover(src)
        if img is None:
            self._error("Görsel okunamadı.")
            return
        self.cover_image, self.cover_removed = img, False
        self.cover_btn.setIcon(self._owner._cover_icon_from(QPixmap.fromImage(img)))

    def _remove_cover(self):
        self.cover_image, self.cover_removed = None, True
        self.cover_btn.setIcon(self._owner._cover_icon_from(QPixmap()))

    # --- sonuç
    def _error(self, text):
        self.err.setText(text)
        self.err.setVisible(bool(text))

    def name(self):
        return self.name_edit.text().strip()

    def items(self):
        return [(self.lst.item(i).data(Qt.UserRole), self.lst.item(i).text().strip())
                for i in range(self.lst.count())]

    def accept(self):
        name = self.name()
        if not safe_name(name):
            self._error("Geçerli bir ad gir.")
            return
        new_p, old_p = os.path.normcase(str(path_for(name))), os.path.normcase(str(path_for(self._old)))
        if new_p != old_p and path_for(name).exists():
            self._error("Bu adda bir playlist zaten var.")
            return
        if self.lst.count() == 0:
            self._error("Liste boş olamaz.")
            return
        super().accept()

# ------------------------------------------------------------------ arayüz (MainWindow karışımı)
class PlaylistMixin:
    # --- panel: [Sıra | Playlistlerim] sekmeleri + sade alt çubuk
    def _build_playlist_panel(self):
        pl = QVBoxLayout(self.playlist_panel)
        pl.setContentsMargins(10, 10, 10, 10)
        pl.setSpacing(8)

        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        self.tab_queue, self.tab_lib = QPushButton("Sıra"), QPushButton("Playlistlerim")
        self._pl_group = QButtonGroup(self)
        self._pl_group.setExclusive(True)
        for i, (b, pos) in enumerate(((self.tab_queue, "left"), (self.tab_lib, "right"))):
            b.setObjectName("seg")
            b.setProperty("pos", pos)
            b.setCheckable(True)
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)
            self._pl_group.addButton(b, i)
            tabs.addWidget(b, 1)
        self.tab_queue.setChecked(True)
        self._pl_group.idClicked.connect(self._pl_switch)
        pl.addLayout(tabs)

        self.pl_stack = QStackedWidget()
        pl.addWidget(self.pl_stack, 1)

        # sayfa 0: Spotify mantığı — üstte kullanıcı SIRASI (her şeyden eklenebilir, önce o çalınır),
        # altta ÇALAN LİSTE (yüklenen playlist / klasör; sıra boşalunca kaldığı yerden devam eder)
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)

        self.now_playing_lbl = QLabel("", objectName="title")
        self.next_playing_lbl = QLabel("", objectName="muted")
        self.now_playing_lbl.setTextFormat(Qt.PlainText)
        self.next_playing_lbl.setTextFormat(Qt.PlainText)
        self.now_playing_lbl.hide()
        self.next_playing_lbl.hide()
        v.addWidget(self.now_playing_lbl)
        v.addWidget(self.next_playing_lbl)

        self.queue_box = QWidget()          # yalnızca sırada öğe varken görünür
        qv = QVBoxLayout(self.queue_box)
        qv.setContentsMargins(0, 0, 0, 0)
        qv.setSpacing(4)
        qh = QHBoxLayout()
        qh.setSpacing(2)
        self.queue_title = QLabel("Sırada", objectName="title")
        qh.addWidget(self.queue_title)
        qh.addStretch(1)
        clr = self._tool("trash", "Sırayı temizle", self._queue_clear, size=16)
        clr.setFocusPolicy(Qt.NoFocus)
        qh.addWidget(clr)
        qv.addLayout(qh)
        self.queue_list = QListWidget()
        self.queue_list.setFocusPolicy(Qt.NoFocus)
        self.queue_list.setDragDropMode(QAbstractItemView.InternalMove)   # sürükleyerek sırala
        self.queue_list.setDefaultDropAction(Qt.MoveAction)
        self.queue_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.queue_list.setMaximumHeight(170)
        self.queue_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.queue_list.customContextMenuRequested.connect(self._queue_menu)
        self.queue_list.itemDoubleClicked.connect(self._queue_play_item)
        qv.addWidget(self.queue_list)
        v.addWidget(self.queue_box)
        self.queue_box.hide()

        self.ctx_lbl = QLabel("", objectName="muted")
        v.addWidget(self.ctx_lbl)
        self.playlist = QListWidget()
        self.playlist.setUniformItemSizes(True)
        self.playlist.setFocusPolicy(Qt.NoFocus)
        self.playlist.setDragDropMode(QAbstractItemView.InternalMove)  # sürükleyerek sırala
        self.playlist.setDefaultDropAction(Qt.MoveAction)
        self.playlist.setContextMenuPolicy(Qt.CustomContextMenu)
        self.playlist.customContextMenuRequested.connect(self._playlist_menu)
        self.playlist.itemDoubleClicked.connect(lambda it: self.open_source(it.data(Qt.UserRole), add=False))
        self._queue_preview_timer = QTimer(self)
        self._queue_preview_timer.setSingleShot(True)
        self._queue_preview_timer.timeout.connect(self._refresh_queue_preview)
        for view in (self.queue_list, self.playlist):
            model = view.model()
            for signal in (model.rowsInserted, model.rowsRemoved, model.rowsMoved, model.modelReset):
                signal.connect(lambda *_: self._queue_preview_timer.start(0))
        # iki listede birden seçim olmasın (Delete hangisinden sileceğini bilsin)
        self.queue_list.itemSelectionChanged.connect(
            lambda: self.playlist.clearSelection() if self.queue_list.selectedItems() else None)
        self.playlist.itemSelectionChanged.connect(
            lambda: self.queue_list.clearSelection() if self.playlist.selectedItems() else None)
        v.addWidget(self.playlist, 1)
        add_menu = QMenu(self)
        add_menu.addAction("Sıraya dosya ekle…", self._queue_files_dialog)
        add_menu.addAction("Sıraya bağlantı ekle…", self._queue_link_dialog)
        add_menu.addSeparator()
        add_menu.addAction("Çalan listeye dosya ekle…", self._add_files_dialog)
        add_menu.addAction("Çalan listeye bağlantı ekle…", self._add_link_dialog)
        foot = QHBoxLayout()
        foot.setSpacing(2)
        foot.addWidget(self._menu_tool("plus", "Sıraya / listeye ekle", add_menu, 20))
        foot.addStretch(1)
        foot.addWidget(self._tool("save", "Çalan listeyi playlist olarak kaydet", self._save_playlist_dialog, size=20))
        foot.addWidget(self._tool("trash", "Çalan listeyi temizle", self.playlist.clear, size=20))
        for i in range(foot.count()):
            w = foot.itemAt(i).widget()
            if w:
                w.setFocusPolicy(Qt.NoFocus)
        v.addLayout(foot)
        self.pl_stack.addWidget(page)
        self._set_context("")

        # sayfa 1: kayıtlı playlistler
        lib = QWidget()
        lv = QVBoxLayout(lib)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(6)
        self.lib_list = QListWidget()
        self.lib_list.setIconSize(QSize(LIST_ICON, LIST_ICON))
        self.lib_list.setFocusPolicy(Qt.NoFocus)
        self.lib_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lib_list.customContextMenuRequested.connect(self._lib_menu)
        self.lib_list.itemDoubleClicked.connect(lambda it: self._load_playlist_path(it.data(Qt.UserRole)))
        self.lib_empty = QLabel("Henüz kayıtlı playlist yok.\nSıra sekmesindeki yer imi düğmesiyle\nlistenizi kaydedin.",
                                objectName="muted")
        self.lib_empty.setAlignment(Qt.AlignCenter)
        lv.addWidget(self.lib_list, 1)
        lv.addWidget(self.lib_empty, 1)
        lv.addWidget(QLabel("Yüklemek için çift tıkla · sağ tık: düzenle, kapak, sil", objectName="muted"))
        self.pl_stack.addWidget(lib)

    def _pl_switch(self, index):
        self.pl_stack.setCurrentIndex(index)
        if index == 1:
            self._refresh_library()

    # --- Sıra (kullanıcı kuyruğu) — Spotify mantığı
    #   * Çalan liste (self.playlist): yüklenen playlist ya da klasör; kendi başlığı ve sırası vardır.
    #   * Sıra (self.queue_list): her şeyden (playlist dışı dosya / bağlantı dahil) eklenir; ÇALAN LİSTEDEN ÖNCE çalınır,
    #     boşaltınca çalan listenin kaldığı yerden devam edilir. Yeni playlist yüklemek sırayı silmez.
    #   * Karıştır / tekrar yalnızca çalan listeyi etkiler.
    def _set_context(self, label):
        self._ctx_label = label or ""
        self.ctx_lbl.setText(self._ctx_label or "Çalma listesi")

    def _peek_next(self, auto=False):
        if auto and self.order.repeat == "one":
            return self.source
        if self.queue_list.count():
            return self.queue_list.item(0).data(Qt.UserRole)
        if self._backtracked:
            return self._backtracked[-1][0]
        return self.order.peek(self._playlist_sources(), self._ctx_current)

    def _refresh_queue_preview(self):
        nxt = self._peek_next(auto=True)
        title = ""
        if nxt:
            if self.order.repeat == "one":
                title = self.title_lbl.text()
            elif self.queue_list.count():
                title = self.queue_list.item(0).text()
            else:
                row = self._find_row(nxt)
                title = self.playlist.item(row).text() if row >= 0 else self._display_name(nxt)
        label = f"Sonraki: {title}" if title else ""
        self.next_playing_lbl.setText(_trunc(label, 42))
        self.next_playing_lbl.setToolTip(label)
        self.next_playing_lbl.setVisible(bool(label))

    def _queue_changed(self):
        n = self.queue_list.count()
        self.queue_box.setVisible(n > 0)
        self.queue_title.setText(f"Sırada · {n}")

    def _queue_add(self, items, front=False):
        """items: [(kaynak, başlık)]. front=False: 'Sıraya ekle' (sona); front=True: 'Sıradaki yap' (en öne)."""
        added = 0
        for src, title in (reversed(items) if front else items):
            src = resolver.normalize_url(src)
            if not src:
                continue
            if not resolver.is_url(src):
                src = os.path.abspath(os.path.expanduser(src))
            it = QListWidgetItem(title or self._display_name(src))
            it.setData(Qt.UserRole, src)
            it.setToolTip(src)
            if front:
                self.queue_list.insertItem(0, it)
            else:
                self.queue_list.addItem(it)
            added += 1
        self._queue_changed()
        return added

    def _queue_add_status(self, items, front=False):
        n = self._queue_add(items, front)
        if n:
            self.status((f"{n} öğe sonraki olarak ayarlandı." if front else f"{n} öğe sıraya eklendi."), 3000)

    def _queue_pop(self):
        if self.queue_list.count() == 0:
            return None
        src = self.queue_list.takeItem(0).data(Qt.UserRole)
        self._queue_changed()
        return src

    def _queue_clear(self):
        self.queue_list.clear()
        self._queue_changed()

    def _queue_remove(self, it):
        sel = self.queue_list.selectedItems()
        for x in (sel if it in sel else [it]):
            self.queue_list.takeItem(self.queue_list.row(x))
        self._queue_changed()

    def _queue_play_item(self, it):
        src = it.data(Qt.UserRole)
        self.queue_list.takeItem(self.queue_list.row(it))
        self._queue_changed()
        self.open_source(src, add=False, queued=True)

    def _queue_menu(self, pos):
        it = self.queue_list.itemAt(pos)
        m = QMenu(self)
        if it:
            m.addAction("Şimdi çal", lambda: self._queue_play_item(it))
            m.addAction("Sıradan kaldır", lambda: self._queue_remove(it))
            m.addSeparator()
        m.addAction("Sırayı temizle", self._queue_clear)
        m.exec(self.queue_list.mapToGlobal(pos))

    def _take_next(self, auto=False):
        """(kaynak, sıradan_mı) — sıradaki ilk öğe varsa o, yoksa çalan listede kaldığı yerin sonraki öğesi.
        Öğeyi sıradan çıkarır veya karışık listeyi ilerletir. Tek video tekrarında sıra korunur."""
        if auto and self.order.repeat == "one":
            return self.source, self._from_queue
        src = self._queue_pop()
        if src:
            return src, True
        return self.order.next(self._playlist_sources(), self._ctx_current), False

    def _reveal_queue(self):
        if not self.btn_list.isChecked() and not self.isFullScreen():
            self.btn_list.setChecked(True)
            self._toggle_playlist()
        self._show_queue_tab()

    def _queue_files_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Sıraya ekle", "", MEDIA_FILTER)
        if files:
            self._queue_add_status([(f, "") for f in files])
            self._reveal_queue()

    def _queue_link_dialog(self):
        link = self._ask_link("Sıraya bağlantı ekle")
        if link:
            self._queue_add_status([(link, "")])
            self._reveal_queue()

    def _show_queue_tab(self):
        self.tab_queue.setChecked(True)
        self._pl_switch(0)

    def _refresh_library(self):
        self.lib_list.clear()
        for name, path in list_saved():
            try:
                info = f"{len(load(path)[1])} öğe"
            except (OSError, ValueError):
                info = "okunamadı"
            it = QListWidgetItem(self._cover_icon(path), f"{_trunc(name, 40)}\n{tr(info)}")
            it.setData(Qt.UserRole, str(path))
            it.setData(Qt.UserRole + 1, name)
            it.setToolTip(str(path))
            self.lib_list.addItem(it)
        has = self.lib_list.count() > 0
        self.lib_list.setVisible(has)
        self.lib_empty.setVisible(not has)

    def _lib_menu(self, pos):
        it = self.lib_list.itemAt(pos)
        if not it:
            return
        path, name = it.data(Qt.UserRole), it.data(Qt.UserRole + 1)
        m = QMenu(self)
        m.addAction("Yükle ve oynat", lambda: self._load_playlist_path(path))
        m.addAction("Playlisti sıraya ekle", lambda: self._queue_playlist(path))
        m.addAction("Düzenle…", lambda: self._edit_playlist(path, name))
        has_cover = cover_for(path).exists()
        m.addAction("Kapak fotoğrafını değiştir…" if has_cover else "Kapak fotoğrafı ekle…",
                    lambda: self._set_cover(path))
        if has_cover:
            m.addAction("Kapağı kaldır", lambda: self._clear_cover(path))
        m.addAction("Yeniden adlandır…", lambda: self._rename_playlist(path, name))
        m.addSeparator()
        m.addAction("Sil", lambda: self._delete_playlist(path, name))
        m.exec(self.lib_list.mapToGlobal(pos))

    def _queue_playlist(self, path):
        try:
            name, items = load(path)
        except (OSError, ValueError) as e:
            self.status(f"Playlist okunamadı: {e}", 8000, "error")
            return
        if items:
            self._queue_add_status(items)
            self._reveal_queue()
        else:
            self.status(f"Playlist boş: {name}", 4000, "warn")

    def _rename_playlist(self, path, old):
        dlg = QInputDialog(self)
        dlg.setWindowTitle("Yeniden adlandır")
        dlg.setLabelText("Yeni ad:")
        dlg.setTextValue(old)
        dlg.setOkButtonText("Tamam")
        dlg.setCancelButtonText("İptal")
        if not dlg.exec():
            return
        new = dlg.textValue().strip()
        if not safe_name(new) or new == old:
            return
        if path_for(new).exists():
            self.status("Bu adda bir playlist zaten var.", 4000, "warn")
            return
        try:
            _, items = load(path)
            save(new, items)
            if cover_for(path).exists():
                os.replace(cover_for(path), cover_for(path_for(new)))
            os.remove(path)
        except (OSError, ValueError) as e:
            self.status(f"Yeniden adlandırılamadı: {e}", 6000, "error")
        self._refresh_library()

    def _delete_playlist(self, path, name):
        box = QMessageBox(QMessageBox.Question, "Playlist'i sil", f"“{name}” silinsin mi?",
                          QMessageBox.Yes | QMessageBox.No, self)
        box.button(QMessageBox.Yes).setText("Sil")
        box.button(QMessageBox.No).setText("Vazgeç")
        box.setDefaultButton(QMessageBox.No)
        if box.exec() != QMessageBox.Yes:
            return
        try:
            os.remove(path)
            if cover_for(path).exists():
                os.remove(cover_for(path))
        except OSError as e:
            self.status(f"Silinemedi: {e}", 6000, "error")
        self._refresh_library()

    def _edit_playlist(self, path, name):
        try:
            _, items = load(path)
        except (OSError, ValueError) as e:
            self.status(f"Playlist okunamadı: {e}", 8000, "error")
            return
        dlg = PlaylistEditDialog(self, name, items, self._cover_icon(path))
        if not dlg.exec():
            return
        new_name = dlg.name()
        try:
            new_path = save(new_name, dlg.items())
            old_cover, new_cover = cover_for(path), cover_for(new_path)
            renamed = os.path.normcase(str(new_path)) != os.path.normcase(str(path))
            if renamed:
                if old_cover.exists() and not dlg.cover_image and not dlg.cover_removed:
                    os.replace(old_cover, new_cover)   # kapak yeni ada taşınır
                os.remove(path)
                if old_cover.exists():
                    os.remove(old_cover)
            if dlg.cover_image is not None:
                dlg.cover_image.save(str(new_cover), "PNG")
            elif dlg.cover_removed and new_cover.exists():
                os.remove(new_cover)
        except OSError as e:
            self.status(f"Playlist kaydedilemedi: {e}", 8000, "error")
        else:
            self.status(f"Playlist güncellendi: {new_name}", 3500)
        self._refresh_library()

    # --- kapak fotoğrafı (isteze bağlı; yoksa yer tutucu simge gösterilir)
    def _cover_placeholder(self):
        s = COVER_PX
        pm = QPixmap(s, s)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        fill, edge = QColor(self._muted_color), QColor(self._muted_color)
        fill.setAlpha(38)
        edge.setAlpha(120)
        pen = QPen(edge, 3, Qt.DashLine)
        p.setPen(pen)
        p.setBrush(fill)
        p.drawRoundedRect(QRectF(3, 3, s - 6, s - 6), 18, 18)
        ic = icon("list", self._muted_color).pixmap(64, 64)
        p.drawPixmap((s - 64) // 2, (s - 64) // 2, ic)
        p.end()
        return pm

    def _cover_icon(self, path):
        cp = cover_for(path)
        return self._cover_icon_from(QPixmap(str(cp)) if cp.exists() else QPixmap())

    def _cover_icon_from(self, pm):
        if pm.isNull():
            return QIcon(self._cover_placeholder())
        out = QPixmap(pm.size())
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(out.rect()), 18, 18)
        p.setClipPath(clip)
        p.drawPixmap(0, 0, pm)
        p.end()
        return QIcon(out)

    def _set_cover(self, path):
        src, _ = QFileDialog.getOpenFileName(self, "Kapak fotoğrafı seç", "", COVER_FILTER)
        if not src:
            return
        img = square_cover(src)
        if img is None:
            self.status("Görsel okunamadı.", 4000, "warn")
            return
        if not img.save(str(cover_for(path)), "PNG"):
            self.status("Kapak fotoğrafı kaydedilemedi.", 6000, "error")
            return
        self._refresh_library()

    def _clear_cover(self, path):
        try:
            os.remove(cover_for(path))
        except OSError:
            pass
        self._refresh_library()
    # --- sağ tık: "Playliste ekle"
    def _fill_add_to_playlist_menu(self, menu, clicked):
        """Sıradaki bir (ya da seçili birden çok) videoyu kayıtlı bir playlist'e ekleyen alt menü."""
        sel = self.playlist.selectedItems()
        targets = sel if clicked in sel else [clicked]
        items = [(t.data(Qt.UserRole), t.text()) for t in targets]
        saved = list_saved()
        for name, path in saved:
            menu.addAction(_trunc(name, 50)).triggered.connect(
                lambda _=False, p=str(path), n=name, i=items: self._add_to_saved(p, n, i))
        if saved:
            menu.addSeparator()
        menu.addAction("Yeni playlist oluştur…").triggered.connect(
            lambda _=False, i=items: self._new_playlist_with(i))

    def _add_to_saved(self, path, name, items):
        try:
            _, current = load(path)
        except (OSError, ValueError) as e:
            self.status(f"Playlist okunamadı: {e}", 8000, "error")
            return
        have = {s for s, _t in current}
        fresh = [(s, t) for s, t in items if s not in have]
        if not fresh:
            self.status(f"“{name}” playlistinde zaten var.", 3500, "warn")
            return
        try:
            save(name, current + fresh)
        except OSError as e:
            self.status(f"Playlist kaydedilemedi: {e}", 8000, "error")
            return
        skipped = len(items) - len(fresh)
        extra = f" ({skipped} tanesi zaten vardı)" if skipped else ""
        self.status(f"{len(fresh)} öğe “{name}” playlistine eklendi{extra}", 4000)
        self._refresh_library()

    def _new_playlist_with(self, items):
        dlg = QInputDialog(self)
        dlg.setWindowTitle("Yeni playlist")
        dlg.setLabelText("Playlist adı:")
        dlg.setTextValue("Yeni playlist")
        dlg.setOkButtonText("Oluştur")
        dlg.setCancelButtonText("İptal")
        if not dlg.exec():
            return
        name = dlg.textValue().strip()
        if not safe_name(name):
            self.status("Geçerli bir playlist adı gir.", 4000, "warn")
            return
        if path_for(name).exists():
            self._add_to_saved(str(path_for(name)), name, items)   # aynı adda varsa oraya ekle
            return
        try:
            save(name, items)
        except OSError as e:
            self.status(f"Playlist kaydedilemedi: {e}", 8000, "error")
            return
        self.status(f"Yeni playlist oluşturuldu: {name} ({len(items)} öğe)", 4000)
        self._refresh_library()

    # --- kaydet
    def _save_playlist_dialog(self):
        items = [(self.playlist.item(i).data(Qt.UserRole), self.playlist.item(i).text())
                 for i in range(self.playlist.count())]
        if not items:
            self.status("Kaydedilecek bir liste yok.", 3500)
            return
        dlg = QInputDialog(self)
        dlg.setWindowTitle("Playlist'i kaydet")
        dlg.setLabelText("Playlist adı:")
        dlg.setTextValue(time.strftime("Playlist %Y-%m-%d %H-%M"))
        dlg.setOkButtonText("Kaydet")
        dlg.setCancelButtonText("İptal")
        if not dlg.exec():
            return
        name = dlg.textValue().strip()
        if not safe_name(name):
            self.status("Geçerli bir playlist adı gir.", 4000, "warn")
            return
        if path_for(name).exists():
            box = QMessageBox(QMessageBox.Question, "Playlist'i kaydet",
                              f"“{name}” zaten kayıtlı. Üzerine yazılsın mı?",
                              QMessageBox.Yes | QMessageBox.No, self)
            box.button(QMessageBox.Yes).setText("Üzerine yaz")
            box.button(QMessageBox.No).setText("Vazgeç")
            if box.exec() != QMessageBox.Yes:
                return
        try:
            save(name, items)
        except OSError as e:
            self.status(f"Playlist kaydedilemedi: {e}", 8000, "error")
            return
        self.status(f"Playlist kaydedildi: {name} ({len(items)} öğe)", 4000)
        self._refresh_library()

    # --- yükle
    def _fill_load_menu(self, menu):
        menu.clear()
        saved = list_saved()
        for name, path in saved:
            menu.addAction(_trunc(name, 60)).triggered.connect(
                lambda _=False, p=str(path): self._load_playlist_path(p))
        if not saved:
            menu.addAction("(kayıtlı playlist yok)").setEnabled(False)
        menu.addSeparator()
        menu.addAction("Dosyadan yükle…", self._load_playlist_dialog)

    def _load_playlist_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Playlist yükle", str(folder()), FILE_FILTER)
        if path:
            self._load_playlist_path(path)

    def _load_playlist_path(self, path):
        try:
            name, items = load(path)
        except (OSError, ValueError) as e:   # JSONDecodeError de ValueError'dır
            self.status(f"Playlist okunamadı: {e}", 8000, "error")
            return
        if not items:
            self.status(f"Playlist boş: {name}", 4000, "warn")
            return
        self._skipped.clear()
        self._fail_src = None
        self.order.set_shuffle(self.order.shuffle)
        self.playlist.clear()
        self._set_context(f"Playlist: {_trunc(name, 40)}")   # ayrı bir çalan liste; kullanıcı sırasına dokunulmaz
        # liste yeni boşaltıldı: her öğede _find_row ile baştan taramak yerine (O(n²)) küme/sözlük kullan
        rows = {}
        self.playlist.setUpdatesEnabled(False)
        try:
            for src, title in items:
                if not resolver.is_url(src):
                    src = os.path.abspath(os.path.expanduser(src))
                key = self._src_key(src)
                row = rows.get(key)
                if row is None:
                    self._append_playlist_item(src)
                    row = rows[key] = self.playlist.count() - 1
                if title:
                    self.playlist.item(row).setText(title)
        finally:
            self.playlist.setUpdatesEnabled(True)
        if not self.btn_list.isChecked() and not self.isFullScreen():
            self.btn_list.setChecked(True)
            self._toggle_playlist()
        self._mark_current()
        self._show_queue_tab()
        self.open_source(self._playlist_sources()[0], add=False, resume=True, record=False)
        self.status(f"Playlist yüklendi: {name} ({self.playlist.count()} öğe)", 4000)

    # --- akıllı hata kontrolü
    def _skip_invalid(self, bad, reason, queued=None):
        """Silinmiş / taşınmış dosya ya da ulaşılamayan bağlantı: kısa uyarı göster, sıradaki geçerli medyaya geç
        (önce kullanıcı sırası, sonra çalan liste)."""
        if queued is None:
            queued = self._from_queue
        row = self._find_row(bad)
        if row >= 0:
            bad = self.playlist.item(row).data(Qt.UserRole)   # listedeki yazımla eşle
            if not queued:
                self._ctx_current = bad                         # çalan listede imleç bozuk öğede dursun
        self._skipped.add(bad)
        name = _trunc(self._display_name(bad))
        sources = self._playlist_sources()
        in_ctx = row >= 0
        if not (self.queue_list.count() or (len(sources) >= 2 if in_ctx else len(sources) >= 1)):
            self.status(f"{reason}: {name}", 8000, "error")
            return
        for _ in range(len(sources) + self.queue_list.count() + 1):
            nxt, q = self._take_next()
            if not nxt:
                break
            if nxt in self._skipped:
                if not q:
                    self._ctx_current = nxt
                continue
            if not resolver.is_url(nxt) and not os.path.exists(os.path.abspath(os.path.expanduser(nxt))):
                self._skipped.add(nxt)      # arka arkaya bozuk öğeler: özyineleme olmadan ele
                if not q:
                    self._ctx_current = nxt
                continue
            self.open_source(nxt, add=False, resume=False, record=False, queued=q)
            self.status(f"⚠ {reason}: {name} — sonraki medyaya geçildi", 5000, "warn")
            return
        self.status(f"{reason}: {name}. Sırada / listede oynatılabilir başka medya yok.", 8000, "error")

    def _queue_load_failure(self, reason):
        """Açılış sırasında gelen mpv hatası: listede başka öğe varsa doğrulayıp sonrakine geç. True = ele alındı."""
        if (not self.source or self._pending_src is not None
                or "load" not in self._t or "file" in self._t):
            return False   # henüz yüklemeye başlanmadı ya da zaten açılmış (oynatma ortası hatası)
        in_ctx = self._find_row(self.source) >= 0
        if not (self.queue_list.count() or (self.playlist.count() >= 2 if in_ctx else self.playlist.count() >= 1)):
            return False   # geçilecek başka öğe yok
        if self._fail_src != self.source:   # aynı hatanın ardışık satırları tek kez işlenir
            self._fail_src, self._fail_reason, self._fail_polls = self.source, reason, 0
            QTimer.singleShot(FAIL_CHECK_MS, self._check_load_failure)
        return True

    def _load_dead(self):
        idle = self.backend.prop("idle-active", None)
        if idle is None:
            return not self.backend.prop("path")
        return bool(idle)

    def _check_load_failure(self):
        src = self._fail_src
        if src is None:
            return
        if src != self.source or "file" in self._t:   # kullanıcı başka videoya geçti ya da medya sonunda açıldı
            self._fail_src = None
            return
        if not self._load_dead():
            self._fail_polls += 1
            if self._fail_polls < FAIL_MAX_POLLS:
                QTimer.singleShot(FAIL_CHECK_MS, self._check_load_failure)
            else:
                self._fail_src = None
                self.status(self._fail_reason, 10000, "error")
            return
        self._fail_src = None
        self._skip_invalid(src, self._fail_reason)
