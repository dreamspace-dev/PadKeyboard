"""Exercise profile review and prompt without opening system dialogs."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import customtkinter as ctk

from core.config_manager import ConfigManager
from core.profile_transfer import parse_profile
from i18n import set_language
from theme import get_fonts
from ui.profile_dialog import ImportProfileDialog, ai_prompt


class ProfileDialogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = ConfigManager(config_path=Path(self.tmp.name) / "config.json")
        self.root = ctk.CTk()
        self.root.withdraw()
        self.created = []
        set_language("en")
        self.dialog = ImportProfileDialog(self.root, self.cfg, get_fonts(), self.created.append)

    def tearDown(self):
        for timer in self.root.tk.splitlist(self.root.tk.call("after", "info")):
            self.root.tk.call("after", "cancel", timer)
        self.root.destroy()
        self.tmp.cleanup()
        set_language("en")

    def test_paste_review_and_import_with_name_suggestion(self):
        data = {"format": "padkeyboard-profile", "format_version": 1, "name": "Naruto",
                "connection": "gamepad_only", "buttons": {"A": ["k"], "B": ["k"]}}
        self.dialog.editor.insert("1.0", json.dumps(data))
        self.dialog._paste()
        self.assertEqual(self.dialog.name.get(), "Naruto (2)")
        self.dialog._save()
        self.assertEqual(len(self.created), 1)
        self.assertEqual(self.cfg.get_profile(self.created[0])["name"], "Naruto (2)")

    def test_invalid_paste_and_english_prompt(self):
        self.dialog.editor.insert("1.0", "{")
        self.dialog._paste()
        self.assertTrue(self.dialog.message.cget("text"))
        set_language("id")
        prompt = ai_prompt()
        self.assertIn("Ask me which game and which keys I want", prompt)
        self.assertIn("LS and RS", prompt)
        self.assertIn("steps", prompt)
        example = json.loads(prompt[prompt.index("{"):])
        self.assertEqual(parse_profile(json.dumps(example))["name"], "Example Game")
        with patch.object(self.dialog, "clipboard_clear"), patch.object(self.dialog, "clipboard_append") as append:
            self.dialog._copy()
            append.assert_called_once_with(prompt)

    def test_review_shows_macro_count(self):
        data = {"format": "padkeyboard-profile", "format_version": 1, "name": "Example",
                "connection": "gamepad_only",
                "macros": [{"key": "m", "steps": [{"duration": 0.1, "buttons": ["LS"]}]}]}
        self.dialog._review(parse_profile(json.dumps(data)))
        labels = [child.cget("text") for child in self.dialog.body.winfo_children()
                  if isinstance(child, ctk.CTkLabel)]
        self.assertIn("Macros: 1", labels)


if __name__ == "__main__":
    unittest.main(verbosity=2)
