# -*- mode: python ; coding: utf-8 -*-
# Lumen — PyInstaller tanımı.   Derleme:  build.bat   (ya da:  pyinstaller --noconfirm --clean lumen.spec)
#
# Çıktı: dist/Lumen/Lumen.exe  (+ _internal/ klasörü). "onedir" bilerek seçildi:
#   * çeviri/indirme işçi süreci aynı exe'yi yeniden başlatır; "onefile" olsaydı her seferinde yüzlerce MB geçici
#     klasöre açılırdı (yavaş açılış, antivirüs yanlış alarmı).
#   * Model (NLLB-200), ayarlar ve kullanıcı verisi pakete GÖMÜLMEZ; exe'nin yanındaki models/ ve data/ içine yazılır.
from pathlib import Path
import sys

from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_delvewheel_libs_directory,
    collect_dynamic_libs,
    collect_submodules,
    copy_metadata,
)

ROOT = Path(SPECPATH)

# PyAV, ONNX Runtime, certifi ve yt-dlp'nin hazır hook'ları da çalışır.
datas = collect_data_files("faster_whisper", includes=["assets/*.onnx"])
datas += copy_metadata("huggingface-hub", recursive=True)
binaries = collect_dynamic_libs("ctranslate2")
hiddenimports = [
    # Model indirme API'leri ve YouTube JS çözücüsü çalışma anında içe aktarılır.
    "huggingface_hub._snapshot_download",
    "huggingface_hub.hf_api",
    "yt_dlp_ejs.yt.solver",
]
hiddenimports += collect_submodules("yt_dlp.extractor")

# libmpv: exe'nin yanına (_internal) konur; kullanıcı isterse exe klasörüne kendi libmpv-2.dll'ini koyup değiştirebilir
LIBMPV = ROOT / "libmpv-2.dll"
if sys.platform == "win32":
    datas, binaries = collect_delvewheel_libs_directory("sentencepiece", datas=datas, binaries=binaries)
    if not LIBMPV.exists():
        raise SystemExit("libmpv-2.dll proje klasöründe bulunamadı; derlemeden önce main.py'nin yanına koyun.")
    binaries.append((str(LIBMPV), "."))

# İkon (build.bat yoksa üretir). Uygulama içi ikonlar kodla çizildiği için başka statik dosya gerekmez.
ICON = ROOT / "assets" / "lumen.ico"
VERSION_INFO = ROOT / "packaging" / "version_info.txt"

EXCLUDES = [
    # Gereksiz ağır kütüphaneler: bunlar pakete girerse yüzlerce MB / GB şişer
    "torch", "torchvision", "torchaudio", "transformers", "tensorflow",
    "matplotlib", "pandas", "scipy", "IPython", "tkinter",
    "PyQt5", "PyQt6", "PySide2",
    "vlc", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    # SQLite yt-dlp'nin tarayıcı çerezlerini okuyabilmesi için kalır.
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)
if sys.platform == "win32":
    # Qt uses the unversioned Windows ICU API. A third-party ICU found on
    # the build host's PATH may have the same filename and versioned exports.
    a.binaries = [entry for entry in a.binaries
                  if entry[0].lower() not in {"icuuc.dll", "icuin.dll", "icu.dll", "icudt78.dll"}]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Lumen",
    console=False,                      # pencereli uygulama (konsol yok)
    icon=str(ICON) if sys.platform == "win32" and ICON.exists() else None,
    version=str(VERSION_INFO) if sys.platform == "win32" and VERSION_INFO.exists() else None,
    upx=False,                          # UPX Qt / ctranslate2 DLL'lerini bozabilir
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Lumen",
)
