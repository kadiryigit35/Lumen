"""Çeviri servisi: arayüz ile arka plan işleri arasındaki köprü.

İki kaynak yolu vardır, ikisi de aynı NLLB-200 çevirisine bağlanır:

  A) Altyazıdan:  start() → [_PrepareJob: harici URL/dosya indir ya da ffprobe+ffmpeg ile gömülü altyazıyı çıkar]
  B) Sesten:      start_stt() → [_SttJob: ffmpeg ile sesi ayıkla → AYRI işlemde faster-whisper → source.srt]

         ├─ kaynak dil = hedef dil → metin doğrudan altyazı olur
         ├─ model kurulu değil → kullanıcı Tercihler'den indirmeli
         └─ model kurulu       → [_TranslateJob: ayrı işlemde çeviri] → finished_ok / failed
"""
from __future__ import annotations

import atexit
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
import pysrt

from .. import resolver
from ..paths import data_dir, nllb_dir
from .langs import TARGETS, iso_to_nllb
from .model_manager import is_installed
from .probe import NOWIN, SubtitleError, fetch_subtitle_srt, media_tool_environment, prepare_source_srt
from .proc import WorkerProcess
from .stt import build_audio_cmd

TMP_ROOT = Path(tempfile.gettempdir()) / "lumen_subs"
_PROGRESS_LINE = re.compile(r"^([A-Za-z_0-9]+)=(.*)$")
LIVE_SECONDS = 30            # olağan parça uzunluğu
LIVE_RAMP = (0, 12, 32)      # başlangıç / atlama noktasından: 12 sn, 20 sn, sonra 30'ar sn
LIVE_OVERLAP = 3             # sınırdaki cümle yarım kalmasın diye fazladan dinlenen süre
LIVE_AHEAD = 4               # oynatılan yerin önünde hazır tutulacak parça sayısı


@dataclass
class _LiveAudio:
    source: str
    lang: str
    headers: list
    ff_index: int | None
    duration: float
    model: str
    directory: Path
    boundaries: list
    completed: dict = field(default_factory=dict)
    active: int | None = None
    position: float | None = None
    started: float = 0.0          # süren parçanın başlama anı
    cost: float = 0.0             # son parçanın işlenme süresi (sn)


def purge_stale(max_age_s: int = 86400):
    """Önceki oturumlardan kalan geçici klasörleri sil."""
    if not TMP_ROOT.exists():
        return
    for d in TMP_ROOT.iterdir():
        try:
            if time.time() - d.stat().st_mtime > max_age_s:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


class _PrepareJob(QThread):
    """Hafif adım (model yüklenmeden): kaynak altyazıyı .srt olarak hazırlar.
    Önce harici altyazı (sub_src: URL ya da dosya) denenir; olmazsa videodaki gömülü akıştan çıkarılır."""
    prepared = Signal(str, str)      # source.srt, NLLB kaynak dil kodu
    failed = Signal(str)

    def __init__(self, stream, work_dir, sub_src, headers, sub_lang, sub_index, parent=None):
        super().__init__(parent)
        self.stream, self.work_dir = stream, work_dir
        self.sub_src, self.headers = sub_src, headers
        self.sub_lang, self.sub_index = sub_lang or "", sub_index
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            raw = src_code = None
            fetch_err = None
            if self.sub_src:
                try:
                    raw, src_code = fetch_subtitle_srt(self.sub_src, self.work_dir, self.headers, self.sub_lang)
                except SubtitleError as e:
                    fetch_err = e
                    print(f"[Çeviri] harici altyazı alınamadı, gömülü akış deneniyor: {e}", flush=True)
            if raw is None and not self._cancel:
                try:
                    raw, src_code = prepare_source_srt(self.stream, self.work_dir, prefer_lang=self.sub_lang or None,
                                                       headers=self.headers, ff_index=self.sub_index)
                except SubtitleError as e:
                    raise fetch_err or e      # harici altyazı hatası daha açıklayıcı
            if not self._cancel:
                self.prepared.emit(str(raw), src_code or iso_to_nllb(self.sub_lang))
        except SubtitleError as e:
            if not self._cancel:
                self.failed.emit(str(e))
        except Exception as e:
            if not self._cancel:
                self.failed.emit(f"Beklenmeyen hata: {e}")


