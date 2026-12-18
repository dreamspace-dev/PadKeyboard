"""Custom themed Canvas switch with smooth knob slide and keyboard accessibility."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

import customtkinter as ctk

from theme import COLORS
from ui.motion import MotionController, ease_out_cubic


class AnimatedSwitch(ctk.CTkFrame):
    """Canvas-based rounded toggle switch with sliding knob, Space-key support, and theme tokens."""

    def __init__(
        self,
        master: Any,
        text: str = "",
        variable: tk.BooleanVar | None = None,
        command: Callable[[], None] | None = None,
        motion: MotionController | None = None,
        font: tuple | None = None,
        **kwargs: Any,
    ) -> None:
        bg = kwargs.pop("bg_color", "transparent")
        super().__init__(master, fg_color=bg, corner_radius=0)
        self._var = variable if variable is not None else tk.BooleanVar(value=False)
        self._command = command
        self._motion = motion
        self._state = "normal"
        self._text = text
        self._font = font or ("Segoe UI", 13)
        self._anim_after: str | None = None

        self._track_w = 44
        self._track_h = 24
        self._knob_d = 16
        self._pad = 4
        self._knob_x = self._target_x()

        self.canvas = tk.Canvas(
            self,
            width=self._track_w,
            height=self._track_h,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=1,
        )
        self.canvas.pack(side="left")

        self.label: ctk.CTkLabel | None = None
        if text:
            self.label = ctk.CTkLabel(
                self,
                text=text,
                font=self._font,
                text_color=COLORS["text"],
                cursor="hand2",
            )
            self.label.pack(side="left", padx=(8, 0))
            self.label.bind("<Button-1>", self._on_click)

        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<space>", self._on_space)
        self.canvas.bind("<FocusIn>", lambda _e: self._redraw(focused=True))
        self.canvas.bind("<FocusOut>", lambda _e: self._redraw(focused=False))
        self._var.trace_add("write", lambda *_a: self._sync_from_var())

        self._redraw()

    def _parent_bg(self) -> str:
        try:
            p = self.master
            while p is not None:
                fg = p.cget("fg_color") if hasattr(p, "cget") else None
                if isinstance(fg, str) and fg.startswith("#"):
                    return fg
                if isinstance(fg, (list, tuple)) and fg:
                    return str(fg[0])
                p = getattr(p, "master", None)
        except Exception:
            pass
        return COLORS["surface"]

    def _is_on(self) -> bool:
        try:
            return bool(self._var.get())
        except Exception:
            return False

    def _target_x(self) -> float:
        if self._is_on():
            return float(self._track_w - self._pad - self._knob_d)
        return float(self._pad)

    def _redraw(self, focused: bool = False) -> None:
        bg = self._parent_bg()
        self.canvas.configure(bg=bg)
        self.canvas.delete("all")

        on = self._is_on()
        disabled = self._state == "disabled"
        w, h = self._track_w, self._track_h
        r = h // 2

        track_fill = COLORS["surface_alt"]
        if disabled:
            track_border = COLORS["border"]
            knob_fill = COLORS["surface"]
            knob_border = COLORS["border"]
        elif on:
            track_border = COLORS["accent"]
            knob_fill = COLORS["accent"]
            knob_border = COLORS["accent"]
        else:
            track_border = COLORS["accent"] if focused else COLORS["border"]
            knob_fill = COLORS["surface"]
            knob_border = COLORS["text_muted"]

        # Draw rounded pill track (two end circles + center rect)
        self.canvas.create_oval(1, 1, h - 1, h - 1, fill=track_fill, outline=track_border, width=1)
        self.canvas.create_oval(w - h + 1, 1, w - 1, h - 1, fill=track_fill, outline=track_border, width=1)
        self.canvas.create_rectangle(r, 1, w - r, h - 1, fill=track_fill, outline="")
        self.canvas.create_line(r, 1, w - r, 1, fill=track_border, width=1)
        self.canvas.create_line(r, h - 1, w - r, h - 1, fill=track_border, width=1)

        kx = self._knob_x
        ky = (h - self._knob_d) / 2
        self.canvas.create_oval(
            kx,
            ky,
            kx + self._knob_d,
            ky + self._knob_d,
            fill=knob_fill,
            outline=knob_border,
            width=1,
        )

    def _on_click(self, _event: Any = None) -> None:
        if self._state == "disabled":
            return
        self.canvas.focus_set()
        self.toggle()

    def _on_space(self, _event: Any = None) -> str:
        if self._state != "disabled":
            self.toggle()
        return "break"

    def toggle(self) -> None:
        self._var.set(not self._is_on())
        if self._command is not None:
            self._command()

    def _sync_from_var(self) -> None:
        target = self._target_x()
        start = self._knob_x
        if self._anim_after is not None:
            try:
                self.after_cancel(self._anim_after)
            except Exception:
                pass
            self._anim_after = None

        if self._motion is None or not self._motion.enabled() or abs(target - start) < 0.5:
            self._knob_x = target
            self._redraw()
            return

        duration_ms = 140
        step_ms = 16
        total_steps = max(1, duration_ms // step_ms)

        def step(idx: int) -> None:
            if not self.winfo_exists():
                return
            t0 = self._motion.start_frame()
            p = min(1.0, idx / total_steps)
            self._knob_x = start + (target - start) * ease_out_cubic(p)
            self._redraw()
            self._motion.end_frame("switch_slide", t0)
            if idx < total_steps and self._motion.enabled():
                self._anim_after = self.after(step_ms, lambda: step(idx + 1))
            else:
                self._knob_x = target
                self._redraw()
                self._anim_after = None

        step(1)

    def get(self) -> int:
        return 1 if self._is_on() else 0

    def select(self) -> None:
        self._var.set(True)

    def deselect(self) -> None:
        self._var.set(False)

    def configure(self, require_redraw: bool = False, **kwargs: Any) -> None:
        if "state" in kwargs:
            self._state = str(kwargs.pop("state"))
            cursor = "arrow" if self._state == "disabled" else "hand2"
            self.canvas.configure(cursor=cursor)
            if self.label is not None:
                self.label.configure(cursor=cursor)
        if "text" in kwargs:
            self._text = str(kwargs.pop("text"))
            if self.label is not None:
                self.label.configure(text=self._text)
        if "text_color" in kwargs:
            tc = kwargs.pop("text_color")
            if self.label is not None:
                self.label.configure(text_color=tc)
        # Ignore CTkSwitch-specific visual kwargs gracefully while redrawing
        for k in ("progress_color", "fg_color", "button_color", "button_hover_color", "border_color", "border_width"):
            kwargs.pop(k, None)
        if kwargs:
            super().configure(require_redraw=require_redraw, **kwargs)
        self._redraw()
