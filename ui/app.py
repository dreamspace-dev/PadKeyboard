"""Main CustomTkinter application window for PadKeyboard."""

from __future__ import annotations

import os
import queue
import threading
import time
from typing import Any, Callable

import customtkinter as ctk
import keyboard

from app_info import apply_window_icon
from core.config_manager import ConfigError, ConfigManager, has_any_mapping
from core.gamepad_engine import GamepadEngine, GamepadEngineError
from core.logger import (
    get_log_dir,
    get_log_file_path,
    get_logger,
    handle_unhandled_exception,
    install_exception_hooks,
    log_app_stop,
    log_error,
    sanitize_log_text,
)
from core.scrcpy_manager import DeviceInfo, ScrcpyError, ScrcpyManager, build_scrcpy_args, normal_inputs_valid
from i18n import set_language, t, normal_input_label
from theme import (
    COLORS,
    CORNER_RADIUS,
    PILL_RADIUS,
    SIDEBAR_WIDTH,
    SPACE_1,
    SPACE_2,
    SPACE_3,
    SPACE_4,
    CONTENT_WRAP_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    apply_theme,
    get_fonts,
)
from ui.about_page import AboutPage
from ui.dialogs import ConfirmDialog, ErrorReportDialog, NewGameDialog, RenameGameDialog
from ui.profile_dialog import ImportProfileDialog
from core.profile_transfer import export_profile
from tkinter import TclError, filedialog
from pathlib import Path
from ui.help_dialog import HelpDialog
from ui.home_page import HomePage
from ui.mapping_page import MappingPage
from ui.motion import MotionController, lerp_hex
from ui.overlay import OverlayWindow
from ui.settings_page import SettingsPage
from ui.widgets import AnimatedSwitch


def _disable_keyboard_activation(widget: Any) -> None:
    """Prevent Enter or Space from triggering a GUI button."""
    for target in (widget, getattr(widget, "_canvas", None), getattr(widget, "_text_label", None)):
        if target is not None:
            try:
                target.configure(takefocus=0)
            except Exception:
                pass
            try:
                target.bind("<Return>", lambda _e: "break")
                target.bind("<space>", lambda _e: "break")
            except Exception:
                pass


