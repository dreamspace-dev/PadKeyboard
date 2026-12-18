"""Smoke test verifying F12 hotkey stop from a non-main thread marshals to Tk main thread."""

from __future__ import annotations

import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config_manager import ConfigManager, get_bundled_config_path
from core.gamepad_engine import GamepadEngine
from core.scrcpy_manager import DeviceInfo
from tests.test_core import FakePad
from ui.app import PadKeyboardApp


class FakeScrcpyManager:
    def __init__(self) -> None:
        self.running = False
        self.active_args: list[str] = []

    @property
    def is_running(self) -> bool:
        return self.running

    def check_device(self, connection_type: str = "usb") -> DeviceInfo:
        return DeviceInfo(serial="TEST123", model="SM-S911B", transport=connection_type)

    def start(self, args: list[str], connection_type: str = "usb", on_unexpected_exit=None) -> None:
        self.running = True
        self.active_args = list(args)

    def stop(self) -> None:
        self.running = False
        self.active_args = []


class TestUiF12ThreadSafety(unittest.TestCase):
    def test_f12_from_background_thread_updates_gui_on_main_thread(self) -> None:
        registered_hotkeys: dict[str, object] = {}

        def fake_add_hotkey(key: str, cb):
            registered_hotkeys[key] = cb
            return f"handle-{key}"

        tmpdir = tempfile.TemporaryDirectory()
        cfg = ConfigManager(
            config_path=Path(tmpdir.name) / "config.json",
            default_config_path=get_bundled_config_path(),
        )
        app = PadKeyboardApp(
            config_manager=cfg,
            scrcpy_manager=FakeScrcpyManager(),
            startup_delay=0.0,
            auto_probe_adb=False,
            auto_show_help=False,
        )
        app.engine = GamepadEngine(
            is_pressed_fn=lambda _k: False,
            gamepad_factory=FakePad,
            add_hotkey_fn=fake_add_hotkey,
            remove_hotkey_fn=lambda _h: None,
        )

        # Spy on _on_engine_stopped_by_hotkey to verify which thread executes GUI updates
        executed_threads: list[threading.Thread] = []
        original_handler = app._on_engine_stopped_by_hotkey

        def wrapped_handler() -> None:
            executed_threads.append(threading.current_thread())
            original_handler()

        app._on_engine_stopped_by_hotkey = wrapped_handler

        try:
            app._select_profile("naruto")
            app._toggle_controller()
            deadline = time.monotonic() + 2.0
            while not app._controller_active and time.monotonic() < deadline:
                app.update()
                time.sleep(0.01)
            self.assertTrue(app._controller_active)
            self.assertEqual(app.start_btn.cget("text"), "Stop")
            self.assertIn("f12", registered_hotkeys)

            # Simulate keyboard library calling F12 callback from a background thread
            worker = threading.Thread(
                target=registered_hotkeys["f12"],
                name="SimulatedKeyboardHookThread",
            )
            worker.start()
            worker.join(timeout=2.0)

            # Pump Tk mainloop briefly to process after(0, ...)
            deadline = time.monotonic() + 2.0
            while not executed_threads and time.monotonic() < deadline:
                app.update()
                time.sleep(0.01)

            self.assertEqual(len(executed_threads), 1)
            self.assertIs(executed_threads[0], threading.main_thread())
            self.assertFalse(app._controller_active)
            self.assertEqual(app.start_btn.cget("text"), "Start")
            self.assertEqual(app.ctrl_status_lbl.cget("text"), "Inactive")
            self.assertEqual(app.state(), "normal")
        finally:
            app._on_close()
            tmpdir.cleanup()

    def test_start_rejected_when_custom_game_has_no_mapping(self) -> None:
        tmpdir = tempfile.TemporaryDirectory()
        cfg = ConfigManager(
            config_path=Path(tmpdir.name) / "config.json",
            default_config_path=get_bundled_config_path(),
        )
        empty_id = cfg.create_custom_profile("Game Kosong", source_profile_id=None)
        app = PadKeyboardApp(
            config_manager=cfg,
            scrcpy_manager=FakeScrcpyManager(),
            startup_delay=0.0,
            auto_probe_adb=False,
            auto_show_help=False,
        )
        app.engine = GamepadEngine(
            is_pressed_fn=lambda _k: False,
            gamepad_factory=FakePad,
            add_hotkey_fn=lambda _k, _cb: "h",
            remove_hotkey_fn=lambda _h: None,
        )
        try:
            app._select_profile(empty_id)
            app._toggle_controller()
            app.update()
            self.assertFalse(app._controller_active)
            self.assertFalse(app.engine.is_running)
            self.assertEqual(
                app.message_lbl.cget("text"),
                "This game has no mapped keys yet. Open Map Buttons first.",
            )
            self.assertIn("No keys mapped yet", app.profile_desc.cget("text"))
        finally:
            app._on_close()
            tmpdir.cleanup()


if __name__ == "__main__":
    unittest.main(verbosity=2)
