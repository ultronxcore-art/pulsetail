"""Main application window for PulseTail."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from collections import deque
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Deque, List, Optional, Tuple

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
    UpdateDialog,
    UpdateStatusDialog,
)
from .log_view import LogViewerTab
from .theme import ThemePalette, ThemedMenuPopup, apply_menu_theme, apply_ttk_theme, get_palette
from .win_dnd import WindowsFileDropHandler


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
        self._tab_pills: List[tk.Frame] = []
        self._drag_tab_index: Optional[int] = None
        self._drag_start_x: int = 0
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
        self.encoding_var = tk.StringVar(value="utf-8")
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
        view_menu.add_separator()
        view_menu.add_command(label="Top Half", command=lambda: self._tile_vertical_slice(0, 2))
        view_menu.add_command(label="Bottom Half", command=lambda: self._tile_vertical_slice(1, 2))
        view_menu.add_command(label="1 Top Third", command=lambda: self._tile_vertical_slice(0, 3))
        view_menu.add_command(label="2 Middle Third", command=lambda: self._tile_vertical_slice(1, 3))
        view_menu.add_command(label="3 Bottom Third", command=lambda: self._tile_vertical_slice(2, 3))
        self.menubar.add_cascade(label="View", menu=view_menu)

        # Preferences
        pref_menu = tk.Menu(self.menubar, tearoff=0)
        pref_menu.add_command(label="Options...", command=self._open_options_dialog)
        pref_menu.add_command(label="Highlighting...", command=self._open_highlighting_dialog)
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
                lambda _e, w=btn: w.configure(bg=self.palette.bg_root),
            )
            self._menu_buttons.append(btn)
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

    def _sync_menubar_visibility(self) -> None:
        if self.prefs.hide_main_menu:
            self.root.config(menu="")
            self.custom_menubar.pack_forget()
            return
        if self.palette.name == "light":
            self.custom_menubar.pack_forget()
            self.root.config(menu=self.menubar)
        else:
            self.root.config(menu="")
            self.custom_menubar.pack(side=tk.TOP, fill=tk.X, before=self.toolbar)

    def _build_layout(self) -> None:
        # Single compact classic toolbar with inline status field
        self.toolbar = ttk.Frame(self.root, style="Surface.TFrame", padding=(3, 2))
        self.toolbar.pack(side=tk.TOP, fill=tk.X)
        self._sync_menubar_visibility()

        ttk.Button(
            self.toolbar, text="Open", style="Tool.TButton", command=self._open_file_dialog
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(
            self.toolbar, text="Highlighting", style="Tool.TButton", command=self._open_highlighting_dialog
        ).pack(side=tk.LEFT, padx=(0, 4))

        self.follow_chk = ttk.Checkbutton(
            self.toolbar,
            text="Follow Tail",
            style="Surface.TCheckbutton",
            variable=self.follow_var,
            command=self._toggle_follow_tail_from_check,
        )
        self.follow_chk.pack(side=tk.LEFT, padx=(2, 6))

        self.enc_combo = ttk.Combobox(
            self.toolbar,
            textvariable=self.encoding_var,
            values=["UTF-8", "ANSI", "ASCII"],
            state="readonly",
            width=7,
        )
        self.enc_combo.set("UTF-8")
        self.enc_combo.pack(side=tk.LEFT, padx=(0, 4))
        self.enc_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._set_active_encoding(self.encoding_var.get().lower()),
        )

        self.info_bar = tk.Label(
            self.toolbar,
            text="Select a log file to view...",
            anchor="w",
            padx=6,
            pady=2,
            bg=self.palette.bg_info_bar,
            fg=self.palette.fg_primary,
            font=("Segoe UI", 9),
        )
        self._apply_info_bar_chrome()
        self.info_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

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
        ttk.Button(
            self.update_banner,
            text="Dismiss",
            style="Tool.TButton",
            command=self._dismiss_update_banner,
        ).pack(side=tk.RIGHT, padx=(4, 0))
        ttk.Button(
            self.update_banner,
            text="View Update...",
            style="Tool.TButton",
            command=self._open_update_dialog_from_banner,
        ).pack(side=tk.RIGHT, padx=(4, 0))

        # Main workspace container (goes all the way to the bottom)
        self.workspace = ttk.Frame(self.root)
        self.workspace.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Tab strip
        self.tab_strip = tk.Frame(self.workspace, bg=self.palette.bg_surface, height=24)
        self.content_area = ttk.Frame(self.workspace)
        self._pack_tab_strip()

        # Minimal neutral empty canvas when no file is open
        self.empty_frame = tk.Frame(self.content_area, bg=self.palette.bg_empty)

    def _pack_tab_strip(self) -> None:
        self.tab_strip.pack_forget()
        self.content_area.pack_forget()
        side = tk.BOTTOM if self.prefs.tab_position == "bottom" else tk.TOP
        if self._should_show_tabs():
            self.tab_strip.pack(side=side, fill=tk.X)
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
        if 0 <= prev_index < len(self.tabs) and prev_index != index:
            self.tabs[prev_index].pack_forget()
        self.active_index = index
        active = self.tabs[index]
        if prev_index != index:
            active.pack(fill=tk.BOTH, expand=True)
        # Clear "changed" indicator once viewed.
        if active.status == FileStatus.CHANGED:
            active.status = FileStatus.UNCHANGED
        if len(self._tab_pills) == len(self.tabs):
            if 0 <= prev_index < len(self._tab_pills) and prev_index != index:
                self._style_tab_pill(prev_index, state="normal")
            self._style_tab_pill(index, state="normal")
            self._refresh_tab_dots()
        else:
            self._render_tab_strip()
        self._sync_controls_from_active()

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
            self.active_index = -1
        else:
            new_idx = min(index, len(self.tabs) - 1)
            self.active_index = -1
            self.select_tab(new_idx)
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
        self.active_index = 0
        keep.pack(fill=tk.BOTH, expand=True)
        self._pack_tab_strip()
        self._render_tab_strip()

    def close_all_tabs(self) -> None:
        for tab in self.tabs:
            tab.destroy()
        self.tabs.clear()
        self.active_index = -1
        self._pack_tab_strip()
        self._render_tab_strip()
        self._refresh_empty_state()
        self._sync_controls_from_active()

    def _render_tab_strip(self) -> None:
        self._cancel_tab_animation()
        self._hide_tab_tooltip()
        self._hovered_tab_index = None
        self.tab_strip.pack_propagate(True)
        for child in self.tab_strip.winfo_children():
            child.destroy()
        self._tab_pills = []
        self._tab_dots: List[tk.Label] = []

        self.tab_strip.configure(bg=self.palette.bg_surface)
        for idx, tab in enumerate(self.tabs):
            is_active = idx == self.active_index
            bg = self.palette.bg_elevated if is_active else self.palette.bg_surface
            tab_border = (
                self.palette.accent
                if is_active and self.palette.name != "light"
                else self.palette.border
            )
            pill = tk.Frame(
                self.tab_strip,
                bg=bg,
                padx=6,
                pady=2,
                highlightthickness=1,
                highlightbackground=tab_border,
            )
            pill.pack(side=tk.LEFT, padx=(3, 0), pady=(3, 3))
            self._tab_pills.append(pill)

            dot_color = self._status_color(tab.status)
            dot = tk.Label(pill, text="●", fg=dot_color, bg=bg, font=("Segoe UI", 8))
            dot.pack(side=tk.LEFT, padx=(0, 4))
            self._tab_dots.append(dot)

            name = os.path.basename(tab.file_path) or tab.file_path
            lbl = tk.Label(
                pill,
                text=name,
                fg=self.palette.fg_primary if is_active else self.palette.fg_muted,
                bg=bg,
                font=("Segoe UI", 9, "bold" if is_active else "normal"),
                cursor="hand2",
            )
            lbl.pack(side=tk.LEFT)
            close_lbl = tk.Label(
                pill,
                text="×",
                fg=self.palette.fg_muted,
                bg=bg,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
                padx=3,
            )
            close_lbl.pack(side=tk.LEFT, padx=(4, 0))

            for widget in (pill, dot, lbl):
                widget.bind("<ButtonPress-1>", lambda e, p=pill: self._on_tab_press(e, self._tab_pills.index(p)))
                widget.bind("<B1-Motion>", self._on_tab_drag)
                widget.bind("<ButtonRelease-1>", self._on_tab_release)
                widget.bind("<Button-3>", lambda e, p=pill: self._show_tab_context_menu(e, self._tab_pills.index(p)))
            for widget in (pill, dot, lbl, close_lbl):
                widget.bind("<Button-2>", lambda _e, p=pill: self._close_tab_by_pill(p))
                widget.bind("<Enter>", lambda _e, p=pill: self._on_tab_enter(p))
                widget.bind("<Leave>", lambda _e, p=pill: self._on_tab_leave(p))
            close_lbl.bind("<Button-1>", lambda _e, p=pill: self._close_tab_by_pill(p))
            close_lbl.bind("<Enter>", lambda _e, c=close_lbl: self._on_close_enter(c), add="+")
            close_lbl.bind("<Leave>", lambda _e, p=pill, c=close_lbl: self._on_close_leave(p, c), add="+")

    def _close_tab_by_pill(self, pill: tk.Frame) -> None:
        self._hide_tab_tooltip()
        if pill in self._tab_pills:
            self.close_tab(self._tab_pills.index(pill))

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
        idx = self._tab_pills.index(pill)
        if not (0 <= idx < len(self.tabs)):
            return
        full_path = self.tabs[idx].file_path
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
        x = pill.winfo_rootx()
        y = pill.winfo_rooty() + pill.winfo_height() + 4
        win.geometry(f"+{x}+{y}")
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

    def _on_close_leave(self, pill: tk.Frame, close_lbl: tk.Label) -> None:
        if self._dragging_tab or self._drag_tab_index is not None:
            return
        bg = pill.cget("bg") if pill.winfo_exists() else self.palette.bg_surface
        close_lbl.configure(fg=self.palette.fg_muted, bg=bg)

    def _style_tab_pill(self, index: int, state: str = "normal") -> None:
        """Update visual styling and cursor of a tab pill for normal, hover, pressed, or dragging state."""
        if not (0 <= index < len(self._tab_pills)):
            return
        pill = self._tab_pills[index]
        is_active = index == self.active_index
        if state in ("pressed", "dragging"):
            bg = self.palette.selection_bg
            border = self.palette.accent
            fg = self.palette.selection_fg
            cursor = "fleur" if state == "dragging" else "hand2"
        elif state == "hover":
            bg = self.palette.bg_elevated
            border = self.palette.accent if is_active else self.palette.border
            fg = self.palette.fg_primary
            cursor = ""
        else:
            bg = self.palette.bg_elevated if is_active else self.palette.bg_surface
            border = (
                self.palette.accent
                if is_active and self.palette.name != "light"
                else self.palette.border
            )
            fg = self.palette.fg_primary if is_active else self.palette.fg_muted
            cursor = ""

        pill.configure(bg=bg, highlightbackground=border, cursor=cursor)
        children = pill.winfo_children()
        # children order: dot (0), lbl (1), close_lbl (2)
        if len(children) >= 1:
            children[0].configure(bg=bg, cursor=cursor)
        if len(children) >= 2:
            lbl_cursor = cursor if state == "dragging" else "hand2"
            lbl_font = ("Segoe UI", 9, "bold" if is_active else "normal")
            children[1].configure(bg=bg, fg=fg, cursor=lbl_cursor, font=lbl_font)
        if len(children) >= 3:
            close_cursor = cursor if state == "dragging" else "hand2"
            close_fg = fg if state in ("pressed", "dragging") else self.palette.fg_muted
            children[2].configure(bg=bg, fg=close_fg, cursor=close_cursor)

    def _cancel_tab_animation(self) -> None:
        if self._tab_anim_job is not None:
            try:
                self.root.after_cancel(self._tab_anim_job)
            except tk.TclError:
                pass
            self._tab_anim_job = None

    @staticmethod
    def _compute_tab_slot_xs(widths: List[int], gap: int = 3) -> List[float]:
        x = float(gap)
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
                16,
                lambda: self._animate_tab_pills(targets, on_done=on_done, step=step + 1, total_steps=total_steps),
            )
        else:
            self._tab_anim_job = None
            if on_done is not None:
                on_done()

    def _on_tab_press(self, event: tk.Event, index: int) -> None:
        self._cancel_tab_animation()
        self._cancel_tab_leave()
        self._hide_tab_tooltip()
        self._drag_tab_index = index
        self._drag_start_x = event.x_root
        self._dragging_tab = False
        if len(self.tabs) >= 2:
            self._style_tab_pill(index, state="pressed")

    def _on_tab_drag(self, event: tk.Event) -> None:
        if self._drag_tab_index is None or len(self.tabs) < 2:
            return
        if not self._dragging_tab:
            if abs(event.x_root - self._drag_start_x) < 6:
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
            slot_xs = self._compute_tab_slot_xs(self._drag_widths)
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
        total_w = sum(self._drag_widths) + 3 * (len(self._drag_widths) + 1)
        max_x = max(3, max(self.tab_strip.winfo_width(), total_w) - dragged_w - 3)
        dx = event.x_root - self._drag_start_x
        new_x = max(3.0, min(float(max_x), self._drag_pill_start_x + dx))

        dragged_pill.place_configure(x=round(new_x))
        self._pill_current_x[dragged_pill] = new_x

        slot_xs = self._compute_tab_slot_xs(self._drag_widths)
        drag_center = new_x + (dragged_w / 2.0)
        target = sum(
            1
            for idx in range(len(self._tab_pills))
            if idx != curr and drag_center > slot_xs[idx] + (self._drag_widths[idx] / 2.0)
        )

        if target != curr:
            self.move_tab(curr, target, rerender=False)
            pill = self._tab_pills.pop(curr)
            self._tab_pills.insert(target, pill)
            dot = self._tab_dots.pop(curr)
            self._tab_dots.insert(target, dot)
            w = self._drag_widths.pop(curr)
            self._drag_widths.insert(target, w)
            self._drag_tab_index = target

            new_slots = self._compute_tab_slot_xs(self._drag_widths)
            anim_targets = {
                self._tab_pills[i]: new_slots[i]
                for i in range(len(self._tab_pills))
                if i != target
            }
            self._animate_tab_pills(anim_targets)

    def _finish_tab_drag(self) -> None:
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
            if 0 <= idx < len(self._tab_pills) and self._drag_widths:
                slot_xs = self._compute_tab_slot_xs(self._drag_widths)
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
        elif idx != self.active_index:
            self.select_tab(idx)
        else:
            self._style_tab_pill(idx, state="normal")

    def _refresh_tab_dots(self) -> None:
        dots = getattr(self, "_tab_dots", [])
        if len(dots) != len(self.tabs):
            self._render_tab_strip()
            return
        for dot, tab in zip(dots, self.tabs):
            color = self._status_color(tab.status)
            if str(dot.cget("fg")) != color:
                dot.configure(fg=color)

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
        menu.add_separator()
        menu.add_command(label="Close", command=lambda: self.close_tab(index))
        menu.add_command(label="Close Others", command=self.close_other_tabs)
        menu.add_command(label="Close All", command=self.close_all_tabs)
        if self.palette.name == "light":
            apply_menu_theme(menu, self.palette)
            menu.tk_popup(event.x_root, event.y_root)
        else:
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
        if len(self.tabs) <= 1:
            return
        self.select_tab((self.active_index + delta) % len(self.tabs))

    def _select_tab_number(self, number: int) -> None:
        idx = number - 1
        if 0 <= idx < len(self.tabs):
            self.select_tab(idx)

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
            self.empty_frame.pack(fill=tk.BOTH, expand=True)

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

    def _show_transient_status(self, message: str, duration_ms: int = 2000) -> None:
        self._cancel_status_flash()
        self.info_bar.configure(
            text=message,
            bg=self.palette.bg_info_bar,
            fg=self.palette.fg_primary,
        )
        self._status_flash_job = self.root.after(duration_ms, self._restore_info_bar)

    def _restore_info_bar(self) -> None:
        self._cancel_status_flash()
        self._sync_controls_from_active()

    def _sync_controls_from_active(self) -> None:
        tab = self._active_tab()
        if tab is None:
            self.follow_var.set(True)
            self.encoding_var.set("UTF-8")
            if self._status_flash_job is None:
                self.info_bar.configure(
                    text="Select a log file to view...",
                    bg=self.palette.bg_info_bar,
                    fg=self.palette.fg_primary,
                )
            return

        self.follow_var.set(tab.follow_tail)
        self.encoding_var.set(tab.encoding.upper())

        if self._status_flash_job is not None:
            return

        if tab.status == FileStatus.ERROR:
            self.info_bar.configure(
                text=f"{tab.file_path}  (ERROR: {tab.last_error})",
                bg=self.palette.status_error_bg,
                fg=self.palette.status_error_fg,
            )
        else:
            info_text = f"{tab.file_path}  —  {tab.line_count} lines, {tab.file_size:,} B"
            if tab.is_filtered:
                info_text += f"  [Filtered: {tab.visible_line_count}/{tab.total_line_count}]"
            normal_bg = (
                self.palette.bg_editor
                if self.palette.name != "light"
                else self.palette.bg_elevated
            )
            self.info_bar.configure(
                text=info_text,
                bg=normal_bg,
                fg=self.palette.fg_primary,
            )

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

    def _open_highlighting_dialog(self) -> None:
        def on_apply(new_rules):
            self.prefs.highlight_rules = new_rules
            self.highlighter.set_rules(new_rules)
            for tab in self.tabs:
                tab.rehighlight_all()

        HighlightingDialog(self.root, self.prefs.highlight_rules, self.palette, on_apply)

    def _open_options_dialog(self) -> None:
        def on_apply(new_prefs: AppPreferences) -> None:
            self.prefs = new_prefs
            self.always_on_top_var.set(new_prefs.always_on_top)
            self.root.attributes("-topmost", new_prefs.always_on_top)
            self._apply_palette_and_preferences()

        OptionsDialog(self.root, self.prefs, self.palette, on_apply)

    def _apply_info_bar_chrome(self) -> None:
        if self.palette.name == "light":
            self.info_bar.configure(relief="sunken", bd=1, highlightthickness=0)
        else:
            self.info_bar.configure(
                relief="flat",
                bd=0,
                highlightthickness=1,
                highlightbackground=self.palette.border,
            )

    def _apply_palette_and_preferences(self) -> None:
        self._menu_popup.close()
        self.palette = get_palette(self.prefs.theme)
        self._menu_popup.set_palette(self.palette)
        apply_ttk_theme(self.root, self.palette)
        apply_menu_theme(self.menubar, self.palette)
        self._style_custom_menubar()
        self._sync_menubar_visibility()
        self._apply_info_bar_chrome()
        self.empty_frame.configure(bg=self.palette.bg_empty)
        self.update_banner.configure(bg=self.palette.banner_bg)
        self.update_banner_label.configure(
            bg=self.palette.banner_bg,
            fg=self.palette.banner_fg,
        )
        self._pack_tab_strip()
        self._render_tab_strip()
        for tab in self.tabs:
            tab.apply_preferences(self.prefs, self.palette)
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
        self._capture_session_state()
        try:
            PreferencesManager.save_to_file(self.prefs, self.config_path)
        except OSError:
            pass
        self.root.destroy()
