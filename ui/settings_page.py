"""Settings panel for language, theme, button label style, animations, and overlay."""

from __future__ import annotations

from typing import Any, Callable

import customtkinter as ctk

from core.config_manager import ConfigManager
from i18n import t
from theme import COLORS, CORNER_RADIUS, SPACE_1, SPACE_2, SPACE_3
from ui.motion import MotionController
from ui.widgets import AnimatedSwitch

LANG_LABELS = {"en": "English", "id": "Bahasa Indonesia"}
LANG_KEYS = {v: k for k, v in LANG_LABELS.items()}


class SettingsPage(ctk.CTkFrame):
    """Settings page for appearance, language, button label style, animations, and overlay."""

    def __init__(
        self,
        master: Any,
        config_manager: ConfigManager,
        fonts: dict[str, tuple],
        on_back: Callable[[], None],
        on_theme_changed: Callable[[str], None],
        on_language_changed: Callable[[str], None],
        on_label_style_changed: Callable[[str], None],
        on_animations_changed: Callable[[bool], None],
        on_overlay_changed: Callable[[], None],
        motion: MotionController | None = None,
    ) -> None:
        super().__init__(master, fg_color=COLORS["background"], corner_radius=0)
        self.cfg = config_manager
        self.fonts = fonts
        self.motion = motion
        self.on_back = on_back
        self.on_theme_changed = on_theme_changed
        self.on_language_changed = on_language_changed
        self.on_label_style_changed = on_label_style_changed
        self.on_animations_changed = on_animations_changed
        self.on_overlay_changed = on_overlay_changed

        self._build_ui()

    def _theme_labels(self) -> dict[str, str]:
        return {
            "auto": t("settings.theme_auto"),
            "dark": t("settings.theme_dark"),
            "light": t("settings.theme_light"),
        }

    def _pos_labels(self) -> dict[str, str]:
        return {
            "top_right": t("settings.pos_top_right"),
            "top_left": t("settings.pos_top_left"),
            "bottom_right": t("settings.pos_bottom_right"),
            "bottom_left": t("settings.pos_bottom_left"),
        }

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=SPACE_3, pady=(SPACE_3, SPACE_2))

        self.back_btn = ctk.CTkButton(
            header,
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
            command=self.on_back,
        )
        self.back_btn.pack(side="left")

        self.title_lbl = ctk.CTkLabel(
            header,
            text=t("settings.title"),
            font=self.fonts["title"],
            text_color=COLORS["text"],
        )
        self.title_lbl.pack(side="left", padx=(SPACE_2, 0))

        # Card 1: Appearance & Language
        self.card_appearance = ctk.CTkFrame(
            self,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.card_appearance.pack(fill="x", padx=SPACE_3, pady=(0, SPACE_2))

        self.sec_app_lbl = ctk.CTkLabel(
            self.card_appearance,
            text=t("settings.sec_appearance"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.sec_app_lbl.pack(fill="x", padx=SPACE_2, pady=(SPACE_1, 4))

        # Language
        row_lang = ctk.CTkFrame(self.card_appearance, fg_color="transparent")
        row_lang.pack(fill="x", padx=SPACE_2, pady=3)
        self.lang_lbl = ctk.CTkLabel(
            row_lang, text=t("settings.language"), font=self.fonts["body"], text_color=COLORS["text"]
        )
        self.lang_lbl.pack(side="left")

        cur_lang = LANG_LABELS.get(self.cfg.data.get("language", "en"), "English")
        self.lang_var = ctk.StringVar(value=cur_lang)
        self.lang_seg = ctk.CTkSegmentedButton(
            row_lang,
            values=["English", "Bahasa Indonesia"],
            variable=self.lang_var,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["surface_alt"],
            unselected_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._handle_language,
        )
        self.lang_seg.pack(side="right")

        # Theme
        row_theme = ctk.CTkFrame(self.card_appearance, fg_color="transparent")
        row_theme.pack(fill="x", padx=SPACE_2, pady=3)
        self.theme_lbl = ctk.CTkLabel(
            row_theme, text=t("settings.theme"), font=self.fonts["body"], text_color=COLORS["text"]
        )
        self.theme_lbl.pack(side="left")

        t_map = self._theme_labels()
        self.theme_var = ctk.StringVar(value=t_map.get(self.cfg.data.get("theme_mode", "auto"), t_map["auto"]))
        self.theme_seg = ctk.CTkSegmentedButton(
            row_theme,
            values=[t_map["auto"], t_map["dark"], t_map["light"]],
            variable=self.theme_var,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["surface_alt"],
            unselected_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._handle_theme,
        )
        self.theme_seg.pack(side="right")

        # Label style
        row_style = ctk.CTkFrame(self.card_appearance, fg_color="transparent")
        row_style.pack(fill="x", padx=SPACE_2, pady=3)
        self.style_lbl = ctk.CTkLabel(
            row_style, text=t("settings.label_style"), font=self.fonts["body"], text_color=COLORS["text"]
        )
        self.style_lbl.pack(side="left")

        cur_style = "PlayStation" if self.cfg.data.get("label_style", "xbox") == "ps" else "Xbox"
        self.style_var = ctk.StringVar(value=cur_style)
        self.style_seg = ctk.CTkSegmentedButton(
            row_style,
            values=["Xbox", "PlayStation"],
            variable=self.style_var,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["surface_alt"],
            unselected_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._handle_label_style,
        )
        self.style_seg.pack(side="right")

        # Animations toggle
        row_anim = ctk.CTkFrame(self.card_appearance, fg_color="transparent")
        row_anim.pack(fill="x", padx=SPACE_2, pady=(3, SPACE_1))
        self.anim_var = ctk.BooleanVar(value=bool(self.cfg.data.get("animations_enabled", True)))
        self.anim_switch = AnimatedSwitch(
            row_anim,
            text=t("settings.animations"),
            variable=self.anim_var,
            font=self.fonts["body"],
            motion=self.motion,
            command=self._handle_animations_toggle,
        )
        self.anim_switch.pack(side="left")

        # Card 2: Overlay
        self.card_overlay = ctk.CTkFrame(
            self,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.card_overlay.pack(fill="x", padx=SPACE_3, pady=(0, SPACE_2))

        self.sec_ov_lbl = ctk.CTkLabel(
            self.card_overlay,
            text=t("settings.sec_overlay"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.sec_ov_lbl.pack(fill="x", padx=SPACE_2, pady=(SPACE_1, 4))

        row_ov_on = ctk.CTkFrame(self.card_overlay, fg_color="transparent")
        row_ov_on.pack(fill="x", padx=SPACE_2, pady=3)
        self.overlay_var = ctk.BooleanVar(value=bool(self.cfg.data.get("overlay_enabled", True)))
        self.overlay_switch = AnimatedSwitch(
            row_ov_on,
            text=t("settings.overlay_toggle"),
            variable=self.overlay_var,
            font=self.fonts["body"],
            motion=self.motion,
            command=self._handle_overlay_toggle,
        )
        self.overlay_switch.pack(side="left")

        row_pos = ctk.CTkFrame(self.card_overlay, fg_color="transparent")
        row_pos.pack(fill="x", padx=SPACE_2, pady=4)
        self.pos_lbl = ctk.CTkLabel(
            row_pos, text=t("settings.overlay_pos"), font=self.fonts["body"], text_color=COLORS["text"]
        )
        self.pos_lbl.pack(side="left")

        p_map = self._pos_labels()
        self.pos_var = ctk.StringVar(value=p_map.get(self.cfg.data.get("overlay_position", "top_right"), p_map["top_right"]))
        self.pos_menu = ctk.CTkOptionMenu(
            row_pos,
            values=list(p_map.values()),
            variable=self.pos_var,
            width=180,
            height=28,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            button_color=COLORS["surface_hover"],
            button_hover_color=COLORS["border"],
            dropdown_fg_color=COLORS["surface"],
            dropdown_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=self._handle_pos,
        )
        self.pos_menu.pack(side="right")

        row_op = ctk.CTkFrame(self.card_overlay, fg_color="transparent")
        row_op.pack(fill="x", padx=SPACE_2, pady=(4, SPACE_1))
        self.op_lbl = ctk.CTkLabel(
            row_op, text=t("settings.overlay_opacity"), font=self.fonts["body"], text_color=COLORS["text"]
        )
        self.op_lbl.pack(side="left")

        cur_op = max(70, min(100, int(self.cfg.data.get("overlay_opacity", 95))))
        self.op_val_lbl = ctk.CTkLabel(
            row_op, text=f"{cur_op}%", width=44, font=self.fonts["mono_key"], text_color=COLORS["text_muted"]
        )
        self.op_val_lbl.pack(side="right")

        self.op_slider = ctk.CTkSlider(
            row_op,
            from_=70,
            to=100,
            number_of_steps=6,
            width=200,
            fg_color=COLORS["surface_alt"],
            progress_color=COLORS["accent"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
            command=self._handle_opacity,
        )
        self.op_slider.set(cur_op)
        self.op_slider.pack(side="right", padx=(0, SPACE_1))

    def apply_theme_and_texts(self) -> None:
        """Re-apply theme colors and language strings immediately without restart."""
        self.configure(fg_color=COLORS["background"])
        self.back_btn.configure(
            text=t("action.back"),
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
        )
        self.title_lbl.configure(text=t("settings.title"), text_color=COLORS["text"])
        self.card_appearance.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.card_overlay.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.sec_app_lbl.configure(text=t("settings.sec_appearance"), text_color=COLORS["text_muted"])
        self.sec_ov_lbl.configure(text=t("settings.sec_overlay"), text_color=COLORS["text_muted"])

        self.lang_lbl.configure(text=t("settings.language"), text_color=COLORS["text"])
        self.theme_lbl.configure(text=t("settings.theme"), text_color=COLORS["text"])
        self.style_lbl.configure(text=t("settings.label_style"), text_color=COLORS["text"])
        self.pos_lbl.configure(text=t("settings.overlay_pos"), text_color=COLORS["text"])
        self.op_lbl.configure(text=t("settings.overlay_opacity"), text_color=COLORS["text"])
        self.op_val_lbl.configure(text_color=COLORS["text_muted"])

        t_map = self._theme_labels()
        theme_values = [t_map["auto"], t_map["dark"], t_map["light"]]
        # Setting values recreates the internal buttons, even when unchanged.
        if self.theme_seg.cget("values") != theme_values:
            self.theme_seg.configure(values=theme_values)
        selected_theme = t_map.get(self.cfg.data.get("theme_mode", "auto"), t_map["auto"])
        if self.theme_var.get() != selected_theme:
            self.theme_var.set(selected_theme)

        p_map = self._pos_labels()
        self.pos_menu.configure(values=list(p_map.values()))
        self.pos_var.set(p_map.get(self.cfg.data.get("overlay_position", "top_right"), p_map["top_right"]))

        for seg in (self.lang_seg, self.theme_seg, self.style_seg):
            seg.configure(
                fg_color=COLORS["surface_alt"],
                selected_color=COLORS["accent"],
                selected_hover_color=COLORS["accent_hover"],
                unselected_color=COLORS["surface_alt"],
                unselected_hover_color=COLORS["surface_hover"],
                text_color=COLORS["text"],
            )

        on_anim = bool(self.anim_var.get())
        self.anim_switch.configure(
            text=t("settings.animations"),
            text_color=COLORS["text"],
            progress_color=COLORS["accent"],
            button_color=COLORS["accent"] if on_anim else COLORS["surface"],
            button_hover_color=COLORS["accent_hover"] if on_anim else COLORS["surface_hover"],
            fg_color=COLORS["surface_alt"],
            border_color=COLORS["border"],
        )

        on_ov = bool(self.overlay_var.get())
        self.overlay_switch.configure(
            text=t("settings.overlay_toggle"),
            text_color=COLORS["text"],
            progress_color=COLORS["accent"],
            button_color=COLORS["accent"] if on_ov else COLORS["surface"],
            button_hover_color=COLORS["accent_hover"] if on_ov else COLORS["surface_hover"],
            fg_color=COLORS["surface_alt"],
            border_color=COLORS["border"],
        )

        self.pos_menu.configure(
            fg_color=COLORS["surface_alt"],
            button_color=COLORS["surface_hover"],
            button_hover_color=COLORS["border"],
            dropdown_fg_color=COLORS["surface"],
            dropdown_hover_color=COLORS["surface_hover"],
            text_color=COLORS["text"],
        )
        self.op_slider.configure(
            fg_color=COLORS["surface_alt"],
            progress_color=COLORS["accent"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
        )

    def _handle_language(self, label: str) -> None:
        lang = LANG_KEYS.get(label, "en")
        self.cfg.data["language"] = lang
        self.cfg.save()
        self.on_language_changed(lang)

    def _handle_theme(self, label: str) -> None:
        rev = {v: k for k, v in self._theme_labels().items()}
        mode = rev.get(label, "auto")
        self.cfg.data["theme_mode"] = mode
        self.cfg.save()
        self.on_theme_changed(mode)

    def _handle_label_style(self, label: str) -> None:
        style = "ps" if label == "PlayStation" else "xbox"
        self.cfg.data["label_style"] = style
        self.cfg.save()
        self.on_label_style_changed(style)

    def _handle_animations_toggle(self) -> None:
        on_anim = bool(self.anim_var.get())
        self.anim_switch.configure(
            button_color=COLORS["accent"] if on_anim else COLORS["surface"],
            button_hover_color=COLORS["accent_hover"] if on_anim else COLORS["surface_hover"],
        )
        self.cfg.data["animations_enabled"] = on_anim
        self.cfg.save()
        self.on_animations_changed(on_anim)

    def _handle_overlay_toggle(self) -> None:
        on_ov = bool(self.overlay_var.get())
        self.overlay_switch.configure(
            button_color=COLORS["accent"] if on_ov else COLORS["surface"],
            button_hover_color=COLORS["accent_hover"] if on_ov else COLORS["surface_hover"],
        )
        self.cfg.data["overlay_enabled"] = on_ov
        self.cfg.save()
        self.on_overlay_changed()

    def _handle_pos(self, label: str) -> None:
        rev = {v: k for k, v in self._pos_labels().items()}
        pos = rev.get(label, "top_right")
        self.cfg.data["overlay_position"] = pos
        self.cfg.data["overlay_coords"] = None
        self.cfg.save()
        self.on_overlay_changed()

    def _handle_opacity(self, value: float) -> None:
        pct = int(round(value / 5.0) * 5)
        self.op_val_lbl.configure(text=f"{pct}%")
        self.cfg.data["overlay_opacity"] = pct
        self.cfg.save()
        self.on_overlay_changed()
