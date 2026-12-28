"""Tema: hazır temel renk setleri + vurgu rengi. QSS şablondan üretilir."""
import json

from PySide6.QtGui import QColor

THEMES = {
    "Gece": dict(bg="#0f0f13", surface="#15151b", surface2="#1d1d26", hover="#262632",
                 border="#2a2a36", text="#e6e6ea", muted="#8a8a99"),
    "Koyu": dict(bg="#000000", surface="#0a0a0a", surface2="#141414", hover="#1e1e1e",
                   border="#262626", text="#ededed", muted="#8a8a8a"),
    "Gri": dict(bg="#1b1d21", surface="#23262b", surface2="#2c3036", hover="#363b42",
                     border="#3a3f47", text="#e8eaed", muted="#9aa0a8"),
    "Açık": dict(bg="#f2f3f7", surface="#ffffff", surface2="#eceef4", hover="#e0e3ec",
                 border="#d3d7e2", text="#1d1f27", muted="#6a7080"),
}

ACCENTS = {
    "Mor": "#7c5cff", "Mavi": "#3b82f6", "Turkuaz": "#14b8a6", "Yeşil": "#22c55e",
    "Turuncu": "#f97316", "Kırmızı": "#ef4444", "Pembe": "#ec4899",
}

TEMPLATE = """
QWidget { color:@text; font-size:13px; }
QMainWindow, QWidget#root { background:@bg; }
QDialog { background:@surface; }
QDialog#dialogFrame { background:@surface; border:1px solid @border; }
#root { background:@bg; }
#root[framed="true"] { border:1px solid @border; }
#chrome { background:@bg; }
#titlebar { background:@surface; border-bottom:1px solid @border; }
QToolButton#winbtn, QToolButton#winclose { border-radius:0; padding:0; min-width:46px; max-width:46px;
                                           min-height:40px; max-height:40px; }
QToolButton#winclose:hover { background:#e81123; }
QLabel#apptitle { color:@muted; }
#toast { background:@surface2; border:1px solid @border; border-left:3px solid @accent; }
#toast[level="error"] { border-left:3px solid #ef4444; }
#toast[level="warn"] { border-left:3px solid #f59e0b; }
QLabel#toasttext { color:@text; background:transparent; }
#controls, #playlist { background:@surface; }
#controls { border-top:1px solid @border; }
#controls[floating="true"] { background:@surface; border:1px solid @border; }
#playlist { border-left:1px solid @border; }

QLineEdit { background:@surface2; border:1px solid @border; border-radius:8px;
            padding:7px 10px; selection-background-color:@accent; selection-color:@on_accent; }
QLineEdit:focus { border-color:@accent; }

QPlainTextEdit, QTextEdit { background:transparent; color:@text; border:1px solid @border; border-radius:8px;
            padding:6px; selection-background-color:@accent; selection-color:@on_accent; }
QPlainTextEdit:focus, QTextEdit:focus { border-color:@accent; }

QPushButton { background:@surface2; border:1px solid @border; border-radius:8px; padding:7px 14px; }
QPushButton:hover { background:@hover; }
QPushButton:checked { background:@accent_soft; border-color:@accent; }

QPushButton#seg { background:@surface2; border:1px solid @border; padding:6px 8px; color:@muted; }
QPushButton#seg[pos="left"] { border-top-right-radius:0; border-bottom-right-radius:0; }
QPushButton#seg[pos="right"] { border-top-left-radius:0; border-bottom-left-radius:0; border-left-width:0; }
QPushButton#seg:hover:!checked { background:@hover; color:@text; }
QPushButton#seg:checked { background:@accent_soft; border-color:@accent; color:@text; font-weight:600; }

QToolButton { background:transparent; border:none; border-radius:8px; padding:6px; }
QToolButton:hover { background:@hover; }
QToolButton:checked { background:@accent_soft; }
QToolButton::menu-indicator { image:none; }
QToolButton#play { background:@accent; border-radius:20px; padding:9px; }
QToolButton#play:hover { background:@accent_hover; }

QComboBox { background:@surface2; border:1px solid @border; border-radius:8px;
            padding:6px 10px; min-width:64px; }
QComboBox:hover { background:@hover; }
QComboBox::drop-down { border:none; width:18px; }
QComboBox QAbstractItemView { background:@surface2; border:1px solid @border;
            selection-background-color:@accent; selection-color:@on_accent; outline:0; }

QCheckBox { spacing:8px; }
QCheckBox::indicator { width:16px; height:16px; border-radius:4px;
                       border:1px solid @border; background:@surface2; }
QCheckBox::indicator:checked { background:@accent; border-color:@accent; }

QTabWidget::pane { border:1px solid @border; border-radius:8px; top:-1px; }
QTabBar::tab { padding:8px 16px; background:transparent; color:@muted; border-bottom:2px solid transparent; }
QTabBar::tab:selected { color:@text; border-bottom:2px solid @accent; }
QTabBar::tab:hover:!selected { color:@text; }

QListWidget { background:transparent; border:none; outline:0; }
QListWidget::item { padding:8px 10px; border-radius:6px; }
QListWidget::item:selected { background:@accent_soft; color:@text; }
QListWidget::item:hover:!selected { background:@surface2; }

QScrollBar:vertical { background:transparent; width:6px; margin:2px 0; }
QScrollBar:horizontal { background:transparent; height:6px; margin:0 2px; }
QScrollBar::handle:vertical { background:@border; border-radius:3px; min-height:32px; }
QScrollBar::handle:horizontal { background:@border; border-radius:3px; min-width:32px; }
QScrollBar::handle:hover { background:@muted; }
QScrollBar::handle:pressed { background:@accent; }
QScrollBar::add-line, QScrollBar::sub-line { width:0; height:0; }
QScrollBar::add-page, QScrollBar::sub-page { background:transparent; }

QFrame#card { background:@surface2; border:1px solid @border; border-radius:12px; }
#card QComboBox, #card QPushButton, #card QLineEdit { background:@surface; }
#card QPushButton:hover, #card QComboBox:hover { background:@hover; }

QLabel#muted { color:@muted; font-size:12px; }
QLabel#title { font-weight:700; font-size:14px; }
QStatusBar { background:@bg; color:@muted; }
QStatusBar::item { border:none; }
QToolTip { background:@surface2; color:@text; border:1px solid @border; padding:4px; }
QSplitter::handle { background:@bg; }

QMenu { background:@surface2; border:1px solid @border; border-radius:8px; padding:6px; }
QMenu::item { padding:7px 22px 7px 14px; border-radius:6px; }
QMenu::item:selected { background:@accent; color:@on_accent; }
QMenu::separator { height:1px; background:@border; margin:5px 8px; }

QSlider::groove:horizontal { height:4px; background:@hover; border-radius:2px; }
QSlider::sub-page:horizontal { background:@accent; border-radius:2px; }
QSlider::handle:horizontal { background:@text; width:12px; height:12px; margin:-4px 0; border-radius:6px; }

#clipPanel { background:@surface; border-top:1px solid @border; }
QPushButton#chip { padding:5px 10px; }
QPushButton#primary { background:@accent; border:none; color:@on_accent; font-weight:600; padding:7px 18px; }
QPushButton#primary:hover { background:@accent_hover; }
QPushButton#updateBadge { background:@accent_soft; border:1px solid @accent; color:@text;
                         border-radius:12px; padding:3px 10px; font-weight:600; }
QPushButton#updateBadge:hover { background:@accent; color:@on_accent; }
QPushButton#primary:disabled { background:@surface2; color:@muted; }
QToolButton#nudge { background:@surface2; border:1px solid @border; border-radius:8px; padding:4px 0;
                    min-width:28px; font-size:15px; }
QToolButton#nudge:hover { background:@hover; }
QProgressBar { background:@surface2; border:none; border-radius:3px; }
QProgressBar::chunk { background:@accent; border-radius:3px; }
"""


