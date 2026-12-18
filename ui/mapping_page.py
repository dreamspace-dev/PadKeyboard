"""Two-column (+ Function) click-to-bind key mapping page using keyboard.read_event."""

from __future__ import annotations

import threading
from typing import Any, Callable

import customtkinter as ctk

from core.config_manager import (
    MAX_LABEL_LENGTH,
    ConfigManager,
    format_key_display,
    normalize_keys,
)
from core.key_capture import record_key_combination
from i18n import resolve_label, t
from theme import COLORS, CORNER_RADIUS, SPACE_1, SPACE_2, SPACE_3
from ui.dialogs import AddComboDialog
from ui.labels import create_face_icon, format_button_list, format_button_row_label


class MappingPage(ctk.CTkFrame):
    """Displays and edits keyboard-to-gamepad bindings and Function labels for a profile."""

    def __init__(
        self,
        master: Any,
        config_manager: ConfigManager,
        fonts: dict[str, tuple],
        on_back: Callable[[], None],
        on_profile_changed: Callable[[str], None] | None = None,
        enqueue_ui: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        super().__init__(master, fg_color=COLORS["background"], corner_radius=0)
        self.cfg = config_manager
        self.fonts = fonts
        self.on_back = on_back
        self.on_profile_changed = on_profile_changed
        self._enqueue_ui = enqueue_ui or (lambda fn: self.after(0, fn))

        self.profile_id: str = ""
        self._listening: bool = False
        self._row_buttons: list[ctk.CTkButton] = []

        self._build_chrome()

    def _build_chrome(self) -> None:
        self.header = ctk.CTkFrame(self, fg_color="transparent")
        self.header.pack(fill="x", padx=SPACE_3, pady=(SPACE_3, SPACE_1))

        self.back_btn = ctk.CTkButton(
            self.header,
            text=t("action.back"),
            width=88,
            height=32,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["body_bold"],
            command=self._handle_back,
        )
        self.back_btn.pack(side="left")

        self.title_label = ctk.CTkLabel(
            self.header,
            text="",
            font=self.fonts["title"],
            text_color=COLORS["text"],
        )
        self.title_label.pack(side="left", padx=(SPACE_2, 0))

        self.hint_label = ctk.CTkLabel(
            self,
            text=t("map.hint"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=620,
        )
        self.hint_label.pack(fill="x", padx=SPACE_3, pady=(0, SPACE_1))

        self.conflict_frame = ctk.CTkFrame(
            self,
            fg_color=COLORS["warning_bg"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["warning"],
        )
        self.conflict_label = ctk.CTkLabel(
            self.conflict_frame,
            text="",
            font=self.fonts["small"],
            text_color=COLORS["warning"],
            anchor="w",
            justify="left",
            wraplength=600,
        )
        self.conflict_label.pack(fill="x", padx=SPACE_2, pady=SPACE_1)

        self.info_frame = ctk.CTkFrame(
            self,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.info_label = ctk.CTkLabel(
            self.info_frame,
            text="",
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=600,
        )
        self.info_label.pack(fill="x", padx=SPACE_2, pady=SPACE_1)

        self.col_head = ctk.CTkFrame(self, fg_color="transparent")
        self.col_head.pack(fill="x", padx=SPACE_3, pady=(4, 4))

        self.col_gp_lbl = ctk.CTkLabel(
            self.col_head,
            text=t("map.col_gamepad"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
            width=190,
        )
        self.col_gp_lbl.pack(side="left", padx=(SPACE_2, 0))

        self.col_fn_lbl = ctk.CTkLabel(
            self.col_head,
            text=t("map.col_function"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.col_fn_lbl.pack(side="left", padx=(SPACE_1, 0))

        self.col_kb_lbl = ctk.CTkLabel(
            self.col_head,
            text=t("map.col_keyboard"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="e",
        )
        self.col_kb_lbl.pack(side="right", padx=(0, SPACE_2))

        self.scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            scrollbar_button_color=COLORS["surface_hover"],
            scrollbar_button_hover_color=COLORS["border"],
        )
        self.scroll.pack(fill="both", expand=True, padx=SPACE_3, pady=(0, SPACE_3))

    def apply_theme_and_texts(self) -> None:
        """Re-apply active theme colors and language without restarting."""
        self.configure(fg_color=COLORS["background"])
        self.back_btn.configure(
            text=t("action.back"),
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
        )
        self.title_label.configure(text_color=COLORS["text"])
        self.hint_label.configure(text=t("map.hint"), text_color=COLORS["text_muted"])
        self.conflict_frame.configure(fg_color=COLORS["warning_bg"], border_color=COLORS["warning"])
        self.conflict_label.configure(text_color=COLORS["warning"])
        self.info_frame.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.info_label.configure(text_color=COLORS["text_muted"])
        self.col_gp_lbl.configure(text=t("map.col_gamepad"), text_color=COLORS["text_muted"])
        self.col_fn_lbl.configure(text=t("map.col_function"), text_color=COLORS["text_muted"])
        self.col_kb_lbl.configure(text=t("map.col_keyboard"), text_color=COLORS["text_muted"])
        self.scroll.configure(
            fg_color=COLORS["surface"],
            scrollbar_button_color=COLORS["surface_hover"],
            scrollbar_button_hover_color=COLORS["border"],
        )
        if self.profile_id:
            self.load_profile(self.profile_id)

    def load_profile(self, profile_id: str) -> None:
        """Populate the mapping table for the given profile."""
        self.profile_id = profile_id
        self._listening = False
        profile = self.cfg.get_profile(profile_id)
        label_style = self.cfg.data.get("label_style", "xbox")
        labels_map: dict[str, str] = profile.get("labels", {}) or {}
        self.title_label.configure(text=t("map.title", name=profile.get("name", profile_id)))

        for child in self.scroll.winfo_children():
            child.destroy()
        self._row_buttons.clear()

        self._refresh_banners()

        # 1. Buttons & D-pad
        buttons = profile.get("buttons", {})
        if buttons:
            self._add_section_header(t("map.sec_buttons"))
            for btn_name, keys in buttons.items():
                label = format_button_row_label(btn_name, label_style)
                raw_fn = labels_map.get(btn_name, "")
                disp_fn = resolve_label(raw_fn)
                self._add_editable_row(
                    label=label,
                    keys=normalize_keys(keys),
                    on_save=lambda new_key, b=btn_name: self._save_button_key(b, new_key),
                    icon_btn=btn_name if btn_name in ("A", "B", "X", "Y") else None,
                    label_style=label_style,
                    fn_value=disp_fn,
                    on_save_fn=lambda val, b=btn_name, orig_raw=raw_fn, orig_disp=disp_fn: self._save_label(
                        b, val, orig_raw, orig_disp
                    ),
                )

        # 2. Left stick
        left_stick = profile.get("left_stick", {})
        if left_stick:
            raw_ls = labels_map.get("left_stick", "")
            disp_ls = resolve_label(raw_ls)
            self._add_section_header(
                t("map.sec_left_stick"),
                fn_value=disp_ls,
                on_save_fn=lambda val, r=raw_ls, d=disp_ls: self._save_label("left_stick", val, r, d),
            )
            for direction in ("up", "down", "left", "right"):
                if direction in left_stick:
                    self._add_editable_row(
                        label=t("map.stick_left_dir", dir=t(f"map.dir_{direction}")),
                        keys=normalize_keys(left_stick[direction]),
                        on_save=lambda new_key, d=direction: self._save_stick_key("left_stick", d, new_key),
                    )

        # 3. Right stick
        right_stick = profile.get("right_stick", {})
        if right_stick:
            raw_rs = labels_map.get("right_stick", "")
            disp_rs = resolve_label(raw_rs)
            self._add_section_header(
                t("map.sec_right_stick"),
                fn_value=disp_rs,
                on_save_fn=lambda val, r=raw_rs, d=disp_rs: self._save_label("right_stick", val, r, d),
            )
            for direction in ("up", "down", "left", "right"):
                if direction in right_stick:
                    self._add_editable_row(
                        label=t("map.stick_right_dir", dir=t(f"map.dir_{direction}")),
                        keys=normalize_keys(right_stick[direction]),
                        on_save=lambda new_key, d=direction: self._save_stick_key("right_stick", d, new_key),
                    )

        # 4. Combos
        is_custom = self.cfg.is_custom_profile(profile_id)
        combos = profile.get("combos", [])
        if combos or is_custom:
            self._add_section_header(t("map.sec_combos"))
            for idx, combo in enumerate(combos):
                btn_txt = format_button_list(combo.get("buttons", []), label_style)
                combo_lbl = resolve_label(combo.get("label")) or btn_txt
                lbl = f"{combo_lbl} ({btn_txt})"
                self._add_editable_row(
                    label=lbl,
                    keys=normalize_keys(combo.get("key")),
                    on_save=lambda new_key, i=idx: self._save_combo_key(i, new_key),
                    on_delete=(lambda i=idx: self._delete_combo(i)) if is_custom else None,
                )
            if is_custom:
                add_btn = ctk.CTkButton(
                    self.scroll,
                    text=t("map.add_combo"),
                    height=32,
                    corner_radius=CORNER_RADIUS,
                    fg_color=COLORS["surface_alt"],
                    hover_color=COLORS["surface_hover"],
                    border_width=1,
                    border_color=COLORS["border"],
                    text_color=COLORS["text"],
                    font=self.fonts["small"],
                    command=self._open_add_combo,
                )
                add_btn.pack(anchor="w", padx=SPACE_1, pady=(SPACE_1, SPACE_1))

        # 5. Macros (read-only)
        macros = profile.get("macros", [])
        if macros and not is_custom:
            self._add_section_header(t("map.sec_macros"))
            for macro in macros:
                steps_desc = " -> ".join(
                    format_button_list(s["buttons"], label_style) if s["buttons"] else t("map.pause_sec", sec=s["duration"])
                    for s in macro.get("steps", [])
                )
                m_lbl = resolve_label(macro.get("label")) or "Macro"
                self._add_readonly_row(
                    label=f"{m_lbl} ({steps_desc})",
                    key_text=format_key_display(str(macro.get("key", ""))),
                )

    def _add_section_header(
        self,
        title: str,
        fn_value: str | None = None,
        on_save_fn: Callable[[str], None] | None = None,
    ) -> None:
        sec = ctk.CTkFrame(self.scroll, fg_color="transparent")
        sec.pack(fill="x", padx=SPACE_2, pady=(SPACE_2, 4))
        ctk.CTkLabel(
            sec,
            text=title.upper(),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
            width=182,
        ).pack(side="left")

        if on_save_fn is not None:
            entry = ctk.CTkEntry(
                sec,
                width=190,
                height=26,
                corner_radius=CORNER_RADIUS,
                fg_color=COLORS["background"],
                border_color=COLORS["border"],
                text_color=COLORS["text"],
                font=self.fonts["small"],
                placeholder_text=t("map.fn_stick_placeholder"),
            )
            if fn_value:
                entry.insert(0, fn_value)
            entry.pack(side="left")
            entry.bind("<FocusOut>", lambda _e, ent=entry, cb=on_save_fn: cb(ent.get()))
            entry.bind("<Return>", lambda _e, ent=entry, cb=on_save_fn: cb(ent.get()))

    def _add_editable_row(
        self,
        label: str,
        keys: list[str],
        on_save: Callable[[str], None],
        on_delete: Callable[[], None] | None = None,
        icon_btn: str | None = None,
        label_style: str = "xbox",
        fn_value: str | None = None,
        on_save_fn: Callable[[str], None] | None = None,
    ) -> None:
        row = ctk.CTkFrame(
            self.scroll,
            fg_color=COLORS["surface_alt"],
            corner_radius=CORNER_RADIUS,
            height=40,
        )
        row.pack(fill="x", padx=SPACE_1, pady=3)
        row.pack_propagate(False)

        left_box = ctk.CTkFrame(row, fg_color="transparent", width=186)
        left_box.pack(side="left", fill="y", padx=(SPACE_2, 4))
        left_box.pack_propagate(False)

        if icon_btn:
            icon = create_face_icon(left_box, icon_btn, label_style, bg=COLORS["surface_alt"], size=16)
            if icon is not None:
                icon.pack(side="left", pady=12, padx=(0, 6))

        ctk.CTkLabel(
            left_box,
            text=label,
            font=self.fonts["body"],
            text_color=COLORS["text"],
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        if on_save_fn is not None:
            fn_entry = ctk.CTkEntry(
                row,
                width=180,
                height=28,
                corner_radius=CORNER_RADIUS,
                fg_color=COLORS["background"],
                border_color=COLORS["border"],
                text_color=COLORS["text"],
                font=self.fonts["small"],
                placeholder_text=t("map.fn_placeholder"),
            )
            if fn_value:
                fn_entry.insert(0, fn_value)
            fn_entry.pack(side="left", padx=(0, SPACE_1))
            fn_entry.bind("<FocusOut>", lambda _e, ent=fn_entry, cb=on_save_fn: cb(ent.get()))
            fn_entry.bind("<Return>", lambda _e, ent=fn_entry, cb=on_save_fn: cb(ent.get()))

        if on_delete is not None:
            ctk.CTkButton(
                row,
                text=t("action.delete"),
                width=60,
                height=28,
                corner_radius=CORNER_RADIUS,
                fg_color=COLORS["background"],
                hover_color=COLORS["danger"],
                border_width=1,
                border_color=COLORS["border"],
                text_color=COLORS["text_muted"],
                font=self.fonts["small"],
                command=on_delete,
            ).pack(side="right", padx=(0, SPACE_1))

        key_display = ", ".join(format_key_display(k) for k in keys) if keys else "—"
        key_btn = ctk.CTkButton(
            row,
            text=key_display,
            width=168,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["background"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["mono_key"],
        )
        key_btn.configure(command=lambda b=key_btn, d=key_display, cb=on_save: self._start_capture(b, d, cb))
        key_btn.pack(side="right", padx=(0, SPACE_1))
        self._row_buttons.append(key_btn)

    def _add_readonly_row(self, label: str, key_text: str) -> None:
        row = ctk.CTkFrame(
            self.scroll,
            fg_color=COLORS["surface_alt"],
            corner_radius=CORNER_RADIUS,
            height=40,
        )
        row.pack(fill="x", padx=SPACE_1, pady=3)
        row.pack_propagate(False)

        ctk.CTkLabel(
            row,
            text=label,
            font=self.fonts["body"],
            text_color=COLORS["text_muted"],
            anchor="w",
        ).pack(side="left", padx=SPACE_2)

        badge = ctk.CTkLabel(
            row,
            text=key_text or "—",
            width=168,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["background"],
            text_color=COLORS["text_muted"],
            font=self.fonts["mono_key"],
        )
        badge.pack(side="right", padx=SPACE_1)

    def _start_capture(
        self,
        btn: ctk.CTkButton,
        previous_text: str,
        on_save: Callable[[str], None],
    ) -> None:
        """Capture 1-3 simultaneously held keys using `keyboard.read_event`."""
        if self._listening:
            return
        self._listening = True
        btn.configure(
            text=t("map.hold_keys"),
            border_color=COLORS["accent"],
            text_color=COLORS["accent_text"],
        )

        def worker() -> None:
            expr, err = record_key_combination(
                is_active=lambda: self._listening,
                on_preview=lambda txt: self._enqueue_ui(lambda t_txt=txt: self._update_capture_preview(btn, t_txt)),
            )
            self._enqueue_ui(lambda: self._finish_capture(btn, previous_text, expr, err, on_save))

        threading.Thread(target=worker, daemon=True, name="KeyCapture").start()

    def _update_capture_preview(self, btn: ctk.CTkButton, text: str) -> None:
        if self._listening and btn.winfo_exists():
            btn.configure(text=text)

    def _finish_capture(
        self,
        btn: ctk.CTkButton,
        previous_text: str,
        captured: str | None,
        err: str | None,
        on_save: Callable[[str], None],
    ) -> None:
        self._listening = False
        if not btn.winfo_exists():
            return

        if err:
            btn.configure(text=previous_text, border_color=COLORS["border"], text_color=COLORS["text"])
            self.conflict_label.configure(text=err)
            self.conflict_frame.pack(fill="x", padx=SPACE_3, pady=(0, 4), after=self.hint_label)
            return

        if captured is None:
            btn.configure(
                text=previous_text,
                border_color=COLORS["border"],
                text_color=COLORS["text"],
            )
            return

        on_save(captured)
        self.load_profile(self.profile_id)
        if self.on_profile_changed:
            self.on_profile_changed(self.profile_id)

    def _save_label(self, key: str, raw_val: str, orig_raw: str, orig_disp: str) -> None:
        clean = raw_val.strip()[:MAX_LABEL_LENGTH]
        if orig_raw.startswith("@") and clean == orig_disp:
            return
        profile = self.cfg.get_profile(self.profile_id)
        labels = profile.setdefault("labels", {})
        if clean:
            if labels.get(key) == clean:
                return
            labels[key] = clean
        else:
            if key not in labels:
                return
            labels.pop(key, None)
        self.cfg.update_profile(self.profile_id, profile)
        if self.on_profile_changed:
            self.on_profile_changed(self.profile_id)

    def _save_button_key(self, btn_name: str, new_key: str) -> None:
        profile = self.cfg.get_profile(self.profile_id)
        profile.setdefault("buttons", {})[btn_name] = [new_key]
        self.cfg.update_profile(self.profile_id, profile)

    def _save_stick_key(self, stick_name: str, direction: str, new_key: str) -> None:
        profile = self.cfg.get_profile(self.profile_id)
        profile.setdefault(stick_name, {})[direction] = [new_key]
        self.cfg.update_profile(self.profile_id, profile)

    def _save_combo_key(self, idx: int, new_key: str) -> None:
        profile = self.cfg.get_profile(self.profile_id)
        combos = profile.get("combos", [])
        if 0 <= idx < len(combos):
            combos[idx]["key"] = new_key
            self.cfg.update_profile(self.profile_id, profile)

    def _open_add_combo(self) -> None:
        AddComboDialog(
            self.winfo_toplevel(),
            fonts=self.fonts,
            enqueue_ui=self._enqueue_ui,
            on_add=self._add_combo,
            label_style=self.cfg.data.get("label_style", "xbox"),
        )

    def _add_combo(self, key: str, buttons: list[str], label: str) -> None:
        profile = self.cfg.get_profile(self.profile_id)
        profile.setdefault("combos", []).append({"key": key, "buttons": buttons, "label": label})
        self.cfg.update_profile(self.profile_id, profile)
        self.load_profile(self.profile_id)
        if self.on_profile_changed:
            self.on_profile_changed(self.profile_id)

    def _delete_combo(self, idx: int) -> None:
        profile = self.cfg.get_profile(self.profile_id)
        combos = profile.get("combos", [])
        if 0 <= idx < len(combos):
            del combos[idx]
            self.cfg.update_profile(self.profile_id, profile)
            self.load_profile(self.profile_id)
            if self.on_profile_changed:
                self.on_profile_changed(self.profile_id)

    def _refresh_banners(self) -> None:
        conflicts = self.cfg.find_conflicts(self.profile_id)
        if conflicts:
            parts = [
                t("map.conflict_item", key=format_key_display(k), targets=", ".join(v))
                for k, v in conflicts.items()
            ]
            self.conflict_label.configure(text=t("map.conflict_prefix") + "; ".join(parts))
            self.conflict_frame.pack(fill="x", padx=SPACE_3, pady=(0, 4), after=self.hint_label)
        else:
            self.conflict_frame.pack_forget()

        overlaps = self.cfg.find_combo_overlaps(self.profile_id)
        if overlaps:
            self.info_label.configure(text=t("map.overlap_prefix") + " | ".join(overlaps))
            self.info_frame.pack(fill="x", padx=SPACE_3, pady=(0, 4), after=self.hint_label)
        else:
            self.info_frame.pack_forget()

    def _handle_back(self) -> None:
        self._listening = False
        self.on_back()
