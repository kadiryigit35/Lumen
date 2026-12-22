"""ffprobe ile altyazı akışı doğrulama + ffmpeg ile .srt çıkarma (ML yok, hafif)."""
from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from .. import paths
from .langs import ISO_TO_NLLB, iso_to_nllb
from .srt_tools import to_srt

NO_SUB_MSG = ("Bu videoda ayıklanabilir gömülü altyazı akışı bulunamadı "
              "(altyazı görüntüye gömülü olabilir).")

# Metin tabanlı codec'ler. PGS / VobSub / DVB gibi bitmap altyazılar OCR gerektirir; kasıtlı olarak dışarıda.
TEXT_CODECS = {"subrip", "srt", "ass", "ssa", "webvtt", "mov_text", "text", "subviewer", "subviewer1",
               "microdvd", "mpl2", "sami", "realtext", "jacosub", "vplayer", "stl"}

NOWIN = 0x08000000 if os.name == "nt" else 0  # konsol penceresi açılmasın


class SubtitleError(Exception):
    """Kullanıcıya olduğu gibi gösterilebilecek hata mesajı."""


@dataclass
class SubStream:
    sub_index: int   # ffmpeg'de -map 0:s:N içindeki N
    codec: str
    lang: str
    title: str
    forced: bool
    abs_index: int = -1   # kapsayıcıdaki mutlak akış numarası (mpv'nin `ff-index` değeri ile aynı)


def media_tool(name):
    """Prefer portable tools even when Explorer inherited an outdated PATH."""
    executable = name + ".exe" if os.name == "nt" else name
    for directory in (paths.app_dir() / "tools", paths.app_dir(), paths.resource_dir()):
        candidate = directory / executable
        if candidate.is_file():
            return str(candidate)
    found = shutil.which(name)
    if not found:
        raise SubtitleError(f"{name} bulunamadı. Lumen'in yanındaki tools klasörüne koyun veya PATH'e ekleyin.")
    return found


def media_tool_environment():
    env = os.environ.copy()
    if os.name != "nt" and paths.is_frozen():
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original
    return env


def _run(cmd, timeout):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NOWIN, env=media_tool_environment())


def _hdr_args(headers):
    """HTTP akışları için ffmpeg/ffprobe `-headers` argümanı ("Anahtar: değer" listesi)."""
    hs = [str(h).strip() for h in (headers or []) if ":" in str(h)]
    return ["-headers", "".join(h + "\r\n" for h in hs)] if hs else []


def _stream_headers(video, headers):
    return _hdr_args(headers) if urlparse(str(video)).scheme in ("http", "https") else []


def probe_text_subtitles(video, headers=None) -> list[SubStream]:
    """Videodaki metin tabanlı altyazı akışlarını döner; yoksa NO_SUB_MSG ile SubtitleError atar."""
    try:
        r = _run([media_tool("ffprobe"), "-v", "error", *_stream_headers(video, headers), "-select_streams", "s",
                  "-show_entries", "stream=index,codec_name:stream_tags=language,title:stream_disposition=forced",
                  "-of", "json", str(video)], 90)
    except subprocess.TimeoutExpired:
        raise SubtitleError("ffprobe zaman aşımına uğradı.")
    if r.returncode != 0:
        raise SubtitleError(f"Video okunamadı: {r.stderr.strip()[:200]}")
    try:
        streams = json.loads(r.stdout or "{}").get("streams", [])
    except ValueError:
        streams = []
    out = []
    # "-select_streams s" sırası, ffmpeg'deki 0:s:N sırasıyla aynıdır
    for n, s in enumerate(streams):
        codec = (s.get("codec_name") or "").lower()
        if codec in TEXT_CODECS:
            tags = s.get("tags") or {}
            out.append(SubStream(n, codec, tags.get("language", "und"), tags.get("title", ""),
                                 bool((s.get("disposition") or {}).get("forced")),
                                 int(s.get("index", -1))))
    if not out:
        raise SubtitleError(NO_SUB_MSG)
    return out


def probe_all_subtitles(video, headers=None) -> list[SubStream]:
    """Tüm altyazı akışlarını döner (metin tabanlı olmayanlara codec bilgisiyle birlikte).
    Yalnızca akış listesi için kullanılır; filtreleme yapmaz."""
    try:
        r = _run([media_tool("ffprobe"), "-v", "error", *_stream_headers(video, headers), "-select_streams", "s",
                  "-show_entries", "stream=index,codec_name:stream_tags=language,title:stream_disposition=forced",
                  "-of", "json", str(video)], 90)
    except subprocess.TimeoutExpired:
        raise SubtitleError("ffprobe zaman aşımına uğradı.")
    if r.returncode != 0:
        raise SubtitleError(f"Video okunamadı: {r.stderr.strip()[:200]}")
    try:
        streams = json.loads(r.stdout or "{}").get("streams", [])
    except ValueError:
        streams = []
    out = []
    for n, s in enumerate(streams):
        codec = (s.get("codec_name") or "").lower()
        tags = s.get("tags") or {}
        out.append(SubStream(n, codec, tags.get("language", "und"), tags.get("title", ""),
                             bool((s.get("disposition") or {}).get("forced")),
                             int(s.get("index", -1))))
    return out


