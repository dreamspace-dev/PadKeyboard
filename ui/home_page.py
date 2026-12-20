"""Home page: dominant Continue card, Games grid with last-played timestamps, and Modes card."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

import customtkinter as ctk

from core.config_manager import ConfigManager, format_last_played
from i18n import t, normal_input_label
from theme import COLORS, CORNER_RADIUS, PILL_RADIUS, SPACE_1, SPACE_2, SPACE_3, SPACE_4
from ui.motion import MotionController
from ui.widgets import configure_batched_scroll


class HomePage(ctk.CTkFrame):
    """Landing dashboard shown when PadKeyboard opens."""

    def __init__(
        self,
        master: Any,
        config_manager: ConfigManager,
        fonts: dict[str, tuple],
        motion: MotionController,
        on_open_profile: Callable[[str], None],
        on_start_continue: Callable[[str], None],
        on_new_game: Callable[[], None],
        on_check_device: Callable[[], None],
        on_import_profile: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master, fg_color=COLORS["background"], corner_radius=0)
        self.cfg = config_manager
        self.fonts = fonts
        self.motion = motion
        self.on_open_profile = on_open_profile
        self.on_start_continue = on_start_continue
        self.on_new_game = on_new_game
        self.on_check_device = on_check_device
        self.on_import_profile = on_import_profile

        self._continue_profile_id: str = ""
        self._device_connected: bool = False
        self._device_status_text: str = t("home.no_device")
        self._dot_color: str = COLORS["text_muted"]

        self._build_layout()

    def _build_layout(self) -> None:
        self.scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=COLORS["background"],
            scrollbar_button_color=COLORS["surface_hover"],
            scrollbar_button_hover_color=COLORS["border"],
        )
        self.scroll.pack(fill="both", expand=True, padx=SPACE_4, pady=(SPACE_3, SPACE_3))
        configure_batched_scroll(self.scroll)

        # 1. Continue section
        self.sec_continue_lbl = ctk.CTkLabel(
            self.scroll,
            text=t("home.continue").upper(),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.sec_continue_lbl.pack(fill="x", pady=(0, SPACE_1))

        self.continue_card = ctk.CTkFrame(
            self.scroll,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.continue_card.pack(fill="x", pady=(0, SPACE_3))

        cont_inner = ctk.CTkFrame(self.continue_card, fg_color="transparent")
        cont_inner.pack(fill="x", padx=SPACE_3, pady=SPACE_2)

        cont_left = ctk.CTkFrame(cont_inner, fg_color="transparent")
        cont_left.pack(side="left", fill="x", expand=True)

        self.continue_name_lbl = ctk.CTkLabel(
            cont_left,
            text="",
            font=self.fonts["title"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.continue_name_lbl.pack(fill="x")

        conn_row = ctk.CTkFrame(cont_left, fg_color="transparent")
        conn_row.pack(fill="x", pady=(6, 0))

        self.status_dot = tk.Canvas(
            conn_row,
            width=10,
            height=10,
            bg=COLORS["surface"],
            highlightthickness=0,
            bd=0,
        )
        self.status_dot.pack(side="left", padx=(0, 8), pady=2)
        self._dot_id = self.status_dot.create_oval(1, 1, 9, 9, fill=COLORS["text_muted"], outline="")

        self.continue_conn_lbl = ctk.CTkLabel(
            conn_row,
            text="",
            font=self.fonts["body"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.continue_conn_lbl.pack(side="left")

        small_bold = (self.fonts["small"][0], self.fonts["small"][1], "bold")
        self.check_dev_btn = ctk.CTkButton(
            conn_row,
            text=t("home.check_device"),
            width=96,
            height=24,
            corner_radius=CORNER_RADIUS,
            fg_color="transparent",
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["accent_text"],
            font=small_bold,
            command=self.on_check_device,
        )
        self.check_dev_btn.pack(side="left", padx=(SPACE_1, 0))

        self.continue_start_btn = ctk.CTkButton(
            cont_inner,
            text=t("action.start"),
            width=132,
            height=44,
            corner_radius=PILL_RADIUS,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
            font=self.fonts["cta"],
            command=lambda: self.on_start_continue(self._continue_profile_id),
        )
        self.continue_start_btn.pack(side="right", padx=(SPACE_2, 0))

        # 2. Games section header with "+ New game" text button on the right
        games_hdr = ctk.CTkFrame(self.scroll, fg_color="transparent")
        games_hdr.pack(fill="x", pady=(0, SPACE_1))

        self.sec_games_lbl = ctk.CTkLabel(
            games_hdr,
            text=t("home.games").upper(),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.sec_games_lbl.pack(side="left")

        self.new_game_hdr_btn = ctk.CTkButton(
            games_hdr,
            text=t("nav.new_game"),
            width=92,
            height=24,
            corner_radius=CORNER_RADIUS,
            fg_color="transparent",
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["accent_text"],
            font=small_bold,
            command=self.on_new_game,
        )
        self.new_game_hdr_btn.pack(side="right")
        self.import_hdr_btn = ctk.CTkButton(
            games_hdr, text=t("profile.import"), height=SPACE_3, corner_radius=CORNER_RADIUS,
            fg_color="transparent", hover_color=COLORS["surface_hover"],
            text_color=COLORS["accent_text"], font=small_bold, command=self.on_import_profile,
        )
        self.import_hdr_btn.pack(side="right", padx=(0, SPACE_1))

        self.games_grid = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.games_grid.pack(fill="x", pady=(0, SPACE_2))

        # 3. Modes section
        self.sec_modes_lbl = ctk.CTkLabel(
            self.scroll,
            text=t("home.modes").upper(),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.sec_modes_lbl.pack(fill="x", pady=(0, SPACE_1))

        self.modes_grid = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.modes_grid.pack(fill="x", pady=(0, SPACE_1))

    def refresh(
        self,
        device_status_text: str | None = None,
        device_connected: bool | None = None,
        dot_color: str | None = None,
        controller_active: bool = False,
        animate: bool = False,
    ) -> None:
        """Rebuild cards and apply active language & theme tokens."""
        if device_status_text is not None:
            self._device_status_text = device_status_text
        if device_connected is not None:
            self._device_connected = device_connected
        if dot_color is not None:
            self._dot_color = dot_color

        self.configure(fg_color=COLORS["background"])
        self.scroll.configure(
            fg_color=COLORS["background"],
            scrollbar_button_color=COLORS["surface_hover"],
            scrollbar_button_hover_color=COLORS["border"],
        )
        for lbl in (self.sec_continue_lbl, self.sec_games_lbl, self.sec_modes_lbl):
            lbl.configure(text_color=COLORS["text_muted"])

        self.sec_continue_lbl.configure(text=t("home.continue").upper())
        self.sec_games_lbl.configure(text=t("home.games").upper())
        self.sec_modes_lbl.configure(text=t("home.modes").upper())
        self.new_game_hdr_btn.configure(
            text=t("nav.new_game"),
            text_color=COLORS["accent_text"],
            hover_color=COLORS["surface_hover"],
        )
        self.import_hdr_btn.configure(text=t("profile.import"), text_color=COLORS["accent_text"],
                                      hover_color=COLORS["surface_hover"])

        # Resolve Continue profile (active game, or first gamepad profile if active is UHID)
        active_id = self.cfg.get_active_profile_id()
        profiles = self.cfg.list_profiles()
        gamepad_profiles = [(pid, p) for pid, p in profiles if p.get("mode") == "gamepad"]
        if active_id in dict(gamepad_profiles):
            cont_id, cont_p = active_id, dict(gamepad_profiles)[active_id]
        elif gamepad_profiles:
            cont_id, cont_p = gamepad_profiles[0]
        else:
            cont_id, cont_p = active_id, self.cfg.get_profile(active_id)

        self._continue_profile_id = cont_id
        conn_label = t("home.conn_wifi") if self.cfg.data.get("connection_type") == "wifi" else t("home.conn_usb")
        self.continue_card.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.continue_name_lbl.configure(text=cont_p.get("name", cont_id), text_color=COLORS["text"])

        self.status_dot.configure(bg=COLORS["surface"])
        self.status_dot.itemconfigure(self._dot_id, fill=self._dot_color)

        if self._device_connected:
            summary_txt = t("home.conn_summary", conn_type=conn_label, device_status=self._device_status_text)
            self.check_dev_btn.pack_forget()
        else:
            summary_txt = t("home.no_device")
            self.check_dev_btn.configure(
                text=t("home.check_device"),
                text_color=COLORS["accent_text"],
                hover_color=COLORS["surface_hover"],
            )
            if not self.check_dev_btn.winfo_ismapped():
                self.check_dev_btn.pack(side="left", padx=(SPACE_1, 0))

        self.continue_conn_lbl.configure(text=summary_txt, text_color=COLORS["text_muted"])

        if controller_active:
            self.continue_start_btn.configure(
                text=t("action.stop"),
                fg_color=COLORS["danger"],
                hover_color=COLORS["danger_hover"],
                text_color=COLORS["on_accent"],
            )
        else:
            self.continue_start_btn.configure(
                text=t("action.start"),
                fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"],
                text_color=COLORS["on_accent"],
            )

        # Rebuild Games cards (without "+ New game" card)
        for child in self.games_grid.winfo_children():
            child.destroy()
        for child in self.modes_grid.winfo_children():
            child.destroy()

        cards_created: list[Any] = []
        col_count = 3
        for c in range(col_count):
            self.games_grid.grid_columnconfigure(c, weight=1, uniform="gcol")

        for idx, (pid, pdata) in enumerate(gamepad_profiles):
            last_ts = self.cfg.get_last_played(pid)
            card = self._make_small_card(
                self.games_grid,
                title=pdata.get("name", pid),
                subtitle=format_last_played(last_ts),
                on_click=lambda p=pid: self.on_open_profile(p),
            )
            card.grid(
                row=idx // col_count,
                column=idx % col_count,
                sticky="ew",
                padx=(0 if idx % col_count == 0 else SPACE_1, 0),
                pady=(0, SPACE_1),
            )
            cards_created.append(card)

        # Modes section
        mode_profiles = [(pid, p) for pid, p in profiles if p.get("mode") != "gamepad"]
        for pid, pdata in mode_profiles:
            m_card = self._make_small_card(
                self.modes_grid,
                title=pdata.get("name", pid),
                subtitle=normal_input_label(self.cfg.data["normal_inputs"]),
                on_click=lambda p=pid: self.on_open_profile(p),
            )
            m_card.pack(anchor="w", fill="x")
            cards_created.append(m_card)

        if animate and cards_created:
            self.motion.stagger_cards(
                self,
                cards_created,
                start_hex=COLORS["background"],
                end_hex=COLORS["surface"],
                stagger_ms=35,
                duration_ms=150,
            )

    def _make_small_card(
        self,
        parent: Any,
        title: str,
        subtitle: str,
        on_click: Callable[[], None],
    ) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
            height=68,
            cursor="hand2",
        )
        card.pack_propagate(False)

        t_lbl = ctk.CTkLabel(
            card,
            text=title,
            font=self.fonts["body_bold"],
            text_color=COLORS["text"],
            anchor="w",
        )
        t_lbl.pack(fill="x", padx=SPACE_2, pady=(12, 2))

        s_lbl = ctk.CTkLabel(
            card,
            text=subtitle,
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        s_lbl.pack(fill="x", padx=SPACE_2)

        for w in (card, t_lbl, s_lbl):
            w.bind("<Button-1>", lambda _e: on_click())
            w.bind("<Enter>", lambda _e, c=card: self.motion.animate_color(c, COLORS["surface"], COLORS["surface_hover"], duration_ms=130))
            w.bind("<Leave>", lambda _e, c=card: self.motion.animate_color(c, COLORS["surface_hover"], COLORS["surface"], duration_ms=130))

        return card
