"""Unit and real-ViGEmBus XInput integration tests for PadKeyboard core."""

from __future__ import annotations

import ctypes
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.config_manager import ConfigManager, get_bundled_config_path
from core.gamepad_engine import GamepadEngine, XUSB_MAP


class FakePad:
    def __init__(self) -> None:
        self.pressed: set[int] = set()
        self.lt: int = 0
        self.rt: int = 0
        self.lx: float = 0.0
        self.ly: float = 0.0
        self.rx: float = 0.0
        self.ry: float = 0.0
        self.updates: int = 0

    def press_button(self, button: int) -> None:
        self.pressed.add(button)

    def release_button(self, button: int) -> None:
        self.pressed.discard(button)

    def left_trigger(self, value: int) -> None:
        self.lt = value

    def right_trigger(self, value: int) -> None:
        self.rt = value

    def left_joystick_float(self, x_value_float: float, y_value_float: float) -> None:
        self.lx = x_value_float
        self.ly = y_value_float

    def right_joystick_float(self, x_value_float: float, y_value_float: float) -> None:
        self.rx = x_value_float
        self.ry = y_value_float

    def reset(self) -> None:
        self.pressed.clear()
        self.lt = 0
        self.rt = 0
        self.lx = self.ly = self.rx = self.ry = 0.0

    def update(self) -> None:
        self.updates += 1


class XInputGamepad(ctypes.Structure):
    _fields_ = [
        ("wButtons", ctypes.c_ushort),
        ("bLeftTrigger", ctypes.c_ubyte),
        ("bRightTrigger", ctypes.c_ubyte),
        ("sThumbLX", ctypes.c_short),
        ("sThumbLY", ctypes.c_short),
        ("sThumbRX", ctypes.c_short),
        ("sThumbRY", ctypes.c_short),
    ]


class XInputState(ctypes.Structure):
    _fields_ = [
        ("dwPacketNumber", ctypes.c_ulong),
        ("Gamepad", XInputGamepad),
    ]


def find_connected_xinput_slot(xinput) -> int | None:
    state = XInputState()
    for idx in range(4):
        if xinput.XInputGetState(idx, ctypes.byref(state)) == 0:
            return idx
    return None


