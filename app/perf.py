"""İsteğe bağlı takılma kaydedici (LUMEN_PERF=1): arayüz thread'i takılınca o an çalışan kodu perf.log'a yazar."""
import sys
import threading
import time
import traceback

from PySide6.QtCore import QTimer

from . import paths

STALL = 0.08   # sn


def start(app):
    main_id = threading.get_ident()
    beat = [time.monotonic()]
    path = paths.user_root() / "perf.log"

    timer = QTimer(app)
    timer.timeout.connect(lambda: beat.__setitem__(0, time.monotonic()))
    timer.start(20)

    def write(text):
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")

    def watch():
        reported = None
        while True:
            time.sleep(0.02)
            last = beat[0]
            late = time.monotonic() - last
            if late > STALL and reported != last:
                reported = last
                frame = sys._current_frames().get(main_id)
                stack = "".join(traceback.format_stack(frame)) if frame else ""
                others = ", ".join(t.name for t in threading.enumerate())
                write(f"--- {time.strftime('%H:%M:%S')} takılma >{late:.2f} sn · thread'ler: {others}\n{stack}")
            elif reported is not None and last != reported:
                write(f"    bitti, yaklaşık {last - reported:.2f} sn sürdü")
                reported = None

    write(f"=== oturum {time.strftime('%Y-%m-%d %H:%M:%S')}")
    threading.Thread(target=watch, name="lumen-perf", daemon=True).start()