class _SttJob(QThread):
    """Sesten metin: (1) ffmpeg ile sesi 16 kHz mono WAV'a ayıkla (hafif), (2) faster-whisper'ı AYRI işlemde çalıştır
    (kurulu model ve GPU/CPU orada seçilir; iş bitince RAM/VRAM tamamen boşalır)."""
    progress = Signal(int, str)
    prepared = Signal(str, str)      # source.srt (konuşulan dilde), NLLB kaynak dil kodu
    failed = Signal(str)

    def __init__(self, src, headers, ff_index, duration, model, work_dir: Path, parent=None, *, start=None):
        super().__init__(parent)
        self.src, self.headers, self.ff_index = src, headers, ff_index
        self.duration = float(duration or 0.0)
        self.start_at = start
        self.work_dir = work_dir
        self.wav = work_dir / "audio.wav"
        self.srt = work_dir / "source.srt"
        self._ff = None
        self._cancel = False
        args = ["stt", "--audio", str(self.wav), "--dst", str(self.srt), "--model", model or "auto"]
        if start is not None:
            args.append("--live-chunk")
        self._wp = WorkerProcess(args, work_dir / "stt.log")
        self._cpu_wp = WorkerProcess([*args, "--cpu"], work_dir / "stt-cpu.log")

    def cancel(self):
        self._cancel = True
        p = self._ff
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except OSError:
                pass
        self._wp.terminate()
        self._cpu_wp.terminate()

    def _extract(self):
        cmd = build_audio_cmd(self.src, self.wav, resolver.is_url(self.src), self.headers, self.ff_index,
                              start=self.start_at, length=self.duration if self.start_at is not None else None)
        tail = []
        try:
            self._ff = subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", creationflags=NOWIN,
                env=media_tool_environment())
        except OSError as e:
            raise SubtitleError(f"ffmpeg başlatılamadı: {e}")
        if self._cancel:
            self.cancel()
        for line in self._ff.stdout:
            line = line.strip()
            m = _PROGRESS_LINE.match(line)
            if m:
                key, val = m.groups()
                if key in ("out_time_us", "out_time_ms") and val.lstrip("-").isdigit() and self.duration > 0:
                    done = max(0, int(val)) / 1e6
                    self.progress.emit(3 + min(10, int(10 * done / self.duration)), "Ses ayıklanıyor…")
            elif line:
                tail.append(line)
                del tail[:-4]
        code = self._ff.wait()
        if self._cancel:
            return
        if (code != 0 or not self.wav.exists()
                or self.start_at is None and self.wav.stat().st_size < 4096):
            raise SubtitleError("Ses ayıklanamadı: "
                                + (" | ".join(tail)[:240] or "videoda ses akışı bulunamadı ya da ses boş"))

    def run(self):
        try:
            self.progress.emit(3, "Ses ayıklanıyor…")
            self._extract()
            if self._cancel:
                return
            if self.start_at is not None and self.wav.stat().st_size < 4096:
                self.srt.write_text("", encoding="utf-8")
                self.prepared.emit(str(self.srt), "")
                return
            self.progress.emit(14, "Ses tanıma başlatılıyor…")
            def report(pct, msg):
                self.progress.emit(14 + int(pct * 0.56), msg)

            result = self._wp.run(report)
            if self._cancel or self._wp.cancelled:
                return
            log_path = self._wp.log_path
            if result is None:
                # CUDA/cuDNN can abort the native process before Python can catch the error.
                self.progress.emit(14, "Ses tanıma süreci durdu, CPU ile yeniden deneniyor…")
                result = self._cpu_wp.run(report)
                log_path = self._cpu_wp.log_path
            if self._cancel:
                return
            if result and result.get("t") == "done":
                self.prepared.emit(result["path"], result.get("nllb") or "")
            elif result and result.get("t") == "error":
                self.failed.emit(result["msg"])
            else:
                self.failed.emit("Ses tanıma süreci beklenmedik şekilde sonlandı "
                                 f"(ayrıntı: {log_path}).")
        except SubtitleError as e:
            if not self._cancel:
                self.failed.emit(str(e))
        except Exception as e:
            if not self._cancel:
                self.failed.emit(f"Beklenmeyen hata: {e}")
        finally:
            try:
                self.wav.unlink(missing_ok=True)      # büyük geçici ses dosyasını hemen sil
            except OSError:
                pass


