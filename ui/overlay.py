"""Always-on-top, non-activating, semi-transparent in-game key guide overlay."""

from __future__ import annotations

import ctypes
from typing import Any, Callable

import customtkinter as ctk

from core.config_manager import format_key_display, normalize_keys
from i18n import resolve_label, t, normal_input_label
from theme import COLORS, CORNER_RADIUS, SPACE_1, SPACE_2
from ui.labels import format_button_list, format_button_name

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020


def build_overlay_sections(
    profile: dict[str, Any],
    label_style: str = "xbox",
) -> list[tuple[str, list[tuple[str, str]]]]:
    """Build grouped (section_title, [(key_text, description)]) rows for the overlay."""
    if profile.get("mode") != "gamepad":
        return [(t("ov.sec_normal"), [(normal_input_label(profile.get("normal_inputs", {"keyboard": True, "mouse": True})), t("ov.normal_desc"))])]

    labels = profile.get("labels", {}) or {}
    sections: list[tuple[str, list[tuple[str, str]]]] = []

    # 1. Movement & Camera
    move_rows: list[tuple[str, str]] = []
    for stick_key, default_key in (("left_stick", "ov.left_stick"), ("right_stick", "ov.right_stick")):
        stick = profile.get(stick_key, {})
        dirs = [normalize_keys(stick.get(d)) for d in ("up", "left", "down", "right")]
        flat = [k for sub in dirs for k in sub]
        if flat:
            if all(len(sub) >= 1 for sub in dirs) and all("+" not in sub[0] for sub in dirs):
                key_txt = "".join(sub[0].upper() for sub in dirs)
            else:
                key_txt = ", ".join(format_key_display(k) for k in flat[:4])
            desc = resolve_label(labels.get(stick_key)) or f"{key_txt} -> {t(default_key)}"
            move_rows.append((key_txt, desc))

    dpad_keys = []
    for d in ("DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT"):
        dpad_keys.extend(normalize_keys(profile.get("buttons", {}).get(d)))
    if dpad_keys:
        unique_dpad = list(dict.fromkeys(dpad_keys))
        key_txt = t("ov.arrows") if set(unique_dpad) >= {"up", "down", "left", "right"} else ", ".join(
            format_key_display(k) for k in unique_dpad
        )
        move_rows.append((key_txt, t("ov.dpad")))
    if move_rows:
        sections.append((t("ov.sec_move"), move_rows))

    # 2. Action Buttons
    action_rows: list[tuple[str, str]] = []
    buttons = profile.get("buttons", {})
    for btn in ("A", "B", "X", "Y"):
        keys = normalize_keys(buttons.get(btn))
        if keys:
            key_txt = ", ".join(format_key_display(k) for k in keys)
            desc = resolve_label(labels.get(btn)) or f"{key_txt} -> {format_button_name(btn, label_style)}"
            action_rows.append((key_txt, desc))
    if action_rows:
        sections.append((t("ov.sec_actions"), action_rows))

    # 3. Bumpers & Triggers + Menu
    shoulder_rows: list[tuple[str, str]] = []
    for btn in ("LB", "RB", "LT", "RT", "LS", "RS", "START", "BACK"):
        keys = normalize_keys(buttons.get(btn))
        if keys:
            key_txt = ", ".join(format_key_display(k) for k in keys)
            desc = resolve_label(labels.get(btn)) or f"{key_txt} -> {format_button_name(btn, label_style)}"
            shoulder_rows.append((key_txt, desc))
    if shoulder_rows:
        sections.append((t("ov.sec_shoulders"), shoulder_rows))

    # 4. Combinations
    combo_rows: list[tuple[str, str]] = []
    for combo in profile.get("combos", []):
        raw_k = str(combo.get("key", "")).strip()
        if raw_k:
            key_txt = format_key_display(raw_k)
            lbl = resolve_label(combo.get("label")) or format_button_list(combo.get("buttons", []), label_style)
            combo_rows.append((key_txt, lbl))
    if combo_rows:
        sections.append((t("ov.sec_combos"), combo_rows))

    # 5. Macros
    macro_rows: list[tuple[str, str]] = []
    for macro in profile.get("macros", []):
        raw_k = str(macro.get("key", "")).strip()
        if raw_k:
            key_txt = format_key_display(raw_k)
            lbl = resolve_label(macro.get("label")) or f"{key_txt} -> Macro"
            macro_rows.append((key_txt, lbl))
    if macro_rows:
        sections.append((t("ov.sec_macros"), macro_rows))

    return sections


