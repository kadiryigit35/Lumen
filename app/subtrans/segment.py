"""Altyazı satırlarını çeviri birimlerine ayırır ve çeviriyi özgün zamanlamaya geri dağıtır (model gerektirmez)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .srt_tools import clean_core, rewrap, split_tags

MAX_CUES, MAX_CHARS, MAX_GAP_MS, MAX_SPAN_MS = 4, 200, 1000, 12000
_END = re.compile(r"""[.!?…。！？:♪\])]["'”’»]*$""")
_DASH = re.compile(r"^\s*[-–—]\s*")
_SOUND = ("[", "(", "♪", "-", "–", "—")


@dataclass
class Unit:
    cues: list          # zamanlaması korunacak özgün cue'lar
    texts: list         # modele gidecek metin(ler); diyalogda her konuşmacı ayrı
    pre: str = ""
    suf: str = ""
    dialogue: bool = False


def _uncaps(text: str) -> str:
    """TAMAMI BÜYÜK HARF metni model kötü çevirir: cümle düzenine indir."""
    letters = [c for c in text if c.isalpha() and c.lower() != c.upper()]
    if len(letters) < 4 or sum(c.isupper() for c in letters) / len(letters) < 0.85:
        return text
    text = re.sub(r"(^|[.!?]\s+)(\W*)(\w)", lambda m: m[1] + m[2] + m[3].upper(), text.lower())
    return re.sub(r"\bi\b(?=['’\s,.!?]|$)", "I", text)


def build_units(subs) -> list[Unit]:
    units: list[Unit] = []
    for cue in subs:
        pre, core, suf = split_tags(cue.text)
        lines = [ln for ln in core.split("\n") if ln.strip()]
        if len(lines) > 1 and sum(bool(_DASH.match(ln)) for ln in lines) >= 2:
            parts = [_uncaps(clean_core(_DASH.sub("", ln))) for ln in lines]
            units.append(Unit([cue], [p for p in parts if p], pre, suf, True))
            continue
        text = _uncaps(clean_core(core))
        prev = units[-1] if units else None
        if (prev and text and not (pre or suf) and not (prev.pre or prev.suf or prev.dialogue) and prev.texts
                and len(prev.cues) < MAX_CUES
                and 0 <= cue.start.ordinal - prev.cues[-1].end.ordinal <= MAX_GAP_MS
                and cue.end.ordinal - prev.cues[0].start.ordinal <= MAX_SPAN_MS
                and len(prev.texts[0]) + len(text) < MAX_CHARS
                and not _END.search(prev.texts[0])
                and not text.startswith(_SOUND) and not prev.texts[0].startswith(_SOUND)):
            prev.cues.append(cue)
            prev.texts[0] += " " + text
            continue
        units.append(Unit([cue], [text] if text else [], pre, suf))
    return units


def split_translation(text: str, weights: list[int]) -> list[str] | None:
    """Cümleyi cue uzunluklarıyla orantılı parçalara böler; yakında noktalama varsa oradan keser.
    Bölünemeyecek kadar kısaysa None."""
    words = text.split()
    spaced = len(words) > 1
    tokens = words if spaced else list(text)      # Çince / Japonca: karakter karakter
    n = len(weights)
    if len(tokens) < n:
        return None
    joiner = " " if spaced else ""
    total, acc, cuts = sum(weights) or 1, 0, [0]
    lengths = [0]
    for t in tokens:
        lengths.append(lengths[-1] + len(t) + len(joiner))
    for i, w in enumerate(weights[:-1]):
        acc += w
        goal = lengths[-1] * acc / total
        options = range(cuts[-1] + 1, len(tokens) - (n - 2 - i))
        best = min(options, key=lambda k: abs(lengths[k] - goal) - (8 if tokens[k - 1][-1] in ",;.!?…、，。" else 0))
        cuts.append(best)
    cuts.append(len(tokens))
    return [joiner.join(tokens[a:b]) for a, b in zip(cuts, cuts[1:])]


def render(unit: Unit, cache: dict):
    """(cue, bitiş_cue, metin) listesi döner."""
    cue = unit.cues[0]
    if not unit.texts:
        return [(cue, cue, cue.text)]
    out = [cache.get(t) or t for t in unit.texts]
    if unit.dialogue:
        return [(cue, cue, unit.pre + "\n".join("- " + o for o in out) + unit.suf)]
    if len(unit.cues) == 1:
        return [(cue, cue, unit.pre + rewrap(out[0]) + unit.suf)]
    parts = split_translation(out[0], [max(1, len(clean_core(c.text))) for c in unit.cues])
    if parts is None:
        return [(cue, unit.cues[-1], rewrap(out[0]))]
    return [(c, c, rewrap(p)) for c, p in zip(unit.cues, parts)]


_SCRIPTS = (("jpn_Jpan", r"[\u3040-\u30ff]"), ("kor_Hang", r"[\uac00-\ud7af]"), ("zho_Hans", r"[\u4e00-\u9fff]"),
            ("arb_Arab", r"[\u0600-\u06ff]"), ("ukr_Cyrl", r"[іїєґ]"), ("rus_Cyrl", r"[\u0400-\u04ff]"))
_STOP = {
    "eng_Latn": "the you and is it that what this have not are was",
    "tur_Latn": "bir ve bu ne için değil ben sen çok ama mı daha",
    "deu_Latn": "der die und ich nicht das ist du es ein wir sie",
    "fra_Latn": "le les et je est pas vous que une des pour c'est",
    "spa_Latn": "el que no es los por una pero qué está las yo",
    "ita_Latn": "il che non è di per sono una ma questo gli cosa",
    "por_Latn": "o que não é um uma você para com isso os eu",
    "nld_Latn": "de het een ik je niet dat is en van wat zijn",
    "pol_Latn": "nie to jest się na że co jak tak ale czy mnie",
}


def detect_language(texts) -> str | None:
    """Alfabe ve sık kelimelerden kaynak dil; emin değilse None."""
    sample = " ".join(texts[:400]).lower()
    letters = sum(c.isalpha() for c in sample)
    if letters < 40:
        return None
    for code, pattern in _SCRIPTS:
        hits = len(re.findall(pattern, sample))
        if hits / letters > (0.02 if code in ("jpn_Jpan", "ukr_Cyrl") else 0.3):
            return code
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", sample)
    scores = sorted(((sum(w in set(s.split()) for w in words), code) for code, s in _STOP.items()), reverse=True)
    best, second = scores[0], scores[1]
    if best[0] >= 8 and best[0] / max(1, len(words)) > 0.08 and best[0] > second[0] * 1.4:
        return best[1]
    return None
