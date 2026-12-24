"""Log viewer tab widget with incremental tailing and line highlighting."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable, List, Optional, Tuple

from ..highlighter import HighlightEngine
from ..models import AppPreferences, FileStatus, FollowDeactivateMode
from ..search import SearchMatcher, SearchQuery, compile_search_matcher
from ..tailer import LogFileReader
from .icons import get_icon
from .rounded import RoundedButton
from .search_bar import SearchBar
from .theme import (
    ThemePalette,
    ThemedMenuPopup,
    apply_menu_theme,
    attach_tooltip,
    resolve_highlight_colors,
)
from .win_clipboard import copy_file_to_clipboard


class LogViewerTab(ttk.Frame):
    """Displays a single monitored log file with tailing, gutter, and highlighting."""

    def __init__(
        self,
        parent: tk.Widget,
        file_path: str,
        prefs: AppPreferences,
        highlighter: HighlightEngine,
        palette: ThemePalette,
        on_state_change: Optional[Callable[[], None]] = None,
        on_copy: Optional[Callable[[str], None]] = None,
        on_focus: Optional[Callable[[], None]] = None,
        on_change_split: Optional[Callable[[], None]] = None,
        on_close_split: Optional[Callable[[], None]] = None,
        on_swap_split: Optional[Callable[[], None]] = None,
        on_toggle_sync_scroll: Optional[Callable[[], None]] = None,
        on_scroll_sync: Optional[Callable[[float], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.file_path = os.path.abspath(file_path)
        self.prefs = prefs
        self.highlighter = highlighter
        self.palette = palette
        self.on_state_change = on_state_change
        self.on_copy = on_copy
        self.on_focus = on_focus
        self.on_change_split = on_change_split
        self.on_close_split = on_close_split
        self.on_swap_split = on_swap_split
        self.on_toggle_sync_scroll = on_toggle_sync_scroll
        self.on_scroll_sync = on_scroll_sync

        self.encoding = "utf-8"
        self.reader = LogFileReader(self.file_path, encoding=self.encoding)
        self.follow_tail: bool = prefs.follow_tail_auto_activate
        self.paused: bool = False
        self.status: FileStatus = FileStatus.UNKNOWN
        self.file_size: int = 0
        self.line_count: int = 0
        self.error_count: int = 0
        self.warn_count: int = 0
        self.last_error: str = ""
        self._programmatic_scroll = False
        self._sync_scroll_enabled = False

        self._raw_lines: List[str] = []
        self._base_line_number: int = 1
        self._trailing_incomplete: bool = False
        self._search_open: bool = False
        self._search_query: SearchQuery = SearchQuery()
        self._search_matcher: SearchMatcher = compile_search_matcher(self._search_query)
        self._matches: List[Tuple[str, str]] = []
        self._current_match_idx: int = -1
        self._context_menu: Optional[tk.Menu] = None
        self._popup_menu = ThemedMenuPopup(self, palette)

        self._build_ui()
        self.bind("<Destroy>", self._on_destroy)
        self.apply_preferences(prefs, palette)

    def _build_ui(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(1, weight=1)

        self._pane_header = tk.Frame(self, bd=0, highlightthickness=0)
        self._pane_header.grid(row=0, column=0, columnspan=3, sticky="ew")
        self._pane_focus_bar = tk.Frame(self._pane_header, height=2, bd=0, highlightthickness=0)
        self._pane_focus_bar.pack(side=tk.TOP, fill=tk.X)
        self._pane_header_row = tk.Frame(self._pane_header, bd=0, highlightthickness=0)
        self._pane_header_row.pack(side=tk.TOP, fill=tk.X, padx=8, pady=3)
        self._pane_title_label = tk.Label(
            self._pane_header_row,
            text=os.path.basename(self.file_path),
            anchor="w",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self._pane_title_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._pane_title_label.bind("<Button-1>", self._on_pane_click)
        self._pane_close_btn = RoundedButton(
            self._pane_header_row,
            text="×",
            height=22,
            pad_x=7,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.bg_surface,
            border_hover=self.palette.border,
            fg=self.palette.fg_muted,
            fg_hover=self.palette.fg_primary,
            font_spec=("Segoe UI", 9, "bold"),
            command=self._on_close_split_click,
        )
        self._pane_close_btn.pack(side=tk.RIGHT, padx=(3, 0))
        attach_tooltip(self._pane_close_btn, "Close Split View")
        self._pane_switch_btn = RoundedButton(
            self._pane_header_row,
            text="Logs...",
            height=22,
            pad_x=8,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._on_change_split_click,
        )
        self._pane_switch_btn.pack(side=tk.RIGHT, padx=(3, 0))
        attach_tooltip(self._pane_switch_btn, "Choose logs for Split View")
        self._pane_swap_btn = RoundedButton(
            self._pane_header_row,
            text="Swap",
            icon_name="swap",
            icon_size=12,
            height=22,
            pad_x=8,
            radius=7,
            parent_bg=self.palette.bg_surface,
            fill=self.palette.bg_surface,
            fill_hover=self.palette.bg_elevated,
            border=self.palette.border,
            border_hover=self.palette.accent,
            fg=self.palette.fg_primary,
            font_spec=("Segoe UI", 8),
            command=self._on_swap_split_click,
        )
        self._pane_swap_btn.pack(side=tk.RIGHT, padx=(3, 0))
        attach_tooltip(self._pane_swap_btn, "Swap split panes")
        self._pane_sync_btn = RoundedButton(
            self._pane_header_row,
            text="Sync",
            icon_name="sync",
            icon_size=12,
            height=22,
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
            command=self._on_toggle_sync_click,
        )
        self._pane_sync_btn.pack(side=tk.RIGHT)
        attach_tooltip(self._pane_sync_btn, "Toggle synchronized scrolling")
        self._pane_header.grid_remove()
        self._pane_focused: Optional[bool] = None

        self.gutter = tk.Text(
            self,
            width=7,
            padx=6,
            takefocus=0,
            border=0,
            highlightthickness=0,
            state=tk.DISABLED,
            wrap=tk.NONE,
            cursor="arrow",
        )
        self.gutter.grid(row=1, column=0, sticky="ns")

        self.text = tk.Text(
            self,
            padx=6,
            border=0,
            highlightthickness=0,
            wrap=tk.NONE,
            undo=False,
            exportselection=True,
        )
        self.text.grid(row=1, column=1, sticky="nsew")

        self.v_scroll = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self._on_vscroll)
        self.v_scroll.grid(row=1, column=2, sticky="ns")

        self.h_scroll = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.text.xview)
        self.h_scroll.grid(row=2, column=0, columnspan=2, sticky="ew")

        self.search_bar = SearchBar(
            self,
            on_query_change=self.set_search_query,
            on_next=self.find_next,
            on_prev=self.find_prev,
            on_close=self.close_search_bar,
            palette=self.palette,
        )
        self.search_bar.grid(row=3, column=0, columnspan=3, sticky="ew")
        self.search_bar.grid_remove()

        self.text.configure(
            yscrollcommand=self._on_text_yview,
            xscrollcommand=self.h_scroll.set,
        )

        # Make text widget read-only while preserving copy & navigation shortcuts.
        self.text.bind("<Key>", self._on_key_press)
        self.text.bind("<Control-a>", self._on_ctrl_a)
        self.text.bind("<Control-A>", self._on_ctrl_a)
        self.text.bind("<Control-c>", self._on_ctrl_c)
        self.text.bind("<Control-C>", self._on_ctrl_c)
        self.text.bind("<<Selection>>", self._on_selection_change)
        self.text.bind("<Button-1>", self._on_pane_click, add="+")
        self.gutter.bind("<Button-1>", self._on_pane_click, add="+")
        self.text.bind("<Button-3>", self._show_context_menu)
        self.text.bind("<MouseWheel>", self._on_user_scroll)
        self.text.bind("<Button-4>", self._on_user_scroll)
        self.text.bind("<Button-5>", self._on_user_scroll)

    def _on_pane_click(self, _event: tk.Event) -> None:
        if self.on_focus is not None:
            self.on_focus()

    def _on_change_split_click(self) -> None:
        if self.on_change_split is not None:
            self.on_change_split()

    def _on_close_split_click(self) -> None:
        if self.on_close_split is not None:
            self.on_close_split()

    def _on_swap_split_click(self) -> None:
        if self.on_swap_split is not None:
            self.on_swap_split()

    def _on_toggle_sync_click(self) -> None:
        if self.on_toggle_sync_scroll is not None:
            self.on_toggle_sync_scroll()

    def set_sync_scroll_state(self, enabled: bool) -> None:
        """Update the visual state of the Sync scroll button in split header."""
        self._sync_scroll_enabled = enabled
        p = self.palette
        header_bg = p.bg_elevated if self._pane_focused else p.bg_surface
        hover_bg = p.selection_bg if self._pane_focused else p.bg_elevated
        self._pane_sync_btn.update_appearance(
            parent_bg=header_bg,
            fill=p.accent if enabled else header_bg,
            fill_hover=p.accent_hover if enabled else hover_bg,
            border=p.accent if enabled else p.border,
            border_hover=p.accent_hover if enabled else p.accent,
            fg=p.accent_fg if enabled else p.fg_muted,
            fg_hover=p.accent_fg if enabled else p.fg_primary,
            icon_color=p.accent_fg if enabled else p.fg_muted,
            icon_color_hover=p.accent_fg if enabled else p.fg_primary,
            style_tag="PillActive.TButton" if enabled else "Pill.TButton",
        )
        self._pane_swap_btn.update_appearance(
            parent_bg=header_bg,
            fill=header_bg,
            fill_hover=hover_bg,
            border=p.border,
            border_hover=p.accent,
            fg=p.fg_primary,
            icon_color=p.fg_muted,
            icon_color_hover=p.fg_primary,
        )
        self._pane_switch_btn.update_appearance(
            parent_bg=header_bg,
            fill=header_bg,
            fill_hover=hover_bg,
            border=p.border,
            border_hover=p.accent,
            fg=p.fg_primary,
        )
        self._pane_close_btn.update_appearance(
            parent_bg=header_bg,
            fill=header_bg,
            fill_hover=hover_bg,
            border=header_bg,
            border_hover=p.border,
            fg=p.fg_muted,
            fg_hover=p.fg_primary,
        )

    def sync_scroll_to(self, fraction: float) -> None:
        """Programmatically scroll this pane to match a sibling split pane."""
        self._programmatic_scroll = True
        try:
            self.text.yview_moveto(fraction)
            self.gutter.yview_moveto(fraction)
        finally:
            self._programmatic_scroll = False

    def set_pane_focus(self, focused: Optional[bool]) -> None:
        """Show or hide the split-pane header and focus indicator bar."""
        self._pane_focused = focused
        if focused is None:
            self._pane_header.grid_remove()
            return
        accent = self.palette.accent if focused else self.palette.border
        bg = self.palette.bg_elevated if focused else self.palette.bg_surface
        fg = self.palette.fg_primary if focused else self.palette.fg_muted
        name = os.path.basename(self.file_path)
        self._pane_focus_bar.configure(bg=accent)
        self._pane_header.configure(bg=bg)
        self._pane_header_row.configure(bg=bg)
        self._pane_title_label.configure(
            text=f"● {name}" if focused else name,
            bg=bg,
            fg=fg,
        )
        self.set_sync_scroll_state(self._sync_scroll_enabled)
        self._pane_header.grid()

    def _on_key_press(self, event: tk.Event) -> Optional[str]:
        # Allow copy/select/search/clear/tab shortcuts, F3/F5, and navigation keys; block edits.
        ctrl = (event.state & 0x4) != 0
        if ctrl and (
            event.keysym.lower() in ("c", "a", "f", "l")
            or event.keysym in ("Tab", "ISO_Left_Tab", "1", "2", "3", "4", "5", "6", "7", "8", "9")
        ):
            return None
        if event.keysym in ("F3", "F5"):
            return None
        if event.keysym in (
            "Up",
            "Down",
            "Left",
            "Right",
            "Home",
            "End",
            "Prior",
            "Next",
        ):
            if self.prefs.follow_tail_deactivate == FollowDeactivateMode.ON_SCROLL_OR_SELECT:
                self._deactivate_follow_tail()
            return None
        return "break"

    def _on_ctrl_a(self, _event: tk.Event) -> str:
        self.select_all()
        return "break"

    def _on_ctrl_c(self, _event: tk.Event) -> str:
        self.copy_selection()
        return "break"

    def _on_vscroll(self, *args: object) -> None:
        self.text.yview(*args)
        self.gutter.yview(*args)
        if not self._programmatic_scroll:
            if self.prefs.follow_tail_deactivate == FollowDeactivateMode.ON_SCROLL_OR_SELECT:
                self._deactivate_follow_tail()

    def _on_text_yview(self, first: str, last: str) -> None:
        self.v_scroll.set(first, last)
        self.gutter.yview_moveto(first)
        if not self._programmatic_scroll and self.on_scroll_sync is not None:
            try:
                self.on_scroll_sync(float(first))
            except ValueError:
                pass

    def _on_user_scroll(self, _event: tk.Event) -> None:
        if self.prefs.follow_tail_deactivate == FollowDeactivateMode.ON_SCROLL_OR_SELECT:
            self._deactivate_follow_tail()

    def _on_selection_change(self, _event: tk.Event) -> None:
        if self.text.tag_ranges(tk.SEL):
            if self.prefs.follow_tail_deactivate in (
                FollowDeactivateMode.ON_SELECT,
                FollowDeactivateMode.ON_SCROLL_OR_SELECT,
            ):
                self._deactivate_follow_tail()

    def _deactivate_follow_tail(self) -> None:
        if self.follow_tail:
            self.follow_tail = False
            if self.on_state_change:
                self.on_state_change()

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self:
            self._popup_menu.close()

    def apply_preferences(self, prefs: AppPreferences, palette: ThemePalette) -> None:
        self.prefs = prefs
        self.palette = palette
        self._popup_menu.set_palette(palette)

        text_font = tkfont.Font(family=prefs.font_family, size=prefs.font_size)
        tab_px = text_font.measure(" " * max(1, prefs.tab_width))
        wrap_mode = tk.WORD if prefs.wrap_column > 0 else tk.NONE

        self.text.configure(
            font=text_font,
            bg=palette.bg_editor,
            fg=palette.fg_primary,
            insertbackground=palette.accent,
            selectbackground=palette.selection_bg,
            selectforeground=palette.selection_fg,
            spacing1=max(0, prefs.line_spacing // 2),
            spacing3=max(0, prefs.line_spacing - prefs.line_spacing // 2),
            tabs=(tab_px,),
            wrap=wrap_mode,
        )
        self.text.tag_configure(
            tk.SEL,
            background=palette.selection_bg,
            foreground=palette.selection_fg,
        )
        self.gutter.configure(
            font=text_font,
            bg=palette.bg_gutter,
            fg=palette.fg_gutter,
            spacing1=max(0, prefs.line_spacing // 2),
            spacing3=max(0, prefs.line_spacing - prefs.line_spacing // 2),
        )

        if prefs.show_line_markers:
            self.gutter.grid()
        else:
            self.gutter.grid_remove()

        self._configure_highlight_tags()
        self._configure_search_tags()
        self.search_bar.apply_palette(palette)
        if self._pane_focused is not None:
            self.set_pane_focus(self._pane_focused)
        self.rehighlight_all()
        self._enforce_max_lines()

    def _configure_highlight_tags(self) -> None:
        for tag in list(self.text.tag_names()):
            if tag.startswith("hl_"):
                self.text.tag_delete(tag)
        for idx, rule in enumerate(self.highlighter.rules):
            fg, bg = resolve_highlight_colors(rule.fg_color, rule.bg_color, self.palette)
            self.text.tag_configure(
                f"hl_{idx}",
                foreground=fg,
                background=bg,
            )
        self._raise_search_tags()

    def _configure_search_tags(self) -> None:
        self.text.tag_configure(
            "search_match",
            background=self.palette.search_match_bg,
            foreground=self.palette.search_match_fg,
        )
        self.text.tag_configure(
            "search_current",
            background=self.palette.search_current_bg,
            foreground=self.palette.search_current_fg,
        )
        self._raise_search_tags()

    def _raise_search_tags(self) -> None:
        existing = set(self.text.tag_names())
        if "search_match" in existing:
            self.text.tag_raise("search_match")
        if "search_current" in existing:
            self.text.tag_raise("search_current")
        if tk.SEL in existing:
            self.text.tag_raise(tk.SEL)

    @property
    def is_filtered(self) -> bool:
        return self._search_query.filter_mode and self._search_matcher.is_active

    @property
    def total_line_count(self) -> int:
        return len(self._raw_lines)

    @property
    def visible_line_count(self) -> int:
        return self.line_count

    def poll_and_update(self) -> bool:
        """Poll underlying file and update view. Returns True if status/content changed."""
        if self.paused:
            return False

        result = self.reader.poll()
        prev_status = self.status
        self.status = result.status
        self.file_size = result.file_size
        self.last_error = result.error_message

        if result.status == FileStatus.ERROR:
            return prev_status != self.status

        if result.reset_required:
            self._update_raw_lines(result.appended_text, reset=True)
            self._trim_raw_lines_only()
            self._rebuild_view_from_raw()
            if self._search_matcher.is_active:
                self._refresh_search_highlights()
                self._update_search_status()
            if self.follow_tail:
                self.scroll_to_bottom()
            return True

        if result.appended_text:
            prev_incomplete = self._trailing_incomplete
            prev_raw_count = len(self._raw_lines)
            prev_last_matched = (
                self.is_filtered
                and prev_incomplete
                and prev_raw_count > 0
                and self._search_matcher.matches_line(self._raw_lines[-1])
            )
            self._update_raw_lines(result.appended_text, reset=False)

            if self.is_filtered:
                now_last_matched = (
                    prev_incomplete
                    and prev_raw_count > 0
                    and self._search_matcher.matches_line(self._raw_lines[prev_raw_count - 1])
                )
                if prev_incomplete and (prev_last_matched or now_last_matched):
                    self._trim_raw_lines_only()
                    self._rebuild_view_from_raw()
                else:
                    self._append_filtered_lines(prev_raw_count)
                    self._enforce_max_lines()
                self._refresh_search_highlights(preserve_current=True)
                self._update_search_status()
            else:
                self._append_text(result.appended_text)
                self._enforce_max_lines()
                if self._search_matcher.is_active:
                    self._refresh_search_highlights(preserve_current=True)
                    self._update_search_status()

            if self.follow_tail:
                self.scroll_to_bottom()
            return True

        return prev_status != self.status

    def _update_raw_lines(self, chunk: str, reset: bool) -> None:
        if reset:
            self._raw_lines.clear()
            self._base_line_number = 1
            self._trailing_incomplete = False
            self.error_count = 0
            self.warn_count = 0
        if not chunk:
            return
        ends_with_nl = chunk.endswith("\n")
        parts = chunk.split("\n")
        body = parts[:-1] if ends_with_nl else parts
        if self._trailing_incomplete and self._raw_lines:
            if body:
                self._recount_line_delta(self._raw_lines[-1], -1)
                self._raw_lines[-1] += body[0]
                self._recount_line_delta(self._raw_lines[-1], 1)
                for line in body[1:]:
                    self._raw_lines.append(line)
                    self._recount_line_delta(line, 1)
        else:
            for line in body:
                self._raw_lines.append(line)
                self._recount_line_delta(line, 1)
        self._trailing_incomplete = not ends_with_nl

    def _recount_line_delta(self, line: str, delta: int) -> None:
        upper = line.upper()
        if "ERROR" in upper or "FATAL" in upper or "EXCEPTION" in upper or "CRITICAL" in upper:
            self.error_count = max(0, self.error_count + delta)
        elif "WARN" in upper:
            self.warn_count = max(0, self.warn_count + delta)

    def _trim_raw_lines_only(self) -> int:
        limit = self.prefs.max_lines
        if limit <= 0 or len(self._raw_lines) <= limit:
            return 0
        dropped = len(self._raw_lines) - limit
        for line in self._raw_lines[:dropped]:
            self._recount_line_delta(line, -1)
        del self._raw_lines[:dropped]
        self._base_line_number += dropped
        return dropped

    def _enforce_max_lines(self) -> None:
        dropped = self._trim_raw_lines_only()
        if dropped == 0:
            return

        if self.is_filtered:
            min_line = self._base_line_number
            trim_count = 0
            gutter_lines = self.gutter.get("1.0", "end-1c").splitlines()
            for raw_num in gutter_lines:
                try:
                    if int(raw_num) < min_line:
                        trim_count += 1
                    else:
                        break
                except ValueError:
                    break
        else:
            trim_count = max(0, self.line_count - len(self._raw_lines))

        if trim_count <= 0:
            return
        if trim_count >= self.line_count:
            self._clear_text_and_gutter()
            return

        cutoff = f"{trim_count + 1}.0"
        self.text.delete("1.0", cutoff)
        self.gutter.configure(state=tk.NORMAL)
        self.gutter.delete("1.0", cutoff)
        self.gutter.configure(state=tk.DISABLED)
        self.line_count -= trim_count

    def _clear_text_and_gutter(self) -> None:
        self.text.delete("1.0", tk.END)
        self.gutter.configure(state=tk.NORMAL)
        self.gutter.delete("1.0", tk.END)
        self.gutter.configure(state=tk.DISABLED)
        self.line_count = 0

    def _rebuild_view_from_raw(self) -> None:
        self._clear_text_and_gutter()
        if self.is_filtered:
            matched: List[Tuple[int, str]] = [
                (idx, line)
                for idx, line in enumerate(self._raw_lines, start=self._base_line_number)
                if self._search_matcher.matches_line(line)
            ]
            if matched:
                self._insert_filtered_entries(matched)
        else:
            if self._raw_lines:
                suffix = "" if self._trailing_incomplete else "\n"
                self._append_text("\n".join(self._raw_lines) + suffix)

    def _append_filtered_lines(self, start_raw_idx: int) -> None:
        matched: List[Tuple[int, str]] = []
        for idx, line in enumerate(
            self._raw_lines[start_raw_idx:],
            start=self._base_line_number + start_raw_idx,
        ):
            if self._search_matcher.matches_line(line):
                matched.append((idx, line))
        if matched:
            self._insert_filtered_entries(matched)

    def _insert_filtered_entries(self, entries: List[Tuple[int, str]]) -> None:
        start_line = self.line_count + 1
        text_payload = "".join(f"{line}\n" for _, line in entries)
        self.text.insert("end-1c", text_payload)

        nums = "\n".join(str(orig_no) for orig_no, _ in entries)
        prefix = "\n" if self.line_count > 0 else ""
        self.gutter.configure(state=tk.NORMAL)
        self.gutter.insert("end-1c", prefix + nums)
        self.gutter.configure(state=tk.DISABLED)

        self.line_count += len(entries)
        max_orig = entries[-1][0]
        width = max(5, len(str(max(max_orig, self.line_count))) + 2)
        self.gutter.configure(width=width)

        end_line = self.line_count
        self._highlight_line_range(start_line, end_line)

    def _append_text(self, chunk: str) -> None:
        if not chunk:
            return

        # Track whether the previous buffer ended without a newline.
        prev_incomplete = False
        if self.line_count > 0:
            last_char = self.text.get("end-2c", "end-1c")
            prev_incomplete = last_char not in ("", "\n")

        start_index = self.text.index("end-1c")
        self.text.insert("end-1c", chunk)

        # Update gutter line numbers for newly added lines.
        if self.line_count == 0 or not prev_incomplete:
            new_lines_added = chunk.count("\n") + (0 if chunk.endswith("\n") else 1)
        else:
            new_lines_added = max(0, chunk.count("\n") - (1 if chunk.endswith("\n") else 0))

        if new_lines_added > 0:
            start_num = self._base_line_number + self.line_count
            nums = "\n".join(str(n) for n in range(start_num, start_num + new_lines_added))
            prefix = "\n" if self.line_count > 0 else ""
            self.gutter.configure(state=tk.NORMAL)
            self.gutter.insert("end-1c", prefix + nums)
            self.gutter.configure(state=tk.DISABLED)
            self.line_count += new_lines_added
            max_line_num = self._base_line_number + self.line_count - 1
            width = max(5, len(str(max_line_num)) + 2)
            self.gutter.configure(width=width)

        # Highlight newly inserted lines.
        start_line = int(start_index.split(".")[0])
        end_line = int(self.text.index("end-1c").split(".")[0])
        if prev_incomplete:
            start_line = max(1, start_line - 1)
        self._highlight_line_range(start_line, end_line)

    def _highlight_line_range(self, start_line: int, end_line: int) -> None:
        rules = self.highlighter.rules
        if not rules:
            return
        rule_id_to_idx = {id(rule): idx for idx, rule in enumerate(rules)}
        num_rules = len(rules)
        for line_no in range(start_line, end_line + 1):
            line_start = f"{line_no}.0"
            line_next = f"{line_no + 1}.0"
            for idx in range(num_rules):
                self.text.tag_remove(f"hl_{idx}", line_start, line_next)
            if self.text.compare(line_start, ">=", "end-1c"):
                continue
            line_text = self.text.get(line_start, f"{line_no}.end")
            matched = self.highlighter.match_line(line_text)
            if matched is not None:
                rule_idx = rule_id_to_idx.get(id(matched))
                if rule_idx is not None:
                    self.text.tag_add(f"hl_{rule_idx}", line_start, line_next)

    def rehighlight_all(self) -> None:
        self._configure_highlight_tags()
        if self.line_count == 0:
            return
        end_line = int(self.text.index("end-1c").split(".")[0])
        self._highlight_line_range(1, end_line)

    def scroll_to_bottom(self) -> None:
        self._programmatic_scroll = True
        try:
            self.text.see(tk.END)
            self.gutter.yview_moveto(self.text.yview()[0])
        finally:
            self._programmatic_scroll = False

    def scroll_to_top(self) -> None:
        self._deactivate_follow_tail()
        self.text.yview_moveto(0.0)
        self.gutter.yview_moveto(0.0)

    def set_follow_tail(self, enabled: bool) -> None:
        self.follow_tail = enabled
        if enabled:
            self.scroll_to_bottom()
        if self.on_state_change:
            self.on_state_change()

    def set_encoding(self, encoding: str) -> None:
        if encoding != self.encoding:
            self.encoding = encoding
            self.reader.set_encoding(encoding)
            self.poll_and_update()

    def clear_view(self) -> None:
        """Clear displayed lines and search state without touching disk or reader offset."""
        self._clear_text_and_gutter()
        self._raw_lines.clear()
        self._base_line_number = 1
        self._trailing_incomplete = False
        self.error_count = 0
        self.warn_count = 0
        self._clear_search_tags()
        self._update_search_status()
        if self.on_state_change:
            self.on_state_change()

    def reload_file(self) -> None:
        """Reset reader offset and reload the file from disk."""
        self.reader.reset()
        self.poll_and_update()
        if self.on_state_change:
            self.on_state_change()

    def copy_selection(self) -> None:
        try:
            selected = self.text.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            return
        if not selected:
            return
        self.clipboard_clear()
        self.clipboard_append(selected)
        if self.on_copy:
            copied_lines = selected.count("\n") + (0 if selected.endswith("\n") else 1)
            unit = "line" if copied_lines == 1 else "lines"
            self.on_copy(f"Copied {copied_lines} {unit} to clipboard")

    def copy_file_path(self) -> None:
        """Copy the full path of the monitored file to the clipboard."""
        self.clipboard_clear()
        self.clipboard_append(self.file_path)
        if self.on_copy:
            self.on_copy("Copied full path to clipboard")

    def copy_file(self) -> bool:
        """Copy the monitored file itself to the clipboard (CF_HDROP on Windows)."""
        try:
            hwnd = int(self.winfo_toplevel().winfo_id())
        except tk.TclError:
            hwnd = 0
        ok = copy_file_to_clipboard(self.file_path, hwnd=hwnd)
        if ok and self.on_copy:
            self.on_copy(f"Copied file {os.path.basename(self.file_path)} to clipboard")
        return ok

    def select_all(self) -> None:
        """Select all visible log lines in the viewer."""
        if self.text.compare("1.0", "==", "end-1c"):
            return
        self.text.tag_remove(tk.SEL, "1.0", tk.END)
        self.text.tag_add(tk.SEL, "1.0", "end-1c")
        self.text.tag_raise(tk.SEL)
        self.text.focus_set()
        if self.prefs.follow_tail_deactivate in (
            FollowDeactivateMode.ON_SELECT,
            FollowDeactivateMode.ON_SCROLL_OR_SELECT,
        ):
            self._deactivate_follow_tail()

    def _has_selection(self) -> bool:
        ranges = self.text.tag_ranges(tk.SEL)
        return len(ranges) >= 2 and self.text.compare(ranges[0], "<", ranges[1])

    def _show_context_menu(self, event: tk.Event) -> str:
        has_selection = self._has_selection()
        has_text = self.text.compare("1.0", "!=", "end-1c")
        file_exists = os.path.isfile(self.file_path)

        if self._context_menu is not None:
            try:
                self._context_menu.destroy()
            except tk.TclError:
                pass

        menu = tk.Menu(self.text, tearoff=0)
        self._context_menu = menu
        menu.add_command(
            label="Copy",
            accelerator="Ctrl+C",
            command=self.copy_selection,
            state=tk.NORMAL if has_selection else tk.DISABLED,
        )
        menu.add_command(
            label="Select All",
            accelerator="Ctrl+A",
            command=self.select_all,
            state=tk.NORMAL if has_text else tk.DISABLED,
        )
        menu.add_separator()
        menu.add_command(label="Copy Full Path", command=self.copy_file_path)
        menu.add_command(
            label="Copy File",
            command=self.copy_file,
            state=tk.NORMAL if file_exists else tk.DISABLED,
        )
        menu.add_separator()
        menu.add_command(
            label="Search Selected Text",
            command=lambda: self.search_selection(filter_mode=False),
            state=tk.NORMAL if has_selection else tk.DISABLED,
        )
        menu.add_command(
            label="Filter by Selection",
            command=lambda: self.search_selection(filter_mode=True),
            state=tk.NORMAL if has_selection else tk.DISABLED,
        )
        self._popup_menu.show(menu, event.x_root, event.y_root)
        return "break"

    def _on_ctrl_a(self, _event: tk.Event) -> str:
        self.select_all()
        return "break"

    def _on_ctrl_c(self, _event: tk.Event) -> str:
        self.copy_selection()
        return "break"

    def search_selection(self, filter_mode: bool = False) -> None:
        """Open the search/filter bar pre-filled with the currently selected text."""
        try:
            selected = self.text.get(tk.SEL_FIRST, tk.SEL_LAST).strip()
        except tk.TclError:
            return
        if not selected:
            return
        first_line = selected.splitlines()[0]
        self.open_search_bar(filter_mode=filter_mode)
        self.search_bar.query_var.set(first_line)
        self.search_bar._emit_now()

    def open_search_bar(self, filter_mode: Optional[bool] = None) -> None:
        """Show the inline search/filter bar and focus its entry."""
        self._search_open = True
        self.search_bar.grid()
        self.search_bar.focus_entry(enable_filter=filter_mode)
        self.set_search_query(self.search_bar.get_query())

    def close_search_bar(self) -> None:
        """Hide the search bar, clear highlights, and restore unfiltered lines if needed."""
        was_filtered = self.is_filtered
        self._search_open = False
        self.search_bar.grid_remove()
        self.search_bar.reset_filter()
        self.search_bar.set_status("", is_error=False)
        self._search_query = SearchQuery()
        self._search_matcher = compile_search_matcher(self._search_query)
        self._clear_search_tags()
        if was_filtered:
            self._rebuild_view_from_raw()
            if self.follow_tail:
                self.scroll_to_bottom()
        if self.on_state_change:
            self.on_state_change()
        self.text.focus_set()

    def set_search_query(self, query: SearchQuery) -> None:
        """Compile and apply a search/filter query to the log view."""
        was_filtered = self.is_filtered
        prev_query = self._search_query
        self._search_query = query
        self._search_matcher = compile_search_matcher(query)

        if self._search_matcher.error is not None:
            self.search_bar.set_status("Invalid regex", is_error=True)
            self._clear_search_tags()
            if was_filtered:
                self._rebuild_view_from_raw()
                if self.follow_tail:
                    self.scroll_to_bottom()
                if self.on_state_change:
                    self.on_state_change()
            return

        now_filtered = self.is_filtered
        if was_filtered != now_filtered or (now_filtered and query != prev_query):
            self._rebuild_view_from_raw()
            if self.follow_tail:
                self.scroll_to_bottom()

        self._refresh_search_highlights()
        self._update_search_status()

        if was_filtered != now_filtered and self.on_state_change:
            self.on_state_change()

    def _clear_search_tags(self) -> None:
        self.text.tag_remove("search_match", "1.0", tk.END)
        self.text.tag_remove("search_current", "1.0", tk.END)
        self._matches.clear()
        self._current_match_idx = -1

    def _refresh_search_highlights(self, preserve_current: bool = False) -> None:
        prev_idx = self._current_match_idx
        self._clear_search_tags()
        if not self._search_matcher.is_active or self.line_count == 0:
            return

        for line_no in range(1, self.line_count + 1):
            line_text = self.text.get(f"{line_no}.0", f"{line_no}.end")
            for start_col, end_col in self._search_matcher.find_spans(line_text):
                start_idx = f"{line_no}.{start_col}"
                end_idx = f"{line_no}.{end_col}"
                self.text.tag_add("search_match", start_idx, end_idx)
                self._matches.append((start_idx, end_idx))

        if self._matches:
            if preserve_current and 0 <= prev_idx < len(self._matches):
                self._current_match_idx = prev_idx
            else:
                self._current_match_idx = 0
            self._apply_current_match_tag()

    def _apply_current_match_tag(self) -> None:
        self.text.tag_remove("search_current", "1.0", tk.END)
        if 0 <= self._current_match_idx < len(self._matches):
            start_idx, end_idx = self._matches[self._current_match_idx]
            self.text.tag_add("search_current", start_idx, end_idx)

    def _update_search_status(self) -> None:
        if self._search_matcher.error is not None:
            self.search_bar.set_status("Invalid regex", is_error=True)
            return
        if not self._search_matcher.is_active:
            self.search_bar.set_status("", is_error=False)
            return
        if self.is_filtered:
            self.search_bar.set_status(f"{self.visible_line_count} lines", is_error=False)
            return
        if self._matches:
            self.search_bar.set_status(
                f"{self._current_match_idx + 1} / {len(self._matches)}",
                is_error=False,
            )
        else:
            self.search_bar.set_status("0 / 0", is_error=False)

    def find_next(self) -> None:
        """Jump to the next search match, wrapping around."""
        self._step_match(1)

    def find_prev(self) -> None:
        """Jump to the previous search match, wrapping around."""
        self._step_match(-1)

    def _step_match(self, delta: int) -> None:
        if not self._matches:
            return
        self._current_match_idx = (self._current_match_idx + delta) % len(self._matches)
        self._apply_current_match_tag()
        self._update_search_status()

        if self.prefs.follow_tail_deactivate in (
            FollowDeactivateMode.ON_SELECT,
            FollowDeactivateMode.ON_SCROLL_OR_SELECT,
        ):
            self._deactivate_follow_tail()

        start_idx, _ = self._matches[self._current_match_idx]
        self._programmatic_scroll = True
        try:
            self.text.see(start_idx)
            self.gutter.yview_moveto(self.text.yview()[0])
        finally:
            self._programmatic_scroll = False
