# Session Encoding, Clear View, Tab Context Menu, and Shortcuts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `Clear View` (`Ctrl+L`), `Reload` (`F5`), a richer tab context menu (`Copy Full Path`, `Open Containing Folder`), tab navigation shortcuts (`Ctrl+Tab`, `Ctrl+Shift+Tab`, `Ctrl+1..9`), and per-tab encoding persistence.

**Architecture:** `LogFileReader.reset()` enables clean reload without duplicating encoding state. `LogViewerTab` adds `clear_view()` and `reload_file()` while preserving `_raw_lines` consistency. `AppPreferences` stores `open_file_encodings`, and `MainWindow` wires menus, shortcuts, context menu actions, and session restore.

**Tech Stack:** Python 3.12+, Tkinter / ttk, `subprocess` (Windows Explorer), `unittest`

---

### Task 1: Add `open_file_encodings` to `AppPreferences` and `PreferencesManager`

**Files:**
- Modify: `pulsetail/models.py`
- Modify: `pulsetail/preferences.py`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write failing test** `test_open_file_encodings_roundtrip_and_default` in `TestPreferencesAndCli` (`tests/test_pulsetail.py`).
- [ ] **Step 2: Run test to verify it fails.**
- [ ] **Step 3: Implement** `open_file_encodings: Dict[str, str] = field(default_factory=dict)` in `pulsetail/models.py` and deserialize in `pulsetail/preferences.py`.
- [ ] **Step 4: Run tests to verify pass.**

---

### Task 2: Add `LogFileReader.reset()`, `LogViewerTab.clear_view()`, and `LogViewerTab.reload_file()`

**Files:**
- Modify: `pulsetail/tailer.py`
- Modify: `pulsetail/ui/log_view.py`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write failing test** `test_clear_view_and_reload_file` in `tests/test_pulsetail.py`:
  - Opens a temp log file, polls initial lines, calls `clear_view()`, verifies `text` and `gutter` and `_raw_lines` are empty (`total_line_count == 0`), appends a new line to disk, calls `poll_and_update()`, verifies only the new line appears.
  - Calls `reload_file()`, verifies all lines from disk are reloaded.
- [ ] **Step 2: Run test to verify it fails.**
- [ ] **Step 3: Implement** `LogFileReader.reset()`, `LogViewerTab.clear_view()`, `LogViewerTab.reload_file()`, and `_on_key_press` passthrough for `Ctrl+L`, `Ctrl+Tab`, `Ctrl+1..9`, `F5`.
- [ ] **Step 4: Run tests to verify pass.**

---

### Task 3: Wire Context Menu, Shortcuts, Menus, and Session Encoding in `MainWindow`

**Files:**
- Modify: `pulsetail/ui/main_window.py`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write failing tests** in `TestMainWindowSmoke` (`tests/test_pulsetail.py`):
  - `test_tab_shortcuts_clear_reload_and_encoding_session`: verifies `<Control-l>`, `<F5>`, `<Control-Tab>`, `<Control-1>`..`<Control-9>` bindings, `Edit -> Clear View` and `View -> Reload` menu items, `_cycle_tab` and `select_tab` behavior, `_copy_tab_path`, and saving/restoring `open_file_encodings` across `MainWindow` close & reopen.
- [ ] **Step 2: Run test to verify it fails.**
- [ ] **Step 3: Implement** in `pulsetail/ui/main_window.py`:
  - `Edit -> Clear View` (`Ctrl+L`), `View -> Reload` (`F5`)
  - Tab context menu items: `Reload`, `Clear View`, `Copy Full Path`, `Open Containing Folder`
  - Shortcuts: `<Control-l>`, `<Control-L>`, `<F5>`, `<Control-Tab>`, `<Control-Shift-Tab>`, `<Control-ISO_Left_Tab>`, `<Control-Key-1>`..`<Control-Key-9>`
  - `open_file_encodings` capture in `_capture_session_state()` and restore in `open_file()`
- [ ] **Step 4: Run full test suite** `python -m unittest discover -s tests -v`.
