"""Unit tests for i18n, UI literal scan, live language switch, About diagnostics, Home, and Motion."""

from __future__ import annotations

import ast
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import i18n
from core.config_manager import ConfigManager, format_last_played, get_bundled_config_path
from theme import COLORS
from core.scrcpy_manager import ScrcpyManager
from ui.about_page import build_diagnostic_info
from ui.app import PadKeyboardApp
from ui.motion import MotionController, MAX_AVG_FRAME_MS

PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")


class TestI18nHomeAboutMotion(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.user_cfg = Path(self._tmp.name) / "PadKeyboard" / "config.json"
        self.bundled_cfg = get_bundled_config_path()
        i18n.set_language("en")

    def tearDown(self) -> None:
        i18n.set_language("en")
        self._tmp.cleanup()

    def test_i18n_keys_and_placeholders_match_across_en_and_id(self) -> None:
        en_keys = set(i18n.TRANSLATIONS["en"].keys())
        id_keys = set(i18n.TRANSLATIONS["id"].keys())
        self.assertEqual(en_keys, id_keys, "Mismatch between 'en' and 'id' translation keys")

        for k in en_keys:
            en_ph = set(PLACEHOLDER_RE.findall(i18n.TRANSLATIONS["en"][k]))
            id_ph = set(PLACEHOLDER_RE.findall(i18n.TRANSLATIONS["id"][k]))
            self.assertEqual(en_ph, id_ph, f"Placeholder mismatch for key '{k}'")

    def test_ui_files_have_no_untranslated_user_visible_literals(self) -> None:
        """Scan ui/*.py for `text=` / `placeholder_text=` keyword args that use raw strings instead of t()."""
        ui_dir = Path(__file__).resolve().parent.parent / "ui"
        allowed_raw = {"", "—", "PadKeyboard", "USB", "Wi-Fi", "Xbox", "PlayStation", "English", "Bahasa Indonesia"}
        offenders: list[str] = []

        for py_file in ui_dir.glob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    for kw in node.keywords:
                        if kw.arg in ("text", "placeholder_text") and isinstance(kw.value, ast.Constant):
                            val = kw.value.value
                            if isinstance(val, str) and val not in allowed_raw and not val.startswith("http"):
                                offenders.append(f"{py_file.name}:{kw.lineno} {kw.arg}={val!r}")

        self.assertEqual(offenders, [], f"Found raw UI text literals: {offenders}")

    def test_live_language_switch_updates_open_windows_without_restart(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        app = PadKeyboardApp(config_manager=cfg, auto_probe_adb=False, auto_show_help=False)
        try:
            self.assertEqual(app.home_nav_btn.cget("text"), "Home")
            self.assertEqual(app.start_btn.cget("text"), "Start")
            app._open_help_dialog()
            app.update()
            self.assertEqual(app._help_dialog.ok_btn.cget("text"), "Got it")

            app.apply_language_live("id")
            app.update()
            self.assertEqual(app.home_nav_btn.cget("text"), "Beranda")
            self.assertEqual(app.settings_btn.cget("text"), "Pengaturan")
            self.assertEqual(app._help_dialog.ok_btn.cget("text"), "Mengerti")
            self.assertEqual(app.about_page.diag_btn.cget("text"), "Salin info diagnostik")
        finally:
            app._on_close()

    def test_diagnostic_info_has_no_private_data(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        cfg.data["last_wifi_ip"] = "192.0.2.77:5555"
        scrcpy_mgr = ScrcpyManager()
        with mock.patch.object(scrcpy_mgr, "get_versions", return_value=("scrcpy 5.1", "ADB 1.0.41")):
            diag = build_diagnostic_info(cfg, scrcpy_mgr, vigembus_ok=True)

        self.assertIn("PadKeyboard", diag)
        self.assertIn("scrcpy 5.1", diag)
        self.assertIn("ViGEmBus: OK", diag)
        self.assertNotIn("192.0.2.", diag)
        self.assertNotIn("C:\\Users", diag)

    def test_motion_respects_windows_setting_and_auto_disables_slow_anim(self) -> None:
        m = MotionController(app_enabled=True)
        with mock.patch("ui.motion.windows_animations_enabled", return_value=False):
            self.assertFalse(m.is_enabled("dialog_fade_in"))

        with mock.patch("ui.motion.windows_animations_enabled", return_value=True):
            self.assertTrue(m.is_enabled("dialog_fade_in"))
            m.record_frame_time("dialog_fade_in", MAX_AVG_FRAME_MS + 5.0)
            self.assertFalse(m.is_enabled("dialog_fade_in"))
            self.assertEqual(m.measurements["dialog_fade_in"]["auto_disabled"], 1.0)

    def test_last_played_formatting_en_and_id(self) -> None:
        now = 1_700_000_000.0
        i18n.set_language("en")
        self.assertEqual(format_last_played(None, now=now), "Not played yet")
        self.assertEqual(format_last_played(now - 60, now=now), "Last played: today")
        self.assertEqual(format_last_played(now - 86400, now=now), "Last played: yesterday")
        self.assertEqual(format_last_played(now - 3 * 86400, now=now), "Last played: 3 days ago")

        i18n.set_language("id")
        self.assertEqual(format_last_played(None, now=now), "Belum pernah dimainkan")
        self.assertEqual(format_last_played(now - 60, now=now), "Terakhir dimainkan: hari ini")
        self.assertEqual(format_last_played(now - 86400, now=now), "Terakhir dimainkan: kemarin")
        self.assertEqual(format_last_played(now - 3 * 86400, now=now), "Terakhir dimainkan: 3 hari lalu")

    def test_record_last_played_persisted_in_user_settings_and_shown_on_home_cards(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        now = time.time()
        cfg.record_last_played("naruto", ts=now - 2 * 86400)
        self.assertNotIn("last_played", cfg.get_profile("naruto"))
        self.assertIn("naruto", cfg.user_data.get("last_played", {}))

        cfg2 = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertIsNotNone(cfg2.get_last_played("naruto"))
        self.assertIsNone(cfg2.get_last_played("pes2018"))

        app = PadKeyboardApp(config_manager=cfg2, auto_probe_adb=False, auto_show_help=False)
        try:
            app.update()
            cards = app.home_page.games_grid.winfo_children()
            subtitles = [
                w.cget("text")
                for card in cards
                for w in card.winfo_children()
                if hasattr(w, "cget")
            ]
            self.assertIn("Last played: 2 days ago", subtitles)
            self.assertIn("Not played yet", subtitles)
        finally:
            app._on_close()

    def test_sidebar_does_not_highlight_home_on_about_or_settings(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        app = PadKeyboardApp(config_manager=cfg, auto_probe_adb=False, auto_show_help=False)
        try:
            app.update()
            self.assertEqual(app.home_nav_btn.cget("fg_color"), COLORS["surface_alt"])

            app._open_about_page()
            app.update()
            self.assertEqual(app.home_nav_btn.cget("fg_color"), "transparent")
            self.assertEqual(app.about_btn.cget("fg_color"), COLORS["surface_alt"])
            self.assertEqual(app.settings_btn.cget("fg_color"), COLORS["surface"])

            app._open_settings_page()
            app.update()
            self.assertEqual(app.home_nav_btn.cget("fg_color"), "transparent")
            self.assertEqual(app.settings_btn.cget("fg_color"), COLORS["surface_alt"])
            self.assertEqual(app.about_btn.cget("fg_color"), COLORS["surface"])
        finally:
            app._on_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
