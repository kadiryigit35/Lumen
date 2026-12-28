"""Link çözme (yt-dlp) — arka planda, önbellekli, sonraki videoyu önceden çözebilen havuz.

mpv'nin kendi yt-dlp çağrısı her açılışta yeni bir işlem başlatır. Burada yt-dlp Python modülü olarak
bir kez yüklenir ve yeniden kullanılır; çözümler diskte de saklanır (adres süresi dolana kadar),
sıradaki video çalarken önceden çözülür.
"""
import importlib.util
import json
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import QObject, Signal

from . import paths

# .exe'de exe klasörünün yanındaki data/, geliştirmede ~/.lumen (eskisi gibi)
CACHE_FILE = paths.data_dir() / "streams2.json"   # streams.json: eski (403 veren) adresleri içeriyor olabilir, kullanma
MAX_DISK_ENTRIES = 60
SAFETY_MARGIN = 900      # adresin süresi dolmadan 15 dk önce geçersiz say
DEFAULT_TTL = 1800       # süre bilgisi olmayan adresler için 30 dk
KEEP_HEADERS = {"user-agent", "referer", "origin", "cookie", "authorization"}  # ffmpeg'e yalnızca gerekenler
GENERIC_FORMAT = "bv*[vcodec!^=av01]+ba/bv*+ba/b"   # profil biçimi bulunamazsa son çare (AV1 en sonda)
COMBINED_FORMAT = "best[ext=mp4][vcodec^=avc]/best"  # ses ve görüntü aynı adreste
# YouTube oynatıcı istemcisi denemeleri (None = yt-dlp'nin varsayılanı). İlk deneme başarısız olursa sırayla
# diğerleri denenir: bazı videolar (yaş sınırı, SABR/yalnız-HLS) yalnızca belli istemcilerde çözülür.
# yt-dlp tanımadığı istemci adını uyarıyla atlar, bu yüzden listede olmayan ad zarar vermez.
# visionos: PO Token gerektirmez, GVS PO Token 403 sorununu çözer (Kasım 2026).
YT_CLIENT_TRIES = (("visionos",), None, ("tv", "web_safari"), ("ios", "mweb"), ("web_embedded", "tv_embedded"))
# bu hatalarda başka istemci denemek boşuna (video gerçekten erişilemez)
DEFINITIVE_ERRORS = ("private video", "has been removed", "has been terminated", "copyright", "members-only",
                     "join this channel", "your country", "live event will begin")
_YT_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")
YT_NO_JS_CLIENTS = ("visionos", "android_vr")   # PO Token / n-parametresi (JavaScript) gerektirmeyen istemciler


class _YtLog:
    """yt-dlp'nin uyarı / hatalarını konsola yazar (n-challenge, PO token, SABR uyarıları 403'lerin sebebini gösterir)."""

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        print(f"[yt-dlp] {msg}", flush=True)

    def error(self, msg):
        print(f"[yt-dlp] {msg}", flush=True)


_env_reported = False


def _report_env(runtimes):
    global _env_reported
    if _env_reported:
        return
    _env_reported = True
    try:
        import yt_dlp.version as _v
        ver = _v.__version__
    except Exception:
        ver = "?"
    ejs = importlib.util.find_spec("yt_dlp_ejs") is not None
    js = ", ".join(f"{k}={v['path']}" for k, v in (runtimes or {}).items()) or "YOK"
    print(f"[yt-dlp] sürüm {ver} · JS çalışma zamanı: {js} · yt-dlp-ejs: {'var' if ejs else 'YOK'}", flush=True)


@dataclass
class Resolved:
    url: str
    audio: str = None
    headers: list = field(default_factory=list)
    title: str = ""
    duration: float = 0.0
    live: bool = False
    expires: float = 0.0     # epoch; bu andan sonra adres kullanılmaz


def _url_expiry(url):
    """googlevideo adreslerindeki expire=<epoch> değeri (yoksa 0)."""
    try:
        v = parse_qs(urlparse(url).query).get("expire")
        return float(v[0]) if v else 0.0
    except Exception:
        return 0.0


