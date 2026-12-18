"""Controlled ease-out motion helpers with Windows animation detection and frame-time guardrail."""

from __future__ import annotations

import ctypes
import time
from typing import Any, Callable

SPI_GETCLIENTAREAANIMATION = 0x1042
MAX_AVG_FRAME_MS = 24.0
FRAME_INTERVAL_MS = 16


def ease_out_cubic(t: float) -> float:
    """Cubic ease-out curve for t in [0.0, 1.0]."""
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def lerp_hex(hex_a: str, hex_b: str, t: float) -> str:
    """Linearly interpolate between two #RRGGBB colors."""
    t = max(0.0, min(1.0, t))
    a = hex_a.lstrip("#")
    b = hex_b.lstrip("#")
    r1, g1, b1 = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
    r2, g2, b2 = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    bl = int(round(b1 + (b2 - b1) * t))
    return f"#{r:02X}{g:02X}{bl:02X}"


def windows_animations_enabled() -> bool:
    """Check Windows 'Show animations in Windows' via SystemParametersInfoW."""
    try:
        enabled = ctypes.c_int(1)
        ok = ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(enabled), 0
        )
        if ok:
            return bool(enabled.value)
    except Exception:
        pass
    return True


class MotionController:
    """Runs lightweight Tkinter animations and auto-disables any that exceed 24ms/frame."""

    def __init__(self, app_enabled: bool = True) -> None:
        self.app_enabled = app_enabled
        self.disabled_animations: set[str] = set()
        self.measurements: dict[str, dict[str, float]] = {}

    def is_enabled(self, anim_name: str | None = None) -> bool:
        if not self.app_enabled or not windows_animations_enabled():
            return False
        if anim_name and anim_name in self.disabled_animations:
            return False
        return True

    def enabled(self, anim_name: str | None = None) -> bool:
        return self.is_enabled(anim_name)

    def start_frame(self) -> float:
        return time.perf_counter()

    def end_frame(self, anim_name: str, t0: float) -> None:
        dt_ms = (time.perf_counter() - t0) * 1000.0
        prev = self.measurements.get(anim_name)
        avg = dt_ms if prev is None else (prev["avg_ms"] * 0.7 + dt_ms * 0.3)
        self.record_frame_time(anim_name, avg)

    def animate_color(
        self,
        widget: Any,
        start_hex: str,
        end_hex: str,
        duration_ms: int = 130,
        anim_name: str = "hover_color",
    ) -> None:
        self.animate_color_transition(
            widget, "fg_color", start_hex, end_hex, duration_ms=duration_ms, anim_name=anim_name
        )

    def animate_place_y(
        self,
        widget: Any,
        x: int,
        start_y: int,
        end_y: int,
        duration_ms: int = 160,
        anim_name: str = "sidebar_indicator",
    ) -> None:
        """Move a widget vertically using integer pixel steps via place(x, y)."""
        if not self.is_enabled(anim_name) or abs(end_y - start_y) < 2:
            try:
                widget.place(x=x, y=end_y)
            except Exception:
                pass
            return

        start = time.perf_counter()
        duration_s = max(0.05, min(0.22, duration_ms / 1000.0))
        frame_times: list[float] = []

        def step() -> None:
            t0 = time.perf_counter()
            if not widget.winfo_exists():
                return
            progress = min(1.0, (t0 - start) / duration_s)
            curr_y = round(start_y + (end_y - start_y) * ease_out_cubic(progress))
            try:
                widget.place(x=x, y=curr_y)
            except Exception:
                return
            frame_times.append((time.perf_counter() - t0) * 1000.0)
            if progress < 1.0:
                widget.after(FRAME_INTERVAL_MS, step)
            else:
                self.record_frame_time(anim_name, sum(frame_times) / max(len(frame_times), 1))

        widget.after(FRAME_INTERVAL_MS, step)

    def record_frame_time(self, anim_name: str, avg_ms: float) -> None:
        self.measurements[anim_name] = {
            "avg_ms": round(avg_ms, 2),
            "auto_disabled": 1.0 if avg_ms > MAX_AVG_FRAME_MS else 0.0,
        }
        if avg_ms > MAX_AVG_FRAME_MS:
            self.disabled_animations.add(anim_name)

    def fade_in_window(
        self,
        win: Any,
        target_alpha: float = 1.0,
        duration_ms: int = 160,
        anim_name: str = "window_fade_in",
    ) -> None:
        """Fade window alpha from 0.0 to target_alpha using ease-out."""
        if not self.is_enabled(anim_name):
            try:
                win.attributes("-alpha", target_alpha)
            except Exception:
                pass
            return

        try:
            win.attributes("-alpha", 0.0)
        except Exception:
            return

        start = time.perf_counter()
        duration_s = max(0.05, min(0.22, duration_ms / 1000.0))
        frame_times: list[float] = []

        def step() -> None:
            t_frame_start = time.perf_counter()
            if not win.winfo_exists():
                return
            elapsed = t_frame_start - start
            progress = min(1.0, elapsed / duration_s)
            eased = ease_out_cubic(progress)
            try:
                win.attributes("-alpha", max(0.0, min(1.0, target_alpha * eased)))
            except Exception:
                return
            frame_ms = (time.perf_counter() - t_frame_start) * 1000.0
            frame_times.append(frame_ms)

            if progress < 1.0:
                win.after(FRAME_INTERVAL_MS, step)
            else:
                avg = sum(frame_times) / max(len(frame_times), 1)
                self.record_frame_time(anim_name, avg)

        win.after(FRAME_INTERVAL_MS, step)

    def animate_color_transition(
        self,
        widget: Any,
        attr: str,
        start_hex: str,
        end_hex: str,
        duration_ms: int = 160,
        anim_name: str = "color_transition",
        on_done: Callable[[], None] | None = None,
    ) -> None:
        """Smoothly interpolate a widget color attribute from start_hex to end_hex."""
        if not self.is_enabled(anim_name):
            try:
                widget.configure(**{attr: end_hex})
            except Exception:
                pass
            if on_done:
                on_done()
            return

        start = time.perf_counter()
        duration_s = max(0.05, min(0.22, duration_ms / 1000.0))
        frame_times: list[float] = []

        def step() -> None:
            t0 = time.perf_counter()
            if not widget.winfo_exists():
                return
            progress = min(1.0, (t0 - start) / duration_s)
            color = lerp_hex(start_hex, end_hex, ease_out_cubic(progress))
            try:
                widget.configure(**{attr: color})
            except Exception:
                return
            frame_times.append((time.perf_counter() - t0) * 1000.0)
            if progress < 1.0:
                widget.after(FRAME_INTERVAL_MS, step)
            else:
                self.record_frame_time(anim_name, sum(frame_times) / max(len(frame_times), 1))
                if on_done:
                    on_done()

        widget.after(FRAME_INTERVAL_MS, step)

    def stagger_cards(
        self,
        parent: Any,
        widgets: list[Any],
        start_hex: str,
        end_hex: str,
        stagger_ms: int = 35,
        duration_ms: int = 150,
    ) -> None:
        """Stagger Home cards in by 30-40ms using color interpolation from background to surface."""
        if not self.is_enabled("home_stagger"):
            for w in widgets:
                try:
                    w.configure(fg_color=end_hex)
                except Exception:
                    pass
            return

        for idx, w in enumerate(widgets):
            try:
                w.configure(fg_color=start_hex)
            except Exception:
                continue
            parent.after(
                idx * stagger_ms,
                lambda widget=w: self.animate_color_transition(
                    widget,
                    "fg_color",
                    start_hex,
                    end_hex,
                    duration_ms=duration_ms,
                    anim_name="home_stagger",
                ),
            )
