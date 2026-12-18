"""Generate the geometric PadKeyboard application icon (.ico with 16, 32, 48, 256 px).

Uses the warm neutral and green accent palette from theme.py.
Run from project root:
    python tools/make_icon.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from theme import PALETTES  # noqa: E402


def draw_icon(size: int = 256) -> Image.Image:
    """Draw a crisp geometric keycap + D-pad/action mark on a rounded square tile."""
    dark = PALETTES["dark"]
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = round(size * 0.06)
    radius = round(size * 0.22)

    # Outer dark warm neutral tile with subtle border
    draw.rounded_rectangle(
        [pad, pad, size - pad - 1, size - pad - 1],
        radius=radius,
        fill=dark["panel"],
        outline=dark["border"],
        width=max(1, round(size * 0.025)),
    )

    # Inner green accent rounded keycap frame
    inset = round(size * 0.16)
    draw.rounded_rectangle(
        [inset, inset, size - inset - 1, size - inset - 1],
        radius=round(size * 0.14),
        fill=dark["accent"],
    )

    # Left: geometric D-pad cross in crisp white
    cx = round(size * 0.37)
    cy = round(size * 0.50)
    arm_w = max(2, round(size * 0.075))
    arm_l = max(4, round(size * 0.14))
    draw.rounded_rectangle(
        [cx - arm_w // 2, cy - arm_l, cx + arm_w // 2, cy + arm_l],
        radius=max(1, arm_w // 4),
        fill=dark["on_accent"],
    )
    draw.rounded_rectangle(
        [cx - arm_l, cy - arm_w // 2, cx + arm_l, cy + arm_w // 2],
        radius=max(1, arm_w // 4),
        fill=dark["on_accent"],
    )

    # Right: two geometric action dots (diagonal pair)
    r_dot = max(2, round(size * 0.055))
    dx1, dy1 = round(size * 0.65), round(size * 0.41)
    dx2, dy2 = round(size * 0.65), round(size * 0.59)
    draw.ellipse([dx1 - r_dot, dy1 - r_dot, dx1 + r_dot, dy1 + r_dot], fill=dark["on_accent"])
    draw.ellipse([dx2 - r_dot, dy2 - r_dot, dx2 + r_dot, dy2 + r_dot], fill=dark["text"])

    return img


def main() -> None:
    out_dir = ROOT / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_ico = out_dir / "padkeyboard.ico"

    base = draw_icon(256)
    sizes = [(16, 16), (32, 32), (48, 48), (256, 256)]
    base.save(out_ico, format="ICO", sizes=sizes)
    print(f"Generated {out_ico} with sizes {sizes}")


if __name__ == "__main__":
    main()
