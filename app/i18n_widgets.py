"""Metinlerini dile göre çeviren Qt sınıfları. Adlar Qt ile aynıdır: modüller bunları PySide6
içe aktarımının ardından alır, böylece çağrı yerleri değişmez ve QSS tür seçicileri çalışmaya devam eder."""
from PySide6 import QtWidgets as W

from . import i18n


def _first_str(args, base, setter, key):
    """Kurucudaki ilk metin argümanını kaynak olarak sakla ve çevir."""
    for a in args:
        if isinstance(a, str):
            i18n.put(base, setter, key, a)
            return


class _Tip:
    def setToolTip(self, s):
        i18n.put(self, lambda t: W.QWidget.setToolTip(self, t), "tip", s)


class QLabel(_Tip, W.QLabel):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        _first_str(args, self, lambda t: W.QLabel.setText(self, t), "txt")

    def setText(self, s):
        i18n.put(self, lambda t: W.QLabel.setText(self, t), "txt", s)


class _Button(_Tip):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        _first_str(args, self, lambda t: W.QAbstractButton.setText(self, t), "txt")

    def setText(self, s):
        i18n.put(self, lambda t: W.QAbstractButton.setText(self, t), "txt", s)


class QPushButton(_Button, W.QPushButton):
    pass


class QToolButton(_Button, W.QToolButton):
    pass


class QCheckBox(_Button, W.QCheckBox):
    pass


class QProgressBar(_Tip, W.QProgressBar):
    def setFormat(self, s):
        i18n.put(self, lambda t: W.QProgressBar.setFormat(self, t), "fmt", s)


class QComboBox(_Tip, W.QComboBox):
    def addItem(self, *args):
        src = args[0] if isinstance(args[0], str) else None
        if src is None:
            return super().addItem(*args)
        super().addItem(i18n.tr(src), *args[1:])
        super().setItemData(self.count() - 1, src, i18n.ITEM_ROLE)

    def setItemData(self, index, value, *role):
        if role and int(role[0]) == i18n.TIP_ROLE:
            value = i18n.tr(value)
        super().setItemData(index, value, *role)

    def setPlaceholderText(self, s):
        super().setPlaceholderText(i18n.tr(s))


class QTabWidget(W.QTabWidget):
    def addTab(self, page, label):
        if not hasattr(self, "_srcs"):
            self._srcs = []
        self._srcs.append(label)
        return super().addTab(page, i18n.tr(label))


class QMenu(W.QMenu):
    def addAction(self, *args):
        if not args or not isinstance(args[0], str):
            return super().addAction(*args)
        action = super().addAction(i18n.tr(args[0]), *args[1:])
        action.setProperty("act_src", args[0])
        action.setProperty("act_out", action.text())
        return action

    def addMenu(self, *args):
        if not args or not isinstance(args[0], str):
            return super().addMenu(*args)
        sub = QMenu(self)
        i18n.put(sub.menuAction(), sub.menuAction().setText, "act", args[0])
        super().addMenu(sub)
        return sub


class QMessageBox(W.QMessageBox):
    def __init__(self, *args, **kw):
        super().__init__(*[i18n.tr(a) if isinstance(a, str) else a for a in args], **kw)

    def setText(self, s):
        super().setText(i18n.tr(s))

    def setInformativeText(self, s):
        super().setInformativeText(i18n.tr(s))

    def addButton(self, *args):
        return super().addButton(*[i18n.tr(a) if isinstance(a, str) else a for a in args])

    @staticmethod
    def information(parent, title, text, *args):
        return W.QMessageBox.information(parent, i18n.tr(title), i18n.tr(text), *args)

    @staticmethod
    def warning(parent, title, text, *args):
        return W.QMessageBox.warning(parent, i18n.tr(title), i18n.tr(text), *args)

    @staticmethod
    def question(parent, title, text, *args):
        return W.QMessageBox.question(parent, i18n.tr(title), i18n.tr(text), *args)


class QFileDialog(W.QFileDialog):
    @staticmethod
    def _args(args):
        """(parent, başlık, klasör/dosya, filtre): başlık ve filtre çevrilir, yol olduğu gibi kalır."""
        out = list(args)
        if len(out) > 1:
            out[1] = i18n.tr(out[1])
        if len(out) > 3:
            parts = []
            for f in out[3].split(";;"):
                name, sep, patterns = f.partition(" (")
                parts.append(i18n.tr(name) + sep + patterns)
            out[3] = ";;".join(parts)
        return out

    @staticmethod
    def getOpenFileName(*args):
        return W.QFileDialog.getOpenFileName(*QFileDialog._args(args))

    @staticmethod
    def getOpenFileNames(*args):
        return W.QFileDialog.getOpenFileNames(*QFileDialog._args(args))

    @staticmethod
    def getSaveFileName(*args):
        return W.QFileDialog.getSaveFileName(*QFileDialog._args(args))
