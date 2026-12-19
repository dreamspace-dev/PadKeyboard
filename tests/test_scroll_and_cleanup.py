"""Tests for global batched mousewheel scrolling on child widgets and registry cleanup."""

from __future__ import annotations

import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path

import customtkinter as ctk

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config_manager import ConfigManager, get_bundled_config_path
from ui.app import PadKeyboardApp
import ui.widgets as ui_widgets
from ui.widgets import configure_batched_scroll


def _pump(app: tk.Misc, secs: float = 0.05) -> None:
    end = time.perf_counter() + secs
    while time.perf_counter() < end:
        app.update()
        time.sleep(0.01)


class TestScrollAndCleanup(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.user_cfg = Path(self._tmp.name) / "PadKeyboard" / "config.json"
        self.bundled_cfg = get_bundled_config_path()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _send_wheel(self, app: PadKeyboardApp, widget: tk.Misc, delta: int) -> None:
        widget.update_idletasks()
        xr = widget.winfo_rootx() + max(1, widget.winfo_width() // 2)
        yr = widget.winfo_rooty() + max(1, widget.winfo_height() // 2)
        widget.event_generate("<MouseWheel>", delta=delta, rootx=xr, rooty=yr)
        _pump(app, 0.04)

    def test_mousewheel_on_mapping_child_widgets_scrolls_container(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        custom_id = cfg.create_custom_profile("ScrollTest", source_profile_id="pes2018")
        app = PadKeyboardApp(config_manager=cfg, auto_probe_adb=False, auto_show_help=False)
        try:
            app.geometry("920x660+60+40")
            app._select_profile(custom_id, show_page=True)
            app._open_mapping_page()
            _pump(app, 0.05)

            scroll = app.mapping_page.scroll
            canvas = scroll._parent_canvas

            # Collect representative child widgets inside MappingPage rows
            rows = [w for w in scroll.winfo_children() if isinstance(w, tk.Frame) and w.winfo_height() >= 30]
            self.assertGreater(len(rows), 5)

            first_row = rows[0]
            tk_lbl = next(w for w in first_row.winfo_children() if isinstance(w, tk.Label))
            fn_entry = next(w for w in first_row.winfo_children() if isinstance(w, ctk.CTkEntry))
            key_btn = next(w for w in first_row.winfo_children() if isinstance(w, ctk.CTkButton))

            # Find a combo row with a Delete button
            del_btn = None
            for r in rows:
                btns = [w for w in r.winfo_children() if isinstance(w, ctk.CTkButton)]
                if len(btns) >= 2:
                    del_btn = btns[0]
                    break
            self.assertIsNotNone(del_btn)

            for target_name, target in (
                ("tk.Frame(row)", first_row),
                ("tk.Label", tk_lbl),
                ("CTkEntry(Function)", fn_entry),
                ("CTkButton(keycap)", key_btn),
                ("CTkButton(delete)", del_btn),
            ):
                canvas.yview_moveto(0.0)
                _pump(app, 0.02)
                y0 = canvas.yview()[0]
                self._send_wheel(app, target, delta=-120)
                y1 = canvas.yview()[0]
                self.assertGreater(y1, y0, f"Scroll did not move when wheel fired on {target_name}")

            # Verify reverse (scroll up) works too
            y_before_up = canvas.yview()[0]
            self._send_wheel(app, tk_lbl, delta=120)
            y_after_up = canvas.yview()[0]
            self.assertLess(y_after_up, y_before_up, "Scroll up did not move when wheel fired on child widget")
        finally:
            app._on_close()

    def test_precision_touchpad_deltas_home_about_and_theme_language_switch(self) -> None:
        cfg = ConfigManager(config_path=self.user_cfg, default_config_path=self.bundled_cfg)
        app = PadKeyboardApp(config_manager=cfg, auto_probe_adb=False, auto_show_help=False)
        try:
            app.geometry("920x500+60+40")
            _pump(app, 0.05)

            # Switch theme & language live, then test AboutPage scroll on child widget
            app.apply_theme_live("light")
            app.apply_language_live("id")
            app._open_about_page()
            _pump(app, 0.05)

            about_scroll = app.about_page.scroll
            about_canvas = about_scroll._parent_canvas
            if about_canvas.yview() != (0.0, 1.0):
                y0 = about_canvas.yview()[0]
                # Small fractional touchpad deltas (-3 * 4 = -12 -> 2 units)
                for _ in range(4):
                    self._send_wheel(app, app.about_page.comp_card, delta=-3)
                self.assertGreater(about_canvas.yview()[0], y0)

            # Switch to MappingPage after theme/language change and verify scroll still works
            app._select_profile("pes2018", show_page=True)
            app._open_mapping_page()
            _pump(app, 0.05)
            m_canvas = app.mapping_page.scroll._parent_canvas
            m_canvas.yview_moveto(0.0)
            _pump(app, 0.02)
            rows = [w for w in app.mapping_page.scroll.winfo_children() if isinstance(w, tk.Frame)]
            lbl = next(w for w in rows[1].winfo_children() if isinstance(w, tk.Label))
            self._send_wheel(app, lbl, delta=-120)
            self.assertGreater(m_canvas.yview()[0], 0.0)
        finally:
            app._on_close()

        reg = getattr(ui_widgets, "_SCROLL_REGISTRY", None)
        if reg is not None:
            self.assertEqual(len(reg), 0, "Scroll registry was not cleared on close")

    def test_scroll_registry_removes_destroyed_container(self) -> None:
        reg = getattr(ui_widgets, "_SCROLL_REGISTRY", None)
        if reg is None:
            self.fail("_SCROLL_REGISTRY not implemented yet")
        root = ctk.CTk()
        try:
            sf = ctk.CTkScrollableFrame(root)
            sf.pack()
            configure_batched_scroll(sf)
            self.assertIn(sf, reg)
            sf.destroy()
            root.update()
            self.assertNotIn(sf, reg)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
