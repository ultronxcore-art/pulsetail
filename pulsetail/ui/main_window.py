"""Main application window for PulseTail."""

from __future__ import annotations

import copy
import os
import subprocess
import sys
import threading
import tkinter as tk
from collections import deque
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Deque, Dict, List, Optional, Tuple

from ..cli import CliOptions
from ..highlighter import HighlightEngine
from ..models import (
    AppPreferences,
    FileStatus,
    TabShowThreshold,
)
from ..preferences import PreferencesManager
from ..updater import UpdateInfo, check_for_updates
from .dialogs import (
    AboutDialog,
    CliUsageDialog,
    HighlightingDialog,
    OptionsDialog,
    QuickTabSwitcherDialog,
    SplitViewDialog,
    TabGroupDialog,
    UpdateDialog,
    UpdateStatusDialog,
)
from .icons import clear_icon_cache, get_icon, get_rounded_rect_image
from .log_view import LogViewerTab
from .rounded import RoundedButton
from .theme import (
    ThemePalette,
    ThemedMenuPopup,
    apply_menu_theme,
    apply_popup_rounding,
    apply_ttk_theme,
    attach_tooltip,
    get_available_themes,
    get_palette,
)
from .win_dnd import WindowsFileDropHandler


class _TabPillCanvas(tk.Canvas):
    """Canvas-backed tab pill exposing its logical fill/border via cget."""

    def __init__(self, master: tk.Widget, pill_bg: str, pill_border: str, **kwargs: object) -> None:
        super().__init__(master, **kwargs)
        self._pill_bg = pill_bg
        self._pill_border = pill_border
        self._pill_radius = 8
        self._pill_img: Optional[tk.PhotoImage] = None
        self._inner: Optional[tk.Frame] = None

    def cget(self, key: str):  # type: ignore[override]
        if key in ("bg", "background"):
            return self._pill_bg
        if key == "highlightbackground":
            return self._pill_border
        return super().cget(key)

    def lift(self, aboveThis=None) -> None:  # type: ignore[override]
        tk.Misc.tkraise(self, aboveThis)


