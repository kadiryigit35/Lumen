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

    def terminate(self):
        self.cancelled = True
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
        if is_frozen():
            with tempfile.TemporaryDirectory(prefix="lumen-worker-") as directory:
                events = Path(directory) / "events.jsonl"
                events.touch()
                return self._run(on_progress, events)
        return self._run(on_progress, None)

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
                if m.get("t") == "progress":
                    on_progress(int(m["pct"]), m["msg"])
                else:
                    result = m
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
