"""Sürüm ve paket denetimi. GitHub'a bağlanmaz veya kurulum dosyası çalıştırmaz."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from PySide6.QtCore import QUrl

from app.update_ui import UpdateDialog, _allowed_redirect
from app.updates import INSTALLER, MAX_ASSET, MAX_METADATA, InstallerDownload, Release, newer_release


PAYLOAD = b"test package"


def metadata(tag="v1.1.10"):
    return {
        "tag_name": tag, "draft": False, "prerelease": False,
        "assets": [{"name": INSTALLER, "state": "uploaded", "size": len(PAYLOAD),
                    "digest": "sha256:" + hashlib.sha256(PAYLOAD).hexdigest(),
                    "browser_download_url": f"https://github.com/kadiryigit35/Lumen/releases/download/{tag}/{INSTALLER}"}],
    }


def latest(data):
    return newer_release(json.dumps(data).encode(), "1.1.2")


class ReleaseTests(unittest.TestCase):
    def test_numeric_version_comparison(self):
        for tag in ("v1.1.2", "1.1.2", "v1.0.99"):
            self.assertIsNone(latest(metadata(tag)))
        for tag in ("v1.1.10", "1.2.0", "v2.0.0"):
            self.assertEqual(latest(metadata(tag)).sha256, hashlib.sha256(PAYLOAD).hexdigest())

    def test_preview_and_draft_ignored(self):
        for flag in ("draft", "prerelease"):
            data = metadata("v2.0.0-beta")
            data[flag] = True
            self.assertIsNone(latest(data))

    def test_malformed_release_is_not_accepted(self):
        for tag in ("v1.2.0/../../x", "v1.2.0?redirect=1", "v2.0.0-beta", None):
            with self.assertRaises(ValueError):
                latest(metadata(tag))
        with self.assertRaises(ValueError):
            newer_release(b" " * (MAX_METADATA + 1))
        with self.assertRaises(ValueError):
            latest({"message": "rate limit"})

    def test_no_direct_install_without_exact_official_asset_and_digest(self):
        for key, wrong in (("size", 0), ("size", MAX_ASSET), ("size", True),
                           ("state", "open"), ("name", "Other.exe"), ("digest", None),
                           ("digest", "sha256:123"), ("browser_download_url", "https://example.org/Lumen-Setup.exe"),
                           ("browser_download_url", Release("v1.0.0").download)):
            with self.subTest(key=key, value=wrong):
                data = metadata()
                data["assets"][0][key] = wrong
                self.assertEqual(latest(data), Release("v1.1.10"))
        self.assertFalse(latest({**metadata(), "assets": []}).sha256)

    def test_only_github_asset_redirects(self):
        self.assertTrue(_allowed_redirect(QUrl("https://release-assets.githubusercontent.com/file?abc=1")))
        for url in ("http://objects.githubusercontent.com/f", "https://objects.githubusercontent.com.attacker.org/f",
                    "https://user@objects.githubusercontent.com/f", "https://objects.githubusercontent.com:8443/f",
                    "file:///example"):
            self.assertFalse(_allowed_redirect(QUrl(url)))

    def test_redirect_approval_uses_qt_signal(self):
        dialog = Mock()
        UpdateDialog._redirect(dialog, QUrl("https://release-assets.githubusercontent.com/file"))
        dialog.reply.redirectAllowed.emit.assert_called_once_with()
        dialog._failed.assert_not_called()
        UpdateDialog._redirect(dialog, QUrl("https://example.org/other"))
        dialog._failed.assert_called_once_with()
        dialog.reply.redirectAllowed.emit.assert_called_once_with()


class InstallerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.download = InstallerDownload(self.folder, latest(metadata()))
        self.addCleanup(self.download.file.close)

    def test_complete_package_requires_explicit_preparation(self):
        self.download.write(PAYLOAD[:4])
        self.download.write(PAYLOAD[4:])
        self.download.finish()
        self.assertFalse((self.folder / INSTALLER).exists())
        path = self.download.prepare()
        self.assertEqual(path.name, INSTALLER)
        self.assertEqual(path.read_bytes(), PAYLOAD)
        if os.name == "nt":
            self.assertIn("ZoneId=3", Path(str(path) + ":Zone.Identifier").read_text(encoding="ascii"))

    def test_incomplete_download(self):
        self.download.write(PAYLOAD[:-1])
        with self.assertRaises(ValueError):
            self.download.finish()

    def test_oversized_download(self):
        with self.assertRaises(ValueError):
            self.download.write(PAYLOAD + b"x")

    def test_wrong_digest(self):
        self.download.write(b"x" * len(PAYLOAD))
        with self.assertRaises(ValueError):
            self.download.finish()

    def test_modified_after_first_verification(self):
        self.download.write(PAYLOAD)
        self.download.finish()
        self.download.path.write_bytes(b"changed data")
        with self.assertRaises(ValueError):
            self.download.prepare()
        self.assertFalse((self.folder / INSTALLER).exists())
