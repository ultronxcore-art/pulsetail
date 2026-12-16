"""Modal dialogs for Highlighting, Options, CLI Usage, and About."""

from __future__ import annotations

import copy
import tkinter as tk
import webbrowser
from tkinter import colorchooser, font as tkfont, messagebox, ttk
from typing import Callable, List, Optional

from .. import __version__
from ..highlighter import HighlightEngine
from ..models import (
    AppPreferences,
    FollowDeactivateMode,
    HighlightRule,
    TabShowThreshold,
)
from ..updater import UpdateInfo
from .theme import (
    ThemePalette,
    apply_window_chrome,
    get_available_themes,
    get_palette,
    resolve_highlight_colors,
)


def _center_on_parent(win: tk.Toplevel, parent: tk.Tk, width: int, height: int) -> None:
    """Position `win` centered over `parent` and clamped to screen bounds."""
    parent.update_idletasks()
    px = parent.winfo_rootx()
    py = parent.winfo_rooty()
    pw = max(parent.winfo_width(), width)
    ph = max(parent.winfo_height(), height)
    x = max(0, min(px + (pw - width) // 2, win.winfo_screenwidth() - width))
    y = max(0, min(py + (ph - height) // 2, win.winfo_screenheight() - height - 40))
    win.geometry(f"{width}x{height}+{x}+{y}")


def _finalize_dialog(
    win: tk.Toplevel,
    parent: tk.Tk,
    palette: ThemePalette,
    min_width: int,
    min_height: int,
    grab: bool = False,
) -> None:
    """Auto-size dialog to fit widgets, center it, apply window chrome, and show."""
    win.update_idletasks()
    max_w = max(320, win.winfo_screenwidth() - 32)
    max_h = max(240, win.winfo_screenheight() - 60)
    width = min(max_w, max(min_width, win.winfo_reqwidth() + 8))
    height = min(max_h, max(min_height, win.winfo_reqheight() + 8))
    win.minsize(width, height)
    _center_on_parent(win, parent, width, height)
    apply_window_chrome(win, palette)
    win.deiconify()
    if grab:
        win.grab_set()


class HighlightingDialog(tk.Toplevel):
    """Dialog to manage ordered line-highlighting rules."""

    def __init__(
        self,
        parent: tk.Tk,
        rules: List[HighlightRule],
        palette: ThemePalette,
        on_apply: Callable[[List[HighlightRule]], None],
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Highlighting Rules — PulseTail")
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        self.palette = palette
        self.on_apply = on_apply
        self.rules: List[HighlightRule] = copy.deepcopy(rules)
        self.selected_idx: int = 0 if self.rules else -1

        self._build_ui()
        self._refresh_list()
        _finalize_dialog(self, parent, palette, 680, 440, grab=True)

    def _build_ui(self) -> None:
        main = ttk.Frame(self, padding=12)
        main.pack(fill=tk.BOTH, expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=1)

        # Left: rule list
        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)

        self.listbox = tk.Listbox(
            left,
            bg=self.palette.bg_editor,
            fg=self.palette.fg_primary,
            selectbackground=self.palette.accent,
            selectforeground=self.palette.accent_fg,
            borderwidth=1,
            highlightthickness=1,
            highlightbackground=self.palette.border,
            relief="flat",
        )
        self.listbox.grid(row=0, column=0, sticky="nsew")
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        btn_row = ttk.Frame(left)
        btn_row.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(btn_row, text="Add", command=self._add_rule).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(btn_row, text="Remove", command=self._remove_rule).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(btn_row, text="Up", command=lambda: self._move_rule(-1)).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(btn_row, text="Down", command=lambda: self._move_rule(1)).pack(side=tk.LEFT)

        # Right: rule editor
        right = ttk.LabelFrame(main, text="Rule Properties", padding=12)
        right.grid(row=0, column=1, sticky="ns")

        ttk.Label(right, text="Match String:").grid(row=0, column=0, sticky="w")
        self.pattern_var = tk.StringVar()
        self.pattern_entry = ttk.Entry(right, textvariable=self.pattern_var, width=28)
        self.pattern_entry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 10))

        self.fg_var = tk.StringVar(value="#FFFFFF")
        self.bg_var = tk.StringVar(value="#7F1D1D")

        ttk.Label(right, text="Foreground Color:").grid(row=2, column=0, sticky="w")
        self.fg_btn = tk.Button(
            right,
            width=10,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=self.palette.border,
            command=self._pick_fg,
        )
        self.fg_btn.grid(row=2, column=1, sticky="e", pady=4)

        ttk.Label(right, text="Background Color:").grid(row=3, column=0, sticky="w")
        self.bg_btn = tk.Button(
            right,
            width=10,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=self.palette.border,
            command=self._pick_bg,
        )
        self.bg_btn.grid(row=3, column=1, sticky="e", pady=4)

        self.ignore_case_var = tk.BooleanVar(value=True)
        self.invert_var = tk.BooleanVar(value=False)
        self.regex_var = tk.BooleanVar(value=False)
        self.enabled_var = tk.BooleanVar(value=True)

        ttk.Checkbutton(right, text="Ignore Case", variable=self.ignore_case_var).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(8, 2)
        )
        ttk.Checkbutton(right, text="Invert Match", variable=self.invert_var).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=2
        )
        ttk.Checkbutton(right, text="Regex", variable=self.regex_var).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=2
        )
        ttk.Checkbutton(right, text="Enabled", variable=self.enabled_var).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=2
        )

        ttk.Button(right, text="Update Rule", command=self._commit_editor).grid(
            row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        # Bottom action bar
        bottom = ttk.Frame(main)
        bottom.grid(row=1, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(bottom, text="Cancel", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bottom, text="Apply", style="Accent.TButton", command=self._save_and_close).pack(
            side=tk.RIGHT
        )

    def _refresh_list(self) -> None:
        self.listbox.delete(0, tk.END)
        for idx, rule in enumerate(self.rules):
            marker = "▶ " if idx == self.selected_idx else "   "
            prefix = "[ON] " if rule.enabled else "[OFF] "
            inv = " (invert)" if rule.invert_match else ""
            reg = " [regex]" if rule.use_regex else ""
            self.listbox.insert(tk.END, f"{marker}{prefix}{rule.pattern}{inv}{reg}")
            fg, bg = resolve_highlight_colors(rule.fg_color, rule.bg_color, self.palette)
            self.listbox.itemconfig(idx, fg=fg, bg=bg)
        if 0 <= self.selected_idx < len(self.rules):
            self.listbox.selection_set(self.selected_idx)
            self._load_editor(self.rules[self.selected_idx])

    def _on_select(self, _event: tk.Event) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        self.selected_idx = sel[0]
        self._refresh_list()

    def _load_editor(self, rule: HighlightRule) -> None:
        fg, bg = resolve_highlight_colors(rule.fg_color, rule.bg_color, self.palette)
        self.listbox.configure(selectbackground=bg, selectforeground=fg)
        self.pattern_var.set(rule.pattern)
        self.fg_var.set(rule.fg_color)
        self.bg_var.set(rule.bg_color)
        self.fg_btn.configure(bg=fg)
        self.bg_btn.configure(bg=bg)
        self.ignore_case_var.set(rule.ignore_case)
        self.invert_var.set(rule.invert_match)
        self.regex_var.set(rule.use_regex)
        self.enabled_var.set(rule.enabled)

    def _commit_editor(self) -> bool:
        if not (0 <= self.selected_idx < len(self.rules)):
            return True
        pattern = self.pattern_var.get()
        use_regex = self.regex_var.get()
        if use_regex:
            err = HighlightEngine.validate_regex(pattern)
            if err is not None:
                messagebox.showerror("Invalid Regex", err, parent=self)
                return False
        self.rules[self.selected_idx] = HighlightRule(
            pattern=pattern,
            fg_color=self.fg_var.get(),
            bg_color=self.bg_var.get(),
            ignore_case=self.ignore_case_var.get(),
            invert_match=self.invert_var.get(),
            enabled=self.enabled_var.get(),
            use_regex=use_regex,
        )
        self._refresh_list()
        return True

    def _pick_fg(self) -> None:
        color = colorchooser.askcolor(color=self.fg_btn.cget("bg"), parent=self)[1]
        if color:
            self.fg_var.set(color)
            self.fg_btn.configure(bg=color)

    def _pick_bg(self) -> None:
        color = colorchooser.askcolor(color=self.bg_btn.cget("bg"), parent=self)[1]
        if color:
            self.bg_var.set(color)
            self.bg_btn.configure(bg=color)

    def _add_rule(self) -> None:
        self.rules.append(
            HighlightRule(
                pattern="NEW_PATTERN",
                fg_color=self.palette.hl_error_fg,
                bg_color=self.palette.hl_error_bg,
            )
        )
        self.selected_idx = len(self.rules) - 1
        self._refresh_list()

    def _remove_rule(self) -> None:
        if 0 <= self.selected_idx < len(self.rules):
            self.rules.pop(self.selected_idx)
            self.selected_idx = min(self.selected_idx, len(self.rules) - 1)
            self._refresh_list()

    def _move_rule(self, delta: int) -> None:
        idx = self.selected_idx
        new_idx = idx + delta
        if 0 <= idx < len(self.rules) and 0 <= new_idx < len(self.rules):
            self.rules[idx], self.rules[new_idx] = self.rules[new_idx], self.rules[idx]
            self.selected_idx = new_idx
            self._refresh_list()

    def _save_and_close(self) -> None:
        if not self._commit_editor():
            return
        for idx, rule in enumerate(self.rules):
            if rule.enabled and rule.use_regex:
                err = HighlightEngine.validate_regex(rule.pattern)
                if err is not None:
                    self.selected_idx = idx
                    self._refresh_list()
                    messagebox.showerror("Invalid Regex", err, parent=self)
                    return
        self.on_apply(self.rules)
        self.destroy()


class OptionsDialog(tk.Toplevel):
    """Dialog for font, viewing, tab, follow-tail, and window options."""

    def __init__(
        self,
        parent: tk.Tk,
        prefs: AppPreferences,
        palette: ThemePalette,
        on_apply: Callable[[AppPreferences], None],
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Options — PulseTail")
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        self.prefs = copy.deepcopy(prefs)
        self.on_apply = on_apply

        self._build_ui()
        _finalize_dialog(self, parent, palette, 520, 545, grab=True)

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        # Font group
        font_grp = ttk.LabelFrame(container, text="Font & Typography", padding=10)
        font_grp.pack(fill=tk.X, pady=(0, 8))

        families = sorted(set(tkfont.families()))
        self.font_family_var = tk.StringVar(value=self.prefs.font_family)
        self.font_size_var = tk.IntVar(value=self.prefs.font_size)
        self.line_spacing_var = tk.IntVar(value=self.prefs.line_spacing)

        ttk.Label(font_grp, text="Family:").grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Combobox(font_grp, textvariable=self.font_family_var, values=families, width=24).grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(font_grp, text="Size:").grid(row=0, column=2, sticky="w", padx=(12, 6))
        ttk.Spinbox(font_grp, from_=6, to=36, textvariable=self.font_size_var, width=6).grid(
            row=0, column=3, sticky="w"
        )
        ttk.Label(font_grp, text="Line spacing:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Spinbox(font_grp, from_=0, to=20, textvariable=self.line_spacing_var, width=6).grid(
            row=1, column=1, sticky="w", pady=(6, 0)
        )

        # Viewing group
        view_grp = ttk.LabelFrame(container, text="File Viewing", padding=10)
        view_grp.pack(fill=tk.X, pady=(0, 8))

        self.update_interval_var = tk.IntVar(value=self.prefs.update_interval_ms)
        self.tab_width_var = tk.IntVar(value=self.prefs.tab_width)
        self.max_lines_var = tk.IntVar(value=self.prefs.max_lines)
        self.wrap_lines_var = tk.BooleanVar(value=self.prefs.wrap_column > 0)
        self.show_markers_var = tk.BooleanVar(value=self.prefs.show_line_markers)

        ttk.Label(view_grp, text="Update interval (ms):").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(view_grp, from_=50, to=5000, increment=50, textvariable=self.update_interval_var, width=8).grid(
            row=0, column=1, sticky="w", padx=(6, 16)
        )
        ttk.Label(view_grp, text="Tab width:").grid(row=0, column=2, sticky="w")
        ttk.Spinbox(view_grp, from_=1, to=16, textvariable=self.tab_width_var, width=6).grid(
            row=0, column=3, sticky="w", padx=(6, 0)
        )
        ttk.Label(view_grp, text="Max lines (0 = unlimited):").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Spinbox(
            view_grp, from_=0, to=1000000, increment=5000, textvariable=self.max_lines_var, width=10
        ).grid(row=1, column=1, sticky="w", padx=(6, 16), pady=(6, 0))
        ttk.Checkbutton(view_grp, text="Wrap long lines", variable=self.wrap_lines_var).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )
        ttk.Checkbutton(view_grp, text="Show line numbers", variable=self.show_markers_var).grid(
            row=2, column=2, columnspan=2, sticky="w", pady=(6, 0)
        )

        # Follow tail & tabs
        tail_grp = ttk.LabelFrame(container, text="Follow Tail & Tabs", padding=10)
        tail_grp.pack(fill=tk.X, pady=(0, 8))

        self.auto_activate_var = tk.BooleanVar(value=self.prefs.follow_tail_auto_activate)
        self.deactivate_var = tk.StringVar(value=self.prefs.follow_tail_deactivate.value)
        self.tab_pos_var = tk.StringVar(value=self.prefs.tab_position)
        self.tab_thresh_var = tk.StringVar(value=self.prefs.tab_show_threshold.value)

        ttk.Checkbutton(
            tail_grp,
            text="Auto-activate Follow Tail on open",
            variable=self.auto_activate_var,
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(tail_grp, text="Deactivate Follow Tail:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(
            tail_grp,
            textvariable=self.deactivate_var,
            state="readonly",
            values=[m.value for m in FollowDeactivateMode],
            width=22,
        ).grid(row=1, column=1, sticky="w", pady=(6, 0), padx=(6, 0))

        ttk.Label(tail_grp, text="Tab bar position:").grid(row=2, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(
            tail_grp,
            textvariable=self.tab_pos_var,
            state="readonly",
            values=["top", "bottom"],
            width=12,
        ).grid(row=2, column=1, sticky="w", pady=(6, 0), padx=(6, 0))

        ttk.Label(tail_grp, text="Show tabs:").grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(
            tail_grp,
            textvariable=self.tab_thresh_var,
            state="readonly",
            values=[t.value for t in TabShowThreshold],
            width=16,
        ).grid(row=3, column=1, sticky="w", pady=(6, 0), padx=(6, 0))

        # Window & theme
        win_grp = ttk.LabelFrame(container, text="Window & Appearance", padding=10)
        win_grp.pack(fill=tk.X, pady=(0, 8))

        self.always_on_top_var = tk.BooleanVar(value=self.prefs.always_on_top)
        self.save_pos_var = tk.BooleanVar(value=self.prefs.save_window_position)
        self.check_updates_var = tk.BooleanVar(value=self.prefs.check_updates_on_startup)
        self.theme_var = tk.StringVar(value=get_palette(self.prefs.theme).label)

        ttk.Checkbutton(win_grp, text="Always on top", variable=self.always_on_top_var).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Checkbutton(win_grp, text="Save window position", variable=self.save_pos_var).grid(
            row=0, column=1, sticky="w", padx=(12, 0)
        )
        ttk.Label(win_grp, text="Theme:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(
            win_grp,
            textvariable=self.theme_var,
            state="readonly",
            values=[theme.label for theme in get_available_themes()],
            width=18,
        ).grid(row=1, column=1, sticky="w", pady=(6, 0), padx=(12, 0))
        ttk.Checkbutton(
            win_grp, text="Check for updates on startup", variable=self.check_updates_var
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

        # Buttons
        btns = ttk.Frame(container)
        btns.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(btns, text="Restore Defaults", command=self._restore_defaults).pack(side=tk.LEFT)
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Apply", style="Accent.TButton", command=self._apply).pack(side=tk.RIGHT)

    def _restore_defaults(self) -> None:
        defaults = AppPreferences()
        self.font_family_var.set(defaults.font_family)
        self.font_size_var.set(defaults.font_size)
        self.line_spacing_var.set(defaults.line_spacing)
        self.update_interval_var.set(defaults.update_interval_ms)
        self.tab_width_var.set(defaults.tab_width)
        self.max_lines_var.set(defaults.max_lines)
        self.wrap_lines_var.set(defaults.wrap_column > 0)
        self.show_markers_var.set(defaults.show_line_markers)
        self.auto_activate_var.set(defaults.follow_tail_auto_activate)
        self.deactivate_var.set(defaults.follow_tail_deactivate.value)
        self.tab_pos_var.set(defaults.tab_position)
        self.tab_thresh_var.set(defaults.tab_show_threshold.value)
        self.always_on_top_var.set(defaults.always_on_top)
        self.save_pos_var.set(defaults.save_window_position)
        self.check_updates_var.set(defaults.check_updates_on_startup)
        self.theme_var.set(get_palette(defaults.theme).label)

    def _apply(self) -> None:
        self.prefs.font_family = self.font_family_var.get()
        self.prefs.font_size = int(self.font_size_var.get())
        self.prefs.line_spacing = int(self.line_spacing_var.get())
        self.prefs.update_interval_ms = max(50, int(self.update_interval_var.get()))
        self.prefs.tab_width = max(1, int(self.tab_width_var.get()))
        self.prefs.max_lines = max(0, int(self.max_lines_var.get()))
        self.prefs.wrap_column = 80 if self.wrap_lines_var.get() else 0
        self.prefs.show_line_markers = self.show_markers_var.get()
        self.prefs.follow_tail_auto_activate = self.auto_activate_var.get()
        self.prefs.follow_tail_deactivate = FollowDeactivateMode(self.deactivate_var.get())
        self.prefs.tab_position = self.tab_pos_var.get()
        self.prefs.tab_show_threshold = TabShowThreshold(self.tab_thresh_var.get())
        self.prefs.always_on_top = self.always_on_top_var.get()
        self.prefs.save_window_position = self.save_pos_var.get()
        self.prefs.check_updates_on_startup = self.check_updates_var.get()
        self.prefs.theme = get_palette(self.theme_var.get()).name
        self.on_apply(self.prefs)
        self.destroy()


class CliUsageDialog(tk.Toplevel):
    """Displays PulseTail command-line usage."""

    def __init__(self, parent: tk.Tk, palette: ThemePalette) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Command Line Usage — PulseTail")
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        usage = (
            "Usage: python main.py [options] [file1 file2 ...]\n\n"
            "Options:\n"
            "  --config PATH               Load preferences from a JSON file\n"
            "  --tile-window-count N       Tile screen into N vertical slices\n"
            "  --tile-window-index I       0-based index for this window\n"
            "  --window-position X,Y,W,H   Set explicit window geometry\n"
            "  --window-state STATE        normal | maximized | minimized\n"
        )
        txt = tk.Text(
            frame,
            bg=palette.bg_editor,
            fg=palette.fg_primary,
            selectbackground=palette.selection_bg,
            selectforeground=palette.selection_fg,
            highlightthickness=1,
            highlightbackground=palette.border,
            relief="flat",
            border=0,
            wrap=tk.WORD,
            font=("Consolas", 10),
        )
        txt.insert("1.0", usage)
        txt.configure(state=tk.DISABLED)
        txt.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        ttk.Button(frame, text="Close", command=self.destroy).pack(side=tk.RIGHT)
        _finalize_dialog(self, parent, palette, 540, 320)


class AboutDialog(tk.Toplevel):
    """Displays original About information for PulseTail."""

    def __init__(
        self,
        parent: tk.Tk,
        palette: ThemePalette,
        on_check_updates: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("About PulseTail")
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        frame = ttk.Frame(self, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frame, text="PulseTail", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(frame, text=f"Version {__version__}", foreground=palette.accent).pack(
            anchor="w", pady=(2, 10)
        )
        ttk.Label(
            frame,
            text="An independent, real-time multi-tab log file viewer\nbuilt from scratch in Python & Tkinter.",
        ).pack(anchor="w")

        btns = ttk.Frame(frame)
        btns.pack(fill=tk.X, pady=(18, 0))
        ttk.Button(btns, text="Close", command=self.destroy).pack(side=tk.RIGHT)
        if on_check_updates is not None:
            def _check() -> None:
                self.destroy()
                on_check_updates()

            ttk.Button(btns, text="Check for Updates...", command=_check).pack(
                side=tk.RIGHT, padx=(0, 6)
            )

        _finalize_dialog(self, parent, palette, 400, 210)


class UpdateDialog(tk.Toplevel):
    """Displays details about an available PulseTail update."""

    def __init__(self, parent: tk.Tk, info: UpdateInfo, palette: ThemePalette) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Update Available — PulseTail")
        height = 320 if info.release_notes else 190
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        frame = ttk.Frame(self, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text=f"PulseTail v{info.latest_version} is available!",
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            frame,
            text=f"Installed version: v{info.current_version}",
            foreground=palette.accent,
        ).pack(anchor="w", pady=(2, 10))

        if info.release_notes:
            ttk.Label(frame, text="Release notes:").pack(anchor="w", pady=(0, 4))
            notes = tk.Text(
                frame,
                height=7,
                wrap=tk.WORD,
                bg=palette.bg_surface,
                fg=palette.fg_primary,
                selectbackground=palette.selection_bg,
                selectforeground=palette.selection_fg,
                highlightthickness=1,
                highlightbackground=palette.border,
                relief="flat",
                bd=0,
                font=("Segoe UI", 9),
            )
            notes.insert("1.0", info.release_notes)
            notes.configure(state=tk.DISABLED)
            notes.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        btns = ttk.Frame(frame)
        btns.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Button(btns, text="Close", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(
            btns,
            text="Open Release Page",
            command=lambda: webbrowser.open(info.release_url),
        ).pack(side=tk.RIGHT, padx=(0, 6))
        if info.download_url:
            ttk.Button(
                btns,
                text="Download PulseTail.exe",
                style="Accent.TButton",
                command=lambda: webbrowser.open(info.download_url),
            ).pack(side=tk.RIGHT, padx=(0, 6))

        _finalize_dialog(self, parent, palette, 460, height)


class UpdateStatusDialog(tk.Toplevel):
    """Centered dialog for up-to-date or error update check results."""

    def __init__(
        self,
        parent: tk.Tk,
        palette: ThemePalette,
        title: str,
        message: str,
        is_error: bool = False,
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        frame = ttk.Frame(self, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)

        fg = palette.status_error if is_error else palette.fg_primary
        ttk.Label(
            frame,
            text=message,
            foreground=fg,
            wraplength=360,
            justify=tk.LEFT,
        ).pack(anchor="w", pady=(4, 16))

        ttk.Button(frame, text="OK", style="Accent.TButton", command=self.destroy).pack(
            side=tk.RIGHT
        )

        _finalize_dialog(self, parent, palette, 400, 150, grab=True)
