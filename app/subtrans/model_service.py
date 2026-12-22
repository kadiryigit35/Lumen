"""Tercihler'deki NLLB-200 ve Whisper model yönetimi.

İndirme, arayüzü dondurmamak ve iptal edilebilmek için QThread içinden başlatılan ayrı bir işlemde
(huggingface_hub.snapshot_download) çalışır.
"""
from __future__ import annotations

import shutil

from PySide6.QtCore import QObject, QThread, Signal

from ..paths import data_dir
from . import model_manager, stt
from .proc import WorkerProcess


class _DownloadJob(QThread):
    progress = Signal(int, str)
    done = Signal()
    failed = Signal(str)

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.model = model
        args = ["download"] if model == "nllb" else ["download-stt", "--model", model]
        self._wp = WorkerProcess(args, data_dir() / "model_download.log")

    def cancel(self):
        self._wp.terminate()

    def run(self):
        try:
            result = self._wp.run(lambda pct, msg: self.progress.emit(pct, msg))
            if self._wp.cancelled:
                return
            if result and result.get("t") == "done":
                self.done.emit()
            elif result and result.get("t") == "error":
                self.failed.emit(result["msg"])
            else:
                self.failed.emit("İndirme süreci beklenmedik şekilde sonlandı "
                                 f"(ayrıntı: {data_dir() / 'model_download.log'}).")
        except Exception as e:
            if not self._wp.cancelled:
                self.failed.emit(f"Beklenmeyen hata: {e}")


class ModelService(QObject):
    progress = Signal(int, str)
    state_changed = Signal()        # indirme başladı/bitti/iptal/hata ya da model silindi
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._job: _DownloadJob | None = None

    # --- durum ---
    @property
    def busy(self) -> bool:
        return self._job is not None

    @property
    def active_model(self) -> str | None:
        return self._job.model if self._job else None

    def installed(self, model) -> bool:
        return model_manager.is_installed() if model == "nllb" else stt.is_installed(model)

    def size_text(self, model) -> str:
        mb = model_manager._dir_bytes(self.path(model)) / (1024 * 1024)
        return f"{mb:.0f} MB"

    def path(self, model):
        return model_manager.model_dir() if model == "nllb" else stt.whisper_dir(model)

    # --- işlemler ---
    def download(self, model):
        if self.busy or self.installed(model):
            return
        job = _DownloadJob(model, self)
        job.progress.connect(lambda p, m, j=job: self._job is j and self.progress.emit(p, m))
        job.done.connect(lambda j=job: self._on_done(j))
        job.failed.connect(lambda m, j=job: self._on_failed(j, m))
        self._job = job
        job.start()
        self.state_changed.emit()

    def cancel(self):
        """Devam eden indirmeyi iptal et (yarım dosyalar bir sonraki denemede kaldığı yerden sürer)."""
        job, self._job = self._job, None
        if job is not None:
            job.cancel()
            job.wait(5000)
        self.state_changed.emit()

    def remove(self, model) -> bool:
        if self.busy:
            return False
        if model == "nllb":
            model_manager.remove()
        else:
            path = self.path(model)
            shutil.rmtree(path, ignore_errors=True)
            shutil.rmtree(path.with_name(path.name + ".partial"), ignore_errors=True)
        self.state_changed.emit()
        return True

    def shutdown(self):
        """Uygulama kapanırken: işçi işlemi arkada kalmasın."""
        job, self._job = self._job, None
        if job is not None:
            job.cancel()
            job.wait(3000)

    def _on_done(self, job):
        if job is not self._job:
            return
        self._job = None
        self.state_changed.emit()
        self.finished_ok.emit()

    def _on_failed(self, job, msg):
        if job is not self._job:
            return
        self._job = None
        self.state_changed.emit()
        self.failed.emit(msg)
