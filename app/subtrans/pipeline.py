"""Çeviri çekirdeği (worker işleminde çalışır): SRT'yi parse et, batch'ler halinde çevir, modeli tahliye et, yaz."""
from __future__ import annotations

import re

import pysrt

from .engine import NllbEngine
from .model_manager import is_installed
from .probe import SubtitleError
from .srt_tools import clean_core, rewrap, split_tags

CHUNK = 48   # tek seferde modele giden benzersiz cue sayısı (VRAM'i şişirmez)
_SENTENCE_END = re.compile(r"""[.!?…。！？]["'”’»)]*$""")


def _translation_units(subs):
    units = []
    for cue in subs:
        pre, core, suf = split_tags(cue.text)
        core = clean_core(core)
        if units:
            cues, previous_pre, previous, previous_suf = units[-1]
            gap = cue.start.ordinal - cues[-1].end.ordinal
            if (core and previous and not (pre or suf or previous_pre or previous_suf)
                    and "<" not in cue.text and "{" not in cue.text
                    and "<" not in cues[-1].text and "{" not in cues[-1].text
                    and len(cues) < 3 and 0 <= gap <= 250
                    and cue.end.ordinal - cues[0].start.ordinal <= 5500
                    and len(previous) + len(core) <= 100
                    and not _SENTENCE_END.search(previous)
                    and core[0].islower()
                    and not any(line.lstrip().startswith(("-", "–", "—", "♪", "["))
                                for item in (cues[-1], cue) for line in item.text.splitlines())):
                cues.append(cue)
                units[-1] = (cues, "", f"{previous} {core}", "")
                continue
        units.append(([cue], pre, core, suf))
    return units


def translate_file(src_srt, dst_srt, src_code, tgt_code, model_dir, report, *, live=False):
    if src_code == tgt_code:
        raise SubtitleError("Altyazı zaten hedef dilde görünüyor.")

    subs = pysrt.open(str(src_srt), encoding="utf-8-sig")
    items = _translation_units(subs)

    # Aynı metni bir kez çevir; uzunluğa göre sırala (padding azalır, hız artar)
    unique = sorted({c for _, _, c, _ in items if c}, key=len)
    if not unique:
        raise SubtitleError("Çevrilecek metin bulunamadı.")

    if not is_installed(model_dir):
        raise SubtitleError("Çeviri modeli (NLLB-200) kurulu değil. Tercihler → Çeviri bölümünden indirin.")
    cache: dict[str, str] = {}
    with NllbEngine(model_dir) as eng:          # çıkışta unload() otomatik çalışır
        report(18, "Çeviri modeli yükleniyor…")
        eng.load(src_code)
        report(22, f"Çeviri başladı ({eng.device.upper()})…")
        for i in range(0, len(unique), CHUNK):
            part = unique[i:i + CHUNK]
            translated = eng.translate(part, tgt_code, beam_size=1, batch=4) if live else eng.translate(part, tgt_code, beam_size=2)
            for s, t in zip(part, translated):
                cache[s] = t
            done = min(i + CHUNK, len(unique))
            report(22 + int(70 * done / len(unique)), f"Çevriliyor… {done}/{len(unique)}")
    # buraya gelindiğinde model/tokenizer bellekten silinmiş durumda
    report(94, "Altyazı dosyası yazılıyor…")

    output = pysrt.SubRipFile()
    for cues, pre, core, suf in items:
        it = cues[0]
        if core:
            it.text = pre + rewrap(cache.get(core) or core) + suf
            it.end = cues[-1].end
        it.index = len(output) + 1
        output.append(it)
    output.save(str(dst_srt), encoding="utf-8")
    report(100, "Tamamlandı.")
