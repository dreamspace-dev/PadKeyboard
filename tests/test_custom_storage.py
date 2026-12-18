"""Unit tests for %APPDATA% storage, atomic save, recovery, and custom game CRUD."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config_manager import CONFIG_VERSION, ConfigError, ConfigManager, get_bundled_config_path, has_any_mapping


class TestCustomGamesAndStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.user_cfg = Path(self._tmp.name) / "PadKeyboard" / "config.json"
        self.bundled_cfg = get_bundled_config_path()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_first_run_copies_default_and_atomic_save_no_tmp(self) -> None:
        self.assertFalse(self.user_cfg.exists())
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertTrue(self.user_cfg.exists())
        self.assertIsNone(cfg.recovery_message)
        self.assertFalse(self.user_cfg.with_name("config.json.tmp").exists())
        self.assertIn("naruto", dict(cfg.list_profiles()))

    def test_create_empty_and_copied_custom_games(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)

        empty_id = cfg.create_custom_profile("Tekken 6", source_profile_id=None, connection_mode="gamepad_only")
        empty_p = cfg.get_profile(empty_id)
        self.assertTrue(cfg.is_custom_profile(empty_id))
        self.assertEqual(empty_p["buttons"]["A"], [])
        self.assertEqual(
            empty_p["scrcpy_args"],
            ["--no-video", "--no-audio", "-G", "--keyboard=disabled", "--mouse=disabled"],
        )

        copy_id = cfg.create_custom_profile("PES 2021", source_profile_id="pes2018", connection_mode="standard")
        copy_p = cfg.get_profile(copy_id)
        self.assertEqual(copy_p["buttons"]["RB"], ["shift"])
        self.assertEqual(copy_p["macros"], [])
        self.assertEqual(copy_p["scrcpy_args"], ["--no-video", "--no-audio", "-G"])

    def test_duplicate_rename_delete_and_reset_builtin(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)

        dup_id = cfg.duplicate_profile("naruto")
        self.assertTrue(cfg.is_custom_profile(dup_id))
        self.assertEqual(cfg.get_profile(dup_id)["buttons"]["A"], ["k"])

        cfg.rename_profile(dup_id, "Naruto Turbo")
        self.assertEqual(cfg.get_profile(dup_id)["name"], "Naruto Turbo")

        # Built-in cannot be renamed or deleted
        with self.assertRaises(ConfigError):
            cfg.rename_profile("naruto", "Naruto Baru")
        with self.assertRaises(ConfigError):
            cfg.delete_profile("naruto")

        # Delete custom works
        cfg.set_active_profile_id(dup_id)
        next_active = cfg.delete_profile(dup_id)
        self.assertNotIn(dup_id, dict(cfg.list_profiles()))
        self.assertEqual(next_active, "naruto")

        # Modify built-in and reset to default
        naruto = cfg.get_profile("naruto")
        naruto["buttons"]["A"] = ["z"]
        cfg.update_profile("naruto", naruto)
        self.assertEqual(cfg.get_profile("naruto")["buttons"]["A"], ["z"])

        cfg.reset_builtin_profile("naruto")
        self.assertEqual(cfg.get_profile("naruto")["buttons"]["A"], ["k"])

    def test_name_validation_rejects_empty_duplicate_too_long_invalid_chars(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)

        for bad_name in ("", "   ", "Naruto", "naruto", "A" * 31, "Game/Baru", "Game:1", "---"):
            with self.assertRaises(ConfigError, msg=f"Seharusnya ditolak: {bad_name!r}"):
                cfg.create_custom_profile(bad_name)

    def test_corrupt_config_backed_up_and_restored(self) -> None:
        self.user_cfg.parent.mkdir(parents=True, exist_ok=True)
        self.user_cfg.write_text("{corrupt json !!!", encoding="utf-8")

        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertIsNotNone(cfg.recovery_message)
        bak = self.user_cfg.with_name("config.json.bak")
        self.assertTrue(bak.exists())
        self.assertEqual(bak.read_text(encoding="utf-8"), "{corrupt json !!!")
        self.assertIn("pes2018", dict(cfg.list_profiles()))

    def test_v2_stores_only_overrides_and_custom_profiles(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        raw_disk = json.loads(self.user_cfg.read_text(encoding="utf-8"))
        self.assertEqual(raw_disk["config_version"], CONFIG_VERSION)
        self.assertEqual(raw_disk["builtin_overrides"], {})
        self.assertEqual(raw_disk["custom_profiles"], {})
        self.assertNotIn("profiles", raw_disk)

        # Edit built-in 'naruto' -> only diff stored in builtin_overrides, merged on load
        naruto = cfg.get_profile("naruto")
        naruto["buttons"]["A"] = ["space"]
        cfg.update_profile("naruto", naruto)

        raw_disk = json.loads(self.user_cfg.read_text(encoding="utf-8"))
        self.assertIn("naruto", raw_disk["builtin_overrides"])
        self.assertEqual(raw_disk["builtin_overrides"]["naruto"]["buttons"]["A"], ["space"])
        self.assertNotIn("left_stick", raw_disk["builtin_overrides"]["naruto"])

        reloaded = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertEqual(reloaded.get_profile("naruto")["buttons"]["A"], ["space"])
        self.assertEqual(reloaded.get_profile("naruto")["buttons"]["B"], ["l"])

        # Reset removes override
        reloaded.reset_builtin_profile("naruto")
        raw_after_reset = json.loads(self.user_cfg.read_text(encoding="utf-8"))
        self.assertNotIn("naruto", raw_after_reset["builtin_overrides"])
        self.assertEqual(reloaded.get_profile("naruto")["buttons"]["A"], ["k"])

    def test_migrate_v1_full_copy_to_v4_without_losing_data(self) -> None:
        defaults = json.loads(self.bundled_cfg.read_text(encoding="utf-8"))
        v1 = json.loads(json.dumps(defaults))
        v1["active_profile"] = "pes2018"
        v1["mirror_enabled"] = True
        v1["mirror_quality"] = "tinggi"
        v1["profiles"]["pes2018"]["buttons"]["A"] = ["m"]
        v1["profiles"]["custom_tekken"] = {
            "name": "Tekken",
            "mode": "gamepad",
            "custom": True,
            "scrcpy_args": ["--no-video", "--no-audio", "-G", "--keyboard=disabled", "--mouse=disabled"],
            "buttons": {"A": ["k"]},
            "left_stick": {},
            "right_stick": {},
            "combos": [],
            "macros": [],
        }

        self.user_cfg.parent.mkdir(parents=True, exist_ok=True)
        self.user_cfg.write_text(json.dumps(v1), encoding="utf-8")

        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertIsNone(cfg.recovery_message)
        self.assertEqual(cfg.get_active_profile_id(), "pes2018")
        self.assertTrue(cfg.data["mirror_enabled"])
        self.assertEqual(cfg.data["mirror_quality"], "tinggi")
        self.assertEqual(cfg.get_profile("pes2018")["buttons"]["A"], ["m"])
        self.assertIn("custom_tekken", dict(cfg.list_profiles()))

        raw_v4 = json.loads(self.user_cfg.read_text(encoding="utf-8"))
        self.assertEqual(raw_v4["config_version"], CONFIG_VERSION)
        self.assertEqual(raw_v4["builtin_overrides"]["pes2018"]["buttons"]["A"], ["m"])
        self.assertNotIn("naruto", raw_v4["builtin_overrides"])
        self.assertIn("custom_tekken", raw_v4["custom_profiles"])

    def test_migrate_v3_drops_removed_mario_pes2017_and_keeps_custom(self) -> None:
        v3 = {
            "config_version": 3,
            "active_profile": "mario",
            "mirror_enabled": False,
            "mirror_quality": "sedang",
            "builtin_overrides": {
                "mario": {"buttons": {"A": ["space"]}},
                "pes2017": {"buttons": {"B": ["n"]}},
                "naruto": {"buttons": {"A": ["z"]}},
            },
            "custom_profiles": {
                "custom_mario_copy": {
                    "name": "Mario Custom",
                    "mode": "gamepad",
                    "custom": True,
                    "scrcpy_args": ["--no-video", "--no-audio", "-G", "--keyboard=disabled", "--mouse=disabled"],
                    "buttons": {"A": ["k"]},
                    "left_stick": {},
                    "right_stick": {},
                    "combos": [],
                    "macros": [],
                }
            },
        }
        self.user_cfg.parent.mkdir(parents=True, exist_ok=True)
        self.user_cfg.write_text(json.dumps(v3), encoding="utf-8")

        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        self.assertEqual(cfg.get_active_profile_id(), "naruto")
        self.assertNotIn("mario", dict(cfg.list_profiles()))
        self.assertNotIn("pes2017", dict(cfg.list_profiles()))
        self.assertIn("custom_mario_copy", dict(cfg.list_profiles()))
        self.assertEqual(cfg.get_profile("naruto")["buttons"]["A"], ["z"])

        raw_v4 = json.loads(self.user_cfg.read_text(encoding="utf-8"))
        self.assertNotIn("mario", raw_v4["builtin_overrides"])
        self.assertNotIn("pes2017", raw_v4["builtin_overrides"])
        self.assertIn("custom_mario_copy", raw_v4["custom_profiles"])

    def test_empty_custom_profile_has_no_mapping(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        empty_id = cfg.create_custom_profile("Game Kosong", source_profile_id=None)
        self.assertFalse(has_any_mapping(cfg.get_profile(empty_id)))
        self.assertTrue(has_any_mapping(cfg.get_profile("naruto")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