class TestConfigAndEngine(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cfg = ConfigManager(
            config_path=Path(self._tmp.name) / "config.json",
            default_config_path=get_bundled_config_path(),
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_profiles_present_and_scrcpy_args_preserved(self) -> None:
        self.assertEqual(
            self.cfg.get_profile("naruto")["scrcpy_args"],
            ["--no-video", "--no-audio", "-G"],
        )
        self.assertEqual(
            self.cfg.get_profile("pes2018")["scrcpy_args"],
            ["--no-video", "--no-audio", "-G", "--keyboard=disabled", "--mouse=disabled"],
        )
        self.assertEqual(
            self.cfg.get_profile("normal_kb_mouse")["scrcpy_args"],
            ["--no-video", "--no-audio", "--keyboard=uhid", "--mouse=uhid"],
        )
        self.assertEqual(self.cfg.get_profile("normal_kb_mouse")["mode"], "uhid")

    def test_no_default_conflicts(self) -> None:
        for pid in ("naruto", "pes2018"):
            self.assertEqual(self.cfg.find_conflicts(pid), {}, f"Konflik tak terduga di {pid}")

    def test_dual_direction_dpad_and_stick_profile(self) -> None:
        """Capabilities check: a single key can drive both D-pad and left stick."""
        dual_profile = {
            "name": "Uji Dual Arah",
            "mode": "gamepad",
            "buttons": {
                "A": ["k"],
                "DPAD_UP": ["w", "up"],
                "DPAD_DOWN": ["s", "down"],
                "DPAD_LEFT": ["a", "left"],
                "DPAD_RIGHT": ["d", "right"],
            },
            "left_stick": {
                "up": ["w", "up"],
                "down": ["s", "down"],
                "left": ["a", "left"],
                "right": ["d", "right"],
            },
            "right_stick": {},
            "combos": [],
            "macros": [],
        }
        held: set[str] = set()
        pad = FakePad()
        engine = GamepadEngine(is_pressed_fn=lambda k: k in held, gamepad_factory=lambda: pad)
        engine._ensure_pad()
        engine.set_profile(dual_profile)

        held.add("w")
        engine.step()
        self.assertIn(XUSB_MAP["DPAD_UP"], pad.pressed)
        self.assertEqual(pad.ly, 1.0)

        held.clear()
        held.add("right")
        engine.step()
        self.assertIn(XUSB_MAP["DPAD_RIGHT"], pad.pressed)
        self.assertEqual(pad.lx, 1.0)
        self.assertEqual(pad.ly, 0.0)

    def test_stick_clicks_in_bindings_combos_and_macros(self) -> None:
        held: set[str] = set()
        now = [0.0]
        pad = FakePad()
        engine = GamepadEngine(is_pressed_fn=lambda k: k in held,
                               gamepad_factory=lambda: pad, clock_fn=lambda: now[0])
        engine._ensure_pad()
        engine.set_profile({
            "mode": "gamepad", "buttons": {"LS": ["c"], "RS": ["v"]},
            "combos": [{"key": "u", "buttons": ["LS", "RS"]}],
            "macros": [{"key": "m", "steps": [
                {"duration": 0.1, "buttons": ["LS"]},
                {"duration": 0.1, "buttons": ["RS"]},
            ]}],
        })
        for key, expected in (("c", {"LS"}), ("v", {"RS"}), ("u", {"LS", "RS"})):
            held.clear()
            held.add(key)
            engine.step()
            self.assertEqual(pad.pressed, {XUSB_MAP[name] for name in expected})
        held.clear()
        held.add("m")
        engine.step()
        self.assertEqual(pad.pressed, {XUSB_MAP["LS"]})
        held.clear()
        now[0] = 0.11
        engine.step()
        self.assertEqual(pad.pressed, {XUSB_MAP["RS"]})
        now[0] = 0.22
        engine.step()
        self.assertEqual(pad.pressed, set())
        engine.stop()

    def test_pes2018_combos_and_macro(self) -> None:
        held: set[str] = set()
        now = [0.0]
        pad = FakePad()
        engine = GamepadEngine(
            is_pressed_fn=lambda k: k in held,
            gamepad_factory=lambda: pad,
            clock_fn=lambda: now[0],
        )
        engine._ensure_pad()
        engine.set_profile(self.cfg.get_profile("pes2018"))

        # Combo u -> LB + Y
        held.add("u")
        engine.step()
        self.assertIn(XUSB_MAP["LB"], pad.pressed)
        self.assertIn(XUSB_MAP["Y"], pad.pressed)

        # Combo c -> RB + RT
        held.clear()
        held.add("c")
        engine.step()
        self.assertIn(XUSB_MAP["RB"], pad.pressed)
        self.assertEqual(pad.rt, 255)

        # Macro b -> LB+A (0.12s), empty (0.25s), Y (0.12s)
        held.clear()
        held.add("b")
        now[0] = 1.00
        engine.step()
        self.assertIn(XUSB_MAP["LB"], pad.pressed)
        self.assertIn(XUSB_MAP["A"], pad.pressed)

        held.clear()
        now[0] = 1.13
        engine.step()
        self.assertNotIn(XUSB_MAP["LB"], pad.pressed)
        self.assertNotIn(XUSB_MAP["A"], pad.pressed)

        now[0] = 1.39
        engine.step()
        self.assertIn(XUSB_MAP["Y"], pad.pressed)

        now[0] = 1.52
        engine.step()
        self.assertNotIn(XUSB_MAP["Y"], pad.pressed)

    def test_macro_rising_edge_and_prev_updated_while_running(self) -> None:
        """Poin 1: makro hanya tepi naik; tekanan selama makro dibuang & prev tetap diperbarui."""
        held: set[str] = set()
        now = [0.0]
        pad = FakePad()
        engine = GamepadEngine(
            is_pressed_fn=lambda k: k in held,
            gamepad_factory=lambda: pad,
            clock_fn=lambda: now[0],
        )
        engine._ensure_pad()
        engine.set_profile(self.cfg.get_profile("pes2018"))

        # Tekan 'b' -> makro one-two pass mulai
        held.add("b")
        now[0] = 1.00
        engine.step()
        self.assertIsNotNone(engine._active_macro)

        # Tekan 'n' saat makro 'b' berjalan -> harus dibuang, tapi prev['n'] tercatat True
        held.add("n")
        now[0] = 1.05
        engine.step()
        self.assertTrue(engine._prev_macro_keys["n"])
        # Langkah aktif masih makro 'b' (LB+A)
        self.assertIn(XUSB_MAP["LB"], pad.pressed)
        self.assertIn(XUSB_MAP["A"], pad.pressed)

        # Selesaikan makro 'b' sambil 'n' tetap ditahan -> 'n' TIDAK boleh terpicu ulang
        held.discard("b")
        now[0] = 1.13
        engine.step()
        now[0] = 1.39
        engine.step()
        now[0] = 1.52
        engine.step()
        self.assertIsNone(engine._active_macro)
        self.assertNotIn(XUSB_MAP["B"], pad.pressed)

        # Lepas 'n' lalu tekan lagi -> baru terpicu pada tepi naik
        held.discard("n")
        now[0] = 1.60
        engine.step()
        self.assertFalse(engine._prev_macro_keys["n"])
        held.add("n")
        now[0] = 1.65
        engine.step()
        self.assertIsNotNone(engine._active_macro)
        self.assertIn(XUSB_MAP["B"], pad.pressed)

    def test_button_union_keyboard_and_macro(self) -> None:
        """Poin 2: tombol gamepad = gabungan keyboard + makro; dilepas hanya jika tak ada sumber."""
        held: set[str] = set()
        now = [0.0]
        pad = FakePad()
        engine = GamepadEngine(
            is_pressed_fn=lambda k: k in held,
            gamepad_factory=lambda: pad,
            clock_fn=lambda: now[0],
        )
        engine._ensure_pad()
        engine.set_profile(self.cfg.get_profile("pes2018"))

        # Tahan 'q' (LB) secara manual dan picu makro 'b' (LB+A -> jeda -> Y)
        held.update({"q", "b"})
        now[0] = 1.00
        engine.step()
        self.assertIn(XUSB_MAP["LB"], pad.pressed)
        self.assertIn(XUSB_MAP["A"], pad.pressed)

        # Masuk fase jeda makro ([]), 'b' dilepas tapi 'q' masih ditahan -> LB tetap aktif!
        held.discard("b")
        now[0] = 1.13
        engine.step()
        self.assertIn(XUSB_MAP["LB"], pad.pressed)
        self.assertNotIn(XUSB_MAP["A"], pad.pressed)

        # Lepas 'q' -> LB dilepas
        held.discard("q")
        now[0] = 1.15
        engine.step()
        self.assertNotIn(XUSB_MAP["LB"], pad.pressed)

    def test_stop_neutralizes_releases_pad_and_f12_hotkey(self) -> None:
        """Poin 6: stop lepas semua tombol, nolkan stick & trigger, update, lepas pad, dan F12 hotkey."""
        held: set[str] = {"k", "w", "h", "r", "e"}
        pad = FakePad()
        registered: dict[str, object] = {}
        removed: list[object] = []
        stopped_cb_called = [False]

        def fake_add_hotkey(key: str, cb):
            registered[key] = cb
            return f"handle-{key}"

        def fake_remove_hotkey(handle):
            removed.append(handle)

        engine = GamepadEngine(
            is_pressed_fn=lambda k: k in held,
            gamepad_factory=lambda: pad,
            add_hotkey_fn=fake_add_hotkey,
            remove_hotkey_fn=fake_remove_hotkey,
        )
        engine.start(
            self.cfg.get_profile("pes2018"),
            on_stop=lambda: stopped_cb_called.__setitem__(0, True),
        )
        self.assertIn("f12", registered)
        time.sleep(0.03)
        self.assertIn(XUSB_MAP["A"], pad.pressed)
        self.assertEqual(pad.lt, 255)
        self.assertEqual(pad.rt, 255)
        self.assertEqual(pad.ly, 1.0)
        self.assertEqual(pad.rx, 1.0)

        # Simulasikan penekanan F12 global hotkey
        updates_before_stop = pad.updates
        registered["f12"]()
        self.assertTrue(stopped_cb_called[0])
        self.assertIn("handle-f12", removed)
        self.assertFalse(engine.is_running)
        self.assertIsNone(engine._pad)
        self.assertEqual(pad.pressed, set())
        self.assertEqual(pad.lt, 0)
        self.assertEqual(pad.rt, 0)
        self.assertEqual(pad.lx, 0.0)
        self.assertEqual(pad.ly, 0.0)
        self.assertEqual(pad.rx, 0.0)
        self.assertEqual(pad.ry, 0.0)
        self.assertGreater(pad.updates, updates_before_stop)

    def test_real_vigembus_xinput_all_profiles(self) -> None:
        """Verify real ViGEmBus virtual Xbox 360 controller via Windows XInput."""
        xinput = ctypes.windll.xinput1_4
        held: set[str] = set()
        now = [0.0]
        engine = GamepadEngine(is_pressed_fn=lambda k: k in held, clock_fn=lambda: now[0])
        engine._ensure_pad()
        # Give Windows a brief moment to enumerate the virtual Xbox 360 controller
        slot = None
        for _ in range(20):
            slot = find_connected_xinput_slot(xinput)
            if slot is not None:
                break
            time.sleep(0.05)
        self.assertIsNotNone(slot, "Gamepad virtual ViGEmBus tidak terdeteksi di XInput Windows")

        state = XInputState()

        try:
            # 1. Naruto: k->A, e->RB, u->LT, w->LY+, h->RX+
            engine.set_profile(self.cfg.get_profile("naruto"))
            held.update({"k", "e", "u", "w", "h"})
            engine.step()
            time.sleep(0.02)
            self.assertEqual(xinput.XInputGetState(slot, ctypes.byref(state)), 0)
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["A"])
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["RB"])
            self.assertEqual(state.Gamepad.bLeftTrigger, 255)
            self.assertGreater(state.Gamepad.sThumbLY, 30000)
            self.assertGreater(state.Gamepad.sThumbRX, 30000)

            # 2. Synthetic dual-direction profile: a->DPAD_LEFT + LX-, k->A
            held.clear()
            engine.set_profile({
                "name": "Dual Test",
                "mode": "gamepad",
                "buttons": {"A": ["k"], "DPAD_LEFT": ["a", "left"]},
                "left_stick": {"left": ["a", "left"], "right": ["d", "right"], "up": ["w", "up"], "down": ["s", "down"]},
                "right_stick": {},
                "combos": [],
                "macros": [],
            })
            held.update({"a", "k"})
            engine.step()
            time.sleep(0.02)
            xinput.XInputGetState(slot, ctypes.byref(state))
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["DPAD_LEFT"])
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["A"])
            self.assertLess(state.Gamepad.sThumbLX, -30000)

            # 3. Synthetic multi-key/shift-RB profile: shift->RB, o->RT, down->DPAD_DOWN
            held.clear()
            engine.set_profile({
                "name": "Shift RB Test",
                "mode": "gamepad",
                "buttons": {"RB": ["shift"], "RT": ["o"], "DPAD_DOWN": ["down"]},
                "left_stick": {},
                "right_stick": {},
                "combos": [],
                "macros": [],
            })
            held.update({"shift", "o", "down"})
            engine.step()
            time.sleep(0.02)
            xinput.XInputGetState(slot, ctypes.byref(state))
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["RB"])
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["DPAD_DOWN"])
            self.assertEqual(state.Gamepad.bRightTrigger, 255)

            # 4. PES 2018: r->LT, e->RT, z->LB+X
            held.clear()
            engine.set_profile(self.cfg.get_profile("pes2018"))
            held.update({"r", "e", "z"})
            engine.step()
            time.sleep(0.02)
            xinput.XInputGetState(slot, ctypes.byref(state))
            self.assertEqual(state.Gamepad.bLeftTrigger, 255)
            self.assertEqual(state.Gamepad.bRightTrigger, 255)
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["LB"])
            self.assertTrue(state.Gamepad.wButtons & XUSB_MAP["X"])
        finally:
            engine.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