# --- yt-dlp örneklerini iş parçacığı başına yeniden kullan (başlatma, bağlantı havuzu ve çözücü durumu korunur)
_local = threading.local()


def _is_youtube(url):
    host = urlparse(url).netloc.lower().split(":")[0]
    return any(host == h or host.endswith("." + h) for h in _YT_HOSTS)


def expects_video(src):
    """YouTube Music dışındaki YouTube video sayfalarında yalnızca ses başarı sayılmaz."""
    return _is_youtube(src) and urlparse(src).hostname != "music.youtube.com"


def _js_runtimes():
    """YouTube'un n-parametresi için yt-dlp bir JavaScript çalışma zamanı ister (varsayılan yalnız Deno).
    Sistemde bulunanları (Deno, yoksa Node/Bun) açıkça bildir. Eski yt-dlp bu anahtarı yok sayar."""
    found = {}
    for name in ("deno", "node", "bun"):
        path = shutil.which(name)
        if path:
            found[name] = {"path": path}
    return found or None


def _get_ydl(fmt, clients=None):
    import yt_dlp

    cache = getattr(_local, "ydls", None)
    if cache is None:
        cache = _local.ydls = {}
    key = (fmt, clients)
    ydl = cache.get(key)
    if ydl is None:
        # Not: eskiden 'hls' de atlanıyordu; bazı YouTube videoları (canlı, yaş sınırlı, yalnız-HLS istemciler)
        # yalnızca HLS ile sunulduğu için 'format bulunamadı' hatası veriyordu. Yalnız gereksiz olanlar atlanır.
        yt_args = {"skip": ["translated_subs", "dash"]}
        if clients:
            yt_args["player_client"] = list(clients)
        opts = {
            "quiet": True, "no_warnings": False, "logger": _YtLog(), "noplaylist": True, "skip_download": True,
            "format": fmt, "socket_timeout": 15, "retries": 2,
            "extractor_args": {"youtube": yt_args},
        }
        runtimes = _js_runtimes()
        _report_env(runtimes)
        if runtimes:
            opts["js_runtimes"] = runtimes
        ydl = cache[key] = yt_dlp.YoutubeDL(opts)
    return ydl


def _to_resolved(info, src):
    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            raise RuntimeError("Listede video bulunamadı")
        info = entries[0]

    parts = info.get("requested_formats")
    if parts:
        v = next((p for p in parts if p.get("vcodec") not in (None, "none")), parts[0])
        a = next((p for p in parts if p is not v and p.get("acodec") != "none"), None)
        url, audio = v.get("url"), (a.get("url") if a else None)
        headers = v.get("http_headers") or info.get("http_headers") or {}
    else:
        v = info
        url, audio = info.get("url"), None
        headers = info.get("http_headers") or {}
    if expects_video(src) and v.get("vcodec") == "none":
        raise RuntimeError("YouTube görüntü akışı bulunamadı.")
    if not url:
        raise RuntimeError("Akış adresi bulunamadı")

    exp = [e for e in (_url_expiry(url), _url_expiry(audio) if audio else 0.0) if e]
    expires = min(exp) - SAFETY_MARGIN if exp else time.time() + DEFAULT_TTL
    return Resolved(
        url=url, audio=audio,
        headers=[f"{k}: {v}" for k, v in headers.items() if k.lower() in KEEP_HEADERS],
        title=info.get("title") or src,
        duration=float(info.get("duration") or 0),
        live=bool(info.get("is_live")),
        expires=expires,
    )


