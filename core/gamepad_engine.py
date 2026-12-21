"""Virtual Xbox 360 gamepad engine driven by keyboard input and profile config."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable

import keyboard
import vgamepad as vg

from .config_manager import normalize_keys, parse_key_combo
from i18n import t

BTN = vg.XUSB_BUTTON

XUSB_MAP: dict[str, int] = {
    "A": BTN.XUSB_GAMEPAD_A,
    "B": BTN.XUSB_GAMEPAD_B,
    "X": BTN.XUSB_GAMEPAD_X,
    "Y": BTN.XUSB_GAMEPAD_Y,
    "LB": BTN.XUSB_GAMEPAD_LEFT_SHOULDER,
    "RB": BTN.XUSB_GAMEPAD_RIGHT_SHOULDER,
    "LS": BTN.XUSB_GAMEPAD_LEFT_THUMB,
    "RS": BTN.XUSB_GAMEPAD_RIGHT_THUMB,
    "START": BTN.XUSB_GAMEPAD_START,
    "BACK": BTN.XUSB_GAMEPAD_BACK,
    "DPAD_UP": BTN.XUSB_GAMEPAD_DPAD_UP,
    "DPAD_DOWN": BTN.XUSB_GAMEPAD_DPAD_DOWN,
    "DPAD_LEFT": BTN.XUSB_GAMEPAD_DPAD_LEFT,
    "DPAD_RIGHT": BTN.XUSB_GAMEPAD_DPAD_RIGHT,
}

TRIGGER_NAMES = {"LT", "RT"}


class GamepadEngineError(RuntimeError):
    """Raised when the virtual gamepad cannot be initialized or run."""


class GamepadEngine:
    """Runs a virtual Xbox 360 gamepad loop for a given game profile."""

    POLL_INTERVAL = 0.008  # 125 Hz, matching original scripts

    def __init__(
        self,
        is_pressed_fn: Callable[[str], bool] | None = None,
        gamepad_factory: Callable[[], Any] | None = None,
        clock_fn: Callable[[], float] | None = None,
        add_hotkey_fn: Callable[[str, Callable[[], Any]], Any] | None = None,
        remove_hotkey_fn: Callable[[Any], None] | None = None,
    ) -> None:
        self._is_pressed = is_pressed_fn or keyboard.is_pressed
        self._gamepad_factory = gamepad_factory or vg.VX360Gamepad
        self._clock = clock_fn or time.perf_counter
        self._add_hotkey = add_hotkey_fn or keyboard.add_hotkey
        self._remove_hotkey = remove_hotkey_fn or keyboard.remove_hotkey

        self._pad: Any = None
        self._profile: dict[str, Any] | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._hotkey_handle: Any = None
        self._on_stop_callback: Callable[[], None] | None = None

        # Macro state (mirrors Kontroller PES 2018.py)
        self._active_macro: list[Any] | None = None  # [steps, idx, t0]
        self._prev_macro_keys: dict[str, bool] = {}

    @property
    def is_running(self) -> bool:
        """Return True if the gamepad polling thread is currently active."""
        return self._thread is not None and self._thread.is_alive()

    def _ensure_pad(self) -> Any:
        if self._pad is None:
            try:
                self._pad = self._gamepad_factory()
            except Exception as exc:
                raise GamepadEngineError(t("err.vigembus_missing")) from exc
        return self._pad

    def set_profile(self, profile: dict[str, Any]) -> None:
        """Load or switch the active game profile safely."""
        if profile.get("mode") != "gamepad":
            raise GamepadEngineError(t("err.not_gamepad_mode", name=profile.get("name", "?")))
        with self._lock:
            self._profile = profile
            self._active_macro = None
            macros = profile.get("macros", [])
            self._prev_macro_keys = {
                str(m.get("key", "")).strip().lower(): False for m in macros if m.get("key")
            }

    def start(
        self,
        profile: dict[str, Any],
        on_stop: Callable[[], None] | None = None,
    ) -> None:
        """Start the virtual gamepad polling loop in a background thread."""
        if self.is_running:
            self.stop()
        self._on_stop_callback = on_stop
        self._ensure_pad()
        self.set_profile(profile)
        self._stop_event.clear()
        self._register_stop_hotkey()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="GamepadEngine")
        self._thread.start()

    def _register_stop_hotkey(self) -> None:
        self._unregister_stop_hotkey()
        try:
            self._hotkey_handle = self._add_hotkey("f12", self._on_f12_pressed)
        except Exception:
            self._hotkey_handle = None

    def _unregister_stop_hotkey(self) -> None:
        if self._hotkey_handle is not None:
            try:
                self._remove_hotkey(self._hotkey_handle)
            except Exception:
                pass
            self._hotkey_handle = None

    def _on_f12_pressed(self) -> None:
        cb = self._on_stop_callback
        self.stop()
        if cb is not None:
            try:
                cb()
            except Exception:
                pass

    def stop(self) -> None:
        """Stop the polling loop, neutralise all inputs, update, and release the gamepad."""
        self._unregister_stop_hotkey()
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            if threading.current_thread() is not self._thread:
                self._thread.join(timeout=1.0)
        self._thread = None
        if self._pad is not None:
            try:
                for xusb_btn in XUSB_MAP.values():
                    self._pad.release_button(button=xusb_btn)
                self._pad.left_trigger(0)
                self._pad.right_trigger(0)
                self._pad.left_joystick_float(x_value_float=0.0, y_value_float=0.0)
                self._pad.right_joystick_float(x_value_float=0.0, y_value_float=0.0)
                self._pad.update()
            except Exception:
                pass
            finally:
                self._pad = None

    def _key_is_down(self, key: str) -> bool:
        try:
            return bool(self._is_pressed(key))
        except Exception:
            return False

    def _expr_pressed(self, expr: str, suppressed_singles: set[str]) -> bool:
        parts = parse_key_combo(expr)
        if not parts:
            return False
        if len(parts) == 1:
            return parts[0] not in suppressed_singles and self._key_is_down(parts[0])
        return all(self._key_is_down(p) for p in parts)

    def _any_pressed(
        self,
        keys: str | list[str] | None,
        suppressed_singles: set[str] | None = None,
    ) -> bool:
        sup = suppressed_singles or set()
        for expr in normalize_keys(keys):
            if self._expr_pressed(expr, sup):
                return True
        return False

    def _collect_suppressed_singles(self, profile: dict[str, Any]) -> set[str]:
        """Collect component keys of any active multi-key combo so single keys yield to combos."""
        all_exprs: list[str] = []
        for keys in profile.get("buttons", {}).values():
            all_exprs.extend(normalize_keys(keys))
        for axis_name in ("left_stick", "right_stick"):
            for keys in profile.get(axis_name, {}).values():
                all_exprs.extend(normalize_keys(keys))
        for combo in profile.get("combos", []):
            all_exprs.extend(normalize_keys(combo.get("key")))
        for macro in profile.get("macros", []):
            all_exprs.extend(normalize_keys(macro.get("key")))

        suppressed: set[str] = set()
        for expr in all_exprs:
            parts = parse_key_combo(expr)
            if len(parts) >= 2 and all(self._key_is_down(p) for p in parts):
                suppressed.update(parts)
        return suppressed

    def _axis_value(
        self,
        stick_cfg: dict[str, Any],
        pos_dir: str,
        neg_dir: str,
        suppressed_singles: set[str] | None = None,
    ) -> float:
        pos = 1.0 if self._any_pressed(stick_cfg.get(pos_dir), suppressed_singles) else 0.0
        neg = 1.0 if self._any_pressed(stick_cfg.get(neg_dir), suppressed_singles) else 0.0
        return pos - neg

    def step(self) -> None:
        """Execute a single poll-and-update cycle against the current profile."""
        with self._lock:
            profile = self._profile
            if profile is None or self._pad is None:
                return

            now = self._clock()
            active_tokens: set[str] = set()
            suppressed_singles = self._collect_suppressed_singles(profile)

            # 1. Standard buttons and triggers
            for btn_name, keys in profile.get("buttons", {}).items():
                if self._any_pressed(keys, suppressed_singles):
                    active_tokens.add(btn_name)

            # 2. Multi-button combos (held while pressed)
            for combo in profile.get("combos", []):
                combo_key = combo.get("key")
                if combo_key and self._any_pressed(combo_key, suppressed_singles):
                    active_tokens.update(combo.get("buttons", []))

            # 3. Edge-triggered timed macros (PES 2018)
            for macro in profile.get("macros", []):
                m_key = str(macro.get("key", "")).strip().lower()
                if not m_key:
                    continue
                pressed = self._any_pressed(m_key, suppressed_singles)
                if pressed and not self._prev_macro_keys.get(m_key, False) and self._active_macro is None:
                    steps = macro.get("steps", [])
                    if steps:
                        self._active_macro = [steps, 0, now]
                self._prev_macro_keys[m_key] = pressed

            if self._active_macro is not None:
                steps, idx, t0 = self._active_macro
                if now - t0 >= float(steps[idx]["duration"]):
                    idx += 1
                    t0 = now
                if idx >= len(steps):
                    self._active_macro = None
                else:
                    self._active_macro = [steps, idx, t0]
                    active_tokens.update(steps[idx].get("buttons", []))

            # 4. Apply digital buttons
            for btn_name, xusb_btn in XUSB_MAP.items():
                if btn_name in active_tokens:
                    self._pad.press_button(button=xusb_btn)
                else:
                    self._pad.release_button(button=xusb_btn)

            # 5. Apply triggers
            self._pad.left_trigger(255 if "LT" in active_tokens else 0)
            self._pad.right_trigger(255 if "RT" in active_tokens else 0)

            # 6. Apply analog sticks
            left_stick = profile.get("left_stick", {})
            self._pad.left_joystick_float(
                x_value_float=self._axis_value(left_stick, "right", "left", suppressed_singles),
                y_value_float=self._axis_value(left_stick, "up", "down", suppressed_singles),
            )

            right_stick = profile.get("right_stick", {})
            self._pad.right_joystick_float(
                x_value_float=self._axis_value(right_stick, "right", "left", suppressed_singles),
                y_value_float=self._axis_value(right_stick, "up", "down", suppressed_singles),
            )

            self._pad.update()

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self.step()
            time.sleep(self.POLL_INTERVAL)
