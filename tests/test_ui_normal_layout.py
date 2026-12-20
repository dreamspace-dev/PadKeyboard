"""Check the Normal page layout on a real Tk display."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.config_manager import ConfigManager, get_bundled_config_path
from i18n import t
from theme import SPACE_4
from ui.app import PadKeyboardApp


class TestNormalLayout(unittest.TestCase):
    def test_normal_layout_on_first_open_and_after_switch(self):
        with tempfile.TemporaryDirectory() as directory:
            cfg = ConfigManager(config_path=Path(directory) / "config.json",
                                default_config_path=get_bundled_config_path())
            app = PadKeyboardApp(config_manager=cfg, auto_probe_adb=False, auto_show_help=False)
            try:
                for profile in ("normal_kb_mouse", "naruto", "normal_kb_mouse"):
                    app._select_profile(profile, show_page=True)
                    if profile == "normal_kb_mouse":
                        app.message_lbl.configure(text=t("err.scrcpy_closed"))
                    app.update()
                    if profile != "normal_kb_mouse":
                        continue
                    self.assertFalse(app.profile_actions.winfo_ismapped())
                    gap = app.status_card.winfo_rooty() - (
                        app.profile_desc.winfo_rooty() + app.profile_desc.winfo_height())
                    self.assertLessEqual(gap, SPACE_4 * 2)
                    for widget in (app.status_card, app.mirror_card, app.message_lbl,
                                   app.start_btn, app.settings_btn, app.about_btn, app.help_btn):
                        self.assertTrue(widget.winfo_ismapped())
                        self.assertGreaterEqual(widget.winfo_height(), widget.winfo_reqheight())
                        self.assertLessEqual(widget.winfo_rooty() + widget.winfo_height(),
                                             app.winfo_rooty() + app.winfo_height())
                    self.assertLessEqual(app.message_lbl.winfo_rooty() + app.message_lbl.winfo_height(),
                                         app.start_btn.winfo_rooty())
            finally:
                app._on_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
