"""Single source of truth for PadKeyboard metadata, version, and URLs."""

from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "PadKeyboard"
APP_VERSION = "0.9.0"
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


def read_bundled_doc(filename: str) -> str:
    """Read a bundled root document such as LICENSE or THIRD_PARTY_LICENSES.md."""
    path = get_bundled_root() / filename
    if not path.exists():
        path = Path(__file__).resolve().parent / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return f"{filename} not found."