def _apply_noactivate_style(win: ctk.CTkToplevel) -> None:
    """Apply WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW on Windows so overlay never steals focus."""
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        new_style = ex_style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
        ctypes.windll.user32.SetWindowPos(
            hwnd, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
        )
    except Exception:
        pass


class OverlayWindow(ctk.CTkToplevel):
    """Borderless, draggable, non-activating in-game key guide overlay."""

    def __init__(
        self,
        parent: Any,
        fonts: dict[str, tuple],
        on_position_saved: Callable[[list[int]], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.fonts = fonts
        self.on_position_saved = on_position_saved
        self._drag_offset: tuple[int, int] = (0, 0)

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color=COLORS["panel"])

        self.container = ctk.CTkFrame(
            self,
            fg_color=COLORS["panel"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.container.pack(fill="both", expand=True)

        self.title_bar = ctk.CTkFrame(self.container, fg_color=COLORS["surface"], corner_radius=CORNER_RADIUS)
        self.title_bar.pack(fill="x", padx=SPACE_1, pady=(SPACE_1, 4))

        self.title_lbl = ctk.CTkLabel(
            self.title_bar,
            text="PadKeyboard",
            font=self.fonts["body_bold"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.title_lbl.pack(fill="x", padx=SPACE_1, pady=4)

        for drag_w in (self.title_bar, self.title_lbl):
            drag_w.bind("<ButtonPress-1>", self._start_drag)
            drag_w.bind("<B1-Motion>", self._on_drag)
            drag_w.bind("<ButtonRelease-1>", self._end_drag)

        self.body_frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self.body_frame.pack(fill="both", expand=True, padx=SPACE_2, pady=4)

        self.footer_lbl = ctk.CTkLabel(
            self.container,
            text=t("ov.footer"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.footer_lbl.pack(fill="x", padx=SPACE_2, pady=(4, SPACE_1))

        self.update_idletasks()
        _apply_noactivate_style(self)

    def refresh(
        self,
        profile: dict[str, Any],
        label_style: str = "xbox",
        opacity_pct: int = 95,
        position_key: str = "top_right",
        saved_coords: list[int] | None = None,
    ) -> None:
        """Rebuild overlay content, apply active theme colors, and position without stealing focus."""
        self.configure(fg_color=COLORS["panel"])
        self.container.configure(fg_color=COLORS["panel"], border_color=COLORS["border"])
        self.title_bar.configure(fg_color=COLORS["surface"])
        self.title_lbl.configure(
            text=profile.get("name", "PadKeyboard"),
            text_color=COLORS["text"],
        )
        self.footer_lbl.configure(text=t("ov.footer"), text_color=COLORS["text_muted"])

        alpha = max(0.7, min(1.0, opacity_pct / 100.0))
        try:
            self.attributes("-alpha", alpha)
        except Exception:
            pass

        for child in self.body_frame.winfo_children():
            child.destroy()

        if profile.get("mode") != "gamepad":
            ctk.CTkLabel(
                self.body_frame,
                text=normal_input_label(profile.get("normal_inputs", {"keyboard": True, "mouse": True})) + "\n" + t("normal.focus"),
                font=self.fonts["small"],
                text_color=COLORS["text"],
                justify="left",
                wraplength=260,
            ).pack(fill="x", pady=4)
        else:
            sections = build_overlay_sections(profile, label_style=label_style)
            total_rows = sum(len(rows) + 1 for _, rows in sections)
            use_two_cols = total_rows > 12

            if use_two_cols:
                cols_frame = ctk.CTkFrame(self.body_frame, fg_color="transparent")
                cols_frame.pack(fill="both", expand=True)
                col_left = ctk.CTkFrame(cols_frame, fg_color="transparent")
                col_left.pack(side="left", fill="both", expand=True, padx=(0, SPACE_2))
                col_right = ctk.CTkFrame(cols_frame, fg_color="transparent")
                col_right.pack(side="left", fill="both", expand=True)

                # Balance column heights by row weight (header + rows)
                left_secs: list[tuple[str, list[tuple[str, str]]]] = []
                right_secs: list[tuple[str, list[tuple[str, str]]]] = []
                left_weight = 0
                right_weight = 0
                for sec in sections:
                    w = len(sec[1]) + 2
                    if left_weight <= right_weight:
                        left_secs.append(sec)
                        left_weight += w
                    else:
                        right_secs.append(sec)
                        right_weight += w
                for col_widget, sec_slice in ((col_left, left_secs), (col_right, right_secs)):
                    self._render_sections(col_widget, sec_slice)
            else:
                self._render_sections(self.body_frame, sections)

        self._fit_and_place(position_key, saved_coords)
        _apply_noactivate_style(self)

    def _render_sections(
        self,
        parent: ctk.CTkFrame,
        sections: list[tuple[str, list[tuple[str, str]]]],
    ) -> None:
        for sec_title, rows in sections:
            ctk.CTkLabel(
                parent,
                text=sec_title.upper(),
                font=self.fonts["small"],
                text_color=COLORS["text_muted"],
                anchor="w",
            ).pack(fill="x", pady=(4, 1))
            for key_txt, desc in rows:
                row = ctk.CTkFrame(parent, fg_color="transparent")
                row.pack(fill="x", pady=0)
                ctk.CTkLabel(
                    row,
                    text=key_txt,
                    font=self.fonts["mono_key"],
                    text_color=COLORS["accent_text"],
                    anchor="w",
                    width=88,
                ).pack(side="left", padx=(0, SPACE_1))
                ctk.CTkLabel(
                    row,
                    text=desc,
                    font=self.fonts["small"],
                    text_color=COLORS["text"],
                    anchor="w",
                ).pack(side="left", fill="x", expand=True)

    def _fit_and_place(self, position_key: str, saved_coords: list[int] | None) -> None:
        self.update_idletasks()
        req_w = max(self.winfo_reqwidth(), 240)
        req_h = self.winfo_reqheight()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        margin = 16

        if saved_coords and len(saved_coords) == 2:
            x = max(0, min(int(saved_coords[0]), screen_w - req_w))
            y = max(0, min(int(saved_coords[1]), screen_h - req_h))
        else:
            if position_key == "top_left":
                x, y = margin, margin
            elif position_key == "bottom_left":
                x, y = margin, max(margin, screen_h - req_h - 48)
            elif position_key == "bottom_right":
                x, y = max(margin, screen_w - req_w - margin), max(margin, screen_h - req_h - 48)
            else:  # top_right
                x, y = max(margin, screen_w - req_w - margin), margin

        self.wm_geometry(f"{req_w}x{req_h}+{x}+{y}")

    def _start_drag(self, event: Any) -> None:
        self._drag_offset = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _on_drag(self, event: Any) -> None:
        nx = event.x_root - self._drag_offset[0]
        ny = event.y_root - self._drag_offset[1]
        self.wm_geometry(f"+{nx}+{ny}")

    def _end_drag(self, _event: Any) -> None:
        if self.on_position_saved:
            self.on_position_saved([self.winfo_x(), self.winfo_y()])
