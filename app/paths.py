"""Geliştirme ortamı ve PyInstaller (.exe) ortamında tutarlı dosya yolları.

- resource_dir(): salt-okunur, pakete gömülü varlıklar (libmpv-2.dll, ikon/stil dosyaları vb.).
    .exe'de geçici `sys._MEIPASS` dizini, geliştirmede proje kökü.
- app_dir():      .exe'nin bulunduğu klasör (`Path(sys.executable).parent`), geliştirmede proje kökü.
- user_root():    modeller, ayarlar ve kullanıcı verisi için YAZILABİLİR kök. Normalde app_dir();
                  oraya yazılamıyorsa (ör. Program Files) %LOCALAPPDATA%\\Lumen.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Lumen"
_SRC_ROOT = Path(__file__).resolve().parent.parent      # d:/lumen (geliştirme)
_user_root: Path | None = None


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def resource_dir() -> Path:
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return _SRC_ROOT


def resource_path(*parts: str) -> Path:
    """Pakete gömülü bir dosyanın yolu (ör. resource_path('assets', 'lumen.ico'))."""
    return resource_dir().joinpath(*parts)


def app_dir() -> Path:
    return Path(sys.executable).parent if is_frozen() else _SRC_ROOT


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / f".lumen_write_test_{os.getpid()}"
        probe.write_text("x")
        probe.unlink()
        return True
    except OSError:
        return False


def user_root() -> Path:
    global _user_root
    if _user_root is None:
        base = app_dir()
        if (is_frozen() and (base / "installed.ini").is_file()) or not _writable(base):
            base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".local" / "share")) / APP_NAME
            base.mkdir(parents=True, exist_ok=True)
        _user_root = base
    return _user_root


def models_dir() -> Path:
    return user_root() / "models"


def playlists_dir() -> Path:
    """Kaydedilmiş oynatma listeleri (JSON): <uygulama klasörü>/playlists  (geliştirmede D:\\lumen\\playlists)"""
    return user_root() / "playlists"


def nllb_dir() -> Path:
    """NLLB-200 çeviri modelinin yeri: <exe klasörü>/models/nllb-200"""
    return models_dir() / "nllb-200"


def data_dir() -> Path:
    """Ayarlar, çözülmüş bağlantı önbelleği vb. Geliştirmede eski konum (~/.lumen) korunur."""
    d = (user_root() / "data") if is_frozen() else (Path.home() / ".lumen")
    d.mkdir(parents=True, exist_ok=True)
    return d


def make_qsettings():
    """.exe'de ayarlar exe'nin yanındaki data/settings.ini dosyasında (taşınabilir);
    geliştirmede mevcut kayıt defteri anahtarı kullanılmaya devam eder."""
    from PySide6.QtCore import QSettings
    if is_frozen():
        return QSettings(str(data_dir() / "settings.ini"), QSettings.IniFormat)
    return QSettings("Lumen", "LumenPlayer")


def setup_dll_search():
    """libmpv-2.dll ve yardımcı araçlar (ffmpeg, yt-dlp, deno…) hem geliştirmede hem .exe'de bulunsun.
    Öncelik: exe klasörü (kullanıcı kendi libmpv'sini koyabilir) → gömülü dizin → tools klasörü."""
    dirs: list[Path] = []
    for d in (app_dir(), resource_dir(), app_dir() / "tools"):
        if d.is_dir() and d not in dirs:
            dirs.append(d)
    if not dirs:
        return
    os.environ["PATH"] = os.pathsep.join(str(d) for d in dirs) + os.pathsep + os.environ.get("PATH", "")
    if os.name == "nt":
        for d in dirs:
            try:
                os.add_dll_directory(str(d))
            except OSError:
                pass
