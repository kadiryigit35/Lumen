"""Şarkı sözlerini SRT olarak dışa aktarma: Whisper (ayrı süreçte) → kelime / 2-3 kelime / cümle altyazısı."""
import json
import shutil
import subprocess
import uuid
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit

from . import resolver
from .i18n_widgets import QComboBox, QFileDialog, QLabel, QMessageBox, QProgressBar, QPushButton
from .subtrans.probe import NOWIN, media_tool_environment
from .subtrans.proc import WorkerProcess
from .subtrans.service import TMP_ROOT
from .subtrans.stt import _fmt_ts, build_audio_cmd, installed_model
from .ui_chrome import StyledDialog

GROUPS = [("Cümle cümle", 0), ("3 kelimelik", 3), ("2 kelimelik", 2), ("Kelime kelime", 1)]
MAX_GAP = 0.6       # sn: bundan uzun susmada kelime grubu bölünür


def to_srt(segments, size: int) -> str:
    """size=0: cümle (Whisper parçası); 1-3: en fazla o kadar kelime. Gruplar cümle sınırını aşmaz."""
    cues = []
    for seg in segments:
        words = seg.get("words") or []
        # Kısmi kelime hizalaması, cümlede olup listede olmayan sözcükleri silmesin.
        aligned = "".join(w[2] for w in words)
        if not size or not words or "".join(aligned.split()) != "".join(seg["text"].split()):
            cues.append((seg["start"], seg["end"], seg["text"]))
            continue
        first = len(cues)
        group = []
        for word in words:
            if group and (len(group) == size or word[0] - group[-1][1] > MAX_GAP):
                cues.append((group[0][0], group[-1][1], " ".join(w[2] for w in group)))
                group = []
            group.append(word)
        cues.append((group[0][0], group[-1][1], " ".join(w[2] for w in group)))
        # Son kelimeler aynı ana yığılmışsa cümlenin sonundan geriye doğru
        # yer aç. Sonraki cümleye veya dosyanın dışına taşmasınlar.
        limit = max(seg["end"], words[-1][1])
        for i in range(len(cues) - 1, first - 1, -1):
            a, b, text = cues[i]
            start = max(words[0][0], min(a, limit - 0.05))
            cues[i] = (start, min(b, limit), text)
            limit = start
    lines = []
    end = 0.0
    for i, (a, b, text) in enumerate(cues, 1):
        start = max(a, end)
        end = max(b, start + 0.05)
        lines.append(f"{i}\n{_fmt_ts(start)} --> {_fmt_ts(end)}\n{text}\n\n")
    return "".join(lines)


class LyricsJob(QThread):
    progress = Signal(int, str)
    done = Signal(list)
    failed = Signal(str)

    def __init__(self, source, model, parent=None, *, ff_index=None):
        super().__init__(parent)
        self.source, self.model = source, model
        self.ff_index = ff_index
        self._cancel = False
        self._ffmpeg = None
        self._worker = None

    def cancel(self):
        self._cancel = True
        if self._ffmpeg is not None and self._ffmpeg.poll() is None:
            self._ffmpeg.terminate()
        if self._worker is not None:
            self._worker.terminate()

    def run(self):
        work = TMP_ROOT / uuid.uuid4().hex
        try:
            work.mkdir(parents=True)
            wav, out = work / "audio.wav", work / "lyrics.json"
            self.progress.emit(3, "Ses ayıklanıyor…")
            self._ffmpeg = subprocess.Popen(
                build_audio_cmd(self.source, wav, ff_index=self.ff_index), stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NOWIN, env=media_tool_environment())
            error = self._ffmpeg.communicate()[1]
            if self._cancel:
                return
            if self._ffmpeg.returncode or not wav.is_file():
                self.failed.emit("Ses ayıklanamadı: " + error.decode("utf-8", "replace")[-240:])
                return
            result = None
            for extra in ([], ["--cpu"]):       # GPU süreci çökerse CPU ile bir kez daha
                if self._cancel:
                    return
                args = ["lyrics", "--audio", str(wav), "--dst", str(out), "--model", self.model, *extra]
                self._worker = WorkerProcess(args, work / "lyrics.log")
                result = self._worker.run(lambda pct, msg: self.progress.emit(pct, msg))
                if result and result.get("t") == "done":
                    break
            if self._cancel:
                return
            if result and result.get("t") == "done":
                self.done.emit(json.loads(out.read_text(encoding="utf-8")))
            else:
                self.failed.emit(result["msg"] if result and result.get("msg")
                                 else "Ses tanıma süreci beklenmedik şekilde sonlandı.")
        except Exception as e:
            if not self._cancel:
                self.failed.emit(f"Beklenmeyen hata: {e}")
        finally:
            shutil.rmtree(work, ignore_errors=True)


