"""About page: version, tagline, author, MIT license, 3-column component table, and sanitized diagnostics."""

from __future__ import annotations

import os
import platform
import webbrowser
from typing import Any, Callable

import customtkinter as ctk

from app_info import (
    APP_AUTHOR,
    APP_LICENSE,
    APP_NAME,
    APP_VERSION,
    AUTHOR_URL,
    ISSUES_URL,
    read_bundled_doc,
)
from core.config_manager import ConfigManager
from core.logger import get_log_dir
from core.scrcpy_manager import ScrcpyManager
from i18n import t
from theme import COLORS, CORNER_RADIUS, SPACE_1, SPACE_2, SPACE_3
from ui.dialogs import _fit_and_center_modal
from ui.widgets import configure_batched_scroll

THIRD_PARTY_COMPONENTS: tuple[tuple[str, str, str, str], ...] = (
    ("scrcpy (v5.1)", "Apache-2.0", "github.com/Genymobile/scrcpy", "https://github.com/Genymobile/scrcpy"),
    ("adb (Platform-Tools)", "Apache-2.0", "developer.android.com", "https://developer.android.com/tools/releases/platform-tools"),
    ("ViGEmBus (v1.22.0)", "BSD-3-Clause", "github.com/nefarius/ViGEmBus", "https://github.com/nefarius/ViGEmBus"),
    ("vgamepad", "MIT", "github.com/yannbouteiller/vgamepad", "https://github.com/yannbouteiller/vgamepad"),
    ("keyboard", "MIT", "github.com/boppreh/keyboard", "https://github.com/boppreh/keyboard"),
    ("CustomTkinter", "MIT", "github.com/TomSchimansky/CustomTkinter", "https://github.com/TomSchimansky/CustomTkinter"),
    ("darkdetect", "BSD-3-Clause", "github.com/albertosottile/darkdetect", "https://github.com/albertosottile/darkdetect"),
    ("packaging", "Apache-2.0 / BSD-2-Clause", "github.com/pypa/packaging", "https://github.com/pypa/packaging"),
    ("Python Runtime", "PSF-2.0", "python.org/psf/license", "https://www.python.org/psf/license/"),
    ("Tcl/Tk Runtime", "Tcl/Tk (BSD-style)", "tcl-lang.org/software/tcltk", "https://www.tcl-lang.org/software/tcltk/license.html"),
)


def build_diagnostic_info(
    cfg: ConfigManager,
    scrcpy_mgr: ScrcpyManager,
    vigembus_ok: bool,
) -> str:
    """Build sanitized diagnostic text (no IP addresses, usernames, or private paths)."""
    scrcpy_ver, adb_ver = scrcpy_mgr.get_versions()
    win_ver = f"Windows {platform.release()} ({platform.version()})"
    return "\n".join(
        [
            f"App: {APP_NAME} {APP_VERSION}",
            f"OS: {win_ver}",
            f"scrcpy: {scrcpy_ver}",
            f"adb: {adb_ver}",
            f"ViGEmBus: {'OK' if vigembus_ok else 'Unavailable'}",
            f"Language: {cfg.data.get('language', 'en')}",
            f"Theme: {cfg.data.get('theme_mode', 'auto')}",
        ]
    )


class TextDocDialog(ctk.CTkToplevel):
    """Modal viewer for bundled LICENSE and THIRD_PARTY_LICENSES.md."""

    def __init__(self, parent: Any, title: str, content: str, fonts: dict[str, tuple]) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.configure(fg_color=COLORS["background"])
        self.transient(parent)
        self.grab_set()

        pad = SPACE_3
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=pad, pady=(SPACE_1, pad))
        ctk.CTkButton(
            btn_row,
            text=t("action.got_it"),
            width=110,
            height=34,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["on_accent"],
            font=fonts["body_bold"],
            command=self.destroy,
        ).pack(side="right")

        box = ctk.CTkTextbox(
            self,
            width=560,
            height=340,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=fonts["small"],
        )
        box.pack(side="top", fill="both", expand=True, padx=pad, pady=(pad, 0))
        box.insert("1.0", content)
        box.configure(state="disabled")

        _fit_and_center_modal(self, parent, min_width=600)


