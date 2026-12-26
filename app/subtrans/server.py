"""Kalıcı çeviri işçisi: modelleri bellekte tutar, iş dosyalarını sırayla işler, boşta kalınca kapanır.

İşler klasör üzerinden alınır (<id>.job → <id>.events); pencereli .exe'de boru (stdin/stdout) gerekmez."""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import pipeline, stt

IDLE_SECONDS = 180    # bu süre iş gelmezse çık: RAM / VRAM tamamen boşalır


def serve(jobs_dir, run_job):
    pipeline.KEEP_LOADED = stt.KEEP_LOADED = True
    jobs = Path(jobs_dir)
    last = time.monotonic()
    while time.monotonic() - last < IDLE_SECONDS and jobs.is_dir():
        job = next(iter(jobs.glob("*.job")), None)
        if job is None:
            time.sleep(0.05)
            continue
        args = json.loads(job.read_text(encoding="utf-8"))
        events = job.with_suffix(".events")
        events.touch()
        job.unlink()
        run_job(args, events)
        last = time.monotonic()
