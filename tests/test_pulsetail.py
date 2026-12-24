"""Automated unit and integration tests for PulseTail."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import struct
import sys
import tempfile
import tkinter as tk
from tkinter import messagebox, ttk
import unittest
from unittest import mock

from pulsetail.cli import parse_args
from pulsetail.highlighter import HighlightEngine
from pulsetail.models import (
    AppPreferences,
    FileStatus,
    FollowDeactivateMode,
    HighlightRule,
    TabShowThreshold,
)
from pulsetail.preferences import PreferencesManager
from pulsetail.search import SearchQuery, compile_search_matcher
from pulsetail.tailer import LogFileReader
from pulsetail.ui.dialogs import HighlightingDialog, SplitViewDialog, OptionsDialog
from pulsetail.ui.log_view import LogViewerTab
from pulsetail.ui.main_window import MainWindow
from pulsetail.ui.search_bar import SearchBar
from pulsetail.ui.theme import (
    CATPPUCCIN_LATTE_THEME,
    CATPPUCCIN_MOCHA_THEME,
    DARK_THEME,
    DRACULA_THEME,
    GRUVBOX_DARK_THEME,
    LIGHT_THEME,
    NORD_THEME,
    ONE_DARK_THEME,
    TOKYO_NIGHT_THEME,
    ThemedMenuPopup,
    apply_ttk_theme,
    get_available_themes,
    get_palette,
    resolve_highlight_colors,
)
from pulsetail.ui.win_clipboard import DROPFILES, build_dropfiles_payload, copy_file_to_clipboard
from pulsetail.updater import (
    UpdateInfo,
    build_windows_updater_script,
    is_newer_version,
    parse_release_payload,
    parse_version,
)


class TestLogFileReader(unittest.TestCase):
    def test_initial_append_and_truncation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "app.log")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("line 1\nline 2\n")

            reader = LogFileReader(log_path)
            res1 = reader.poll()
            self.assertEqual(res1.status, FileStatus.CHANGED)
            self.assertTrue(res1.reset_required)
            self.assertEqual(res1.appended_text, "line 1\nline 2\n")

            # No change
            res2 = reader.poll()
            self.assertEqual(res2.status, FileStatus.UNCHANGED)
            self.assertEqual(res2.appended_text, "")

            # Append
            with open(log_path, "a", encoding="utf-8") as f:
                f.write("line 3\n")
            res3 = reader.poll()
            self.assertEqual(res3.status, FileStatus.CHANGED)
            self.assertFalse(res3.reset_required)
            self.assertEqual(res3.appended_text, "line 3\n")

            # Truncate / rotate
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("new\n")
            res4 = reader.poll()
            self.assertEqual(res4.status, FileStatus.CHANGED)
            self.assertTrue(res4.reset_required)
            self.assertEqual(res4.appended_text, "new\n")

    def test_missing_file_returns_error(self) -> None:
        reader = LogFileReader("Z:/nonexistent/path/missing.log")
        res = reader.poll()
        self.assertEqual(res.status, FileStatus.ERROR)
        self.assertTrue(res.error_message)

    def test_ansi_cp1252_and_utf8_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "pt.log")
            with open(log_path, "wb") as f:
                f.write("Em execução / realização\n".encode("cp1252"))

            reader_utf8 = LogFileReader(log_path, encoding="utf-8")
            res1 = reader_utf8.poll()
            self.assertEqual(res1.appended_text, "Em execução / realização\n")

            reader_ansi = LogFileReader(log_path, encoding="ansi")
            res2 = reader_ansi.poll()
            self.assertEqual(res2.appended_text, "Em execução / realização\n")


class TestHighlightEngine(unittest.TestCase):
    def test_matching_priority_case_and_invert(self) -> None:
        rules = [
            HighlightRule(pattern="DISABLED", enabled=False),
            HighlightRule(pattern="ERROR", ignore_case=False),
            HighlightRule(pattern="warn", ignore_case=True),
            HighlightRule(pattern="OK", ignore_case=True, invert_match=True),
        ]
        engine = HighlightEngine(rules)

        self.assertIsNone(engine.match_line("DISABLED OK"))
        # 'error' lowercase shouldn't match rule 1 (case-sensitive), nor rule 2,
        # so it falls through to inverted 'OK' rule because 'error' does not contain 'OK'.
        matched_lower = engine.match_line("error occurred")
        self.assertIsNotNone(matched_lower)
        self.assertEqual(matched_lower.pattern, "OK")

        matched_upper = engine.match_line("ERROR occurred")
        self.assertIsNotNone(matched_upper)
        self.assertEqual(matched_upper.pattern, "ERROR")

        matched_warn = engine.match_line("Warning: disk low")
        self.assertIsNotNone(matched_warn)
        self.assertEqual(matched_warn.pattern, "warn")

        # Line containing OK should not trigger invert_match rule
        self.assertIsNone(engine.match_line("Status OK"))

    def test_regex_matching_case_invert_and_invalid(self) -> None:
        rules = [
            HighlightRule(pattern=r"[unclosed", use_regex=True),
            HighlightRule(pattern=r"HTTP\s+5\d{2}", ignore_case=False, use_regex=True),
            HighlightRule(pattern=r"user_\d+", ignore_case=True, use_regex=True),
            HighlightRule(pattern=r"^OK\b", ignore_case=True, invert_match=True, use_regex=True),
        ]
        engine = HighlightEngine(rules)

        # Invalid regex must not crash and must not match
        self.assertIsNotNone(HighlightEngine.validate_regex(r"[unclosed"))
        self.assertIsNone(HighlightEngine.validate_regex(r"HTTP\s+5\d{2}"))

        m1 = engine.match_line("GET /api HTTP 503")
        self.assertIsNotNone(m1)
        self.assertEqual(m1.pattern, r"HTTP\s+5\d{2}")

        # Case-sensitive regex should not match lowercase 'http 503', falls through to invert ^OK\b
        m2 = engine.match_line("GET /api http 503")
        self.assertIsNotNone(m2)
        self.assertEqual(m2.pattern, r"^OK\b")

        m3 = engine.match_line("USER_42 logged in")
        self.assertIsNotNone(m3)
        self.assertEqual(m3.pattern, r"user_\d+")

        # Starts with OK -> invert_match rule does not trigger
        self.assertIsNone(engine.match_line("OK ready"))


class TestPreferencesAndCli(unittest.TestCase):
    def test_preferences_json_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = os.path.join(tmp, "prefs.json")
            prefs = AppPreferences(
                font_family="Courier New",
                font_size=12,
                max_lines=12000,
                update_interval_ms=500,
                follow_tail_deactivate=FollowDeactivateMode.ON_SELECT,
                tab_show_threshold=TabShowThreshold.AT_LEAST_TWO,
                check_updates_on_startup=False,
                recent_files=["a.log", "b.log"],
            )
            PreferencesManager.save_to_file(prefs, cfg)
            loaded = PreferencesManager.load_from_file(cfg)

            self.assertEqual(loaded.font_family, "Courier New")
            self.assertEqual(loaded.font_size, 12)
            self.assertEqual(loaded.max_lines, 12000)
            self.assertEqual(loaded.update_interval_ms, 500)
            self.assertEqual(loaded.follow_tail_deactivate, FollowDeactivateMode.ON_SELECT)
            self.assertEqual(loaded.tab_show_threshold, TabShowThreshold.AT_LEAST_TWO)
            self.assertFalse(loaded.check_updates_on_startup)
            self.assertEqual(loaded.recent_files, ["a.log", "b.log"])

    def test_highlight_rule_use_regex_roundtrip_and_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = os.path.join(tmp, "prefs.json")
            prefs = AppPreferences(
                highlight_rules=[
                    HighlightRule(pattern=r"HTTP/\d\.\d\s+5\d\d", use_regex=True, ignore_case=False),
                    HighlightRule(pattern="WARN"),
                ]
            )
            PreferencesManager.save_to_file(prefs, cfg)
            loaded = PreferencesManager.load_from_file(cfg)
            self.assertTrue(loaded.highlight_rules[0].use_regex)
            self.assertFalse(loaded.highlight_rules[0].ignore_case)
            self.assertFalse(loaded.highlight_rules[1].use_regex)

    def test_open_file_encodings_roundtrip_and_default(self) -> None:
        self.assertEqual(AppPreferences().open_file_encodings, {})

        with tempfile.TemporaryDirectory() as tmp:
            cfg = os.path.join(tmp, "prefs.json")
            prefs = AppPreferences(
                open_file_encodings={
                    r"C:\logs\app.log": "utf-8",
                    r"C:\logs\legacy.log": "cp1252",
                }
            )
            PreferencesManager.save_to_file(prefs, cfg)
            loaded = PreferencesManager.load_from_file(cfg)
            self.assertEqual(
                loaded.open_file_encodings,
                {
                    r"C:\logs\app.log": "utf-8",
                    r"C:\logs\legacy.log": "cp1252",
                },
            )

            # Non-dict value in JSON should fall back to default empty dict
            with open(cfg, "w", encoding="utf-8") as handle:
                handle.write('{"config_version": 3, "open_file_encodings": ["utf-8"]}')
            fallback = PreferencesManager.load_from_file(cfg)
            self.assertEqual(fallback.open_file_encodings, {})

    def test_highlight_presets_roundtrip_and_legacy_migration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = os.path.join(tmp, "prefs.json")
            prefs = AppPreferences()
            prefs.highlight_presets["Custom"] = [HighlightRule(pattern="CUSTOM_ERR", use_regex=True)]
            prefs.active_highlight_preset = "Custom"
            prefs.highlight_rules = list(prefs.highlight_presets["Custom"])
            PreferencesManager.save_to_file(prefs, cfg)

            loaded = PreferencesManager.load_from_file(cfg)
            self.assertEqual(loaded.active_highlight_preset, "Custom")
            self.assertIn("Custom", loaded.highlight_presets)
            self.assertEqual(loaded.highlight_presets["Custom"][0].pattern, "CUSTOM_ERR")
            self.assertTrue(loaded.highlight_presets["Custom"][0].use_regex)

            # Legacy config without highlight_presets preserves custom highlight_rules in Default
            with open(cfg, "w", encoding="utf-8") as handle:
                handle.write(
                    '{"config_version": 3, "highlight_rules": [{"pattern": "LEGACY_WARN"}]}'
                )
            legacy = PreferencesManager.load_from_file(cfg)
            self.assertEqual(legacy.active_highlight_preset, "Default")
            self.assertEqual(legacy.highlight_presets["Default"][0].pattern, "LEGACY_WARN")
            self.assertIn("Web / IIS", legacy.highlight_presets)

    def test_cli_parsing(self) -> None:
        opts = parse_args(
            [
                "--config",
                "my.json",
                "--tile-window-count",
                "2",
                "--tile-window-index",
                "1",
                "--window-position",
                "10,20,800,600",
                "--window-state",
                "maximized",
                "one.log",
                "two.log",
            ]
        )
        self.assertEqual(opts.config_path, "my.json")
        self.assertEqual(opts.tile_window_count, 2)
        self.assertEqual(opts.tile_window_index, 1)
        self.assertEqual(opts.window_position, (10, 20, 800, 600))
        self.assertEqual(opts.window_state, "maximized")
        self.assertEqual(opts.files, ["one.log", "two.log"])


class TestMainWindowSmoke(unittest.TestCase):
    def test_window_open_poll_and_close(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "live.log")
            cfg_path = os.path.join(tmp, "cfg.json")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("INFO startup\nERROR failed\n")

            root = tk.Tk()
            root.withdraw()
            cli = parse_args(["--config", cfg_path, log_path])
            app = MainWindow(root, cli)
            self.assertEqual(len(app.tabs), 1)
            self.assertEqual(app.tabs[0].line_count, 2)

            with open(log_path, "a", encoding="utf-8") as f:
                f.write("WARN retrying\n")
            app.tabs[0].poll_and_update()
            self.assertEqual(app.tabs[0].line_count, 3)

            app.close_all_tabs()
            self.assertEqual(len(app.tabs), 0)

            # Simulate dropping a file alongside a directory and a non-existent path
            dropped_log = os.path.join(tmp, "dropped.log")
            with open(dropped_log, "w", encoding="utf-8") as f:
                f.write("INFO dropped\n")
            app.open_dropped_files([tmp, os.path.join(tmp, "missing.log"), dropped_log])
            self.assertEqual(len(app.tabs), 1)
            self.assertEqual(app.tabs[0].file_path, os.path.abspath(dropped_log))

            app._on_close_app()

    @unittest.skipUnless(sys.platform == "win32", "Windows-only WM_DROPFILES test")
    def test_win32_wm_dropfiles_opens_file_without_crashing(self) -> None:
        from ctypes import wintypes

        with tempfile.TemporaryDirectory() as tmp:
            dropped_log = os.path.join(tmp, "wm_dropped.log")
            cfg_path = os.path.join(tmp, "cfg.json")
            with open(dropped_log, "w", encoding="utf-8") as f:
                f.write("INFO wm_dropfiles\n")

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path]))
            hwnd = app._drop_handler._hwnd
            self.assertIsNotNone(hwnd)

            file_bytes = (dropped_log + "\0\0").encode("utf-16-le")
            data = struct.pack("IiiII", 20, 0, 0, 0, 1) + file_bytes
            kernel32 = ctypes.windll.kernel32
            kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
            kernel32.GlobalAlloc.restype = ctypes.c_void_p
            kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
            kernel32.GlobalLock.restype = ctypes.c_void_p
            kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]

            hdrop = kernel32.GlobalAlloc(0x0042, len(data))
            ptr = kernel32.GlobalLock(hdrop)
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(hdrop)

            user32 = ctypes.windll.user32
            user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
            user32.PostMessageW(hwnd, 0x0233, hdrop, 0)

            root.after(250, app._on_close_app)
            root.mainloop()

            self.assertEqual(len(app.prefs.open_files), 1)
            self.assertEqual(app.prefs.open_files[0], os.path.abspath(dropped_log))

    def test_update_banner_show_and_dismiss(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "cfg.json")
            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path]))

            info = UpdateInfo(
                current_version="1.0.2",
                latest_version="1.0.3",
                update_available=True,
                release_url="https://github.com/ultronxcore-art/pulsetail/releases/tag/v1.0.3",
                download_url="https://github.com/ultronxcore-art/pulsetail/releases/download/v1.0.3/PulseTail.exe",
                release_notes="Added update checker.",
            )
            app._handle_update_result(silent=True, info=info, err=None)
            self.assertTrue(bool(app.update_banner.winfo_manager()))
            self.assertIn("v1.0.3", app.update_banner_label.cget("text"))

            app._dismiss_update_banner()
            self.assertFalse(bool(app.update_banner.winfo_manager()))
            app._on_close_app()

    def test_split_view_horizontal_vertical_focus_swap_and_close(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "cfg.json")
            log1 = os.path.join(tmp, "one.log")
            log2 = os.path.join(tmp, "two.log")
            log3 = os.path.join(tmp, "three.log")
            for p in (log1, log2, log3):
                with open(p, "w", encoding="utf-8") as f:
                    f.write(f"INFO {os.path.basename(p)}\n")

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, log1]))

            # Fewer than 2 tabs cannot enter split mode
            app.set_split_mode("horizontal")
            self.assertEqual(app.split_mode, "none")

            app.open_file(log2, activate=False)
            app.open_file(log3, activate=False)

            app.set_split_mode("horizontal")
            self.assertEqual(app.split_mode, "horizontal")
            self.assertEqual(app.split_indices, [0, 1])
            self.assertEqual(app.focused_pane, 0)
            self.assertEqual(len(app.split_paned.panes()), 2)
            self.assertEqual(app.tabs[0]._pane_header.winfo_manager(), "grid")
            self.assertIn("one.log", app.tabs[0]._pane_title_label.cget("text"))
            self.assertIn("two.log", app.tabs[1]._pane_title_label.cget("text"))
            self.assertEqual(app._visible_tab_indices, [0, 2])
            self.assertEqual(app._tab_pill_widgets[0][2].cget("text"), "Split: one.log | two.log")

            # Closing the combined split pill exits split mode and restores individual tabs
            app._close_tab_by_pill(app._tab_pills[0])
            self.assertEqual(app.split_mode, "none")
            self.assertEqual(len(app.tabs), 3)
            self.assertEqual(app._visible_tab_indices, [0, 1, 2])
            app.set_split_mode("horizontal")

            # Opening split dialog with a specific tab pre-selects it
            with mock.patch("pulsetail.ui.main_window.SplitViewDialog") as mock_dlg:
                app._open_split_dialog(primary_index=2)
                mock_dlg.assert_called_once()
                self.assertEqual(mock_dlg.call_args[0][2], 2)

            # Focus second pane by clicking it
            app._on_tab_focused(app.tabs[1])
            self.assertEqual(app.focused_pane, 1)
            self.assertEqual(app.active_index, 1)

            # Selecting tab 2 (outside the split pair) shows tab 2 full-width while preserving the pair
            app.select_tab(2)
            self.assertEqual(app.split_mode, "horizontal")
            self.assertEqual(app.active_index, 2)
            self.assertEqual(len(app.split_paned.panes()), 0)

            # Switching back to tab 0 restores the split view
            app.select_tab(0)
            self.assertEqual(len(app.split_paned.panes()), 2)

            # Opening split with non-adjacent tab (0 and 2) moves tab 2 next to tab 0
            app.set_split_mode("none")
            app.set_split_mode("horizontal", primary_index=0, secondary_index=2)
            self.assertEqual(app.split_indices, [0, 1])

            # Switch to vertical split and swap panes
            app.set_split_mode("vertical")
            self.assertEqual(app.split_mode, "vertical")
            self.assertEqual(str(app.split_paned.cget("orient")), "vertical")
            app.swap_split_panes()
            self.assertEqual(app.split_indices, [1, 0])
            self.assertEqual(app.focused_pane, 1)
            self.assertEqual(app.active_index, 0)

            # Closing down to 1 tab exits split mode cleanly
            app.close_tab(2)
            self.assertEqual(app.split_mode, "vertical")
            app.close_tab(1)
            self.assertEqual(app.split_mode, "none")
            self.assertEqual(len(app.split_paned.panes()), 0)
            app._on_close_app()

    def test_split_view_dialog_validation_and_apply(self) -> None:
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(lambda: root.destroy() if root.winfo_exists() else None)

        applied: list[tuple[int, int, str]] = []
        dlg = SplitViewDialog(
            root,
            ["1. web.log", "2. sql.log", "3. py.log"],
            0,
            1,
            get_palette("light"),
            lambda p, s, m: applied.append((p, s, m)),
        )
        self.addCleanup(lambda: dlg.destroy() if dlg.winfo_exists() else None)

        # Selecting the same tab in both panes is blocked
        dlg.pane2_combo.current(0)
        with mock.patch("pulsetail.ui.dialogs.messagebox.showwarning") as mock_warn:
            dlg._apply()
            mock_warn.assert_called_once()
        self.assertEqual(applied, [])

        # Selecting two distinct tabs applies layout
        dlg.pane2_combo.current(2)
        dlg.mode_var.set("vertical")
        dlg._apply()
        self.assertEqual(applied, [(0, 2, "vertical")])

    def test_search_and_filter_shortcuts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "search.log")
            cfg_path = os.path.join(tmp, "cfg.json")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("INFO one\nERROR two\nINFO three\nERROR four\n")

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, log_path]))
            tab = app._active_tab()
            self.assertIsNotNone(tab)
            assert tab is not None

            app._open_search(filter_mode=True)
            self.assertNotEqual(tab.search_bar.winfo_manager(), "")
            self.assertTrue(tab.search_bar.filter_var.get())

            tab.search_bar.query_var.set("ERROR")
            tab.search_bar._emit_now()
            self.assertIn("[Filtered: 2/4]", app.info_bar.cget("text"))

            app._open_search(filter_mode=False)
            self.assertFalse(tab.search_bar.filter_var.get())
            self.assertNotIn("[Filtered:", app.info_bar.cget("text"))
            self.assertEqual(tab._current_match_idx, 0)
            app._find_next()
            self.assertEqual(tab._current_match_idx, 1)
            app._find_prev()
            self.assertEqual(tab._current_match_idx, 0)

            app._open_search(filter_mode=True)
            self.assertIn("[Filtered: 2/4]", app.info_bar.cget("text"))

            tab.close_search_bar()
            self.assertEqual(tab.search_bar.winfo_manager(), "")
            self.assertNotIn("[Filtered:", app.info_bar.cget("text"))

            for seq in (
                "<Control-f>",
                "<Control-F>",
                "<Control-Shift-F>",
                "<Control-Shift-f>",
                "<F3>",
                "<Shift-F3>",
            ):
                self.assertTrue(bool(root.bind(seq)), f"Missing binding for {seq}")

            edit_menu = root.nametowidget(app.menubar.entrycget("Edit", "menu"))
            last_idx = edit_menu.index(tk.END)
            labels = [
                edit_menu.entrycget(i, "label")
                for i in range((last_idx if last_idx is not None else -1) + 1)
                if edit_menu.type(i) != "separator"
            ]
            for expected in ("Find...", "Filter...", "Find Next", "Find Previous"):
                self.assertIn(expected, labels)

            app.close_all_tabs()
            self.assertIsNone(app._active_tab())
            app._open_search()
            app._open_search(filter_mode=True)
            app._find_next()
            app._find_prev()
            app._on_close_app()

    def test_tab_shortcuts_clear_reload_and_encoding_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log1 = os.path.join(tmp, "one.log")
            log2 = os.path.join(tmp, "two.log")
            cfg_path = os.path.join(tmp, "cfg.json")
            with open(log1, "w", encoding="utf-8") as f:
                f.write("line1\nline2\n")
            with open(log2, "wb") as f:
                f.write("café\n".encode("cp1252"))

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, log1, log2]))

            expected_seqs = [
                "<Control-l>",
                "<Control-L>",
                "<F5>",
                "<Control-Tab>",
                "<Control-Shift-Tab>",
                "<Control-ISO_Left_Tab>",
            ] + [f"<Control-Key-{n}>" for n in range(1, 10)]
            for seq in expected_seqs:
                self.assertTrue(bool(root.bind(seq)), f"Missing binding for {seq}")

            edit_menu = root.nametowidget(app.menubar.entrycget("Edit", "menu"))
            edit_last = edit_menu.index(tk.END)
            edit_labels = [
                edit_menu.entrycget(i, "label")
                for i in range((edit_last if edit_last is not None else -1) + 1)
                if edit_menu.type(i) != "separator"
            ]
            self.assertIn("Clear View", edit_labels)

            view_menu = root.nametowidget(app.menubar.entrycget("View", "menu"))
            view_last = view_menu.index(tk.END)
            view_labels = [
                view_menu.entrycget(i, "label")
                for i in range((view_last if view_last is not None else -1) + 1)
                if view_menu.type(i) != "separator"
            ]
            self.assertIn("Reload", view_labels)

            # Tab cycling & number selection
            app.select_tab(0)
            self.assertEqual(app.active_index, 0)
            app._cycle_tab(1)
            self.assertEqual(app.active_index, 1)
            app._cycle_tab(1)
            self.assertEqual(app.active_index, 0)
            app._cycle_tab(-1)
            self.assertEqual(app.active_index, 1)
            app._select_tab_number(1)
            self.assertEqual(app.active_index, 0)
            app._select_tab_number(2)
            self.assertEqual(app.active_index, 1)
            app._select_tab_number(9)
            self.assertEqual(app.active_index, 1)

            # Clear View & Reload active tab
            app.select_tab(0)
            tab0 = app.tabs[0]
            self.assertIn("line1", tab0.text.get("1.0", tk.END))
            app._clear_active_view()
            self.assertEqual(tab0.text.get("1.0", "end-1c"), "")
            app._reload_active_tab()
            self.assertIn("line1", tab0.text.get("1.0", tk.END))

            # Copy Full Path
            app._copy_tab_path(0)
            self.assertEqual(root.clipboard_get(), tab0.file_path)

            # Tab context menu
            captured_menus = []
            with mock.patch.object(
                tk.Menu,
                "tk_popup",
                autospec=True,
                side_effect=lambda menu_self, _x, _y: captured_menus.append(menu_self),
            ):
                app.select_tab(1)
                app._show_tab_context_menu(mock.Mock(x_root=10, y_root=20), 0)
            self.assertEqual(app.active_index, 0)
            self.assertEqual(len(captured_menus), 1)
            ctx_menu = captured_menus[0]
            ctx_last = ctx_menu.index(tk.END)
            ctx_labels = [
                ctx_menu.entrycget(i, "label")
                for i in range((ctx_last if ctx_last is not None else -1) + 1)
                if ctx_menu.type(i) != "separator"
            ]
            self.assertEqual(
                ctx_labels,
                [
                    "Reload",
                    "Clear View",
                    "Copy Full Path",
                    "Copy File",
                    "Open Containing Folder",
                    "Move Left",
                    "Move Right",
                    "Assign Group",
                    "Open in Split View...",
                    "Close",
                    "Close Others",
                    "Close All",
                ],
            )
            with mock.patch("pulsetail.ui.log_view.copy_file_to_clipboard", return_value=True) as copy_file_mock:
                app._copy_tab_file(0)
                copy_file_mock.assert_called_once()
                self.assertEqual(copy_file_mock.call_args.args[0], tab0.file_path)

            # Open Containing Folder
            with mock.patch("pulsetail.ui.main_window.subprocess.Popen") as popen_mock:
                app._open_containing_folder(0)
                popen_mock.assert_called_once_with(
                    ["explorer", f"/select,{os.path.normpath(tab0.file_path)}"]
                )
                popen_mock.side_effect = OSError("boom")
                app._open_containing_folder(0)
                app._open_containing_folder(99)

            # Session encoding persistence
            app.select_tab(1)
            app._set_active_encoding("ansi")
            self.assertEqual(app.tabs[1].encoding, "ansi")
            app._on_close_app()

            root2 = tk.Tk()
            root2.withdraw()
            app2 = MainWindow(root2, parse_args(["--config", cfg_path]))
            self.assertEqual(len(app2.tabs), 2)
            self.assertEqual(app2.tabs[0].encoding, "utf-8")
            self.assertEqual(app2.tabs[1].encoding, "ansi")
            self.assertIn("café", app2.tabs[1].text.get("1.0", tk.END))
            app2._on_close_app()

    def test_startup_update_check_only_when_frozen_and_copy_feedback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "prefs.json")
            log_path = os.path.join(tmp, "app.log")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("line one\nline two\n")
            PreferencesManager.save_to_file(AppPreferences(check_updates_on_startup=True), cfg_path)

            # Unfrozen (running from source): no startup update check scheduled
            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, log_path]))
            self.assertIsNone(app._startup_update_job)

            # Copy feedback updates info_bar and restores back
            app.tabs[0].text.tag_add(tk.SEL, "1.0", "2.0")
            app._copy_active()
            self.assertEqual(app.info_bar.cget("text"), "Copied 1 line to clipboard")
            app._restore_info_bar()
            self.assertIn("app.log", app.info_bar.cget("text"))
            app._on_close_app()

            # Frozen build: startup update check IS scheduled
            root_frozen = tk.Tk()
            root_frozen.withdraw()
            with mock.patch.object(sys, "frozen", True, create=True):
                app_frozen = MainWindow(root_frozen, parse_args(["--config", cfg_path]))
                self.assertIsNotNone(app_frozen._startup_update_job)
                app_frozen._on_close_app()


class TestUpdater(unittest.TestCase):
    def test_version_parsing_and_comparison(self) -> None:
        self.assertEqual(parse_version("v1.0.2"), (1, 0, 2))
        self.assertEqual(parse_version("1.2.3-beta"), (1, 2, 3))
        self.assertTrue(is_newer_version("v1.0.3", "1.0.2"))
        self.assertTrue(is_newer_version("1.1.0", "1.0.9"))
        self.assertFalse(is_newer_version("v1.0.2", "1.0.2"))
        self.assertFalse(is_newer_version("1.0.1", "1.0.2"))

    def test_parse_release_payload(self) -> None:
        payload = {
            "tag_name": "v1.0.3",
            "html_url": "https://github.com/ultronxcore-art/pulsetail/releases/tag/v1.0.3",
            "body": "Release notes here",
            "assets": [
                {
                    "name": "PulseTail.exe",
                    "browser_download_url": "https://example.com/PulseTail.exe",
                }
            ],
        }
        info = parse_release_payload(payload, current_version="1.0.2")
        self.assertTrue(info.update_available)
        self.assertEqual(info.latest_version, "1.0.3")
        self.assertEqual(info.download_url, "https://example.com/PulseTail.exe")
        self.assertEqual(info.release_notes, "Release notes here")

    def test_windows_updater_script_uses_filepath_for_start_process(self) -> None:
        script = build_windows_updater_script(
            Path(r"C:\Apps\PulseTail\PulseTail.exe"),
            Path(r"C:\Temp\PulseTail_update_123.exe"),
            123,
        )
        self.assertIn("Start-Process -FilePath $targetExe", script)
        self.assertNotIn("Start-Process -LiteralPath", script)


class TestHighlightingDialog(unittest.TestCase):
    def _create_dialog(
        self,
        rules: list[HighlightRule],
        applied: list[list[HighlightRule]] | None = None,
    ) -> tuple[tk.Tk, HighlightingDialog]:
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        applied_store = applied if applied is not None else []
        dlg = HighlightingDialog(
            root,
            rules=rules,
            palette=DARK_THEME,
            on_apply=lambda updated: applied_store.append(updated),
        )
        return root, dlg

    def test_regex_checkbox_list_label_and_load_editor(self) -> None:
        rules = [
            HighlightRule(pattern=r"ERR_\d+", use_regex=True),
            HighlightRule(pattern="WARN", use_regex=False),
        ]
        _, dlg = self._create_dialog(rules)

        self.assertTrue(hasattr(dlg, "regex_var"))
        self.assertTrue(dlg.regex_var.get())
        self.assertIn("[regex]", dlg.listbox.get(0))
        self.assertNotIn("[regex]", dlg.listbox.get(1))

        # Check row layout: Regex=6, Enabled=7, Update Rule=8
        right = dlg.pattern_entry.master
        grid_rows = {
            w.cget("text"): w.grid_info().get("row")
            for w in right.winfo_children()
            if hasattr(w, "cget") and "text" in w.keys()
        }
        self.assertEqual(grid_rows.get("Regex"), 6)
        self.assertEqual(grid_rows.get("Enabled"), 7)
        self.assertEqual(grid_rows.get("Update Rule"), 8)

        # Selecting second rule updates regex_var to False
        dlg._load_editor(rules[1])
        self.assertFalse(dlg.regex_var.get())

    def test_commit_editor_validates_regex_and_saves_use_regex(self) -> None:
        rules = [HighlightRule(pattern="ERROR", use_regex=False)]
        _, dlg = self._create_dialog(rules)

        dlg.pattern_var.set(r"[unclosed")
        dlg.regex_var.set(True)
        with mock.patch.object(messagebox, "showerror") as mock_err:
            dlg._commit_editor()
            mock_err.assert_called_once()
            self.assertEqual(mock_err.call_args.args[0], "Invalid Regex")
            self.assertEqual(mock_err.call_args.kwargs.get("parent"), dlg)

        # Rule should remain unchanged when regex is invalid
        self.assertEqual(dlg.rules[0].pattern, "ERROR")
        self.assertFalse(dlg.rules[0].use_regex)

        # Valid regex saves cleanly
        dlg.pattern_var.set(r"ERR_\d+")
        with mock.patch.object(messagebox, "showerror") as mock_err:
            dlg._commit_editor()
            mock_err.assert_not_called()

        self.assertEqual(dlg.rules[0].pattern, r"ERR_\d+")
        self.assertTrue(dlg.rules[0].use_regex)
        self.assertIn("[regex]", dlg.listbox.get(0))

    def test_save_and_close_blocks_invalid_regex_and_applies_valid(self) -> None:
        applied: list[list[HighlightRule]] = []
        rules = [HighlightRule(pattern="ERROR", use_regex=False)]
        _, dlg = self._create_dialog(rules, applied=applied)

        dlg.pattern_var.set(r"[bad")
        dlg.regex_var.set(True)
        with mock.patch.object(messagebox, "showerror") as mock_err:
            dlg._save_and_close()
            mock_err.assert_called_once()

        self.assertEqual(applied, [])
        self.assertTrue(dlg.winfo_exists())

        dlg.pattern_var.set(r"ERROR_\d+")
        with mock.patch.object(messagebox, "showerror") as mock_err:
            dlg._save_and_close()
            mock_err.assert_not_called()

        self.assertEqual(len(applied), 1)
        self.assertTrue(applied[0][0].use_regex)
        self.assertEqual(applied[0][0].pattern, r"ERROR_\d+")

    def test_presets_switch_save_as_rename_and_delete(self) -> None:
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(lambda: root.destroy() if root.winfo_exists() else None)

        presets = {
            "Default": [HighlightRule(pattern="ERROR")],
            "SQL": [HighlightRule(pattern="DEADLOCK")],
        }
        applied_presets: list[tuple[dict[str, list[HighlightRule]], str]] = []
        dlg = HighlightingDialog(
            root,
            presets["Default"],
            get_palette("light"),
            lambda _rules: None,
            presets=presets,
            active_preset="Default",
            on_apply_presets=lambda p, a: applied_presets.append((p, a)),
        )
        self.addCleanup(lambda: dlg.destroy() if dlg.winfo_exists() else None)

        # Switch preset to SQL
        dlg.preset_var.set("SQL")
        dlg._on_preset_selected(mock.Mock())
        self.assertEqual(dlg.active_preset, "SQL")
        self.assertEqual(dlg.rules[0].pattern, "DEADLOCK")

        # New empty preset "Blank"
        with mock.patch("pulsetail.ui.dialogs.simpledialog.askstring", return_value="Blank"):
            dlg._new_preset()
        self.assertEqual(dlg.active_preset, "Blank")
        self.assertEqual(dlg.rules, [])

        # Save As "MySQL" from SQL preset
        dlg.preset_var.set("SQL")
        dlg._on_preset_selected(mock.Mock())
        with mock.patch("pulsetail.ui.dialogs.simpledialog.askstring", return_value="MySQL"):
            dlg._save_preset_as()
        self.assertEqual(dlg.active_preset, "MySQL")
        self.assertIn("MySQL", dlg.presets)
        self.assertEqual(dlg.rules[0].pattern, "DEADLOCK")

        # Rename "MySQL" -> "Postgres"
        with mock.patch("pulsetail.ui.dialogs.simpledialog.askstring", return_value="Postgres"):
            dlg._rename_preset()
        self.assertEqual(dlg.active_preset, "Postgres")
        self.assertNotIn("MySQL", dlg.presets)
        self.assertIn("Postgres", dlg.presets)

        # Delete "Postgres" -> falls back to remaining preset
        dlg._delete_preset()
        self.assertNotIn("Postgres", dlg.presets)

        dlg._save_and_close()
        self.assertEqual(len(applied_presets), 1)
        self.assertIn(applied_presets[0][1], applied_presets[0][0])


class TestSearchMatcher(unittest.TestCase):
    def test_literal_case_insensitive_and_sensitive(self) -> None:
        m_lit = compile_search_matcher(SearchQuery(text="err", case_sensitive=False, use_regex=False))
        self.assertTrue(m_lit.is_active)
        self.assertIsNone(m_lit.error)
        self.assertEqual(m_lit.find_spans("ERR: error"), [(0, 3), (5, 8)])
        self.assertTrue(m_lit.matches_line("ERR: error"))
        self.assertFalse(m_lit.matches_line("all good"))

        m_case = compile_search_matcher(SearchQuery(text="err", case_sensitive=True, use_regex=False))
        self.assertTrue(m_case.is_active)
        self.assertIsNone(m_case.error)
        self.assertEqual(m_case.find_spans("ERR: error"), [(5, 8)])
        self.assertTrue(m_case.matches_line("ERR: error"))
        self.assertFalse(m_case.matches_line("ERR ONLY"))

    def test_regex_spans_matches_and_zero_length_safety(self) -> None:
        m_re = compile_search_matcher(SearchQuery(text=r"\d{3}", case_sensitive=False, use_regex=True))
        self.assertTrue(m_re.is_active)
        self.assertIsNone(m_re.error)
        self.assertEqual(m_re.find_spans("code 404 and 500"), [(5, 8), (13, 16)])
        self.assertTrue(m_re.matches_line("code 404"))
        self.assertFalse(m_re.matches_line("no digits"))

        m_re_case = compile_search_matcher(SearchQuery(text=r"ERR", case_sensitive=True, use_regex=True))
        self.assertEqual(m_re_case.find_spans("err ERR"), [(4, 7)])
        self.assertFalse(m_re_case.matches_line("err"))

        # Zero-length matches must not produce empty spans or hang
        m_anchor = compile_search_matcher(SearchQuery(text=r"^", case_sensitive=False, use_regex=True))
        self.assertEqual(m_anchor.find_spans("hello"), [])
        m_star = compile_search_matcher(SearchQuery(text=r".*", case_sensitive=False, use_regex=True))
        self.assertEqual(m_star.find_spans(""), [])
        self.assertEqual(m_star.find_spans("abc"), [(0, 3)])

    def test_empty_query_and_invalid_regex(self) -> None:
        m_empty = compile_search_matcher(SearchQuery(text="", case_sensitive=False, use_regex=False))
        self.assertFalse(m_empty.is_active)
        self.assertIsNone(m_empty.error)
        self.assertEqual(m_empty.find_spans("anything"), [])
        self.assertFalse(m_empty.matches_line("anything"))

        m_bad = compile_search_matcher(SearchQuery(text=r"[bad", case_sensitive=False, use_regex=True))
        self.assertFalse(m_bad.is_active)
        self.assertIsNotNone(m_bad.error)
        self.assertEqual(m_bad.find_spans("anything"), [])
        self.assertFalse(m_bad.matches_line("anything"))


class TestSearchBar(unittest.TestCase):
    def _create_bar(self) -> tuple[tk.Tk, SearchBar, list[SearchQuery], list[str]]:
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        queries: list[SearchQuery] = []
        events: list[str] = []
        bar = SearchBar(
            root,
            on_query_change=lambda q: queries.append(q),
            on_next=lambda: events.append("next"),
            on_prev=lambda: events.append("prev"),
            on_close=lambda: events.append("close"),
            palette=DARK_THEME,
        )
        bar.pack(fill=tk.X)
        root.update_idletasks()
        return root, bar, queries, events

    def test_controls_and_get_query(self) -> None:
        _, bar, _, _ = self._create_bar()
        self.assertEqual(bar.get_query(), SearchQuery())

        texts = [
            w.cget("text")
            for w in bar.winfo_children()
            if hasattr(w, "cget") and "text" in w.keys()
        ]
        for expected in ("Find:", "Prev", "Next", "Aa", ".*", "Filter", "×"):
            self.assertIn(expected, texts)

        bar.query_var.set("timeout")
        bar.case_var.set(True)
        bar.regex_var.set(True)
        bar.filter_var.set(True)
        self.assertEqual(
            bar.get_query(),
            SearchQuery(text="timeout", case_sensitive=True, use_regex=True, filter_mode=True),
        )

    def test_debounce_and_key_bindings(self) -> None:
        root, bar, queries, events = self._create_bar()
        # Map off-screen so Windows Tk delivers synthetic key events to entry
        root.geometry("600x40+-2000+-2000")
        root.deiconify()
        root.update()
        bar.entry.focus_force()

        # Rapid edits coalesce into a single debounced callback after ~120ms
        bar.query_var.set("e")
        bar.query_var.set("err")
        self.assertEqual(queries, [])

        root.after(180, root.quit)
        root.mainloop()
        self.assertEqual(len(queries), 1)
        self.assertEqual(queries[0].text, "err")

        # Return when dirty flushes immediately then calls on_next; no extra debounced call
        queries.clear()
        bar.query_var.set("error")
        self.assertEqual(queries, [])
        bar.entry.event_generate("<Return>")
        root.update()
        self.assertEqual(queries, [SearchQuery(text="error")])
        self.assertEqual(events, ["next"])

        root.after(160, root.quit)
        root.mainloop()
        self.assertEqual(len(queries), 1)

        # Return when clean calls on_next without emitting duplicate query change
        bar.entry.event_generate("<Return>")
        root.update()
        self.assertEqual(len(queries), 1)
        self.assertEqual(events, ["next", "next"])

        # Shift-Return when dirty flushes then calls on_prev
        queries.clear()
        events.clear()
        bar.query_var.set("warn")
        bar.entry.event_generate("<Shift-Return>")
        root.update()
        self.assertEqual(queries, [SearchQuery(text="warn")])
        self.assertEqual(events, ["prev"])

        # Escape calls on_close
        bar.entry.event_generate("<Escape>")
        root.update()
        self.assertEqual(events, ["prev", "close"])

    def test_toggles_cancel_debounce_and_emit_immediately(self) -> None:
        root, bar, queries, _ = self._create_bar()
        bar.query_var.set("abc")
        self.assertEqual(queries, [])

        # Find checkbuttons by text and invoke them
        buttons = {
            w.cget("text"): w
            for w in bar.winfo_children()
            if hasattr(w, "cget") and "text" in w.keys()
        }
        buttons["Aa"].invoke()
        self.assertEqual(len(queries), 1)
        self.assertEqual(queries[0], SearchQuery(text="abc", case_sensitive=True))

        # Pending debounce must have been cancelled
        root.after(160, root.quit)
        root.mainloop()
        self.assertEqual(len(queries), 1)

        buttons[".*"].invoke()
        buttons["Filter"].invoke()
        self.assertEqual(len(queries), 3)
        self.assertEqual(
            queries[-1],
            SearchQuery(text="abc", case_sensitive=True, use_regex=True, filter_mode=True),
        )

    def test_focus_status_palette_and_reset_filter(self) -> None:
        root, bar, queries, _ = self._create_bar()
        bar.query_var.set("hello")
        # Flush initial trace debounce
        root.after(160, root.quit)
        root.mainloop()
        queries.clear()

        bar.focus_entry(enable_filter=True)
        self.assertTrue(bar.filter_var.get())
        self.assertEqual(queries, [SearchQuery(text="hello", filter_mode=True)])
        self.assertEqual(bar.entry.selection_get(), "hello")

        # Calling again with same filter state does not emit duplicate change
        bar.focus_entry(enable_filter=True)
        bar.focus_entry(enable_filter=None)
        self.assertEqual(len(queries), 1)

        # reset_filter sets filter_var to False cleanly without emitting callback
        bar.reset_filter()
        self.assertFalse(bar.filter_var.get())
        self.assertEqual(len(queries), 1)

        # Status and palette updates
        bar.set_status("2 of 5", is_error=False)
        self.assertEqual(bar.status_label.cget("text"), "2 of 5")
        self.assertEqual(bar.status_label.cget("fg"), DARK_THEME.fg_muted)

        bar.set_status("Invalid regex", is_error=True)
        self.assertEqual(bar.status_label.cget("text"), "Invalid regex")
        self.assertEqual(bar.status_label.cget("fg"), DARK_THEME.status_error)

        bar.apply_palette(LIGHT_THEME)
        self.assertEqual(bar.status_label.cget("bg"), LIGHT_THEME.bg_surface)
        self.assertEqual(bar.status_label.cget("fg"), LIGHT_THEME.status_error)

        bar.set_status("1 match", is_error=False)
        self.assertEqual(bar.status_label.cget("fg"), LIGHT_THEME.fg_muted)


class TestLogViewerSearchAndFilter(unittest.TestCase):
    def _create_tab(
        self,
        content: str,
        rules: list[HighlightRule] | None = None,
        prefs: AppPreferences | None = None,
    ) -> tuple[tk.Tk, LogViewerTab, str]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        log_path = os.path.join(tmp.name, "test.log")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(content)

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        tab = LogViewerTab(
            root,
            file_path=log_path,
            prefs=prefs or AppPreferences(),
            highlighter=HighlightEngine(rules or []),
            palette=DARK_THEME,
        )
        return root, tab, log_path

    def test_search_matches_and_navigation(self) -> None:
        _, tab, _ = self._create_tab("INFO ok\nERROR one\nWARN two\nerror three\n")
        tab.poll_and_update()

        tab.set_search_query(SearchQuery(text="error"))

        match_ranges = tab.text.tag_ranges("search_match")
        self.assertEqual(len(match_ranges), 4)
        self.assertEqual(
            [str(r) for r in match_ranges],
            ["2.0", "2.5", "4.0", "4.5"],
        )

        current_ranges = tab.text.tag_ranges("search_current")
        self.assertEqual([str(r) for r in current_ranges], ["2.0", "2.5"])
        self.assertEqual(tab.search_bar.status_label.cget("text"), "1 / 2")

        tab.find_next()
        self.assertEqual(
            [str(r) for r in tab.text.tag_ranges("search_current")],
            ["4.0", "4.5"],
        )
        self.assertEqual(tab.search_bar.status_label.cget("text"), "2 / 2")

        tab.find_next()
        self.assertEqual(
            [str(r) for r in tab.text.tag_ranges("search_current")],
            ["2.0", "2.5"],
        )
        self.assertEqual(tab.search_bar.status_label.cget("text"), "1 / 2")

        tab.find_prev()
        self.assertEqual(
            [str(r) for r in tab.text.tag_ranges("search_current")],
            ["4.0", "4.5"],
        )
        self.assertEqual(tab.search_bar.status_label.cget("text"), "2 / 2")

    def test_filter_mode_preserves_line_numbers_and_tails_live(self) -> None:
        _, tab, log_path = self._create_tab("INFO a\nERROR b\nINFO c\n")
        tab.poll_and_update()

        tab.set_search_query(SearchQuery(text="ERROR", filter_mode=True))
        self.assertTrue(tab.is_filtered)
        self.assertEqual(tab.total_line_count, 3)
        self.assertEqual(tab.visible_line_count, 1)
        self.assertEqual(tab.text.get("1.0", "end-1c").strip(), "ERROR b")
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["2"])

        with open(log_path, "a", encoding="utf-8") as f:
            f.write("INFO d\nERROR e\n")
        tab.poll_and_update()

        self.assertEqual(tab.total_line_count, 5)
        self.assertEqual(tab.visible_line_count, 2)
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["ERROR b", "ERROR e"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["2", "5"])

        tab.set_search_query(SearchQuery(text="ERROR", filter_mode=False))
        self.assertFalse(tab.is_filtered)
        self.assertEqual(tab.total_line_count, 5)
        self.assertEqual(tab.visible_line_count, 5)
        self.assertEqual(
            tab.text.get("1.0", "end-1c").splitlines(),
            ["INFO a", "ERROR b", "INFO c", "INFO d", "ERROR e"],
        )
        self.assertEqual(
            tab.gutter.get("1.0", "end-1c").splitlines(),
            ["1", "2", "3", "4", "5"],
        )

    def test_partial_lines_unfiltered_and_filtered(self) -> None:
        _, tab, log_path = self._create_tab("line 1\nERR")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 2)
        self.assertEqual(tab.visible_line_count, 2)
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["1", "2"])

        with open(log_path, "a", encoding="utf-8") as f:
            f.write("OR 2\nline 3")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 3)
        self.assertEqual(tab.visible_line_count, 3)
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["1", "2", "3"])

        with open(log_path, "a", encoding="utf-8") as f:
            f.write("\nERR")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 4)
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["1", "2", "3", "4"])

        # Now filter for ERROR while line 4 is incomplete ("ERR")
        tab.set_search_query(SearchQuery(text="ERROR", filter_mode=True))
        self.assertEqual(tab.visible_line_count, 1)
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["2"])
        self.assertEqual(tab.search_bar.status_label.cget("text"), "1 lines")

        # Completing line 4 to "ERROR 4\n" makes it match and appear with gutter "4"
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("OR 4\nINFO 5\n")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 5)
        self.assertEqual(tab.visible_line_count, 2)
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["ERROR 2", "ERROR 4"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["2", "4"])
        self.assertEqual(tab.search_bar.status_label.cget("text"), "2 lines")

    def test_open_close_search_bar_and_poll_stays_clear(self) -> None:
        _, tab, log_path = self._create_tab("INFO a\nERROR b\n")
        tab.poll_and_update()

        self.assertEqual(tab.search_bar.winfo_manager(), "")

        tab.open_search_bar(filter_mode=True)
        self.assertEqual(tab.search_bar.winfo_manager(), "grid")
        tab.search_bar.query_var.set("ERROR")
        tab.set_search_query(tab.search_bar.get_query())
        self.assertTrue(tab.is_filtered)
        self.assertEqual(tab.visible_line_count, 1)

        tab.close_search_bar()
        self.assertEqual(tab.search_bar.winfo_manager(), "")
        self.assertFalse(tab.is_filtered)
        self.assertEqual(tab.visible_line_count, 2)
        self.assertEqual(tab.text.tag_ranges("search_match"), ())
        self.assertEqual(tab.text.tag_ranges("search_current"), ())

        # Subsequent poll while closed must NOT re-apply search highlights or filter
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("ERROR c\n")
        tab.poll_and_update()
        self.assertEqual(tab.visible_line_count, 3)
        self.assertEqual(tab.text.tag_ranges("search_match"), ())
        self.assertEqual(tab.text.tag_ranges("search_current"), ())

        # Reopening restores highlights for existing query in search_bar
        tab.open_search_bar()
        self.assertEqual(len(tab.text.tag_ranges("search_match")), 4)
        self.assertEqual(tab.search_bar.status_label.cget("text"), "1 / 2")

    def test_tag_priority_status_follow_tail_and_keys(self) -> None:
        prefs = AppPreferences(
            follow_tail_auto_activate=True,
            follow_tail_deactivate=FollowDeactivateMode.ON_SELECT,
        )
        rules = [HighlightRule(pattern="ERROR", fg_color="#FF0000")]
        _, tab, _ = self._create_tab("ERROR one\nERROR two\n", rules=rules, prefs=prefs)
        tab.poll_and_update()
        tab.set_search_query(SearchQuery(text="ERROR"))

        # search_match and search_current must be raised above hl_0 even after rehighlight_all()
        tab.rehighlight_all()
        names = list(tab.text.tag_names())
        self.assertLess(names.index("hl_0"), names.index("search_match"))
        self.assertLess(names.index("search_match"), names.index("search_current"))

        # follow_tail pauses on find_next() / find_prev()
        self.assertTrue(tab.follow_tail)
        tab.find_next()
        self.assertFalse(tab.follow_tail)
        tab.set_follow_tail(True)
        self.assertTrue(tab.follow_tail)
        tab.find_prev()
        self.assertFalse(tab.follow_tail)

        # Status text for no matches and invalid regex
        tab.set_search_query(SearchQuery(text="NOT_FOUND"))
        self.assertEqual(tab.search_bar.status_label.cget("text"), "0 / 0")
        tab.set_search_query(SearchQuery(text="[unclosed", use_regex=True))
        self.assertEqual(tab.search_bar.status_label.cget("text"), "Invalid regex")

        # Ctrl+F and F3 passthrough in _on_key_press
        ctrl_f = mock.Mock(state=0x4, keysym="f")
        f3_evt = mock.Mock(state=0x0, keysym="F3")
        edit_evt = mock.Mock(state=0x0, keysym="a")
        self.assertIsNone(tab._on_key_press(ctrl_f))
        self.assertIsNone(tab._on_key_press(f3_evt))
        self.assertEqual(tab._on_key_press(edit_evt), "break")

    def test_clear_view_and_reload_file(self) -> None:
        state_changes: list[str] = []
        _, tab, log_path = self._create_tab("INFO one\nERROR two\n")
        tab.on_state_change = lambda: state_changes.append("changed")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 2)
        offset_before = tab.reader.offset
        self.assertGreater(offset_before, 0)

        # Clear view while search is active
        tab.set_search_query(SearchQuery(text="ERROR"))
        self.assertEqual(tab.search_bar.status_label.cget("text"), "1 / 1")

        state_changes.clear()
        tab.clear_view()
        self.assertEqual(tab.text.get("1.0", "end-1c"), "")
        self.assertEqual(tab.gutter.get("1.0", "end-1c"), "")
        self.assertEqual(tab.total_line_count, 0)
        self.assertEqual(tab.visible_line_count, 0)
        self.assertEqual(tab.text.tag_ranges("search_match"), ())
        self.assertEqual(tab.text.tag_ranges("search_current"), ())
        self.assertEqual(tab.search_bar.status_label.cget("text"), "0 / 0")
        self.assertEqual(tab.reader.offset, offset_before)
        self.assertEqual(state_changes, ["changed"])

        # Appending a new line shows only the new line
        with open(log_path, "a", encoding="utf-8") as f:
            f.write("INFO three\n")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 1)
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["INFO three"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["1"])

        # Clear view while filtered
        tab.set_search_query(SearchQuery(text="ERROR", filter_mode=True))
        state_changes.clear()
        tab.clear_view()
        self.assertEqual(tab.text.get("1.0", "end-1c"), "")
        self.assertEqual(tab.gutter.get("1.0", "end-1c"), "")
        self.assertEqual(tab.total_line_count, 0)
        self.assertEqual(tab.search_bar.status_label.cget("text"), "0 lines")
        self.assertEqual(state_changes, ["changed"])

        with open(log_path, "a", encoding="utf-8") as f:
            f.write("INFO four\nERROR five\n")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 2)
        self.assertEqual(tab.visible_line_count, 1)
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["ERROR five"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["2"])
        self.assertEqual(tab.search_bar.status_label.cget("text"), "1 lines")

        # Reload file restores all lines from disk
        tab.set_search_query(SearchQuery())
        state_changes.clear()
        tab.reload_file()
        self.assertEqual(tab.total_line_count, 5)
        self.assertEqual(
            tab.text.get("1.0", "end-1c").splitlines(),
            ["INFO one", "ERROR two", "INFO three", "INFO four", "ERROR five"],
        )
        self.assertEqual(state_changes, ["changed"])

        # _on_key_press passthrough for Ctrl+L, Ctrl+Tab, Ctrl+Shift+Tab, Ctrl+1..9, F5
        for evt in (
            mock.Mock(state=0x4, keysym="l"),
            mock.Mock(state=0x4, keysym="L"),
            mock.Mock(state=0x4, keysym="Tab"),
            mock.Mock(state=0x5, keysym="ISO_Left_Tab"),
            mock.Mock(state=0x0, keysym="F5"),
            *[mock.Mock(state=0x4, keysym=str(n)) for n in range(1, 10)],
        ):
            self.assertIsNone(tab._on_key_press(evt), f"Expected passthrough for {evt.keysym}")

        for blocked in (
            mock.Mock(state=0x0, keysym="l"),
            mock.Mock(state=0x0, keysym="Tab"),
            mock.Mock(state=0x0, keysym="1"),
        ):
            self.assertEqual(tab._on_key_press(blocked), "break")

    def test_text_context_menu_copy_and_select_all(self) -> None:
        prefs = AppPreferences(
            follow_tail_auto_activate=True,
            follow_tail_deactivate=FollowDeactivateMode.ON_SELECT,
        )
        root, tab, _ = self._create_tab("INFO one\nERROR two\nWARN three\n", prefs=prefs)
        self.assertTrue(bool(tab.text.bind("<Button-3>")))

        captured_menus: list[tk.Menu] = []
        with mock.patch.object(
            ThemedMenuPopup,
            "show",
            autospec=True,
            side_effect=lambda _popup_self, menu_self, _x, _y: captured_menus.append(menu_self),
        ):
            # Empty view: Copy and Select All disabled; Copy Full Path and Copy File enabled
            result = tab._show_context_menu(mock.Mock(x_root=10, y_root=20))
            self.assertEqual(result, "break")
            empty_menu = captured_menus[-1]
            self.assertEqual(empty_menu.entrycget(0, "label"), "Copy")
            self.assertEqual(empty_menu.entrycget(0, "state"), tk.DISABLED)
            self.assertEqual(empty_menu.entrycget(1, "label"), "Select All")
            self.assertEqual(empty_menu.entrycget(1, "state"), tk.DISABLED)
            self.assertEqual(empty_menu.type(2), "separator")
            self.assertEqual(empty_menu.entrycget(3, "label"), "Copy Full Path")
            self.assertEqual(empty_menu.entrycget(3, "state"), tk.NORMAL)
            self.assertEqual(empty_menu.entrycget(4, "label"), "Copy File")
            self.assertEqual(empty_menu.entrycget(4, "state"), tk.NORMAL)

            # Copy Full Path via text context menu
            empty_menu.invoke(3)
            self.assertEqual(root.clipboard_get(), tab.file_path)

            # Copy File via text context menu
            with mock.patch("pulsetail.ui.log_view.copy_file_to_clipboard", return_value=True) as copy_file_mock:
                empty_menu.invoke(4)
                copy_file_mock.assert_called_once()
                self.assertEqual(copy_file_mock.call_args.args[0], tab.file_path)

            # With content and no selection: Copy disabled, Select All enabled
            tab.poll_and_update()
            tab._show_context_menu(mock.Mock(x_root=10, y_root=20))
            no_sel_menu = captured_menus[-1]
            self.assertEqual(no_sel_menu.entrycget(0, "state"), tk.DISABLED)
            self.assertEqual(no_sel_menu.entrycget(1, "state"), tk.NORMAL)

            # With selected lines: selection preserved and Copy copies exact text
            tab.text.tag_add(tk.SEL, "1.0", "3.0")
            tab._show_context_menu(mock.Mock(x_root=15, y_root=25))
            sel_menu = captured_menus[-1]
            self.assertEqual(sel_menu.entrycget(0, "state"), tk.NORMAL)
            self.assertEqual(
                [str(r) for r in tab.text.tag_ranges(tk.SEL)],
                ["1.0", "3.0"],
            )
            sel_menu.invoke(0)
            self.assertEqual(root.clipboard_get(), "INFO one\nERROR two\n")

            # Select All via context menu selects all lines and disables follow_tail
            tab.text.tag_remove(tk.SEL, "1.0", tk.END)
            tab.set_follow_tail(True)
            tab._show_context_menu(mock.Mock(x_root=20, y_root=30))
            captured_menus[-1].invoke(1)
            self.assertFalse(tab.follow_tail)
            self.assertEqual(
                tab.text.get(tk.SEL_FIRST, tk.SEL_LAST),
                "INFO one\nERROR two\nWARN three\n",
            )

            tab._show_context_menu(mock.Mock(x_root=20, y_root=30))
            captured_menus[-1].invoke(0)
            self.assertEqual(root.clipboard_get(), "INFO one\nERROR two\nWARN three\n")

    def test_win_clipboard_dropfiles_payload_and_missing_file(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        sample_path = os.path.join(tmp.name, "example.log")
        with open(sample_path, "w", encoding="utf-8") as f:
            f.write("hello\n")

        payload = build_dropfiles_payload([sample_path])
        header_size = ctypes.sizeof(DROPFILES)
        p_files, pt_x, pt_y, f_nc, f_wide = struct.unpack("<IIiii", payload[:header_size])
        self.assertEqual(p_files, header_size)
        self.assertEqual((pt_x, pt_y, f_nc, f_wide), (0, 0, 0, 1))
        expected_tail = (os.path.normpath(os.path.abspath(sample_path)) + "\0\0").encode("utf-16-le")
        self.assertEqual(payload[header_size:], expected_tail)

        missing_path = os.path.join(tmp.name, "missing.log")
        self.assertFalse(copy_file_to_clipboard(missing_path))

        fake_kernel32 = mock.Mock()
        fake_kernel32.GlobalAlloc.return_value = 0x1000
        fake_kernel32.GlobalLock.return_value = 0x2000
        fake_user32 = mock.Mock()
        fake_user32.OpenClipboard.return_value = 1
        fake_user32.EmptyClipboard.return_value = 1
        fake_user32.SetClipboardData.return_value = 0x1000
        fake_windll = mock.Mock(kernel32=fake_kernel32, user32=fake_user32)

        with (
            mock.patch("pulsetail.ui.win_clipboard.sys.platform", "win32"),
            mock.patch.object(ctypes, "windll", fake_windll),
            mock.patch.object(ctypes, "memmove") as memmove_mock,
        ):
            self.assertTrue(copy_file_to_clipboard(sample_path, hwnd=42))
            fake_kernel32.GlobalAlloc.assert_called_once_with(0x0042, len(payload))
            fake_kernel32.GlobalLock.assert_called_once_with(0x1000)
            memmove_mock.assert_called_once_with(0x2000, payload, len(payload))
            fake_kernel32.GlobalUnlock.assert_called_once_with(0x1000)
            fake_user32.OpenClipboard.assert_called_once_with(42)
            fake_user32.EmptyClipboard.assert_called_once()
            fake_user32.SetClipboardData.assert_called_once_with(15, 0x1000)
            fake_kernel32.GlobalFree.assert_not_called()
            fake_user32.CloseClipboard.assert_called_once()

            # On SetClipboardData failure, allocated handle must be freed
            fake_kernel32.reset_mock()
            fake_user32.reset_mock()
            fake_user32.SetClipboardData.return_value = 0
            self.assertFalse(copy_file_to_clipboard(sample_path, hwnd=42))
            fake_kernel32.GlobalFree.assert_called_once_with(0x1000)
            fake_user32.CloseClipboard.assert_called_once()

    def test_selection_foreground_ctrl_a_and_copy_feedback(self) -> None:
        rules = [HighlightRule(pattern="ERROR", fg_color="#FF0000", bg_color="#330000")]
        _, tab, _ = self._create_tab("ERROR one\nINFO two\n", rules=rules)
        copied_messages: list[str] = []
        tab.on_copy = copied_messages.append
        tab.poll_and_update()

        self.assertEqual(tab.text.cget("selectforeground"), DARK_THEME.selection_fg)
        self.assertEqual(tab.text.tag_cget(tk.SEL, "foreground"), DARK_THEME.selection_fg)
        self.assertEqual(tab.text.tag_cget(tk.SEL, "background"), DARK_THEME.selection_bg)
        self.assertTrue(bool(tab.text.bind("<Control-a>")))
        self.assertTrue(bool(tab.text.bind("<Control-c>")))

        # Ctrl+A selects exact text without extra trailing newline and tk.SEL stays above hl_0
        self.assertEqual(tab._on_ctrl_a(mock.Mock()), "break")
        self.assertEqual(tab.text.get(tk.SEL_FIRST, tk.SEL_LAST), "ERROR one\nINFO two\n")
        tab.rehighlight_all()
        names = list(tab.text.tag_names())
        self.assertLess(names.index("hl_0"), names.index(tk.SEL))

        self.assertEqual(tab._on_ctrl_c(mock.Mock()), "break")
        tab.copy_file_path()
        with mock.patch("pulsetail.ui.log_view.copy_file_to_clipboard", return_value=True):
            self.assertTrue(tab.copy_file())

        self.assertEqual(
            copied_messages,
            [
                "Copied 2 lines to clipboard",
                "Copied full path to clipboard",
                "Copied file test.log to clipboard",
            ],
        )

    def test_max_lines_trimming_unfiltered_and_filtered(self) -> None:
        prefs = AppPreferences(max_lines=3)
        _, tab, log_path = self._create_tab(
            "L1\nERROR L2\nL3\nERROR L4\nL5\n",
            prefs=prefs,
        )
        tab.poll_and_update()

        self.assertEqual(tab.total_line_count, 3)
        self.assertEqual(tab.visible_line_count, 3)
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["L3", "ERROR L4", "L5"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["3", "4", "5"])

        with open(log_path, "a", encoding="utf-8") as f:
            f.write("L6\nERROR L7\n")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 3)
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["L5", "L6", "ERROR L7"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["5", "6", "7"])

        # Filtered mode retains original line numbers and trims dropped matches cleanly
        tab.set_search_query(SearchQuery(text="ERROR", filter_mode=True))
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["ERROR L7"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["7"])

        with open(log_path, "a", encoding="utf-8") as f:
            f.write("L8\nL9\nL10\n")
        tab.poll_and_update()
        self.assertEqual(tab.total_line_count, 3)
        self.assertEqual(tab.visible_line_count, 0)
        self.assertEqual(tab.text.get("1.0", "end-1c"), "")

        # Lowering max_lines via apply_preferences trims immediately
        tab.set_search_query(SearchQuery())
        tab.apply_preferences(AppPreferences(max_lines=2), DARK_THEME)
        self.assertEqual(tab.total_line_count, 2)
        self.assertEqual(tab.text.get("1.0", "end-1c").splitlines(), ["L9", "L10"])
        self.assertEqual(tab.gutter.get("1.0", "end-1c").splitlines(), ["9", "10"])


class TestThemeSystem(unittest.TestCase):
    def test_palette_resolution_and_highlight_adaptation(self) -> None:
        themes = get_available_themes()
        self.assertGreaterEqual(len(themes), 9)
        for expected in (
            LIGHT_THEME,
            DARK_THEME,
            CATPPUCCIN_MOCHA_THEME,
            CATPPUCCIN_LATTE_THEME,
            DRACULA_THEME,
            NORD_THEME,
            TOKYO_NIGHT_THEME,
            ONE_DARK_THEME,
            GRUVBOX_DARK_THEME,
        ):
            self.assertIn(expected, themes)
            self.assertIs(get_palette(expected.name), expected)
            self.assertIs(get_palette(expected.label), expected)

        self.assertIs(get_palette("catppuccin"), CATPPUCCIN_MOCHA_THEME)
        self.assertIs(get_palette("unknown-theme"), LIGHT_THEME)

        # Built-in default rules adapt to dark themes; custom rules stay intact
        self.assertEqual(
            resolve_highlight_colors("#800000", "#FFD2D2", DRACULA_THEME),
            (DRACULA_THEME.hl_error_fg, DRACULA_THEME.hl_error_bg),
        )
        self.assertEqual(
            resolve_highlight_colors("#055160", "#CFF4FC", CATPPUCCIN_MOCHA_THEME),
            (CATPPUCCIN_MOCHA_THEME.hl_info_fg, CATPPUCCIN_MOCHA_THEME.hl_info_bg),
        )
        self.assertEqual(
            resolve_highlight_colors("#123456", "#654321", DRACULA_THEME),
            ("#123456", "#654321"),
        )
        self.assertEqual(
            resolve_highlight_colors("#F8FAFC", "#7F1D1D", CATPPUCCIN_LATTE_THEME),
            (CATPPUCCIN_LATTE_THEME.hl_warn_fg, CATPPUCCIN_LATTE_THEME.hl_warn_bg),
        )
        self.assertEqual(
            resolve_highlight_colors("#F8FAFC", "#7F1D1D", TOKYO_NIGHT_THEME),
            (TOKYO_NIGHT_THEME.hl_warn_fg, TOKYO_NIGHT_THEME.hl_warn_bg),
        )

    def test_ttk_theme_application_and_options_dialog_layout(self) -> None:
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)

        for palette in get_available_themes():
            apply_ttk_theme(root, palette)
            style = ttk.Style(root)
            if palette.name != "light":
                self.assertEqual(style.theme_use(), "clam")
                self.assertIn(
                    ("readonly", palette.bg_editor),
                    style.map("TCombobox", "fieldbackground"),
                )
                self.assertIn(
                    ("readonly", palette.fg_primary),
                    style.map("TCombobox", "foreground"),
                )
                self.assertEqual(
                    style.lookup("TSpinbox", "fieldbackground"),
                    palette.bg_editor,
                )
                self.assertEqual(
                    style.lookup("Vertical.TScrollbar", "troughcolor"),
                    palette.bg_root,
                )
                self.assertEqual(
                    style.lookup("Surface.TCheckbutton", "background"),
                    palette.bg_surface,
                )

        # OptionsDialog fits requested height without clipping bottom buttons and saves theme slug
        applied: list[AppPreferences] = []
        apply_ttk_theme(root, CATPPUCCIN_MOCHA_THEME)
        dlg = OptionsDialog(
            root,
            AppPreferences(theme="catppuccin_mocha"),
            CATPPUCCIN_MOCHA_THEME,
            on_apply=applied.append,
        )
        self.assertEqual(dlg.theme_var.get(), "Catppuccin Mocha")
        dlg.update_idletasks()
        _, min_h = dlg.minsize()
        self.assertGreaterEqual(min_h, dlg.winfo_reqheight())

        dlg.theme_var.set("Dracula")
        dlg._apply()
        self.assertEqual(len(applied), 1)
        self.assertEqual(applied[0].theme, "dracula")

    def test_main_window_theme_menubar_and_full_line_highlighting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "sample.log")
            cfg_path = os.path.join(tmp, "prefs.json")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("ERROR failed\nINFO ok\n")
            PreferencesManager.save_to_file(
                AppPreferences(theme="catppuccin_mocha"),
                cfg_path,
            )

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, log_path]))
            try:
                self.assertEqual(app.palette, CATPPUCCIN_MOCHA_THEME)
                self.assertEqual(root.cget("menu"), "")
                self.assertEqual(app.custom_menubar.winfo_manager(), "pack")
                self.assertIn(app.follow_tool_btn.cget("style"), ("PillActive.TButton", "Tool.TButton"))
                self.assertEqual(app.update_banner.cget("bg"), CATPPUCCIN_MOCHA_THEME.banner_bg)

                for btn in app._menu_buttons:
                    menu = root.nametowidget(app.menubar.entrycget(btn.cget("text"), "menu"))
                    res = app._popup_custom_menu(btn, menu)
                    self.assertEqual(res, "break")
                    self.assertIsNotNone(app._active_popup)
                    assert app._active_popup is not None
                    self.assertEqual(app._active_popup.cget("bg"), CATPPUCCIN_MOCHA_THEME.border)
                    # Second click on same button toggles popup closed cleanly
                    app._popup_custom_menu(btn, menu)
                    self.assertIsNone(app._active_popup)

                # Highlight tag spans full line width (1.0 -> 2.0) and uses dark-adapted colors
                tab = app._active_tab()
                self.assertIsNotNone(tab)
                assert tab is not None
                self.assertEqual(
                    [str(r) for r in tab.text.tag_ranges("hl_0")],
                    ["1.0", "2.0"],
                )
                self.assertEqual(
                    tab.text.tag_cget("hl_0", "background"),
                    CATPPUCCIN_MOCHA_THEME.hl_error_bg,
                )

                # Right-click context menus in text and tab strip use borderless themed popup
                tab._show_context_menu(mock.Mock(x_root=40, y_root=50))
                self.assertIsNotNone(tab._popup_menu.active_popup)
                assert tab._popup_menu.active_popup is not None
                self.assertEqual(tab._popup_menu.active_popup.cget("bg"), CATPPUCCIN_MOCHA_THEME.border)
                tab._popup_menu.close()

                app._show_tab_context_menu(mock.Mock(x_root=40, y_root=50), 0)
                self.assertIsNotNone(app._menu_popup.active_popup)
                assert app._menu_popup.active_popup is not None
                self.assertEqual(app._menu_popup.active_popup.cget("bg"), CATPPUCCIN_MOCHA_THEME.border)
                app._menu_popup.close()

                # Switching back to light restores native menubar
                app.prefs.theme = "light"
                app._apply_palette_and_preferences()
                self.assertEqual(app.palette, LIGHT_THEME)
                self.assertEqual(app.custom_menubar.winfo_manager(), "")
                self.assertTrue(bool(root.cget("menu")))
                self.assertEqual(
                    tab.text.tag_cget("hl_0", "background"),
                    "#FFD2D2",
                )
            finally:
                app._on_close_app()

    def test_tab_reordering_move_and_drag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "pulsetail.json")
            log1 = os.path.join(tmp, "a.log")
            log2 = os.path.join(tmp, "b.log")
            log3 = os.path.join(tmp, "c.log")
            for p in (log1, log2, log3):
                with open(p, "w", encoding="utf-8") as f:
                    f.write("line\n")

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, log1, log2, log3]))
            try:
                self.assertTrue(bool(root.bind("<Control-Shift-Prior>")))
                self.assertTrue(bool(root.bind("<Control-Shift-Next>")))
                self.assertTrue(bool(root.bind("<Control-Shift-Left>")))
                self.assertTrue(bool(root.bind("<Control-Shift-Right>")))

                app.select_tab(0)
                self.assertEqual([os.path.basename(t.file_path) for t in app.tabs], ["a.log", "b.log", "c.log"])
                self.assertEqual(app.active_index, 0)

                # Move active tab right: 0 -> 2
                self.assertTrue(app.move_tab(0, 2))
                self.assertEqual([os.path.basename(t.file_path) for t in app.tabs], ["b.log", "c.log", "a.log"])
                self.assertEqual(app.active_index, 2)

                # Move non-active tab across active tab: 0 -> 2 (active shifts 2 -> 1)
                self.assertTrue(app.move_tab(0, 2))
                self.assertEqual([os.path.basename(t.file_path) for t in app.tabs], ["c.log", "a.log", "b.log"])
                self.assertEqual(app.active_index, 1)

                # Keyboard helper moves active tab left/right
                app._move_active_tab(-1)
                self.assertEqual([os.path.basename(t.file_path) for t in app.tabs], ["a.log", "c.log", "b.log"])
                self.assertEqual(app.active_index, 0)
                app._move_active_tab(-1)  # no-op at boundary
                self.assertEqual(app.active_index, 0)

                # Invalid/no-op moves return False
                self.assertFalse(app.move_tab(0, 0))
                self.assertFalse(app.move_tab(-1, 1))
                self.assertFalse(app.move_tab(0, 99))

                # Simulated drag of tab 0 past tab 1 midpoint
                root.update_idletasks()
                p0, p1, p2 = app._tab_pills
                with mock.patch.object(p0, "winfo_rootx", return_value=0), \
                     mock.patch.object(p0, "winfo_width", return_value=80), \
                     mock.patch.object(p1, "winfo_rootx", return_value=80), \
                     mock.patch.object(p1, "winfo_width", return_value=100), \
                     mock.patch.object(p2, "winfo_rootx", return_value=180), \
                     mock.patch.object(p2, "winfo_width", return_value=100):
                    app._on_tab_press(mock.Mock(x_root=20), 0)
                    self.assertEqual(p0.cget("bg"), app.palette.selection_bg)
                    self.assertEqual(p0.cget("highlightbackground"), app.palette.accent)
                    app._on_tab_drag(mock.Mock(x_root=150))
                    self.assertEqual(p0.cget("cursor"), "fleur")
                    app._on_tab_release(mock.Mock(x_root=150))

                self.assertEqual([os.path.basename(t.file_path) for t in app.tabs], ["c.log", "a.log", "b.log"])
                self.assertEqual(app.active_index, 1)
                self.assertIsNone(app._drag_tab_index)
                self.assertFalse(app._dragging_tab)

                # Context menu has Move Left / Move Right
                with mock.patch.object(tk.Menu, "tk_popup"):
                    app._show_tab_context_menu(mock.Mock(x_root=40, y_root=50), 0)
                menu = app._tab_context_menu
                assert menu is not None
                last = menu.index(tk.END)
                labels = [
                    menu.entrycget(i, "label")
                    for i in range((last if last is not None else -1) + 1)
                    if menu.type(i) != "separator"
                ]
                self.assertIn("Move Left", labels)
                self.assertIn("Move Right", labels)
                left_idx = next(i for i in range(last + 1) if menu.type(i) != "separator" and menu.entrycget(i, "label") == "Move Left")
                right_idx = next(i for i in range(last + 1) if menu.type(i) != "separator" and menu.entrycget(i, "label") == "Move Right")
                self.assertEqual(menu.entrycget(left_idx, "state"), tk.DISABLED)
                self.assertEqual(menu.entrycget(right_idx, "state"), tk.NORMAL)
                app._menu_popup.close()
            finally:
                app._on_close_app()

    def test_tab_hover_tooltip_and_middle_click_close(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "pulsetail.json")
            log1 = os.path.join(tmp, "first.log")
            log2 = os.path.join(tmp, "second.log")
            for p in (log1, log2):
                with open(p, "w", encoding="utf-8") as f:
                    f.write("line\n")

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, log1, log2]))
            try:
                app.select_tab(0)
                p1 = app._tab_pills[1]
                close_lbl = app._tab_pill_widgets[1][3]

                # Hover highlights inactive tab
                app._on_tab_enter(p1)
                self.assertEqual(app._hovered_tab_index, 1)
                self.assertEqual(p1.cget("bg"), app.palette.bg_elevated)

                # Close button hover highlights in error/selection colors and restores on leave
                app._on_close_enter(close_lbl)
                self.assertEqual(close_lbl.cget("fg"), app.palette.status_error)
                self.assertEqual(close_lbl.cget("bg"), app.palette.selection_bg)
                app._on_close_leave(p1, close_lbl)
                self.assertEqual(close_lbl.cget("fg"), app.palette.fg_muted)

                # Tooltip shows full file path and hides cleanly
                app._show_tab_tooltip(p1)
                self.assertIsNotNone(app._tab_tooltip_win)
                app._hide_tab_tooltip()
                self.assertIsNone(app._tab_tooltip_win)

                # Middle-click closes tab
                self.assertTrue(bool(p1.bind("<Button-2>")))
                app._close_tab_by_pill(p1)
                self.assertEqual(len(app.tabs), 1)
                self.assertEqual(os.path.basename(app.tabs[0].file_path), "first.log")
            finally:
                app._on_close_app()


class TestTabGroupsAndQuickSwitcher(unittest.TestCase):
    def test_tab_groups_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "prefs.json")
            prefs = AppPreferences()
            prefs.tab_groups = {"Monitor": "#3B82F6", "ERP": "#10B981"}
            prefs.file_groups = {"C:/logs/erp.log": "ERP"}
            prefs.active_tab_group = "ERP"
            PreferencesManager.save_to_file(prefs, cfg_path)

            loaded = PreferencesManager.load_from_file(cfg_path)
            self.assertEqual(loaded.tab_groups, {"Monitor": "#3B82F6", "ERP": "#10B981"})
            self.assertEqual(loaded.file_groups, {"C:/logs/erp.log": "ERP"})
            self.assertEqual(loaded.active_tab_group, "ERP")

    def test_group_filtering_and_quick_switcher(self) -> None:
        from pulsetail.ui.dialogs import QuickTabSwitcherDialog

        with tempfile.TemporaryDirectory() as tmp:
            mon = os.path.join(tmp, "monitor.log")
            erp1 = os.path.join(tmp, "erp_1.log")
            erp2 = os.path.join(tmp, "erp_2.log")
            cfg_path = os.path.join(tmp, "cfg.json")
            for path in (mon, erp1, erp2):
                with open(path, "w", encoding="utf-8") as f:
                    f.write("ok\n")

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path, mon, erp1, erp2]))
            try:
                self.assertTrue(bool(root.bind("<Control-p>")))
                app.prefs.tab_groups["Monitor"] = "#3B82F6"
                app.prefs.tab_groups["ERP"] = "#10B981"
                app._assign_tab_group(0, "Monitor")
                app._assign_tab_group(1, "ERP")
                app._assign_tab_group(2, "ERP")

                self.assertTrue(app._should_show_group_strip())
                self.assertEqual(app._visible_tab_indices, [0, 1, 2])

                # Filter to ERP group: only tabs 1 and 2 are visible, active tab switches to 1
                app.select_tab(0)
                app._set_active_group_filter("ERP")
                self.assertEqual(app._visible_tab_indices, [1, 2])
                self.assertEqual(len(app._tab_pills), 2)
                self.assertEqual(app.active_index, 1)

                # Cycling stays within the filtered group
                app._cycle_tab(1)
                self.assertEqual(app.active_index, 2)
                app._cycle_tab(1)
                self.assertEqual(app.active_index, 1)

                # QuickTabSwitcherDialog filters by group or filename and selects target
                picked: list[int] = []
                items = [
                    (i, os.path.basename(t.file_path), t.file_path, app._get_tab_group(t))
                    for i, t in enumerate(app.tabs)
                ]
                dlg = QuickTabSwitcherDialog(
                    root,
                    app.palette,
                    items,
                    app.active_index,
                    on_select=picked.append,
                )
                dlg._query_var.set("monitor")
                root.update_idletasks()
                self.assertEqual(dlg._filtered_indices, [0])
                dlg._confirm()
                self.assertEqual(picked, [0])

                # All pill is present and drag-drop onto a group pill reassigns the tab
                group_labels = [
                    pill.cget("text")
                    for pill in app.group_strip.winfo_children()
                    if hasattr(pill, "cget") and "text" in pill.keys()
                ]
                self.assertTrue(any(lbl.startswith("All (") for lbl in group_labels))

                app._set_active_group_filter("")
                app._drag_tab_index = 0
                app._dragging_tab = True
                app._drop_target_group = "Qtrack"
                app._on_tab_release(mock.Mock())
                self.assertEqual(app._get_tab_group(app.tabs[0]), "Qtrack")
            finally:
                app._on_close_app()


class TestModernClassicPro(unittest.TestCase):
    def test_status_bar_severity_counts_and_empty_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "cfg.json")
            log_path = os.path.join(tmp, "sev.log")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("INFO start\nWARN low disk\nERROR boom\nFATAL crash\n")

            root = tk.Tk()
            root.withdraw()
            app = MainWindow(root, parse_args(["--config", cfg_path]))
            try:
                # Empty state renders brand title & open button
                self.assertEqual(app.live_badge.cget("text"), "● IDLE")
                app.open_file(log_path, activate=True)
                tab = app.tabs[0]
                self.assertEqual(tab.error_count, 2)
                self.assertEqual(tab.warn_count, 1)
                self.assertEqual(app.sb_err_badge.cget("text"), "ERR 2")
                self.assertEqual(app.sb_warn_badge.cget("text"), "WARN 1")
                self.assertEqual(app.live_badge.cget("text"), "● LIVE")

                # Pause toggles LIVE/PAUSED badge (toolbar keeps only Follow)
                app._toggle_pause()
                self.assertTrue(tab.paused)
                self.assertEqual(app.live_badge.cget("text"), "⏸ PAUSED")
                self.assertFalse(hasattr(app, "pause_tool_btn"))
                self.assertFalse(hasattr(app, "enc_combo"))

                # Middle truncation keeps full path in _info_bar_full_text
                short = app._truncate_middle("C:\\very\\long\\path\\to\\server\\application.log", 24)
                self.assertIn("…", short)
                self.assertLessEqual(len(short), 24)
                self.assertTrue(short.endswith(".log"))

                # No duplicate text on icon-only line-number button
                self.assertEqual(app.sb_line_btn.cget("text"), "")

                # Hover contrast stays readable after switching Dark -> Light
                app._select_theme("tokyo_night")
                app._select_theme("light")
                self.assertEqual(app.sb_enc_btn._fg_hover.lower(), "#111827")
                self.assertEqual(app.sb_theme_btn._fg_hover.lower(), "#111827")

                # Toggle wrap, line numbers, encoding cycle, and severity filter
                app._toggle_wrap()
                self.assertGreater(app.prefs.wrap_column, 0)
                app._toggle_line_numbers()
                self.assertFalse(app.prefs.show_line_markers)
                app._cycle_encoding()
                self.assertEqual(tab.encoding, "ansi")
                app._filter_severity("ERROR")
                self.assertTrue(tab.is_filtered)
                self.assertEqual(tab.visible_line_count, 2)
            finally:
                app._on_close_app()

    def test_context_menu_search_selection_and_live_preview(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "ctx.log")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("alpha token\nbeta value\nalpha again\n")
            root = tk.Tk()
            root.withdraw()
            self.addCleanup(root.destroy)

            tab = LogViewerTab(
                root,
                log_path,
                AppPreferences(),
                HighlightEngine(AppPreferences().highlight_rules),
                DARK_THEME,
            )
            tab.poll_and_update()
            tab.text.tag_add(tk.SEL, "1.0", "1.5")
            tab.search_selection(filter_mode=True)
            self.assertTrue(tab.is_filtered)
            self.assertEqual(tab.search_bar.query_var.get(), "alpha")
            self.assertEqual(tab.visible_line_count, 2)

            dlg = HighlightingDialog(
                root,
                rules=[HighlightRule(pattern="ERROR", fg_color="#FF0000", bg_color="#110000")],
                palette=DARK_THEME,
                on_apply=lambda _r: None,
            )
            self.assertIn("ERROR", dlg.preview_label.cget("text"))
            dlg.pattern_var.set("TIMEOUT")
            self.assertIn("TIMEOUT", dlg.preview_label.cget("text"))
            dlg.destroy()


if __name__ == "__main__":
    unittest.main()
