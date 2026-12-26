"""Ana süreç tarafı: kalıcı işçiyi (server.py) başlatır, iş gönderir ve olaylarını okur."""
from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

from ..paths import app_dir
from .probe import NOWIN

START_TIMEOUT = 30    # işçi işi bu sürede almazsa vazgeç (sn)


class EngineHost:
    def __init__(self):
        self.lock = threading.Lock()
        self.proc = None
        self.owner = None      # işi süren WorkerProcess: yalnız o iptal edince işçi kapatılır
        self.dir = None

    def submit(self, command, args):
        with self.lock:
            if self.dir is None:
                self.dir = Path(tempfile.mkdtemp(prefix="lumen-engine-"))
            if self.proc is None or self.proc.poll() is not None:
                for old in self.dir.glob("*.job"):
                    old.unlink(missing_ok=True)
                env = dict(os.environ)
                env.pop("LUMEN_WORKER_EVENT_FILE", None)
                with open(self.dir / "engine.log", "a", encoding="utf-8") as log:
                    self.proc = subprocess.Popen(
                        command("serve", str(self.dir)), cwd=app_dir(), stdin=subprocess.DEVNULL,
                        stdout=log, stderr=log, creationflags=NOWIN, env=env)
            name = uuid.uuid4().hex
            tmp = self.dir / f"{name}.tmp"
            tmp.write_text(json.dumps(args), encoding="utf-8")
            job = self.dir / f"{name}.job"
            os.replace(tmp, job)
            return self.proc, job, job.with_suffix(".events")

    def log_tail(self):
        try:
            return (self.dir / "engine.log").read_bytes()[-8192:].decode("utf-8", errors="replace")
        except (OSError, TypeError):
            return ""

    def kill(self):
        with self.lock:
            p = self.proc
            self.proc = None
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                p.kill()

    def close(self):
        self.kill()
        if self.dir is not None:
            shutil.rmtree(self.dir, ignore_errors=True)


HOST = EngineHost()
atexit.register(HOST.close)


def follow(proc, job, events):
    """İşin olay satırlarını (dict) üretir; 'done'/'error' gelince ya da işçi ölünce biter."""
    started = time.monotonic()
    offset = 0
    while True:
        dead = proc.poll() is not None
        try:
            with events.open("rb") as stream:
                stream.seek(offset)
                for line in stream:
                    if not line.endswith(b"\n"):
                        break
                    offset += len(line)
                    message = json.loads(line)
                    yield message
                    if message.get("t") in ("done", "error"):
                        return
        except FileNotFoundError:
            if job.exists() and time.monotonic() - started > START_TIMEOUT:
                return
        if dead:
            return
        time.sleep(0.05)
