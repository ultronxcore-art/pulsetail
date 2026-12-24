"""Inline search and line-filtering bar widget for PulseTail tabs."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from ..search import SearchQuery
from .icons import get_icon
from .rounded import RoundedButton
from .theme import ThemePalette, attach_tooltip


class SearchBar(ttk.Frame):
    """Compact single-row inline search and filter bar."""

    _DEBOUNCE_MS = 120

    def __init__(
        self,
        parent: tk.Widget,
        on_query_change: Callable[[SearchQuery], None],
        on_next: Callable[[], None],
        on_prev: Callable[[], None],
        on_close: Callable[[], None],
        palette: ThemePalette,
    ) -> None:
        super().__init__(parent, style="Surface.TFrame", padding=(6, 3))
        self._on_query_change = on_query_change
        self._on_next = on_next
        self._on_prev = on_prev
        self._on_close = on_close
        self.palette = palette

        self._debounce_job: Optional[str] = None
        self._dirty: bool = False
        self._is_error: bool = False

        self.query_var = tk.StringVar(value="")
        self.case_var = tk.BooleanVar(value=False)
        self.regex_var = tk.BooleanVar(value=False)
        self.filter_var = tk.BooleanVar(value=False)

        self._build_ui()
        self._bind_events()
        self.apply_palette(palette)

    def _build_ui(self) -> None:
        self._find_icon_lbl = tk.Label(self, text="Find:", font=("Segoe UI", 8), compound=tk.LEFT)
        self._find_icon_lbl.pack(side=tk.LEFT, padx=(2, 4))

        self.entry = ttk.Entry(self, textvariable=self.query_var, width=28)
        self.entry.pack(side=tk.LEFT, padx=(0, 6))

        self.status_label = tk.Label(
            self,
            text="",
            anchor="center",
            padx=6,
            pady=1,
            font=("Segoe UI", 8, "bold"),
        )
        self.status_label.pack(side=tk.LEFT, padx=(0, 6))

        self.case_btn = RoundedButton(
            self,
            text="Aa",
            height=24,
            pad_x=8,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            font_spec=("Segoe UI", 8, "bold"),
            style_tag="Pill.TButton",
            command=lambda: self._toggle_var(self.case_var),
        )
        self.case_btn.pack(side=tk.LEFT, padx=(0, 3))
        attach_tooltip(self.case_btn, "Match case (Aa)", position="above")

        self.regex_btn = RoundedButton(
            self,
            text=".*",
            height=24,
            pad_x=8,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            font_spec=("Consolas", 9, "bold"),
            style_tag="Pill.TButton",
            command=lambda: self._toggle_var(self.regex_var),
        )
        self.regex_btn.pack(side=tk.LEFT, padx=(0, 3))
        attach_tooltip(self.regex_btn, "Use Regular Expression (.*)", position="above")

        self.filter_btn = RoundedButton(
            self,
            text="Filter",
            icon_name="filter",
            icon_size=12,
            height=24,
            pad_x=8,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_muted,
            font_spec=("Segoe UI", 8),
            style_tag="Pill.TButton",
            command=lambda: self._toggle_var(self.filter_var),
        )
        self.filter_btn.pack(side=tk.LEFT, padx=(0, 6))
        attach_tooltip(self.filter_btn, "Filter: show only matching lines", position="above")

        self.prev_btn = RoundedButton(
            self,
            text="Prev",
            icon_name="up",
            icon_size=12,
            height=24,
            pad_x=8,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._trigger_prev,
        )
        self.prev_btn.pack(side=tk.LEFT, padx=(0, 3))
        attach_tooltip(self.prev_btn, "Previous match (Shift+F3)", position="above")

        self.next_btn = RoundedButton(
            self,
            text="Next",
            icon_name="down",
            icon_size=12,
            height=24,
            pad_x=8,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._trigger_next,
        )
        self.next_btn.pack(side=tk.LEFT, padx=(0, 6))
        attach_tooltip(self.next_btn, "Next match (F3 / Enter)", position="above")

        self._spacer = tk.Frame(self, width=1)
        self._spacer.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.close_btn = RoundedButton(
            self,
            text="×",
            height=24,
            pad_x=7,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.bg_surface,
            border_hover=self.palette.border,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            font_spec=("Segoe UI", 10, "bold"),
            command=self._on_close,
        )
        self.close_btn.pack(side=tk.RIGHT, padx=(4, 2))
        attach_tooltip(self.close_btn, "Close search bar (Esc)", position="above")

    def _bind_events(self) -> None:
        self.query_var.trace_add("write", self._on_query_write)
        self.case_var.trace_add("write", lambda *_a: self._sync_pill_styles())
        self.regex_var.trace_add("write", lambda *_a: self._sync_pill_styles())
        self.filter_var.trace_add("write", lambda *_a: self._sync_pill_styles())
        self.entry.bind("<Return>", self._handle_return)
        self.entry.bind("<Shift-Return>", self._handle_shift_return)
        self.entry.bind("<Escape>", self._handle_escape)
        self.bind("<Destroy>", self._handle_destroy)

    def _toggle_var(self, var: tk.BooleanVar) -> None:
        var.set(not var.get())
        self._on_toggle()

    def _sync_pill_styles(self) -> None:
        p = self.palette
        surf = p.bg_surface
        elev = p.bg_elevated
        for btn, active in (
            (self.case_btn, self.case_var.get()),
            (self.regex_btn, self.regex_var.get()),
            (self.filter_btn, self.filter_var.get()),
        ):
            btn.update_appearance(
                parent_bg=surf,
                fill=p.accent if active else surf,
                fill_hover=p.accent_hover if active else elev,
                border=p.accent if active else p.border,
                border_hover=p.accent_hover if active else p.accent,
                fg=p.accent_fg if active else p.fg_muted,
                fg_hover=p.accent_fg if active else p.fg_primary,
                icon_color=p.accent_fg if active else p.fg_muted,
                icon_color_hover=p.accent_fg if active else p.fg_primary,
                style_tag="PillActive.TButton" if active else "Pill.TButton",
            )
        for btn in (self.prev_btn, self.next_btn):
            btn.update_appearance(
                parent_bg=surf,
                fill=surf,
                fill_hover=elev,
                border=p.border,
                border_hover=p.accent,
                fg=p.fg_primary,
                icon_color=p.fg_muted,
                icon_color_hover=p.fg_primary,
            )
        self.close_btn.update_appearance(
            parent_bg=surf,
            fill=surf,
            fill_hover=elev,
            border=surf,
            border_hover=p.border,
            fg=p.fg_muted,
            fg_hover=p.fg_primary,
        )

    def _cancel_debounce(self) -> None:
        if self._debounce_job is not None:
            try:
                self.after_cancel(self._debounce_job)
            except tk.TclError:
                pass
            self._debounce_job = None

    def _emit_now(self) -> None:
        self._cancel_debounce()
        self._dirty = False
        self._on_query_change(self.get_query())

    def _flush_if_dirty(self) -> None:
        if self._dirty:
            self._emit_now()
        else:
            self._cancel_debounce()

    def _on_query_write(self, *_args: object) -> None:
        self._dirty = True
        self._cancel_debounce()
        self._debounce_job = self.after(self._DEBOUNCE_MS, self._on_debounce_fire)

    def _on_debounce_fire(self) -> None:
        self._debounce_job = None
        self._dirty = False
        self._on_query_change(self.get_query())

    def _on_toggle(self) -> None:
        self._emit_now()

    def _trigger_next(self) -> None:
        self._flush_if_dirty()
        self._on_next()

    def _trigger_prev(self) -> None:
        self._flush_if_dirty()
        self._on_prev()

    def _handle_return(self, _event: tk.Event) -> str:
        self._trigger_next()
        return "break"

    def _handle_shift_return(self, _event: tk.Event) -> str:
        self._trigger_prev()
        return "break"

    def _handle_escape(self, _event: tk.Event) -> str:
        self._on_close()
        return "break"

    def _handle_destroy(self, event: tk.Event) -> None:
        if event.widget is self:
            self._cancel_debounce()

    def get_query(self) -> SearchQuery:
        """Return the current SearchQuery represented by the bar controls."""
        return SearchQuery(
            text=self.query_var.get(),
            case_sensitive=self.case_var.get(),
            use_regex=self.regex_var.get(),
            filter_mode=self.filter_var.get(),
        )

    def focus_entry(self, enable_filter: Optional[bool] = None) -> None:
        """Focus the search entry, optionally updating filter_mode and emitting if changed."""
        if enable_filter is not None and self.filter_var.get() != enable_filter:
            self.filter_var.set(enable_filter)
            self._emit_now()
        self.entry.focus_set()
        self.entry.selection_range(0, tk.END)
        self.entry.icursor(tk.END)

    def set_status(self, text: str, is_error: bool = False) -> None:
        """Update the inline status text and error styling."""
        self._is_error = is_error
        fg = self.palette.status_error if is_error else self.palette.fg_muted
        self.status_label.configure(text=text, fg=fg)

    def apply_palette(self, palette: ThemePalette) -> None:
        """Apply theme palette colors to non-ttk status label and pill icons."""
        self.palette = palette
        fg = palette.status_error if self._is_error else palette.fg_muted
        self.status_label.configure(
            bg=palette.bg_surface,
            fg=fg,
        )
        search_img = get_icon(self, "search", palette.fg_muted, size=13)
        self._find_icon_lbl.configure(
            bg=palette.bg_surface,
            fg=palette.fg_muted,
            image=search_img if search_img is not None else "",
        )
        self._spacer.configure(bg=palette.bg_surface)
        self._sync_pill_styles()

    def reset_filter(self) -> None:
        """Reset filter mode to False without triggering change callbacks."""
        self.filter_var.set(False)
