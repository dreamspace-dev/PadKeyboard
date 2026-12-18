"""Multi-key combination capture state machine using the `keyboard` library."""

from __future__ import annotations

from typing import Callable

import keyboard

from core.config_manager import RESERVED_KEYS, canonicalize_key_expr, format_key_display
from i18n import t


class KeyCaptureCancelled(Exception):
    """Raised when user presses Esc to cancel key recording."""


class KeyCaptureRejected(ValueError):
    """Raised when a forbidden key (F11/F12) or >3 keys is captured."""


class MultiKeyCaptureState:
    """Tracks up to 3 simultaneously held keys and commits when all are released."""

    MAX_KEYS = 3

    def __init__(self) -> None:
        self.pressed: set[str] = set()
        self.combo: list[str] = []

    def feed(self, event_type: str, key_name: str | None) -> tuple[bool, str | None]:
        """Process one keyboard event.

        Returns (done, canonical_expr_or_none).
        Raises KeyCaptureCancelled on Esc, or KeyCaptureRejected on F11/F12.
        """
        if not key_name:
            return False, None
        name = key_name.strip().lower()
        if not name:
            return False, None

        if event_type == "down":
            if name == "esc":
                raise KeyCaptureCancelled()
            if name in RESERVED_KEYS:
                raise KeyCaptureRejected(t("err.f11_f12_reserved"))
            self.pressed.add(name)
            if name not in self.combo and len(self.combo) < self.MAX_KEYS:
                self.combo.append(name)
            return False, None

        if event_type == "up":
            self.pressed.discard(name)
            if self.combo and not self.pressed:
                return True, canonicalize_key_expr("+".join(self.combo))
            return False, None

        return False, None

    def preview_text(self) -> str:
        if not self.combo:
            return t("map.hold_keys")
        return format_key_display("+".join(self.combo))


def record_key_combination(
    is_active: Callable[[], bool],
    on_preview: Callable[[str], None] | None = None,
) -> tuple[str | None, str | None]:
    """Blocking capture loop (run in worker thread) using `keyboard.read_event`.

    Returns (canonical_expr, error_message). Both None if cancelled.
    """
    state = MultiKeyCaptureState()
    while is_active():
        ev = keyboard.read_event(suppress=False)
        try:
            done, expr = state.feed(ev.event_type, ev.name)
        except KeyCaptureCancelled:
            return None, None
        except KeyCaptureRejected as exc:
            return None, str(exc)

        if on_preview and state.combo:
            on_preview(state.preview_text())
        if done and expr:
            return expr, None
    return None, None
