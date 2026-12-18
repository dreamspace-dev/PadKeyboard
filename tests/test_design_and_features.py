"""Unit tests for DESIGN.md alignment, multi-key combos, labels, overlay, theme, and help flag."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import i18n
import theme
from core.config_manager import (
    CONFIG_VERSION,
    ConfigManager,
    format_key_display,
    get_bundled_config_path,
)
from core.gamepad_engine import GamepadEngine, XUSB_MAP
from core.key_capture import KeyCaptureCancelled, KeyCaptureRejected, MultiKeyCaptureState
from tests.test_core import FakePad
from ui.labels import format_button_name
from ui.overlay import build_overlay_sections


class TestDesignAndNewFeatures(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.user_cfg = Path(self._tmp.name) / "PadKeyboard" / "config.json"
        self.bundled_cfg = get_bundled_config_path()

    def tearDown(self) -> None:
        theme.apply_theme("dark")
        self._tmp.cleanup()

    def test_design_md_frontmatter_aligns_with_theme_py(self) -> None:
        design_path = Path(__file__).resolve().parent.parent / "DESIGN.md"
        text = design_path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---"))
        parts = text.split("---", 2)
        fm = yaml.safe_load(parts[1])
        colors = fm["colors"]

        dark = theme.PALETTES["dark"]
        for role in ("background", "panel", "surface", "border", "text", "text-muted", "accent", "accent-hover", "accent-text", "on-accent", "danger"):
            py_key = role.replace("-", "_")
            self.assertEqual(colors[role].upper(), dark[py_key].upper(), f"Mismatch dark.{role}")

        light = theme.PALETTES["light"]
        for role in ("background", "panel", "surface", "border", "text", "text-muted", "accent", "accent-hover", "accent-text", "on-accent", "danger"):
            py_key = role.replace("-", "_")
            self.assertEqual(colors[f"light-{role}"].upper(), light[py_key].upper(), f"Mismatch light.{role}")

    def test_accent_text_contrast_and_no_samsung_s23_in_app_text(self) -> None:
        def srgb_lin(c: int) -> float:
            x = c / 255.0
            return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

        def ratio(fg: str, bg: str) -> float:
            l1 = 0.2126 * srgb_lin(int(fg[1:3], 16)) + 0.7152 * srgb_lin(int(fg[3:5], 16)) + 0.0722 * srgb_lin(int(fg[5:7], 16))
            l2 = 0.2126 * srgb_lin(int(bg[1:3], 16)) + 0.7152 * srgb_lin(int(bg[3:5], 16)) + 0.0722 * srgb_lin(int(bg[5:7], 16))
            return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)

        for mode in ("dark", "light"):
            p = theme.PALETTES[mode]
            for bg_role in ("background", "panel", "surface"):
                self.assertGreaterEqual(ratio(p["accent_text"], p[bg_role]), 4.5, f"{mode} accent_text on {bg_role}")

        root = Path(__file__).resolve().parent.parent
        for py_file in list((root / "ui").glob("*.py")) + list((root / "core").glob("*.py")) + [root / "DESIGN.md"]:
            content = py_file.read_text(encoding="utf-8")
            self.assertNotIn("samsung", content.lower(), f"Found 'Samsung' in {py_file.name}")
            self.assertNotIn("s23", content.lower(), f"Found 'S23' in {py_file.name}")

    def test_multikey_capture_format_cancel_and_reject_f11_f12(self) -> None:
        # Up to 3 keys held and released
        st = MultiKeyCaptureState()
        self.assertEqual(st.feed("down", "k"), (False, None))
        self.assertEqual(st.feed("down", "shift"), (False, None))
        self.assertEqual(st.feed("up", "k"), (False, None))
        done, expr = st.feed("up", "shift")
        self.assertTrue(done)
        self.assertEqual(expr, "shift+k")
        self.assertEqual(format_key_display(expr), "Shift + K")

        # Cancel with Esc
        st2 = MultiKeyCaptureState()
        st2.feed("down", "shift")
        with self.assertRaises(KeyCaptureCancelled):
            st2.feed("down", "esc")

        # Reject F11 and F12
        for forbidden in ("f11", "f12"):
            st3 = MultiKeyCaptureState()
            with self.assertRaises(KeyCaptureRejected):
                st3.feed("down", forbidden)

    def test_engine_multikey_combo_wins_over_single_keys(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        custom_id = cfg.create_custom_profile("Combo Win", source_profile_id="pes2018")
        p = cfg.get_profile(custom_id)
        # Single: 'k' -> A, 'shift' -> RB. Combo: 'shift+k' -> X
        p["buttons"]["X"] = ["shift+k"]
        cfg.update_profile(custom_id, p)

        held: set[str] = set()
        pad = FakePad()
        engine = GamepadEngine(is_pressed_fn=lambda k: k in held, gamepad_factory=lambda: pad)
        engine._ensure_pad()
        engine.set_profile(cfg.get_profile(custom_id))

        # Press only 'k' -> A active
        held.add("k")
        engine.step()
        self.assertIn(XUSB_MAP["A"], pad.pressed)
        self.assertNotIn(XUSB_MAP["X"], pad.pressed)

        # Press 'shift' + 'k' -> X active, A and RB suppressed!
        held.add("shift")
        engine.step()
        self.assertIn(XUSB_MAP["X"], pad.pressed)
        self.assertNotIn(XUSB_MAP["A"], pad.pressed)
        self.assertNotIn(XUSB_MAP["RB"], pad.pressed)

    def test_conflict_detector_duplicate_combo_vs_single_overlap_info(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        cid = cfg.create_custom_profile("Konflik Test", source_profile_id="naruto")
        p = cfg.get_profile(cid)
        p["buttons"]["X"] = ["shift+k"]
        cfg.update_profile(cid, p)

        # shift+k overlaps with single 'k' -> info only, NOT conflict error
        self.assertEqual(cfg.find_conflicts(cid), {})
        overlaps = cfg.find_combo_overlaps(cid)
        self.assertEqual(len(overlaps), 1)
        self.assertIn("Shift + K", overlaps[0])

        # Exact same combo twice -> conflict error
        p["buttons"]["Y"] = ["k+shift"]
        cfg.update_profile(cid, p)
        conflicts = cfg.find_conflicts(cid)
        self.assertIn("shift+k", conflicts)

    def test_button_label_styles_and_internal_names_unchanged(self) -> None:
        i18n.set_language("id")
        expected = {
            "A": ("A", "Silang"),
            "B": ("B", "Bulat"),
            "X": ("X", "Kotak"),
            "Y": ("Y", "Segitiga"),
            "LB": ("LB", "L1"),
            "RB": ("RB", "R1"),
            "LT": ("LT", "L2"),
            "RT": ("RT", "R2"),
            "START": ("Start", "Options"),
            "BACK": ("Back", "Share"),
            "DPAD_UP": ("D-Pad Atas", "D-Pad Atas"),
            "DPAD_DOWN": ("D-Pad Bawah", "D-Pad Bawah"),
            "DPAD_LEFT": ("D-Pad Kiri", "D-Pad Kiri"),
            "DPAD_RIGHT": ("D-Pad Kanan", "D-Pad Kanan"),
        }
        for btn, (xbox_lbl, ps_lbl) in expected.items():
            self.assertEqual(format_button_name(btn, "xbox"), xbox_lbl)
            self.assertEqual(format_button_name(btn, "ps"), ps_lbl)
        i18n.set_language("en")

        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        before_keys = set(cfg.get_profile("pes2018")["buttons"].keys())
        cfg.data["label_style"] = "ps"
        cfg.save()
        reloaded = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertEqual(set(reloaded.get_profile("pes2018")["buttons"].keys()), before_keys)

    def test_labels_storage_and_v2_to_v3_migration(self) -> None:
        # Simulate v2 config on disk
        v2_data = {
            "config_version": 2,
            "active_profile": "pes2018",
            "mirror_enabled": True,
            "mirror_quality": "hemat",
            "connection_type": "wifi",
            "last_wifi_ip": "192.0.2.50:5555",
            "builtin_overrides": {"naruto": {"buttons": {"A": ["space"]}}},
            "custom_profiles": {},
        }
        self.user_cfg.parent.mkdir(parents=True, exist_ok=True)
        self.user_cfg.write_text(json.dumps(v2_data), encoding="utf-8")

        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertEqual(cfg.data["config_version"], CONFIG_VERSION)
        self.assertEqual(cfg.get_profile("naruto")["buttons"]["A"], ["space"])
        self.assertEqual(i18n.resolve_label(cfg.get_profile("pes2018")["labels"]["A"]), "Short pass / press")

        # Edit label and verify persisted
        p = cfg.get_profile("naruto")
        p["labels"]["A"] = "Serang"
        cfg.update_profile("naruto", p)
        reloaded = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertEqual(reloaded.get_profile("naruto")["labels"]["A"], "Serang")

    def test_overlay_sections_builder(self) -> None:
        i18n.set_language("id")
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        pes18 = cfg.get_profile("pes2018")
        sections = build_overlay_sections(pes18, label_style="ps")
        sec_names = [s[0] for s in sections]
        self.assertEqual(sec_names, ["Gerak dan Kamera", "Tombol aksi", "Bahu dan Trigger", "Kombinasi", "Makro"])

        # Naruto has empty labels -> fallback "K -> A" / "K -> Silang", unmapped omitted
        naruto = cfg.get_profile("naruto")
        naruto_sec = dict(build_overlay_sections(naruto, label_style="ps"))
        self.assertIn(("K", "K -> Silang"), naruto_sec["Tombol aksi"])

        # UHID mode
        uhid = cfg.get_profile("normal_kb_mouse")
        self.assertEqual(build_overlay_sections(uhid)[0][0], "Mode Normal")
        i18n.set_language("en")

    def test_help_seen_and_windows_theme_detection(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertFalse(cfg.data["help_seen"])
        cfg.data["help_seen"] = True
        cfg.save()
        reloaded = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertTrue(reloaded.data["help_seen"])

        # Mock Windows registry AppsUseLightTheme
        with mock.patch("theme.winreg.OpenKey") as m_open, mock.patch("theme.winreg.QueryValueEx") as m_query:
            m_open.return_value.__enter__.return_value = object()
            m_query.return_value = (1, 4)
            self.assertEqual(theme.resolve_theme_mode("auto"), "light")
            m_query.return_value = (0, 4)
            self.assertEqual(theme.resolve_theme_mode("auto"), "dark")

        self.assertEqual(theme.resolve_theme_mode("light"), "light")
        self.assertEqual(theme.resolve_theme_mode("dark"), "dark")


if __name__ == "__main__":
    unittest.main(verbosity=2)
