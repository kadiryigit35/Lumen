"""Kalıcı küçük veriler: kaldığı yerden devam ve son açılanlar."""
import json
import time

from . import media

RESUME_MAX = 300
AUDIO_RESUME_MIN = 600   # sn: şarkılar baştan çalsın; yalnız uzun sesler (podcast vb.) kaldığı yerden sürsün
RECENT_MAX = 12


class Store:
    def __init__(self, cfg):
        self.cfg = cfg

    def _read(self, key, default):
        try:
            return json.loads(self.cfg.get(key))
        except Exception:
            return default

    def _write(self, key, value):
        text = json.dumps(value, ensure_ascii=False)
        if text != self.cfg.get(key):
            self.cfg.set(key, text)

    # --- kaldığı yerden devam
    def resume_get(self, src) -> float:
        d = self._read("resume", {}).get(src)
        # seste süresi kısa ya da bilinmeyen (eski) kayıt yok sayılır: şarkı baştan çalsın
        if d and media.kind_of(src) == media.AUDIO and d.get("d", 0) < AUDIO_RESUME_MIN:
            return 0.0
        return float(d["p"]) if d else 0.0

    def resume_set(self, src, pos, dur):
        d = self._read("resume", {})
        min_dur = AUDIO_RESUME_MIN if media.kind_of(src) == media.AUDIO else 30
        if dur >= min_dur and 10 <= pos <= dur - 10:
            d[src] = {"p": round(pos, 1), "d": round(dur), "t": time.time()}
        else:
            d.pop(src, None)  # baştaysa ya da bittiyse hatırlama
        if len(d) > RESUME_MAX:
            newest = sorted(d.items(), key=lambda kv: kv[1]["t"], reverse=True)[:RESUME_MAX]
            d = dict(newest)
        self._write("resume", d)

    # --- son açılanlar
    def recent(self):
        return self._read("recent", [])

    def recent_add(self, src):
        lst = [s for s in self.recent() if s != src]
        lst.insert(0, src)
        self._write("recent", lst[:RECENT_MAX])

    def recent_clear(self):
        self._write("recent", [])
