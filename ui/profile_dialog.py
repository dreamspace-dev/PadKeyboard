"""Import a portable profile and review it before saving."""

from __future__ import annotations

import json
from tkinter import filedialog
from typing import Any, Callable

import customtkinter as ctk

from core.config_manager import ConfigError, ConfigManager, STANDARD_BUTTONS, count_mapped_keys
from core.profile_transfer import import_profile, parse_profile, read_profile_file, suggested_name
from i18n import TRANSLATIONS, t
from theme import COLORS, CONTENT_WRAP_WIDTH, CORNER_RADIUS, SPACE_1, SPACE_2, SPACE_3
from ui.dialogs import _fit_and_center_modal


def ai_prompt() -> str:
    example = {"format": "padkeyboard-profile", "format_version": 1, "name": "Example Game",
               "connection": "gamepad_only", "buttons": {"A": ["k"], "B": ["shift+j"], "LS": ["c"], "RS": ["v"]},
               "left_stick": {"up": ["w"], "down": ["s"], "left": ["a"], "right": ["d"]},
               "right_stick": {}, "combos": [{"key": "u", "buttons": ["LB", "Y"], "label": "Action"}],
               "labels": {"A": "Jump", "LS": "Sprint"},
               "macros": [{"key": "m", "label": "Sequence", "steps": [
                   {"duration": 0.12, "buttons": ["A", "LS"]},
                   {"duration": 0.2, "buttons": []},
                   {"duration": 0.12, "buttons": ["RS"]}]}]}
    return TRANSLATIONS["en"]["profile.ai_prompt"].format(
        buttons=", ".join(STANDARD_BUTTONS), example=json.dumps(example, indent=2))


class ImportProfileDialog(ctk.CTkToplevel):
    def __init__(self, parent: Any, cfg: ConfigManager, fonts: dict, on_imported: Callable[[str], None]):
        super().__init__(parent)
        self.cfg, self.fonts, self.on_imported = cfg, fonts, on_imported
        self.profile = None
        self.title(t("profile.import_title"))
        self.configure(fg_color=COLORS["background"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=SPACE_3, pady=SPACE_3)
        self._input()

    def _button(self, parent, text, command, primary=False):
        return ctk.CTkButton(parent, text=text, command=command, corner_radius=CORNER_RADIUS,
                             fg_color=COLORS["accent"] if primary else COLORS["surface"],
                             hover_color=COLORS["accent_hover"] if primary else COLORS["surface_hover"],
                             text_color=COLORS["on_accent"] if primary else COLORS["text"],
                             font=self.fonts["body_bold"])

    def _label(self, text, role="body", color="text"):
        widget = ctk.CTkLabel(self.body, text=text, font=self.fonts[role], text_color=COLORS[color],
                              anchor="w", justify="left", wraplength=CONTENT_WRAP_WIDTH)
        widget.pack(fill="x", pady=(0, SPACE_1))
        return widget

    def _clear(self):
        for child in self.body.winfo_children():
            child.destroy()

    def _input(self):
        self._clear()
        self._label(t("profile.import_title"), "brand")
        self._label(t("profile.hint"), "small", "text_muted")
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x", pady=(0, SPACE_1))
        self._button(row, t("profile.choose_file"), self._choose).pack(side="left")
        self._button(row, t("profile.copy_prompt"), self._copy).pack(side="right")
        self._label(t("profile.paste"), "small", "text_muted")
        self.editor = ctk.CTkTextbox(self.body, height=SPACE_3 * 6, corner_radius=CORNER_RADIUS,
                                     fg_color=COLORS["surface"], text_color=COLORS["text"],
                                     font=self.fonts["mono_key"])
        self.editor.pack(fill="both", expand=True, pady=(0, SPACE_1))
        self.message = self._label("", "small", "danger")
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x", pady=(SPACE_1, 0))
        self._button(row, t("action.cancel"), self.destroy).pack(side="left")
        self._button(row, t("profile.preview"), self._paste, True).pack(side="right")
        _fit_and_center_modal(self, self.master, min_width=CONTENT_WRAP_WIDTH)

    def _copy(self):
        self.clipboard_clear()
        self.clipboard_append(ai_prompt())
        self.message.configure(text=t("profile.prompt_copied"), text_color=COLORS["text_muted"])

    def _choose(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[(t("profile.file_type"), "*.json")])
        if path:
            try:
                self._review(read_profile_file(path))
            except ConfigError as exc:
                self.message.configure(text=str(exc), text_color=COLORS["danger"])

    def _paste(self):
        try:
            self._review(parse_profile(self.editor.get("1.0", "end-1c")))
        except ConfigError as exc:
            self.message.configure(text=str(exc), text_color=COLORS["danger"])

    def _review(self, profile):
        self.profile = profile
        self._clear()
        self._label(t("profile.preview_title"), "brand")
        self._label(t("profile.name"), "small", "text_muted")
        self.name = ctk.CTkEntry(self.body, corner_radius=CORNER_RADIUS, fg_color=COLORS["surface"],
                                border_color=COLORS["border"], text_color=COLORS["text"], font=self.fonts["body"])
        self.name.pack(fill="x", pady=(0, SPACE_1))
        self.name.insert(0, suggested_name(profile["name"], self.cfg._existing_names()))
        self._label(t("profile.summary", count=count_mapped_keys(profile)))
        if profile.get("macros"):
            self._label(t("profile.macro_summary", count=len(profile["macros"])))
        conflicts = self.cfg.find_conflicts(profile)
        if conflicts:
            self._label(t("profile.conflicts"), "body_bold", "warning")
            details = ctk.CTkTextbox(self.body, height=SPACE_3 * 4, corner_radius=CORNER_RADIUS,
                                     fg_color=COLORS["surface"], text_color=COLORS["warning"],
                                     font=self.fonts["small"], wrap="word")
            details.pack(fill="x", pady=(0, SPACE_1))
            details.insert("1.0", "\n".join(
                t("map.conflict_item", key=key, targets=", ".join(targets))
                for key, targets in conflicts.items()))
            details.configure(state="disabled")
        else:
            self._label(t("profile.no_warnings"), "small", "text_muted")
        self.message = self._label("", "small", "danger")
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x", pady=(SPACE_2, 0))
        self._button(row, t("action.cancel"), self.destroy).pack(side="left")
        self._button(row, t("profile.confirm"), self._save, True).pack(side="right")
        _fit_and_center_modal(self, self.master, min_width=CONTENT_WRAP_WIDTH)

    def _save(self):
        try:
            pid = import_profile(self.cfg, self.profile, self.name.get())
        except ConfigError as exc:
            self.message.configure(text=str(exc))
            return
        self.destroy()
        self.on_imported(pid)