def _mix(a: str, b: str, r: float) -> str:
    ca, cb = QColor(a), QColor(b)
    return QColor(int(ca.red() * r + cb.red() * (1 - r)),
                  int(ca.green() * r + cb.green() * (1 - r)),
                  int(ca.blue() * r + cb.blue() * (1 - r))).name()


# gelişmiş moddaki bölgeler: (anahtar, etiket). "subtitle" QSS'e değil mpv'ye uygulanır.
REGIONS = [("titlebar", "Üst bar"), ("sidebar", "Kenar çubuğu"), ("panel", "Oynatıcı paneli"), ("bg", "Arka plan"),
           ("button", "Düğmeler"), ("border", "Kenarlıklar"), ("active", "Aktif durumlar"), ("text", "Metin"),
           ("accent", "Vurgu"), ("subtitle", "Altyazı rengi")]
REGION_QSS = {
    "titlebar": "#titlebar {{ background:{}; }}",
    "sidebar": "#playlist {{ background:{}; }}",
    "panel": '#controls, #controls[floating="true"], #clipPanel {{ background:{}; }}',
    "button": "QPushButton, QComboBox {{ background:{}; }} QPushButton:checked {{ border-width:2px; }}",
}


def parse_overrides(raw: str) -> dict:
    """Kayıtlı JSON'dan yalnızca bilinen bölge + geçerli renkleri al; bozuksa boş."""
    try:
        data = json.loads(raw or "{}")
        keys = {k for k, _ in REGIONS}
        return {k: v for k, v in data.items() if k in keys and isinstance(v, str) and QColor(v).isValid()}
    except (ValueError, AttributeError):
        return {}


def build_qss(theme_name: str, accent: str, overrides: dict | None = None):
    """(qss, türetilmiş_renkler) döndürür."""
    ov = overrides or {}
    t = dict(THEMES.get(theme_name, THEMES["Gece"]))
    for key in ("bg", "border", "text"):
        t[key] = ov.get(key, t[key])
    accent = ov.get("accent", accent)
    c = QColor(accent)
    lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
    t["accent"] = c.name()
    t["accent_hover"] = c.lighter(115).name()
    t["accent_soft"] = ov.get("active") or _mix(accent, t["surface2"], 0.30)
    t["on_accent"] = "#000000" if lum > 165 else "#ffffff"
    qss = TEMPLATE
    for key in sorted(t, key=len, reverse=True):  # @accent_hover, @accent'ten önce değişmeli
        qss = qss.replace("@" + key, t[key])
    for key, rule in REGION_QSS.items():
        if key in ov:
            qss += "\n" + rule.format(ov[key])
    return qss, t
