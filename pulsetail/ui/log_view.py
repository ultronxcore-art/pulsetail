"""Log viewer tab widget with incremental tailing and line highlighting."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable, Optional

from ..highlighter import HighlightEngine
from ..models import AppPreferences, FileStatus, FollowDeactivateMode
from ..tailer import LogFileReader
from .theme import ThemePalette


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
    ) -> None:
        super().__init__(parent)
        self.file_path = os.path.abspath(file_path)
        self.prefs = prefs
        self.highlighter = highlighter
        self.palette = palette
        self.on_state_change = on_state_change

        self.encoding = "utf-8"
        self.reader = LogFileReader(self.file_path, encoding=self.encoding)
        self.follow_tail: bool = prefs.follow_tail_auto_activate
        self.paused: bool = False
        self.status: FileStatus = FileStatus.UNKNOWN
        self.file_size: int = 0
        self.line_count: int = 0
        self.last_error: str = ""
        self._programmatic_scroll = False

        self._build_ui()
        self.apply_preferences(prefs, palette)

    def _build_ui(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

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
        self.gutter.grid(row=0, column=0, sticky="ns")

        self.text = tk.Text(
            self,
            border=0,
            highlightthickness=0,
            wrap=tk.NONE,
            undo=False,
            exportselection=True,
        )
        self.text.grid(row=0, column=1, sticky="nsew")

        self.v_scroll = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self._on_vscroll)
        self.v_scroll.grid(row=0, column=2, sticky="ns")

        self.h_scroll = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.text.xview)
        self.h_scroll.grid(row=1, column=0, columnspan=2, sticky="ew")

        self.text.configure(
            yscrollcommand=self._on_text_yview,
            xscrollcommand=self.h_scroll.set,
        )

        # Make text widget read-only while preserving copy & navigation shortcuts.
        self.text.bind("<Key>", self._on_key_press)
        self.text.bind("<<Selection>>", self._on_selection_change)
        self.text.bind("<MouseWheel>", self._on_user_scroll)
        self.text.bind("<Button-4>", self._on_user_scroll)
        self.text.bind("<Button-5>", self._on_user_scroll)

    def _on_key_press(self, event: tk.Event) -> Optional[str]:
        # Allow Ctrl+C, Ctrl+A, and navigation keys; block edits.
        ctrl = (event.state & 0x4) != 0
        if ctrl and event.keysym.lower() in ("c", "a"):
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

    def _on_vscroll(self, *args: object) -> None:
        self.text.yview(*args)
        self.gutter.yview(*args)
        if not self._programmatic_scroll:
            if self.prefs.follow_tail_deactivate == FollowDeactivateMode.ON_SCROLL_OR_SELECT:
                self._deactivate_follow_tail()

    def _on_text_yview(self, first: str, last: str) -> None:
        self.v_scroll.set(first, last)
        self.gutter.yview_moveto(first)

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

    def apply_preferences(self, prefs: AppPreferences, palette: ThemePalette) -> None:
        self.prefs = prefs
        self.palette = palette

        text_font = tkfont.Font(family=prefs.font_family, size=prefs.font_size)
        tab_px = text_font.measure(" " * max(1, prefs.tab_width))
        wrap_mode = tk.WORD if prefs.wrap_column > 0 else tk.NONE

        self.text.configure(
            font=text_font,
            bg=palette.bg_editor,
            fg=palette.fg_primary,
            insertbackground=palette.accent,
            selectbackground=palette.selection_bg,
            spacing1=max(0, prefs.line_spacing // 2),
            spacing3=max(0, prefs.line_spacing - prefs.line_spacing // 2),
            tabs=(tab_px,),
            wrap=wrap_mode,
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
        self.rehighlight_all()

    def _configure_highlight_tags(self) -> None:
        for tag in list(self.text.tag_names()):
            if tag.startswith("hl_"):
                self.text.tag_delete(tag)
        for idx, rule in enumerate(self.highlighter.rules):
            self.text.tag_configure(
                f"hl_{idx}",
                foreground=rule.fg_color,
                background=rule.bg_color,
            )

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
            self._replace_all_text(result.appended_text)
            if self.follow_tail:
                self.scroll_to_bottom()
            return True

        if result.appended_text:
            self._append_text(result.appended_text)
            if self.follow_tail:
                self.scroll_to_bottom()
            return True

        return prev_status != self.status

    def _replace_all_text(self, content: str) -> None:
        self.text.delete("1.0", tk.END)
        self.gutter.configure(state=tk.NORMAL)
        self.gutter.delete("1.0", tk.END)
        self.gutter.configure(state=tk.DISABLED)
        self.line_count = 0
        if content:
            self._append_text(content)

    def _append_text(self, chunk: str) -> None:
        lines = chunk.splitlines(keepends=True)
        if not lines:
            return

        # Track whether the previous buffer ended without a newline.
        prev_incomplete = False
        if self.line_count > 0:
            last_char = self.text.get("end-2c", "end-1c")
            prev_incomplete = last_char not in ("", "\n")

        start_index = self.text.index("end-1c")
        self.text.insert("end-1c", chunk)

        # Update gutter line numbers for newly added lines.
        new_lines_added = chunk.count("\n")
        if self.line_count == 0 and not chunk.endswith("\n"):
            new_lines_added = 1
        elif self.line_count == 0 and chunk.endswith("\n"):
            new_lines_added = chunk.count("\n")

        if new_lines_added > 0:
            start_num = self.line_count + 1
            nums = "\n".join(str(n) for n in range(start_num, start_num + new_lines_added))
            prefix = "\n" if self.line_count > 0 else ""
            self.gutter.configure(state=tk.NORMAL)
            self.gutter.insert("end-1c", prefix + nums)
            self.gutter.configure(state=tk.DISABLED)
            self.line_count += new_lines_added
            width = max(5, len(str(self.line_count)) + 2)
            self.gutter.configure(width=width)

        # Highlight newly inserted lines.
        start_line = int(start_index.split(".")[0])
        end_line = int(self.text.index("end-1c").split(".")[0])
        if prev_incomplete:
            start_line = max(1, start_line - 1)
        self._highlight_line_range(start_line, end_line)

    def _highlight_line_range(self, start_line: int, end_line: int) -> None:
        for line_no in range(start_line, end_line + 1):
            line_start = f"{line_no}.0"
            line_end = f"{line_no}.end"
            line_text = self.text.get(line_start, line_end)
            for idx in range(len(self.highlighter.rules)):
                self.text.tag_remove(f"hl_{idx}", line_start, f"{line_no + 1}.0")
            matched = self.highlighter.match_line(line_text)
            if matched is not None:
                rule_idx = self.highlighter.rules.index(matched)
                self.text.tag_add(f"hl_{rule_idx}", line_start, line_end)

    def rehighlight_all(self) -> None:
        self._configure_highlight_tags()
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

    def copy_selection(self) -> None:
        try:
            selected = self.text.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            return
        self.clipboard_clear()
        self.clipboard_append(selected)
