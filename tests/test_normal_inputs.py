"""Normal mode input, mirroring and settings tests."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.config_manager import CONFIG_VERSION, ConfigManager, get_bundled_config_path
from core.scrcpy_manager import build_scrcpy_args, normal_inputs_valid
from i18n import TRANSLATIONS
from ui.app import PadKeyboardApp
from ui.overlay import build_overlay_sections


class TestNormalInputs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "config.json"
        self.cfg = ConfigManager(config_path=self.path, default_config_path=get_bundled_config_path())
        self.profile = self.cfg.get_profile("normal_kb_mouse")

    def test_input_arguments_and_mirror(self):
        presets = self.cfg.data["mirror_presets"]
        for keyboard, mouse in ((True, False), (False, True), (True, True)):
            inputs = {"keyboard": keyboard, "mouse": mouse}
            for serial in ("usb-serial", "192.0.2.1:5555"):
                for quality in presets:
                    for mirror in (False, True):
                        with self.subTest(inputs=inputs, serial=serial, quality=quality, mirror=mirror):
                            args = build_scrcpy_args(self.profile, mirror, quality, presets, serial, inputs)
                            self.assertEqual(args[:2], ["-s", serial])
                            self.assertIn("--keyboard=" + ("uhid" if keyboard else "disabled"), args)
                            self.assertIn("--mouse=" + ("uhid" if mouse else "disabled"), args)
                            self.assertEqual("--no-video" in args, not mirror)
                            for arg in presets[quality]:
                                self.assertEqual(arg in args, mirror)

    def test_persist_and_migrate(self):
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        raw["config_version"] = 4
        raw.pop("normal_inputs", None)
        self.path.write_text(json.dumps(raw), encoding="utf-8")
        cfg = ConfigManager(config_path=self.path, default_config_path=get_bundled_config_path())
        self.assertEqual(cfg.data["normal_inputs"], {"keyboard": True, "mouse": True})
        self.assertEqual(json.loads(self.path.read_text())["config_version"], CONFIG_VERSION)
        cfg.data["normal_inputs"] = {"keyboard": False, "mouse": True}
        cfg.save()
        reloaded = ConfigManager(config_path=self.path, default_config_path=get_bundled_config_path())
        self.assertEqual(reloaded.data["normal_inputs"], cfg.data["normal_inputs"])

    def test_start_rejects_empty_inputs(self):
        inputs = {"keyboard": False, "mouse": False}
        self.assertFalse(normal_inputs_valid(inputs))
        self.cfg.data["normal_inputs"] = inputs
        app = SimpleNamespace(message_lbl=Mock(), _connecting=False, _controller_active=False,
                              cfg=self.cfg, selected_profile_id="normal_kb_mouse", _show_error=Mock())
        PadKeyboardApp._toggle_controller(app)
        app._show_error.assert_called_once()
        app.start_btn = Mock()
        app.ctrl_dot = Mock()
        app.ctrl_status_lbl = Mock()
        app.normal_checks = {}
        app.normal_hint = Mock()
        PadKeyboardApp._refresh_status_ui(app)
        self.assertEqual(app.start_btn.configure.call_args_list[0].kwargs["state"], "disabled")

    def test_translation_keys_and_overlay(self):
        for key in ("normal.keyboard", "normal.mouse", "normal.both", "normal.none", "normal.focus"):
            self.assertTrue(all(key in TRANSLATIONS[lang] for lang in ("en", "id")))
        profile = dict(self.profile, normal_inputs={"keyboard": False, "mouse": True})
        self.assertTrue(build_overlay_sections(profile))

    def test_normal_page_controls(self):
        app = PadKeyboardApp(config_manager=self.cfg, auto_probe_adb=False, auto_show_help=False)
        try:
            app._select_profile("normal_kb_mouse", show_page=True)
            app.normal_vars["keyboard"].set(False)
            app.normal_vars["mouse"].set(False)
            app._on_normal_inputs_changed()
            self.assertEqual(app.start_btn.cget("state"), "disabled")
            app.normal_vars["mouse"].set(True)
            app._on_normal_inputs_changed()
            self.assertEqual(app.start_btn.cget("state"), "normal")
            app.mirror_var.set(True)
            app._on_mirror_changed()
            self.assertEqual(app.quality_menu.cget("state"), "normal")
            args = app._current_scrcpy_args(self.profile, serial="usb-serial")
            self.assertNotIn("--no-video", args)
            self.assertIn("--keyboard=disabled", args)
        finally:
            app._on_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
