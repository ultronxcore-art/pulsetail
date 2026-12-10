"""Automated unit and integration tests for PulseTail."""

from __future__ import annotations

import ctypes
import os
import struct
import sys
import tempfile
import tkinter as tk
from tkinter import messagebox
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
from pulsetail.ui.dialogs import HighlightingDialog
from pulsetail.ui.main_window import MainWindow
from pulsetail.ui.theme import DARK_THEME
from pulsetail.updater import UpdateInfo, is_newer_version, parse_release_payload, parse_version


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


if __name__ == "__main__":
    unittest.main()
