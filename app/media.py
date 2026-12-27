"""Medya türleri: uzantılar, dosya filtresi ve klasördeki aynı türden dosyalar. Arayüzden bağımsız."""
import os
import re

VIDEO, AUDIO, IMAGE = "video", "audio", "image"

_EXT = {
    VIDEO: (".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".ts", ".flv", ".wmv",
            ".mpg", ".mpeg", ".3gp", ".ogv"),
    AUDIO: (".mp3", ".flac", ".ogg", ".opus", ".wav", ".m4a", ".aac", ".wma"),
    IMAGE: (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"),
}
_KIND = {ext: kind for kind, exts in _EXT.items() for ext in exts}
ALL_EXT = frozenset(_KIND)

MEDIA_FILTER = ("Medya dosyaları (" + " ".join("*" + e for exts in _EXT.values() for e in exts)
                + ");;Tüm dosyalar (*)")


def kind_of(path: str):
    """Uzantıya göre tür; tanınmıyorsa None."""
    return _KIND.get(os.path.splitext(path)[1].lower())


def natural_key(s: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s.lower())]


def siblings(path: str) -> list:
    """Dosyanın klasöründeki aynı türden dosyalar, doğal sırada. Tanınmayan uzantı video sayılır."""
    folder, name = os.path.split(os.path.abspath(path))
    kind = kind_of(name) or VIDEO
    try:
        names = [n for n in os.listdir(folder) if kind_of(n) == kind]
    except OSError:
        names = []
    names.sort(key=natural_key)
    if os.path.normcase(name) not in {os.path.normcase(n) for n in names}:
        names.append(name)
    return [os.path.join(folder, n) for n in names]
