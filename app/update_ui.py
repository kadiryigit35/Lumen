"""Arka planda sürüm denetimi ve kullanıcı onaylı Windows güncellemesi."""
import os
import sys
import time

from PySide6.QtCore import QObject, QStandardPaths, QTemporaryDir, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QHBoxLayout

from . import paths
from .i18n_widgets import QLabel, QMessageBox, QProgressBar, QPushButton
from .ui_chrome import StyledDialog
from .updates import API, MAX_METADATA, InstallerDownload, newer_release
from .version import __version__

INTERVAL = 12 * 60 * 60
STATUS = QNetworkRequest.HttpStatusCodeAttribute


def _request(url, *, download=False):
    request = QNetworkRequest(QUrl(url))
    request.setRawHeader(b"User-Agent", f"Lumen/{__version__}".encode("ascii"))
    request.setTransferTimeout(30000 if download else 12000)
    if not download:
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
    request.setAttribute(QNetworkRequest.RedirectPolicyAttribute,
                         QNetworkRequest.UserVerifiedRedirectPolicy if download else QNetworkRequest.ManualRedirectPolicy)
    return request


def _allowed_redirect(url):
    return (url.scheme() == "https" and not url.userInfo() and url.port(443) == 443
            and url.host() in {"release-assets.githubusercontent.com", "objects.githubusercontent.com"})


class UpdateChecker(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.cfg = window.cfg
        self.button = window.btn_update
        self.button.setEnabled(False)
        self.button.clicked.connect(self.show_release)
        self.network = None
        self.reply = self.release = self.dialog = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.check)
        self.configure()

    def configure(self):
        self.timer.stop()
        if not self.cfg.get("check_updates"):
            self.button.setEnabled(False)
            self.button.hide()
            if self.reply and not self.manual:
                self._cancel()
        elif paths.is_frozen():
            since = int(time.time()) - self.cfg.get("last_update_check")
            wait = INTERVAL - since if 0 <= since < INTERVAL else 0
            self.timer.start(max(5, wait) * 1000)

    def check(self, manual=False):
        if self.reply:
            self.manual |= manual
            return
        self.manual = manual
        if manual:
            self.window.status("Güncellemeler denetleniyor…", 2500)
        if self.network is None:
            self.network = QNetworkAccessManager(self)
        self.reply = self.network.get(_request(API))
        self.reply.setReadBufferSize(MAX_METADATA + 1)
        self.reply.readyRead.connect(self._limit_size)
        self.reply.finished.connect(self._checked)

    def _limit_size(self):
        if self.reply and self.reply.bytesAvailable() > MAX_METADATA:
            self.reply.abort()

    def _checked(self):
        reply, self.reply = self.reply, None
        if not reply:
            return
        reply.deleteLater()
        if self.manual and self.window._status_text == "Güncellemeler denetleniyor…":
            self.window.status("")
        try:
            if reply.error() != QNetworkReply.NoError or reply.attribute(STATUS) != 200:
                raise ValueError
            self.release = newer_release(bytes(reply.readAll()))
        except (ValueError, RecursionError):
            self.release = None
            self.button.setEnabled(False)
            self.button.hide()
            if self.manual:
                QMessageBox.warning(self.window, "Lumen", "GitHub'dan sürüm bilgisi alınamadı. Daha sonra tekrar dene.")
            if paths.is_frozen() and self.cfg.get("check_updates"):
                self.timer.start(3600000)
            return

        self.cfg.set("last_update_check", 0 if self.release else int(time.time()))
        if self.cfg.get("check_updates") and paths.is_frozen():
            self.timer.start(INTERVAL * 1000)
        if self.release:
            self.button.setText(f"Yeni sürüm {self.release.version}")
        available = bool(self.release) and self.cfg.get("check_updates")
        self.button.setEnabled(available)
        self.button.setVisible(available)
        if self.manual:
            if self.release:
                self.show_release()
            else:
                QMessageBox.information(self.window, "Lumen", f"Lumen {__version__} güncel.")

    def show_release(self):
        if self.release and not self.dialog:
            self.dialog = UpdateDialog(self.window, self.network, self.release)
            installed = self.dialog.exec()
            self.dialog.deleteLater()
            self.dialog = None
            if installed:
                self.window.close()

    def _cancel(self):
        reply, self.reply = self.reply, None
        if reply:
            reply.abort()
            reply.deleteLater()

    def shutdown(self):
        self.timer.stop()
        self._cancel()
        if self.dialog:
            self.dialog.reject()