def _same_lang(a: str, b: str) -> bool:
    """'en' / 'eng' gibi aynı dilin farklı yazımlarını eşleştirir."""
    a, b = (a or "").lower(), (b or "").lower()
    if not a or not b or "und" in (a, b):
        return False
    return a == b or (a in ISO_TO_NLLB and ISO_TO_NLLB.get(a) == ISO_TO_NLLB.get(b))


def choose_stream(streams: list[SubStream], prefer_lang: str | None = None,
                  ff_index: int | None = None) -> SubStream:
    """Sırayla: oynatıcının seçtiği akış (ff_index) -> istenen dil -> İngilizce -> ilk metin akışı.
    'Zorunlu (forced)' akışlar yalnızca başka akış yoksa seçilir.
    ff_index eşleşmezse (akış seçili değilse) prefer_lang/İngilizce/ilk akış fallback'ine düşer."""
    if ff_index is not None and ff_index >= 0:
        for s in streams:
            if s.abs_index == ff_index:
                return s
        # ff_index eşleşmedi: mpv'nin seçili saymadığı akış olabilir, fallback yap
    normal = [s for s in streams if not s.forced] or streams
    if prefer_lang:
        for s in normal:
            if _same_lang(s.lang, prefer_lang):
                return s
    for s in normal:
        if _same_lang(s.lang, "eng"):
            return s
    return normal[0]


def extract_srt(video, stream: SubStream, out_path: Path, headers=None):
    try:
        r = _run([media_tool("ffmpeg"), "-nostdin", "-y", "-v", "error", *_stream_headers(video, headers), "-i", str(video),
                  "-map", f"0:s:{stream.sub_index}", "-c:s", "srt", str(out_path)], 300)
    except subprocess.TimeoutExpired:
        raise SubtitleError("Altyazı çıkarma zaman aşımına uğradı.")
    if r.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
        raise SubtitleError(f"Altyazı çıkarılamadı: {r.stderr.strip()[:200] or 'boş çıktı'}")


def prepare_source_srt(video, work_dir, prefer_lang=None, headers=None, ff_index=None) -> tuple[Path, str]:
    """Hafif adım (model yüklenmeden): ffprobe doğrulama + ffmpeg çıkarma.
    Döner: (source.srt yolu, NLLB kaynak dil kodu)."""
    st = choose_stream(probe_text_subtitles(video, headers), prefer_lang, ff_index)
    out = Path(work_dir) / "source.srt"
    extract_srt(video, st, out, headers)
    return out, iso_to_nllb(st.lang)


# ---------------------------------------------------------------- harici altyazı (HTTP/HTTPS) indirme
MAX_SUB_BYTES = 8 * 1024 * 1024
STREAM_LIST_EXT = (".m3u8", ".mpd")      # parçalı liste: tek dosya olarak alınamaz
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1254"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def fetch_subtitle_srt(src, work_dir, headers=None, lang="") -> tuple[Path, str]:
    """mpv'nin `external-filename` değerini (http/https URL ya da yerel yol) geçici klasöre alır, SRT'ye çevirir.
    Döner: (source.srt yolu, NLLB kaynak dil kodu). Alınamazsa SubtitleError fırlatır."""
    parsed = urlparse(src)
    is_http = parsed.scheme in ("http", "https")
    path = (parsed.path if is_http else src).lower()
    if path.endswith(STREAM_LIST_EXT):
        raise SubtitleError("Altyazı parçalı bir akış listesi (HLS/DASH); tek dosya olarak indirilemez.")
    try:
        if is_http:
            hdrs = {"User-Agent": UA}
            for h in headers or []:
                k, _, v = str(h).partition(":")
                if k.strip():
                    hdrs[k.strip()] = v.strip()
            with urllib.request.urlopen(urllib.request.Request(src, headers=hdrs), timeout=20) as r:
                raw = r.read(MAX_SUB_BYTES + 1)
        else:
            with open(src, "rb") as f:
                raw = f.read(MAX_SUB_BYTES + 1)
    except Exception as e:
        raise SubtitleError(f"Altyazı indirilemedi: {str(e)[:160]}")
    if len(raw) > MAX_SUB_BYTES:
        raise SubtitleError("Altyazı dosyası çok büyük.")
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except OSError:
            raise SubtitleError("Sıkıştırılmış altyazı açılamadı.")
    srt = to_srt(_decode(raw), os.path.splitext(path)[1])
    if not srt.strip():
        raise SubtitleError("Altyazı biçimi tanınmadı ya da içinde satır yok.")
    out = Path(work_dir) / "source.srt"
    # Preserve CRLF from downloaded SRTs without Windows text-mode expansion.
    out.write_bytes(srt.encode("utf-8"))
    return out, iso_to_nllb(lang)
