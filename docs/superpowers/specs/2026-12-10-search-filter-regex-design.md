# Search, Line Filtering, and Regex Highlighting Design

Date: 2026-12-10

## Overview

Add three cohesive search and filtering capabilities to PulseTail:
1. **Regex support in highlighting rules** (`HighlightRule.use_regex`).
2. **Unified inline Search & Filter bar** per `LogViewerTab` (`Ctrl+F` to search, `Filter` toggle to hide non-matching lines in real time).
3. **In-memory raw line buffer** in `LogViewerTab` so live tailing works seamlessly while filtered and original line numbers are preserved in the gutter.

---

## 1. Regex Support in Highlighting Rules

### Data Model & Persistence
* `pulsetail/models.py`: Add `use_regex: bool = False` to `HighlightRule`.
* `pulsetail/preferences.py`: Serialize and deserialize `use_regex` in both JSON and Windows Registry stores, defaulting to `False` when absent for backward compatibility with existing configs.

### Highlighting Engine
* `pulsetail/highlighter.py`:
  * Pre-compile regex patterns when `set_rules()` / `__init__()` is called (using `re.IGNORECASE` when `rule.ignore_case` is `True`).
  * If `rule.pattern` is an invalid regex when `rule.use_regex` is `True`, store `None` for the compiled pattern so `match_line()` safely treats it as non-matching without raising during live tailing.
  * `invert_match` applies identically to both literal substring and regex matches.
  * Provide a helper `validate_regex(pattern: str) -> Optional[str]` (returns error message or `None`) for UI validation.

### Highlighting Dialog
* `pulsetail/ui/dialogs.py`:
  * Add a `Regex` checkbutton next to `Ignore Case` and `Invert Match`.
  * Show `[regex]` suffix in the rule list display when `rule.use_regex` is `True`.
  * Validate regex on `Update Rule` / `Apply` / `OK` and show a clear `messagebox.showerror` if invalid.

---

## 2. Unified Inline Search & Filter Bar (`SearchBar`)

### Component & Placement
* Create a focused `SearchBar` frame (in `pulsetail/ui/search_bar.py` or alongside `log_view.py`) embedded at the bottom of each `LogViewerTab` (grid row below the horizontal scrollbar, hidden by default).
* Each tab maintains independent search/filter state (query, case-sensitive, regex, filter mode, current match index).

### Controls
* **Query entry**: auto-focused on open; updates matches/filter incrementally (with a short debounce ~150 ms for large buffers, immediate on `Enter`).
* **`Prev` / `Next` buttons**: navigate matches (`Shift+Enter` / `Shift+F3` for previous, `Enter` / `F3` for next).
* **`Aa` toggle**: Case-sensitive matching (default `False`).
* **`.*` toggle**: Regex matching (default `False`).
* **`Filter` toggle**: Switches between Search mode (all lines shown, matches highlighted) and Filter mode (only matching lines shown).
* **Status label**:
  * Search mode: `X / Y` (e.g., `3 / 14`), `0 / 0` when no matches, empty when query is empty.
  * Filter mode: `N lines` (count of matching lines shown).
  * Invalid regex: `Invalid regex` styled in error color; view remains stable without crashing.
* **Close button (`×`) / `Esc`**: Hides the bar, clears search highlight tags, and if `Filter` was active, disables the filter and restores all lines.

---

## 3. In-Memory Line Buffer & Real-Time Flow (`LogViewerTab`)

### Raw Line Buffer
* `LogViewerTab` maintains `self._raw_lines: List[str]` representing the logical lines currently loaded in the tab (without trailing `\n`), plus `self._trailing_incomplete: bool` to handle partial lines arriving across `poll_and_update()` chunks.
* On `reset_required` (initial open, file truncation/rotation, encoding change), `_raw_lines` is replaced from the new content.
* On `appended_text`, new lines are appended to `_raw_lines` (merging into the last entry if the previous chunk did not end with `\n`).

### Search Mode (Filter Off)
* All lines in `_raw_lines` are displayed in `self.text` and `self.gutter` (1..N).
* Matches across `self.text` are tagged with `search_match` (all occurrences) and `search_current` (active occurrence), raised above `hl_*` highlight tags.
* Navigating to `Next` / `Prev` scrolls `self.text` via `see()` and updates the gutter scroll position; if `follow_tail_deactivate` is `ON_SCROLL_OR_SELECT` or `ON_SELECT`, `follow_tail` is paused so the view doesn't jump back to the bottom.

### Filter Mode (Filter On)
* `self.text` and `self.gutter` are rebuilt from `_raw_lines` keeping only lines matching the filter predicate.
* `self.gutter` displays the **original 1-based line numbers** (e.g., `42`, `108`, `109`) so line context is preserved.
* During `poll_and_update()` while filtered:
  * New lines are always appended to `_raw_lines`.
  * Only newly arrived lines matching the filter are appended to `self.text` and `self.gutter` (with their original line numbers) and highlighted via `HighlightEngine`.
  * If an incomplete line in `_raw_lines` is completed by a new chunk, its match status is re-evaluated cleanly.
* Disabling `Filter` or closing the bar rebuilds `self.text` and `self.gutter` from `_raw_lines` (all lines restored) and re-applies `HighlightEngine` + `follow_tail` scroll if active.

---

## 4. Main Window Shortcuts & Menu Integration

* `pulsetail/ui/main_window.py`:
  * Add `Edit -> Find...` (`Ctrl+F`) and `Edit -> Find Next` (`F3`) / `Edit -> Find Previous` (`Shift+F3`) / `Edit -> Filter...` (`Ctrl+Shift+F`).
  * Bind `<Control-f>`, `<Control-Shift-F>`, `<F3>`, `<Shift-F3>` on `self.root` (and allow `Ctrl+F` inside `LogViewerTab._on_key_press` without blocking).
  * Update `info_bar` or tab status cleanly when a tab has an active filter (e.g., appending `[Filtered: N lines]`).

---

## 5. Testing Plan

* `tests/test_pulsetail.py`:
  * `HighlightEngine`: `use_regex=True` with `ignore_case`, `invert_match`, and invalid regex handling.
  * `preferences.py`: round-trip JSON serialization/deserialization of `use_regex` and default `False` for legacy configs.
  * Search & Filter logic: literal and regex matching, case sensitivity, incremental line appending while filtered, original line number preservation in gutter, and full restoration when filter is disabled.
