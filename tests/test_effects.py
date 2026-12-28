"""Kırağı, kış katmanının ömrü ve bellek sınırları için ekran dışı testler."""
import os
import time
import unittest
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication, QWidget

from app.effects import Effects
from app.frost import FrostPatch


class WinterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QApplication.instance() or QApplication([])

    def test_texture_is_bounded_and_stable(self):
        patch_ice = FrostPatch(101, 3.0)
        for _ in range(40):
            partial = patch_ice.image(0.31)
        self.assertIsNone(patch_ice.shoots)
        self.assertIs(patch_ice.image(0.31), partial)
        self.assertLessEqual(partial.width() * partial.height() * 4, 700_000)
        full = patch_ice.image(1)
        self.assertIs(full, patch_ice.source)
        self.assertNotEqual(full.toImage(), partial.toImage())
        self.assertGreater(full.toImage().pixelColor(4, 4).alpha(), 0)

    @patch("app.effects.in_snow_season", return_value=True)
    def test_pause_resume_and_disable(self, season):
        win = QWidget()
        win.resize(740, 440)
        win.backend = Mock()
        win.state = "idle"
        win.video = QWidget(win)
        win.video.resize(740, 440)
        win.titlebar = QWidget(win)
        win.titlebar.setFixedHeight(40)
        win.controls = QWidget(win)
        win.controls.setGeometry(0, 360, 740, 80)
        win.show()
        self.addCleanup(win.close)
        cfg = {"fx_snow": True, "fx_reduce_motion": False, "fx_anim_speed": 100}
        fx = Effects(win, cfg)
        self.addCleanup(fx.shutdown)
        fx._next_visit = time.monotonic() + 600
        fx._snow_wait = 6
        fx._snow_last = time.monotonic() - 0.2
        fx._tick_snow()
        snow = fx._snow
        self.assertEqual(snow.height(), 320)
        snow.grab()
        self.assertFalse(snow._ice)
        snow.frost = 80
        snow.grab()
        self.assertEqual(len(snow._ice), 1)
        win.state = "playing"
        snow.level = 0.01
        fx._snow_last = time.monotonic() - 0.1
        fx._tick_snow()
        fx._tick_snow()
        self.assertIsNone(fx._snow)
        self.assertGreater(fx._snow_timer.interval(), 60_000)
        win.state = "paused"
        fx._wake_snow(win.state)
        self.assertLessEqual(fx._snow_timer.interval(), 200)
        fx._snow_wait = 6
        fx._snow_last = time.monotonic() - 0.2
        fx._tick_snow()
        self.assertIsNotNone(fx._snow)
        self.assertAlmostEqual(fx._snow.frost, 48, delta=1)
        cfg["fx_reduce_motion"] = True
        fx.apply()
        self.assertIsNone(fx._snow)
        self.assertFalse(fx._snow_timer.isActive())
