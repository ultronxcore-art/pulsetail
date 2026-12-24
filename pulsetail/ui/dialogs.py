"""Modal dialogs for Highlighting, Options, CLI Usage, and About."""

from __future__ import annotations

import copy
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import colorchooser, font as tkfont, messagebox, simpledialog, ttk
from typing import Callable, Dict, List, Optional, Tuple

from .. import __version__
from ..highlighter import HighlightEngine
from ..models import (
    AppPreferences,
    FollowDeactivateMode,
    HighlightRule,
    TabShowThreshold,
)
from ..updater import (
    UpdateInfo,
    UpdateInstallError,
    download_update,
    is_frozen_app,
    launch_windows_updater,
)
from .rounded import RoundedButton
from .theme import (
    ThemePalette,
    apply_window_chrome,
    get_available_themes,
    get_palette,
    refresh_combobox_popdowns,
    resolve_highlight_colors,
)


def _rounded_dlg_btn(
    parent: tk.Widget,
    text: str,
    palette: ThemePalette,
    command: Callable[[], None],
    *,
    accent: bool = False,
    parent_bg: Optional[str] = None,
    pad_x: int = 12,
    height: int = 27,
) -> RoundedButton:
    """Create a RoundedButton styled to match dialogs and the main window."""
    pbg = parent_bg if parent_bg is not None else palette.bg_root
    if accent:
        return RoundedButton(
            parent,
            text=text,
            command=command,
            parent_bg=pbg,
            fill=palette.accent,
            fill_hover=palette.accent_hover,
            border=palette.accent,
            border_hover=palette.accent_hover,
            fg=palette.accent_fg,
            font_spec=("Segoe UI", 9, "bold"),
            radius=7,
            pad_x=pad_x,
            height=height,
            style_tag="Accent.TButton",
        )
    fill = palette.bg_elevated if palette.is_dark else "#FFFFFF"
    hover = palette.selection_bg if palette.is_dark else "#EEF2F6"
    return RoundedButton(
        parent,
        text=text,
        command=command,
        parent_bg=pbg,
        fill=fill,
        fill_hover=hover,
        border=palette.border,
        border_hover=palette.accent,
        fg=palette.fg_primary,
        font_spec=("Segoe UI", 9),
        radius=7,
        pad_x=pad_x,
        height=height,
        style_tag="Tool.TButton",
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
    refresh_combobox_popdowns(win, palette)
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
        presets: Optional[Dict[str, List[HighlightRule]]] = None,
        active_preset: str = "Default",
        on_apply_presets: Optional[Callable[[Dict[str, List[HighlightRule]], str], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Highlighting Rules — PulseTail")
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        self.palette = palette
        self.on_apply = on_apply
        self.on_apply_presets = on_apply_presets
        self.rules: List[HighlightRule] = copy.deepcopy(rules)
        if presets:
            self.presets: Dict[str, List[HighlightRule]] = copy.deepcopy(presets)
            self.active_preset = active_preset if active_preset in self.presets else next(iter(self.presets))
            self.presets[self.active_preset] = copy.deepcopy(self.rules)
        else:
            self.active_preset = active_preset or "Default"
            self.presets = {self.active_preset: copy.deepcopy(self.rules)}
        self.selected_idx: int = 0 if self.rules else -1

        self._build_ui()
        self._refresh_list()
        _finalize_dialog(self, parent, palette, 680, 485, grab=True)

    def _build_ui(self) -> None:
        main = ttk.Frame(self, padding=12)
        main.pack(fill=tk.BOTH, expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        # Top: preset selector & actions
        preset_bar = ttk.Frame(main)
        preset_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(preset_bar, text="Preset:").pack(side=tk.LEFT, padx=(0, 6))
        self.preset_var = tk.StringVar(value=self.active_preset)
        self.preset_combo = ttk.Combobox(
            preset_bar,
            textvariable=self.preset_var,
            values=list(self.presets.keys()),
            state="readonly",
            width=24,
        )
        self.preset_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.preset_combo.bind("<<ComboboxSelected>>", self._on_preset_selected)
        _rounded_dlg_btn(preset_bar, "New...", self.palette, self._new_preset, pad_x=10).pack(side=tk.LEFT, padx=(0, 4))
        _rounded_dlg_btn(preset_bar, "Save As...", self.palette, self._save_preset_as, pad_x=10).pack(side=tk.LEFT, padx=(0, 4))
        _rounded_dlg_btn(preset_bar, "Rename", self.palette, self._rename_preset, pad_x=10).pack(side=tk.LEFT, padx=(0, 4))
        _rounded_dlg_btn(preset_bar, "Delete", self.palette, self._delete_preset, pad_x=10).pack(side=tk.LEFT)

        # Left: rule list
        left = ttk.Frame(main)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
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
        _rounded_dlg_btn(btn_row, "Add", self.palette, self._add_rule, pad_x=12).pack(side=tk.LEFT, padx=(0, 5))
        _rounded_dlg_btn(btn_row, "Remove", self.palette, self._remove_rule, pad_x=12).pack(side=tk.LEFT, padx=(0, 5))
        _rounded_dlg_btn(btn_row, "Up", self.palette, lambda: self._move_rule(-1), pad_x=12).pack(side=tk.LEFT, padx=(0, 5))
        _rounded_dlg_btn(btn_row, "Down", self.palette, lambda: self._move_rule(1), pad_x=12).pack(side=tk.LEFT)

        # Right: rule editor
        right = ttk.LabelFrame(main, text="Rule Properties", padding=12)
        right.grid(row=1, column=1, sticky="ns")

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

        _rounded_dlg_btn(right, "Update Rule", self.palette, self._commit_editor, pad_x=16).grid(
            row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )

        # Live rule preview (rows 9-10 so existing grid indices 6-8 stay intact)
        ttk.Label(right, text="Live Preview:").grid(row=9, column=0, columnspan=2, sticky="w", pady=(12, 2))
        self.preview_label = tk.Label(
            right,
            text="2026-12-24 10:45:00  Sample log line",
            anchor="w",
            padx=8,
            pady=6,
            font=("Consolas", 9),
            bg=self.palette.bg_editor,
            fg=self.palette.fg_primary,
            highlightthickness=1,
            highlightbackground=self.palette.border,
        )
        self.preview_label.grid(row=10, column=0, columnspan=2, sticky="ew")

        for var in (self.pattern_var, self.fg_var, self.bg_var):
            var.trace_add("write", lambda *_a: self._update_live_preview())
        for var in (self.ignore_case_var, self.invert_var, self.regex_var, self.enabled_var):
            var.trace_add("write", lambda *_a: self._update_live_preview())

        # Bottom action bar
        bottom = ttk.Frame(main)
        bottom.grid(row=2, column=0, columnspan=2, sticky="e", pady=(12, 0))
        _rounded_dlg_btn(bottom, "Cancel", self.palette, self.destroy, pad_x=16).pack(side=tk.RIGHT, padx=(6, 0))
        _rounded_dlg_btn(bottom, "Apply", self.palette, self._save_and_close, accent=True, pad_x=18).pack(side=tk.RIGHT)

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
        else:
            self.pattern_var.set("")

    def _refresh_preset_combo(self) -> None:
        self.preset_combo.configure(values=list(self.presets.keys()))
        self.preset_var.set(self.active_preset)

    def _on_preset_selected(self, _event: tk.Event) -> None:
        target = self.preset_var.get()
        if not target or target == self.active_preset or target not in self.presets:
            return
        if not self._commit_editor():
            self.preset_var.set(self.active_preset)
            return
        self.presets[self.active_preset] = copy.deepcopy(self.rules)
        self.active_preset = target
        self.rules = copy.deepcopy(self.presets[target])
        self.selected_idx = 0 if self.rules else -1
        self._refresh_list()

    def _create_preset(self, title: str, initial_rules: List[HighlightRule]) -> bool:
        if not self._commit_editor():
            return False
        name = simpledialog.askstring(title, "New preset name:", parent=self)
        if name is None:
            return False
        clean = name.strip()
        if not clean:
            messagebox.showwarning("Invalid Name", "Preset name cannot be empty.", parent=self)
            return False
        if clean in self.presets:
            messagebox.showwarning("Duplicate Name", f"Preset '{clean}' already exists.", parent=self)
            return False
        self.presets[self.active_preset] = copy.deepcopy(self.rules)
        self.presets[clean] = copy.deepcopy(initial_rules)
        self.active_preset = clean
        self.rules = copy.deepcopy(initial_rules)
        self.selected_idx = 0 if self.rules else -1
        self._refresh_preset_combo()
        self._refresh_list()
        return True

    def _new_preset(self) -> None:
        self._create_preset("New Preset", [])

    def _save_preset_as(self) -> None:
        self._create_preset("Save Preset As", self.rules)

    def _rename_preset(self) -> None:
        name = simpledialog.askstring(
            "Rename Preset",
            "New name:",
            initialvalue=self.active_preset,
            parent=self,
        )
        if name is None:
            return
        clean = name.strip()
        if not clean:
            messagebox.showwarning("Invalid Name", "Preset name cannot be empty.", parent=self)
            return
        if clean == self.active_preset:
            return
        if clean in self.presets:
            messagebox.showwarning("Duplicate Name", f"Preset '{clean}' already exists.", parent=self)
            return
        renamed: Dict[str, List[HighlightRule]] = {}
        for k, v in self.presets.items():
            if k == self.active_preset:
                renamed[clean] = copy.deepcopy(self.rules)
            else:
                renamed[k] = v
        self.presets = renamed
        self.active_preset = clean
        self._refresh_preset_combo()

    def _delete_preset(self) -> None:
        if len(self.presets) <= 1:
            messagebox.showinfo("Delete Preset", "At least one preset must remain.", parent=self)
            return
        del self.presets[self.active_preset]
        self.active_preset = next(iter(self.presets))
        self.rules = copy.deepcopy(self.presets[self.active_preset])
        self.selected_idx = 0 if self.rules else -1
        self._refresh_preset_combo()
        self._refresh_list()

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
        self._update_live_preview()

    def _update_live_preview(self) -> None:
        if not hasattr(self, "preview_label"):
            return
        pattern = self.pattern_var.get()
        fg, bg = resolve_highlight_colors(self.fg_var.get(), self.bg_var.get(), self.palette)
        sample = f"2026-12-24 10:45:00  [{pattern or 'INFO'}] Sample log line"
        if self.enabled_var.get():
            if self.regex_var.get() and HighlightEngine.validate_regex(pattern) is not None:
                self.preview_label.configure(
                    text="Invalid regex pattern",
                    bg=self.palette.status_error_bg,
                    fg=self.palette.status_error_fg,
                )
                return
            self.preview_label.configure(text=sample, bg=bg, fg=fg)
        else:
            self.preview_label.configure(
                text=f"(disabled) {sample}",
                bg=self.palette.bg_editor,
                fg=self.palette.fg_muted,
            )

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
        self.presets[self.active_preset] = copy.deepcopy(self.rules)
        self.on_apply(self.rules)
        if self.on_apply_presets is not None:
            self.on_apply_presets(self.presets, self.active_preset)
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
        self.palette = palette
        self.on_apply = on_apply

        self._build_ui()
        _finalize_dialog(self, parent, palette, 540, 360, grab=True)

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        notebook = ttk.Notebook(container)
        notebook.pack(fill=tk.BOTH, expand=True)

        tab_view = ttk.Frame(notebook, padding=12)
        tab_tail = ttk.Frame(notebook, padding=12)
        tab_win = ttk.Frame(notebook, padding=12)
        notebook.add(tab_view, text="Font & View")
        notebook.add(tab_tail, text="Follow & Tabs")
        notebook.add(tab_win, text="Window & Theme")

        # --- Tab 1: Font & View ---
        font_grp = ttk.LabelFrame(tab_view, text="Font & Typography", padding=10)
        font_grp.pack(fill=tk.X, pady=(0, 10))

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
        ttk.Label(font_grp, text="Line spacing:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Spinbox(font_grp, from_=0, to=20, textvariable=self.line_spacing_var, width=6).grid(
            row=1, column=1, sticky="w", pady=(8, 0)
        )

        view_grp = ttk.LabelFrame(tab_view, text="File Viewing", padding=10)
        view_grp.pack(fill=tk.X)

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
        ttk.Label(view_grp, text="Max lines (0 = unlimited):").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Spinbox(
            view_grp, from_=0, to=1000000, increment=5000, textvariable=self.max_lines_var, width=10
        ).grid(row=1, column=1, sticky="w", padx=(6, 16), pady=(8, 0))
        ttk.Checkbutton(view_grp, text="Wrap long lines", variable=self.wrap_lines_var).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        ttk.Checkbutton(view_grp, text="Show line numbers", variable=self.show_markers_var).grid(
            row=2, column=2, columnspan=2, sticky="w", pady=(8, 0)
        )

        # --- Tab 2: Follow & Tabs ---
        tail_grp = ttk.LabelFrame(tab_tail, text="Follow Tail & Tabs", padding=10)
        tail_grp.pack(fill=tk.X)

        self.auto_activate_var = tk.BooleanVar(value=self.prefs.follow_tail_auto_activate)
        self.deactivate_var = tk.StringVar(value=self.prefs.follow_tail_deactivate.value)
        self.tab_pos_var = tk.StringVar(value=self.prefs.tab_position)
        self.tab_thresh_var = tk.StringVar(value=self.prefs.tab_show_threshold.value)

        ttk.Checkbutton(
            tail_grp,
            text="Auto-activate Follow Tail on open",
            variable=self.auto_activate_var,
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(tail_grp, text="Deactivate Follow Tail:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(
            tail_grp,
            textvariable=self.deactivate_var,
            state="readonly",
            values=[m.value for m in FollowDeactivateMode],
            width=22,
        ).grid(row=1, column=1, sticky="w", pady=(8, 0), padx=(8, 0))

        ttk.Label(tail_grp, text="Tab bar position:").grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(
            tail_grp,
            textvariable=self.tab_pos_var,
            state="readonly",
            values=["top", "bottom"],
            width=12,
        ).grid(row=2, column=1, sticky="w", pady=(8, 0), padx=(8, 0))

        ttk.Label(tail_grp, text="Show tabs:").grid(row=3, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(
            tail_grp,
            textvariable=self.tab_thresh_var,
            state="readonly",
            values=[t.value for t in TabShowThreshold],
            width=16,
        ).grid(row=3, column=1, sticky="w", pady=(8, 0), padx=(8, 0))

        # --- Tab 3: Window & Theme ---
        win_grp = ttk.LabelFrame(tab_win, text="Window & Appearance", padding=10)
        win_grp.pack(fill=tk.X)

        self.always_on_top_var = tk.BooleanVar(value=self.prefs.always_on_top)
        self.save_pos_var = tk.BooleanVar(value=self.prefs.save_window_position)
        self.check_updates_var = tk.BooleanVar(value=self.prefs.check_updates_on_startup)
        self.theme_var = tk.StringVar(value=get_palette(self.prefs.theme).label)

        ttk.Checkbutton(win_grp, text="Always on top", variable=self.always_on_top_var).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Checkbutton(win_grp, text="Save window position", variable=self.save_pos_var).grid(
            row=0, column=1, sticky="w", padx=(16, 0)
        )
        ttk.Label(win_grp, text="Theme:").grid(row=1, column=0, sticky="w", pady=(10, 0))
        ttk.Combobox(
            win_grp,
            textvariable=self.theme_var,
            state="readonly",
            values=[theme.label for theme in get_available_themes()],
            width=20,
        ).grid(row=1, column=1, sticky="w", pady=(10, 0), padx=(16, 0))
        ttk.Checkbutton(
            win_grp, text="Check for updates on startup", variable=self.check_updates_var
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))

        # Buttons
        btns = ttk.Frame(container)
        btns.pack(fill=tk.X, pady=(10, 0))
        _rounded_dlg_btn(btns, "Restore Defaults", self.palette, self._restore_defaults, pad_x=12).pack(side=tk.LEFT)
        _rounded_dlg_btn(btns, "Cancel", self.palette, self.destroy, pad_x=16).pack(side=tk.RIGHT, padx=(6, 0))
        _rounded_dlg_btn(btns, "Apply", self.palette, self._apply, accent=True, pad_x=18).pack(side=tk.RIGHT)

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
        _rounded_dlg_btn(frame, "Close", palette, self.destroy, pad_x=16).pack(side=tk.RIGHT)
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

    def __init__(
        self,
        parent: tk.Tk,
        info: UpdateInfo,
        palette: ThemePalette,
        on_before_restart: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Update Available — PulseTail")
        self._parent = parent
        self._info = info
        self._on_before_restart = on_before_restart
        self._cancel_event: Optional[threading.Event] = None
        self._is_downloading = False
        self._download_started_at = 0.0

        can_self_update = bool(info.download_url and is_frozen_app() and on_before_restart is not None)
        notes_lines = min(5, max(2, info.release_notes.count("\n") + 1)) if info.release_notes else 0
        step1_height = (175 + notes_lines * 18) if info.release_notes else 160
        self._step1_size = (420, step1_height)
        self.transient(parent)
        self.configure(bg=palette.bg_root)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        container = ttk.Frame(self, padding=16)
        container.pack(fill=tk.BOTH, expand=True)

        # --- Step 1: Release details and actions ---
        self._step1_frame = ttk.Frame(container)
        self._step1_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            self._step1_frame,
            text=f"PulseTail v{info.latest_version} is available!",
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            self._step1_frame,
            text=f"Installed version: v{info.current_version}",
            foreground=palette.accent,
        ).pack(anchor="w", pady=(2, 10))

        if info.release_notes:
            ttk.Label(self._step1_frame, text="Release notes:").pack(anchor="w", pady=(0, 4))
            notes = tk.Text(
                self._step1_frame,
                height=notes_lines,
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
            notes.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        self._step1_status_var = tk.StringVar(value="")
        self._step1_status_label = ttk.Label(
            self._step1_frame,
            textvariable=self._step1_status_var,
            foreground=palette.fg_muted,
        )

        btns = ttk.Frame(self._step1_frame)
        btns.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Button(btns, text="Close", command=self._on_close).pack(side=tk.RIGHT)
        ttk.Button(
            btns,
            text="Open Release Page",
            command=lambda: webbrowser.open(info.release_url),
        ).pack(side=tk.RIGHT, padx=(0, 6))

        if can_self_update:
            ttk.Button(
                btns,
                text="Update Now",
                style="Accent.TButton",
                command=self._start_self_update,
            ).pack(side=tk.RIGHT, padx=(0, 6))
        elif info.download_url:
            ttk.Button(
                btns,
                text="Download PulseTail.exe",
                style="Accent.TButton",
                command=lambda: webbrowser.open(info.download_url),
            ).pack(side=tk.RIGHT, padx=(0, 6))

        self._btns_frame = btns

        # --- Step 2: Focused download progress view ---
        self._step2_frame = ttk.Frame(container)

        step2_center = ttk.Frame(self._step2_frame)
        step2_center.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.92)

        ttk.Label(
            step2_center,
            text=f"Updating PulseTail to v{info.latest_version}...",
            font=("Segoe UI", 12, "bold"),
            anchor="center",
        ).pack(fill=tk.X)

        self._status_var = tk.StringVar(value="Starting download...")
        ttk.Label(
            step2_center,
            textvariable=self._status_var,
            foreground=palette.fg_muted,
            font=("Segoe UI", 9),
            anchor="center",
        ).pack(fill=tk.X, pady=(6, 14))

        self._progress = ttk.Progressbar(
            step2_center,
            style="Horizontal.TProgressbar",
            mode="determinate",
            maximum=100,
        )
        self._progress.pack(fill=tk.X, pady=(0, 18))

        self._cancel_btn = ttk.Button(
            step2_center,
            text="Cancel",
            command=self._on_close,
        )
        self._cancel_btn.pack()

        _finalize_dialog(self, parent, palette, self._step1_size[0], self._step1_size[1])

    def _on_close(self) -> None:
        if self._is_downloading and self._cancel_event is not None:
            self._cancel_event.set()
            self._cancel_btn.configure(state=tk.DISABLED)
            self._status_var.set("Cancelling download...")
            return
        self.destroy()

    def _show_step2(self) -> None:
        self._step1_status_label.pack_forget()
        self._step1_frame.pack_forget()
        self._cancel_btn.configure(state=tk.NORMAL)
        self._status_var.set("Starting download...")
        self._progress.configure(mode="indeterminate")
        self._progress.start(12)
        self._step2_frame.pack(fill=tk.BOTH, expand=True)
        self.minsize(380, 155)
        _center_on_parent(self, self._parent, 380, 155)

    def _show_step1(self, status_message: str = "") -> None:
        self._progress.stop()
        self._step2_frame.pack_forget()
        self._step1_frame.pack(fill=tk.BOTH, expand=True)
        if status_message:
            self._step1_status_var.set(status_message)
            self._step1_status_label.pack(anchor="w", pady=(0, 8), before=self._btns_frame)
        else:
            self._step1_status_label.pack_forget()
        self.minsize(*self._step1_size)
        _center_on_parent(self, self._parent, *self._step1_size)

    def _start_self_update(self) -> None:
        if self._is_downloading or not self._info.download_url:
            return
        self._is_downloading = True
        self._cancel_event = threading.Event()
        self._download_started_at = time.monotonic()
        self._show_step2()

        cancel_event = self._cancel_event
        download_url = self._info.download_url

        def worker() -> None:
            def on_progress(downloaded: int, total: Optional[int]) -> None:
                self._parent.after(0, lambda d=downloaded, t=total: self._update_progress(d, t))

            try:
                exe_path = download_update(
                    download_url,
                    progress_callback=on_progress,
                    cancel_event=cancel_event,
                )
            except Exception as exc:
                self._parent.after(0, lambda err=str(exc): self._on_download_failed(err))
                return
            self._parent.after(0, lambda p=exe_path: self._on_download_finished(p))

        threading.Thread(target=worker, daemon=True).start()

    def _update_progress(self, downloaded: int, total: Optional[int]) -> None:
        if not self.winfo_exists() or not self._is_downloading:
            return
        mb_done = downloaded / (1024 * 1024)
        elapsed = max(0.05, time.monotonic() - self._download_started_at)
        speed_mb = mb_done / elapsed
        speed_txt = f" — {speed_mb:.1f} MB/s" if downloaded > 0 else ""

        if total and total > 0:
            pct = min(100.0, (downloaded / total) * 100.0)
            if str(self._progress.cget("mode")) != "determinate":
                self._progress.stop()
                self._progress.configure(mode="determinate", maximum=100)
            self._progress["value"] = pct
            mb_total = total / (1024 * 1024)
            self._status_var.set(f"{mb_done:.1f} / {mb_total:.1f} MB ({pct:.0f}%){speed_txt}")
        else:
            self._status_var.set(f"{mb_done:.1f} MB{speed_txt}")

    def _on_download_failed(self, error_message: str) -> None:
        if not self.winfo_exists():
            return
        self._is_downloading = False
        if "cancelled" in error_message.lower():
            self._show_step1("Download cancelled.")
        else:
            self._show_step1(error_message)
            messagebox.showerror("Update Failed", error_message, parent=self)

    def _on_download_finished(self, exe_path) -> None:
        if not self.winfo_exists():
            return
        self._is_downloading = False
        self._progress.stop()
        self._progress.configure(mode="determinate", value=100)
        self._status_var.set("Installing update and restarting...")
        try:
            launch_windows_updater(exe_path)
        except UpdateInstallError as exc:
            self._on_download_failed(str(exc))
            return
        self.destroy()
        if self._on_before_restart is not None:
            self._on_before_restart()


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

        _rounded_dlg_btn(frame, "OK", palette, self.destroy, accent=True, pad_x=20).pack(
            side=tk.RIGHT
        )

        _finalize_dialog(self, parent, palette, 400, 150, grab=True)


GROUP_COLOR_PRESETS: Tuple[str, ...] = (
    "#3B82F6",  # Blue
    "#10B981",  # Emerald
    "#F59E0B",  # Amber
    "#EF4444",  # Red
    "#8B5CF6",  # Violet
    "#06B6D4",  # Cyan
    "#F97316",  # Orange
    "#EC4899",  # Pink
)


class TabGroupDialog(tk.Toplevel):
    """Modal dialog for creating or assigning a named, color-coded tab group."""

    def __init__(
        self,
        parent: tk.Tk,
        palette: ThemePalette,
        existing_groups: Dict[str, str],
        initial_name: str = "",
        initial_color: str = "",
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Tab Group")
        self.transient(parent)
        self.configure(bg=palette.bg_root)
        self.resizable(False, False)

        self._existing_groups = dict(existing_groups)
        self.result: Optional[Tuple[str, str]] = None

        default_color = initial_color or GROUP_COLOR_PRESETS[len(existing_groups) % len(GROUP_COLOR_PRESETS)]
        self._name_var = tk.StringVar(value=initial_name)
        self._color_var = tk.StringVar(value=default_color)

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Group name (e.g. Monitor, ERP, Qtrack):").pack(anchor="w")
        combo = ttk.Combobox(
            frame,
            textvariable=self._name_var,
            values=sorted(self._existing_groups.keys(), key=str.casefold),
            width=32,
        )
        combo.pack(fill=tk.X, pady=(4, 10))
        combo.bind("<<ComboboxSelected>>", self._on_group_picked)

        ttk.Label(frame, text="Group color:").pack(anchor="w")
        swatch_row = ttk.Frame(frame)
        swatch_row.pack(fill=tk.X, pady=(4, 12))

        self._swatch_frames: List[Tuple[str, tk.Frame]] = []
        for hex_color in GROUP_COLOR_PRESETS:
            box = tk.Frame(
                swatch_row,
                bg=hex_color,
                width=22,
                height=22,
                cursor="hand2",
                highlightthickness=2,
                highlightbackground=palette.fg_primary if hex_color.lower() == default_color.lower() else palette.border,
            )
            box.pack_propagate(False)
            box.pack(side=tk.LEFT, padx=(0, 6))
            box.bind("<Button-1>", lambda _e, c=hex_color: self._select_color(c))
            self._swatch_frames.append((hex_color, box))

        self._custom_preview = tk.Frame(
            swatch_row,
            bg=default_color,
            width=22,
            height=22,
            highlightthickness=1,
            highlightbackground=palette.border,
        )
        self._custom_preview.pack_propagate(False)
        self._custom_preview.pack(side=tk.LEFT, padx=(6, 4))

        _rounded_dlg_btn(swatch_row, "Custom...", palette, self._pick_custom_color, pad_x=10, height=24).pack(side=tk.LEFT)

        btns = ttk.Frame(frame)
        btns.pack(fill=tk.X)
        _rounded_dlg_btn(btns, "Cancel", palette, self.destroy, pad_x=14).pack(side=tk.RIGHT)
        _rounded_dlg_btn(btns, "Save", palette, self._on_save, accent=True, pad_x=18).pack(
            side=tk.RIGHT, padx=(0, 6)
        )

        self.bind("<Return>", lambda _e: self._on_save())
        self.bind("<Escape>", lambda _e: self.destroy())

        _finalize_dialog(self, parent, palette, 360, 185, grab=True)
        combo.focus_set()
        combo.icursor(tk.END)

    def _on_group_picked(self, _event: tk.Event) -> None:
        name = self._name_var.get().strip()
        if name in self._existing_groups:
            self._select_color(self._existing_groups[name])

    def _select_color(self, hex_color: str) -> None:
        self._color_var.set(hex_color)
        self._custom_preview.configure(bg=hex_color)
        for preset, box in self._swatch_frames:
            is_sel = preset.lower() == hex_color.lower()
            box.configure(highlightthickness=2 if is_sel else 1)

    def _pick_custom_color(self) -> None:
        chosen = colorchooser.askcolor(color=self._color_var.get(), parent=self, title="Group Color")
        if chosen and chosen[1]:
            self._select_color(chosen[1])

    def _on_save(self) -> None:
        name = self._name_var.get().strip()
        if not name:
            messagebox.showwarning("Tab Group", "Please enter a group name.", parent=self)
            return
        self.result = (name, self._color_var.get() or GROUP_COLOR_PRESETS[0])
        self.destroy()


class QuickTabSwitcherDialog(tk.Toplevel):
    """Quick tab switcher popup (Ctrl+P) with live filtering by name, path, or group."""

    def __init__(
        self,
        parent: tk.Tk,
        palette: ThemePalette,
        items: List[Tuple[int, str, str, str]],
        active_tab_index: int,
        on_select: Callable[[int], None],
    ) -> None:
        """`items` is a list of `(tab_index, filename, full_path, group_name)`."""
        super().__init__(parent)
        self.withdraw()
        self.title("Quick Switch Tab")
        self.transient(parent)
        self.configure(bg=palette.bg_root)

        self._all_items = items
        self._filtered_indices: List[int] = []
        self._on_select = on_select

        frame = ttk.Frame(self, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)

        self._query_var = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=self._query_var)
        entry.pack(fill=tk.X, pady=(0, 8))

        list_frame = tk.Frame(
            frame,
            bg=palette.bg_surface,
            highlightthickness=1,
            highlightbackground=palette.border,
        )
        list_frame.pack(fill=tk.BOTH, expand=True)

        self._listbox = tk.Listbox(
            list_frame,
            bg=palette.bg_surface,
            fg=palette.fg_primary,
            selectbackground=palette.selection_bg,
            selectforeground=palette.selection_fg,
            highlightthickness=0,
            bd=0,
            activestyle="none",
            font=("Segoe UI", 9),
            height=12,
        )
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self._listbox.yview)
        self._listbox.configure(yscrollcommand=scrollbar.set)
        self._listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._query_var.trace_add("write", lambda *_args: self._refresh_list())
        self._refresh_list(initial_active=active_tab_index)

        entry.bind("<Down>", lambda _e: self._move_selection(1))
        entry.bind("<Up>", lambda _e: self._move_selection(-1))
        entry.bind("<Return>", lambda _e: self._confirm())
        self._listbox.bind("<Double-Button-1>", lambda _e: self._confirm())
        self._listbox.bind("<Return>", lambda _e: self._confirm())
        self.bind("<Escape>", lambda _e: self.destroy())

        _finalize_dialog(self, parent, palette, 540, 320, grab=True)
        entry.focus_set()

    def _refresh_list(self, initial_active: Optional[int] = None) -> None:
        query = self._query_var.get().strip().lower()
        self._listbox.delete(0, tk.END)
        self._filtered_indices.clear()

        select_pos = 0
        for tab_idx, name, path, group in self._all_items:
            haystack = f"{group} {name} {path}".lower()
            if query and query not in haystack:
                continue
            prefix = f"[{group}] " if group else ""
            self._listbox.insert(tk.END, f"{prefix}{name}  —  {path}")
            self._filtered_indices.append(tab_idx)
            if initial_active is not None and tab_idx == initial_active:
                select_pos = len(self._filtered_indices) - 1

        if self._filtered_indices:
            self._listbox.selection_set(select_pos)
            self._listbox.activate(select_pos)
            self._listbox.see(select_pos)

    def _move_selection(self, delta: int) -> str:
        if not self._filtered_indices:
            return "break"
        sel = self._listbox.curselection()
        cur = sel[0] if sel else 0
        nxt = max(0, min(len(self._filtered_indices) - 1, cur + delta))
        self._listbox.selection_clear(0, tk.END)
        self._listbox.selection_set(nxt)
        self._listbox.activate(nxt)
        self._listbox.see(nxt)
        return "break"

    def _confirm(self) -> None:
        sel = self._listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if 0 <= idx < len(self._filtered_indices):
            tab_idx = self._filtered_indices[idx]
            self.destroy()
            self._on_select(tab_idx)


class SplitViewDialog(tk.Toplevel):
    """Dialog to choose two tabs and layout orientation for Split View."""

    def __init__(
        self,
        parent: tk.Tk,
        tab_labels: List[str],
        primary_index: int,
        secondary_index: int,
        palette: ThemePalette,
        on_apply: Callable[[int, int, str], None],
    ) -> None:
        super().__init__(parent)
        self.withdraw()
        self.title("Split View — PulseTail")
        self.transient(parent)
        self.resizable(False, False)
        self.configure(bg=palette.bg_root)

        self.tab_labels = tab_labels
        self.on_apply = on_apply

        container = ttk.Frame(self, padding=14)
        container.pack(fill=tk.BOTH, expand=True)
        container.columnconfigure(1, weight=1)

        ttk.Label(container, text="Pane 1 (Left / Top):").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.pane1_combo = ttk.Combobox(container, values=tab_labels, state="readonly", width=34)
        self.pane1_combo.grid(row=0, column=1, sticky="ew", pady=4)
        self.pane1_combo.current(max(0, min(primary_index, len(tab_labels) - 1)))

        ttk.Label(container, text="Pane 2 (Right / Bottom):").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.pane2_combo = ttk.Combobox(container, values=tab_labels, state="readonly", width=34)
        self.pane2_combo.grid(row=1, column=1, sticky="ew", pady=4)
        self.pane2_combo.current(max(0, min(secondary_index, len(tab_labels) - 1)))

        ttk.Label(container, text="Layout:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=(8, 4))
        layout_row = ttk.Frame(container)
        layout_row.grid(row=2, column=1, sticky="w", pady=(8, 4))
        self.mode_var = tk.StringVar(value="horizontal")
        ttk.Radiobutton(layout_row, text="Side by Side", variable=self.mode_var, value="horizontal").pack(
            side=tk.LEFT, padx=(0, 12)
        )
        ttk.Radiobutton(layout_row, text="Top & Bottom", variable=self.mode_var, value="vertical").pack(
            side=tk.LEFT
        )

        btn_row = ttk.Frame(container)
        btn_row.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 0))
        _rounded_dlg_btn(btn_row, "Cancel", palette, self.destroy, pad_x=14).pack(side=tk.RIGHT, padx=(6, 0))
        _rounded_dlg_btn(btn_row, "Split", palette, self._apply, accent=True, pad_x=18).pack(side=tk.RIGHT)

        self.bind("<Return>", lambda _e: self._apply())
        self.bind("<Escape>", lambda _e: self.destroy())
        _finalize_dialog(self, parent, palette, 430, 185, grab=True)

    def _apply(self) -> None:
        idx1 = self.pane1_combo.current()
        idx2 = self.pane2_combo.current()
        if idx1 == idx2:
            messagebox.showwarning(
                "Same Tab Selected",
                "Please choose two different tabs for Split View.",
                parent=self,
            )
            return
        mode = self.mode_var.get()
        self.destroy()
        self.on_apply(idx1, idx2, mode)
