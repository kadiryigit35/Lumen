"""Arayüz dili. Kaynak metinler Türkçedir; diğer diller görüntüleme anında sözlükten çevrilir.
İç mantık (karşılaştırmalar, ayar değerleri) Türkçe kaynak metinle çalışmaya devam eder.

Sözlük satırındaki {} değişken kısımdır; yakalanan parça da ayrıca çevrilir."""
import re
from functools import lru_cache

from PySide6 import QtWidgets as W
from PySide6.QtCore import QEvent, QObject

from .i18n_en import TABLE

LANGUAGES = [("Türkçe", "tr"), ("English", "en")]
ITEM_ROLE, TIP_ROLE = 0x0100 + 50, 3     # Qt.UserRole + 50, Qt.ToolTipRole

_lang = "tr"
_filter = None
_listeners = []
_exact, _patterns = {}, []


def _build():
    for line in TABLE.strip("\n").split("\n"):
        src, _, dst = line.partition("¦")
        if "{}" in src:
            rx = "^" + "(.*?)".join(re.escape(p) for p in src.split("{}")) + "$"
            _patterns.append((len(src.replace("{}", "")), re.compile(rx), dst))
        else:
            _exact[src] = dst
    _patterns.sort(key=lambda p: -p[0])   # en özgül kalıp önce


_build()


def language():
    return _lang


@lru_cache(maxsize=4096)
def _translate(text, depth=0):
    if text in _exact:
        return _exact[text]
    for sep in ("\n", "\t", ";;"):
        if sep in text:
            return sep.join(_translate(p, depth) for p in text.split(sep))
    if depth < 3:
        for _n, rx, dst in _patterns:
            m = rx.match(text)
            if m:
                parts = dst.split("{}")
                groups = [_translate(g, depth + 1) for g in m.groups()]
                return parts[0] + "".join(g + p for g, p in zip(groups, parts[1:]))
    return text


def tr(text):
    if _lang == "tr" or not text or not isinstance(text, str) or not any(c.isalpha() for c in text):
        return text
    return _translate(text)


def put(obj, setter, key, src):
    """Kaynağı sakla, çevirisini yaz (canlı dil değişimi için)."""
    out = tr(src)
    obj.setProperty(key + "_src", src)
    obj.setProperty(key + "_out", out)
    setter(out)


def _sync(obj, getter, setter, key):
    cur = getter()
    if not cur:
        return
    src = obj.property(key + "_src") if cur == obj.property(key + "_out") else cur
    out = tr(src)
    if out != cur or src != cur:
        obj.setProperty(key + "_src", src)
        obj.setProperty(key + "_out", out)
        setter(out)


def apply(w):
    # Daima Qt taban metotları çağrılır: i18n_widgets sınıflarının kaynağı ezilmesin
    _sync(w, w.toolTip, lambda s: W.QWidget.setToolTip(w, s), "tip")
    if isinstance(w, W.QLabel):
        _sync(w, w.text, lambda s: W.QLabel.setText(w, s), "txt")
    elif isinstance(w, W.QAbstractButton):
        _sync(w, w.text, lambda s: W.QAbstractButton.setText(w, s), "txt")
    elif isinstance(w, W.QLineEdit):
        _sync(w, w.placeholderText, lambda s: W.QLineEdit.setPlaceholderText(w, s), "ph")
    elif isinstance(w, W.QProgressBar):
        _sync(w, w.format, lambda s: W.QProgressBar.setFormat(w, s), "fmt")
    elif isinstance(w, W.QComboBox) and not isinstance(w, W.QFontComboBox):
        for i in range(w.count()):
            src = w.itemData(i, ITEM_ROLE)
            if src:
                W.QComboBox.setItemText(w, i, tr(src))
    elif isinstance(w, W.QTabWidget):
        for i, src in enumerate(getattr(w, "_srcs", [])):
            W.QTabWidget.setTabText(w, i, tr(src))
    if isinstance(w, W.QDialog):
        _sync(w, w.windowTitle, w.setWindowTitle, "win")
    for a in w.actions():
        _sync(a, a.text, a.setText, "act")


class _ShowFilter(QObject):
    """Qt'nin kendi oluşturduğu düğme / etiketleri (QDialogButtonBox, QFormLayout…) gösterilirken çevirir."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Show and isinstance(obj, W.QWidget):
            apply(obj)
        return False


def on_change(fn):
    _listeners.append(fn)


def set_language(code):
    global _lang, _filter
    code = code if code in ("tr", "en") else "tr"
    app = W.QApplication.instance()
    changed, _lang = code != _lang, code
    _translate.cache_clear()
    if app is None:
        return
    if code != "tr" and _filter is None:
        _filter = _ShowFilter(app)
        app.installEventFilter(_filter)
    elif code == "tr" and _filter is not None:
        app.removeEventFilter(_filter)
        _filter = None
    if changed:
        for w in app.allWidgets():
            apply(w)
        for fn in list(_listeners):
            try:
                fn()
            except RuntimeError:     # silinmiş pencere
                _listeners.remove(fn)
