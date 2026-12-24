"""Inline search and line-filtering bar widget for PulseTail tabs."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from ..search import SearchQuery
from .icons import get_icon
from .theme import ThemePalette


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
        ttk.Label(self, text="Find:", style="Surface.TLabel").pack(side=tk.LEFT, padx=(0, 4))

        self.entry = ttk.Entry(self, textvariable=self.query_var, width=28)
        self.entry.pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            self, text="Prev", style="Tool.TButton", command=self._trigger_prev
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(
            self, text="Next", style="Tool.TButton", command=self._trigger_next
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.case_btn = ttk.Button(
            self,
            text="Aa",
            style="Pill.TButton",
            compound=tk.LEFT,
            command=lambda: self._toggle_var(self.case_var),
        )
        self.case_btn.pack(side=tk.LEFT, padx=(0, 3))
        self.regex_btn = ttk.Button(
            self,
            text=".*",
            style="Pill.TButton",
            compound=tk.LEFT,
            command=lambda: self._toggle_var(self.regex_var),
        )
        self.regex_btn.pack(side=tk.LEFT, padx=(0, 3))
        self.filter_btn = ttk.Button(
            self,
            text="Filter",
            style="Pill.TButton",
            compound=tk.LEFT,
            command=lambda: self._toggle_var(self.filter_var),
        )
        self.filter_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.status_label = tk.Label(
            self,
            text="",
            anchor="w",
            padx=6,
            pady=1,
            font=("Segoe UI", 8, "bold"),
        )
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Button(
            self, text="×", style="Tool.TButton", width=3, command=self._on_close
        ).pack(side=tk.RIGHT, padx=(4, 0))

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
        specs = (
            (self.case_btn, self.case_var.get(), "case"),
            (self.regex_btn, self.regex_var.get(), "regex"),
            (self.filter_btn, self.filter_var.get(), "filter"),
        )
        for btn, active, icon_name in specs:
            btn.configure(style="PillActive.TButton" if active else "Pill.TButton")
            fg = (
                self.palette.selection_fg
                if active and self.palette.name != "light"
                else (self.palette.accent if active else self.palette.fg_muted)
            )
            img = get_icon(self, icon_name, fg)
            if img is not None:
                btn.configure(image=img)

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
        self.status_label.configure(bg=palette.bg_surface, fg=fg)
        self._sync_pill_styles()

    def reset_filter(self) -> None:
        """Reset filter mode to False without triggering change callbacks."""
        self.filter_var.set(False)