class LyricsDialog(StyledDialog):
    def __init__(self, parent, source, model, *, ff_index=None):
        super().__init__(parent, "Şarkı sözleri")
        self.setModal(False)            # müzik çalmaya devam ederken kullanılabilsin
        self.setMinimumSize(520, 520)
        self._source, self._segments = source, None

        self.body.addWidget(QLabel(Path(source).name))
        row = QHBoxLayout()
        row.addWidget(QLabel("Zaman damgası"))
        self.group = QComboBox()
        for label, size in GROUPS:
            self.group.addItem(label, size)
        self.group.currentIndexChanged.connect(self._render)
        row.addWidget(self.group, 1)
        self.body.addLayout(row)
        self.note = QLabel("Sözler taslaktır; kaydetmeden önce kontrol et. Gruplamayı değiştirmek elle "
                           "yaptığın düzeltmeleri sıfırlar.", wordWrap=True, objectName="muted")
        self.body.addWidget(self.note)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.body.addWidget(self.bar)
        self.status_lbl = QLabel("", wordWrap=True, objectName="muted")
        self.body.addWidget(self.status_lbl)
        self.text = QPlainTextEdit()
        self.body.addWidget(self.text, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.btn_save = QPushButton("SRT olarak kaydet…")
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self._save)
        close = QPushButton("Kapat")
        close.clicked.connect(self.reject)
        buttons.addWidget(self.btn_save)
        buttons.addWidget(close)
        self.body.addLayout(buttons)

        self.job = LyricsJob(source, model, self, ff_index=ff_index)
        self.job.progress.connect(self._on_progress)
        self.job.done.connect(self._on_done)
        self.job.failed.connect(self._on_failed)
        self.job.start()

    def _on_progress(self, pct, msg):
        self.bar.setValue(pct)
        self.status_lbl.setText(msg)

    def _on_done(self, segments):
        self._segments = segments
        self.bar.hide()
        self.status_lbl.hide()
        self.btn_save.setEnabled(True)
        self._render()

    def _on_failed(self, msg):
        self.bar.hide()
        self.status_lbl.setText(msg)

    def _render(self, *_):
        if self._segments:
            self.text.setPlainText(to_srt(self._segments, self.group.currentData()))

    def _save(self):
        default = str(Path(self._source).with_suffix(".srt"))
        path, _ = QFileDialog.getSaveFileName(self, "SRT olarak kaydet", default, "SRT (*.srt)")
        if not path:
            return
        if not path.lower().endswith(".srt"):
            path += ".srt"
        try:
            Path(path).write_text(self.text.toPlainText(), encoding="utf-8-sig")
        except OSError as e:
            QMessageBox.warning(self, "Şarkı sözleri", f"Altyazı kaydedilemedi: {e}")
            return
        self.status_lbl.setText(f"Kaydedildi: {path}")
        self.status_lbl.show()

    def cancel(self):
        self.job.cancel()
        self.job.wait(5000)

    def done(self, r):
        self.cancel()
        super().done(r)


def open_lyrics(window):
    """Menüden çağrılır: ilk seferde donanım uyarısı, model yoksa indirme onayı, sonra pencere."""
    dialog = getattr(window, "_lyrics_dlg", None)
    if dialog is not None and dialog.isVisible():
        dialog.raise_()
        return
    source = window.source
    if not source or window.kind == "image" or resolver.is_url(source):
        return
    track = next((t for t in window.backend.tracks("audio") if t["selected"]), None)
    if not track:
        window.status("Seçili ses parçası bulunamadı.", 5000, "warn")
        return
    ff_index = track.get("ff_index")
    if track.get("external"):
        source = track.get("external_filename")
        if not source or resolver.is_url(source) or not Path(source).is_file():
            window.status("Harici ses kaynağı bulunamadı.", 5000, "warn")
            return
        ff_index = None
    model = installed_model("auto", prefer_small=True)
    if not window.cfg.get("lyrics_warned"):
        answer = QMessageBox.warning(
            window, "Şarkı sözleri",
            "Bu özellik orta ve üstü bilgisayarlar içindir; işlem sürerken bilgisayar yavaşlayabilir. "
            "Şarkılarda sözler konuşmaya göre daha hatalı çıkar.",
            QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel)
        if answer != QMessageBox.Ok:
            return
        window.cfg.set("lyrics_warned", True)
    if model is None:
        if window.model_service.busy:
            window.status("Model indiriliyor…", 4000)
            return
        answer = QMessageBox.question(
            window, "Şarkı sözleri",
            "Bu özellik için Whisper small modelini indirmeniz gerekiyor (yaklaşık 485 MB). Onaylıyor musunuz?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            window.model_service.download("small")
            window.status("Model indiriliyor. Bitince sözleri yeniden dışa aktar.", 6000)
        return
    window._lyrics_dlg = LyricsDialog(window, source, model, ff_index=ff_index)
    window._lyrics_dlg.show()
