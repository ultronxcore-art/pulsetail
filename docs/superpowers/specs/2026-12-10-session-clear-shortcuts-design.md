# Session Encoding, Clear View, Tab Context Menu, and Shortcuts Design

Date: 2026-12-10

## Overview

Enhance daily productivity and session continuity in PulseTail:
1. **Clear View (`Ctrl+L`) and Reload (`F5`)** on `LogViewerTab`.
2. **Richer Tab Context Menu** (`Reload`, `Clear View`, `Copy Full Path`, `Open Containing Folder`).
3. **Tab Navigation Shortcuts** (`Ctrl+Tab`, `Ctrl+Shift+Tab`, `Ctrl+1`..`Ctrl+9`).
4. **Per-Tab Encoding Persistence** in `AppPreferences.open_file_encodings`.

---

## 1. Clear View & Reload (`LogViewerTab` + `LogFileReader`)

* `pulsetail/tailer.py`: Add `LogFileReader.reset() -> None` to set `self.offset = 0` and `self._initialized = False`.
* `pulsetail/ui/log_view.py`:
  * `clear_view() -> None`: Clears `self.text`, `self.gutter`, `self._raw_lines`, `self._trailing_incomplete`, `self.line_count`, search match positions/tags, and updates search status (`0 / 0` or `0 lines` if active). Does not touch the file on disk or change `self.reader.offset`; subsequent `poll_and_update()` calls append new lines as normal (respecting active filter). Invokes `on_state_change` if set.
  * `reload_file() -> None`: Calls `self.reader.reset()` and `self.poll_and_update()`, then invokes `on_state_change` if set.
  * Update `_on_key_press` to pass through `Ctrl+L`, `Ctrl+Tab`, `Ctrl+1..9`, and `F5`.

---

## 2. Tab Context Menu & MainWindow Actions

* `pulsetail/ui/main_window.py`:
  * Menus: Add `Edit -> Clear View` (`Ctrl+L`) and `View -> Reload` (`F5`).
  * Tab context menu (`_show_tab_context_menu`):
    * `Reload` (`F5`)
    * `Clear View` (`Ctrl+L`)
    * Separator
    * `Copy Full Path` (copies `tab.file_path` to clipboard)
    * `Open Containing Folder` (launches `explorer /select,<path>` on Windows)
    * Separator
    * Existing `Close`, `Close Others`, `Close All`.

---

## 3. Tab Navigation Shortcuts

* `pulsetail/ui/main_window.py` (`_bind_shortcuts`):
  * `<Control-l>`, `<Control-L>` -> `_clear_active_view()`
  * `<F5>` -> `_reload_active_tab()`
  * `<Control-Tab>` -> `_cycle_tab(1)` (returns `"break"` so Tk doesn't insert/move focus)
  * `<Control-Shift-Tab>`, `<Control-ISO_Left_Tab>` -> `_cycle_tab(-1)` (returns `"break"`)
  * `<Control-Key-1>` .. `<Control-Key-9>` -> `select_tab(idx)` if `idx < len(self.tabs)` (returns `"break"`)

---

## 4. Per-Tab Encoding Persistence

* `pulsetail/models.py`: Add `open_file_encodings: Dict[str, str] = field(default_factory=dict)` to `AppPreferences`.
* `pulsetail/preferences.py`: Deserialize `open_file_encodings` safely (`{str(k): str(v) ...}`) with `{}` default when absent.
* `pulsetail/ui/main_window.py`:
  * `_capture_session_state()`: Save `self.prefs.open_file_encodings = {tab.file_path: tab.encoding for tab in self.tabs}`.
  * `open_file(path, activate=True, encoding=None)`: Optional `encoding` parameter; when `None`, look up `self.prefs.open_file_encodings.get(abs_path)` and apply `tab.set_encoding(enc)` if valid (`utf-8`, `ansi`, `ascii`).
