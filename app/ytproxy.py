"""Yerel ara sunucu (127.0.0.1): googlevideo adreslerini yt-dlp'nin yaptığı gibi 10 MiB'lık Range parçalarıyla
indirir ve mpv'ye tek parça bir akış gibi verir.

mpv'nin kendi HTTP katmanı bu adreslerde 403 aldığında (ya da sunucu parçasız isteği kısıtladığında) yedek yoldur.
Üst sunucudan gelen hata konsola `[ytproxy] ...` olarak yazılır, böylece sebep görünür."""
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

CHUNK = 10 * 1024 * 1024   # yt-dlp'nin YouTube için kullandığı parça boyu
READ = 256 * 1024
TIMEOUT = 25
MAX_ENTRIES = 64

_REG = {}
_srv = None
_lock = threading.Lock()


def proxyable(url):
    """Yalnızca googlevideo'nun 'videoplayback' adresleri ara sunucudan geçirilir."""
    try:
        p = urlparse(url or "")
    except ValueError:
        return False
    return p.scheme in ("http", "https") and (p.hostname or "").endswith("googlevideo.com") \
        and "videoplayback" in p.path


def _clean_headers(headers):
    if isinstance(headers, (list, tuple)):
        headers = dict(h.split(":", 1) for h in headers if ":" in h)
    out = {}
    for k, v in (headers or {}).items():
        if str(k).strip().lower() in ("range", "accept-encoding", "host", "connection", "content-length"):
            continue
        out[str(k).strip()] = str(v).strip()
    return out


class _Entry:
    def __init__(self, url, headers):
        self.url = url
        self.headers = _clean_headers(headers)
        q = parse_qs(urlparse(url).query)
        self.mime = (q.get("mime") or ["application/octet-stream"])[0]   # parse_qs yüzde kodlarını çözer
        try:
            self.total = int((q.get("clen") or [""])[0])
        except ValueError:
            self.total = None

    def open(self, start, end):
        h = dict(self.headers)
        h["Range"] = f"bytes={start}-{end}"
        h["Accept-Encoding"] = "identity"
        return urllib.request.urlopen(urllib.request.Request(self.url, headers=h), timeout=TIMEOUT)

    def size(self):
        if self.total is None:
            with self.open(0, 0) as r:
                m = re.search(r"/(\d+)$", r.headers.get("Content-Range", ""))
                self.total = int(m.group(1)) if m else None
        return self.total


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except OSError as e:
            if getattr(e, "winerror", None) not in (10053, 10054):
                raise

    def do_HEAD(self):
        self._serve(head=True)

    def do_GET(self):
        self._serve(head=False)

    def _fail(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _serve(self, head):
        ent = _REG.get(urlparse(self.path).path.strip("/"))
        if ent is None:
            self._fail(404)
            return
        try:
            total = ent.size()
        except urllib.error.HTTPError as e:
            print(f"[ytproxy] googlevideo HTTP {e.code} (boyut sorgusu)", flush=True)
            self._fail(502)
            return
        except Exception as e:
            print(f"[ytproxy] boyut alınamadı: {type(e).__name__}: {e}", flush=True)
            self._fail(502)
            return
        if not total:
            self._fail(502)
            return

        start, end, partial = 0, total - 1, False
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and (m.group(1) or m.group(2)):
            partial = True
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else total - 1
            else:   # son N bayt
                start, end = max(0, total - int(m.group(2))), total - 1
            end = min(end, total - 1)
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{total}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

        up = None
        if not head:
            try:   # ilk parçayı yanıt başlığından önce aç: üst sunucu reddederse mpv gerçek bir hata görsün
                up = ent.open(start, min(start + CHUNK - 1, end))
            except urllib.error.HTTPError as e:
                print(f"[ytproxy] googlevideo HTTP {e.code}", flush=True)
                self._fail(502)
                return
            except Exception as e:
                print(f"[ytproxy] bağlantı hatası: {type(e).__name__}: {e}", flush=True)
                self._fail(502)
                return

        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ent.mime)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        self.end_headers()
        if head:
            return

        pos = start
        try:
            while pos <= end:
                if up is None:
                    chunk_end = min(pos + CHUNK - 1, end)
                    for attempt in range(3):
                        try:
                            up = ent.open(pos, chunk_end)
                            break
                        except Exception as e:
                            if attempt == 2:
                                raise
                            time.sleep(0.3)
                before = pos
                with up:
                    # read() yavaş akışta bütün bloğu bekler. Özellikle arama
                    # sonrası ilk ses paketlerini hazır olur olmaz mpv'ye ilet.
                    while pos <= end:
                        buf = up.read1(min(READ, end - pos + 1))
                        if not buf:
                            break
                        self.wfile.write(buf)
                        pos += len(buf)
                up = None
                if pos == before:   # üst sunucu hiç veri vermedi: sonsuz döngüye girme
                    self.close_connection = True   # eksik Content-Length ile istemciyi bekletme
                    break
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass   # mpv bağlantıyı kapattı (arama / durdurma)
        except Exception as e:
            print(f"[ytproxy] akış kesildi: {type(e).__name__}: {e}", flush=True)
            self.close_connection = True


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 16

    def handle_error(self, request, client_address):
        # MPV bağlantıyı aniden kapattığında (seek, probe, durdurma) oluşan normal soket hatalarını bastır
        ex_type, ex_val, _ = sys.exc_info()
        if ex_type in (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            return
        if isinstance(ex_val, OSError) and (getattr(ex_val, "winerror", None) in (10053, 10054)
                                             or getattr(ex_val, "errno", None) in (10053, 10054)):
            return
        super().handle_error(request, client_address)


def register(url, headers=None):
    """Adresi ara sunucuya kaydeder; mpv'ye verilecek yerel adresi döndürür."""
    global _srv
    with _lock:
        if _srv is None:
            _srv = _Server(("127.0.0.1", 0), _Handler)
            threading.Thread(target=_srv.serve_forever, name="ytproxy", daemon=True).start()
        key = secrets.token_hex(8)
        _REG[key] = _Entry(url, headers)
        while len(_REG) > MAX_ENTRIES:
            del _REG[next(iter(_REG))]
        return f"http://127.0.0.1:{_srv.server_address[1]}/{key}"