class _TranslateJob(QThread):
    progress = Signal(int, str)
    partial = Signal(str)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, raw: str, src_code: str, lang: str, work_dir: Path, parent=None, *, live=False,
                 start_ms=0):
        super().__init__(parent)
        self.work_dir = work_dir
        self.dst = work_dir / f"translated_{lang}.srt"
        self._wp = WorkerProcess(
            ["translate", "--src", raw, "--dst", str(self.dst), "--src-lang", src_code,
             "--tgt-lang", TARGETS[lang][1], "--model-dir", str(nllb_dir()),
             *(["--live-chunk"] if live else []), "--start-ms", str(int(start_ms))],
            work_dir / "worker.log")
        self._wp.on_partial = lambda: self.partial.emit(str(self.dst))

    def cancel(self):
        self._wp.terminate()

    def run(self):
        try:
            self.progress.emit(8, "Çeviri süreci başlatılıyor…")
            result = self._wp.run(lambda pct, msg: self.progress.emit(pct, msg))
            if self._wp.cancelled:
                return
            if result and result.get("t") == "done":
                self.done.emit(result["path"])
            elif result and result.get("t") == "error":
                self.failed.emit(result["msg"])
            else:
                self.failed.emit("Çeviri süreci beklenmedik şekilde sonlandı "
                                 f"(ayrıntı: {self.work_dir / 'worker.log'}).")
        except Exception as e:
            if not self._wp.cancelled:
                self.failed.emit(f"Beklenmeyen hata: {e}")


