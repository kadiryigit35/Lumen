"""Link yardımcıları ve yt-dlp tanılaması (YouTube vb. linkleri mpv'nin içindeki yt-dlp çözer)."""
import os
import re
from urllib.parse import urlparse

DIRECT_EXT = {
    ".mp4", ".m4v", ".webm", ".mkv", ".mov", ".avi", ".ts", ".flv", ".wmv",
    ".m3u8", ".mpd", ".mp3", ".m4a", ".ogg", ".opus", ".flac", ".wav", ".aac",
}


def is_url(s: str) -> bool:
    return re.match(r"^[a-z][a-z0-9+.\-]*://", s, re.I) is not None


_BARE_YT = re.compile(r"^(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be|youtube-nocookie\.com)/", re.I)


def normalize_url(s: str) -> str:
    """Kenarındaki boşluk/tırnakları atar; başında http(s):// olmayan YouTube bağlantılarına şemayı ekler
    ('youtu.be/abc' → 'https://youtu.be/abc'); aksi halde dosya yolu sanlıp 'dosya bulunamadı' denirdi."""
    s = (s or "").strip().strip('"')
    return "https://" + s if _BARE_YT.match(s) else s


def looks_direct(url: str) -> bool:
    return os.path.splitext(urlparse(url).path.lower())[1] in DIRECT_EXT


def needs_resolver(src: str) -> bool:
    """YouTube gibi sayfa linkleri önce yt-dlp ile gerçek akış adresine çevrilir."""
    return src.lower().startswith(("http://", "https://")) and not looks_direct(src)


def diagnostics() -> str:
    """yt-dlp / Deno durumunu özetler (Ayarlar > Tanılama)."""
    import shutil
    import subprocess

    lines = []
    try:
        import yt_dlp.version as v
        lines.append(f"✔ yt-dlp (Python modülü): {v.__version__}")
    except Exception:
        lines.append("✘ yt-dlp Python modülü kurulu değil → pip install yt-dlp")

    exe = shutil.which("yt-dlp")
    if exe:
        try:
            out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
        except Exception as e:
            out = f"çalıştırılamadı ({e})"
        lines.append(f"✔ yt-dlp (mpv'nin kullandığı): {exe}  →  {out}")
    else:
        lines.append("✘ yt-dlp çalıştırılabilir dosyası PATH'te yok (mpv YouTube açamaz)")

    try:
        import yt_dlp_ejs  # noqa: F401
        lines.append("✔ yt-dlp-ejs: kurulu")
    except Exception:
        lines.append('✘ yt-dlp-ejs yok → pip install -U "yt-dlp[default]"')

    deno = shutil.which("deno")
    if deno:
        lines.append(f"✔ Deno: {deno}")
    else:
        lines.append("✘ Deno bulunamadı → YouTube formatları çıkarılamaz.\n"
                     "   Kur: winget install DenoLand.Deno  (sonra Lumen'i tamamen kapatıp yeniden aç)")
    return "\n".join(lines)
