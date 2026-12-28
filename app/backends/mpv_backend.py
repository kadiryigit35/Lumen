import locale
import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import Signal

from .. import profiles, resolver
from ..i18n import tr
from .base import NativeVideoWidget, PlayerBackend

# Ağ videoları için hızlı başlatma: daha kısa analiz, bağlantı kopunca yeniden bağlanma
NET_FAST = {
    "demuxer-lavf-analyzeduration": 1.5,
    "demuxer-lavf-probesize": 2097152,
    "network-timeout": 60,
    "stream-lavf-o": "reconnect=1,reconnect_streamed=1,reconnect_on_network_error=1,reconnect_delay_max=5,multiple_requests=1",
}
NET_DEFAULT = {
    "demuxer-lavf-analyzeduration": 0.0,   # 0 = otomatik, geçerli
    "demuxer-lavf-probesize": 5000000,     # ffmpeg varsayılanı (en az 32 olmalı)
    "network-timeout": 60,
    "stream-lavf-o": "reconnect=1,reconnect_streamed=1,reconnect_on_network_error=1,reconnect_delay_max=5,multiple_requests=1",
}
# ffmpeg çözücüsünün zararsız uyarıları: hata gibi gösterilmez, yalnızca sayılır
DECODER_NOISE = (
    "missing picture", "error while decoding", "invalid nal", "co located pocs", "mmco", "non-existing pps",
    "no frame!", "decode_slice_header", "reference picture missing", "concealing", "block unavailable",
    "frame num gap", "sps unavailable", "pps unavailable", "corrupt", "invalid level prefix",
    "reorder buffer", "number of reference frames", "illegal short term",
    "failed setup for format", "hardware accelerator", "hwaccel", "getting hw frame",
)

# Arama sonrası donma: mpv bir arama sonrası önbellek boş kalırsa bu kadar saniye veri birikene dek bekler;
# ayrıca ses çıkış tamponu bu kadar dolmadan ses başlamaz. İkisi de her aramada doğrudan gecikme olarak
# görünür: küçük tutulmalı (daha uzun değerler aramalarda 2-3 sn donma yapıyordu).
ONLINE_CACHE_PAUSE_WAIT = 0.5   # sn
ONLINE_CACHE_FWD_MIB = 512
ONLINE_CACHE_BACK_MIB = 192
ONLINE_READAHEAD_SECS = 600
ONLINE_AUDIO_BUFFER = 0.5       # sn (mpv varsayılanı: 0.2)


def _load_options(options):
    """mpv'nin %uzunluk% biçimi bayt sayar. Başlık ve URL içindeki virgüller seçenek ayırmamalı."""
    return ",".join(f"{key}=%{len(value.encode('utf-8'))}%{value}" for key, value in options.items())


MOUSE_KEYS = (("MBTN_LEFT", "click"), ("MBTN_LEFT_DBL", "dblclick"), ("MBTN_MID", "mid"),
              ("WHEEL_UP", "wheel_up"), ("WHEEL_DOWN", "wheel_down"))

# mpv'nin çift tıklama sayım süresi (ms). Arayüz tek tıklamayı bundan biraz daha uzun bekletir ki çift tıklamayla çakışmasın.
DOUBLE_CLICK_MS = 350