class UpdateDialog(StyledDialog):
    def __init__(self, parent, network, release):
        super().__init__(parent, "Lumen güncellemesi")
        self.setMinimumWidth(460)
        self.release, self.network = release, network
        self.reply = self.folder = self.download = None
        self.body.addWidget(QLabel(f"Lumen {__version__}  →  {release.version}", objectName="title"))
        self.info = QLabel(wordWrap=True, objectName="muted")
        self.info.setMinimumHeight(3 * self.info.fontMetrics().lineSpacing())
        self.body.addWidget(self.info)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.hide()
        self.body.addWidget(self.bar)
        row = QHBoxLayout()
        self.body.addLayout(row)
        notes = QPushButton("Sürüm notları")
        notes.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(release.page)))
        row.addWidget(notes)
        row.addStretch()
        self.cancel = QPushButton("Daha sonra")
        self.cancel.clicked.connect(self.reject)
        row.addWidget(self.cancel)
        self.action = QPushButton("İndir", objectName="primary")
        self.action.clicked.connect(self._start)
        row.addWidget(self.action)
        self.finished.connect(self._cleanup)
        installed = sys.platform == "win32" and paths.is_frozen() and (paths.app_dir() / "installed.ini").is_file()
        if installed and release.sha256:
            self.info.setText(f"GitHub'dan {release.size / 2**20:.1f} MiB indirilecek. Kurulum için tekrar onay istenecek.")
        else:
            self.info.setText("Bu sürümün indirme seçeneklerini GitHub'da görebilirsin.")
            self.action.hide()
            notes.setText("GitHub'da aç")

    def _start(self):
        root = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        self.folder = QTemporaryDir(f"{root}/Lumen-{self.release.version}-XXXXXX")
        try:
            if not root or not self.folder.isValid():
                raise OSError
            self.download = InstallerDownload(self.folder.path(), self.release)
        except OSError:
            self._failed()
            return
        self.cancel.setText("İptal")
        self.action.hide()
        self.bar.show()
        self.info.setText("Kurulum dosyası GitHub'dan indiriliyor…")
        self.reply = self.network.get(_request(self.release.download, download=True))
        self.reply.setReadBufferSize(512 * 1024)
        self.reply.redirected.connect(self._redirect)
        self.reply.readyRead.connect(self._read)
        self.reply.finished.connect(self._finished)

    def _redirect(self, url):
        if not self.reply:
            return
        if _allowed_redirect(url):
            self.reply.redirectAllowed.emit()
        else:
            self._failed()

    def _read(self):
        if not self.reply or self.reply.attribute(STATUS) != 200:
            return
        try:
            count = self.download.write(bytes(self.reply.readAll()))
            self.bar.setValue(100 * count // self.release.size)
        except (ValueError, OSError):
            self._failed()

    def _finished(self):
        if not self.reply:
            return
        if self.reply.error() != QNetworkReply.NoError or self.reply.attribute(STATUS) != 200:
            self._failed()
            return
        self._read()
        if not self.reply:
            return
        self.reply.deleteLater()
        self.reply = None
        try:
            self.download.finish()
        except (ValueError, OSError):
            self._failed()
            return
        self.info.setText("Dosya doğrulandı. Kurulum Lumen'i kapatır ve devam eden işlemleri durdurur.")
        self.cancel.setText("Vazgeç")
        self.action.setText("Lumen'i kapat ve kur")
        self.action.clicked.disconnect(self._start)
        self.action.clicked.connect(self._install)
        self.action.show()

    def _install(self):
        self.action.setEnabled(False)
        try:
            os.startfile(str(self.download.prepare()))
        except (OSError, ValueError):
            self._failed()
            return
        self.folder.setAutoRemove(False)
        self.accept()

    def _failed(self):
        self._cleanup()
        self.action.hide()
        self.bar.hide()
        self.cancel.setText("Kapat")
        self.info.setText("Güncelleme tamamlanamadı. Sürüm notlarından GitHub sayfasını açabilirsin.")

    def _cleanup(self):
        reply, self.reply = self.reply, None
        if reply:
            reply.abort()
            reply.deleteLater()
        if self.download:
            try:
                self.download.file.close()
            except OSError:
                pass
            self.download = None
        if self.folder and self.folder.autoRemove():
            self.folder.remove()
            self.folder = None
