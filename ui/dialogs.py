"""Themed modal dialogs for custom game management and combo creation (i18n-aware)."""

from __future__ import annotations

import threading
from typing import Any, Callable

import customtkinter as ctk

from app_info import apply_window_icon
from core.config_manager import ConfigError, ConfigManager, format_key_display
from core.key_capture import record_key_combination
from i18n import t
from theme import COLORS, CORNER_RADIUS, SPACE_1, SPACE_2, SPACE_3
from ui.labels import format_button_name


def _fit_and_center_modal(win: ctk.CTkToplevel, parent: Any, min_width: int = 360) -> None:
    """Size modal from its requested content dimensions (DPI-safe) and center on screen/parent."""
    win.update_idletasks()
    scale = win._get_window_scaling() if hasattr(win, "_get_window_scaling") else 1.0
    req_w = max(win.winfo_reqwidth(), int(min_width * scale))
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    req_h = min(win.winfo_reqheight(), max(screen_h - 80, 320))
    win.wm_minsize(req_w, min(req_h, 320))
    px = parent.winfo_rootx() + max((parent.winfo_width() - req_w) // 2, 0)
    py = parent.winfo_rooty() + max((parent.winfo_height() - req_h) // 2, 0)
    px = max(min(px, screen_w - req_w - 16), 8)
    py = max(min(py, screen_h - req_h - 64), 8)
    win.wm_geometry(f"{req_w}x{req_h}+{px}+{py}")
    apply_window_icon(win)


class NewGameDialog(ctk.CTkToplevel):
    """Dialog to create a new custom game profile."""

    def __init__(
        self,
        parent: Any,
        cfg: ConfigManager,
        fonts: dict[str, tuple],
        on_created: Callable[[str], None],
        default_source_id: str | None = None,
        on_import: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.fonts = fonts
        self.on_created = on_created
        self._default_source_id = default_source_id
        self.on_import = on_import

        self.title(t("dlg.new_game_win"))
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.transient(parent)
        self.grab_set()

        self._build_ui()
        _fit_and_center_modal(self, parent, min_width=440)
        self.name_entry.focus_set()

    def _build_ui(self) -> None:
        pad = SPACE_3
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=pad, pady=(SPACE_2, pad))

        self.cancel_btn = ctk.CTkButton(
            btn_row,
            text=t("action.cancel"),
            width=100,
            height=36,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["body_bold"],
            command=self.destroy,
        )
        self.cancel_btn.pack(side="left")

        self.create_btn = ctk.CTkButton(
            btn_row,
            text=t("action.create_game"),
            width=128,
            height=36,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
            font=self.fonts["body_bold"],
            command=self._submit,
        )
        self.create_btn.pack(side="right")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(side="top", fill="both", expand=True, padx=pad, pady=(pad, 0))

        ctk.CTkLabel(
            content, text=t("dlg.new_game_title"), font=self.fonts["brand"], text_color=COLORS["text"], anchor="w"
        ).pack(fill="x", pady=(0, SPACE_2))

        if self.on_import:
            ctk.CTkButton(
                content, text=t("profile.import"), corner_radius=CORNER_RADIUS,
                fg_color=COLORS["surface"], hover_color=COLORS["surface_hover"],
                text_color=COLORS["text"], font=self.fonts["body_bold"],
                command=lambda: (self.destroy(), self.on_import()),
            ).pack(fill="x", pady=(0, SPACE_2))

        ctk.CTkLabel(
            content, text=t("dlg.game_name_lbl"), font=self.fonts["small"], text_color=COLORS["text_muted"], anchor="w"
        ).pack(fill="x")
        self.name_entry = ctk.CTkEntry(
            content,
            height=36,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["body"],
            placeholder_text=t("dlg.game_name_ph"),
        )
        self.name_entry.pack(fill="x", pady=(4, SPACE_2))

        ctk.CTkLabel(
            content, text=t("dlg.start_from"), font=self.fonts["small"], text_color=COLORS["text_muted"], anchor="w"
        ).pack(fill="x")

        self.source_var = ctk.StringVar(value="copy")
        copy_row = ctk.CTkFrame(content, fg_color="transparent")
        copy_row.pack(fill="x", pady=(6, 4))
        ctk.CTkRadioButton(
            copy_row,
            text=t("dlg.copy_from"),
            variable=self.source_var,
            value="copy",
            width=110,
            font=self.fonts["body"],
            text_color=COLORS["text"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._toggle_source_menu,
        ).pack(side="left")

        gamepad_profiles = [(pid, p.get("name", pid)) for pid, p in self.cfg.list_profiles() if p.get("mode") == "gamepad"]
        self._source_name_to_id = {name: pid for pid, name in gamepad_profiles}
        self._source_id_to_name = {pid: name for pid, name in gamepad_profiles}
        source_names = [name for _, name in gamepad_profiles]
        preferred_name = (
            self._source_id_to_name.get(self._default_source_id or "")
            or self._source_id_to_name.get("naruto")
            or (source_names[0] if source_names else "")
        )
        self.copy_var = ctk.StringVar(value=preferred_name)
        self.copy_menu = ctk.CTkOptionMenu(
            copy_row,
            values=source_names,
            variable=self.copy_var,
            height=30,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            button_color=COLORS["surface_hover"],
            button_hover_color=COLORS["border"],
            dropdown_fg_color=COLORS["surface"],
            dropdown_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            state="normal",
        )
        self.copy_menu.pack(side="right", fill="x", expand=True)

        ctk.CTkRadioButton(
            content,
            text=t("dlg.empty_profile"),
            variable=self.source_var,
            value="empty",
            font=self.fonts["body"],
            text_color=COLORS["text"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            command=self._toggle_source_menu,
        ).pack(fill="x", pady=(0, SPACE_2))

        ctk.CTkLabel(
            content, text=t("dlg.conn_mode"), font=self.fonts["small"], text_color=COLORS["text_muted"], anchor="w"
        ).pack(fill="x")

        self.conn_var = ctk.StringVar(value="gamepad_only")
        ctk.CTkRadioButton(
            content,
            text=t("dlg.conn_gamepad_only"),
            variable=self.conn_var,
            value="gamepad_only",
            font=self.fonts["small"],
            text_color=COLORS["text"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
        ).pack(fill="x", pady=(6, 4))
        ctk.CTkRadioButton(
            content,
            text=t("dlg.conn_standard"),
            variable=self.conn_var,
            value="standard",
            font=self.fonts["small"],
            text_color=COLORS["text"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
        ).pack(fill="x", pady=(0, SPACE_1))

        self.err_lbl = ctk.CTkLabel(
            content, text="", font=self.fonts["small"], text_color=COLORS["danger"], anchor="w", wraplength=390
        )
        self.err_lbl.pack(fill="x", pady=(4, 0))

    def _toggle_source_menu(self) -> None:
        self.copy_menu.configure(state="normal" if self.source_var.get() == "copy" else "disabled")

    def _submit(self) -> None:
        name = self.name_entry.get()
        src_id = self._source_name_to_id.get(self.copy_var.get()) if self.source_var.get() == "copy" else None
        try:
            new_id = self.cfg.create_custom_profile(
                name=name,
                source_profile_id=src_id,
                connection_mode=self.conn_var.get(),
            )
        except ConfigError as exc:
            self.err_lbl.configure(text=str(exc))
            _fit_and_center_modal(self, self.master, min_width=440)
            return
        self.destroy()
        self.on_created(new_id)


class RenameGameDialog(ctk.CTkToplevel):
    """Dialog to rename a custom game profile."""

    def __init__(
        self,
        parent: Any,
        cfg: ConfigManager,
        profile_id: str,
        fonts: dict[str, tuple],
        on_renamed: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.profile_id = profile_id
        self.fonts = fonts
        self.on_renamed = on_renamed

        self.title(t("dlg.rename_title"))
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.transient(parent)
        self.grab_set()

        pad = SPACE_3
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=pad, pady=(SPACE_2, pad))
        ctk.CTkButton(
            btn_row, text=t("action.cancel"), width=96, height=34, corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"], hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"], font=self.fonts["body_bold"], command=self.destroy,
        ).pack(side="left")
        ctk.CTkButton(
            btn_row, text=t("action.save"), width=104, height=34, corner_radius=CORNER_RADIUS,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=self.fonts["body_bold"], command=self._submit,
        ).pack(side="right")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(side="top", fill="both", expand=True, padx=pad, pady=(pad, 0))

        current_name = cfg.get_profile(profile_id).get("name", profile_id)
        ctk.CTkLabel(
            content, text=t("dlg.rename_title"), font=self.fonts["brand"], text_color=COLORS["text"], anchor="w"
        ).pack(fill="x", pady=(0, SPACE_1))

        self.name_entry = ctk.CTkEntry(
            content,
            height=36,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["body"],
        )
        self.name_entry.insert(0, current_name)
        self.name_entry.pack(fill="x", pady=(4, SPACE_1))

        self.err_lbl = ctk.CTkLabel(
            content, text="", font=self.fonts["small"], text_color=COLORS["danger"], anchor="w", wraplength=340
        )
        self.err_lbl.pack(fill="x")

        _fit_and_center_modal(self, parent, min_width=380)
        self.name_entry.focus_set()

    def _submit(self) -> None:
        try:
            self.cfg.rename_profile(self.profile_id, self.name_entry.get())
        except ConfigError as exc:
            self.err_lbl.configure(text=str(exc))
            _fit_and_center_modal(self, self.master, min_width=380)
            return
        self.destroy()
        self.on_renamed(self.profile_id)


class ConfirmDialog(ctk.CTkToplevel):
    """Simple themed confirmation dialog."""

    def __init__(
        self,
        parent: Any,
        title: str,
        message: str,
        confirm_text: str,
        fonts: dict[str, tuple],
        on_confirm: Callable[[], None],
        danger: bool = False,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.transient(parent)
        self.grab_set()

        pad = SPACE_3
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=pad, pady=(SPACE_2, pad))
        ctk.CTkButton(
            btn_row, text=t("action.cancel"), width=96, height=34, corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"], hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"], font=fonts["body_bold"], command=self.destroy,
        ).pack(side="left")

        btn_fg = COLORS["danger"] if danger else COLORS["accent"]
        btn_hover = COLORS["danger_hover"] if danger else COLORS["accent_hover"]
        ctk.CTkButton(
            btn_row, text=confirm_text, width=116, height=34, corner_radius=CORNER_RADIUS,
            fg_color=btn_fg, hover_color=btn_hover, text_color=COLORS["on_accent"],
            font=fonts["body_bold"], command=lambda: (self.destroy(), on_confirm()),
        ).pack(side="right")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(side="top", fill="both", expand=True, padx=pad, pady=(pad, 0))
        ctk.CTkLabel(
            content, text=title, font=fonts["brand"], text_color=COLORS["text"], anchor="w"
        ).pack(fill="x", pady=(0, SPACE_1))
        ctk.CTkLabel(
            content, text=message, font=fonts["body"], text_color=COLORS["text_muted"], anchor="w", wraplength=340, justify="left"
        ).pack(fill="x")

        _fit_and_center_modal(self, parent, min_width=390)


class AddComboDialog(ctk.CTkToplevel):
    """Dialog to add a multi-button combo to a custom game."""

    COMBO_BUTTONS = ("A", "B", "X", "Y", "LB", "RB", "LT", "RT", "LS", "RS")

    def __init__(
        self,
        parent: Any,
        fonts: dict[str, tuple],
        enqueue_ui: Callable[[Callable[[], None]], None],
        on_add: Callable[[str, list[str], str], None],
        label_style: str = "xbox",
    ) -> None:
        super().__init__(parent)
        self.fonts = fonts
        self._enqueue_ui = enqueue_ui
        self.on_add = on_add
        self.label_style = label_style
        self._captured_key: str = ""
        self._listening: bool = False

        self.title(t("dlg.add_combo_win"))
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.transient(parent)
        self.grab_set()

        pad = SPACE_3
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=pad, pady=(SPACE_2, pad))
        ctk.CTkButton(
            btn_row, text=t("action.cancel"), width=96, height=34, corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"], hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"], font=fonts["body_bold"], command=self.destroy,
        ).pack(side="left")
        ctk.CTkButton(
            btn_row, text=t("action.add"), width=104, height=34, corner_radius=CORNER_RADIUS,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"], font=fonts["body_bold"], command=self._submit,
        ).pack(side="right")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(side="top", fill="both", expand=True, padx=pad, pady=(pad, 0))

        ctk.CTkLabel(
            content, text=t("dlg.add_combo_title"), font=fonts["brand"], text_color=COLORS["text"], anchor="w"
        ).pack(fill="x", pady=(0, SPACE_2))

        ctk.CTkLabel(
            content, text=t("dlg.combo_name_lbl"), font=fonts["small"], text_color=COLORS["text_muted"], anchor="w"
        ).pack(fill="x")
        self.label_entry = ctk.CTkEntry(
            content, height=34, corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"], border_color=COLORS["border"],
            text_color=COLORS["text"], font=fonts["body"], placeholder_text=t("dlg.combo_name_ph"),
        )
        self.label_entry.pack(fill="x", pady=(4, SPACE_2))

        ctk.CTkLabel(
            content, text=t("dlg.combo_pick_lbl"), font=fonts["small"], text_color=COLORS["text_muted"], anchor="w"
        ).pack(fill="x")
        grid = ctk.CTkFrame(content, fg_color="transparent")
        grid.pack(fill="x", pady=(4, SPACE_2))
        self._vars: dict[str, ctk.BooleanVar] = {}
        for idx, bname in enumerate(self.COMBO_BUTTONS):
            var = ctk.BooleanVar(value=False)
            self._vars[bname] = var
            disp = format_button_name(bname, self.label_style)
            cb = ctk.CTkCheckBox(
                grid,
                text=disp,
                variable=var,
                width=92,
                font=fonts["body"],
                text_color=COLORS["text"],
                fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"],
                border_color=COLORS["border"],
                checkmark_color=COLORS["on_accent"],
            )
            cb.grid(row=idx // 4, column=idx % 4, sticky="w", pady=4, padx=4)

        key_row = ctk.CTkFrame(content, fg_color="transparent")
        key_row.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(
            key_row, text=t("dlg.combo_key_lbl"), font=fonts["body"], text_color=COLORS["text_muted"]
        ).pack(side="left")
        self.key_btn = ctk.CTkButton(
            key_row, text=t("dlg.combo_click_rec"), width=200, height=32, corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"], hover_color=COLORS["surface_hover"],
            border_width=1, border_color=COLORS["border"],
            text_color=COLORS["text"], font=fonts["mono_key"], command=self._capture_key,
        )
        self.key_btn.pack(side="right")

        ctk.CTkLabel(
            content,
            text=t("dlg.combo_hint"),
            font=fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
            wraplength=390,
            justify="left",
        ).pack(fill="x", pady=(2, 4))

        self.err_lbl = ctk.CTkLabel(content, text="", font=fonts["small"], text_color=COLORS["danger"], anchor="w", wraplength=390)
        self.err_lbl.pack(fill="x")

        _fit_and_center_modal(self, parent, min_width=440)

    def _capture_key(self) -> None:
        if self._listening:
            return
        self._listening = True
        self.err_lbl.configure(text="")
        self.key_btn.configure(text=t("map.hold_keys"), border_color=COLORS["accent"])

        def worker() -> None:
            expr, err = record_key_combination(
                is_active=lambda: self._listening,
                on_preview=lambda txt: self._enqueue_ui(lambda t_txt=txt: self._update_preview(t_txt)),
            )
            self._enqueue_ui(lambda: self._finish_key(expr, err))

        threading.Thread(target=worker, daemon=True, name="ComboKeyCapture").start()

    def _update_preview(self, text: str) -> None:
        if self._listening and self.winfo_exists():
            self.key_btn.configure(text=text)

    def _finish_key(self, captured: str | None, err: str | None) -> None:
        self._listening = False
        if not self.winfo_exists():
            return
        if err:
            self.err_lbl.configure(text=err)
        if captured:
            self._captured_key = captured
            self.key_btn.configure(text=format_key_display(captured), border_color=COLORS["border"])
        else:
            self.key_btn.configure(
                text=format_key_display(self._captured_key) if self._captured_key else t("dlg.combo_click_rec"),
                border_color=COLORS["border"],
            )

    def _submit(self) -> None:
        selected = [b for b, var in self._vars.items() if var.get()]
        if len(selected) < 2:
            self.err_lbl.configure(text=t("dlg.combo_err_buttons"))
            return
        if not self._captured_key:
            self.err_lbl.configure(text=t("dlg.combo_err_key"))
            return
        label = self.label_entry.get().strip() or " + ".join(selected)
        self.destroy()
        self.on_add(self._captured_key, selected, label)


class ErrorReportDialog(ctk.CTkToplevel):
    """Themed modal shown when an unhandled exception occurs."""

    def __init__(
        self,
        parent: Any,
        fonts: dict[str, tuple],
        log_display_path: str,
        summary: str,
        on_open_logs: Callable[[], None],
        on_copy_diag: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.title(t("err_dialog.title"))
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.transient(parent)
        self.grab_set()

        pad = SPACE_3
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=pad, pady=(SPACE_2, pad))

        ctk.CTkButton(
            btn_row,
            text=t("err_dialog.open_logs"),
            width=128,
            height=34,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=fonts["small"],
            command=on_open_logs,
        ).pack(side="left", padx=(0, SPACE_1))

        ctk.CTkButton(
            btn_row,
            text=t("err_dialog.copy_diag"),
            width=140,
            height=34,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=fonts["small"],
            command=on_copy_diag,
        ).pack(side="left")

        ctk.CTkButton(
            btn_row,
            text=t("action.got_it"),
            width=96,
            height=34,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
            font=fonts["body_bold"],
            command=self.destroy,
        ).pack(side="right")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(side="top", fill="both", expand=True, padx=pad, pady=(pad, 0))

        ctk.CTkLabel(
            content,
            text=t("err_dialog.heading"),
            font=fonts["body_bold"],
            text_color=COLORS["danger"],
            anchor="w",
        ).pack(fill="x", pady=(0, SPACE_1))

        ctk.CTkLabel(
            content,
            text=t("err_dialog.body", log_path=log_display_path, summary=summary),
            font=fonts["body"],
            text_color=COLORS["text"],
            anchor="w",
            justify="left",
            wraplength=420,
        ).pack(fill="x")

        _fit_and_center_modal(self, parent, min_width=460)
