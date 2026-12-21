"""Single source of truth for PadKeyboard metadata, version, and URLs."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

APP_NAME = "PadKeyboard"
APP_VERSION = "0.10.0"
APP_AUTHOR = "dreamspace-dev"
APP_YEAR = "2026"
APP_LICENSE = "MIT"

AUTHOR_URL = "https://github.com/dreamspace-dev"
REPO_URL = "https://github.com/dreamspace-dev/PadKeyboard"
ISSUES_URL = "https://github.com/dreamspace-dev/PadKeyboard/issues"


def get_bundled_root() -> Path:
    """Return directory containing bundled read-only assets (dev or PyInstaller _MEIPASS)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def get_icon_path() -> Path | None:
    """Return path to bundled padkeyboard.ico if present."""
    for base in (get_bundled_root(), Path(__file__).resolve().parent):
        candidate = base / "assets" / "padkeyboard.ico"
        if candidate.exists():
            return candidate
    return None


def apply_window_icon(win: Any) -> None:
    """Apply custom .ico immediately and again after 250ms so CTk's default icon does not override it."""
    ico = get_icon_path()
    if ico is None:
        return

    def _set() -> None:
        try:
            if win.winfo_exists():
                win.iconbitmap(str(ico))
        except Exception:
            pass

    _set()
    try:
        after_id = win.after(250, _set)
        win._icon_after_id = after_id

        def _cancel_icon_after(_e: Any = None) -> None:
            aid = getattr(win, "_icon_after_id", None)
            if aid is not None:
                try:
                    win.after_cancel(aid)
                except Exception:
                    pass
                win._icon_after_id = None

        win.bind("<Destroy>", _cancel_icon_after, add="+")
    except Exception:
        pass


def read_bundled_doc(filename: str) -> str:
    """Read a bundled root document such as LICENSE or THIRD_PARTY_LICENSES.md."""
    path = get_bundled_root() / filename
    if not path.exists():
        path = Path(__file__).resolve().parent / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return f"{filename} not found."
