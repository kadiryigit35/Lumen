"""Copy FFmpeg, FFprobe and their side-by-side DLL dependencies into the Windows bundle."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess

import pefile


ROOT = Path(__file__).resolve().parents[1]


def stage(source, destination, copied):
    key = source.name.lower()
    if key in copied:
        if copied[key] != source:
            raise ValueError(f"Çakışan FFmpeg bağımlılığı: {source.name}. Aynı paketten ffmpeg ve ffprobe kullanın.")
        return
    copied[key] = source
    shutil.copy2(source, destination / source.name)
    with pefile.PE(str(source), fast_load=True) as binary:
        binary.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
        ])
        for table in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
            for entry in getattr(binary, table, ()):
                dependency = source.parent / entry.dll.decode("ascii")
                if dependency.is_file():
                    stage(dependency.resolve(), destination, copied)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    sources = []
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        local = ROOT / "tools" / name
        found = str(local) if local.is_file() else shutil.which(name)
        if not found:
            parser.error(f"{name} bulunamadı. İki aracı da tools klasörüne koyun veya PATH'e ekleyin.")
        sources.append(Path(found).resolve())
    destination = args.bundle / "tools"
    destination.mkdir(parents=True, exist_ok=True)
    copied = {}
    try:
        for source in sources:
            stage(source, destination, copied)
        env = os.environ.copy()
        system = Path(env.get("SystemRoot", r"C:\Windows"))
        env["PATH"] = os.pathsep.join(map(str, (system / "System32", system)))
        for source in sources:
            tool = destination / source.name
            result = subprocess.run([str(tool.resolve()), "-version"], env=env, cwd=destination,
                                    capture_output=True, timeout=15)
            if result.returncode or not result.stdout.startswith(f"{source.stem} version".encode("ascii")):
                raise ValueError(f"{source.name} paket içinden çalışmadı. FFmpeg/FFprobe paketini kontrol edin.")
    except (OSError, ValueError, pefile.PEFormatError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
