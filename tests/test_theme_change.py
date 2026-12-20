"""Regression tests for theme selection during a segmented-button click."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config_manager import ConfigManager
from ui.app import PadKeyboardApp


class ThemeChangeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfg = ConfigManager(config_path=Path(self.tmp.name) / "config.json")
        self.app = PadKeyboardApp(config_manager=cfg, auto_probe_adb=False, auto_show_help=False)
        self.errors = []
        self.app.report_callback_exception = lambda *error: self.errors.append(error)
        self.app._open_settings_page()
        self.app.update()

    def tearDown(self):
        if not self.app._closing:
            self.app._on_close()
        self.tmp.cleanup()

    def test_segment_click_defers_theme_until_event_returns(self):
        segment = self.app.settings_page.theme_seg
        label = self.app.settings_page._theme_labels()["light"]
        button_label = segment._buttons_dict[label]._text_label
        with patch.object(self.app, "apply_theme_live", wraps=self.app.apply_theme_live) as apply:
            button_label.event_generate("<Enter>")
            button_label.event_generate("<ButtonRelease-1>")
            self.assertTrue(button_label.winfo_exists())
            apply.assert_not_called()
            self.app.update()
            apply.assert_called_once_with("light")
        self.assertEqual(self.app.cfg.data["theme_mode"], "light")
        self.assertTrue(button_label.winfo_exists())
        self.assertEqual(self.errors, [])

    def test_rapid_changes_use_latest_mode(self):
        with patch.object(self.app, "apply_theme_live", wraps=self.app.apply_theme_live) as apply:
            self.app._on_theme_changed("dark")
            self.app._on_theme_changed("light")
            self.app._on_theme_changed("auto")
            self.app.update()
            apply.assert_called_once_with("auto")
        self.assertEqual(self.errors, [])

    def test_pending_theme_is_cancelled_on_close(self):
        with patch.object(self.app, "apply_theme_live") as apply:
            self.app._on_theme_changed("light")
            self.app._on_close()
            apply.assert_not_called()
        self.assertEqual(self.errors, [])

    def test_destroyed_settings_page_is_not_refreshed(self):
        with patch.object(self.app, "apply_theme_live") as apply:
            self.app._on_theme_changed("light")
            self.app.settings_page.destroy()
            self.app.update()
            apply.assert_not_called()
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
