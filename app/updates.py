"""Lumen'in herkese açık GitHub sürümü ve Windows kurulum dosyasının doğrulanması."""
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .version import __version__

REPO = "kadiryigit35/Lumen"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"
INSTALLER = "Lumen-Setup.exe"
MAX_METADATA = 1024 * 1024
MAX_ASSET = 2 * 1024 ** 3


@dataclass(frozen=True)
class Release:
    tag: str
    size: int = 0
    sha256: str = ""

    @property
    def version(self):
        return self.tag.lstrip("vV")

    @property
    def page(self):
        return f"{RELEASES}/tag/{self.tag}"

    @property
    def download(self):
        return f"{RELEASES}/download/{self.tag}/{INSTALLER}"


def _numbers(tag):
    if not isinstance(tag, str) or not re.fullmatch(r"[vV]?[0-9]{1,8}\.[0-9]{1,8}\.[0-9]{1,8}", tag):
        raise ValueError("Invalid release tag")
    return tuple(map(int, tag.lstrip("vV").split(".")))


def newer_release(body, current=__version__):
    """Eksik veya doğrulanamayan bir pakette yalnızca sürüm sayfasını sun."""
    if len(body) > MAX_METADATA:
        raise ValueError("Oversized response")
    data = json.loads(body)
    if not isinstance(data, dict) or not isinstance(data.get("assets"), list):
        raise ValueError("Invalid release")
    if data.get("draft") is not False or data.get("prerelease") is not False:
        return None
    tag = data.get("tag_name")
    if _numbers(tag) <= _numbers(current):
        return None
    release = Release(tag)
    for asset in data["assets"]:
        if not isinstance(asset, dict) or asset.get("name") != INSTALLER:
            continue
        size = asset.get("size")
        digest = asset.get("digest")
        if (asset.get("state") == "uploaded" and asset.get("browser_download_url") == release.download
                and type(size) is int and 0 < size < MAX_ASSET and isinstance(digest, str)
                and re.fullmatch(r"sha256:[a-f0-9]{64}", digest)):
            return Release(tag, size, digest[7:])
    return release


class InstallerDownload:
    """Dosyayı doğrulanıncaya ve kullanıcı kurulumu seçinceye kadar .part olarak tut."""
    def __init__(self, folder, release):
        self.release = release
        self.path = Path(folder) / (INSTALLER + ".part")
        self.file = self.path.open("xb")
        self.digest = hashlib.sha256()

    def write(self, chunk):
        if self.file.tell() + len(chunk) > self.release.size:
            raise ValueError("Unexpected download size")
        self.file.write(chunk)
        self.digest.update(chunk)
        return self.file.tell()

    def finish(self):
        self.file.close()
        if self.path.stat().st_size != self.release.size or self.digest.hexdigest() != self.release.sha256:
            raise ValueError("Corrupt download")

    def prepare(self):
        # Onay beklenirken dosya değiştirilmiş olabilir. Kurulumdan hemen önce diski doğrula.
        with self.path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != self.release.sha256:
                raise ValueError("File changed")
        if os.name == "nt":
            # Tarayıcıdan indirilen dosyalardaki gibi Windows'un internet bölgesi işaretini koru.
            with open(str(self.path) + ":Zone.Identifier", "w", encoding="ascii", newline="\r\n") as zone:
                zone.write(f"[ZoneTransfer]\nZoneId=3\nHostUrl={self.release.download}\n")
        return self.path.rename(self.path.with_name(INSTALLER))
