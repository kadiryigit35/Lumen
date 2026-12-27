import re
import tempfile
import unittest
from pathlib import Path

from app import media


class MediaTests(unittest.TestCase):
    def test_installer_matches_player_extensions(self):
        path = Path(__file__).resolve().parents[1] / "packaging" / "lumen.iss"
        source = path.read_text(encoding="utf-8-sig")
        registered = re.findall(r'^#expr Ext = "(\w+)", Assoc', source, re.MULTILINE)
        self.assertCountEqual(["." + ext for ext in registered], media.ALL_EXT)
        self.assertIn("ChangesAssociations=yes", source)
        self.assertIn(r"Software\Classes\.{#Ext}\OpenWithProgids", source)
        self.assertIn(r"Software\Lumen\Capabilities\FileAssociations", source)
        self.assertNotIn("UserChoice", source)

    def test_siblings_by_type_in_natural_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("10.flac", "2.MP3", "3.png", "4.mp4"):
                (root / name).touch()
            paths = media.siblings(str(root / "2.MP3"))
            self.assertEqual([Path(path).name for path in paths], ["2.MP3", "10.flac"])
