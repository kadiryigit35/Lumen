"""Ağır işleri (çeviri, model indirme) ayrı bir işlemde çalıştıran yardımcı.

Geliştirmede:  python main.py --subtrans-worker <komut> ...
.exe'de:       Lumen.exe --subtrans-worker <komut> ...   (aynı exe yeniden başlatılır)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ..paths import app_dir, is_frozen
from .host import HOST, follow
from .probe import NOWIN

EVENT_FILE_ENV = "LUMEN_WORKER_EVENT_FILE"


def worker_command(*args: str) -> list[str]:
    if is_frozen():
        return [sys.executable, "--subtrans-worker", *args]
    return [sys.executable, str(app_dir() / "main.py"), "--subtrans-worker", *args]


class WorkerProcess:
    """Bir işçi işlemini başlatır, JSON satırlarını okur ve iptal için işlemi sonlandırır."""

    def __init__(self, args, log_path):
        self.args = list(args)
        self.log_path = log_path
        self.proc = None
        self.cancelled = False
        self.on_partial = None     # çeviri: ara altyazı dosyası yazıldığında çağrılır

    def terminate(self):
        self.cancelled = True
        if HOST.owner is self:      # kalıcı işçideki işim sürüyor: durdurmanın yolu işçiyi kapatmak
            HOST.kill()
        p = self.proc
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except ProcessLookupError:
                pass

    def run(self, on_progress):
        """Son 'done'/'error' mesajını (dict) döner; işlem mesaj vermeden bittiyse None."""
        if self.cancelled:
            return None
        if self.args[0] in ("translate", "stt"):
            started, result = self._run_shared(on_progress)
            if started or self.cancelled:
                return result
            print("[Çeviri] kalıcı işçi başlatılamadı; tek seferlik süreç kullanılıyor", flush=True)
        if is_frozen():
            with tempfile.TemporaryDirectory(prefix="lumen-worker-") as directory:
                events = Path(directory) / "events.jsonl"
                events.touch()
                return self._run(on_progress, events)
        return self._run(on_progress, None)

    def _dispatch(self, m, on_progress):
        """Ara olayları işler; 'done' / 'error' ise sözlüğü döner."""
        if m.get("t") == "progress":
            on_progress(int(m["pct"]), m["msg"])
        elif m.get("t") == "partial":
            if self.on_partial:
                self.on_partial()
        else:
            return m
        return None

    def _run_shared(self, on_progress):
        """Kalıcı işçide çalıştır. (işçi işe başladı mı, sonuç) döner."""
        started, result = False, None
        HOST.owner = self
        try:
            for _ in range(2):   # işçi tam boşta kapanırken iş gönderildiyse bir kez daha dene
                proc, job, events = HOST.submit(worker_command, self.args)
                if self.cancelled:
                    HOST.kill()
                for message in follow(proc, job, events):
                    started = True
                    result = self._dispatch(message, on_progress) or result
                started = started or events.exists()
                if started or self.cancelled:
                    break
                HOST.kill()
        except (OSError, ValueError) as exc:
            print(f"[Çeviri] kalıcı işçi hatası: {exc}", flush=True)
        finally:
            HOST.owner = None
        if result is None or result.get("t") == "error":
            try:
                Path(self.log_path).write_text(HOST.log_tail(), encoding="utf-8")
            except OSError:
                pass
        return started, result

    def _run(self, on_progress, events):
        result = None
        env = dict(os.environ, **{EVENT_FILE_ENV: str(events)}) if events else None
        with open(self.log_path, "w", encoding="utf-8") as log:
            self.proc = subprocess.Popen(
                worker_command(*self.args), cwd=app_dir(), stdin=subprocess.DEVNULL,
                stdout=log if events else subprocess.PIPE, stderr=log, text=True,
                encoding="utf-8", errors="replace", creationflags=NOWIN, env=env)
            if self.cancelled:
                self.terminate()
            for line in self._event_lines(events):
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                result = self._dispatch(m, on_progress) or result
            self.proc.wait()
            if result is None and not self.cancelled:
                log.write(f"\nWorker exit code: {self.proc.returncode}\n")
        return result

    def _event_lines(self, events):
        if events is None:
            with self.proc.stdout as stream:
                yield from stream
            return
        with events.open("rb") as stream:
            while True:
                offset = stream.tell()
                line = stream.readline()
                if line.endswith(b"\n"):
                    yield line
                elif self.proc.poll() is not None:
                    # Drain after observing exit in case the last write raced the read.
                    stream.seek(offset)
                    yield from stream
                    return
                else:
                    stream.seek(offset)
                    time.sleep(0.05)