class SubtitleTranslateService(QObject):
    progress = Signal(int, str)
    finished_ok = Signal(str, str)      # (translated_<dil>.srt yolu, dil kodu)
    failed = Signal(str)
    live_ready = Signal(str, str)
    partial_ready = Signal(str, str)   # çeviri sürerken hazır olan kısım (yol, dil)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._job = None
        self._work_dir: Path | None = None
        self._leftovers: list[Path] = []   # mpv kilitlediği için silinemeyen klasörler
        self._lang = ""
        self._working = False
        self._stt = False
        self._live: _LiveAudio | None = None
        purge_stale()
        atexit.register(self.cleanup_all)

    @property
    def busy(self) -> bool:
        """Bir çeviri sürüyor."""
        return self._working or self.live

    @property
    def live(self) -> bool:
        return self._live is not None

    @property
    def stt(self) -> bool:
        """Çalışan / son iş sesten (faster-whisper) mi başladı."""
        return self._stt

    def start(self, stream, lang, sub_src=None, headers=None, sub_lang="", sub_index=None, position=0.0):
        """stream: oynayan videonun yolu/URL'si; sub_src: harici altyazı URL'si/dosyası (varsa);
        sub_index: gömülü akışın kapsayıcıdaki numarası (mpv ff-index)."""
        self.cancel_and_cleanup()
        self._lang = lang
        self._start_ms = max(0, int(position * 1000))
        self._stt = False
        self._working = True
        self._work_dir = TMP_ROOT / uuid.uuid4().hex
        self._work_dir.mkdir(parents=True, exist_ok=True)
        job = _PrepareJob(stream, self._work_dir, sub_src, headers, sub_lang, sub_index, self)
        job.prepared.connect(lambda r, s, j=job: self._on_prepared(j, r, s))
        job.failed.connect(lambda m, j=job: self._on_failed(j, m))
        self._job = job
        self.progress.emit(3, "Altyazı hazırlanıyor…")
        job.start()

    def start_stt(self, audio_src, lang, headers=None, ff_index=None, duration=0.0, model="auto"):
        """Sesi ayıkla → kurulu Whisper modeliyle tanı → NLLB ile çevir.
        audio_src: ses içeren yerel yol / URL; ff_index: seçili ses akışının kapsayıcı numarası (yoksa ilk ses)."""
        self.cancel_and_cleanup()
        self._start_audio_job(audio_src, lang, headers, ff_index, duration, model)

    def start_live(self, audio_src, lang, headers, ff_index, duration, model, position=0):
        self.cancel_and_cleanup()
        directory = TMP_ROOT / uuid.uuid4().hex
        directory.mkdir(parents=True)
        start = min(max(0, int(position)), max(0, math.ceil(duration) - 1))
        boundaries = sorted({*range(0, start, LIVE_SECONDS), *(start + s for s in LIVE_RAMP if start + s < duration),
                             *range(start + LIVE_RAMP[-1] + LIVE_SECONDS, math.ceil(duration), LIVE_SECONDS),
                             duration})
        self._live = _LiveAudio(audio_src, lang, headers, ff_index, duration, model, directory, boundaries)

    def update_live(self, position, playing):
        live = self._live
        if live is None:
            return
        last = len(live.boundaries) - 2
        jumped = live.position is not None and abs(position - live.position) > 8
        live.position = position
        current = max(0, min(last, bisect_right(live.boundaries, position) - 1))
        if jumped and current not in live.completed and current != live.active:
            self._split_live(current, int(position))
            last = len(live.boundaries) - 2
            current = max(0, min(last, bisect_right(live.boundaries, position) - 1))
        if self._working:
            return      # süren parça kısa: iptal edip modelleri yeniden yüklemektense bitmesini bekle
        # video durmaz; neredeyse geçilmiş parçayla uğraşma, izleyicinin varacağı yeri hazırla
        margin = min(8.0, live.cost * 0.3) if playing else 0.0
        pending = next((i for i in range(current, min(last, current + LIVE_AHEAD) + 1)
                        if i not in live.completed and live.boundaries[i + 1] - position > margin), None)
        if pending is not None:
            live.active = pending
            live.started = time.monotonic()
            start, end = live.boundaries[pending:pending + 2]
            self._start_audio_job(live.source, live.lang, live.headers, live.ff_index,
                                  min(end + LIVE_OVERLAP, live.duration) - start, live.model, start=start)

    def _split_live(self, current, position):
        """Atlanan yerde de ilk sonuç hızlı gelsin: o parçayı 12 / 20 sn'lik dilimlere böl."""
        live = self._live
        low, high = live.boundaries[current:current + 2]
        new = [position + s for s in LIVE_RAMP if low + 2 < position + s < high - 2]
        if not new:
            return
        live.boundaries[current + 1:current + 1] = new
        live.completed = {(i + len(new) if i > current else i): c for i, c in live.completed.items()}
        if live.active is not None and live.active > current:
            live.active += len(new)

    def _start_audio_job(self, audio_src, lang, headers, ff_index, duration, model, *, start=None):
        self._lang = lang
        self._start_ms = 0
        self._stt = True
        self._working = True
        self._work_dir = TMP_ROOT / uuid.uuid4().hex
        self._work_dir.mkdir(parents=True, exist_ok=True)
        job = _SttJob(audio_src, headers, ff_index, duration, model, self._work_dir, self, start=start)
        job.progress.connect(lambda p, m, j=job: self._job is j and self.progress.emit(p, m))
        job.prepared.connect(lambda r, s, j=job: self._on_prepared(j, r, s))
        job.failed.connect(lambda m, j=job: self._on_failed(j, m))
        self._job = job
        self.progress.emit(2, "Ses ayıklanıyor…")
        job.start()

    # --- iç ---
    def _on_prepared(self, job, raw, src_code):
        if job is not self._job:
            return
        if self.live and not src_code:
            self._on_done(job, raw)
        elif src_code == TARGETS[self._lang][1]:
            self._finish_direct(raw)
        elif is_installed():
            self._run_translate(raw, src_code)
        else:
            self._on_failed(job, "Önce Tercihler → Çeviri bölümünden NLLB-200 modelini indirmelisiniz.")

    def _finish_direct(self, raw):
        dst = self._work_dir / f"translated_{self._lang}.srt"
        try:
            shutil.copyfile(raw, dst)
        except OSError as e:
            self._on_failed(self._job, f"Altyazı kaydedilemedi: {e}")
            return
        self.progress.emit(100, "Kaynak zaten hedef dilde.")
        self._on_done(self._job, str(dst))

    def _run_translate(self, raw, src_code):
        previous = self._job
        job = _TranslateJob(raw, src_code, self._lang, self._work_dir, self, live=self.live,
                            start_ms=self._start_ms)
        job.partial.connect(lambda path, j=job: self._job is j and self.partial_ready.emit(path, self._lang))
        if self._stt:       # sesten yolda ilk %70 ses tanımaya ayrılmıştır; çeviri son %30'u doldurur
            job.progress.connect(lambda p, m, j=job: self._job is j and self.progress.emit(70 + int(p * 0.3), m))
        else:
            job.progress.connect(lambda p, m, j=job: self._job is j and self.progress.emit(p, m))
        job.done.connect(lambda path, j=job: self._on_done(j, path))
        job.failed.connect(lambda m, j=job: self._on_failed(j, m))
        self._job = job
        self._release_job(previous)
        job.start()

    def _on_done(self, job, path):
        if job is not self._job:
            return
        self._working = False
        if self._live:
            try:
                self._merge_live_chunk(path)
            except (OSError, ValueError) as exc:
                self._on_failed(job, f"Canlı altyazı güncellenemedi: {exc}")
            return
        self.finished_ok.emit(path, self._lang)

    def _merge_live_chunk(self, path):
        live = self._live
        index = live.active
        live.cost = time.monotonic() - live.started
        cues = pysrt.open(path, encoding="utf-8-sig")
        start = round(live.boundaries[index] * 1000)
        length = round(live.boundaries[index + 1] * 1000) - start
        live.completed[index] = [cue for cue in cues if 0 <= cue.start.ordinal < min(cue.end.ordinal, length)]
        for cue in live.completed[index]:
            cue.start.ordinal += start
            cue.end.ordinal = start + cue.end.ordinal
        if live.completed[index]:
            output = pysrt.SubRipFile()
            last_end = 0
            for i in sorted(live.completed):
                for cue in live.completed[i]:
                    if (cue.start.ordinal + cue.end.ordinal) / 2 < last_end:
                        continue      # örtüşmede iki kez duyulan cümle
                    last_end = cue.end.ordinal
                    cue.index = len(output) + 1
                    output.append(cue)
            dst = live.directory / "live.srt"
            tmp = dst.with_suffix(".tmp")
            output.save(str(tmp), encoding="utf-8")
            os.replace(tmp, dst)
            self.live_ready.emit(str(dst), live.lang)
        self._cancel_job()

    def _on_failed(self, job, msg):
        if job is not self._job:
            return
        self._working = False
        self._save_failure(msg)
        if self._live:
            self.cancel_and_cleanup()
        self.failed.emit(msg)

    def _save_failure(self, msg):
        details = [msg]
        try:
            for log in sorted(self._work_dir.glob("*.log")):
                with log.open("rb") as stream:
                    stream.seek(max(0, log.stat().st_size - 4096))
                    tail = stream.read().decode("utf-8", errors="replace").strip()
                if tail:
                    details.append(f"{log.name}\n{tail}")
            report = re.sub(r"https?://[^\s\"'<>]+", "<URL>", "\n\n".join(details))
            (data_dir() / "translation-error.log").write_text(report + "\n", encoding="utf-8")
        except OSError:
            pass

    def _drop_dir(self, d: Path):
        shutil.rmtree(d, ignore_errors=True)
        if d.exists() and d not in self._leftovers:
            self._leftovers.append(d)     # kilitli (mpv açık): cleanup_all() sonra yeniden dener

    def cancel_and_cleanup(self):
        """Çalışan işi iptal et ve geçici klasörü sil (video değişince çağrılır)."""
        self._cancel_job()
        live, self._live = self._live, None
        if live:
            self._drop_dir(live.directory)

    def _cancel_job(self):
        job, self._job = self._job, None
        self._working = False
        if job is not None:
            job.cancel()
            job.wait(5000)
            self._release_job(job)
        if self._work_dir is not None:
            self._drop_dir(self._work_dir)
            self._work_dir = None

    @staticmethod
    def _release_job(job):
        job.finished.connect(job.deleteLater)
        if job.isFinished():
            job.deleteLater()

    def cleanup_all(self):
        """Kapanışta: işi iptal et, mpv kapandıktan sonra kilitli kalmış klasörleri de sil."""
        self.cancel_and_cleanup()
        for d in list(self._leftovers):
            shutil.rmtree(d, ignore_errors=True)
            if not d.exists():
                self._leftovers.remove(d)
