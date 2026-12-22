"""SRT metin yardımcıları: baştaki/sondaki stil etiketlerini koru, ara etiketleri temizle, satırı yeniden böl.

Ayrıca harici altyazı URL'lerinden inen WebVTT / ASS / SSA metnini SRT'ye çevirir (to_srt)."""
import html
import re

_TAG = r"(?:<[^>]+>|\{[^}]*\})"   # <i>, <b>, <font ...>, {\an8}
_EDGE = re.compile(rf"^((?:\s*{_TAG})*)(.*?)((?:\s*{_TAG})*)\s*$", re.DOTALL)
_INNER = re.compile(_TAG)


def split_tags(text: str) -> tuple[str, str, str]:
    """'<i>Merhaba</i>' -> ('<i>', 'Merhaba', '</i>')"""
    m = _EDGE.match(text)
    return m.group(1), m.group(2), m.group(3)


def clean_core(core: str) -> str:
    """Çeviriye gidecek düz metin. Harf içermeyen cue'lar ('♪', '...') boş döner: çevrilmez, olduğu gibi kalır."""
    core = _INNER.sub("", core)
    core = re.sub(r"\s*\n\s*", " ", core).strip()   # çok satırlı cue -> tek cümle
    return core if re.search(r"\w", core) else ""


def rewrap(text: str, max_line: int = 42) -> str:
    """Uzun çeviriyi en fazla iki dengeli satıra böler."""
    text = text.strip()
    if len(text) <= max_line:
        return text
    mid = len(text) // 2
    cands = [i for i in (text.rfind(" ", 0, mid), text.find(" ", mid)) if i != -1]
    if not cands:
        return text
    i = min(cands, key=lambda k: abs(k - mid))
    return text[:i] + "\n" + text[i + 1:]


# ---------------------------------------------------------------- WebVTT / ASS -> SRT
_VTT_TS = re.compile(r"(?:(\d+):)?(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(?:(\d+):)?(\d{2}):(\d{2})[.,](\d{3})")
_VTT_INLINE = re.compile(r"<\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}>|</?c(?:\.[^>]*)?>|</?v(?:\s[^>]*)?>|</?(?:ruby|rt|lang)[^>]*>")
_ASS_OVERRIDE = re.compile(r"\{[^}]*\}")


def _srt_ts(h, m, s, ms):
    return f"{int(h or 0):02d}:{m}:{s},{ms}"


def vtt_to_srt(text: str) -> str:
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    out, n = [], 0
    for block in re.split(r"\n{2,}", text):
        lines = block.strip("\n").split("\n")
        idx = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if idx is None:
            continue
        m = _VTT_TS.search(lines[idx])
        if not m:
            continue
        body = html.unescape(_VTT_INLINE.sub("", "\n".join(lines[idx + 1:]))).strip()
        if not body:
            continue
        n += 1
        out.append(f"{n}\n{_srt_ts(m[1], m[2], m[3], m[4])} --> {_srt_ts(m[5], m[6], m[7], m[8])}\n{body}\n")
    return "\n".join(out)


def _ass_ts(t: str):
    m = re.match(r"\s*(\d+):(\d{2}):(\d{2})[.:](\d{1,3})", t)
    if not m:
        return None
    cs = m[4].ljust(2, "0")[:2]                      # ASS yüzde saniye (centisecond) kullanır
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + int(cs) / 100


def _fmt_srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ass_to_srt(text: str) -> str:
    fmt, cues, in_events = None, [], False
    for raw in text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = raw.strip()
        low = s.lower()
        if low.startswith("["):
            in_events = low == "[events]"
            continue
        if not in_events:
            continue
        if low.startswith("format:"):
            fmt = [c.strip().lower() for c in s[7:].split(",")]
        elif low.startswith("dialogue:") and fmt and "text" in fmt:
            parts = s[9:].lstrip().split(",", len(fmt) - 1)
            if len(parts) < len(fmt):
                continue
            row = dict(zip(fmt, parts))
            a, b = _ass_ts(row.get("start", "")), _ass_ts(row.get("end", ""))
            body = _ASS_OVERRIDE.sub("", row["text"]).replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ").strip()
            if a is None or b is None or not body:
                continue
            cues.append((a, b, body))
    cues.sort(key=lambda c: c[0])
    return "\n".join(f"{i}\n{_fmt_srt_time(a)} --> {_fmt_srt_time(b)}\n{body}\n"
                     for i, (a, b, body) in enumerate(cues, 1))


def to_srt(text: str, hint: str = "") -> str:
    """WebVTT / ASS / SSA / SRT metnini SRT'ye çevirir. Tanınamayan ya da boş girişte "" döner."""
    head = text.lstrip("\ufeff")[:2000]
    hint = (hint or "").lower().lstrip(".")
    if head.lstrip().startswith("WEBVTT") or hint in ("vtt", "webvtt"):
        return vtt_to_srt(text)
    if "[Script Info]" in head or "[V4" in head or hint in ("ass", "ssa"):
        return ass_to_srt(text)
    return text if "-->" in text else ""