def extract(src, fmt):
    """Çözüm başarısız olursa YouTube'da diğer oynatıcı istemcilerini dene."""
    tries = [(YT_CLIENT_TRIES[0], fmt)] if _is_youtube(src) else [(None, fmt)]
    if _is_youtube(src):
        if fmt == COMBINED_FORMAT:
            # Genel biçim burada tekrar ayrı ses/görüntü adreslerine dönebilir.
            tries = [(YT_NO_JS_CLIENTS, fmt), (None, fmt), (YT_CLIENT_TRIES[2], fmt)]
        elif _js_runtimes() is None:
            # PO Token / n-parametresini çözemeyen kurulumda varsayılan istemcilerin adresleri 403 verir;
            # visionos ilk sırada: PO Token gerektirmez.
            tries = [(YT_NO_JS_CLIENTS, fmt), (YT_NO_JS_CLIENTS, GENERIC_FORMAT), (None, fmt),
                     (YT_CLIENT_TRIES[3], fmt), (YT_CLIENT_TRIES[2], fmt)]
        else:
            # visionos → varsayılan → diğer istemciler → genel biçim
            tries += [(None, fmt), (YT_CLIENT_TRIES[2], fmt), (YT_CLIENT_TRIES[3], fmt),
                      (YT_CLIENT_TRIES[4], GENERIC_FORMAT)]
    err = None
    for clients, f in tries:
        try:
            return _to_resolved(_get_ydl(f, clients).extract_info(src, download=False), src)
        except Exception as e:
            getattr(_local, "ydls", {}).pop((f, clients), None)  # bozulmuş durum kalmasın
            err = e
            if any(k in str(e).lower() for k in DEFINITIVE_ERRORS):
                break
    raise err


class StreamResolver(QObject):
    done = Signal(str, str, object)    # kaynak, biçim, Resolved
    failed = Signal(str, str, str)     # kaynak, biçim, hata

    def __init__(self):
        super().__init__()
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="lumen-resolve")
        self._mem = {}            # (kaynak, format) -> Resolved
        self._inflight = set()
        self._lock = threading.Lock()
        self._load_disk()

    # --- kalıcı önbellek
    def _load_disk(self):
        try:
            data = json.loads(CACHE_FILE.read_text("utf-8"))
        except Exception:
            return
        now = time.time()
        for key, d in data.items():
            try:
                r = Resolved(**d)
            except TypeError:
                continue
            if r.expires > now:
                src, _, fmt = key.partition("\n")
                self._mem[(src, fmt)] = r

    def _save_disk(self):
        try:
            now = time.time()
            with self._lock:
                items = [(k, r) for k, r in self._mem.items() if r.expires > now][-MAX_DISK_ENTRIES:]
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = CACHE_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps({f"{s}\n{f}": asdict(r) for (s, f), r in items}, ensure_ascii=False), "utf-8")
            os.replace(tmp, CACHE_FILE)
        except Exception:
            pass

    # --- arayüz
    def warm_up(self, fmt):
        """yt-dlp'yi ve YouTube çıkarıcısını iki işçi iş parçacığında da önceden hazırla (ilk linkte bekleme olmasın)."""
        barrier = threading.Barrier(2, timeout=10)

        def _warm():
            try:
                _get_ydl(fmt).get_info_extractor("Youtube")
            except Exception:
                pass
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass

        for _ in range(2):
            try:
                self._pool.submit(_warm)
            except RuntimeError:  # uygulama kapanırken
                return

    def get_cached(self, src, fmt):
        with self._lock:
            r = self._mem.get((src, fmt))
            if r and r.expires > time.time():
                return r
            if r:
                self._mem.pop((src, fmt), None)
        return None

    def request(self, src, fmt):
        key = (src, fmt)
        cached = self.get_cached(src, fmt)
        if cached:
            return cached
        if key in self._inflight:
            return
        self._inflight.add(key)
        try:
            self._pool.submit(self._work, src, fmt)
        except RuntimeError:  # uygulama kapanırken
            self._inflight.discard(key)

    def invalidate(self, src):
        """Bu kaynağın kayıtlı adreslerini sil (süresi dolmuş / sunucu reddetmiş olabilir)."""
        with self._lock:
            for k in [k for k in self._mem if k[0] == src]:
                self._mem.pop(k, None)
        self._save_disk()

    def _work(self, src, fmt):
        key = (src, fmt)
        try:
            r = extract(src, fmt)
            with self._lock:
                self._mem.pop(key, None)
                self._mem[key] = r        # en yeni sona
            self._save_disk()
            self.done.emit(src, fmt, r)
        except Exception as e:
            self.failed.emit(src, fmt, str(e))
        finally:
            self._inflight.discard(key)

    def shutdown(self):
        self._pool.shutdown(wait=False, cancel_futures=True)
