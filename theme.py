"""Single source of truth for PadKeyboard colors, typography, spacing, and radii."""

from __future__ import annotations

import tkinter.font as tkfont
from typing import Literal

try:
    import winreg
except ImportError:  # pragma: no cover
    winreg = None  # type: ignore[assignment]

ThemeMode = Literal["auto", "dark", "light"]

# Window geometry (fixed per PRD)
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 560
SIDEBAR_WIDTH = 224

# Consistent 8px spacing scale
SPACE_1 = 8
SPACE_2 = 16
SPACE_3 = 24
SPACE_4 = 32
CONTENT_WRAP_WIDTH = 520

# Corner radii
CORNER_RADIUS = 8
PILL_RADIUS = 9999

# Semantic palettes aligned with DESIGN.md
PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "background": "#181817",
        "panel": "#201F1E",
        "surface": "#262523",
        "surface_alt": "#2E2C2A",
        "surface_hover": "#34322F",
        "border": "#3A3835",
        "text": "#F2F0EC",
        "text_muted": "#A8A49E",
        "text_subtle": "#8B8680",
        "accent": "#228047",
        "accent_hover": "#1D6E3D",
        "accent_text": "#3DB46D",
        "on_accent": "#FFFFFF",
        "danger": "#C23B3B",
        "danger_hover": "#A83232",
        "warning": "#D49B35",
        "warning_bg": "#332B1D",
    },
    "light": {
        "background": "#F5F4F2",
        "panel": "#FFFFFF",
        "surface": "#ECEAE7",
        "surface_alt": "#E2DFDA",
        "surface_hover": "#DAD7D2",
        "border": "#DAD7D2",
        "text": "#1C1B1A",
        "text_muted": "#6B6864",
        "text_subtle": "#6B6864",
        "accent": "#1F7A45",
        "accent_hover": "#196338",
        "accent_text": "#19683A",
        "on_accent": "#FFFFFF",
        "danger": "#C23535",
        "danger_hover": "#A52B2B",
        "warning": "#9A6700",
        "warning_bg": "#FBF3E0",
    },
}

# Active mutable color map (updated in-place on theme switch so existing references see updates)
COLORS: dict[str, str] = {}


def _sync_legacy_aliases(target: dict[str, str], palette: dict[str, str]) -> None:
    target.clear()
    target.update(palette)
    # Backward-compatible aliases for existing code (keep accent_text as semantic green text token)
    target["bg_root"] = palette["background"]
    target["bg_sidebar"] = palette["panel"]
    target["bg_surface"] = palette["surface"]
    target["bg_surface_alt"] = palette["surface_alt"]
    target["bg_hover"] = palette["surface_hover"]
    target["text_primary"] = palette["text"]
    target["text_secondary"] = palette["text_muted"]


def detect_windows_theme() -> Literal["dark", "light"]:
    """Read Windows AppsUseLightTheme registry key (0 = dark, 1 = light)."""
    if winreg is None:
        return "dark"
    try:
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if int(value) == 1 else "dark"
    except OSError:
        return "dark"


def resolve_theme_mode(mode: str) -> Literal["dark", "light"]:
    """Resolve 'auto' | 'dark' | 'light' into 'dark' or 'light'."""
    norm = (mode or "auto").strip().lower()
    if norm == "light":
        return "light"
    if norm == "dark":
        return "dark"
    return detect_windows_theme()


def apply_theme(mode: str = "auto") -> Literal["dark", "light"]:
    """Update COLORS in-place for the resolved theme and return 'dark' or 'light'."""
    resolved = resolve_theme_mode(mode)
    _sync_legacy_aliases(COLORS, PALETTES[resolved])
    return resolved


# Initialize default palette at import time
apply_theme("dark")


def pick_font_family() -> str:
    """Prefer Segoe UI Variable on Windows 11, falling back to Segoe UI."""
    try:
        available = set(tkfont.families())
        if "Segoe UI Variable Text" in available:
            return "Segoe UI Variable Text"
        if "Segoe UI Variable" in available:
            return "Segoe UI Variable"
    except Exception:
        pass
    return "Segoe UI"


def get_fonts(family: str | None = None) -> dict[str, tuple]:
    """Return font tuples keyed by semantic role."""
    fam = family or pick_font_family()
    return {
        "brand": (fam, 16, "bold"),
        "title": (fam, 22, "bold"),
        "section": (fam, 13, "bold"),
        "body": (fam, 13, "normal"),
        "body_bold": (fam, 13, "bold"),
        "small": (fam, 11, "normal"),
        "mono_key": ("Consolas", 12, "bold"),
        "cta": (fam, 15, "bold"),
    }
