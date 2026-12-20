"""Two-panel modal help guide dialog ('?') with live i18n support."""

from __future__ import annotations

from typing import Any, Callable

import customtkinter as ctk

from i18n import t
from theme import COLORS, CORNER_RADIUS, SPACE_1, SPACE_2, SPACE_3
from ui.dialogs import _fit_and_center_modal

HELP_SECTION_KEYS: list[tuple[str, str, tuple[str, ...]]] = [
    ("help.sec1.nav", "help.sec1.title", ("help.sec1.s1", "help.sec1.s2", "help.sec1.s3", "help.sec1.s4", "normal.focus")),
    ("help.sec2.nav", "help.sec2.title", ("help.sec2.s1", "help.sec2.s2", "help.sec2.s3", "help.sec2.s4")),
    ("help.sec3.nav", "help.sec3.title", ("help.sec3.s1", "help.sec3.s2", "help.sec3.s3", "help.sec3.s4")),
    ("help.sec4.nav", "help.sec4.title", ("help.sec4.s1", "help.sec4.s2", "help.sec4.s3", "help.sec4.s4")),
]


class HelpDialog(ctk.CTkToplevel):
    """Two-panel modal quick-start and troubleshooting guide."""

    def __init__(
        self,
        parent: Any,
        fonts: dict[str, tuple],
        on_acknowledge: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.fonts = fonts
        self._on_acknowledge = on_acknowledge
        self._nav_buttons: list[tuple[ctk.CTkButton, ctk.CTkFrame]] = []
        self._active_idx: int = 0

        self.title(t("help.win"))
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.transient(parent)
        self.grab_set()

        pad = SPACE_3
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=pad, pady=(SPACE_2, pad))

        self.ok_btn = ctk.CTkButton(
            btn_row,
            text=t("action.got_it"),
            width=120,
            height=36,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
            font=self.fonts["body_bold"],
            command=self._close,
        )
        self.ok_btn.pack(side="right")

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(side="top", fill="both", expand=True, padx=pad, pady=(pad, 0))

        self.nav_panel = ctk.CTkFrame(
            body,
            width=190,
            fg_color=COLORS["panel"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.nav_panel.pack(side="left", fill="y", padx=(0, SPACE_3))
        self.nav_panel.pack_propagate(False)

        self.nav_header_lbl = ctk.CTkLabel(
            self.nav_panel,
            text=t("help.sidebar"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.nav_header_lbl.pack(fill="x", padx=SPACE_2, pady=(SPACE_2, SPACE_1))

        for idx, (nav_key, _t_key, _step_keys) in enumerate(HELP_SECTION_KEYS):
            row = ctk.CTkFrame(self.nav_panel, fg_color="transparent", height=36)
            row.pack(fill="x", padx=SPACE_1, pady=2)
            row.pack_propagate(False)

            ind = ctk.CTkFrame(row, width=3, fg_color="transparent", corner_radius=2)
            ind.pack(side="left", fill="y", pady=6)

            btn = ctk.CTkButton(
                row,
                text=t(nav_key),
                anchor="w",
                height=34,
                corner_radius=CORNER_RADIUS,
                fg_color="transparent",
                hover_color=COLORS["surface_hover"],
                text_color=COLORS["text_muted"],
                font=self.fonts["body"],
                command=lambda i=idx: self._select_section(i),
            )
            btn.pack(side="left", fill="both", expand=True, padx=(4, 0))
            self._nav_buttons.append((btn, ind))

        self.content_panel = ctk.CTkFrame(body, fg_color="transparent", width=430, height=300)
        self.content_panel.pack(side="left", fill="both", expand=True)
        self.content_panel.pack_propagate(False)

        self.sec_title_lbl = ctk.CTkLabel(
            self.content_panel,
            text="",
            font=self.fonts["title"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.sec_title_lbl.pack(fill="x", pady=(4, SPACE_2))

        self.steps_frame = ctk.CTkFrame(self.content_panel, fg_color="transparent")
        self.steps_frame.pack(fill="both", expand=True)

        self._select_section(0)
        self._equalize_content_height()
        _fit_and_center_modal(self, parent, min_width=680)

    def refresh_texts_and_theme(self) -> None:
        self.title(t("help.win"))
        self.configure(fg_color=COLORS["background"])
        self.ok_btn.configure(
            text=t("action.got_it"),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
        )
        self.nav_panel.configure(fg_color=COLORS["panel"], border_color=COLORS["border"])
        self.nav_header_lbl.configure(text=t("help.sidebar"), text_color=COLORS["text_muted"])
        for idx, (nav_key, _t_key, _step_keys) in enumerate(HELP_SECTION_KEYS):
            self._nav_buttons[idx][0].configure(text=t(nav_key), hover_color=COLORS["surface_hover"])
        self.sec_title_lbl.configure(text_color=COLORS["text"])
        current = self._active_idx
        self._equalize_content_height(restore_idx=current)

    def _equalize_content_height(self, restore_idx: int = 0) -> None:
        """Measure all sections and set content_panel height to the longest section."""
        max_steps_h = 220
        for idx in range(len(HELP_SECTION_KEYS)):
            self._select_section(idx)
            self.update_idletasks()
            max_steps_h = max(max_steps_h, self.steps_frame.winfo_reqheight())
        title_h = max(36, self.sec_title_lbl.winfo_reqheight() + SPACE_2 + 8)
        self.content_panel.configure(height=max_steps_h + title_h + SPACE_2)
        self._select_section(restore_idx)

    def _select_section(self, idx: int) -> None:
        self._active_idx = idx
        for i, (btn, ind) in enumerate(self._nav_buttons):
            if i == idx:
                btn.configure(
                    fg_color=COLORS["surface_alt"],
                    text_color=COLORS["accent_text"],
                    font=self.fonts["body_bold"],
                )
                ind.configure(fg_color=COLORS["accent"])
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=COLORS["text_muted"],
                    font=self.fonts["body"],
                )
                ind.configure(fg_color="transparent")

        _nav_key, title_key, step_keys = HELP_SECTION_KEYS[idx]
        self.sec_title_lbl.configure(text=t(title_key))
        for child in self.steps_frame.winfo_children():
            child.destroy()

        body_fam = self.fonts["body"][0]
        for step_num, s_key in enumerate(step_keys, start=1):
            step_row = ctk.CTkFrame(self.steps_frame, fg_color="transparent")
            step_row.pack(fill="x", pady=(0, SPACE_2))
            step_row.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(
                step_row,
                text=f"{step_num}.",
                width=26,
                font=(body_fam, 14, "bold"),
                text_color=COLORS["accent_text"],
                anchor="nw",
            ).grid(row=0, column=0, sticky="nw", padx=(0, 8))

            ctk.CTkLabel(
                step_row,
                text=t(s_key),
                font=(body_fam, 14, "normal"),
                text_color=COLORS["text"],
                anchor="nw",
                justify="left",
                wraplength=390,
            ).grid(row=0, column=1, sticky="nw")

    def _close(self) -> None:
        if self._on_acknowledge:
            self._on_acknowledge()
        self.destroy()
