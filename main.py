import os
import sys

if "--subtrans-worker" in sys.argv:
    from app.subtrans.worker import main as _worker_main
    _worker_main(sys.argv[sys.argv.index("--subtrans-worker") + 1:])
    sys.exit(0)

# Pencereli (--noconsole) exe'de stdout/stderr None olabilir; yazan kütüphaneler çökmesin
for _name in ("stdout", "stderr"):
    if getattr(sys, _name) is None:
        setattr(sys, _name, open(os.devnull, "w", encoding="utf-8"))

from app import paths  # noqa: E402

# venv aktive edilmeden çalıştırılsa bile mpv, venv içindeki yt-dlp'yi bulabilsin
os.environ["PATH"] = os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")

# Deno'yu (yt-dlp'nin YouTube için ihtiyaç duyduğu JS ortamı) yaygın kurulum klasörlerinde ara.
# IDE/terminal eski PATH ile açıldıysa bile Lumen onu bulabilsin.
_home = os.path.expanduser("~")
for _d in (
    os.path.join(_home, ".deno", "bin"),
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Links"),
    os.path.join(_home, "AppData", "Local", "Microsoft", "WinGet", "Links"),
    "/usr/local/bin",
):
    if _d and os.path.isdir(_d) and _d not in os.environ["PATH"]:
        os.environ["PATH"] = _d + os.pathsep + os.environ["PATH"]

if sys.platform == "win32":
    # libmpv-2.dll + ffmpeg/ffprobe/yt-dlp: exe klasörü → gömülü dizin (_MEIPASS) → tools klasörü.
    # Geliştirmede bunların hepsi proje köküdür (libmpv-2.dll'yi main.py'nin yanına koymak yeterli).
    paths.setup_dll_search()
elif sys.platform.startswith("linux"):
    # mpv/VLC'yi pencereye gömmek için X11 (xcb) gerekir; Wayland'de XWayland üzerinden çalışır
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

from PySide6.QtWidgets import QApplication  # noqa: E402

if "--check-qt" in sys.argv:
    from PySide6.QtWidgets import QWidget
    _app = QApplication([sys.argv[0]])
    _widget = QWidget()
    sys.exit(0)

from app.window import MainWindow  # noqa: E402


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Lumen")
    from app import effects, i18n
    from app.config import Config
    i18n.set_language(Config().get("language"))   # ilk pencere oluşmadan önce
    if os.environ.get("LUMEN_PERF"):
        from app import perf
        perf.start(app)
    win = MainWindow()
    if len(sys.argv) > 1:
        win.show()
        win.open_source(sys.argv[1])
    elif effects.enabled(win.cfg, "fx_splash"):
        def reveal():
            effects._fade(win, effects.duration(win.cfg, 220))   # önce saydam yap, sonra göster: parlama olmaz
            win.show()
        effects.Splash(win, win.cfg, win._accent, on_done=reveal)
    else:
        win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
