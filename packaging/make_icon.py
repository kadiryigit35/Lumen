"""Render the application logo at native Windows shell icon sizes."""
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication

from app.icons import icon

app = QApplication([])
logo = icon("logo", "#7c5cff")
sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
directory = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
payload = bytearray()
for size in sizes:
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not logo.pixmap(size, size).save(buffer, "PNG"):
        raise RuntimeError(f"Cannot render {size}px logo")
    data = bytes(buffer.data())
    offset = 6 + 16 * len(sizes) + len(payload)
    directory.extend(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
    payload.extend(data)

out = ROOT / "assets" / "lumen.ico"
out.parent.mkdir(exist_ok=True)
out.write_bytes(directory + payload)
