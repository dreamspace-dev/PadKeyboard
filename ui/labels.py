"""Display-only Xbox/PlayStation button label mapping and monochrome vector icons."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from i18n import t
from theme import COLORS


def format_button_name(internal_name: str, style: str = "xbox") -> str:
    """Map internal Xbox button ID to localized display label without mutating internal names."""
    prefix = "btn.ps." if style == "ps" else "btn.xbox."
    key = f"{prefix}{internal_name}"
    val = t(key)
    return internal_name if val == key else val


def format_button_row_label(internal_name: str, style: str = "xbox") -> str:
    """Return full localized descriptive row label for the mapping page."""
    prefix = "row.ps." if style == "ps" else "row.xbox."
    key = f"{prefix}{internal_name}"
    val = t(key)
    return internal_name if val == key else val


def format_button_list(buttons: list[str], style: str = "xbox") -> str:
    """Format a list of internal button names for combo/macro display."""
    return " + ".join(format_button_name(b, style) for b in buttons)


def draw_face_icon(canvas: tk.Canvas, internal_name: str, style: str, bg: str, fg: str) -> None:
    """Draw a simple monochrome line icon (PS shapes or Xbox circle) on a Tk Canvas."""
    canvas.delete("all")
    canvas.configure(bg=bg)
    w = int(canvas.cget("width"))
    h = int(canvas.cget("height"))
    pad = 3
    if style == "ps":
        if internal_name == "A":
            canvas.create_line(pad, pad, w - pad, h - pad, fill=fg, width=1.8)
            canvas.create_line(w - pad, pad, pad, h - pad, fill=fg, width=1.8)
        elif internal_name == "B":
            canvas.create_oval(pad, pad, w - pad, h - pad, outline=fg, width=1.8)
        elif internal_name == "X":
            canvas.create_rectangle(pad, pad, w - pad, h - pad, outline=fg, width=1.8)
        elif internal_name == "Y":
            cx = w / 2
            canvas.create_polygon(cx, pad, w - pad, h - pad, pad, h - pad, outline=fg, fill="", width=1.8)
    else:
        if internal_name in ("A", "B", "X", "Y"):
            canvas.create_oval(1, 1, w - 1, h - 1, outline=fg, width=1.4)
            canvas.create_text(w / 2, h / 2, text=internal_name, fill=fg, font=("Segoe UI", 8, "bold"))


def create_face_icon(parent: Any, internal_name: str, style: str, bg: str, size: int = 16) -> tk.Canvas | None:
    """Create a monochrome vector Canvas icon for A/B/X/Y if applicable."""
    if internal_name not in ("A", "B", "X", "Y"):
        return None
    canvas = tk.Canvas(parent, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
    draw_face_icon(canvas, internal_name, style, bg=bg, fg=COLORS["text"])
    return canvas
