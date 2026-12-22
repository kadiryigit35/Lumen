"""packaging/version_info.txt üretir: Windows'ta Lumen.exe'nin Özellikler > Ayrıntılar sekmesindeki sürüm bilgisi.
Kaynak: app/version.py. build.bat bunu PyInstaller'dan önce çalıştırır; lumen.spec dosyayı varsa kullanır."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.version import APP_NAME, COMPANY, COPYRIGHT, DESCRIPTION, __version__  # noqa: E402


def _tuple(version: str):
    nums = []
    for part in version.split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        nums.append(int(digits) if digits else 0)
    return tuple((nums + [0, 0, 0, 0])[:4])


def _q(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\\'")


ver = _tuple(__version__)
text = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={ver},
    prodvers={ver},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', '{_q(COMPANY)}'),
        StringStruct('FileDescription', '{_q(DESCRIPTION)}'),
        StringStruct('FileVersion', '{_q(__version__)}'),
        StringStruct('InternalName', '{_q(APP_NAME)}'),
        StringStruct('LegalCopyright', '{_q(COPYRIGHT)}'),
        StringStruct('OriginalFilename', '{_q(APP_NAME)}.exe'),
        StringStruct('ProductName', '{_q(APP_NAME)}'),
        StringStruct('ProductVersion', '{_q(__version__)}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
out = ROOT / "packaging" / "version_info.txt"
out.write_text(text, encoding="utf-8")
print("Sürüm bilgisi yazıldı:", out, f"({__version__})")