class PadKeyboardApp(ctk.CTk):
    """Fixed-size 900x560 desktop window for PadKeyboard."""

    def __init__(
        self,
        config_manager: ConfigManager | None = None,
        scrcpy_manager: ScrcpyManager | None = None,
        startup_delay: float = 3.0,
        auto_probe_adb: bool = True,
        auto_show_help: bool = True,
    ) -> None:
        super().__init__()
        self.cfg = config_manager or ConfigManager()
        set_language(self.cfg.data.get("language", "en"))
        resolved_theme = apply_theme(self.cfg.data.get("theme_mode", "auto"))
        ctk.set_appearance_mode(resolved_theme)

        self.engine = GamepadEngine()
        self.scrcpy = scrcpy_manager or ScrcpyManager()
        self.startup_delay = startup_delay
        self.fonts = get_fonts()
        self.motion = MotionController(app_enabled=bool(self.cfg.data.get("animations_enabled", True)))

        self.selected_profile_id: str = self.cfg.get_active_profile_id()
        self._active_nav: str = "home"  # "home" | "profile" | "mapping" | "settings" | "about"
        self._controller_active: bool = False
        self._active_mode: str | None = None
        self._connecting: bool = False
        self._pulse_phase: int = 0
        self._pulse_after_id: str | None = None
        self._connect_cancel = threading.Event()
        self._session_lock = threading.Lock()
        self._uhid_hotkey_handle: Any = None
        self._f11_hotkey_handle: Any = None
        self._overlay: OverlayWindow | None = None
        self._overlay_visible: bool = False
        self._help_dialog: HelpDialog | None = None
        self._more_menu_win: ctk.CTkToplevel | None = None
        self._device_info: DeviceInfo | None = None
        self._closing: bool = False
        self._poll_after_id: str | None = None
        self._probe_after_id: str | None = None
        self._help_after_id: str | None = None
        self._theme_after_id: str | None = None
        self._ui_queue: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._sidebar_items: dict[str, tuple[ctk.CTkButton, ctk.CTkFrame]] = {}
        self._sidebar_section_labels: list[ctk.CTkLabel] = []

        self.title("PadKeyboard")
        apply_window_icon(self)
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.bind("<Return>", lambda _e: "break")
        self.bind("<space>", lambda _e: "break")

        get_logger()
        install_exception_hooks(
            on_clean_stop=self._emergency_stop_controller,
            on_unhandled_ui=lambda summary: self.enqueue_ui(
                lambda s=summary: self._show_unhandled_error_dialog(s)
            ),
        )

        self._build_layout()
        self._show_home_page(animate=True)
        if self.cfg.recovery_message:
            self._show_error(self.cfg.recovery_message)
        self._poll_after_id = self.after(20, self._poll_ui_queue)
        if auto_probe_adb:
            self._probe_after_id = self.after(250, self._probe_device_async)
        if auto_show_help and not self.cfg.data.get("help_seen", False):
            self._help_after_id = self.after(350, self._open_help_dialog)

    def _quality_labels(self) -> dict[str, str]:
        return {
            "rendah": t("quality.rendah"),
            "sedang": t("quality.sedang"),
            "tinggi": t("quality.tinggi"),
            "hemat": t("quality.hemat"),
        }

    def _profile_description(self, profile_id: str) -> str:
        key = f"desc.{profile_id}"
        val = t(key)
        if val != key:
            return val
        return t("desc.custom_default") if self.cfg.is_custom_profile(profile_id) else ""

    def _build_layout(self) -> None:
        self.sidebar = ctk.CTkFrame(
            self,
            width=SIDEBAR_WIDTH,
            fg_color=COLORS["panel"],
            corner_radius=0,
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.brand_lbl = ctk.CTkLabel(
            self.sidebar,
            text="PadKeyboard",
            font=self.fonts["brand"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.brand_lbl.pack(fill="x", padx=SPACE_3, pady=(SPACE_3, SPACE_2))

        # Home nav item at top of sidebar
        home_row = ctk.CTkFrame(self.sidebar, fg_color="transparent", height=36)
        home_row.pack(fill="x", padx=SPACE_2, pady=(0, SPACE_1))
        home_row.pack_propagate(False)
        self.home_ind = ctk.CTkFrame(home_row, width=3, fg_color="transparent", corner_radius=2)
        self.home_ind.pack(side="left", fill="y", pady=6)
        self.home_nav_btn = ctk.CTkButton(
            home_row,
            text=t("nav.home"),
            anchor="w",
            height=36,
            corner_radius=CORNER_RADIUS,
            fg_color="transparent",
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["text_muted"],
            font=self.fonts["body"],
            command=lambda: self._show_home_page(animate=True),
        )
        self.home_nav_btn.pack(side="left", fill="both", expand=True, padx=(4, 0))
        _disable_keyboard_activation(self.home_nav_btn)

        self.sec_games_lbl = self._add_sidebar_section(t("nav.games"))
        self.game_list_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.game_list_frame.pack(fill="x")

        self.new_game_btn = ctk.CTkButton(
            self.sidebar,
            text=t("nav.new_game"),
            anchor="w",
            height=32,
            corner_radius=CORNER_RADIUS,
            fg_color="transparent",
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["accent_text"],
            font=self.fonts["body_bold"],
            command=self._open_new_game_dialog,
        )
        self.new_game_btn.pack(fill="x", padx=SPACE_2, pady=(4, 0))
        _disable_keyboard_activation(self.new_game_btn)

        self.sidebar_sep = ctk.CTkFrame(self.sidebar, height=1, fg_color=COLORS["border"])
        self.sidebar_sep.pack(fill="x", padx=SPACE_2, pady=SPACE_2)

        self.sec_modes_lbl = self._add_sidebar_section(t("nav.modes"))
        self.mode_list_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.mode_list_frame.pack(fill="x")

        self._rebuild_sidebar_lists()

        self.sidebar_float_ind = ctk.CTkFrame(
            self.sidebar, width=3, height=24, corner_radius=2, fg_color=COLORS["accent"]
        )
        self._float_ind_y: int | None = None

        sidebar_bottom = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        sidebar_bottom.pack(side="bottom", fill="x", padx=SPACE_2, pady=SPACE_2, before=self.brand_lbl)

        self.settings_btn = ctk.CTkButton(
            sidebar_bottom,
            text=t("nav.settings"),
            anchor="center",
            width=84,
            height=32,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._open_settings_page,
        )
        self.settings_btn.pack(side="left", padx=(0, 4))
        _disable_keyboard_activation(self.settings_btn)

        self.about_btn = ctk.CTkButton(
            sidebar_bottom,
            text=t("nav.about"),
            anchor="center",
            width=64,
            height=32,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._open_about_page,
        )
        self.about_btn.pack(side="left", padx=(0, 4))
        _disable_keyboard_activation(self.about_btn)

        self.help_btn = ctk.CTkButton(
            sidebar_bottom,
            text=t("nav.help_badge"),
            width=32,
            height=32,
            corner_radius=PILL_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["body_bold"],
            command=self._open_help_dialog,
        )
        self.help_btn.pack(side="right")
        _disable_keyboard_activation(self.help_btn)

        self.footer_hint = ctk.CTkLabel(
            self.sidebar,
            text=t("nav.footer_hotkeys"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            justify="left",
            anchor="w",
        )
        self.footer_hint.pack(side="bottom", fill="x", padx=SPACE_3, pady=(0, 4), before=self.brand_lbl)

        # Right container
        self.right_container = ctk.CTkFrame(self, fg_color=COLORS["background"], corner_radius=0)
        self.right_container.pack(side="right", fill="both", expand=True)

        self.home_page = HomePage(
            self.right_container,
            config_manager=self.cfg,
            fonts=self.fonts,
            motion=self.motion,
            on_open_profile=self._open_profile_from_home,
            on_start_continue=self._start_from_home,
            on_new_game=self._open_new_game_dialog,
            on_import_profile=self._open_import_profile,
            on_check_device=self._probe_device_async,
        )

        self.main_page = ctk.CTkFrame(self.right_container, fg_color=COLORS["background"], corner_radius=0)

        self.mapping_page = MappingPage(
            self.right_container,
            config_manager=self.cfg,
            fonts=self.fonts,
            on_back=self._show_main_page,
            on_profile_changed=self._on_mapping_updated,
            enqueue_ui=self.enqueue_ui,
        )

        self.settings_page = SettingsPage(
            self.right_container,
            config_manager=self.cfg,
            fonts=self.fonts,
            on_back=self._back_from_subpage,
            on_theme_changed=self._on_theme_changed,
            on_language_changed=self._on_language_changed,
            on_label_style_changed=self._on_label_style_changed,
            on_animations_changed=self._on_animations_changed,
            on_overlay_changed=self._on_overlay_settings_changed,
            motion=self.motion,
        )

        self.about_page = AboutPage(
            self.right_container,
            config_manager=self.cfg,
            scrcpy_manager=self.scrcpy,
            fonts=self.fonts,
            on_back=self._back_from_subpage,
        )

        self._build_main_page()

    def _add_sidebar_section(self, label: str) -> ctk.CTkLabel:
        lbl = ctk.CTkLabel(
            self.sidebar,
            text=label,
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        lbl.pack(fill="x", padx=SPACE_3, pady=(SPACE_1, 4))
        self._sidebar_section_labels.append(lbl)
        return lbl

    def _rebuild_sidebar_lists(self) -> None:
        for frame in (self.game_list_frame, self.mode_list_frame):
            for child in frame.winfo_children():
                child.destroy()
        self._sidebar_items.clear()

        for pid, pdata in self.cfg.list_profiles():
            parent = self.game_list_frame if pdata.get("mode") == "gamepad" else self.mode_list_frame
            self._add_sidebar_item(parent, pid, pdata.get("name", pid))

    def _add_sidebar_item(self, parent: ctk.CTkFrame, profile_id: str, name: str) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent", height=36)
        row.pack(fill="x", padx=SPACE_2, pady=2)
        row.pack_propagate(False)

        indicator = ctk.CTkFrame(row, width=3, fg_color="transparent", corner_radius=2)
        indicator.pack(side="left", fill="y", pady=6)

        btn = ctk.CTkButton(
            row,
            text=name,
            anchor="w",
            height=36,
            corner_radius=CORNER_RADIUS,
            fg_color="transparent",
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["text_muted"],
            font=self.fonts["body"],
            command=lambda pid=profile_id: self._select_profile(pid, show_page=True),
        )
        btn.pack(side="left", fill="both", expand=True, padx=(4, 0))
        _disable_keyboard_activation(btn)
        self._sidebar_items[profile_id] = (btn, indicator)

    def _build_main_page(self) -> None:
        header = ctk.CTkFrame(self.main_page, fg_color="transparent")
        header.pack(fill="x", padx=SPACE_4, pady=(SPACE_2, SPACE_1))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        self.profile_title = ctk.CTkLabel(
            title_col,
            text="",
            font=self.fonts["title"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.profile_title.pack(fill="x")

        self.profile_desc = ctk.CTkLabel(
            title_col,
            text="",
            font=self.fonts["body"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.profile_desc.pack(fill="x", pady=(4, 0))

        self.profile_actions = ctk.CTkFrame(self.main_page, fg_color="transparent")

        self.edit_mapping_btn = self._make_secondary_btn(
            self.profile_actions, t("action.map_buttons"), self._open_mapping_page
        )
        self.more_btn = self._make_secondary_btn(
            self.profile_actions, t("action.more"), self._open_more_menu
        )

        # Bottom CTA bar
        action_bar = ctk.CTkFrame(self.main_page, fg_color="transparent")
        action_bar.pack(side="bottom", fill="x", padx=SPACE_4, pady=(4, SPACE_2))

        self.start_btn = ctk.CTkButton(
            action_bar,
            text=t("action.start"),
            height=44,
            corner_radius=PILL_RADIUS,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
            font=self.fonts["cta"],
            command=self._toggle_controller,
        )
        self.start_btn.pack(side="left", fill="x", expand=True)
        _disable_keyboard_activation(self.start_btn)

        # Status card
        self.status_card = ctk.CTkFrame(
            self.main_page,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.status_card.pack(fill="x", padx=SPACE_4, pady=(4, SPACE_1))

        self.status_sec_lbl = ctk.CTkLabel(
            self.status_card,
            text=t("status.section"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.status_sec_lbl.pack(fill="x", padx=SPACE_2, pady=(SPACE_1, 2))

        hp_row = ctk.CTkFrame(self.status_card, fg_color="transparent")
        hp_row.pack(fill="x", padx=SPACE_2, pady=2)
        self.hp_dot = ctk.CTkFrame(hp_row, width=8, height=8, corner_radius=4, fg_color=COLORS["text_muted"])
        self.hp_dot.pack(side="left", padx=(0, SPACE_1))
        self.hp_title_lbl = ctk.CTkLabel(
            hp_row, text=t("status.phone_label"), font=self.fonts["body"], text_color=COLORS["text_muted"], width=160, anchor="w"
        )
        self.hp_title_lbl.pack(side="left")
        self.hp_status_lbl = ctk.CTkLabel(
            hp_row, text=t("status.disconnected"), font=self.fonts["body_bold"], text_color=COLORS["text"], anchor="w"
        )
        self.hp_status_lbl.pack(side="left")

        self.refresh_hp_btn = ctk.CTkButton(
            hp_row,
            text=t("action.check_phone"),
            width=96,
            height=26,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._probe_device_async,
        )
        self.refresh_hp_btn.pack(side="right")
        _disable_keyboard_activation(self.refresh_hp_btn)

        ctrl_row = ctk.CTkFrame(self.status_card, fg_color="transparent")
        ctrl_row.pack(fill="x", padx=SPACE_2, pady=(2, SPACE_1))
        self.ctrl_dot = ctk.CTkFrame(ctrl_row, width=8, height=8, corner_radius=4, fg_color=COLORS["text_muted"])
        self.ctrl_dot.pack(side="left", padx=(0, SPACE_1))
        self.ctrl_title_lbl = ctk.CTkLabel(
            ctrl_row, text=t("status.controller_label"), font=self.fonts["body"], text_color=COLORS["text_muted"], width=160, anchor="w"
        )
        self.ctrl_title_lbl.pack(side="left")
        self.ctrl_status_lbl = ctk.CTkLabel(
            ctrl_row, text=t("status.ctrl_inactive"), font=self.fonts["body_bold"], text_color=COLORS["text"], anchor="w"
        )
        self.ctrl_status_lbl.pack(side="left")

        # Connection & Mirror card
        self.mirror_card = ctk.CTkFrame(
            self.main_page,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.mirror_card.pack(fill="x", padx=SPACE_4, pady=(4, SPACE_1))

        self.conn_sec_lbl = ctk.CTkLabel(
            self.mirror_card,
            text=t("conn.section"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.conn_sec_lbl.pack(fill="x", padx=SPACE_2, pady=(SPACE_1, 2))

        conn_row = ctk.CTkFrame(self.mirror_card, fg_color="transparent")
        conn_row.pack(fill="x", padx=SPACE_2, pady=(0, 6))
        self.conn_type_lbl = ctk.CTkLabel(
            conn_row, text=t("conn.type"), font=self.fonts["body"], text_color=COLORS["text_muted"]
        )
        self.conn_type_lbl.pack(side="left")

        initial_conn = "Wi-Fi" if self.cfg.data.get("connection_type", "usb") == "wifi" else "USB"
        self.conn_var = ctk.StringVar(value=initial_conn)
        self.conn_seg = ctk.CTkSegmentedButton(
            conn_row,
            values=["USB", "Wi-Fi"],
            variable=self.conn_var,
            width=160,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["surface_alt"],
            unselected_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._on_connection_type_changed,
        )
        self.conn_seg.pack(side="right")

        # Wi-Fi sub-panel
        self.wifi_panel = ctk.CTkFrame(self.mirror_card, fg_color=COLORS["surface_alt"], corner_radius=CORNER_RADIUS)

        wifi_top = ctk.CTkFrame(self.wifi_panel, fg_color="transparent")
        wifi_top.pack(fill="x", padx=SPACE_1, pady=(SPACE_1, 4))

        self.wifi_ip_entry = ctk.CTkEntry(
            wifi_top,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["background"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["mono_key"],
            placeholder_text=t("conn.ip_placeholder"),
        )
        last_ip = self.cfg.data.get("last_wifi_ip", "")
        if last_ip:
            self.wifi_ip_entry.insert(0, last_ip)
        self.wifi_ip_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.wifi_connect_btn = self._make_secondary_btn(wifi_top, t("action.connect"), self._connect_wifi_manual)
        self.wifi_connect_btn.configure(height=28)
        self.wifi_connect_btn.pack(side="left", padx=(0, 6))

        self.wifi_disconnect_btn = self._make_secondary_btn(wifi_top, t("action.disconnect"), self._disconnect_wifi)
        self.wifi_disconnect_btn.configure(height=28)
        self.wifi_disconnect_btn.pack(side="left")

        wifi_bot = ctk.CTkFrame(self.wifi_panel, fg_color="transparent")
        wifi_bot.pack(fill="x", padx=SPACE_1, pady=(0, SPACE_1))

        self.wifi_enable_btn = self._make_secondary_btn(wifi_bot, t("action.enable_wifi"), self._enable_wifi_from_usb)
        self.wifi_enable_btn.configure(height=26)
        self.wifi_enable_btn.pack(side="left", padx=(0, 6))

        self.wifi_reconnect_btn = self._make_secondary_btn(wifi_bot, t("action.reconnect"), self._reconnect_last_wifi)
        self.wifi_reconnect_btn.configure(height=26)
        self.wifi_reconnect_btn.pack(side="left", padx=(0, SPACE_1))

        self.wifi_hint_lbl = ctk.CTkLabel(
            wifi_bot,
            text=t("conn.wifi_5ghz_hint"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="e",
        )
        self.wifi_hint_lbl.pack(side="right")

        self.mirror_row_frame = ctk.CTkFrame(self.mirror_card, fg_color="transparent")
        self.mirror_row_frame.pack(fill="x", padx=SPACE_2, pady=(2, 4))

        self.mirror_var = ctk.BooleanVar(value=bool(self.cfg.data.get("mirror_enabled", False)))
        self.mirror_switch = AnimatedSwitch(
            self.mirror_row_frame,
            text=t("conn.mirror_switch"),
            variable=self.mirror_var,
            font=self.fonts["body_bold"],
            motion=self.motion,
            command=self._on_mirror_changed,
        )
        self.mirror_switch.pack(side="left")

        q_labels = self._quality_labels()
        current_q = self.cfg.data.get("mirror_quality", "sedang")
        self.quality_var = ctk.StringVar(value=q_labels.get(current_q, q_labels["sedang"]))
        self.quality_menu = ctk.CTkOptionMenu(
            self.mirror_row_frame,
            values=list(q_labels.values()),
            variable=self.quality_var,
            width=210,
            height=30,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            button_color=COLORS["surface_hover"],
            button_hover_color=COLORS["border"],
            dropdown_fg_color=COLORS["surface"],
            dropdown_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._on_quality_changed,
        )
        self.quality_menu.pack(side="right")

        self.scrcpy_summary_lbl = ctk.CTkLabel(
            self.mirror_card,
            text="",
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.scrcpy_summary_lbl.pack(fill="x", padx=SPACE_2, pady=(2, SPACE_2))

        self.normal_frame = ctk.CTkFrame(self.mirror_card, fg_color="transparent")
        inputs = self.cfg.data["normal_inputs"]
        self.normal_vars = {key: ctk.BooleanVar(value=inputs[key]) for key in ("keyboard", "mouse")}
        self.normal_checks = {}
        for key, var in self.normal_vars.items():
            check = ctk.CTkCheckBox(
                self.normal_frame, text=t("normal." + key), variable=var,
                command=self._on_normal_inputs_changed, font=self.fonts["body"],
                text_color=COLORS["text"], fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"], border_color=COLORS["border"],
            )
            check.pack(side="left", padx=(0, SPACE_2))
            self.normal_checks[key] = check
        self.normal_hint = ctk.CTkLabel(
            self.mirror_card, text="", font=self.fonts["small"], text_color=COLORS["text_muted"],
            anchor="w", justify="left", wraplength=CONTENT_WRAP_WIDTH,
        )

        self.message_lbl = ctk.CTkLabel(
            self.main_page,
            text="",
            font=self.fonts["small"],
            text_color=COLORS["warning"],
            anchor="w",
            wraplength=580,
            justify="left",
        )
        self.message_lbl.pack(side="bottom", fill="x", padx=SPACE_4, pady=(0, SPACE_1), before=self.status_card)

    def _hide_all_pages(self) -> None:
        self._close_more_menu()
        for page in (self.home_page, self.main_page, self.mapping_page, self.settings_page, self.about_page):
            page.pack_forget()

    def _update_sidebar_selection(self) -> None:
        active_widget: Any = None
        if self._active_nav == "home":
            self.home_nav_btn.configure(
                fg_color=COLORS["surface_alt"], text_color=COLORS["accent_text"], font=self.fonts["body_bold"]
            )
            active_widget = self.home_nav_btn
        else:
            self.home_nav_btn.configure(
                fg_color="transparent", text_color=COLORS["text_muted"], font=self.fonts["body"]
            )
        self.home_ind.configure(fg_color="transparent")

        for pid, (btn, indicator) in self._sidebar_items.items():
            indicator.configure(fg_color="transparent")
            if self._active_nav in ("profile", "mapping") and pid == self.selected_profile_id:
                btn.configure(fg_color=COLORS["surface_alt"], text_color=COLORS["accent_text"], font=self.fonts["body_bold"])
                active_widget = btn
            else:
                btn.configure(fg_color="transparent", text_color=COLORS["text_muted"], font=self.fonts["body"])

        # Bottom utility buttons: highlight active Settings or About
        for btn, nav_key in ((self.settings_btn, "settings"), (self.about_btn, "about")):
            if self._active_nav == nav_key:
                btn.configure(
                    fg_color=COLORS["surface_alt"],
                    text_color=COLORS["accent_text"],
                    border_color=COLORS["accent"],
                )
            else:
                btn.configure(
                    fg_color=COLORS["surface"],
                    text_color=COLORS["text"],
                    border_color=COLORS["border"],
                )

        if active_widget is not None:
            self.sidebar_float_ind.configure(fg_color=COLORS["accent"])
            self.update_idletasks()
            try:
                sb_y = self.sidebar.winfo_rooty()
                target_y = active_widget.winfo_rooty() - sb_y + 6
            except Exception:
                target_y = -1
            if target_y > 30:
                start_y = self._float_ind_y if self._float_ind_y is not None else target_y
                self._float_ind_y = target_y
                self.motion.animate_place_y(
                    self.sidebar_float_ind,
                    x=SPACE_2,
                    start_y=start_y,
                    end_y=target_y,
                    duration_ms=160,
                    anim_name="sidebar_indicator",
                )
            else:
                self.sidebar_float_ind.place_forget()
        else:
            self.sidebar_float_ind.place_forget()

    def _show_home_page(self, animate: bool = False) -> None:
        self._active_nav = "home"
        self._hide_all_pages()
        self._update_sidebar_selection()
        self.home_page.refresh(
            device_status_text=self._current_device_status_short(),
            device_connected=self._device_info is not None,
            dot_color=COLORS["accent"] if self._device_info is not None else COLORS["text_muted"],
            controller_active=self._controller_active,
            animate=animate,
        )
        self.home_page.pack(fill="both", expand=True)
        if animate:
            self.motion.animate_color(
                self.home_page, COLORS["panel"], COLORS["background"], duration_ms=160, anim_name="page_entry"
            )

    def _open_profile_from_home(self, profile_id: str) -> None:
        self._select_profile(profile_id, show_page=True)

    def _start_from_home(self, profile_id: str) -> None:
        self._select_profile(profile_id, show_page=True)
        self._toggle_controller()

    def _select_profile(self, profile_id: str, show_page: bool = False) -> None:
        previous_id = self.selected_profile_id
        self.selected_profile_id = profile_id
        self.cfg.set_active_profile_id(profile_id)
        profile = self.cfg.get_profile(profile_id)

        if show_page:
            self._active_nav = "profile"
            self._hide_all_pages()
            self.main_page.pack(fill="both", expand=True)

        self._update_sidebar_selection()

        self.profile_title.configure(text=profile.get("name", profile_id))
        self.profile_desc.configure(text=self._profile_description(profile_id))

        is_gamepad = profile.get("mode") == "gamepad"
        is_custom = self.cfg.is_custom_profile(profile_id)
        is_empty_custom = is_gamepad and is_custom and not has_any_mapping(profile)
        self._close_more_menu()
        for b in (self.edit_mapping_btn, self.more_btn):
            b.pack_forget()
        self.profile_actions.pack_forget()

        if is_gamepad:
            self.profile_actions.pack(fill="x", padx=SPACE_4, pady=(0, SPACE_1), before=self.status_card)
            if is_empty_custom:
                self.edit_mapping_btn.configure(
                    fg_color=COLORS["accent"],
                    hover_color=COLORS["accent_hover"],
                    border_width=0,
                    text_color=COLORS["on_accent"],
                    font=self.fonts["body_bold"],
                )
                self.profile_desc.configure(text=t("desc.custom_empty"))
            else:
                self.edit_mapping_btn.configure(
                    fg_color=COLORS["surface"],
                    hover_color=COLORS["surface_hover"],
                    border_width=1,
                    border_color=COLORS["border"],
                    text_color=COLORS["text"],
                    font=self.fonts["small"],
                )
            self.edit_mapping_btn.pack(side="left", padx=(0, SPACE_1))
            self.more_btn.pack(side="left")
        self.mirror_switch.configure(state="normal")
        self.normal_frame.pack_forget()
        self.normal_hint.pack_forget()
        if profile.get("mode") == "uhid":
            self.normal_frame.pack(fill="x", padx=SPACE_2, pady=SPACE_1, before=self.mirror_row_frame)
            self.normal_hint.pack(fill="x", padx=SPACE_2, pady=(0, SPACE_1), before=self.mirror_row_frame)

        if self._controller_active:
            new_mode = profile.get("mode")
            if new_mode != self._active_mode or (new_mode == "uhid" and previous_id != profile_id):
                self._stop_session()
                self._show_error(t("msg.mode_changed"))
            elif new_mode == "gamepad":
                if not has_any_mapping(profile):
                    self._stop_session()
                    self._show_error(t("msg.empty_profile"))
                else:
                    try:
                        self.engine.set_profile(profile)
                        serial = self._device_info.serial if self._device_info else None
                        new_args = self._current_scrcpy_args(profile, serial=serial)
                        if self.scrcpy.is_running and new_args != self.scrcpy.active_args:
                            self._restart_scrcpy_for_profile(new_args, self._get_connection_type())
                        if self._overlay_visible:
                            self._show_overlay()
                    except GamepadEngineError as exc:
                        self._show_error(str(exc))

        self._update_scrcpy_summary()
        self._update_wifi_panel_visibility()
        self._refresh_status_ui()

    def _get_connection_type(self) -> str:
        return "wifi" if self.conn_var.get() == "Wi-Fi" else "usb"

    def _update_wifi_panel_visibility(self) -> None:
        if self._get_connection_type() == "wifi":
            self.wifi_panel.pack(fill="x", padx=SPACE_2, pady=(0, 6), before=self.mirror_row_frame)
        else:
            self.wifi_panel.pack_forget()

    def _on_connection_type_changed(self, value: str) -> None:
        conn_type = "wifi" if value == "Wi-Fi" else "usb"
        self.cfg.data["connection_type"] = conn_type
        self.cfg.save()
        self._update_wifi_panel_visibility()
        self._update_scrcpy_summary()
        if self._controller_active:
            self._stop_session()
            self._show_error(t("msg.conn_changed"))
        self._probe_device_async()

    def _set_wifi_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for b in (self.wifi_connect_btn, self.wifi_disconnect_btn, self.wifi_enable_btn, self.wifi_reconnect_btn):
            b.configure(state=state)

    def _enable_wifi_from_usb(self) -> None:
        self.message_lbl.configure(text="")
        self._set_wifi_busy(True)
        self.hp_status_lbl.configure(text=t("status.checking"), text_color=COLORS["warning"])

        def worker() -> None:
            try:
                ip_port, dev = self.scrcpy.enable_wifi_from_usb()
                self.enqueue_ui(lambda: self._on_wifi_enabled(ip_port, dev))
            except ScrcpyError as exc:
                msg = str(exc)
                self.enqueue_ui(lambda: self._on_wifi_action_failed(msg))

        threading.Thread(target=worker, daemon=True, name="WifiEnable").start()

    def _on_wifi_enabled(self, ip_port: str, dev: DeviceInfo) -> None:
        if self._closing:
            return
        self._set_wifi_busy(False)
        self.wifi_ip_entry.delete(0, "end")
        self.wifi_ip_entry.insert(0, ip_port)
        self.cfg.data["last_wifi_ip"] = ip_port
        self.cfg.save()
        self._set_hp_connected(dev)
        self.message_lbl.configure(text=t("msg.wifi_enabled"), text_color=COLORS["accent_text"])

    def _connect_wifi_manual(self) -> None:
        self.message_lbl.configure(text="")
        self._connect_wifi_target(self.wifi_ip_entry.get().strip())

    def _reconnect_last_wifi(self) -> None:
        self.message_lbl.configure(text="")
        last_ip = self.cfg.data.get("last_wifi_ip", "").strip()
        if not last_ip:
            self._show_error(t("msg.wifi_no_ip"))
            return
        self.wifi_ip_entry.delete(0, "end")
        self.wifi_ip_entry.insert(0, last_ip)
        self._connect_wifi_target(last_ip)

    def _connect_wifi_target(self, ip_port_str: str) -> None:
        self._set_wifi_busy(True)
        self.hp_status_lbl.configure(text=t("status.checking"), text_color=COLORS["warning"])

        def worker() -> None:
            try:
                dev = self.scrcpy.connect_wifi(ip_port_str)
                self.enqueue_ui(lambda: self._on_wifi_connected(dev))
            except ScrcpyError as exc:
                msg = str(exc)
                self.enqueue_ui(lambda: self._on_wifi_action_failed(msg))

        threading.Thread(target=worker, daemon=True, name="WifiConnect").start()

    def _on_wifi_connected(self, dev: DeviceInfo) -> None:
        if self._closing:
            return
        self._set_wifi_busy(False)
        self.cfg.data["last_wifi_ip"] = dev.serial
        self.cfg.save()
        self.wifi_ip_entry.delete(0, "end")
        self.wifi_ip_entry.insert(0, dev.serial)
        self._set_hp_connected(dev)
        self.message_lbl.configure(text=t("msg.wifi_connected", serial=dev.serial), text_color=COLORS["accent_text"])

    def _disconnect_wifi(self) -> None:
        self.message_lbl.configure(text="")
        raw = self.wifi_ip_entry.get().strip() or self.cfg.data.get("last_wifi_ip", "").strip()
        self._set_wifi_busy(True)

        def worker() -> None:
            try:
                self.scrcpy.disconnect_wifi(raw or None)
                self.enqueue_ui(self._on_wifi_disconnected)
            except ScrcpyError as exc:
                msg = str(exc)
                self.enqueue_ui(lambda: self._on_wifi_action_failed(msg))

        threading.Thread(target=worker, daemon=True, name="WifiDisconnect").start()

    def _on_wifi_disconnected(self) -> None:
        if self._closing:
            return
        self._set_wifi_busy(False)
        if self._controller_active and self._get_connection_type() == "wifi":
            self._stop_session()
        self._set_hp_disconnected()
        self.message_lbl.configure(text=t("msg.wifi_disconnected"), text_color=COLORS["text_muted"])

    def _on_wifi_action_failed(self, msg: str) -> None:
        if self._closing:
            return
        self._set_wifi_busy(False)
        self._set_hp_disconnected(msg)
        self._show_error(msg)

    def _current_scrcpy_args(
        self,
        profile: dict[str, Any],
        serial: str | None = None,
        mirror_enabled: bool | None = None,
    ) -> list[str]:
        enabled = bool(self.cfg.data.get("mirror_enabled", False)) if mirror_enabled is None else mirror_enabled
        return build_scrcpy_args(
            profile=profile,
            mirror_enabled=enabled,
            mirror_quality=self.cfg.data.get("mirror_quality", "sedang"),
            mirror_presets=self.cfg.data.get("mirror_presets", {}),
            serial=serial,
            normal_inputs=self.cfg.data["normal_inputs"],
        )

    def _on_normal_inputs_changed(self) -> None:
        self.cfg.data["normal_inputs"] = {key: bool(var.get()) for key, var in self.normal_vars.items()}
        self.cfg.save()
        self._refresh_status_ui()
        self._update_scrcpy_summary()
        self.home_page.refresh(controller_active=self._controller_active)

    def _current_device_status_short(self) -> str:
        if self._device_info is None:
            return t("status.disconnected")
        if self._device_info.transport == "wifi":
            return t("status.connected_wifi", ip=self._device_info.ip_address or self._device_info.serial, model=self._device_info.display_name)
        return t("status.connected_usb", model=self._device_info.display_name)

    def _probe_device_async(self) -> None:
        if self._connecting:
            return
        conn_type = self._get_connection_type()
        self.hp_status_lbl.configure(text=t("status.checking"), text_color=COLORS["text_muted"])

        def worker() -> None:
            try:
                dev = self.scrcpy.check_device(conn_type)
                self.enqueue_ui(lambda: self._set_hp_connected(dev))
            except ScrcpyError as exc:
                msg = str(exc)
                self.enqueue_ui(lambda: self._set_hp_disconnected(msg))

        threading.Thread(target=worker, daemon=True, name="AdbProbe").start()

    def _set_hp_connected(self, dev: DeviceInfo) -> None:
        if self._closing:
            return
        self._device_info = dev
        self.hp_dot.configure(fg_color=COLORS["accent"])
        txt = self._current_device_status_short()
        self.hp_status_lbl.configure(text=txt, text_color=COLORS["accent_text"])
        if self._active_nav == "home":
            self.home_page.refresh(
                device_status_text=txt,
                device_connected=True,
                dot_color=COLORS["accent"],
                controller_active=self._controller_active,
            )

    def _set_hp_disconnected(self, reason: str | None = None) -> None:
        if self._closing:
            return
        self._device_info = None
        if reason and ("belum diizinkan" in reason.lower() or "not authorized" in reason.lower()):
            dot_c = COLORS["warning"]
            self.hp_dot.configure(fg_color=dot_c)
            txt = t("status.unauthorized")
            self.hp_status_lbl.configure(text=txt, text_color=COLORS["warning"])
        else:
            dot_c = COLORS["text_muted"]
            self.hp_dot.configure(fg_color=dot_c)
            txt = t("status.disconnected")
            self.hp_status_lbl.configure(text=txt, text_color=COLORS["text"])
        if self._active_nav == "home":
            self.home_page.refresh(
                device_status_text=txt,
                device_connected=False,
                dot_color=dot_c,
                controller_active=self._controller_active,
            )

    def _on_mirror_changed(self) -> None:
        on_mir = bool(self.mirror_var.get())
        self.mirror_switch.configure(
            button_color=COLORS["accent"] if on_mir else COLORS["surface"],
            button_hover_color=COLORS["accent_hover"] if on_mir else COLORS["surface_hover"],
        )
        self.cfg.data["mirror_enabled"] = on_mir
        self.cfg.save()
        self._update_scrcpy_summary()
        if self._controller_active:
            profile = self.cfg.get_profile(self.selected_profile_id)
            serial = self._device_info.serial if self._device_info else None
            self._restart_scrcpy_for_profile(self._current_scrcpy_args(profile, serial=serial), self._get_connection_type())

    def _on_quality_changed(self, selected_label: str) -> None:
        rev = {v: k for k, v in self._quality_labels().items()}
        q_key = rev.get(selected_label, "sedang")
        self.cfg.data["mirror_quality"] = q_key
        self.cfg.save()
        self._update_scrcpy_summary()
        if self._controller_active and self.mirror_var.get():
            profile = self.cfg.get_profile(self.selected_profile_id)
            serial = self._device_info.serial if self._device_info else None
            self._restart_scrcpy_for_profile(self._current_scrcpy_args(profile, serial=serial), self._get_connection_type())

    def _update_scrcpy_summary(self) -> None:
        profile = self.cfg.get_profile(self.selected_profile_id)
        if self.mirror_var.get():
            self.quality_menu.configure(state="normal")
            q_key = self.cfg.data.get("mirror_quality", "sedang")
            if profile.get("mode") == "uhid":
                self.scrcpy_summary_lbl.configure(text=t("conn.summary_mirror_on", quality=self._quality_labels().get(q_key, q_key)))
            elif self._get_connection_type() == "wifi":
                self.scrcpy_summary_lbl.configure(text=t("conn.summary_mirror_wifi"))
            else:
                q_lbl = self._quality_labels().get(q_key, q_key)
                self.scrcpy_summary_lbl.configure(text=t("conn.summary_mirror_on", quality=q_lbl))
        else:
            self.quality_menu.configure(state="disabled")
            args = profile.get("scrcpy_args", [])
            if profile.get("mode") == "uhid":
                self.scrcpy_summary_lbl.configure(text=normal_input_label(self.cfg.data["normal_inputs"]))
            elif self._get_connection_type() == "wifi":
                self.scrcpy_summary_lbl.configure(text=t("conn.summary_wifi_no_video"))
            elif "--keyboard=disabled" in args:
                self.scrcpy_summary_lbl.configure(text=t("conn.summary_gamepad_only"))
            else:
                self.scrcpy_summary_lbl.configure(text=t("conn.summary_standard"))

    def _make_secondary_btn(
        self,
        parent: Any,
        text: str,
        command: Any,
        danger: bool = False,
    ) -> ctk.CTkButton:
        btn = ctk.CTkButton(
            parent,
            text=text,
            height=30,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            hover_color=COLORS["danger"] if danger else COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=command,
        )
        _disable_keyboard_activation(btn)
        return btn

    def _open_new_game_dialog(self) -> None:
        default_src = (
            self.selected_profile_id
            if self.cfg.get_profile(self.selected_profile_id).get("mode") == "gamepad"
            else "naruto"
        )
        dlg = NewGameDialog(
            self,
            self.cfg,
            self.fonts,
            on_created=self._on_custom_game_created,
            default_source_id=default_src,
            on_import=self._open_import_profile,
        )
        self.motion.fade_in_window(dlg, target_alpha=1.0, duration_ms=150, anim_name="dialog_fade_in")

    def _close_more_menu(self) -> None:
        if self._more_menu_win is not None:
            try:
                if self._more_menu_win.winfo_exists():
                    self._more_menu_win.destroy()
            except Exception:
                pass
            self._more_menu_win = None

    def _open_more_menu(self) -> None:
        if self._more_menu_win is not None and self._more_menu_win.winfo_exists():
            self._close_more_menu()
            return

        is_custom = self.cfg.is_custom_profile(self.selected_profile_id)
        menu = ctk.CTkToplevel(self)
        menu.overrideredirect(True)
        menu.attributes("-topmost", True)
        menu.configure(fg_color=COLORS["panel"])
        self._more_menu_win = menu

        box = ctk.CTkFrame(
            menu,
            fg_color=COLORS["panel"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        box.pack(fill="both", expand=True)

        def add_item(label: str, cmd: Callable[[], None], danger: bool = False) -> None:
            btn = ctk.CTkButton(
                box,
                text=label,
                anchor="w",
                width=168,
                height=32,
                corner_radius=CORNER_RADIUS,
                fg_color="transparent",
                hover_color=COLORS["danger"] if danger else COLORS["surface_hover"],
                text_color=COLORS["danger"] if danger else COLORS["text"],
                font=self.fonts["small"],
                command=lambda: (self._close_more_menu(), cmd()),
            )
            btn.pack(fill="x", padx=4, pady=2)

        if is_custom:
            add_item(t("action.rename"), self._rename_current_game)
            add_item(t("action.duplicate"), self._duplicate_current_game)
            add_item(t("profile.export"), self._export_current_profile)
            add_item(t("action.delete"), self._delete_current_game, danger=True)
        else:
            add_item(t("action.duplicate"), self._duplicate_current_game)
            if self.cfg.get_profile(self.selected_profile_id).get("mode") == "gamepad":
                add_item(t("profile.export"), self._export_current_profile)
            add_item(t("action.reset"), self._reset_current_game)

        menu.update_idletasks()
        bx = self.more_btn.winfo_rootx()
        by = self.more_btn.winfo_rooty() + self.more_btn.winfo_height() + 4
        menu.wm_geometry(f"{menu.winfo_reqwidth()}x{menu.winfo_reqheight()}+{bx}+{by}")
        menu.bind("<FocusOut>", lambda _e: self.after(80, self._close_more_menu))
        menu.focus_set()

    def _on_custom_game_created(self, new_id: str) -> None:
        self._rebuild_sidebar_lists()

        self.sidebar_float_ind = ctk.CTkFrame(
            self.sidebar, width=3, height=24, corner_radius=2, fg_color=COLORS["accent"]
        )
        self._float_ind_y: int | None = None
        self._select_profile(new_id, show_page=True)
        self._open_mapping_page()

    def _rename_current_game(self) -> None:
        if self.cfg.is_custom_profile(self.selected_profile_id):
            dlg = RenameGameDialog(self, self.cfg, self.selected_profile_id, self.fonts, on_renamed=self._on_profiles_changed)
            self.motion.fade_in_window(dlg, target_alpha=1.0, duration_ms=150, anim_name="dialog_fade_in")

    def _open_import_profile(self) -> None:
        dlg = ImportProfileDialog(self, self.cfg, self.fonts, self._on_custom_game_created)
        self.motion.fade_in_window(dlg, target_alpha=1.0, duration_ms=150, anim_name="dialog_fade_in")

    def _export_current_profile(self) -> None:
        profile = self.cfg.get_profile(self.selected_profile_id)
        try:
            data = export_profile(profile)
            path = filedialog.asksaveasfilename(parent=self, defaultextension=".json",
                                               initialfile=profile["name"] + ".json",
                                               filetypes=[(t("profile.file_type"), "*.json")])
            if path:
                Path(path).write_text(data, encoding="utf-8")
        except ConfigError as exc:
            self._show_error(str(exc))
        except OSError:
            self._show_error(t("profile.write_error"))

    def _duplicate_current_game(self) -> None:
        try:
            new_id = self.cfg.duplicate_profile(self.selected_profile_id)
        except ConfigError as exc:
            self._show_error(str(exc))
            return
        self._on_profiles_changed(new_id)

    def _delete_current_game(self) -> None:
        pid = self.selected_profile_id
        if not self.cfg.is_custom_profile(pid):
            return
        name = self.cfg.get_profile(pid).get("name", pid)
        dlg = ConfirmDialog(
            self,
            title=t("dlg.delete_title"),
            message=t("dlg.delete_msg", name=name),
            confirm_text=t("action.delete"),
            fonts=self.fonts,
            danger=True,
            on_confirm=lambda: self._perform_delete(pid),
        )
        self.motion.fade_in_window(dlg, target_alpha=1.0, duration_ms=150, anim_name="dialog_fade_in")

    def _perform_delete(self, pid: str) -> None:
        next_id = self.cfg.delete_profile(pid)
        self._on_profiles_changed(next_id)

    def _reset_current_game(self) -> None:
        pid = self.selected_profile_id
        if self.cfg.is_custom_profile(pid):
            return
        name = self.cfg.get_profile(pid).get("name", pid)
        dlg = ConfirmDialog(
            self,
            title=t("dlg.reset_title"),
            message=t("dlg.reset_msg", name=name),
            confirm_text=t("action.reset"),
            fonts=self.fonts,
            on_confirm=lambda: self._perform_reset(pid),
        )
        self.motion.fade_in_window(dlg, target_alpha=1.0, duration_ms=150, anim_name="dialog_fade_in")

    def _perform_reset(self, pid: str) -> None:
        self.cfg.reset_builtin_profile(pid)
        self._select_profile(pid)
        self._show_error(t("dlg.reset_done", name=self.cfg.get_profile(pid).get("name", pid)))

    def _on_profiles_changed(self, select_id: str) -> None:
        self._rebuild_sidebar_lists()

        self.sidebar_float_ind = ctk.CTkFrame(
            self.sidebar, width=3, height=24, corner_radius=2, fg_color=COLORS["accent"]
        )
        self._float_ind_y: int | None = None
        self._select_profile(select_id, show_page=(self._active_nav != "home"))
        if self._active_nav == "home":
            self.home_page.refresh(controller_active=self._controller_active)

    def _toggle_controller(self) -> None:
        self.message_lbl.configure(text="")
        if self._connecting:
            self._connect_cancel.set()
            self._stop_session()
            return

        if self._controller_active:
            self._stop_session()
            return

        profile = self.cfg.get_profile(self.selected_profile_id)
        mode = profile.get("mode", "gamepad")
        if mode == "uhid" and not normal_inputs_valid(self.cfg.data["normal_inputs"]):
            self._show_error(t("normal.none"))
            return
        if mode == "gamepad" and not has_any_mapping(profile):
            self._show_error(t("msg.empty_profile"))
            return

        conn_type = self._get_connection_type()
        mirror_enabled = bool(self.mirror_var.get())
        self._connecting = True
        self._connect_cancel = threading.Event()
        cancel = self._connect_cancel
        self._refresh_status_ui()
        self._start_connecting_pulse()

        def worker() -> None:
            try:
                dev = self.scrcpy.check_device(conn_type)
                self.enqueue_ui(lambda d=dev: self._set_hp_connected(d))
                if cancel.is_set():
                    return

                scrcpy_args = self._current_scrcpy_args(
                    profile, serial=dev.serial, mirror_enabled=mirror_enabled
                )
                with self._session_lock:
                    if cancel.is_set():
                        return
                    self.scrcpy.start(
                        scrcpy_args,
                        connection_type=conn_type,
                        on_unexpected_exit=lambda msg: self.enqueue_ui(lambda m=msg: self._on_scrcpy_unexpected_exit(m)),
                    )

                if mode == "gamepad" and self.startup_delay > 0:
                    deadline = time.monotonic() + self.startup_delay
                    while time.monotonic() < deadline:
                        if cancel.is_set() or not self.scrcpy.is_running:
                            break
                        time.sleep(0.1)

                if cancel.is_set():
                    return

                if not self.scrcpy.is_running:
                    raise ScrcpyError(t("err.scrcpy_early_exit"))

                with self._session_lock:
                    if cancel.is_set():
                        return
                    if mode == "gamepad":
                        self.engine.start(profile, on_stop=self._schedule_stop_from_hotkey)
                    else:
                        self._register_uhid_hotkey()

                self.enqueue_ui(lambda m=mode: None if cancel.is_set() else self._on_session_started(m))
            except (ScrcpyError, GamepadEngineError) as exc:
                with self._session_lock:
                    if cancel.is_set():
                        return
                    self.scrcpy.stop()
                    self.engine.stop()
                msg = str(exc)
                self.enqueue_ui(lambda m=msg: self._on_connect_failed(m))

        threading.Thread(target=worker, daemon=True, name="SessionStarter").start()

    def _start_connecting_pulse(self) -> None:
        self._stop_connecting_pulse()
        if not self.motion.is_enabled("connecting_pulse"):
            return

        def tick() -> None:
            if not self._connecting or self._closing:
                return
            t0 = self.motion.start_frame()
            self._pulse_phase = (self._pulse_phase + 1) % 20
            t_val = abs(self._pulse_phase - 10) / 10.0
            dot_color = lerp_hex(COLORS["surface_alt"], COLORS["warning"], t_val)
            try:
                self.ctrl_dot.configure(fg_color=dot_color)
            except Exception:
                return
            self.motion.end_frame("connecting_pulse", t0)
            self._pulse_after_id = self.after(60, tick)

        self._pulse_after_id = self.after(60, tick)

    def _stop_connecting_pulse(self) -> None:
        if self._pulse_after_id is not None:
            try:
                self.after_cancel(self._pulse_after_id)
            except Exception:
                pass
            self._pulse_after_id = None

    def _restart_scrcpy_for_profile(self, new_args: list[str], connection_type: str = "usb") -> None:
        cancel = self._connect_cancel
        def worker() -> None:
            try:
                with self._session_lock:
                    if cancel.is_set():
                        return
                    self.scrcpy.start(
                        new_args,
                        connection_type=connection_type,
                        on_unexpected_exit=lambda msg: self.enqueue_ui(lambda m=msg: self._on_scrcpy_unexpected_exit(m)),
                    )
            except ScrcpyError as exc:
                msg = str(exc)
                self.enqueue_ui(lambda m=msg: self._on_scrcpy_unexpected_exit(m))

        threading.Thread(target=worker, daemon=True, name="ScrcpySwitch").start()

    def _register_uhid_hotkey(self) -> None:
        self._unregister_uhid_hotkey()
        try:
            self._uhid_hotkey_handle = keyboard.add_hotkey("f12", self._schedule_stop_from_hotkey)
        except Exception:
            self._uhid_hotkey_handle = None

    def _unregister_uhid_hotkey(self) -> None:
        if self._uhid_hotkey_handle is not None:
            try:
                keyboard.remove_hotkey(self._uhid_hotkey_handle)
            except Exception:
                pass
            self._uhid_hotkey_handle = None

    def _on_session_started(self, mode: str) -> None:
        if self._closing:
            return
        self._connecting = False
        self._stop_connecting_pulse()
        self._controller_active = True
        self._active_mode = mode
        self.cfg.record_last_played(self.selected_profile_id)
        self._refresh_status_ui()
        if self._active_nav == "home":
            self.home_page.refresh(
                device_connected=self._device_info is not None,
                dot_color=COLORS["accent"] if self._device_info is not None else COLORS["text_muted"],
                controller_active=True,
            )
        self._register_f11_hotkey()
        if self.cfg.data.get("overlay_enabled", True):
            self._show_overlay()
        self.iconify()

    def _on_connect_failed(self, msg: str) -> None:
        if self._closing:
            return
        self._connecting = False
        self._stop_connecting_pulse()
        self._controller_active = False
        self._active_mode = None
        self._hide_overlay()
        self._set_hp_disconnected(msg)
        self._refresh_status_ui()
        self._show_error(msg)

    def _on_scrcpy_unexpected_exit(self, msg: str) -> None:
        if self._closing:
            return
        self._stop_session()
        self._set_hp_disconnected(msg)
        self._show_error(msg)
        self.deiconify()
        self.lift()

    def _stop_session(self) -> None:
        self._connect_cancel.set()
        self._unregister_uhid_hotkey()
        self._unregister_f11_hotkey()
        self._hide_overlay()
        self._stop_connecting_pulse()
        with self._session_lock:
            self.engine.stop()
            self.scrcpy.stop()
        self._connecting = False
        self._controller_active = False
        self._active_mode = None
        self._refresh_status_ui()
        if self._active_nav == "home":
            self.home_page.refresh(controller_active=False)

    def _register_f11_hotkey(self) -> None:
        self._unregister_f11_hotkey()
        try:
            self._f11_hotkey_handle = keyboard.add_hotkey("f11", self._schedule_toggle_overlay)
        except Exception:
            self._f11_hotkey_handle = None

    def _unregister_f11_hotkey(self) -> None:
        if self._f11_hotkey_handle is not None:
            try:
                keyboard.remove_hotkey(self._f11_hotkey_handle)
            except Exception:
                pass
            self._f11_hotkey_handle = None

    def _schedule_toggle_overlay(self) -> None:
        self.enqueue_ui(self._toggle_overlay_visibility)

    def _toggle_overlay_visibility(self) -> None:
        if self._closing or not self._controller_active:
            return
        if self._overlay_visible:
            self._hide_overlay()
        else:
            self._show_overlay()

    def _show_overlay(self) -> None:
        if self._closing:
            return
        if self._overlay is None or not self._overlay.winfo_exists():
            self._overlay = OverlayWindow(
                self,
                fonts=self.fonts,
                on_position_saved=self._save_overlay_coords,
            )
        profile = dict(self.cfg.get_profile(self.selected_profile_id))
        profile["normal_inputs"] = self.cfg.data["normal_inputs"]
        opacity_pct = int(self.cfg.data.get("overlay_opacity", 95))
        self._overlay.refresh(
            profile=profile,
            label_style=self.cfg.data.get("label_style", "xbox"),
            opacity_pct=opacity_pct,
            position_key=self.cfg.data.get("overlay_position", "top_right"),
            saved_coords=self.cfg.data.get("overlay_coords"),
        )
        self._overlay.deiconify()
        self.motion.fade_in_window(
            self._overlay,
            target_alpha=max(0.7, min(1.0, opacity_pct / 100.0)),
            duration_ms=150,
            anim_name="overlay_fade_in",
        )
        self._overlay_visible = True

    def _hide_overlay(self) -> None:
        self._overlay_visible = False
        if self._overlay is not None:
            try:
                if self._overlay.winfo_exists():
                    self._overlay.destroy()
            except Exception:
                pass
            self._overlay = None

    def _save_overlay_coords(self, coords: list[int]) -> None:
        self.cfg.data["overlay_coords"] = coords
        self.cfg.save()

    def enqueue_ui(self, fn: Callable[[], None]) -> None:
        if not self._closing:
            self._ui_queue.put(fn)

    def _poll_ui_queue(self) -> None:
        if self._closing:
            return
        while True:
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception:
                pass
        if not self._closing:
            self._poll_after_id = self.after(20, self._poll_ui_queue)

    def _schedule_stop_from_hotkey(self) -> None:
        self.enqueue_ui(self._on_engine_stopped_by_hotkey)

    def _on_engine_stopped_by_hotkey(self) -> None:
        if self._closing:
            return
        self._stop_session()
        self.deiconify()
        self.lift()

    def _refresh_status_ui(self) -> None:
        normal = self.cfg.get_profile(self.selected_profile_id).get("mode") == "uhid"
        valid = not normal or normal_inputs_valid(self.cfg.data["normal_inputs"])
        self.start_btn.configure(state="normal" if valid or self._controller_active or self._connecting else "disabled")
        for key, check in self.normal_checks.items():
            check.configure(text=t("normal." + key), text_color=COLORS["text"],
                            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                            border_color=COLORS["border"],
                            state="disabled" if self._controller_active or self._connecting else "normal")
        self.normal_hint.configure(text=t("normal.focus") if valid else t("normal.none"),
                                   text_color=COLORS["text_muted"] if valid else COLORS["warning"])
        if self._connecting:
            self.ctrl_dot.configure(fg_color=COLORS["warning"])
            self.ctrl_status_lbl.configure(
                text=t("status.ctrl_connecting"),
                text_color=COLORS["warning"],
            )
            self.start_btn.configure(
                text=t("action.cancel"),
                fg_color=COLORS["surface_alt"],
                hover_color=COLORS["surface_hover"],
                text_color=COLORS["text"],
            )
        elif self._controller_active:
            self.ctrl_dot.configure(fg_color=COLORS["accent"])
            status_txt = t("status.ctrl_uhid_active") if self._active_mode == "uhid" else t("status.ctrl_active")
            self.ctrl_status_lbl.configure(
                text=status_txt,
                text_color=COLORS["accent_text"],
            )
            self.start_btn.configure(
                text=t("action.stop"),
                fg_color=COLORS["danger"],
                hover_color=COLORS["danger_hover"],
                text_color=COLORS["on_accent"],
            )
        else:
            self.ctrl_dot.configure(fg_color=COLORS["text_muted"])
            self.ctrl_status_lbl.configure(
                text=t("status.ctrl_inactive"),
                text_color=COLORS["text"],
            )
            self.start_btn.configure(
                text=t("action.start"),
                fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"],
                text_color=COLORS["on_accent"],
            )

    def _show_error(self, text: str) -> None:
        log_error(text)
        self.message_lbl.configure(text=text, text_color=COLORS["warning"])

    def _emergency_stop_controller(self) -> None:
        try:
            self.engine.stop()
        except Exception:
            pass
        try:
            self.scrcpy.stop()
        except Exception:
            pass

    def _show_unhandled_error_dialog(self, summary: str) -> None:
        if self._closing:
            return
        self._controller_active = False
        self._connecting = False
        self._stop_connecting_pulse()
        self._hide_overlay()
        self._refresh_status_ui()

        log_display = sanitize_log_text(str(get_log_file_path()))

        def _open_logs() -> None:
            d = get_log_dir()
            d.mkdir(parents=True, exist_ok=True)
            try:
                os.startfile(str(d))  # type: ignore[attr-defined]
            except Exception:
                pass

        ErrorReportDialog(
            self,
            fonts=self.fonts,
            log_display_path=log_display,
            summary=summary,
            on_open_logs=_open_logs,
            on_copy_diag=self.about_page._copy_diagnostics,
        )

    def report_callback_exception(self, exc: Any, val: Any, tb: Any) -> None:
        handle_unhandled_exception(exc, val, tb, source="tk.callback")

    def _open_mapping_page(self) -> None:
        self._active_nav = "mapping"
        self._hide_all_pages()
        self.mapping_page.load_profile(self.selected_profile_id)
        self.mapping_page.pack(fill="both", expand=True)

    def _open_settings_page(self) -> None:
        self._active_nav = "settings"
        self._hide_all_pages()
        self._update_sidebar_selection()
        self.settings_page.pack(fill="both", expand=True)
        self.motion.animate_color(
            self.settings_page, COLORS["panel"], COLORS["background"], duration_ms=160, anim_name="page_entry"
        )

    def _open_about_page(self) -> None:
        self._active_nav = "about"
        self._hide_all_pages()
        self._update_sidebar_selection()
        self.about_page.refresh_texts_and_theme()
        self.about_page.pack(fill="both", expand=True)
        self.motion.animate_color(
            self.about_page, COLORS["panel"], COLORS["background"], duration_ms=160, anim_name="page_entry"
        )

    def _show_main_page(self) -> None:
        self._select_profile(self.selected_profile_id, show_page=True)

    def _back_from_subpage(self) -> None:
        self._show_home_page(animate=False)

    def _open_help_dialog(self) -> None:
        if self._help_dialog is not None and self._help_dialog.winfo_exists():
            self._help_dialog.lift()
            return
        self._help_dialog = HelpDialog(
            self,
            fonts=self.fonts,
            on_acknowledge=self._mark_help_seen,
        )
        self.motion.fade_in_window(
            self._help_dialog, target_alpha=1.0, duration_ms=160, anim_name="dialog_fade_in"
        )

    def _mark_help_seen(self) -> None:
        if not self.cfg.data.get("help_seen", False):
            self.cfg.data["help_seen"] = True
            self.cfg.save()

    def _on_theme_changed(self, mode: str) -> None:
        """Wait until the segmented button has finished handling its click."""
        if self._closing:
            return
        if self._theme_after_id is not None:
            self.after_cancel(self._theme_after_id)
        self._theme_after_id = self.after(0, lambda: self._apply_scheduled_theme(mode))

    def _apply_scheduled_theme(self, mode: str) -> None:
        self._theme_after_id = None
        if self._closing:
            return
        try:
            if not self.winfo_exists() or not self.settings_page.winfo_exists():
                return
        except TclError:
            return
        self.apply_theme_live(mode)

    def _on_language_changed(self, lang: str) -> None:
        self.apply_language_live(lang)

    def _on_animations_changed(self, enabled: bool) -> None:
        self.motion.app_enabled = enabled

    def _on_label_style_changed(self, _style: str) -> None:
        if self.mapping_page.profile_id:
            self.mapping_page.load_profile(self.mapping_page.profile_id)
        if self._overlay_visible:
            self._show_overlay()

    def _on_overlay_settings_changed(self) -> None:
        if not self._controller_active:
            return
        if self.cfg.data.get("overlay_enabled", True):
            self._show_overlay()
        else:
            self._hide_overlay()

    def apply_language_live(self, lang: str) -> None:
        """Apply language strings across all open pages, dialogs, and overlay without restart."""
        set_language(lang)
        self.home_nav_btn.configure(text=t("nav.home"))
        self.sec_games_lbl.configure(text=t("nav.games"))
        self.sec_modes_lbl.configure(text=t("nav.modes"))
        self.new_game_btn.configure(text=t("nav.new_game"))
        self.settings_btn.configure(text=t("nav.settings"))
        self.about_btn.configure(text=t("nav.about"))
        self.footer_hint.configure(text=t("nav.footer_hotkeys"))

        self.edit_mapping_btn.configure(text=t("action.map_buttons"))
        self.more_btn.configure(text=t("action.more"))
        self.status_sec_lbl.configure(text=t("status.section"))
        self.hp_title_lbl.configure(text=t("status.phone_label"))
        self.refresh_hp_btn.configure(text=t("action.check_phone"))
        self.ctrl_title_lbl.configure(text=t("status.controller_label"))
        self.conn_sec_lbl.configure(text=t("conn.section"))
        self.conn_type_lbl.configure(text=t("conn.type"))
        self.wifi_ip_entry.configure(placeholder_text=t("conn.ip_placeholder"))
        self.wifi_connect_btn.configure(text=t("action.connect"))
        self.wifi_disconnect_btn.configure(text=t("action.disconnect"))
        self.wifi_enable_btn.configure(text=t("action.enable_wifi"))
        self.wifi_reconnect_btn.configure(text=t("action.reconnect"))
        self.wifi_hint_lbl.configure(text=t("conn.wifi_5ghz_hint"))
        self.mirror_switch.configure(text=t("conn.mirror_switch"))

        q_labels = self._quality_labels()
        cur_q = self.cfg.data.get("mirror_quality", "sedang")
        self.quality_menu.configure(values=list(q_labels.values()))
        self.quality_var.set(q_labels.get(cur_q, q_labels["sedang"]))

        self._select_profile(self.selected_profile_id, show_page=False)
        if self._device_info:
            self._set_hp_connected(self._device_info)
        else:
            self._set_hp_disconnected()

        self.home_page.refresh(
            device_status_text=self._current_device_status_short(),
            device_connected=self._device_info is not None,
            dot_color=COLORS["accent"] if self._device_info is not None else COLORS["text_muted"],
            controller_active=self._controller_active,
        )
        self.mapping_page.apply_theme_and_texts()
        self.settings_page.apply_theme_and_texts()
        self.about_page.refresh_texts_and_theme()
        if self._help_dialog is not None and self._help_dialog.winfo_exists():
            self._help_dialog.refresh_texts_and_theme()
        if self._overlay_visible:
            self._show_overlay()

    def apply_theme_live(self, mode: str) -> None:
        """Apply theme colors across all pages, sidebar, dialogs, and overlay without restart."""
        resolved = apply_theme(mode)
        ctk.set_appearance_mode(resolved)

        self.configure(fg_color=COLORS["background"])
        self.sidebar.configure(fg_color=COLORS["panel"])
        self.brand_lbl.configure(text_color=COLORS["text"])
        self.new_game_btn.configure(hover_color=COLORS["surface_hover"], text_color=COLORS["accent_text"])
        self.sidebar_sep.configure(fg_color=COLORS["border"])
        for lbl in self._sidebar_section_labels:
            lbl.configure(text_color=COLORS["text_muted"])
        self.footer_hint.configure(text_color=COLORS["text_muted"])
        for btn in (self.settings_btn, self.about_btn, self.help_btn):
            btn.configure(
                fg_color=COLORS["surface"],
                hover_color=COLORS["surface_hover"],
                border_color=COLORS["border"],
                text_color=COLORS["text"],
            )
        self._update_sidebar_selection()

        self.right_container.configure(fg_color=COLORS["background"])
        self.main_page.configure(fg_color=COLORS["background"])
        self.profile_title.configure(text_color=COLORS["text"])
        self.profile_desc.configure(text_color=COLORS["text_muted"])

        for btn in (self.more_btn, self.wifi_connect_btn, self.wifi_disconnect_btn, self.wifi_enable_btn, self.wifi_reconnect_btn):
            btn.configure(
                fg_color=COLORS["surface"],
                hover_color=COLORS["surface_hover"],
                border_color=COLORS["border"],
                text_color=COLORS["text"],
            )

        self.status_card.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.status_sec_lbl.configure(text_color=COLORS["text_muted"])
        self.hp_title_lbl.configure(text_color=COLORS["text_muted"])
        self.ctrl_title_lbl.configure(text_color=COLORS["text_muted"])
        self.refresh_hp_btn.configure(
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["surface_hover"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
        )

        self.mirror_card.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.conn_sec_lbl.configure(text_color=COLORS["text_muted"])
        self.conn_type_lbl.configure(text_color=COLORS["text_muted"])
        self.conn_seg.configure(
            fg_color=COLORS["surface_alt"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["surface_alt"],
            unselected_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
        )
        self.wifi_panel.configure(fg_color=COLORS["surface_alt"])
        self.wifi_ip_entry.configure(fg_color=COLORS["background"], border_color=COLORS["border"], text_color=COLORS["text"])
        self.wifi_hint_lbl.configure(text_color=COLORS["text_muted"])

        on_mir = bool(self.mirror_var.get())
        self.mirror_switch.configure(
            text_color=COLORS["text"],
            progress_color=COLORS["accent"],
            button_color=COLORS["accent"] if on_mir else COLORS["surface"],
            button_hover_color=COLORS["accent_hover"] if on_mir else COLORS["surface_hover"],
            fg_color=COLORS["surface_alt"],
            border_color=COLORS["border"],
        )
        self.quality_menu.configure(
            fg_color=COLORS["surface_alt"],
            button_color=COLORS["surface_hover"],
            button_hover_color=COLORS["border"],
            dropdown_fg_color=COLORS["surface"],
            dropdown_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
        )
        self.scrcpy_summary_lbl.configure(text_color=COLORS["text_muted"])

        self._select_profile(self.selected_profile_id, show_page=False)
        if self._device_info:
            self._set_hp_connected(self._device_info)
        else:
            self._set_hp_disconnected()

        self.home_page.refresh(
            device_status_text=self._current_device_status_short(),
            device_connected=self._device_info is not None,
            dot_color=COLORS["accent"] if self._device_info is not None else COLORS["text_muted"],
            controller_active=self._controller_active,
        )
        self.mapping_page.apply_theme_and_texts()
        self.settings_page.apply_theme_and_texts()
        self.about_page.refresh_texts_and_theme()
        if self._help_dialog is not None and self._help_dialog.winfo_exists():
            self._help_dialog.refresh_texts_and_theme()
        if self._overlay_visible:
            self._show_overlay()

    def _on_mapping_updated(self, profile_id: str) -> None:
        if self._controller_active and profile_id == self.selected_profile_id:
            self.engine.set_profile(self.cfg.get_profile(profile_id))
            if self._overlay_visible:
                self._show_overlay()

    def _on_close(self) -> None:
        self._closing = True
        self._connect_cancel.set()
        self._stop_connecting_pulse()
        self._unregister_uhid_hotkey()
        self._unregister_f11_hotkey()
        self._hide_overlay()
        for aid in (self._poll_after_id, self._probe_after_id, self._help_after_id, self._theme_after_id):
            if aid is not None:
                try:
                    self.tk.call("after", "cancel", aid)
                except Exception:
                    pass
        self._poll_after_id = None
        self._probe_after_id = None
        self._help_after_id = None
        self._theme_after_id = None
        try:
            for pending in self.tk.eval("after info").split():
                try:
                    self.tk.call("after", "cancel", pending)
                except Exception:
                    pass
        except Exception:
            pass
        with self._session_lock:
            self.engine.stop()
            self.scrcpy.stop()
        log_app_stop()
        self.destroy()