class MpvBackend(PlayerBackend):
    name = "mpv"
    _entry_event = Signal(object, str, str)
    playback_restarted = Signal()   # arama / yükleme sonrası görüntü ve ses gerçekten yeniden başladı

    def __init__(self, parent=None):
        super().__init__(parent)
        import mpv  # libmpv bulunamazsa burada hata verir

        if not sys.platform.startswith("win"):
            locale.setlocale(locale.LC_NUMERIC, "C")  # mpv için şart

        self._video = NativeVideoWidget()
        self._prof_cache = (100, 50)
        self._online = False

        self._has_file = False
        self._pending_start = 0.0
        self._last_pos = -1.0
        self.decoder_warnings = 0
        self._entry_id = None         # arayüzün beklediği loadfile
        self._event_id = None         # mpv olay kuyruğunda işlenen dosya
        self._last_err = ""
        self._headers = []
        self._default_ua, self._ua_set = None, False

        shots = Path.home() / "Pictures" / "Lumen"
        try:
            shots.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

        self._mpv = None
        self._pending = {}  # mpv oluşmadan gelen ayarlar burada bekler
        self._shots = str(shots)
        self.screenshot_dir = str(shots)
        self._entry_event.connect(self._handle_entry_event)

        # sürükleme aramaları ayrı thread'de: disk / önbellek beklerken arayüz kilitlenmesin
        self._scrub_target = None
        self._scrub_stop = False
        self._scrub_lock = threading.Lock()
        self._scrub_wake = threading.Event()
        self._scrub_thread = None

    def scrub(self, seconds):
        """Beklemeden döner; yalnızca en son hedef aranır."""
        if self._mpv is None:
            return
        if self._scrub_thread is None:
            self._scrub_thread = threading.Thread(target=self._scrub_loop, name="lumen-scrub", daemon=True)
            self._scrub_thread.start()
        self._scrub_target = seconds
        self._scrub_wake.set()

    def scrub_end(self):
        """Bekleyen hedefi iptal et; döndüğünde eski bir arama artık son aramadan sonra gidemez."""
        with self._scrub_lock:
            self._scrub_target = None

    def _scrub_loop(self):
        while True:
            self._scrub_wake.wait()
            self._scrub_wake.clear()
            if self._scrub_stop:
                return
            with self._scrub_lock:
                t, self._scrub_target = self._scrub_target, None
                if t is None:
                    continue
                self.seek(t, fast=True)
            deadline = time.monotonic() + 1.0
            time.sleep(0.06)
            while not self._scrub_stop and time.monotonic() < deadline and self.prop("seeking", False):
                time.sleep(0.02)   # önceki arama bitmeden yenisini gönderme

    # --- yardımcılar
    def _set(self, key, value):
        if self._mpv is None:
            self._pending[key] = value
            return True
        try:
            self._mpv[key] = value
            return True
        except Exception:
            return False

    def _mouse_cb(self, name):
        def cb(*args):
            state = args[0] if args and isinstance(args[0], str) else ""
            if state[:1] in ("u", "r"):  # yalnızca basış; bırakma/tekrar yok sayılır
                return
            self.mouse_action.emit(name)
        return cb

    def _ensure_mpv(self):
        if self._mpv is not None:
            return True
        import mpv
        wid = int(self._video.winId())  # artık widget ekranda, HWND kalıcı
        self._mpv = mpv.MPV(
            wid=str(wid),
            input_default_bindings="no",
            input_vo_keyboard="no",
            input_cursor="yes",
            input_doubleclick_time=DOUBLE_CLICK_MS,
            osc="no",
            ytdl="yes",
            keep_open="yes",
            cursor_autohide="2000",
            osd_font_size="30",
            osd_bar="no",
            screenshot_directory=self._shots,
            screenshot_format="jpg",
            log_handler=self._log,
            loglevel="error",
            cache="yes",
            hr_seek_framedrop="yes",
            audio_stream_silence="yes",
            image_display_duration="inf",   # görsel, kullanıcı geçene kadar ekranda kalır
        )
        self._set("ytdl-raw-options", "no-playlist=")

        self._mpv.observe_property("time-pos", self._on_time)
        self._mpv.observe_property("duration", self._on_duration)
        self._mpv.observe_property("pause", self._on_pause)
        self._mpv.observe_property("eof-reached", self._on_eof)
        self._mpv.observe_property("media-title", self._on_title)

        @self._mpv.event_callback("start-file")
        def _(event):
            self._event_id = event.data.playlist_entry_id
            self._last_err = ""

        @self._mpv.event_callback("file-loaded")
        def _(event):
            self._entry_event.emit(self._event_id, "loaded", "")

        @self._mpv.event_callback("playback-restart")
        def _(event):
            self._entry_event.emit(self._event_id, "restart", "")

        @self._mpv.event_callback("end-file")
        def _(event):
            data = event.data
            if data.reason == data.ERROR:
                self._entry_event.emit(data.playlist_entry_id, "error", self._last_err or "Medya açılamadı.")
            elif data.reason == data.REDIRECT and data.playlist_insert_num_entries:
                self._entry_event.emit(data.playlist_entry_id, "redirect", str(data.playlist_insert_id))
            self._event_id = None

        for key, name in MOUSE_KEYS:
            try:
                self._mpv.register_key_binding(key, self._mouse_cb(name))
            except Exception:
                pass

        for k, v in self._pending.items():  # bekleyen ayarları uygula
            self._set(k, v)
        self._pending.clear()
        return True

    # --- mpv thread'inden gelen geri çağrılar (Qt sinyalleri kuyruğa alınır)
    def _log(self, level, prefix, text):
        print(f"MPV {level} [{prefix}] {text.strip()}", flush=True)
        if level not in ("error", "fatal"):
            return
        low = text.lower()
        if any(n in low for n in DECODER_NOISE):
            self.decoder_warnings += 1
            return
        # FFmpeg başka bir akış/çözücü deneyip oynatmaya devam edebilir. Bir günlük
        # satırı yüzünden oynatmayı kesme. Kesin hatayı end-file olayı bildirir.
        if not self._last_err or any(s in low for s in ("403", "forbidden", "timed out", "connection reset")):
            self._last_err = f"[{prefix}] {text.strip()}"

    def _on_time(self, _name, value):
        if value is None:
            return
        if abs(value - self._last_pos) >= 0.2:
            self._last_pos = value
            self.position_changed.emit(float(value))

    def _on_duration(self, _name, value):
        if value:
            self.duration_changed.emit(float(value))

    def _on_pause(self, _name, value):
        if self._has_file:
            self._set_state("paused" if value else "playing")

    def _on_title(self, _name, value):
        if value:
            self.title_changed.emit(str(value))

    def _on_eof(self, _name, value):
        if value:
            self._entry_event.emit(self._event_id, "eof", "")

    def _handle_entry_event(self, entry_id, event, detail):
        # Durdurulan ya da değiştirilen dosyanın gecikmiş olayı yeni dosyaya ait değil.
        if self._entry_id is None or (self._entry_id and self._entry_id != entry_id):
            return
        if event == "redirect":
            self._entry_id = int(detail)
        elif event == "error":
            self._entry_id = None
            self._has_file = False
            self._set_state("idle")
            self.error.emit(detail)
        elif event == "eof":
            self.ended.emit()
        elif event == "restart":
            self.playback_restarted.emit()
        elif event == "loaded":
            self._has_file = True
            if self._pending_start > 1:
                self.seek(self._pending_start)
            self._pending_start = 0.0
            self._set_state("paused" if self.prop("pause", False) else "playing")
            self.loaded.emit()

    # --- arayüz
    def widget(self):
        return self._video

    def rebind_window(self):
        """Video widget'ı yeni bir pencere kimliği aldıysa mpv çıkışını ona taşır."""
        if self._mpv is None:
            return
        track = self.prop("vid", "auto") or "auto"
        self._set("wid", str(int(self._video.winId())))
        self._set("vid", "no")
        self._set("vid", track)

    def load(self, url, start=0.0, audio=None, headers=None, use_ytdl=None, title=None):
        self._ensure_mpv()
        self._has_file = False
        self._pending_start = start
        self._last_pos = -1.0
        is_net = resolver.is_url(url)
        if use_ytdl is None:
            use_ytdl = is_net and not resolver.looks_direct(url)

        opts = dict(NET_FAST if (is_net and self.fast_start) else NET_DEFAULT)
        for k, v in opts.items():
            self._set(k, v)

        self._online = is_net
        self._apply_cache()
        self._set("demuxer-seekable-cache", "yes" if is_net else "auto")
        self._set("cache", "yes")
        # Ayrı ses akışında 4 MiB dakikalarca sese denk gelebilir. mpv'nin
        # arayı okuyarak geçmek yerine yeni bir Range isteği açmasını sağla.
        # İleri/geri sarma önbelleği bundan bağımsız, _apply_cache içinde.
        self._set("stream-buffer-size", "4MiB" if is_net and not audio else "128KiB")
        self._set("force-seekable", "yes" if is_net else "no")
        self._set("demuxer-donate-buffer", "yes")

        # Arama sonrası donmayı küçük tutan değerler (ONLINE_* sabitlerinin yanındaki nota bak)
        self._set("cache-pause", "yes")
        self._set("cache-pause-wait", ONLINE_CACHE_PAUSE_WAIT if is_net else 1.0)
        self._set("audio-buffer", ONLINE_AUDIO_BUFFER if is_net else 0.2)
        self._set("hr-seek-framedrop", "yes")
        self._set("audio-stream-silence", "yes")

        # Headers
        header_list = []
        if isinstance(headers, dict):
            header_list = [f"{k}: {v}" for k, v in headers.items()]
        elif isinstance(headers, list):
            header_list = headers
        self._headers = list(header_list)

        if self._default_ua is None:
            self._default_ua = str(self.prop("user-agent", "") or "") or "libmpv"
        ua = next((h.split(":", 1)[1].strip() for h in header_list if h.lower().startswith("user-agent:")), "")
        header_list = [h for h in header_list if not h.lower().startswith("user-agent:")]
        if ua or self._ua_set:
            self._set("user-agent", ua or self._default_ua)
        self._ua_set = bool(ua)

        if header_list:
            self._set("http-header-fields", header_list)
        else:
            self._set("http-header-fields", "")

        load_opts = {}
        if audio:
            load_opts["audio-files"] = audio
        if title:
            load_opts["force-media-title"] = title
        load_opts["ytdl"] = "yes" if use_ytdl else "no"
        # keep-open can pause the old file at EOF after loadfile has been requested.
        # Apply the unpause when mpv starts the new file.
        load_opts["pause"] = "no"

        self._entry_id = None
        try:
            # mpv 0.38'de araya index eklendi. Adlı argümanlarla konumu mpv'ye bırak;
            # python-mpv 1.0.5'te mpv_version_tuple bulunmuyor.
            result = self._mpv.command("loadfile", url=url, flags="replace", options=_load_options(load_opts))
            self._entry_id = (result or {}).get("playlist_entry_id", 0)
        except Exception as exc:
            self.error.emit(str(exc))

    def play(self):
        if self._mpv: self._mpv.pause = False

    def pause(self):
        if self._mpv: self._mpv.pause = True

    def stop(self):
        self._entry_id = None
        self._has_file = False
        try:
            self._mpv.command("stop")
        except Exception:
            pass
        self._set_state("idle")

    def seek(self, seconds, fast=False, exact=False):
        """fast=True → yalnızca anahtar kare (online aramalar için önerilen).
        exact=True → hr-seek ne olursa olsun tam o saniyeye git (A-B loop, kare adımlama)."""
        try:
            ref = "absolute+exact" if exact else ("absolute+keyframes" if fast else "absolute")
            # python-mpv's seek() adds a separate precision argument defaulting to keyframes.
            self._mpv.command("seek", seconds, ref)
        except Exception:
            pass

    def set_volume(self, volume):
        self._set("volume", volume)

    def set_muted(self, muted):
        self._set("mute", muted)

    def set_speed(self, speed):
        self._set("speed", speed)

    def _apply_cache(self):
        fwd, back = self._prof_cache
        if self._online:
            fwd = max(fwd, ONLINE_CACHE_FWD_MIB)
            back = max(back, ONLINE_CACHE_BACK_MIB)
        self._set("demuxer-max-bytes", f"{fwd}MiB")
        self._set("demuxer-max-back-bytes", f"{back}MiB")
        self._set("demuxer-readahead-secs", ONLINE_READAHEAD_SECS if self._online else 120)

    def apply_profile(self, profile_key, quality="profile", hwdec=True):
        opts = profiles.mpv_options(profile_key, hwdec)
        self._prof_cache = tuple(int(opts.pop(key).removesuffix("MiB"))
                                 for key in ("demuxer-max-bytes", "demuxer-max-back-bytes"))
        self._apply_cache()
        opts["ytdl-format"] = profiles.ytdl_format(profile_key, quality)
        for key, value in opts.items():
            self._set(key, value)

    def osd(self, text, ms=1200):
        try:
            self._mpv.command("show-text", tr(text), str(ms))
        except Exception:
            pass

    def message(self, text=None):
        self._video.set_message(text)

    def prop(self, name, default=None):
        if self._mpv is None:
            return default
        try:
            # Bracket access addresses mpv options, not playback properties.
            v = getattr(self._mpv, name.replace("-", "_"))
            return default if v is None else v
        except Exception:
            return default

    def set_prop(self, name, value):
        return self._set(name, value)

    def command(self, *args):
        try:
            self._mpv.command(*[str(a) for a in args])
            return True
        except Exception:
            return False

    def tracks(self, kind):
        out = []
        try:
            raw = None
            try:
                raw = self._mpv.track_list
            except Exception:
                pass
            if not raw:
                try:
                    raw = self._mpv["track-list"]
                except Exception:
                    pass
            for t in raw or []:
                if not isinstance(t, dict):
                    try:
                        t = dict(t)
                    except Exception:
                        continue
                if t.get("type") == kind:
                    out.append({
                        "id": t.get("id"),
                        "lang": t.get("lang") or "",
                        "title": t.get("title") or "",
                        "selected": bool(t.get("selected")),
                        "albumart": bool(t.get("albumart")),
                        "external": bool(t.get("external")),
                        "external_filename": (
                                t.get("external-filename")
                                or t.get("external_filename")
                                or ""
                        ),
                        "codec": t.get("codec") or "",
                        "ff_index": t.get("ff-index", t.get("ff_index")),
                        "forced": bool(t.get("forced")),
                        "default": bool(t.get("default")),
                    })
        except Exception as e:
            print(f"[mpv tracks({kind}) ERROR] {type(e).__name__}: {e}", flush=True)
        return out

    def media_info(self):
        rows = []

        def get(name):
            if self._mpv is None:
                return False, None
            try:
                return True, self._mpv[name]
            except Exception:
                return False, None

        def val(name, default=None):
            ok, v = get(name)
            return v if ok and v is not None else default

        def num(name, fmt_):
            ok, v = get(name)
            return fmt_(v) if ok and isinstance(v, (int, float)) else "?"

        def add(label, value):
            if value not in (None, "", {}):
                rows.append((label, str(value)))

        vp = val("video-params", {}) or {}
        src = str(val("path", "") or "")
        # 'path' okunamasa bile başka işaretlerden yüklü bir medya olduğunu anla (aksi halde boş görünür)
        loaded = bool(src) or val("idle-active") is False or val("duration") is not None \
            or val("time-pos") is not None
        if not loaded:
            return []
        add("Başlık", val("media-title"))
        add("Kaynak", src if len(src) <= 110 else src[:109] + "…")
        add("Kapsayıcı", val("file-format"))
        add("Video codec", val("video-codec"))
        if vp.get("w"):
            add("Çözünürlük", f"{vp.get('w')}×{vp.get('h')}")
        fps = val("container-fps")
        add("Kare hızı (dosya)", f"{fps:.2f}" if isinstance(fps, (int, float)) else None)
        add("Gerçek gösterim hızı", num("estimated-vf-fps", lambda v: f"{v:.1f} kare/sn"))

        ok, hw = get("hwdec-current")
        _, setting = get("hwdec")
        if isinstance(setting, (list, tuple)):
            setting = ", ".join(str(s) for s in setting)
        if not ok:
            hw_txt = "okunamadı"
        elif hw in (None, "", "no"):
            hw_txt = "kapalı (yazılım çözme)"
            if setting not in (None, "", "no"):
                hw_txt += " — ayar açık, ama bu codec / ekran kartı donanımla çözülemiyor olabilir"
        else:
            hw_txt = f"açık ({hw})"
        add("Donanım çözümleme", hw_txt)
        add("Donanım çözümleme ayarı", setting)

        add("Atlanan kare (çözücü / ekran)",
            f"{num('decoder-frame-drop-count', str)} / {num('frame-drop-count', str)}")
        add("Geciken kare (ekran)", num("vo-delayed-frame-count", str))
        add("Ses-görüntü farkı", num("avsync", lambda v: f"{v * 1000:.0f} ms"))
        add("Ses codec", val("audio-codec-name"))
        vb = val("video-bitrate")
        add("Video bit hızı", f"{vb / 1000:.0f} kb/sn" if isinstance(vb, (int, float)) else None)
        if self.decoder_warnings:
            add("Çözücü uyarıları (genelde zararsız)", self.decoder_warnings)

        add("Önbellekteki süre", num("demuxer-cache-duration", lambda v: f"{v:.1f} sn"))
        ok, spd = get("cache-speed")
        if ok and isinstance(spd, (int, float)):
            add("İndirme hızı", f"{spd / 1048576:.2f} MB/sn")
        if val("paused-for-cache"):
            add("Önbellek", "doluyor — oynatma ağı bekliyor")

        add("Görüntü çıkışı / ekran eşleme", f"{val('current-vo', '?')} / {val('video-sync', '?')}")
        interp = {True: "açık", False: "kapalı"}.get(val("interpolation"), "?")
        add("Ölçekleme / ara değerleme", f"{val('scale', '?')} / {interp}")
        return rows

    def add_subtitle(self, path, title=None, lang=None):
        if self._mpv is None:
            return False
        try:
            clean_path = str(path)
            if not clean_path.lower().startswith(("http://", "https://")):
                clean_path = os.path.abspath(clean_path)
            args = ["sub-add", clean_path, "select"]
            if title:
                args.append(str(title))
                if lang:
                    args.append(str(lang))
            print(f"[add_subtitle] mpv sub-add çağrılıyor: {args}", flush=True)
            self._mpv.command(*args)
            self.set_sub_visible(True)
            return True
        except Exception as e:
            print(f"[add_subtitle ERROR] {type(e).__name__}: {e}", flush=True)
            return False

    def http_headers(self):
        return list(self._headers)

    def current_sub_filename(self) -> str:
        if self._mpv is None:
            return ""
        for prop in ("current-tracks/sub/external-filename",):
            try:
                v = self._mpv[prop]
                if v:
                    return str(v)
            except Exception:
                pass
        try:
            for t in self._mpv.track_list or []:
                if t.get("type") == "sub" and t.get("selected"):
                    fn = t.get("external-filename") or t.get("external_filename") or ""
                    if fn:
                        return str(fn)
        except Exception:
            pass
        return ""

    def all_sub_filenames(self) -> list[str]:
        result = []
        try:
            for t in self._mpv.track_list or []:
                if t.get("type") == "sub":
                    fn = t.get("external-filename") or t.get("external_filename") or ""
                    if fn:
                        result.append(str(fn))
        except Exception:
            pass
        return result

    def subtitle_tracks(self):
        return self.tracks("sub")

    def set_subtitle_track(self, track_id):
        try:
            if track_id:
                self._mpv.sid = int(track_id)
                self._mpv.sub_visibility = True
            else:
                self._mpv.sid = "no"
        except Exception:
            pass

    def sub_visible(self):
        return bool(self.prop("sub-visibility", True))

    def set_sub_visible(self, visible):
        self._set("sub-visibility", bool(visible))

    def sub_delay(self):
        try:
            return float(self.prop("sub-delay", 0.0) or 0.0)
        except Exception:
            return 0.0

    def set_sub_delay(self, seconds):
        self._set("sub-delay", float(seconds))

    def apply_subtitle_style(self, options):
        for key, value in options.items():
            self._set(key, value)

    def shutdown(self):
        self._entry_id = None
        self._scrub_stop = True
        self._scrub_wake.set()
        if self._scrub_thread is not None:
            self._scrub_thread.join(2.0)
        try:
            self._mpv.terminate()
        except Exception:
            pass
