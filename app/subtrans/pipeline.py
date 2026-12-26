"""Çeviri çekirdeği (worker işleminde çalışır): SRT'yi parse et, cümle birimlerine ayır, parça parça çevir, yaz."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pysrt

from ..paths import data_dir
from .engine import NllbEngine
from .model_manager import is_installed
from .probe import SubtitleError
from .segment import build_units, detect_language, render

CHUNK = 48        # tek seferde modele giden birim sayısı (VRAM'i şişirmez)
FIRST_CHUNK = 16  # ilk parça küçük: altyazı ekranda hemen görünsün

KEEP_LOADED = False   # kalıcı işçide (server.py) True: model işler arasında bellekte kalır
_engines: dict = {}


def _log_timing(line):
    """Süre kaydı: data klasöründe translation-perf.log (metin içermez)."""
    try:
        with open(data_dir() / "translation-perf.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}\n")
    except OSError:
        pass


def _engine(model_dir, src_code):
    eng = _engines.get(str(model_dir))
    if eng is None:
        eng = NllbEngine(model_dir)
        eng.load(src_code)
        if KEEP_LOADED:
            _engines[str(model_dir)] = eng
    eng._src_lang = src_code
    return eng


def _write(dst, units, cache):
    """Birimleri .srt olarak yazar (oynatıcı okurken yarım dosya görmez)."""
    output = pysrt.SubRipFile()
    for unit in units:
        for cue, last, text in render(unit, cache):
            output.append(pysrt.SubRipItem(index=len(output) + 1, start=cue.start, end=last.end,
                                           text=text, position=cue.position))
    tmp = Path(dst).with_suffix(".tmp")
    output.save(str(tmp), encoding="utf-8")
    for attempt in range(10):
        try:
            os.replace(tmp, dst)
            return
        except PermissionError:      # oynatıcı dosyayı o an okuyor
            if attempt == 9:
                raise
            time.sleep(0.1)


def translate_file(src_srt, dst_srt, src_code, tgt_code, model_dir, report, *, live=False,
                   start_ms=0, partial=None):
    units = build_units(pysrt.open(str(src_srt), encoding="utf-8-sig"))
    texts = [t for u in units for t in u.texts]
    if not texts:
        raise SubtitleError("Çevrilecek metin bulunamadı.")
    if not live:   # etiketsiz / yanlış etiketli altyazı: metnin kendisinden anla
        src_code = detect_language(texts) or src_code
    if src_code == tgt_code:
        raise SubtitleError("Altyazı zaten hedef dilde görünüyor.")
    if not is_installed(model_dir):
        raise SubtitleError("Çeviri modeli (NLLB-200) kurulu değil. Tercihler → Çeviri bölümünden indirin.")

    report(18, "Çeviri modeli hazırlanıyor…")
    started = time.monotonic()
    eng = _engine(model_dir, src_code)
    loaded = time.monotonic()
    cache: dict[str, str] = {}
    try:
        report(22, f"Çeviri başladı ({eng.device.upper()})…")
        # oynatılan yerden sona, ardından baştaki kısım
        order = sorted(range(len(units)), key=lambda i: (units[i].cues[-1].end.ordinal < start_ms, i))
        done, size = 0, FIRST_CHUNK
        while done < len(order):
            block = order[done:done + size]
            # aynı metni bir kez çevir; uzunluğa göre sırala (padding azalır)
            part = sorted({t for i in block for t in units[i].texts if t not in cache}, key=len)
            if part:
                translated = eng.translate(part, tgt_code, beam_size=2, batch=4 if live else 16)
                cache.update(zip(part, translated))
            done += len(block)
            size = CHUNK
            report(22 + int(70 * done / len(order)), f"Çevriliyor… {done}/{len(order)}")
            if partial and done < len(order):
                _write(dst_srt, [units[i] for i in sorted(order[:done])], cache)
                partial()
    finally:
        if not KEEP_LOADED:
            eng.unload()
    _log_timing(f"cihaz={eng.device} kaynak={src_code} canlı={int(live)} birim={len(units)} "
                f"model_yükleme={loaded - started:.1f}sn çeviri={time.monotonic() - loaded:.1f}sn")
    report(94, "Altyazı dosyası yazılıyor…")
    _write(dst_srt, units, cache)
    report(100, "Tamamlandı.")