class MainWindow:
    """Top-level controller and window for PulseTail."""

    def __init__(self, root: tk.Tk, cli: CliOptions) -> None:
        self.root = root
        self.cli = cli
        self.config_path = cli.config_path
        self.prefs = PreferencesManager.load_from_file(self.config_path)
        self.palette: ThemePalette = get_palette(self.prefs.theme)
        self.highlighter = HighlightEngine(self.prefs.highlight_rules)

        self.tabs: List[LogViewerTab] = []
        self.active_index: int = -1
        self.split_mode: str = "none"
        self.split_indices: List[int] = [-1, -1]
        self.focused_pane: int = 0
        self.split_sync_scroll: bool = False
        self._syncing_scroll: bool = False
        self._quick_theme_menu: Optional[tk.Menu] = None
        self._tab_pills: List[tk.Frame] = []
        self._visible_tab_indices: List[int] = []
        self._tab_pill_widgets: List[Tuple[tk.Frame, tk.Label, tk.Label, tk.Label]] = []
        self._grp_btn_frame: Optional[tk.Frame] = None
        self._group_pills: List[Tuple[str, tk.Frame]] = []
        self._drop_target_group: Optional[str] = None
        self._drag_ghost_win: Optional[tk.Toplevel] = None
        self._drag_tab_index: Optional[int] = None
        self._drag_start_x: int = 0
        self._drag_start_y: int = 0
        self._dragging_tab: bool = False
        self._tab_anim_job: Optional[str] = None
        self._drag_widths: List[int] = []
        self._drag_pill_start_x: float = 0.0
        self._drag_pill_y: int = 3
        self._drag_pill_h: int = 20
        self._pill_current_x: dict[tk.Widget, float] = {}
        self._hovered_tab_index: Optional[int] = None
        self._tab_leave_job: Optional[str] = None
        self._tab_tooltip_job: Optional[str] = None
        self._tab_tooltip_win: Optional[tk.Toplevel] = None
        self._poll_job: Optional[str] = None
        self._drop_job: Optional[str] = None
        self._startup_update_job: Optional[str] = None
        self._update_poll_job: Optional[str] = None
        self._update_queue: Deque[Tuple[bool, Optional[UpdateInfo], Optional[str]]] = deque()
        self._update_check_in_progress: bool = False
        self._latest_update_info: Optional[UpdateInfo] = None
        self._status_flash_job: Optional[str] = None
        self._active_popup_owner: Optional[tk.Widget] = None
        self._tab_context_menu: Optional[tk.Menu] = None
        self._group_context_menu: Optional[tk.Menu] = None
        self._menu_popup = ThemedMenuPopup(
            self.root,
            self.palette,
            on_outside_click=self._handle_popup_outside_click,
            on_close=self._clear_menu_button_highlight,
        )

        self.root.title("PulseTail")
        self._apply_window_icon()
        apply_ttk_theme(self.root, self.palette)
        self._apply_window_geometry()
        self.root.attributes("-topmost", self.prefs.always_on_top)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_app)

        self._build_menu()
        self._build_layout()
        self._bind_shortcuts()

        self._drop_handler = WindowsFileDropHandler(self.root)
        self._drop_handler.attach()

        # Open CLI-specified files or restore previous session files.
        initial_files = cli.files if cli.files else [p for p in self.prefs.open_files if os.path.exists(p)]
        for path in initial_files:
            self.open_file(path, activate=False)
        if self.tabs:
            idx = min(max(0, self.prefs.current_tab_index), len(self.tabs) - 1)
            self.select_tab(idx)

        self._refresh_empty_state()
        self._sync_controls_from_active()
        self._schedule_poll()
        self._schedule_drop_poll()
        if self.prefs.check_updates_on_startup and getattr(sys, "frozen", False):
            self._startup_update_job = self.root.after(
                1500, lambda: self._start_update_check(silent=True)
            )

    # ------------------------------------------------------------------
    # Window geometry & tiling
    # ------------------------------------------------------------------
    def _apply_window_icon(self) -> None:
        base = getattr(sys, "_MEIPASS", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
        assets_dir = os.path.join(base, "pulsetail", "assets")
        icon_path = os.path.join(assets_dir, "pulsetail.ico")
        if os.path.exists(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except tk.TclError:
                pass
        self._icon_photos: List[tk.PhotoImage] = []
        for sz in (256, 48, 32, 16):
            png_path = os.path.join(assets_dir, f"pulsetail_{sz}.png")
            if os.path.exists(png_path):
                try:
                    self._icon_photos.append(tk.PhotoImage(file=png_path))
                except tk.TclError:
                    pass
        if self._icon_photos:
            try:
                self.root.iconphoto(True, *self._icon_photos)
            except tk.TclError:
                pass

    def _apply_window_geometry(self) -> None:
        if self.cli.window_position:
            x, y, w, h = self.cli.window_position
            self.root.geometry(f"{w}x{h}+{x}+{y}")
        elif (
            self.cli.tile_window_count
            and self.cli.tile_window_index is not None
            and self.cli.tile_window_count > 0
        ):
            self._tile_vertical_slice(self.cli.tile_window_index, self.cli.tile_window_count)
        elif self.prefs.save_window_position:
            g = self.prefs.geometry
            self.root.geometry(f"{g.width}x{g.height}+{g.x}+{g.y}")
        else:
            self.root.geometry("1080x700")

        state = self.cli.window_state or (
            self.prefs.geometry.state if self.prefs.save_window_position else "normal"
        )
        if state == "maximized":
            try:
                self.root.state("zoomed")
            except tk.TclError:
                pass
        elif state == "minimized":
            self.root.iconify()

    def _tile_vertical_slice(self, index: int, count: int) -> None:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight() - 48
        slice_h = max(120, sh // count)
        y = max(0, min(index, count - 1) * slice_h)
        self.root.geometry(f"{sw}x{slice_h}+0+{y}")

    # ------------------------------------------------------------------
    # Menu & Layout
    # ------------------------------------------------------------------
    def _build_menu(self) -> None:
        self.menubar = tk.Menu(self.root)

        # File
        file_menu = tk.Menu(self.menubar, tearoff=0)
        file_menu.add_command(label="Open...", accelerator="Ctrl+O", command=self._open_file_dialog)
        self.recent_menu = tk.Menu(file_menu, tearoff=0)
        file_menu.add_cascade(label="Open Recent File", menu=self.recent_menu)
        file_menu.add_separator()
        file_menu.add_command(label="Close", accelerator="Ctrl+W", command=self.close_active_tab)
        file_menu.add_command(label="Close Others", command=self.close_other_tabs)
        file_menu.add_command(label="Close All", command=self.close_all_tabs)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close_app)
        self.menubar.add_cascade(label="File", menu=file_menu)

        # Edit
        edit_menu = tk.Menu(self.menubar, tearoff=0)
        edit_menu.add_command(label="Copy", accelerator="Ctrl+C", command=self._copy_active)
        edit_menu.add_separator()
        edit_menu.add_command(
            label="Find...",
            accelerator="Ctrl+F",
            command=lambda: self._open_search(filter_mode=False),
        )
        edit_menu.add_command(
            label="Filter...",
            accelerator="Ctrl+Shift+F",
            command=lambda: self._open_search(filter_mode=True),
        )
        edit_menu.add_command(label="Find Next", accelerator="F3", command=self._find_next)
        edit_menu.add_command(label="Find Previous", accelerator="Shift+F3", command=self._find_prev)
        edit_menu.add_separator()
        edit_menu.add_command(label="Clear View", accelerator="Ctrl+L", command=self._clear_active_view)
        self.menubar.add_cascade(label="Edit", menu=edit_menu)

        # View
        view_menu = tk.Menu(self.menubar, tearoff=0)
        self.follow_var = tk.BooleanVar(value=True)
        view_menu.add_checkbutton(
            label="Follow Tail",
            variable=self.follow_var,
            command=self._toggle_follow_tail,
        )
        enc_menu = tk.Menu(view_menu, tearoff=0)
        self.encoding_var = tk.StringVar(value="UTF-8")
        enc_menu.add_radiobutton(
            label="UTF-8",
            variable=self.encoding_var,
            value="UTF-8",
            command=lambda: self._set_active_encoding("utf-8"),
        )
        enc_menu.add_radiobutton(
            label="ANSI",
            variable=self.encoding_var,
            value="ANSI",
            command=lambda: self._set_active_encoding("ansi"),
        )
        enc_menu.add_radiobutton(
            label="ASCII",
            variable=self.encoding_var,
            value="ASCII",
            command=lambda: self._set_active_encoding("ascii"),
        )
        view_menu.add_cascade(label="Encoding", menu=enc_menu)
        view_menu.add_separator()
        view_menu.add_command(
            label="Quick Switch Tab...",
            accelerator="Ctrl+P",
            command=self._open_quick_tab_switcher,
        )
        view_menu.add_separator()
        view_menu.add_command(label="Reload", accelerator="F5", command=self._reload_active_tab)
        view_menu.add_command(label="Jump to Top", command=self._jump_top)
        view_menu.add_command(label="Jump to Bottom", command=self._jump_bottom)
        view_menu.add_separator()
        self.always_on_top_var = tk.BooleanVar(value=self.prefs.always_on_top)
        view_menu.add_checkbutton(
            label="Always on Top",
            variable=self.always_on_top_var,
            command=self._toggle_always_on_top,
        )
        self.hide_menu_var = tk.BooleanVar(value=self.prefs.hide_main_menu)
        view_menu.add_checkbutton(
            label="Hide Main Menu (Alt+M)",
            variable=self.hide_menu_var,
            command=self._toggle_menu_visibility,
        )
        self.theme_var = tk.StringVar(value=self.palette.name)
        theme_menu = tk.Menu(view_menu, tearoff=0)
        for t_palette in get_available_themes():
            theme_menu.add_radiobutton(
                label=t_palette.label,
                variable=self.theme_var,
                value=t_palette.name,
                command=lambda tn=t_palette.name: self._select_theme(tn),
            )
        self.theme_menu = theme_menu
        view_menu.add_cascade(label="Theme", menu=theme_menu)
        view_menu.add_separator()
        view_menu.add_command(label="Top Half", command=lambda: self._tile_vertical_slice(0, 2))
        view_menu.add_command(label="Bottom Half", command=lambda: self._tile_vertical_slice(1, 2))
        view_menu.add_command(label="1 Top Third", command=lambda: self._tile_vertical_slice(0, 3))
        view_menu.add_command(label="2 Middle Third", command=lambda: self._tile_vertical_slice(1, 3))
        view_menu.add_command(label="3 Bottom Third", command=lambda: self._tile_vertical_slice(2, 3))
        view_menu.add_separator()
        view_menu.add_command(label="Split Side by Side", command=lambda: self.set_split_mode("horizontal"))
        view_menu.add_command(label="Split Top & Bottom", command=lambda: self.set_split_mode("vertical"))
        view_menu.add_command(label="Swap Split Panes", command=self.swap_split_panes)
        view_menu.add_command(label="Close Split", command=lambda: self.set_split_mode("none"))
        self.menubar.add_cascade(label="View", menu=view_menu)

        # Preferences
        pref_menu = tk.Menu(self.menubar, tearoff=0)
        pref_menu.add_command(label="Options...", command=self._open_options_dialog)
        pref_menu.add_command(label="Highlighting...", command=self._open_highlighting_dialog)
        self.active_highlight_preset_var = tk.StringVar(value=self.prefs.active_highlight_preset)
        self.highlight_preset_menu = tk.Menu(
            pref_menu, tearoff=0, postcommand=self._populate_highlight_preset_menu
        )
        pref_menu.add_cascade(label="Highlight Presets", menu=self.highlight_preset_menu)
        pref_menu.add_separator()
        pref_menu.add_command(label="Load from File...", command=self._load_prefs_file)
        pref_menu.add_command(label="Save to File...", command=self._save_prefs_file)
        pref_menu.add_separator()
        pref_menu.add_command(label="Load from Registry", command=self._load_prefs_registry)
        pref_menu.add_command(label="Save to Registry", command=self._save_prefs_registry)
        self.menubar.add_cascade(label="Preferences", menu=pref_menu)

        # Help
        help_menu = tk.Menu(self.menubar, tearoff=0)
        help_menu.add_command(
            label="Command Line Usage...",
            command=lambda: CliUsageDialog(self.root, self.palette),
        )
        help_menu.add_command(
            label="Check for Updates...",
            command=lambda: self._start_update_check(silent=False),
        )
        help_menu.add_separator()
        help_menu.add_command(
            label="About PulseTail",
            command=lambda: AboutDialog(
                self.root,
                self.palette,
                on_check_updates=lambda: self._start_update_check(silent=False),
            ),
        )
        self.menubar.add_cascade(label="Help", menu=help_menu)

        self._rebuild_recent_menu()
        self._build_custom_menubar(
            [
                ("File", file_menu),
                ("Edit", edit_menu),
                ("View", view_menu),
                ("Preferences", pref_menu),
                ("Help", help_menu),
            ]
        )
        apply_menu_theme(self.menubar, self.palette)

    def _build_custom_menubar(self, entries: List[Tuple[str, tk.Menu]]) -> None:
        self.custom_menubar = tk.Frame(self.root, bg=self.palette.bg_root)
        row = tk.Frame(self.custom_menubar, bg=self.palette.bg_root)
        row.pack(side=tk.TOP, fill=tk.X)
        self._custom_menubar_row = row
        self._custom_menubar_sep = tk.Frame(self.custom_menubar, bg=self.palette.border, height=1)
        self._custom_menubar_sep.pack(side=tk.BOTTOM, fill=tk.X)
        self._menu_buttons: List[tk.Label] = []
        for label, submenu in entries:
            btn = tk.Label(
                row,
                text=label,
                font=("Segoe UI", 9),
                padx=8,
                pady=3,
                bd=0,
                relief="flat",
                cursor="arrow",
            )
            btn.pack(side=tk.LEFT)
            btn.bind(
                "<Button-1>",
                lambda _e, w=btn, m=submenu: self._popup_custom_menu(w, m),
            )
            btn.bind(
                "<Enter>",
                lambda _e, w=btn: w.configure(bg=self.palette.bg_elevated),
            )
            btn.bind(
                "<Leave>",
                lambda _e, w=btn: w.configure(
                    bg=self.palette.bg_elevated
                    if self._active_popup_owner is w
                    else self.palette.bg_root
                ),
            )
            self._menu_buttons.append(btn)
        self._quick_switch_pill = RoundedButton(
            row,
            text="Quick Switch  Ctrl+P",
            icon_name="search",
            icon_size=13,
            height=22,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.bg_root,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._open_quick_tab_switcher,
        )
        self._quick_switch_pill.pack(side=tk.RIGHT, padx=(4, 8), pady=3)
        attach_tooltip(self._quick_switch_pill, "Quick Switch Tab (Ctrl+P)")
        self._style_custom_menubar()

    @property
    def _active_popup(self) -> Optional[tk.Toplevel]:
        return self._menu_popup.active_popup

    def _clear_menu_button_highlight(self) -> None:
        if self._active_popup_owner is not None:
            try:
                self._active_popup_owner.configure(bg=self.palette.bg_root)
            except tk.TclError:
                pass
            self._active_popup_owner = None

    def _handle_popup_outside_click(self, x_root: int, y_root: int) -> bool:
        for btn in self._menu_buttons:
            if ThemedMenuPopup._point_in_widget(btn, x_root, y_root):
                btn.event_generate("<Button-1>")
                return True
        return False

    def _popup_custom_menu(self, widget: tk.Widget, menu: tk.Menu) -> str:
        if self._menu_popup.is_open and self._active_popup_owner is widget:
            self._menu_popup.close()
            return "break"

        self._menu_popup.close()
        x = widget.winfo_rootx()
        y = widget.winfo_rooty() + widget.winfo_height()
        widget.configure(bg=self.palette.bg_elevated)
        self._active_popup_owner = widget
        self._menu_popup.show(menu, x, y)
        return "break"

    def _close_custom_popups(self) -> None:
        self._menu_popup.close()

    def _style_custom_menubar(self) -> None:
        self.custom_menubar.configure(bg=self.palette.bg_root)
        self._custom_menubar_row.configure(bg=self.palette.bg_root)
        self._custom_menubar_sep.configure(bg=self.palette.border)
        for btn in self._menu_buttons:
            btn.configure(
                bg=self.palette.bg_root,
                fg=self.palette.fg_primary,
            )
        if hasattr(self, "_quick_switch_pill"):
            self._quick_switch_pill.update_appearance(
                parent_bg=self.palette.bg_root,
                fill=self.palette.bg_surface,
                fill_hover=self.palette.bg_elevated,
                border=self.palette.border,
                border_hover=self.palette.accent,
                fg=self.palette.fg_muted,
                fg_hover=self.palette.fg_primary,
                icon_color=self.palette.fg_muted,
                icon_color_hover=self.palette.fg_primary,
            )

    def _sync_menubar_visibility(self) -> None:
        if self.prefs.hide_main_menu:
            self.root.config(menu="")
            self.custom_menubar.pack_forget()
            if hasattr(self, "menu_hamburger_btn"):
                self.menu_hamburger_btn.pack(side=tk.LEFT, padx=(0, 4), before=self.open_tool_btn)
            return
        if hasattr(self, "menu_hamburger_btn"):
            self.menu_hamburger_btn.pack_forget()
        self.root.config(menu="")
        if hasattr(self, "toolbar_quick_switch_btn"):
            self.toolbar_quick_switch_btn.pack_forget()
        self.custom_menubar.pack(side=tk.TOP, fill=tk.X, before=self.toolbar)

    def _make_toolbar_sep(self) -> tk.Frame:
        sep = tk.Frame(self.toolbar, bg=self.palette.border, width=1, height=20)
        sep.pack(side=tk.LEFT, padx=6, pady=2)
        self._toolbar_seps.append(sep)
        return sep

    def _build_layout(self) -> None:
        # Compact Modern Classic Pro toolbar (Print 2 layout)
        self._toolbar_seps: List[tk.Frame] = []
        self.toolbar = ttk.Frame(self.root, style="Surface.TFrame", padding=(8, 5))
        self.toolbar.pack(side=tk.TOP, fill=tk.X)
        self._toolbar_sep = tk.Frame(self.root, bg=self.palette.border, height=1)
        self._toolbar_sep.pack(side=tk.TOP, fill=tk.X)
        self._sync_menubar_visibility()

        self.menu_hamburger_btn = RoundedButton(
            self.toolbar,
            text="",
            icon_name="menu",
            icon_size=14,
            height=26,
            pad_x=7,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            command=self._toggle_menu_shortcut,
        )
        attach_tooltip(self.menu_hamburger_btn, "Show / Hide Menu Bar (Alt+M)")

        # Group 1: File actions (Open | Reload | Clear)
        self.open_tool_btn = RoundedButton(
            self.toolbar,
            text="Open",
            icon_name="open",
            icon_size=14,
            height=26,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            command=self._open_file_dialog,
        )
        self.open_tool_btn.pack(side=tk.LEFT, padx=(0, 3))
        attach_tooltip(self.open_tool_btn, "Open log file(s) (Ctrl+O)")

        self.reload_tool_btn = RoundedButton(
            self.toolbar,
            text="",
            icon_name="reload",
            icon_size=14,
            height=26,
            pad_x=6,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            command=self._reload_active_tab,
        )
        self.reload_tool_btn.pack(side=tk.LEFT, padx=(0, 3))
        attach_tooltip(self.reload_tool_btn, "Reload active file from disk (F5)")

        self.clear_tool_btn = RoundedButton(
            self.toolbar,
            text="",
            icon_name="clear",
            icon_size=14,
            height=26,
            pad_x=6,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            command=self._clear_active_view,
        )
        self.clear_tool_btn.pack(side=tk.LEFT)
        attach_tooltip(self.clear_tool_btn, "Clear view buffer (Ctrl+L)")

        self._make_toolbar_sep()

        # Group 2: Live Follow Tail pill (TRUE anti-aliased rounded blue pill!)
        self.follow_tool_btn = RoundedButton(
            self.toolbar,
            text="Follow",
            icon_name="follow",
            icon_size=14,
            height=26,
            pad_x=10,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.accent,
            fill_hover=self.palette.accent_hover,
            border=self.palette.accent,
            border_hover=self.palette.accent_hover,
            fg=self.palette.accent_fg,
            font_spec=("Segoe UI", 9, "bold"),
            style_tag="PillActive.TButton",
            command=self._toggle_follow_tail,
        )
        self.follow_tool_btn.pack(side=tk.LEFT)
        attach_tooltip(self.follow_tool_btn, "Follow Tail: auto-scroll to newest lines")

        self._make_toolbar_sep()

        # Group 3: Highlight | Preset | Find | Split
        self.hl_tool_btn = RoundedButton(
            self.toolbar,
            text="Highlight",
            icon_name="highlight",
            icon_size=14,
            height=26,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            icon_color=self.palette.accent,
            command=self._open_highlighting_dialog,
        )
        self.hl_tool_btn.pack(side=tk.LEFT, padx=(0, 4))
        attach_tooltip(self.hl_tool_btn, "Manage Highlighting rules & presets")

        self.preset_btn = RoundedButton(
            self.toolbar,
            text=f"{self.prefs.active_highlight_preset}  ▾",
            height=26,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
        )
        self.preset_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.preset_btn.bind("<Button-1>", self._show_preset_quick_menu, add="+")
        attach_tooltip(self.preset_btn, "Switch active highlight preset")

        self.find_tool_btn = RoundedButton(
            self.toolbar,
            text="Find",
            icon_name="search",
            icon_size=14,
            height=26,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            command=lambda: self._open_search(filter_mode=False),
        )
        self.find_tool_btn.pack(side=tk.LEFT, padx=(0, 3))
        attach_tooltip(self.find_tool_btn, "Find in active log (Ctrl+F)")

        self.split_btn = RoundedButton(
            self.toolbar,
            text="Split",
            icon_name="split",
            icon_size=14,
            height=26,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            command=self._toggle_split_view,
        )
        self.split_btn.pack(side=tk.LEFT)
        attach_tooltip(self.split_btn, "Split View: compare two logs side by side")

        # Shown on toolbar when native menubar is active (light theme) so Quick Switch stays accessible.
        self.toolbar_quick_switch_btn = RoundedButton(
            self.toolbar,
            text="Quick Switch  Ctrl+P",
            icon_name="search",
            icon_size=13,
            height=24,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._open_quick_tab_switcher,
        )
        attach_tooltip(self.toolbar_quick_switch_btn, "Quick Switch Tab (Ctrl+P)")

        # Optional update notification banner (shown only when an update is available)
        self.update_banner = tk.Frame(self.root, bg=self.palette.banner_bg, padx=8, pady=4)
        self.update_banner_label = tk.Label(
            self.update_banner,
            text="",
            bg=self.palette.banner_bg,
            fg=self.palette.banner_fg,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.update_banner_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.update_dismiss_btn = RoundedButton(
            self.update_banner,
            text="Dismiss",
            height=24,
            pad_x=9,
            radius=7,
            parent_bg=self.palette.banner_bg,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._dismiss_update_banner,
        )
        self.update_dismiss_btn.pack(side=tk.RIGHT, padx=(4, 0))
        self.update_view_btn = RoundedButton(
            self.update_banner,
            text="View Update...",
            height=24,
            pad_x=10,
            radius=7,
            parent_bg=self.palette.banner_bg,
            fill=self.palette.accent,
            fill_hover=self.palette.accent_hover,
            border=self.palette.accent,
            border_hover=self.palette.accent_hover,
            fg=self.palette.accent_fg,
            font_spec=("Segoe UI", 8, "bold"),
            command=self._open_update_dialog_from_banner,
        )
        self.update_view_btn.pack(side=tk.RIGHT, padx=(4, 0))

        # Bottom interactive Status Bar:
        # Pack FIXED left & ALL fixed right widgets BEFORE expanding info_bar so nothing ever clips!
        self._info_bar_full_text: str = "Select a log file to view..."
        self._status_sep = tk.Frame(self.root, bg=self.palette.border, height=1)
        self._status_sep.pack(side=tk.BOTTOM, fill=tk.X)
        self.status_bar = tk.Frame(self.root, bg=self.palette.bg_surface, height=28)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.live_badge = RoundedButton(
            self.status_bar,
            text="● IDLE",
            height=21,
            pad_x=8,
            radius=10,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            font_spec=("Segoe UI", 8, "bold"),
            command=self._toggle_follow_tail,
        )
        self.live_badge.pack(side=tk.LEFT, padx=(6, 4), pady=4)
        attach_tooltip(self.live_badge, "Live tail status (click to toggle Follow Tail)", position="above")

        # Right-side fixed controls packed right-to-left BEFORE expanding info_bar
        self.sb_theme_btn = RoundedButton(
            self.status_bar,
            text=f"{self.palette.label}  ▾",
            icon_name="theme",
            icon_size=13,
            height=21,
            pad_x=8,
            radius=10,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.bg_surface,
            border_hover=self.palette.border,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
        )
        self.sb_theme_btn.pack(side=tk.RIGHT, padx=(3, 6), pady=4)
        self.sb_theme_btn.bind("<Button-1>", self._show_theme_quick_menu, add="+")
        attach_tooltip(self.sb_theme_btn, "Switch color theme", position="above")

        self.sb_enc_btn = RoundedButton(
            self.status_bar,
            text="UTF-8",
            height=21,
            pad_x=8,
            radius=10,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._cycle_encoding,
        )
        self.sb_enc_btn.pack(side=tk.RIGHT, padx=2, pady=4)
        attach_tooltip(self.sb_enc_btn, "Click to cycle encoding (UTF-8 / ANSI / ASCII)", position="above")

        self.sb_line_btn = RoundedButton(
            self.status_bar,
            text="",
            icon_name="hash",
            icon_size=12,
            height=21,
            pad_x=7,
            radius=10,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            font_spec=("Segoe UI", 8),
            command=self._toggle_line_numbers,
        )
        self.sb_line_btn.pack(side=tk.RIGHT, padx=2, pady=4)
        attach_tooltip(self.sb_line_btn, "Toggle line numbers gutter", position="above")

        self.sb_wrap_btn = RoundedButton(
            self.status_bar,
            text="Wrap",
            icon_name="wrap",
            icon_size=12,
            height=21,
            pad_x=8,
            radius=10,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            font_spec=("Segoe UI", 8),
            command=self._toggle_wrap,
        )
        self.sb_wrap_btn.pack(side=tk.RIGHT, padx=2, pady=4)
        attach_tooltip(self.sb_wrap_btn, "Toggle word wrapping", position="above")

        self.sb_stats_label = tk.Label(
            self.status_bar,
            text="",
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            bg=self.palette.bg_surface,
            fg=self.palette.fg_muted,
        )
        self.sb_stats_label.pack(side=tk.RIGHT, padx=(4, 2), pady=4)

        self.sb_warn_badge = RoundedButton(
            self.status_bar,
            text="WARN 0",
            height=21,
            pad_x=8,
            radius=10,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.hl_warn_bg,
            border=self.palette.border,
            border_hover=self.palette.status_changed,
            fg=self.palette.fg_muted,
            font_spec=("Segoe UI", 7, "bold"),
            command=lambda: self._filter_severity("WARN"),
        )
        self.sb_warn_badge.pack(side=tk.RIGHT, padx=(2, 2), pady=4)
        attach_tooltip(self.sb_warn_badge, "Filter warning lines (WARN)", position="above")

        self.sb_err_badge = RoundedButton(
            self.status_bar,
            text="ERR 0",
            height=21,
            pad_x=8,
            radius=10,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.status_error_bg,
            border=self.palette.border,
            border_hover=self.palette.status_error,
            fg=self.palette.fg_muted,
            font_spec=("Segoe UI", 7, "bold"),
            command=lambda: self._filter_severity("ERROR"),
        )
        self.sb_err_badge.pack(side=tk.RIGHT, padx=(4, 2), pady=4)
        attach_tooltip(
            self.sb_err_badge,
            "Filter error lines (ERROR|FATAL|EXCEPTION|CRITICAL)",
            position="above",
        )

        # Packed LAST so it cleanly fills remaining middle space without clipping right widgets!
        self.info_bar = tk.Label(
            self.status_bar,
            text="Select a log file to view...",
            anchor="w",
            padx=6,
            pady=2,
            width=1,
            bg=self.palette.bg_surface,
            fg=self.palette.fg_muted,
            font=("Segoe UI", 8),
        )
        self._apply_info_bar_chrome()
        self.info_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6), pady=4)
        self.info_bar.bind("<Configure>", self._on_info_bar_resize)
        self._info_bar_tooltip = attach_tooltip(self.info_bar, "", position="above")

        self._apply_toolbar_icons()

        # Main workspace container
        self.workspace = ttk.Frame(self.root)
        self.workspace.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Group filter strip & Tab strip
        self.group_strip = tk.Frame(self.workspace, bg=self.palette.bg_surface, height=24)
        self.tab_strip = tk.Frame(self.workspace, bg=self.palette.bg_surface, height=26)
        self.content_area = ttk.Frame(self.workspace)
        self.split_paned = tk.PanedWindow(
            self.content_area,
            orient=tk.HORIZONTAL,
            sashwidth=5,
            borderwidth=0,
            relief="flat",
            bg=self.palette.border,
        )
        self._pack_tab_strip()

        # Useful empty state with quick open + recent files
        self.empty_frame = tk.Frame(self.content_area, bg=self.palette.bg_empty)
        self._render_empty_state()

    def _get_tab_group(self, tab: LogViewerTab) -> str:
        return self.prefs.file_groups.get(tab.file_path, "")

    def _should_show_group_strip(self) -> bool:
        if not self.tabs:
            return False
        return bool(self.prefs.tab_groups or any(self._get_tab_group(t) for t in self.tabs))

    def _compute_visible_tab_indices(self) -> List[int]:
        active_group = self.prefs.active_tab_group
        if not active_group:
            indices = list(range(len(self.tabs)))
        elif active_group == "__ungrouped__":
            indices = [i for i, t in enumerate(self.tabs) if not self._get_tab_group(t)]
        else:
            matches = [i for i, t in enumerate(self.tabs) if self._get_tab_group(t) == active_group]
            if not matches and active_group not in self.prefs.tab_groups:
                self.prefs.active_tab_group = ""
                indices = list(range(len(self.tabs)))
            else:
                indices = matches
        if self.split_mode != "none":
            p0, p1 = self.split_indices
            if 0 <= p0 < len(self.tabs) and 0 <= p1 < len(self.tabs) and p0 != p1 and p1 in indices:
                if p0 in indices:
                    indices.remove(p1)
                else:
                    indices[indices.index(p1)] = p0
        return indices

    def _pack_tab_strip(self) -> None:
        self.group_strip.pack_forget()
        self.tab_strip.pack_forget()
        self.content_area.pack_forget()
        side = tk.BOTTOM if self.prefs.tab_position == "bottom" else tk.TOP
        show_groups = self._should_show_group_strip()
        if side == tk.TOP:
            if show_groups:
                self.group_strip.pack(side=side, fill=tk.X)
            if self._should_show_tabs():
                self.tab_strip.pack(side=side, fill=tk.X)
        else:
            if self._should_show_tabs():
                self.tab_strip.pack(side=side, fill=tk.X)
            if show_groups:
                self.group_strip.pack(side=side, fill=tk.X)
        self.content_area.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    def _should_show_tabs(self) -> bool:
        count = len(self.tabs)
        if self.prefs.tab_show_threshold == TabShowThreshold.ALWAYS:
            return True
        if self.prefs.tab_show_threshold == TabShowThreshold.AT_LEAST_ONE:
            return count >= 1
        return count >= 2

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-o>", lambda _e: self._open_file_dialog())
        self.root.bind("<Control-w>", lambda _e: self.close_active_tab())
        self.root.bind("<Alt-m>", lambda _e: self._toggle_menu_shortcut())

        def _handle(fn: Callable[[], None]) -> Callable[[tk.Event], str]:
            def _callback(_event: tk.Event) -> str:
                fn()
                return "break"

            return _callback

        self.root.bind("<Control-f>", _handle(lambda: self._open_search(filter_mode=False)))
        self.root.bind("<Control-F>", _handle(lambda: self._open_search(filter_mode=False)))
        self.root.bind("<Control-Shift-F>", _handle(lambda: self._open_search(filter_mode=True)))
        self.root.bind("<Control-Shift-f>", _handle(lambda: self._open_search(filter_mode=True)))
        self.root.bind("<F3>", _handle(self._find_next))
        self.root.bind("<Shift-F3>", _handle(self._find_prev))
        self.root.bind("<Control-l>", _handle(self._clear_active_view))
        self.root.bind("<Control-L>", _handle(self._clear_active_view))
        self.root.bind("<F5>", _handle(self._reload_active_tab))
        self.root.bind("<Control-p>", _handle(self._open_quick_tab_switcher))
        self.root.bind("<Control-P>", _handle(self._open_quick_tab_switcher))
        self.root.bind("<Control-Tab>", _handle(lambda: self._cycle_tab(1)))
        self.root.bind("<Control-Shift-Tab>", _handle(lambda: self._cycle_tab(-1)))
        self.root.bind("<Control-ISO_Left_Tab>", _handle(lambda: self._cycle_tab(-1)))
        self.root.bind("<Control-Shift-Prior>", _handle(lambda: self._move_active_tab(-1)))
        self.root.bind("<Control-Shift-Next>", _handle(lambda: self._move_active_tab(1)))
        self.root.bind("<Control-Shift-Left>", _handle(lambda: self._move_active_tab(-1)))
        self.root.bind("<Control-Shift-Right>", _handle(lambda: self._move_active_tab(1)))
        for n in range(1, 10):
            self.root.bind(
                f"<Control-Key-{n}>",
                _handle(lambda num=n: self._select_tab_number(num)),
            )

    # ------------------------------------------------------------------
    # File & Tab Management
    # ------------------------------------------------------------------
    def _open_file_dialog(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Select log file(s) to monitor",
            filetypes=[("Log & Text Files", "*.log *.txt"), ("All Files", "*.*")],
        )
        for path in paths:
            self.open_file(path, activate=True)

    def open_dropped_files(self, paths: List[str]) -> None:
        """Open valid files dropped onto the application window."""
        for path in paths:
            if os.path.isfile(path):
                self.open_file(path, activate=True)

    def open_file(
        self, path: str, activate: bool = True, encoding: Optional[str] = None
    ) -> None:
        abs_path = os.path.abspath(path)
        for idx, existing in enumerate(self.tabs):
            if existing.file_path == abs_path:
                if activate:
                    self.select_tab(idx)
                return

        tab = LogViewerTab(
            self.content_area,
            abs_path,
            self.prefs,
            self.highlighter,
            self.palette,
            on_state_change=self._sync_controls_from_active,
            on_copy=self._show_transient_status,
        )
        tab.on_focus = lambda t=tab: self._on_tab_focused(t)
        tab.on_change_split = self._open_split_dialog
        tab.on_close_split = lambda: self.set_split_mode("none")
        tab.on_swap_split = self.swap_split_panes
        tab.on_toggle_sync_scroll = self._toggle_split_sync_scroll
        tab.on_scroll_sync = lambda frac, src=tab: self._on_tab_scroll_sync(src, frac)
        resolved_encoding = (
            encoding
            if encoding is not None
            else self.prefs.open_file_encodings.get(abs_path)
        )
        if resolved_encoding in ("utf-8", "ansi", "ascii") and resolved_encoding != "utf-8":
            tab.encoding = resolved_encoding
            tab.reader.set_encoding(resolved_encoding)
        tab.poll_and_update()
        self.tabs.append(tab)
        if activate and self.prefs.active_tab_group and self._get_tab_group(tab) != self.prefs.active_tab_group:
            self.prefs.active_tab_group = ""
        self._record_recent_file(abs_path)
        self._pack_tab_strip()
        self._render_tab_strip()
        if activate or self.active_index == -1:
            self.select_tab(len(self.tabs) - 1)
        self._refresh_empty_state()

    def select_tab(self, index: int) -> None:
        if not (0 <= index < len(self.tabs)):
            return
        self._cancel_status_flash()
        prev_index = self.active_index
        if self.split_mode != "none" and len(self.tabs) >= 2:
            if index in self.split_indices:
                self.focused_pane = self.split_indices.index(index)
            self.active_index = index
            self._layout_content_panes()
        else:
            if 0 <= prev_index < len(self.tabs) and prev_index != index:
                self.tabs[prev_index].pack_forget()
            self.active_index = index
            self.split_indices = [index, -1]
            self.focused_pane = 0
            if prev_index != index:
                self.tabs[index].pack(fill=tk.BOTH, expand=True)
        active = self.tabs[self.active_index]
        # Clear "changed" indicator once viewed.
        if active.status == FileStatus.CHANGED:
            active.status = FileStatus.UNCHANGED
        if (
            self.split_mode == "none"
            and len(self._tab_pills) == len(self._visible_tab_indices)
        ):
            if 0 <= prev_index < len(self.tabs) and prev_index != index and prev_index in self._visible_tab_indices:
                self._style_tab_pill(self._visible_tab_indices.index(prev_index), state="normal")
            if index in self._visible_tab_indices:
                self._style_tab_pill(self._visible_tab_indices.index(index), state="normal")
            self._refresh_tab_dots()
        else:
            self._render_tab_strip()
        self._sync_controls_from_active()

    def _on_tab_focused(self, tab: LogViewerTab) -> None:
        if self.split_mode == "none" or tab not in self.tabs:
            return
        idx = self.tabs.index(tab)
        if idx == self.split_indices[0] and self.focused_pane != 0:
            self.focused_pane = 0
        elif idx == self.split_indices[1] and self.focused_pane != 1:
            self.focused_pane = 1
        else:
            return
        self.active_index = idx
        self._layout_content_panes()
        self._render_tab_strip()
        self._sync_controls_from_active()

    def _toggle_split_view(self) -> None:
        if self.split_mode != "none":
            self.set_split_mode("none")
            return
        self._open_split_dialog()

    def _open_split_dialog(self, primary_index: Optional[int] = None) -> None:
        if len(self.tabs) < 2:
            self._show_transient_status("Open at least 2 files to use Split View.")
            return
        labels = [f"{i + 1}. {os.path.basename(t.file_path)}" for i, t in enumerate(self.tabs)]
        if primary_index is not None and 0 <= primary_index < len(self.tabs):
            primary = primary_index
        else:
            primary = self.active_index if 0 <= self.active_index < len(self.tabs) else 0
        secondary = (primary + 1) % len(self.tabs)
        SplitViewDialog(
            self.root,
            labels,
            primary,
            secondary,
            self.palette,
            lambda p, s, m: self.set_split_mode(m, secondary_index=s, primary_index=p),
        )

    def set_split_mode(
        self,
        mode: str,
        secondary_index: Optional[int] = None,
        primary_index: Optional[int] = None,
    ) -> None:
        if mode not in ("none", "horizontal", "vertical"):
            return
        if mode == "none":
            self.split_mode = "none"
            self.focused_pane = 0
            self.split_indices = [self.active_index, -1]
            self._layout_content_panes()
            self._render_tab_strip()
            self._sync_controls_from_active()
            return
        if len(self.tabs) < 2:
            self._show_transient_status("Open at least 2 files to use Split View.")
            return
        if (
            self.split_mode != "none"
            and secondary_index is None
            and primary_index is None
            and 0 <= self.split_indices[0] < len(self.tabs)
            and 0 <= self.split_indices[1] < len(self.tabs)
            and self.split_indices[0] != self.split_indices[1]
        ):
            self.split_mode = mode
            self.active_index = self.split_indices[self.focused_pane]
            self._layout_content_panes()
            self._render_tab_strip()
            self._sync_controls_from_active()
            return
        if primary_index is not None and 0 <= primary_index < len(self.tabs):
            primary = primary_index
        else:
            primary = self.active_index if 0 <= self.active_index < len(self.tabs) else 0
        if (
            secondary_index is not None
            and 0 <= secondary_index < len(self.tabs)
            and secondary_index != primary
        ):
            secondary = secondary_index
        elif (
            self.split_mode != "none"
            and 0 <= self.split_indices[1] < len(self.tabs)
            and self.split_indices[1] != primary
        ):
            secondary = self.split_indices[1]
        else:
            secondary = (primary + 1) % len(self.tabs)
        if secondary != primary + 1:
            target = primary + 1 if secondary > primary else primary
            self.move_tab(secondary, target, rerender=False)
            if secondary < primary:
                primary -= 1
            secondary = target
        self.split_mode = mode
        self.split_indices = [primary, secondary]
        self.focused_pane = 0
        self.active_index = primary
        self._layout_content_panes()
        self._render_tab_strip()
        self._sync_controls_from_active()

    def swap_split_panes(self) -> None:
        if self.split_mode == "none" or len(self.tabs) < 2:
            return
        self.split_indices[0], self.split_indices[1] = (
            self.split_indices[1],
            self.split_indices[0],
        )
        self.focused_pane = 1 - self.focused_pane
        self.active_index = self.split_indices[self.focused_pane]
        self._layout_content_panes()
        self._render_tab_strip()
        self._sync_controls_from_active()

    def _layout_content_panes(self) -> None:
        for pane in list(self.split_paned.panes()):
            self.split_paned.forget(pane)
        self.split_paned.pack_forget()
        for tab in self.tabs:
            tab.pack_forget()
            tab.set_pane_focus(None)

        if not self.tabs:
            self.split_mode = "none"
            self.split_indices = [-1, -1]
            self.focused_pane = 0
            self.active_index = -1
            return

        if self.split_mode == "none" or len(self.tabs) < 2:
            self.split_mode = "none"
            if not (0 <= self.active_index < len(self.tabs)):
                self.active_index = 0
            self.split_indices = [self.active_index, -1]
            self.focused_pane = 0
            self.tabs[self.active_index].pack(fill=tk.BOTH, expand=True)
            return

        p0, p1 = self.split_indices
        if not (0 <= p0 < len(self.tabs)):
            p0 = 0
        if not (0 <= p1 < len(self.tabs)) or p1 == p0:
            p1 = (p0 + 1) % len(self.tabs)
        self.split_indices = [p0, p1]

        if self.active_index not in self.split_indices:
            # Viewing a tab outside the split pair shows it full-width while keeping the pair intact.
            if not (0 <= self.active_index < len(self.tabs)):
                self.active_index = p0
            self.tabs[self.active_index].pack(fill=tk.BOTH, expand=True)
            return

        self.focused_pane = self.split_indices.index(self.active_index)

        orient = tk.HORIZONTAL if self.split_mode == "horizontal" else tk.VERTICAL
        self.split_paned.configure(orient=orient, bg=self.palette.border)
        self.split_paned.pack(fill=tk.BOTH, expand=True)
        t0 = self.tabs[p0]
        t1 = self.tabs[p1]
        t0.set_pane_focus(self.focused_pane == 0)
        t1.set_pane_focus(self.focused_pane == 1)
        t0.set_sync_scroll_state(self.split_sync_scroll)
        t1.set_sync_scroll_state(self.split_sync_scroll)
        self.split_paned.add(t0, stretch="always")
        self.split_paned.add(t1, stretch="always")

    def move_tab(self, from_index: int, to_index: int, rerender: bool = True) -> bool:
        if not (0 <= from_index < len(self.tabs) and 0 <= to_index < len(self.tabs)):
            return False
        if from_index == to_index:
            return False
        tab = self.tabs.pop(from_index)
        self.tabs.insert(to_index, tab)
        if self.active_index == from_index:
            self.active_index = to_index
        elif from_index < self.active_index <= to_index:
            self.active_index -= 1
        elif to_index <= self.active_index < from_index:
            self.active_index += 1
        for slot in range(2):
            idx = self.split_indices[slot]
            if idx == from_index:
                self.split_indices[slot] = to_index
            elif from_index < idx <= to_index:
                self.split_indices[slot] -= 1
            elif to_index <= idx < from_index:
                self.split_indices[slot] += 1
        if rerender:
            self._render_tab_strip()
        return True

    def _move_active_tab(self, delta: int) -> None:
        if self.active_index < 0:
            return
        target = self.active_index + delta
        if 0 <= target < len(self.tabs):
            self.move_tab(self.active_index, target)

    def close_tab(self, index: int) -> None:
        if not (0 <= index < len(self.tabs)):
            return
        self._cancel_status_flash()
        tab = self.tabs.pop(index)
        tab.destroy()
        if not self.tabs:
            self.split_mode = "none"
            self.split_indices = [-1, -1]
            self.focused_pane = 0
            self.active_index = -1
            self._layout_content_panes()
        elif self.split_mode != "none" and len(self.tabs) >= 2:
            for slot in range(2):
                idx = self.split_indices[slot]
                if idx == index:
                    other = self.split_indices[1 - slot]
                    if other > index:
                        other -= 1
                    candidate = min(index, len(self.tabs) - 1)
                    if candidate == other:
                        candidate = (other + 1) % len(self.tabs)
                    self.split_indices[slot] = candidate
                elif idx > index:
                    self.split_indices[slot] -= 1
            self.active_index = self.split_indices[self.focused_pane]
            self._layout_content_panes()
        else:
            self.split_mode = "none"
            self.focused_pane = 0
            new_idx = min(index, len(self.tabs) - 1)
            self.active_index = -1
            self.select_tab(new_idx)
            self._layout_content_panes()
        self._pack_tab_strip()
        self._render_tab_strip()
        self._refresh_empty_state()
        self._sync_controls_from_active()

    def close_active_tab(self) -> None:
        if self.active_index >= 0:
            self.close_tab(self.active_index)

    def close_other_tabs(self) -> None:
        if self.active_index < 0:
            return
        keep = self.tabs[self.active_index]
        for tab in self.tabs:
            if tab is not keep:
                tab.destroy()
        self.tabs = [keep]
        self.split_mode = "none"
        self.split_indices = [0, -1]
        self.focused_pane = 0
        self.active_index = 0
        self._layout_content_panes()
        self._pack_tab_strip()
        self._render_tab_strip()
        self._sync_controls_from_active()

    def close_all_tabs(self) -> None:
        for tab in self.tabs:
            tab.destroy()
        self.tabs.clear()
        self.split_mode = "none"
        self.split_indices = [-1, -1]
        self.focused_pane = 0
        self.active_index = -1
        self._layout_content_panes()
        self._pack_tab_strip()
        self._render_tab_strip()
        self._refresh_empty_state()
        self._sync_controls_from_active()

    @staticmethod
    def _blend_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
        """Blend two #RRGGBB colors for soft tinted pills across light and dark themes."""
        try:
            f = fg_hex.lstrip("#")
            b = bg_hex.lstrip("#")
            fr, fg_, fb = int(f[0:2], 16), int(f[2:4], 16), int(f[4:6], 16)
            br, bg_, bb = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
            r = round(br + (fr - br) * alpha)
            g = round(bg_ + (fg_ - bg_) * alpha)
            bl = round(bb + (fb - bb) * alpha)
            return f"#{r:02x}{g:02x}{bl:02x}"
        except (ValueError, IndexError):
            return bg_hex

    def _render_group_strip(self) -> None:
        self._group_pills = []
        self._drop_target_group = None
        for child in self.group_strip.winfo_children():
            child.destroy()
        if not self._should_show_group_strip():
            return
        self.group_strip.configure(bg=self.palette.bg_surface)

        counts: Dict[str, int] = {}
        ungrouped_count = 0
        for tab in self.tabs:
            grp = self._get_tab_group(tab)
            if grp:
                counts[grp] = counts.get(grp, 0) + 1
            else:
                ungrouped_count += 1

        all_groups = sorted(
            set(self.prefs.tab_groups.keys()) | set(counts.keys()),
            key=str.casefold,
        )

        def _make_filter_pill(key: str, label: str, dot_color: Optional[str] = None, allow_menu: bool = False) -> None:
            is_sel = self.prefs.active_tab_group == key
            if dot_color:
                bg = self._blend_hex(dot_color, self.palette.bg_surface, 0.18 if is_sel else 0.08)
                border = dot_color if is_sel else self._blend_hex(dot_color, self.palette.border, 0.45)
                fg = self.palette.fg_primary if is_sel else self.palette.fg_muted
                text_val = f"● {label}"
            else:
                bg = self._blend_hex(self.palette.accent, self.palette.bg_surface, 0.16 if is_sel else 0.0)
                border = self.palette.accent if is_sel else self.palette.border
                fg = self.palette.accent if is_sel else self.palette.fg_muted
                text_val = label
            pill = RoundedButton(
                self.group_strip,
                text=text_val,
                height=22,
                pad_x=10,
                radius=11,
                parent_bg=self.palette.bg_surface,
                fill=bg,
                fill_hover=self.palette.bg_elevated,
                border=border,
                border_hover=dot_color or self.palette.accent,
                fg=fg,
                font_spec=("Segoe UI", 8, "bold" if is_sel else "normal"),
                command=lambda k=key: self._set_active_group_filter(k),
            )
            pill.pack(side=tk.LEFT, padx=(4, 0), pady=(3, 2))
            if key:
                self._group_pills.append((key, pill))
            if allow_menu:
                pill.bind("<Button-3>", lambda e, g=key: self._show_group_context_menu(e, g))

        _make_filter_pill("", f"All ({len(self.tabs)})")
        for grp in all_groups:
            cnt = counts.get(grp, 0)
            color = self.prefs.tab_groups.get(grp, self.palette.accent)
            _make_filter_pill(grp, f"{grp} ({cnt})", dot_color=color, allow_menu=True)
        if ungrouped_count > 0 and counts:
            _make_filter_pill("__ungrouped__", f"Ungrouped ({ungrouped_count})")

        add_btn = RoundedButton(
            self.group_strip,
            text="Group",
            icon_name="plus",
            icon_size=11,
            height=22,
            pad_x=8,
            radius=11,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=lambda: self._open_new_group_dialog(
                index=self.active_index if self.active_index >= 0 else None
            ),
        )
        add_btn.pack(side=tk.LEFT, padx=(4, 0), pady=(3, 2))
        attach_tooltip(add_btn, "Create a new tab group")

    def _set_active_group_filter(self, group_key: str) -> None:
        self.prefs.active_tab_group = group_key
        visible = self._compute_visible_tab_indices()
        if visible and self.active_index not in visible:
            self.select_tab(visible[0])
        self._pack_tab_strip()
        self._render_tab_strip()

    def _assign_tab_group(self, index: int, group_name: str) -> None:
        if not (0 <= index < len(self.tabs)):
            return
        path = self.tabs[index].file_path
        if group_name:
            self.prefs.file_groups[path] = group_name
        else:
            self.prefs.file_groups.pop(path, None)
        self._pack_tab_strip()
        self._render_tab_strip()

    def _open_new_group_dialog(self, index: Optional[int] = None, edit_group: str = "") -> None:
        initial_color = self.prefs.tab_groups.get(edit_group, "") if edit_group else ""
        dlg = TabGroupDialog(
            self.root,
            self.palette,
            self.prefs.tab_groups,
            initial_name=edit_group,
            initial_color=initial_color,
        )
        self.root.wait_window(dlg)
        if not dlg.result:
            return
        new_name, new_color = dlg.result
        if edit_group and edit_group != new_name:
            self.prefs.tab_groups.pop(edit_group, None)
            for p, g in list(self.prefs.file_groups.items()):
                if g == edit_group:
                    self.prefs.file_groups[p] = new_name
            if self.prefs.active_tab_group == edit_group:
                self.prefs.active_tab_group = new_name
        self.prefs.tab_groups[new_name] = new_color
        if index is not None and 0 <= index < len(self.tabs):
            self.prefs.file_groups[self.tabs[index].file_path] = new_name
        self._pack_tab_strip()
        self._render_tab_strip()

    def _delete_group(self, group_name: str) -> None:
        self.prefs.tab_groups.pop(group_name, None)
        for p, g in list(self.prefs.file_groups.items()):
            if g == group_name:
                del self.prefs.file_groups[p]
        if self.prefs.active_tab_group == group_name:
            self.prefs.active_tab_group = ""
        self._pack_tab_strip()
        self._render_tab_strip()

    def _close_group_tabs(self, group_name: str) -> None:
        indices = [i for i, t in enumerate(self.tabs) if self._get_tab_group(t) == group_name]
        for idx in reversed(indices):
            self.close_tab(idx)

    def _show_group_context_menu(self, event: tk.Event, group_name: str) -> None:
        if self._group_context_menu is not None:
            try:
                self._group_context_menu.destroy()
            except tk.TclError:
                pass
        menu = tk.Menu(self.root, tearoff=0)
        self._group_context_menu = menu
        menu.add_command(
            label="Edit Group...",
            command=lambda: self._open_new_group_dialog(edit_group=group_name),
        )
        menu.add_command(
            label="Close Tabs in Group",
            command=lambda: self._close_group_tabs(group_name),
        )
        menu.add_separator()
        menu.add_command(
            label="Delete Group",
            command=lambda: self._delete_group(group_name),
        )
        self._menu_popup.show(menu, event.x_root, event.y_root)

    def _render_tab_strip(self) -> None:
        self._cancel_tab_animation()
        self._hide_tab_tooltip()
        self._hovered_tab_index = None
        self._render_group_strip()
        self.tab_strip.pack_propagate(True)
        for child in self.tab_strip.winfo_children():
            child.destroy()
        self._tab_pills = []
        self._tab_dots: List[tk.Label] = []
        self._tab_badges: List[Optional[RoundedButton]] = []
        self._tab_pill_widgets = []
        self._grp_btn_frame = None
        self._visible_tab_indices = self._compute_visible_tab_indices()

        self.tab_strip.configure(bg=self.palette.bg_surface)
        if self.tabs:
            self._build_fixed_group_button()
        for idx in self._visible_tab_indices:
            tab = self.tabs[idx]
            is_combined_split = (
                self.split_mode != "none"
                and idx == self.split_indices[0]
                and 0 <= self.split_indices[1] < len(self.tabs)
            )
            is_active = (self.active_index in self.split_indices) if is_combined_split else (idx == self.active_index)
            bg = self.palette.bg_elevated if (is_active or is_combined_split) else self.palette.bg_surface
            tab_border = (
                self.palette.accent
                if (is_active or is_combined_split)
                else self.palette.border
            )
            pill = _TabPillCanvas(
                self.tab_strip,
                pill_bg=bg,
                pill_border=tab_border,
                bg=self.palette.bg_surface,
                bd=0,
                highlightthickness=0,
                cursor="hand2",
            )
            pill.pack(side=tk.LEFT, padx=(3, 0), pady=(3, 3))
            self._tab_pills.append(pill)

            group_name = self._get_tab_group(tab)
            group_widgets: List[tk.Widget] = []
            inner = tk.Frame(pill, bg=bg, bd=0, highlightthickness=0)
            if group_name:
                group_color = self.prefs.tab_groups.get(group_name, self.palette.accent)
                stripe = tk.Frame(inner, bg=group_color, height=2)
                stripe.pack(side=tk.TOP, fill=tk.X, padx=2)
                group_widgets.append(stripe)

            body = tk.Frame(inner, bg=bg, padx=2, pady=1 if group_name else 2)
            body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

            dot_color = self._status_color(tab.status)
            dot = tk.Label(body, text="●", fg=dot_color, bg=bg, font=("Segoe UI", 8))
            dot.pack(side=tk.LEFT, padx=(0, 4))
            self._tab_dots.append(dot)

            if is_combined_split:
                p0, p1 = self.split_indices
                n0 = os.path.basename(self.tabs[p0].file_path) or self.tabs[p0].file_path
                n1 = os.path.basename(self.tabs[p1].file_path) or self.tabs[p1].file_path
                name = f"Split: {n0} | {n1}"
            else:
                name = os.path.basename(tab.file_path) or tab.file_path
            lbl = tk.Label(
                body,
                text=name,
                fg=self.palette.fg_primary if is_active else self.palette.fg_muted,
                bg=bg,
                font=("Segoe UI", 9, "bold" if is_active else "normal"),
                cursor="hand2",
            )
            lbl.pack(side=tk.LEFT)
            err_cnt = getattr(tab, "error_count", 0)
            badge_widgets: List[tk.Widget] = []
            sev_badge: Optional[RoundedButton] = None
            if not is_combined_split and err_cnt > 0:
                sev_lbl = RoundedButton(
                    body,
                    text=str(err_cnt),
                    height=18,
                    pad_x=6,
                    radius=9,
                    parent_bg=bg,
                    fill=self.palette.status_error_bg,
                    fill_hover=self.palette.status_error_bg,
                    border=self._blend_hex(
                        self.palette.status_error, self.palette.bg_surface, 0.45
                    ),
                    border_hover=self.palette.status_error,
                    fg=self.palette.status_error_fg,
                    font_spec=("Segoe UI", 7, "bold"),
                    cursor="hand2",
                )
                sev_lbl.pack(side=tk.LEFT, padx=(5, 0))
                badge_widgets.append(sev_lbl)
                sev_badge = sev_lbl
            self._tab_badges.append(sev_badge)
            close_lbl = tk.Label(
                body,
                text="×",
                fg=self.palette.fg_muted,
                bg=bg,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
                padx=3,
            )
            close_lbl.pack(side=tk.LEFT, padx=(4, 0))
            inner.update_idletasks()
            iw = inner.winfo_reqwidth()
            ih = inner.winfo_reqheight()
            pad_x, pad_y = 6, 3
            pw = iw + pad_x * 2
            ph = max(26, ih + pad_y * 2)
            pill.configure(width=pw, height=ph)
            pill.create_window(pw // 2, ph // 2, window=inner, anchor="center", tags="content")
            self._draw_tab_pill_bg(pill, bg, tab_border, pw, ph)
            pill._inner = inner  # type: ignore[attr-defined]
            self._tab_pill_widgets.append((body, dot, lbl, close_lbl))

            for widget in (pill, inner, body, dot, lbl, *badge_widgets, *group_widgets):
                widget.bind("<ButtonPress-1>", lambda e, p=pill: self._on_tab_press(e, self._tab_pills.index(p)))
                widget.bind("<B1-Motion>", self._on_tab_drag)
                widget.bind("<ButtonRelease-1>", self._on_tab_release)
                widget.bind("<Button-3>", lambda e, p=pill: self._show_tab_context_menu(e, self._visible_tab_indices[self._tab_pills.index(p)]))
            for widget in (pill, inner, body, dot, lbl, close_lbl, *badge_widgets, *group_widgets):
                widget.bind("<Button-2>", lambda _e, p=pill: self._close_tab_by_pill(p))
                widget.bind("<Enter>", lambda _e, p=pill: self._on_tab_enter(p))
                widget.bind("<Leave>", lambda _e, p=pill: self._on_tab_leave(p))
            close_lbl.bind("<Button-1>", lambda _e, p=pill: self._close_tab_by_pill(p))
            close_lbl.bind("<Enter>", lambda _e, c=close_lbl: self._on_close_enter(c), add="+")
            close_lbl.bind("<Leave>", lambda _e, p=pill, c=close_lbl: self._on_close_leave(p, c), add="+")

        # Quick '+' button at end of tab strip with RoundedButton styling
        plus_btn = RoundedButton(
            self.tab_strip,
            text="",
            icon_name="plus",
            icon_size=13,
            height=24,
            pad_x=6,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.bg_surface,
            border_hover=self.palette.border,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            command=self._open_file_dialog,
        )
        plus_btn.pack(side=tk.LEFT, padx=(4, 2), pady=(3, 3))
        attach_tooltip(plus_btn, "Open new log tab (Ctrl+O)")

    def _draw_tab_pill_bg(
        self, pill: tk.Canvas, fill: str, border: str, w: int, h: int
    ) -> None:
        radius = getattr(pill, "_pill_radius", 8)
        img = get_rounded_rect_image(pill, max(16, w), max(16, h), radius, fill, border)
        pill._pill_img = img  # type: ignore[attr-defined]
        pill._pill_bg = fill  # type: ignore[attr-defined]
        pill._pill_border = border  # type: ignore[attr-defined]
        pill.delete("pill_bg")
        pill.create_image(0, 0, image=img, anchor="nw", tags="pill_bg")
        pill.tag_lower("pill_bg")

    def _build_fixed_group_button(self) -> None:
        """Render a fixed rounded Chrome-style 2x2 Tab Groups icon button on the left of tab_strip."""
        bw, bh = 28, 26
        btn = tk.Canvas(
            self.tab_strip,
            width=bw,
            height=bh,
            bg=self.palette.bg_surface,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        btn.pack(side=tk.LEFT, padx=(4, 2), pady=(3, 3))
        self._grp_btn_frame = btn

        def _redraw(fill: str, border: str) -> None:
            btn.delete("all")
            bg_img = get_rounded_rect_image(btn, bw, bh, 7, fill, border)
            btn._grp_bg_img = bg_img  # type: ignore[attr-defined]
            btn.create_image(0, 0, image=bg_img, anchor="nw")
            ox, oy = (bw - 14) // 2, (bh - 14) // 2
            squares = (
                (ox + 1, oy + 1, ox + 6, oy + 6, "#3B82F6"),
                (ox + 8, oy + 1, ox + 13, oy + 6, "#10B981"),
                (ox + 1, oy + 8, ox + 6, oy + 13, "#F59E0B"),
                (ox + 8, oy + 8, ox + 13, oy + 13, "#8B5CF6"),
            )
            for x1, y1, x2, y2, color in squares:
                btn.create_rectangle(x1, y1, x2, y2, fill=color, outline="")

        _redraw(self.palette.bg_surface, self.palette.border)

        def _on_click(_e: tk.Event) -> None:
            self._hide_tab_tooltip()
            self._open_new_group_dialog(
                index=self.active_index if self.active_index >= 0 else None
            )

        def _on_enter(_e: tk.Event) -> None:
            _redraw(self.palette.bg_elevated, self.palette.accent)
            self._hide_tab_tooltip()
            self._tab_tooltip_job = self.root.after(
                350,
                lambda: self._show_tooltip_at(btn, "Create or assign tab group"),
            )

        def _on_leave(_e: tk.Event) -> None:
            _redraw(self.palette.bg_surface, self.palette.border)
            self._hide_tab_tooltip()

        btn.bind("<Button-1>", _on_click)
        btn.bind("<Enter>", _on_enter)
        btn.bind("<Leave>", _on_leave)

    def _show_tooltip_at(self, widget: tk.Widget, text: str) -> None:
        self._tab_tooltip_job = None
        if not widget.winfo_exists() or not text:
            return
        self._hide_tab_tooltip()
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        frame = tk.Frame(
            win,
            bg=self.palette.bg_elevated,
            highlightthickness=1,
            highlightbackground=self.palette.border,
            padx=8,
            pady=4,
        )
        frame.pack()
        tk.Label(
            frame,
            text=text,
            bg=self.palette.bg_elevated,
            fg=self.palette.fg_primary,
            font=("Segoe UI", 8),
        ).pack()
        win.update_idletasks()
        tw = win.winfo_reqwidth()
        th = win.winfo_reqheight()
        wx = widget.winfo_rootx()
        wy = widget.winfo_rooty() + widget.winfo_height() + 4
        right_edge = min(win.winfo_screenwidth() - 6, self.root.winfo_rootx() + self.root.winfo_width() - 6)
        left_edge = max(6, self.root.winfo_rootx() + 6)
        sh = win.winfo_screenheight() - 40
        px = max(left_edge, min(wx, right_edge - tw))
        py = max(4, min(wy, sh - th - 4))
        win.geometry(f"+{px}+{py}")
        if apply_popup_rounding(win, self.palette, radius=6):
            frame.configure(highlightthickness=0)
        self._tab_tooltip_win = win

    def _close_tab_by_pill(self, pill: tk.Frame) -> None:
        self._hide_tab_tooltip()
        if pill in self._tab_pills:
            pill_idx = self._tab_pills.index(pill)
            if 0 <= pill_idx < len(self._visible_tab_indices):
                tab_idx = self._visible_tab_indices[pill_idx]
                if self.split_mode != "none" and tab_idx == self.split_indices[0]:
                    self.set_split_mode("none")
                    return
                self.close_tab(tab_idx)

    def _cancel_tab_leave(self) -> None:
        if self._tab_leave_job is not None:
            try:
                self.root.after_cancel(self._tab_leave_job)
            except tk.TclError:
                pass
            self._tab_leave_job = None

    def _hide_tab_tooltip(self) -> None:
        if self._tab_tooltip_job is not None:
            try:
                self.root.after_cancel(self._tab_tooltip_job)
            except tk.TclError:
                pass
            self._tab_tooltip_job = None
        if self._tab_tooltip_win is not None:
            try:
                self._tab_tooltip_win.destroy()
            except tk.TclError:
                pass
            self._tab_tooltip_win = None

    def _show_tab_tooltip(self, pill: tk.Frame) -> None:
        self._tab_tooltip_job = None
        if self._dragging_tab or self._drag_tab_index is not None:
            return
        if pill not in self._tab_pills or not pill.winfo_exists():
            return
        pill_idx = self._tab_pills.index(pill)
        if not (0 <= pill_idx < len(self._visible_tab_indices)):
            return
        idx = self._visible_tab_indices[pill_idx]
        if not (0 <= idx < len(self.tabs)):
            return
        group_name = self._get_tab_group(self.tabs[idx])
        full_path = self.tabs[idx].file_path
        if group_name:
            full_path = f"[{group_name}]  {full_path}"
        if not full_path:
            return
        self._hide_tab_tooltip()
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        frame = tk.Frame(
            win,
            bg=self.palette.bg_elevated,
            highlightthickness=1,
            highlightbackground=self.palette.border,
            padx=8,
            pady=4,
        )
        frame.pack()
        tk.Label(
            frame,
            text=full_path,
            bg=self.palette.bg_elevated,
            fg=self.palette.fg_primary,
            font=("Segoe UI", 8),
        ).pack()
        win.update_idletasks()
        tw = win.winfo_reqwidth()
        th = win.winfo_reqheight()
        wx = pill.winfo_rootx()
        wy = pill.winfo_rooty() + pill.winfo_height() + 4
        right_edge = min(win.winfo_screenwidth() - 6, self.root.winfo_rootx() + self.root.winfo_width() - 6)
        left_edge = max(6, self.root.winfo_rootx() + 6)
        sh = win.winfo_screenheight() - 40
        px = max(left_edge, min(wx, right_edge - tw))
        py = max(4, min(wy, sh - th - 4))
        win.geometry(f"+{px}+{py}")
        if apply_popup_rounding(win, self.palette, radius=6):
            frame.configure(highlightthickness=0)
        self._tab_tooltip_win = win

    def _on_tab_enter(self, pill: tk.Frame) -> None:
        self._cancel_tab_leave()
        if self._dragging_tab or self._drag_tab_index is not None:
            return
        if pill not in self._tab_pills:
            return
        idx = self._tab_pills.index(pill)
        if self._hovered_tab_index is not None and self._hovered_tab_index != idx:
            self._style_tab_pill(self._hovered_tab_index, state="normal")
            self._hide_tab_tooltip()
        self._hovered_tab_index = idx
        self._style_tab_pill(idx, state="hover")
        if self._tab_tooltip_job is None and self._tab_tooltip_win is None:
            self._tab_tooltip_job = self.root.after(450, lambda p=pill: self._show_tab_tooltip(p))

    def _on_tab_leave(self, pill: tk.Frame) -> None:
        self._cancel_tab_leave()
        if self._dragging_tab or self._drag_tab_index is not None:
            return
        def _finish_leave() -> None:
            self._tab_leave_job = None
            if pill in self._tab_pills:
                idx = self._tab_pills.index(pill)
                if self._hovered_tab_index == idx:
                    self._hovered_tab_index = None
                self._style_tab_pill(idx, state="normal")
            self._hide_tab_tooltip()
        self._tab_leave_job = self.root.after(20, _finish_leave)

    def _on_close_enter(self, close_lbl: tk.Label) -> None:
        if self._dragging_tab or self._drag_tab_index is not None:
            return
        close_lbl.configure(fg=self.palette.status_error, bg=self.palette.selection_bg)

    def _on_close_leave(self, pill: tk.Canvas, close_lbl: tk.Label) -> None:
        if self._dragging_tab or self._drag_tab_index is not None:
            return
        bg = getattr(pill, "_pill_bg", self.palette.bg_surface) if pill.winfo_exists() else self.palette.bg_surface
        close_lbl.configure(fg=self.palette.fg_muted, bg=bg)

    def _style_tab_pill(self, index: int, state: str = "normal") -> None:
        """Update visual styling and cursor of a tab pill for normal, hover, pressed, or dragging state."""
        if not (0 <= index < len(self._tab_pills) and index < len(self._visible_tab_indices)):
            return
        pill = self._tab_pills[index]
        tab_idx = self._visible_tab_indices[index]
        is_combined_split = (
            self.split_mode != "none"
            and tab_idx == self.split_indices[0]
            and 0 <= self.split_indices[1] < len(self.tabs)
        )
        is_active = (
            (self.active_index in self.split_indices)
            if is_combined_split
            else (tab_idx == self.active_index)
        )
        # Use tighter 1-pixel subtle border and clean elevated bg for active tab
        if state in ("pressed", "dragging"):
            bg = self.palette.selection_bg
            border = self.palette.accent
            fg = self.palette.selection_fg
            cursor = "fleur" if state == "dragging" else "hand2"
        elif state == "hover":
            bg = self.palette.bg_elevated
            border = self.palette.accent if (is_active or is_combined_split) else self.palette.border
            fg = self.palette.fg_primary
            cursor = "hand2"
        else:
            bg = self.palette.bg_elevated if (is_active or is_combined_split) else self.palette.bg_surface
            border = self.palette.accent if (is_active or is_combined_split) else self.palette.border
            fg = self.palette.fg_primary if is_active else self.palette.fg_muted
            cursor = "hand2"

        pill.configure(bg=self.palette.bg_surface, cursor=cursor)
        pw = int(pill.winfo_reqwidth()) if pill.winfo_reqwidth() > 0 else int(pill.winfo_width())
        ph = int(pill.winfo_reqheight()) if pill.winfo_reqheight() > 0 else int(pill.winfo_height())
        self._draw_tab_pill_bg(pill, bg, border, pw, ph)
        if index < len(self._tab_pill_widgets):
            body, dot, lbl, close_lbl = self._tab_pill_widgets[index]
            inner = getattr(pill, "_inner", None)
            if inner is not None and inner.winfo_exists():
                inner.configure(bg=bg, cursor=cursor)
            body.configure(bg=bg, cursor=cursor)
            dot.configure(bg=bg, cursor=cursor)
            lbl_cursor = cursor if state == "dragging" else "hand2"
            lbl_font = ("Segoe UI", 9, "bold" if is_active else "normal")
            lbl.configure(bg=bg, fg=fg, cursor=lbl_cursor, font=lbl_font)
            close_cursor = cursor if state == "dragging" else "hand2"
            close_fg = fg if state in ("pressed", "dragging") else self.palette.fg_muted
            close_lbl.configure(bg=bg, fg=close_fg, cursor=close_cursor)
            if inner is not None and inner.winfo_exists():
                inner.update_idletasks()
                new_pw = inner.winfo_reqwidth() + 12
                new_ph = max(26, inner.winfo_reqheight() + 6)
                if not self._dragging_tab and (new_pw != pw or new_ph != ph):
                    pill.configure(width=new_pw, height=new_ph)
                    pill.coords("content", new_pw // 2, new_ph // 2)
                    self._draw_tab_pill_bg(pill, bg, border, new_pw, new_ph)
        if index < len(getattr(self, "_tab_badges", [])):
            badge = self._tab_badges[index]
            if badge is not None and badge.winfo_exists():
                badge.update_appearance(parent_bg=bg)

    def _cancel_tab_animation(self) -> None:
        if self._tab_anim_job is not None:
            try:
                self.root.after_cancel(self._tab_anim_job)
            except tk.TclError:
                pass
            self._tab_anim_job = None

    def _tab_strip_left_offset(self) -> float:
        if self._grp_btn_frame is not None and self._grp_btn_frame.winfo_exists():
            return float(self._grp_btn_frame.winfo_x() + self._grp_btn_frame.winfo_width() + 5)
        return 3.0

    @staticmethod
    def _compute_tab_slot_xs(widths: List[int], gap: int = 3, start_x: float = 3.0) -> List[float]:
        x = float(start_x)
        slots: List[float] = []
        for w in widths:
            slots.append(x)
            x += w + gap
        return slots

    def _animate_tab_pills(
        self,
        targets: dict[tk.Widget, float],
        on_done: Optional[callable] = None,
        step: int = 0,
        total_steps: int = 7,
    ) -> None:
        self._cancel_tab_animation()
        if not targets:
            if on_done is not None:
                on_done()
            return

        # Ease-out cubic interpolation for smooth Chrome-like sliding
        t = min(1.0, (step + 1) / total_steps)
        eased = 1.0 - (1.0 - t) ** 3

        if step == 0:
            self._anim_starts = {
                w: self._pill_current_x.get(w, float(w.winfo_x())) for w in targets
            }

        for widget, target_x in targets.items():
            if not widget.winfo_exists():
                continue
            start_x = self._anim_starts.get(widget, target_x)
            cur_x = start_x + (target_x - start_x) * eased
            self._pill_current_x[widget] = cur_x
            widget.place_configure(x=round(cur_x))

        if step + 1 < total_steps:
            self._tab_anim_job = self.root.after(
                12,
                lambda: self._animate_tab_pills(targets, on_done=on_done, step=step + 1, total_steps=total_steps),
            )
        else:
            self._tab_anim_job = None
            if on_done is not None:
                on_done()

    def _find_group_drop_target(self, x_root: int, y_root: int) -> Optional[str]:
        for key, pill in self._group_pills:
            if not pill.winfo_exists():
                continue
            px = pill.winfo_rootx()
            py = pill.winfo_rooty()
            pw = pill.winfo_width()
            ph = pill.winfo_height()
            if px <= x_root <= px + pw and py <= y_root <= py + ph:
                return key
        return None

    def _highlight_group_drop_target(self, target_key: Optional[str]) -> None:
        if target_key == self._drop_target_group:
            return
        self._drop_target_group = target_key
        for key, pill in self._group_pills:
            if not pill.winfo_exists():
                continue
            is_target = key == target_key
            is_sel = self.prefs.active_tab_group == key
            border = self.palette.accent if (is_target or is_sel) else self.palette.border
            if isinstance(pill, RoundedButton):
                pill.update_appearance(border=border)
            else:
                pill.configure(
                    highlightbackground=border,
                    highlightthickness=2 if is_target else 1,
                )

    def _show_drag_ghost(self, tab_idx: int, x_root: int, y_root: int) -> None:
        if self._drag_ghost_win is None or not self._drag_ghost_win.winfo_exists():
            if not (0 <= tab_idx < len(self.tabs)):
                return
            tab = self.tabs[tab_idx]
            is_combined_split = (
                self.split_mode != "none"
                and tab_idx == self.split_indices[0]
                and 0 <= self.split_indices[1] < len(self.tabs)
            )
            if is_combined_split:
                p0, p1 = self.split_indices
                n0 = os.path.basename(self.tabs[p0].file_path) or self.tabs[p0].file_path
                n1 = os.path.basename(self.tabs[p1].file_path) or self.tabs[p1].file_path
                name = f"Split: {n0} | {n1}"
            else:
                name = os.path.basename(tab.file_path) or tab.file_path
            win = tk.Toplevel(self.root)
            win.overrideredirect(True)
            try:
                win.attributes("-topmost", True)
            except tk.TclError:
                pass
            frame = tk.Frame(
                win,
                bg=self.palette.selection_bg,
                highlightthickness=1,
                highlightbackground=self.palette.accent,
                padx=8,
                pady=2,
            )
            frame.pack()
            group_name = self._get_tab_group(tab)
            if group_name:
                grp_color = self.prefs.tab_groups.get(group_name, self.palette.accent)
                tk.Frame(frame, bg=grp_color, width=3).pack(side=tk.LEFT, fill=tk.Y, padx=(0, 4))
            tk.Label(
                frame,
                text=name,
                bg=self.palette.selection_bg,
                fg=self.palette.selection_fg,
                font=("Segoe UI", 9, "bold"),
            ).pack(side=tk.LEFT)
            self._drag_ghost_win = win
            self._drag_ghost_win.geometry(f"+{x_root + 8}+{y_root - 14}")
            if apply_popup_rounding(win, self.palette, radius=6):
                frame.configure(highlightthickness=0)
        else:
            self._drag_ghost_win.geometry(f"+{x_root + 8}+{y_root - 14}")

    def _hide_drag_ghost(self) -> None:
        if self._drag_ghost_win is not None:
            try:
                self._drag_ghost_win.destroy()
            except tk.TclError:
                pass
            self._drag_ghost_win = None

    def _on_tab_press(self, event: tk.Event, index: int) -> None:
        self._cancel_tab_animation()
        self._cancel_tab_leave()
        self._hide_tab_tooltip()
        self._drag_tab_index = index
        self._drag_start_x = event.x_root
        y_root = getattr(event, "y_root", 0)
        self._drag_start_y = y_root if isinstance(y_root, (int, float)) else 0
        self._dragging_tab = False
        self._drop_target_group = None
        if len(self._tab_pills) >= 2 or self._should_show_group_strip():
            self._style_tab_pill(index, state="pressed")

    def _on_tab_drag(self, event: tk.Event) -> None:
        if self._drag_tab_index is None or (len(self._tab_pills) < 2 and not self._should_show_group_strip()):
            return
        if not self._dragging_tab:
            y_root = getattr(event, "y_root", self._drag_start_y)
            dy = abs(y_root - self._drag_start_y) if isinstance(y_root, (int, float)) else 0
            if abs(event.x_root - self._drag_start_x) < 4 and dy < 4:
                return
            self._dragging_tab = True
            self.root.configure(cursor="fleur")
            self._style_tab_pill(self._drag_tab_index, state="dragging")
            self.tab_strip.update_idletasks()

            strip_h = max(self.tab_strip.winfo_height(), 24)
            self.tab_strip.configure(height=strip_h)
            self.tab_strip.pack_propagate(False)

            self._drag_widths = [max(int(p.winfo_width()), 24) for p in self._tab_pills]
            first_pill = self._tab_pills[0]
            self._drag_pill_y = max(0, int(first_pill.winfo_y())) if first_pill.winfo_y() > 0 else 3
            self._drag_pill_h = max(int(first_pill.winfo_height()), 18)
            slot_xs = self._compute_tab_slot_xs(self._drag_widths, start_x=self._tab_strip_left_offset())
            self._drag_pill_start_x = slot_xs[self._drag_tab_index]
            self._pill_current_x = {}

            for i, p in enumerate(self._tab_pills):
                p.pack_forget()
                p.place(x=round(slot_xs[i]), y=self._drag_pill_y, width=self._drag_widths[i], height=self._drag_pill_h)
                self._pill_current_x[p] = slot_xs[i]
            self._tab_pills[self._drag_tab_index].lift()

        curr = self._drag_tab_index
        dragged_pill = self._tab_pills[curr]
        dragged_w = self._drag_widths[curr]
        start_x = self._tab_strip_left_offset()
        total_w = sum(self._drag_widths) + 3 * (len(self._drag_widths) + 1) + int(start_x)
        max_x = max(int(start_x), max(self.tab_strip.winfo_width(), total_w) - dragged_w - 3)
        dx = event.x_root - self._drag_start_x
        new_x = max(start_x, min(float(max_x), self._drag_pill_start_x + dx))

        dragged_pill.place_configure(x=round(new_x))
        self._pill_current_x[dragged_pill] = new_x

        y_root = getattr(event, "y_root", None)
        if isinstance(y_root, (int, float)):
            drop_group = self._find_group_drop_target(event.x_root, y_root)
            self._highlight_group_drop_target(drop_group)
            strip_y = self.tab_strip.winfo_rooty()
            strip_h = self.tab_strip.winfo_height()
            outside_strip = y_root < strip_y or y_root > strip_y + strip_h
            if (outside_strip or drop_group is not None) and 0 <= curr < len(self._visible_tab_indices):
                self._show_drag_ghost(self._visible_tab_indices[curr], event.x_root, y_root)
            else:
                self._hide_drag_ghost()
            if drop_group is not None:
                return

        slot_xs = self._compute_tab_slot_xs(self._drag_widths, start_x=start_x)
        drag_center = new_x + (dragged_w / 2.0)
        target = sum(
            1
            for idx in range(len(self._tab_pills))
            if idx != curr and drag_center > slot_xs[idx] + (self._drag_widths[idx] / 2.0)
        )

        if target != curr:
            from_tab = self._visible_tab_indices[curr]
            to_tab = self._visible_tab_indices[target]
            self.move_tab(from_tab, to_tab, rerender=False)
            self._visible_tab_indices = self._compute_visible_tab_indices()
            pill = self._tab_pills.pop(curr)
            self._tab_pills.insert(target, pill)
            dot = self._tab_dots.pop(curr)
            self._tab_dots.insert(target, dot)
            if curr < len(self._tab_badges) and target <= len(self._tab_badges):
                bdg = self._tab_badges.pop(curr)
                self._tab_badges.insert(target, bdg)
            pw = self._tab_pill_widgets.pop(curr)
            self._tab_pill_widgets.insert(target, pw)
            w = self._drag_widths.pop(curr)
            self._drag_widths.insert(target, w)
            self._drag_tab_index = target

            new_slots = self._compute_tab_slot_xs(self._drag_widths, start_x=start_x)
            anim_targets = {
                self._tab_pills[i]: new_slots[i]
                for i in range(len(self._tab_pills))
                if i != target
            }
            self._animate_tab_pills(anim_targets)

    def _finish_tab_drag(self) -> None:
        self._hide_drag_ghost()
        self._cancel_tab_animation()
        for i, pill in enumerate(self._tab_pills):
            if not pill.winfo_exists():
                continue
            pill.place_forget()
            pill.pack(side=tk.LEFT, padx=(3, 0), pady=(3, 3))
            self._style_tab_pill(i, state="normal")
        self.tab_strip.pack_propagate(True)
        self._refresh_tab_dots()

    def _on_tab_release(self, _event: tk.Event) -> None:
        if self._drag_tab_index is None:
            return
        idx = self._drag_tab_index
        was_dragging = self._dragging_tab
        self._drag_tab_index = None
        self._dragging_tab = False
        self.root.configure(cursor="")
        if was_dragging:
            self._hide_drag_ghost()
            drop_group = self._drop_target_group
            self._highlight_group_drop_target(None)
            if drop_group is not None and 0 <= idx < len(self._visible_tab_indices):
                tab_idx = self._visible_tab_indices[idx]
                self._finish_tab_drag()
                self._assign_tab_group(tab_idx, "" if drop_group == "__ungrouped__" else drop_group)
                return
            if 0 <= idx < len(self._tab_pills) and self._drag_widths:
                slot_xs = self._compute_tab_slot_xs(self._drag_widths, start_x=self._tab_strip_left_offset())
                dragged_pill = self._tab_pills[idx]
                target_x = slot_xs[idx]
                cur_x = self._pill_current_x.get(dragged_pill, target_x)
                if abs(cur_x - target_x) > 1.5:
                    self._animate_tab_pills(
                        {dragged_pill: target_x},
                        on_done=self._finish_tab_drag,
                        total_steps=5,
                    )
                    return
            self._finish_tab_drag()
        else:
            tab_idx = self._visible_tab_indices[idx] if 0 <= idx < len(self._visible_tab_indices) else -1
            if tab_idx >= 0 and tab_idx != self.active_index:
                self.select_tab(tab_idx)
            else:
                self._style_tab_pill(idx, state="normal")

    def _refresh_tab_dots(self) -> None:
        dots = getattr(self, "_tab_dots", [])
        badges = getattr(self, "_tab_badges", [])
        if len(dots) != len(self._visible_tab_indices):
            self._render_tab_strip()
            return
        for pos, (dot, tab_idx) in enumerate(zip(dots, self._visible_tab_indices)):
            if not (0 <= tab_idx < len(self.tabs)):
                continue
            tab = self.tabs[tab_idx]
            color = self._status_color(tab.status)
            if str(dot.cget("fg")) != color:
                dot.configure(fg=color)
            if pos < len(badges):
                badge = badges[pos]
                err_cnt = getattr(tab, "error_count", 0)
                if badge is not None and badge.winfo_exists() and err_cnt > 0:
                    if badge.cget("text") != str(err_cnt):
                        badge.update_appearance(text=str(err_cnt))
                elif badge is None and err_cnt > 0:
                    self._render_tab_strip()
                    return

    def _show_tab_context_menu(self, event: tk.Event, index: int) -> None:
        self.select_tab(index)
        file_exists = 0 <= index < len(self.tabs) and os.path.isfile(self.tabs[index].file_path)
        if self._tab_context_menu is not None:
            try:
                self._tab_context_menu.destroy()
            except tk.TclError:
                pass
        menu = tk.Menu(self.root, tearoff=0)
        self._tab_context_menu = menu
        menu.add_command(label="Reload", command=lambda: self._reload_tab(index))
        menu.add_command(label="Clear View", command=lambda: self._clear_tab_view(index))
        menu.add_separator()
        menu.add_command(label="Copy Full Path", command=lambda: self._copy_tab_path(index))
        menu.add_command(
            label="Copy File",
            command=lambda: self._copy_tab_file(index),
            state=tk.NORMAL if file_exists else tk.DISABLED,
        )
        menu.add_command(
            label="Open Containing Folder",
            command=lambda: self._open_containing_folder(index),
        )
        menu.add_separator()
        menu.add_command(
            label="Move Left",
            command=lambda: self.move_tab(index, index - 1),
            state=tk.NORMAL if index > 0 else tk.DISABLED,
        )
        menu.add_command(
            label="Move Right",
            command=lambda: self.move_tab(index, index + 1),
            state=tk.NORMAL if index < len(self.tabs) - 1 else tk.DISABLED,
        )
        group_menu = tk.Menu(menu, tearoff=0)
        current_group = self._get_tab_group(self.tabs[index]) if 0 <= index < len(self.tabs) else ""
        self._tab_group_var = tk.StringVar(value=current_group)
        for grp_name in sorted(self.prefs.tab_groups.keys(), key=str.casefold):
            group_menu.add_radiobutton(
                label=grp_name,
                variable=self._tab_group_var,
                value=grp_name,
                command=lambda g=grp_name: self._assign_tab_group(index, g),
            )
        if self.prefs.tab_groups:
            group_menu.add_separator()
        group_menu.add_command(
            label="New Group...",
            command=lambda: self._open_new_group_dialog(index=index),
        )
        if current_group:
            group_menu.add_command(
                label="Remove from Group",
                command=lambda: self._assign_tab_group(index, ""),
            )
        menu.add_cascade(label="Assign Group", menu=group_menu)
        if self.palette.name == "light":
            apply_menu_theme(group_menu, self.palette)
        menu.add_command(
            label="Open in Split View...",
            command=lambda: self._open_split_dialog(primary_index=index),
            state=tk.NORMAL if len(self.tabs) >= 2 else tk.DISABLED,
        )
        if self.split_mode != "none":
            menu.add_command(
                label="Close Split View",
                command=lambda: self.set_split_mode("none"),
            )
        menu.add_separator()
        menu.add_command(label="Close", command=lambda: self.close_tab(index))
        menu.add_command(
            label="Close Others",
            command=self.close_other_tabs,
            state=tk.NORMAL if len(self.tabs) > 1 else tk.DISABLED,
        )
        menu.add_command(label="Close All", command=self.close_all_tabs)
        self._menu_popup.show(menu, event.x_root, event.y_root)

    def _clear_active_view(self) -> None:
        self._clear_tab_view(self.active_index)

    def _clear_tab_view(self, index: int) -> None:
        if 0 <= index < len(self.tabs):
            self.tabs[index].clear_view()

    def _reload_active_tab(self) -> None:
        self._reload_tab(self.active_index)

    def _reload_tab(self, index: int) -> None:
        if 0 <= index < len(self.tabs):
            self.tabs[index].reload_file()

    def _cycle_tab(self, delta: int) -> None:
        pool = self._visible_tab_indices if self._visible_tab_indices else list(range(len(self.tabs)))
        if len(pool) <= 1:
            return
        if self.active_index in pool:
            pos = pool.index(self.active_index)
            self.select_tab(pool[(pos + delta) % len(pool)])
        else:
            self.select_tab(pool[0])

    def _select_tab_number(self, number: int) -> None:
        pool = self._visible_tab_indices if self._visible_tab_indices else list(range(len(self.tabs)))
        idx = number - 1
        if 0 <= idx < len(pool):
            self.select_tab(pool[idx])

    def _open_quick_tab_switcher(self) -> None:
        if not self.tabs:
            return
        items = [
            (i, os.path.basename(t.file_path) or t.file_path, t.file_path, self._get_tab_group(t))
            for i, t in enumerate(self.tabs)
        ]

        def _on_pick(tab_idx: int) -> None:
            if not (0 <= tab_idx < len(self.tabs)):
                return
            if tab_idx not in self._visible_tab_indices:
                self.prefs.active_tab_group = ""
                self._pack_tab_strip()
                self._render_tab_strip()
            self.select_tab(tab_idx)

        QuickTabSwitcherDialog(
            self.root,
            self.palette,
            items,
            self.active_index,
            on_select=_on_pick,
        )

    def _copy_tab_path(self, index: int) -> None:
        if 0 <= index < len(self.tabs):
            self.tabs[index].copy_file_path()

    def _copy_tab_file(self, index: int) -> None:
        if 0 <= index < len(self.tabs):
            self.tabs[index].copy_file()

    def _open_containing_folder(self, index: int) -> None:
        if not (0 <= index < len(self.tabs)):
            return
        path = os.path.normpath(self.tabs[index].file_path)
        try:
            subprocess.Popen(["explorer", f"/select,{path}"])
        except OSError:
            pass

    def _status_color(self, status: FileStatus) -> str:
        if status == FileStatus.ERROR:
            return self.palette.status_error
        if status == FileStatus.CHANGED:
            return self.palette.status_changed
        return self.palette.status_unchanged

    def _refresh_empty_state(self) -> None:
        if self.tabs:
            self.empty_frame.pack_forget()
        else:
            self._render_empty_state()
            self.empty_frame.pack(fill=tk.BOTH, expand=True)

    def _render_empty_state(self) -> None:
        for child in self.empty_frame.winfo_children():
            child.destroy()
        bg = self.palette.bg_editor if self.palette.is_dark else self.palette.bg_surface
        self.empty_frame.configure(bg=bg)

        card = tk.Frame(
            self.empty_frame,
            bg=self.palette.bg_surface if self.palette.is_dark else self.palette.bg_elevated,
            highlightthickness=1,
            highlightbackground=self.palette.border,
            padx=32,
            pady=24,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")
        card_bg = card.cget("bg")

        tk.Label(
            card,
            text="PulseTail",
            font=("Segoe UI", 18, "bold"),
            bg=card_bg,
            fg=self.palette.fg_primary,
        ).pack(pady=(0, 4))
        tk.Label(
            card,
            text="Open a log file or drag & drop files anywhere on this window.",
            font=("Segoe UI", 9),
            bg=card_bg,
            fg=self.palette.fg_muted,
        ).pack(pady=(0, 14))

        RoundedButton(
            card,
            text="Open Log File...",
            icon_name="open",
            icon_size=14,
            height=30,
            pad_x=14,
            radius=8,
            parent_bg=card_bg,
            fill=self.palette.accent,
            fill_hover=self.palette.accent_hover,
            border=self.palette.accent,
            border_hover=self.palette.accent_hover,
            fg=self.palette.accent_fg,
            font_spec=("Segoe UI", 9, "bold"),
            command=self._open_file_dialog,
        ).pack(pady=(0, 14))

        existing_recents = [p for p in self.prefs.recent_files if os.path.exists(p)][:6]
        if existing_recents:
            tk.Frame(card, bg=self.palette.border, height=1).pack(fill=tk.X, pady=(0, 10))
            tk.Label(
                card,
                text="Recent Files",
                font=("Segoe UI", 9, "bold"),
                bg=card_bg,
                fg=self.palette.fg_primary,
                anchor="w",
            ).pack(fill=tk.X, pady=(0, 6))
            for path in existing_recents:
                row = tk.Label(
                    card,
                    text=f"  {os.path.basename(path)}   —   {path}",
                    font=("Segoe UI", 8),
                    bg=card_bg,
                    fg=self.palette.accent,
                    anchor="w",
                    cursor="hand2",
                    padx=4,
                    pady=2,
                )
                row.pack(fill=tk.X)
                row.bind("<Button-1>", lambda _e, p=path: self.open_file(p, activate=True))
                row.bind(
                    "<Enter>",
                    lambda _e, r=row: r.configure(bg=self.palette.bg_elevated),
                )
                row.bind(
                    "<Leave>",
                    lambda _e, r=row, cb=card_bg: r.configure(bg=cb),
                )

    def _apply_toolbar_icons(self) -> None:
        p = self.palette
        surf = p.bg_surface
        elev = p.bg_elevated
        fg = p.fg_primary
        muted = p.fg_muted
        bd = p.border
        for btn, icon_name, ic in (
            (self.menu_hamburger_btn, "menu", fg),
            (self.open_tool_btn, "open", fg),
            (self.reload_tool_btn, "reload", muted),
            (self.clear_tool_btn, "clear", muted),
            (self.hl_tool_btn, "highlight", p.accent),
            (self.find_tool_btn, "search", fg),
            (self.split_btn, "split", fg),
        ):
            btn.update_appearance(
                icon_name=icon_name,
                parent_bg=surf,
                fill=surf,
                fill_hover=elev,
                border=bd,
                border_hover=p.accent,
                fg=fg if btn in (self.open_tool_btn, self.hl_tool_btn, self.find_tool_btn, self.split_btn) else muted,
                fg_hover=fg,
                icon_color=ic,
                icon_color_hover=p.accent if btn is self.hl_tool_btn else fg,
            )
        if hasattr(self, "preset_btn"):
            self.preset_btn.update_appearance(
                text=f"{self.prefs.active_highlight_preset}  ▾",
                parent_bg=surf,
                fill=surf,
                fill_hover=elev,
                border=bd,
                border_hover=p.accent,
                fg=fg,
            )
        if hasattr(self, "toolbar_quick_switch_btn"):
            self.toolbar_quick_switch_btn.update_appearance(
                parent_bg=surf,
                fill=surf,
                fill_hover=elev,
                border=bd,
                border_hover=p.accent,
                fg=muted,
                fg_hover=fg,
                icon_color=muted,
                icon_color_hover=fg,
            )
        if hasattr(self, "update_dismiss_btn"):
            self.update_dismiss_btn.update_appearance(
                parent_bg=p.banner_bg,
                fill=surf,
                fill_hover=elev,
                border=bd,
                border_hover=p.accent,
                fg=fg,
            )
        if hasattr(self, "update_view_btn"):
            self.update_view_btn.update_appearance(
                parent_bg=p.banner_bg,
                fill=p.accent,
                fill_hover=p.accent_hover,
                border=p.accent,
                border_hover=p.accent_hover,
                fg=p.accent_fg,
            )
        self.sb_theme_btn.update_appearance(
            text=f"{p.label}  ▾",
            parent_bg=surf,
            fill=surf,
            fill_hover=elev,
            border=surf,
            border_hover=bd,
            fg=muted,
            fg_hover=fg,
            icon_color=muted,
        )
        self._update_follow_button_visual()

    def _show_preset_quick_menu(self, _event: tk.Event) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        for name in self.prefs.highlight_presets:
            menu.add_radiobutton(
                label=name,
                variable=self.active_highlight_preset_var,
                value=name,
                command=lambda n=name: self._select_highlight_preset(n),
            )
        x = self.preset_btn.winfo_rootx()
        y = self.preset_btn.winfo_rooty() + self.preset_btn.winfo_height() + 3
        self._menu_popup.show(menu, x, y)

    def _update_follow_button_visual(self) -> None:
        tab = self._active_tab()
        following = bool(tab.follow_tail) if tab is not None else self.follow_var.get()
        p = self.palette
        self.follow_tool_btn.update_appearance(
            text="Follow",
            icon_name="follow",
            parent_bg=p.bg_surface,
            fill=p.accent if following else p.bg_surface,
            fill_hover=p.accent_hover if following else p.bg_elevated,
            border=p.accent if following else p.border,
            border_hover=p.accent_hover if following else p.accent,
            fg=p.accent_fg if following else p.fg_muted,
            fg_hover=p.accent_fg if following else p.fg_primary,
            icon_color=p.accent_fg if following else p.fg_muted,
            icon_color_hover=p.accent_fg if following else p.fg_primary,
            font_spec=("Segoe UI", 9, "bold" if following else "normal"),
            style_tag="PillActive.TButton" if following else "Tool.TButton",
        )

    def _toggle_pin_from_toolbar(self) -> None:
        self.always_on_top_var.set(not self.always_on_top_var.get())
        self._toggle_always_on_top()
        self._apply_toolbar_icons()

    def _copy_active_path_from_toolbar(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.copy_file_path()

    def _toggle_split_sync_scroll(self) -> None:
        self.split_sync_scroll = not self.split_sync_scroll
        for tab in self.tabs:
            tab.set_sync_scroll_state(self.split_sync_scroll)

    def _on_tab_scroll_sync(self, source_tab: LogViewerTab, fraction: float) -> None:
        if not self.split_sync_scroll or self.split_mode == "none" or self._syncing_scroll:
            return
        self._syncing_scroll = True
        try:
            for idx in self.split_indices:
                if 0 <= idx < len(self.tabs):
                    other = self.tabs[idx]
                    if other is not source_tab:
                        other.sync_scroll_to(fraction)
        finally:
            self._syncing_scroll = False

    # ------------------------------------------------------------------
    # Polling & Active Tab Controls
    # ------------------------------------------------------------------
    def _schedule_poll(self) -> None:
        self._poll_job = self.root.after(self.prefs.update_interval_ms, self._poll_tabs)

    def _schedule_drop_poll(self) -> None:
        self._drop_job = self.root.after(100, self._poll_drops)

    def _poll_drops(self) -> None:
        pending = self._drop_handler.pop_pending()
        if pending:
            self.open_dropped_files(pending)
        self._schedule_drop_poll()

    # ------------------------------------------------------------------
    # Update Checker & Notifier
    # ------------------------------------------------------------------
    def _start_update_check(self, silent: bool = False) -> None:
        if self._update_check_in_progress:
            return
        self._update_check_in_progress = True

        def _worker() -> None:
            try:
                info = check_for_updates()
                self._update_queue.append((silent, info, None))
            except Exception as exc:
                self._update_queue.append((silent, None, str(exc)))

        threading.Thread(target=_worker, daemon=True).start()
        if self._update_poll_job is None:
            self._update_poll_job = self.root.after(150, self._poll_update_queue)

    def _poll_update_queue(self) -> None:
        self._update_poll_job = None
        if not self._update_queue:
            if self._update_check_in_progress:
                self._update_poll_job = self.root.after(150, self._poll_update_queue)
            return

        self._update_check_in_progress = False
        while self._update_queue:
            silent, info, err = self._update_queue.popleft()
            self._handle_update_result(silent, info, err)

    def _handle_update_result(
        self, silent: bool, info: Optional[UpdateInfo], err: Optional[str]
    ) -> None:
        if err:
            if not silent:
                UpdateStatusDialog(
                    self.root, self.palette, "Check for Updates", err, is_error=True
                )
            return
        if info is None:
            return
        if info.update_available:
            self._latest_update_info = info
            if silent:
                self._show_update_banner(info)
            else:
                UpdateDialog(
                    self.root,
                    info,
                    self.palette,
                    on_before_restart=self._on_close_app,
                )
        elif not silent:
            UpdateStatusDialog(
                self.root,
                self.palette,
                "Check for Updates",
                f"You are running the latest version (v{info.current_version}).",
            )

    def _show_update_banner(self, info: UpdateInfo) -> None:
        self.update_banner_label.configure(
            text=f"New version available: v{info.latest_version} (installed: v{info.current_version})"
        )
        self.update_banner.pack(side=tk.TOP, fill=tk.X, before=self.workspace)

    def _dismiss_update_banner(self) -> None:
        self.update_banner.pack_forget()

    def _open_update_dialog_from_banner(self) -> None:
        if self._latest_update_info is not None:
            UpdateDialog(
                self.root,
                self._latest_update_info,
                self.palette,
                on_before_restart=self._on_close_app,
            )

    def _poll_tabs(self) -> None:
        needs_tab_refresh = False
        for idx, tab in enumerate(self.tabs):
            changed = tab.poll_and_update()
            if changed:
                if idx != self.active_index and tab.status == FileStatus.CHANGED:
                    needs_tab_refresh = True
                elif tab.status == FileStatus.ERROR:
                    needs_tab_refresh = True
                if idx == self.active_index:
                    self._sync_controls_from_active()
        if needs_tab_refresh:
            self._refresh_tab_dots()
        self._schedule_poll()

    def _active_tab(self) -> Optional[LogViewerTab]:
        if 0 <= self.active_index < len(self.tabs):
            return self.tabs[self.active_index]
        return None

    def _cancel_status_flash(self) -> None:
        if self._status_flash_job is not None:
            self.root.after_cancel(self._status_flash_job)
            self._status_flash_job = None

    @staticmethod
    def _truncate_middle(text: str, max_chars: int) -> str:
        if max_chars <= 0 or len(text) <= max_chars:
            return text
        if max_chars <= 6:
            return text[:max_chars]
        keep_left = max(4, (max_chars - 1) // 2)
        keep_right = max(4, max_chars - 1 - keep_left)
        return f"{text[:keep_left]}…{text[-keep_right:]}"

    def _set_info_bar_text(self, full_text: str, bg: str, fg: str) -> None:
        self._info_bar_full_text = full_text
        if hasattr(self, "_info_bar_tooltip"):
            self._info_bar_tooltip.set_text(full_text)
        avail_w = self.info_bar.winfo_width()
        if avail_w > 20:
            # Approximate average glyph width for Segoe UI 8pt (~5.8px)
            max_chars = max(12, int((avail_w - 14) / 5.8))
            shown = self._truncate_middle(full_text, max_chars)
        else:
            shown = full_text
        self.info_bar.configure(text=shown, bg=bg, fg=fg)

    def _on_info_bar_resize(self, event: tk.Event) -> None:
        if event.width <= 20:
            return
        max_chars = max(12, int((event.width - 14) / 5.8))
        shown = self._truncate_middle(self._info_bar_full_text, max_chars)
        if str(self.info_bar.cget("text")) != shown:
            self.info_bar.configure(text=shown)

    def _show_transient_status(self, message: str, duration_ms: int = 2000) -> None:
        self._cancel_status_flash()
        self._set_info_bar_text(
            message,
            bg=self.palette.bg_info_bar,
            fg=self.palette.fg_primary,
        )
        self._status_flash_job = self.root.after(duration_ms, self._restore_info_bar)

    def _restore_info_bar(self) -> None:
        self._cancel_status_flash()
        self._sync_controls_from_active()

    def _sync_controls_from_active(self) -> None:
        tab = self._active_tab()
        self._update_follow_button_visual()
        p = self.palette
        surf = p.bg_surface
        elev = p.bg_elevated

        wrap_on = self.prefs.wrap_column > 0
        line_on = self.prefs.show_line_markers
        self.sb_wrap_btn.update_appearance(
            parent_bg=surf,
            fill=self._blend_hex(p.accent, surf, 0.14) if wrap_on else surf,
            fill_hover=elev,
            border=p.accent if wrap_on else p.border,
            border_hover=p.accent,
            fg=p.accent if wrap_on else p.fg_muted,
            icon_color=p.accent if wrap_on else p.fg_muted,
        )
        self.sb_line_btn.update_appearance(
            text="",
            parent_bg=surf,
            fill=self._blend_hex(p.accent, surf, 0.14) if line_on else surf,
            fill_hover=elev,
            border=p.accent if line_on else p.border,
            border_hover=p.accent,
            fg=p.accent if line_on else p.fg_muted,
            icon_color=p.accent if line_on else p.fg_muted,
        )
        self.sb_theme_btn.update_appearance(
            text=f"{p.label}  ▾",
            parent_bg=surf,
            fill=surf,
            fill_hover=elev,
            border=surf,
            border_hover=p.border,
            fg=p.fg_muted,
            fg_hover=p.fg_primary,
        )

        if tab is None:
            self.follow_var.set(True)
            self.encoding_var.set("UTF-8")
            self.sb_enc_btn.update_appearance(
                text="UTF-8",
                parent_bg=surf,
                fill=surf,
                fill_hover=elev,
                border=p.border,
                border_hover=p.accent,
                fg=p.fg_primary,
            )
            self.sb_stats_label.configure(text="")
            self.sb_err_badge.update_appearance(
                text="ERR 0", parent_bg=surf, fill=surf, border=p.border, fg=p.fg_muted
            )
            self.sb_warn_badge.update_appearance(
                text="WARN 0", parent_bg=surf, fill=surf, border=p.border, fg=p.fg_muted
            )
            self.live_badge.update_appearance(
                text="● IDLE", parent_bg=surf, fill=surf, border=p.border, fg=p.fg_muted
            )
            if self._status_flash_job is None:
                self._set_info_bar_text(
                    "Select a log file to view...",
                    bg=surf,
                    fg=p.fg_muted,
                )
            return

        self.follow_var.set(tab.follow_tail)
        enc_label = tab.encoding.upper()
        self.encoding_var.set(enc_label)
        self.sb_enc_btn.update_appearance(
            text=enc_label,
            parent_bg=surf,
            fill=surf,
            fill_hover=elev,
            border=p.border,
            border_hover=p.accent,
            fg=p.fg_primary,
        )

        err_cnt = getattr(tab, "error_count", 0)
        warn_cnt = getattr(tab, "warn_count", 0)
        if err_cnt > 0:
            self.sb_err_badge.update_appearance(
                text=f"ERR {err_cnt}",
                parent_bg=surf,
                fill=p.status_error_bg,
                fill_hover=self._blend_hex(p.status_error, p.status_error_bg, 0.2),
                border=self._blend_hex(p.status_error, surf, 0.45),
                border_hover=p.status_error,
                fg=p.status_error_fg,
            )
        else:
            self.sb_err_badge.update_appearance(
                text="ERR 0", parent_bg=surf, fill=surf, border=p.border, fg=p.fg_muted
            )
        if warn_cnt > 0:
            self.sb_warn_badge.update_appearance(
                text=f"WARN {warn_cnt}",
                parent_bg=surf,
                fill=p.hl_warn_bg,
                fill_hover=self._blend_hex(p.status_changed, p.hl_warn_bg, 0.2),
                border=self._blend_hex(p.status_changed, surf, 0.45),
                border_hover=p.status_changed,
                fg=p.hl_warn_fg,
            )
        else:
            self.sb_warn_badge.update_appearance(
                text="WARN 0", parent_bg=surf, fill=surf, border=p.border, fg=p.fg_muted
            )

        if tab.paused or not tab.follow_tail:
            self.live_badge.update_appearance(
                text="⏸ PAUSED",
                parent_bg=surf,
                fill=self._blend_hex(p.status_changed, surf, 0.14),
                border=self._blend_hex(p.status_changed, surf, 0.45),
                border_hover=p.status_changed,
                fg=p.status_changed,
            )
        else:
            self.live_badge.update_appearance(
                text="● LIVE",
                parent_bg=surf,
                fill=self._blend_hex(p.status_unchanged, surf, 0.14),
                border=self._blend_hex(p.status_unchanged, surf, 0.45),
                border_hover=p.status_unchanged,
                fg=p.status_unchanged,
            )

        size_kb = tab.file_size / 1024.0
        size_txt = f"{size_kb:.1f} KB" if tab.file_size >= 1024 else f"{tab.file_size} B"
        self.sb_stats_label.configure(text=f"{tab.line_count:,} lines · {size_txt}")

        if self._status_flash_job is not None:
            return

        if tab.status == FileStatus.ERROR:
            self._set_info_bar_text(
                f"{tab.file_path}  (ERROR: {tab.last_error})",
                bg=p.status_error_bg,
                fg=p.status_error_fg,
            )
        else:
            info_text = tab.file_path
            if tab.is_filtered:
                info_text += f"  [Filtered: {tab.visible_line_count}/{tab.total_line_count}]"
            self._set_info_bar_text(
                info_text,
                bg=surf,
                fg=p.fg_primary,
            )

    def _toggle_wrap(self) -> None:
        self.prefs.wrap_column = 0 if self.prefs.wrap_column > 0 else 80
        for tab in self.tabs:
            tab.apply_preferences(self.prefs, self.palette)
        self._sync_controls_from_active()

    def _toggle_line_numbers(self) -> None:
        self.prefs.show_line_markers = not self.prefs.show_line_markers
        for tab in self.tabs:
            tab.apply_preferences(self.prefs, self.palette)
        self._sync_controls_from_active()

    def _cycle_encoding(self) -> None:
        order = ("utf-8", "ansi", "ascii")
        tab = self._active_tab()
        cur = tab.encoding if tab is not None else self.encoding_var.get().lower()
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "utf-8"
        self._set_active_encoding(nxt)

    def _filter_severity(self, term: str) -> None:
        tab = self._active_tab()
        if tab is None:
            return
        tab.open_search_bar(filter_mode=True)
        if term == "ERROR":
            tab.search_bar.regex_var.set(True)
            tab.search_bar.query_var.set("ERROR|FATAL|EXCEPTION|CRITICAL")
        else:
            tab.search_bar.regex_var.set(False)
            tab.search_bar.query_var.set(term)
        tab.search_bar._emit_now()

    def _select_theme(self, theme_name: str) -> None:
        self.prefs.theme = theme_name
        if hasattr(self, "theme_var"):
            self.theme_var.set(theme_name)
        self._apply_palette_and_preferences()

    def _show_theme_quick_menu(self, event: tk.Event) -> None:
        if self._quick_theme_menu is not None:
            try:
                self._quick_theme_menu.destroy()
            except tk.TclError:
                pass
        themes = get_available_themes()
        menu = tk.Menu(self.root, tearoff=0)
        self._quick_theme_menu = menu
        for t_palette in themes:
            menu.add_radiobutton(
                label=t_palette.label,
                variable=self.theme_var,
                value=t_palette.name,
                command=lambda tn=t_palette.name: self._select_theme(tn),
            )
        bx = self.sb_theme_btn.winfo_rootx()
        est_h = len(themes) * 26 + 12
        by = max(4, self.sb_theme_btn.winfo_rooty() - est_h - 4)
        self._menu_popup.show(menu, bx, by)

    def _toggle_follow_tail(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.set_follow_tail(not tab.follow_tail)

    def _toggle_follow_tail_from_check(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.set_follow_tail(self.follow_var.get())

    def _toggle_pause(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.paused = not tab.paused
            self._sync_controls_from_active()

    def _jump_top(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.scroll_to_top()

    def _jump_bottom(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.scroll_to_bottom()

    def _set_active_encoding(self, encoding: str) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.set_encoding(encoding)
            self._sync_controls_from_active()

    def _copy_active(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.copy_selection()

    def _open_search(self, filter_mode: bool = False) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.open_search_bar(filter_mode=filter_mode)

    def _find_next(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.find_next()

    def _find_prev(self) -> None:
        tab = self._active_tab()
        if tab is not None:
            tab.find_prev()

    def _toggle_always_on_top(self) -> None:
        self.prefs.always_on_top = self.always_on_top_var.get()
        self.root.attributes("-topmost", self.prefs.always_on_top)

    def _toggle_menu_visibility(self) -> None:
        self.prefs.hide_main_menu = self.hide_menu_var.get()
        self._sync_menubar_visibility()

    def _toggle_menu_shortcut(self) -> None:
        self.hide_menu_var.set(not self.hide_menu_var.get())
        self._toggle_menu_visibility()

    # ------------------------------------------------------------------
    # Recent files & Preferences
    # ------------------------------------------------------------------
    def _record_recent_file(self, path: str) -> None:
        if path in self.prefs.recent_files:
            self.prefs.recent_files.remove(path)
        self.prefs.recent_files.insert(0, path)
        self.prefs.recent_files = self.prefs.recent_files[: self.prefs.max_recent_files]
        self._rebuild_recent_menu()

    def _rebuild_recent_menu(self) -> None:
        self.recent_menu.delete(0, tk.END)
        if not self.prefs.recent_files:
            self.recent_menu.add_command(label="(Empty)", state=tk.DISABLED)
            return
        for path in self.prefs.recent_files:
            self.recent_menu.add_command(
                label=path,
                command=lambda p=path: self.open_file(p, activate=True),
            )

    def _populate_highlight_preset_menu(self) -> None:
        self.highlight_preset_menu.delete(0, tk.END)
        self.active_highlight_preset_var.set(self.prefs.active_highlight_preset)
        for name in self.prefs.highlight_presets:
            self.highlight_preset_menu.add_radiobutton(
                label=name,
                variable=self.active_highlight_preset_var,
                value=name,
                command=lambda n=name: self._select_highlight_preset(n),
            )

    def _select_highlight_preset(self, preset_name: str) -> None:
        if preset_name not in self.prefs.highlight_presets:
            return
        self.prefs.active_highlight_preset = preset_name
        self.prefs.highlight_rules = copy.deepcopy(self.prefs.highlight_presets[preset_name])
        self.active_highlight_preset_var.set(preset_name)
        if hasattr(self, "preset_btn"):
            self.preset_btn.update_appearance(text=f"{preset_name}  ▾")
        self.highlighter.set_rules(self.prefs.highlight_rules)
        for tab in self.tabs:
            tab.rehighlight_all()

    def _open_highlighting_dialog(self) -> None:
        def on_apply(new_rules):
            self.prefs.highlight_rules = new_rules
            self.highlighter.set_rules(new_rules)
            for tab in self.tabs:
                tab.rehighlight_all()

        def on_apply_presets(new_presets, new_active):
            self.prefs.highlight_presets = new_presets
            self.prefs.active_highlight_preset = new_active
            self.active_highlight_preset_var.set(new_active)
            self._populate_highlight_preset_menu()
            if hasattr(self, "preset_btn"):
                self.preset_btn.update_appearance(text=f"{new_active}  ▾")

        HighlightingDialog(
            self.root,
            self.prefs.highlight_rules,
            self.palette,
            on_apply,
            presets=self.prefs.highlight_presets,
            active_preset=self.prefs.active_highlight_preset,
            on_apply_presets=on_apply_presets,
        )

    def _open_options_dialog(self) -> None:
        def on_apply(new_prefs: AppPreferences) -> None:
            self.prefs = new_prefs
            self.always_on_top_var.set(new_prefs.always_on_top)
            self.root.attributes("-topmost", new_prefs.always_on_top)
            self._apply_palette_and_preferences()

        OptionsDialog(self.root, self.prefs, self.palette, on_apply)

    def _apply_info_bar_chrome(self) -> None:
        self.info_bar.configure(relief="flat", bd=0, highlightthickness=0)

    def _apply_palette_and_preferences(self) -> None:
        self._menu_popup.close()
        self.palette = get_palette(self.prefs.theme)
        self._menu_popup.set_palette(self.palette)
        if hasattr(self, "theme_var"):
            self.theme_var.set(self.palette.name)
        apply_ttk_theme(self.root, self.palette)
        apply_menu_theme(self.menubar, self.palette)
        self._style_custom_menubar()
        self._sync_menubar_visibility()
        self._apply_info_bar_chrome()
        self._toolbar_sep.configure(bg=self.palette.border)
        for sep in getattr(self, "_toolbar_seps", []):
            sep.configure(bg=self.palette.border)
        self._status_sep.configure(bg=self.palette.border)
        self.status_bar.configure(bg=self.palette.bg_surface)
        self.sb_stats_label.configure(bg=self.palette.bg_surface, fg=self.palette.fg_muted)
        if hasattr(self, "preset_btn"):
            self.preset_btn.update_appearance(text=f"{self.prefs.active_highlight_preset}  ▾")
        self._apply_toolbar_icons()
        self.empty_frame.configure(bg=self.palette.bg_empty)
        self.update_banner.configure(bg=self.palette.banner_bg)
        self.update_banner_label.configure(
            bg=self.palette.banner_bg,
            fg=self.palette.banner_fg,
        )
        self._pack_tab_strip()
        self._render_tab_strip()
        if not self.tabs:
            self._render_empty_state()
        for tab in self.tabs:
            tab.apply_preferences(self.prefs, self.palette)
        self._layout_content_panes()
        self._sync_controls_from_active()

    def _load_prefs_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Load Preferences",
            filetypes=[("JSON Preferences", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        self.prefs = PreferencesManager.load_from_file(path)
        self._apply_loaded_preferences()

    def _save_prefs_file(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save Preferences",
            defaultextension=".json",
            filetypes=[("JSON Preferences", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        self._capture_session_state()
        PreferencesManager.save_to_file(self.prefs, path)

    def _load_prefs_registry(self) -> None:
        loaded = PreferencesManager.load_from_registry()
        if loaded is None:
            messagebox.showinfo("PulseTail", "No saved preferences found in the Windows Registry.")
            return
        self.prefs = loaded
        self._apply_loaded_preferences()

    def _save_prefs_registry(self) -> None:
        self._capture_session_state()
        PreferencesManager.save_to_registry(self.prefs)
        messagebox.showinfo("PulseTail", "Preferences saved to HKCU\\Software\\PulseTail.")

    def _apply_loaded_preferences(self) -> None:
        self.highlighter.set_rules(self.prefs.highlight_rules)
        self.active_highlight_preset_var.set(self.prefs.active_highlight_preset)
        self.always_on_top_var.set(self.prefs.always_on_top)
        self.root.attributes("-topmost", self.prefs.always_on_top)
        self.hide_menu_var.set(self.prefs.hide_main_menu)
        self._apply_palette_and_preferences()

    def _capture_session_state(self) -> None:
        self.prefs.open_files = [tab.file_path for tab in self.tabs]
        self.prefs.open_file_encodings = {tab.file_path: tab.encoding for tab in self.tabs}
        self.prefs.current_tab_index = max(0, self.active_index)
        if self.prefs.save_window_position:
            state = "normal"
            try:
                if self.root.state() == "zoomed":
                    state = "maximized"
                elif self.root.state() == "iconic":
                    state = "minimized"
            except tk.TclError:
                pass
            self.prefs.geometry.x = self.root.winfo_x()
            self.prefs.geometry.y = self.root.winfo_y()
            self.prefs.geometry.width = self.root.winfo_width()
            self.prefs.geometry.height = self.root.winfo_height()
            self.prefs.geometry.state = state

    def _on_close_app(self) -> None:
        self._close_custom_popups()
        if self._poll_job is not None:
            self.root.after_cancel(self._poll_job)
        if self._drop_job is not None:
            self.root.after_cancel(self._drop_job)
        if self._startup_update_job is not None:
            self.root.after_cancel(self._startup_update_job)
        if self._update_poll_job is not None:
            self.root.after_cancel(self._update_poll_job)
        self._cancel_status_flash()
        if self._status_flash_job is not None:
            self.root.after_cancel(self._status_flash_job)
        self._drop_handler.detach()
        clear_icon_cache(self.root)
        self._capture_session_state()
        try:
            PreferencesManager.save_to_file(self.prefs, self.config_path)
        except OSError:
            pass
        self.root.destroy()
