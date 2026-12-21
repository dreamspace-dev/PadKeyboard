"""Portable profile validation and storage tests using temporary configuration."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config_manager import ConfigManager
from core.profile_transfer import (
    MAX_BYTES, ProfileError, export_profile, import_profile, parse_profile,
    read_profile_file, suggested_name,
)
from i18n import TRANSLATIONS, set_language


class ProfileTransferTests(unittest.TestCase):
    def setUp(self):
        set_language("en")
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg = ConfigManager(config_path=self.root / "config.json")
        self.data = {"format": "padkeyboard-profile", "format_version": 1,
                     "name": "Example Game", "connection": "standard",
                     "buttons": {"A": ["k", "shift+j"]}, "left_stick": {"up": ["w"]},
                     "right_stick": {}, "combos": [{"key": "u", "buttons": ["LB", "Y"], "label": "Action"}],
                     "labels": {"A": "Jump"}, "description": "Sample"}

    def tearDown(self):
        self.tmp.cleanup()
        set_language("en")

    def parse(self, **changes):
        return parse_profile(json.dumps(dict(self.data, **changes)))

    def test_valid_file_and_round_trip(self):
        path = self.root / "profile.json"
        path.write_text(json.dumps(self.data), encoding="utf-8")
        profile = read_profile_file(path)
        pid = import_profile(self.cfg, profile, profile["name"])
        exported = export_profile(self.cfg.get_profile(pid))
        self.assertNotIn("scrcpy_args", exported)
        self.assertEqual(parse_profile(exported), profile)
        self.assertEqual(ConfigManager(config_path=self.root / "config.json").get_profile(pid), profile)

    def test_name_collision_and_conflicts(self):
        profile = self.parse(buttons={"A": ["k"], "B": ["k"]})
        import_profile(self.cfg, profile, profile["name"])
        name = suggested_name(profile["name"], self.cfg._existing_names())
        self.assertEqual(name, "Example Game (2)")
        self.assertIn("k", self.cfg.find_conflicts(profile))
        pid = import_profile(self.cfg, profile, name)
        self.assertIn("k", self.cfg.find_conflicts(pid))
        self.assertLessEqual(len(suggested_name("a" * 30, {"a" * 30})), 30)

    def test_size_and_invalid_json(self):
        path = self.root / "large.json"
        path.write_bytes(b" " * (MAX_BYTES + 1))
        with self.assertRaisesRegex(ProfileError, "64 KB"):
            read_profile_file(path)
        for text in ("{", "null", "[]", " " * (MAX_BYTES + 1)):
            with self.subTest(text=text[:10]), self.assertRaises(ProfileError):
                parse_profile(text)

    def test_unknown_and_raw_fields(self):
        for changes in ({"extra": 1}, {"scrcpy_args": ["--anything"]}, {"macros": {}},
                        {"connection": "--anything"}, {"buttons": {"NO_BUTTON": ["k"]}},
                        {"left_stick": {"sideways": []}}, {"labels": {"other": "x"}}):
            with self.subTest(changes=changes), self.assertRaises(ProfileError):
                self.parse(**changes)

    def test_stick_clicks_and_macros_round_trip(self):
        macros = [{"key": "shift+m", "label": "Sequence", "steps": [
            {"duration": 0.01, "buttons": ["LS", "RS"]},
            {"duration": 0.2, "buttons": []},
            {"duration": 5.0, "buttons": ["A", "RS"]},
        ]}]
        profile = self.parse(buttons={"LS": ["c"], "RS": ["v"]},
                             combos=[{"key": "u", "buttons": ["LS", "RS"]}],
                             labels={"LS": "Left click", "RS": "Right click"}, macros=macros)
        self.assertEqual(profile["buttons"]["LS"], ["c"])
        self.assertEqual(profile["combos"][0]["buttons"], ["LS", "RS"])
        self.assertEqual(profile["labels"]["RS"], "Right click")
        self.assertEqual(profile["macros"], macros)
        pid = import_profile(self.cfg, profile, profile["name"])
        self.assertEqual(parse_profile(export_profile(self.cfg.get_profile(pid))), profile)

    def test_invalid_macros_report_location(self):
        good_step = {"duration": 0.1, "buttons": ["LS"]}
        for duration in (0, 0.009, 5.01, -1, True, "0.1", None, float("nan"), float("inf")):
            with self.subTest(duration=duration), self.assertRaisesRegex(ProfileError, r"macros\[0\].steps\[0\].duration"):
                self.parse(macros=[{"key": "m", "steps": [dict(good_step, duration=duration)]}])
        for key in ("f11", "f12", "shift+f12", "notakey"):
            with self.subTest(key=key), self.assertRaisesRegex(ProfileError, r"macros\[0\].key"):
                self.parse(macros=[{"key": key, "steps": [good_step]}])
        for buttons in (["UNKNOWN"], ["LS", "LS"], [1], "LS"):
            with self.subTest(buttons=buttons), self.assertRaisesRegex(ProfileError, r"macros\[0\].steps\[0\].buttons"):
                self.parse(macros=[{"key": "m", "steps": [dict(good_step, buttons=buttons)]}])
        for macros in ([{"key": "m", "steps": []}],
                       [{"key": "m", "steps": [good_step] * 33}],
                       [{"key": "m", "steps": [good_step]}] * 17,
                       [{"key": "m", "steps": [dict(good_step, args=["raw"])]}]):
            with self.subTest(macros=macros), self.assertRaises(ProfileError):
                self.parse(macros=macros)

    def test_legacy_v1_without_macros(self):
        profile = self.parse()
        self.assertEqual(profile["macros"], [])
        self.assertEqual(profile["buttons"]["LS"], [])
        self.assertEqual(parse_profile(export_profile(profile)), profile)

    def test_builtin_macros_export(self):
        builtin = self.cfg.get_profile("pes2018")
        exported = parse_profile(export_profile(builtin))
        self.assertEqual(len(exported["macros"]), len(builtin["macros"]))
        self.assertEqual(exported["macros"][0]["steps"], builtin["macros"][0]["steps"])

    def test_invalid_and_reserved_keys(self):
        for key in ("ctlr", "f11", "f12", "shift+f12", "a+b+c+d", "shift++k", ""):
            with self.subTest(key=key), self.assertRaisesRegex(ProfileError, r"buttons\.A\[0\]"):
                self.parse(buttons={"A": [key]})

    def test_limits_and_wrong_types(self):
        for changes in ({"name": "x" * 31}, {"description": "x" * 201},
                        {"labels": {"A": "x" * 25}}, {"buttons": {"A": ["k"] * 33}},
                        {"buttons": {"A": {"key": "k"}}}, {"format_version": True},
                        {"combos": [{"key": "k", "buttons": ["A", []]}]},
                        {"combos": [{"key": "k", "buttons": ["A", "B"], "args": []}]}):
            with self.subTest(changes=changes), self.assertRaises(ProfileError):
                self.parse(**changes)
        with self.assertRaises(ProfileError):
            parse_profile("[" * 2000 + "]" * 2000)
        with self.assertRaises(ProfileError):
            self.parse(buttons={"A": ["k"] * 600})
        for changes in ({"description": "\ud800"}, {"name": "Game\ud800"},
                        {"buttons": {"A": ["\ud800"]}}):
            with self.subTest(changes=changes), self.assertRaises(ProfileError):
                self.parse(**changes)

    def test_translations_and_localized_errors(self):
        en, id_ = TRANSLATIONS["en"], TRANSLATIONS["id"]
        self.assertEqual({k for k in en if k.startswith("profile.")},
                         {k for k in id_ if k.startswith("profile.")})
        for language, expected in (("en", "unknown key"), ("id", "tombol tidak dikenal")):
            set_language(language)
            with self.assertRaisesRegex(ProfileError, expected):
                self.parse(buttons={"A": ["ctlr"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