class AboutPage(ctk.CTkFrame):
    """Displays version, tagline, author, license links, 3-column component table, and diagnostics."""

    def __init__(
        self,
        master: Any,
        config_manager: ConfigManager,
        scrcpy_manager: ScrcpyManager,
        fonts: dict[str, tuple],
        on_back: Callable[[], None],
    ) -> None:
        super().__init__(master, fg_color=COLORS["background"], corner_radius=0)
        self.cfg = config_manager
        self.scrcpy = scrcpy_manager
        self.fonts = fonts
        self.on_back = on_back
        self._table_rows: list[tuple[ctk.CTkLabel, ctk.CTkLabel, ctk.CTkButton]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=SPACE_3, pady=(SPACE_3, SPACE_1))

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
            header, text=t("about.title"), font=self.fonts["title"], text_color=COLORS["text"]
        )
        self.title_lbl.pack(side="left", padx=(SPACE_2, 0))

        self.scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=COLORS["background"],
            scrollbar_button_color=COLORS["surface_hover"],
            scrollbar_button_hover_color=COLORS["border"],
        )
        self.scroll.pack(fill="both", expand=True, padx=SPACE_3, pady=(SPACE_1, SPACE_2))
        configure_batched_scroll(self.scroll)

        # Main info card
        self.info_card = ctk.CTkFrame(
            self.scroll,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.info_card.pack(fill="x", pady=(0, SPACE_2))

        self.app_name_lbl = ctk.CTkLabel(
            self.info_card,
            text=f"{APP_NAME}  —  {t('about.version', version=APP_VERSION)}",
            font=self.fonts["brand"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.app_name_lbl.pack(fill="x", padx=SPACE_2, pady=(SPACE_2, 2))

        self.tagline_lbl = ctk.CTkLabel(
            self.info_card,
            text=t("about.tagline"),
            font=self.fonts["body"],
            text_color=COLORS["text"],
            anchor="w",
        )
        self.tagline_lbl.pack(fill="x", padx=SPACE_2, pady=(0, 6))

        author_row = ctk.CTkFrame(self.info_card, fg_color="transparent")
        author_row.pack(fill="x", padx=SPACE_2, pady=2)
        self.author_lbl = ctk.CTkLabel(
            author_row,
            text=t("about.author", author=APP_AUTHOR),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
        )
        self.author_lbl.pack(side="left")

        self.author_link = ctk.CTkButton(
            author_row,
            text=AUTHOR_URL,
            height=22,
            fg_color="transparent",
            hover_color=COLORS["surface_hover"],
            text_color=COLORS["accent_text"],
            font=self.fonts["small"],
            command=lambda: webbrowser.open(AUTHOR_URL),
        )
        self.author_link.pack(side="left", padx=(SPACE_1, 0))

        self.license_lbl = ctk.CTkLabel(
            self.info_card,
            text=t("about.license", license=APP_LICENSE),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.license_lbl.pack(fill="x", padx=SPACE_2, pady=(2, SPACE_1))

        btn_bar = ctk.CTkFrame(self.info_card, fg_color="transparent")
        btn_bar.pack(fill="x", padx=SPACE_2, pady=(4, SPACE_2))

        self.mit_btn = self._make_btn(btn_bar, t("about.view_license"), self._open_mit)
        self.mit_btn.pack(side="left", padx=(0, SPACE_1))

        self.tp_btn = self._make_btn(btn_bar, t("about.view_third_party"), self._open_third_party)
        self.tp_btn.pack(side="left", padx=(0, SPACE_1))

        self.issue_btn = self._make_btn(btn_bar, t("about.report_issue"), lambda: webbrowser.open(ISSUES_URL))
        self.issue_btn.pack(side="left")

        # 3-Column Components Table Card
        self.comp_card = ctk.CTkFrame(
            self.scroll,
            fg_color=COLORS["surface"],
            corner_radius=CORNER_RADIUS,
            border_width=1,
            border_color=COLORS["border"],
        )
        self.comp_card.pack(fill="x", pady=(0, SPACE_2))

        self.comp_sec_lbl = ctk.CTkLabel(
            self.comp_card,
            text=t("about.third_party_title"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.comp_sec_lbl.pack(fill="x", padx=SPACE_2, pady=(SPACE_2, 6))

        table = ctk.CTkFrame(self.comp_card, fg_color="transparent")
        table.pack(fill="x", padx=SPACE_2, pady=(0, SPACE_2))
        table.grid_columnconfigure(0, weight=2)
        table.grid_columnconfigure(1, weight=2)
        table.grid_columnconfigure(2, weight=3)

        small_bold = (self.fonts["small"][0], self.fonts["small"][1], "bold")
        self.col_comp_lbl = ctk.CTkLabel(
            table, text=t("about.col_component"), font=small_bold, text_color=COLORS["text_muted"], anchor="w"
        )
        self.col_lic_lbl = ctk.CTkLabel(
            table, text=t("about.col_license"), font=small_bold, text_color=COLORS["text_muted"], anchor="w"
        )
        self.col_src_lbl = ctk.CTkLabel(
            table, text=t("about.col_source"), font=small_bold, text_color=COLORS["text_muted"], anchor="w"
        )
        self.col_comp_lbl.grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.col_lic_lbl.grid(row=0, column=1, sticky="w", padx=(SPACE_1, 0), pady=(0, 4))
        self.col_src_lbl.grid(row=0, column=2, sticky="w", padx=(SPACE_1, 0), pady=(0, 4))

        for r_idx, (comp_name, lic_name, src_label, src_url) in enumerate(THIRD_PARTY_COMPONENTS, start=1):
            c_lbl = ctk.CTkLabel(
                table, text=comp_name, font=self.fonts["small"], text_color=COLORS["text"], anchor="w"
            )
            l_lbl = ctk.CTkLabel(
                table, text=lic_name, font=self.fonts["small"], text_color=COLORS["text_muted"], anchor="w"
            )
            s_btn = ctk.CTkButton(
                table,
                text=src_label,
                height=22,
                anchor="w",
                fg_color="transparent",
                hover_color=COLORS["surface_hover"],
                text_color=COLORS["accent_text"],
                font=self.fonts["small"],
                command=lambda u=src_url: webbrowser.open(u),
            )
            c_lbl.grid(row=r_idx, column=0, sticky="w", pady=1)
            l_lbl.grid(row=r_idx, column=1, sticky="w", padx=(SPACE_1, 0), pady=1)
            s_btn.grid(row=r_idx, column=2, sticky="w", padx=(SPACE_1, 0), pady=1)
            self._table_rows.append((c_lbl, l_lbl, s_btn))

        # Diagnostics row
        diag_row = ctk.CTkFrame(self.scroll, fg_color="transparent")
        diag_row.pack(fill="x", pady=(0, SPACE_2))

        self.diag_btn = self._make_btn(diag_row, t("about.copy_diag"), self._copy_diagnostics)
        self.diag_btn.pack(side="left", padx=(0, SPACE_1))

        self.open_logs_btn = self._make_btn(diag_row, t("about.open_logs"), self._open_log_folder)
        self.open_logs_btn.pack(side="left")

        self.diag_status_lbl = ctk.CTkLabel(
            diag_row, text="", font=self.fonts["small"], text_color=COLORS["accent_text"]
        )
        self.diag_status_lbl.pack(side="left", padx=(SPACE_2, 0))

        # Trademark note
        self.trademark_lbl = ctk.CTkLabel(
            self.scroll,
            text=t("about.trademark"),
            font=self.fonts["small"],
            text_color=COLORS["text_muted"],
            anchor="w",
            justify="left",
            wraplength=580,
        )
        self.trademark_lbl.pack(fill="x", pady=(0, SPACE_2))

    def _make_btn(self, parent: Any, text: str, cmd: Callable[[], None]) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent,
            text=text,
            height=30,
            corner_radius=CORNER_RADIUS,
            fg_color=COLORS["surface_alt"],
            hover_color=COLORS["surface_hover"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text"],
            font=self.fonts["small"],
            command=cmd,
        )

    def _open_mit(self) -> None:
        TextDocDialog(self.winfo_toplevel(), t("about.view_license"), read_bundled_doc("LICENSE"), self.fonts)

    def _open_third_party(self) -> None:
        TextDocDialog(
            self.winfo_toplevel(), t("about.view_third_party"), read_bundled_doc("THIRD_PARTY_LICENSES.md"), self.fonts
        )

    def _open_log_folder(self) -> None:
        log_dir = get_log_dir()
        log_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(log_dir))  # type: ignore[attr-defined]
        except Exception:
            pass

    def _copy_diagnostics(self) -> None:
        vigem_ok = False
        try:
            import vgamepad as vg  # noqa: F401
            vigem_ok = True
        except Exception:
            vigem_ok = False
        text = build_diagnostic_info(self.cfg, self.scrcpy, vigem_ok)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        self.diag_status_lbl.configure(text=t("about.copied_diag"), text_color=COLORS["accent_text"])

    def refresh_texts_and_theme(self) -> None:
        self.configure(fg_color=COLORS["background"])
        self.scroll.configure(
            fg_color=COLORS["background"],
            scrollbar_button_color=COLORS["surface_hover"],
            scrollbar_button_hover_color=COLORS["border"],
        )
        self.back_btn.configure(
            text=t("action.back"),
            fg_color=COLORS["surface"],
            hover_color=COLORS["surface_hover"],
            border_color=COLORS["border"],
            text_color=COLORS["text"],
        )
        self.title_lbl.configure(text=t("about.title"), text_color=COLORS["text"])
        self.info_card.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.app_name_lbl.configure(
            text=f"{APP_NAME}  —  {t('about.version', version=APP_VERSION)}", text_color=COLORS["text"]
        )
        self.tagline_lbl.configure(text=t("about.tagline"), text_color=COLORS["text"])
        self.author_lbl.configure(text=t("about.author", author=APP_AUTHOR), text_color=COLORS["text_muted"])
        self.author_link.configure(text_color=COLORS["accent_text"], hover_color=COLORS["surface_hover"])
        self.license_lbl.configure(text=t("about.license", license=APP_LICENSE), text_color=COLORS["text_muted"])
        self.mit_btn.configure(text=t("about.view_license"))
        self.tp_btn.configure(text=t("about.view_third_party"))
        self.issue_btn.configure(text=t("about.report_issue"))
        self.comp_card.configure(fg_color=COLORS["surface"], border_color=COLORS["border"])
        self.comp_sec_lbl.configure(text=t("about.third_party_title"), text_color=COLORS["text_muted"])
        self.col_comp_lbl.configure(text=t("about.col_component"), text_color=COLORS["text_muted"])
        self.col_lic_lbl.configure(text=t("about.col_license"), text_color=COLORS["text_muted"])
        self.col_src_lbl.configure(text=t("about.col_source"), text_color=COLORS["text_muted"])
        for c_lbl, l_lbl, s_btn in self._table_rows:
            c_lbl.configure(text_color=COLORS["text"])
            l_lbl.configure(text_color=COLORS["text_muted"])
            s_btn.configure(text_color=COLORS["accent_text"], hover_color=COLORS["surface_hover"])
        self.diag_btn.configure(text=t("about.copy_diag"))
        self.open_logs_btn.configure(text=t("about.open_logs"))
        self.diag_status_lbl.configure(text_color=COLORS["accent_text"])
        self.trademark_lbl.configure(text=t("about.trademark"), text_color=COLORS["text_muted"])
        for btn in (self.mit_btn, self.tp_btn, self.issue_btn, self.diag_btn, self.open_logs_btn):
            btn.configure(
                fg_color=COLORS["surface_alt"],
                hover_color=COLORS["surface_hover"],
                border_color=COLORS["border"],
                text_color=COLORS["text"],
            )
