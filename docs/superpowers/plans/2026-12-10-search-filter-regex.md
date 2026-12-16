# Search, Line Filtering, and Regex Highlighting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add regex support to highlighting rules, a unified inline `Ctrl+F` search & line-filter bar per tab, and an in-memory raw line buffer in `LogViewerTab` so live tailing works seamlessly while filtered.

**Architecture:** Pure matching logic (`HighlightEngine` regex support and a new `pulsetail/search.py` module) is kept independent of Tkinter for fast unit testing. `LogViewerTab` maintains `_raw_lines` alongside `tk.Text` so Search mode tags matches in place and Filter mode renders only matching lines with original 1-based gutter numbers, while incremental `poll_and_update()` updates both. `SearchBar` provides the inline UI at the bottom of each tab, wired into `MainWindow` menus and shortcuts.

**Tech Stack:** Python 3.12+, Tkinter / ttk, `re` stdlib, `unittest`

---

### Task 1: Add `use_regex` to `HighlightRule` and `PreferencesManager`

**Files:**
- Modify: `pulsetail/models.py:35-46`
- Modify: `pulsetail/preferences.py:91-106`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write the failing test**

Add a test in `TestPreferencesAndCli` in `tests/test_pulsetail.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_pulsetail.py -k test_highlight_rule_use_regex_roundtrip_and_default -v`
Expected: FAIL with `TypeError: HighlightRule.__init__() got an unexpected keyword argument 'use_regex'`

- [ ] **Step 3: Write minimal implementation**

In `pulsetail/models.py`, add `use_regex: bool = False` to `HighlightRule`:

```python
@dataclass
class HighlightRule:
    """A single line-highlighting rule."""

    pattern: str
    fg_color: str = "#F8FAFC"
    bg_color: str = "#7F1D1D"
    ignore_case: bool = True
    invert_match: bool = False
    enabled: bool = True
    use_regex: bool = False
```

In `pulsetail/preferences.py`, update `load_from_file` / `_dict_to_prefs` rule parsing to read `use_regex=bool(item.get("use_regex", False))` (note `_prefs_to_dict` uses `asdict(prefs)` so `use_regex` is serialized automatically):

```python
                rules.append(
                    HighlightRule(
                        pattern=str(item["pattern"]),
                        fg_color=str(item.get("fg_color", "#F8FAFC")),
                        bg_color=str(item.get("bg_color", "#7F1D1D")),
                        ignore_case=bool(item.get("ignore_case", True)),
                        invert_match=bool(item.get("invert_match", False)),
                        enabled=bool(item.get("enabled", True)),
                        use_regex=bool(item.get("use_regex", False)),
                    )
                )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_pulsetail.py -k test_highlight_rule_use_regex_roundtrip_and_default -v`
Expected: PASS

- [ ] **Step 5: Commit (if auto_commit enabled)**

Check `.agent/config.yml` for `auto_commit` setting. If `auto_commit: true` (default when absent), commit `pulsetail/models.py`, `pulsetail/preferences.py`, `tests/test_pulsetail.py` with message `"feat: add use_regex field to HighlightRule and preferences"`.

---

### Task 2: Add Regex Support and Validation to `HighlightEngine`

**Files:**
- Modify: `pulsetail/highlighter.py:1-34`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write the failing test**

Add tests in `TestHighlightEngine` in `tests/test_pulsetail.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_pulsetail.py -k test_regex_matching_case_invert_and_invalid -v`
Expected: FAIL with `AttributeError: type object 'HighlightEngine' has no attribute 'validate_regex'`

- [ ] **Step 3: Write minimal implementation**

Replace `pulsetail/highlighter.py` with pre-compiled regex caching and `validate_regex`:

```python
"""Rule-based line highlighting engine."""

from __future__ import annotations

import re
from typing import Iterable, List, Optional, Pattern

from .models import HighlightRule


class HighlightEngine:
    """Evaluates ordered HighlightRule items against log lines."""

    def __init__(self, rules: Optional[Iterable[HighlightRule]] = None) -> None:
        self.rules: List[HighlightRule] = []
        self._compiled: List[Optional[Pattern[str]]] = []
        self.set_rules(rules if rules is not None else [])

    def set_rules(self, rules: Iterable[HighlightRule]) -> None:
        self.rules = list(rules)
        self._compiled = [self._compile_rule(rule) for rule in self.rules]

    @staticmethod
    def validate_regex(pattern: str) -> Optional[str]:
        """Return an error message if `pattern` is an invalid regex, else None."""
        try:
            re.compile(pattern)
        except re.error as exc:
            return str(exc)
        return None

    @staticmethod
    def _compile_rule(rule: HighlightRule) -> Optional[Pattern[str]]:
        if not rule.use_regex or not rule.pattern:
            return None
        flags = re.IGNORECASE if rule.ignore_case else 0
        try:
            return re.compile(rule.pattern, flags)
        except re.error:
            return None

    def match_line(self, line: str) -> Optional[HighlightRule]:
        """Return the first enabled HighlightRule that matches `line`, or None."""
        for rule, compiled in zip(self.rules, self._compiled):
            if not rule.enabled or not rule.pattern:
                continue
            if self._matches(line, rule, compiled):
                return rule
        return None

    @staticmethod
    def _matches(
        line: str,
        rule: HighlightRule,
        compiled: Optional[Pattern[str]],
    ) -> bool:
        if rule.use_regex:
            if compiled is None:
                return False
            found = compiled.search(line) is not None
        elif rule.ignore_case:
            found = rule.pattern.lower() in line.lower()
        else:
            found = rule.pattern in line
        return (not found) if rule.invert_match else found
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_pulsetail.py -k test_regex_matching_case_invert_and_invalid -v`
Expected: PASS

- [ ] **Step 5: Commit (if auto_commit enabled)**

Check `.agent/config.yml` for `auto_commit` setting. If `auto_commit: true` (default when absent), commit `pulsetail/highlighter.py` and `tests/test_pulsetail.py` with message `"feat: support regex patterns in HighlightEngine"`.

---

### Task 3: Add Regex Checkbox and Validation to `HighlightingDialog`

**Files:**
- Modify: `pulsetail/ui/dialogs.py:110-200`

- [ ] **Step 1: Update `HighlightingDialog` UI and validation**

In `pulsetail/ui/dialogs.py`:
1. Import `HighlightEngine` from `..highlighter` and `messagebox` from `tkinter` (if not already imported).
2. Add `self.regex_var = tk.BooleanVar(value=False)` and a `Regex` checkbutton at row 6, shifting `Enabled` to row 7 and `Update Rule` button to row 8.
3. In `_refresh_list`, append `" [regex]"` when `rule.use_regex` is `True`.
4. In `_load_editor`, call `self.regex_var.set(rule.use_regex)`.
5. In `_commit_editor`, if `self.regex_var.get()` is `True`, call `HighlightEngine.validate_regex(self.pattern_var.get())`; if an error is returned, show `messagebox.showerror("Invalid Regex", err, parent=self)` and return without saving. Otherwise save `use_regex=self.regex_var.get()` on `HighlightRule`.

```python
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

        ttk.Button(right, text="Update Rule", command=self._commit_editor).grid(
            row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0)
        )
```

- [ ] **Step 2: Run full test suite to verify no regressions**

Run: `python -m unittest discover -s tests -v`
Expected: PASS (13 tests)

- [ ] **Step 3: Commit (if auto_commit enabled)**

Check `.agent/config.yml` for `auto_commit` setting. If `auto_commit: true` (default when absent), commit `pulsetail/ui/dialogs.py` with message `"feat: add regex option and validation to HighlightingDialog"`.

---

### Task 4: Create `pulsetail/search.py` Pure Search & Filter Matcher

**Files:**
- Create: `pulsetail/search.py`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write the failing test**

Add `TestSearchMatcher` to `tests/test_pulsetail.py`:

```python
from pulsetail.search import SearchQuery, compile_search_matcher


class TestSearchMatcher(unittest.TestCase):
    def test_literal_case_and_regex_matches(self) -> None:
        m_lit = compile_search_matcher(SearchQuery(text="err", case_sensitive=False, use_regex=False))
        self.assertIsNone(m_lit.error)
        self.assertEqual(m_lit.find_spans("ERR: error"), [(0, 3), (5, 8)])
        self.assertTrue(m_lit.matches_line("ERR: error"))
        self.assertFalse(m_lit.matches_line("all good"))

        m_case = compile_search_matcher(SearchQuery(text="err", case_sensitive=True, use_regex=False))
        self.assertEqual(m_case.find_spans("ERR: error"), [(5, 8)])

        m_re = compile_search_matcher(SearchQuery(text=r"\d{3}", case_sensitive=False, use_regex=True))
        self.assertIsNone(m_re.error)
        self.assertEqual(m_re.find_spans("code 404 and 500"), [(5, 8), (13, 16)])

        m_bad = compile_search_matcher(SearchQuery(text=r"[bad", case_sensitive=False, use_regex=True))
        self.assertIsNotNone(m_bad.error)
        self.assertEqual(m_bad.find_spans("anything"), [])
        self.assertFalse(m_bad.matches_line("anything"))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_pulsetail.py -k TestSearchMatcher -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pulsetail.search'`

- [ ] **Step 3: Write minimal implementation**

Create `pulsetail/search.py`:

```python
"""Pure search and line-filtering matcher for PulseTail."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import List, Optional, Pattern, Tuple


@dataclass(frozen=True)
class SearchQuery:
    """Search/filter parameters for a log view."""

    text: str = ""
    case_sensitive: bool = False
    use_regex: bool = False
    filter_mode: bool = False


class SearchMatcher:
    """Compiled matcher capable of finding character spans and testing whole lines."""

    def __init__(
        self,
        query: SearchQuery,
        pattern: Optional[Pattern[str]] = None,
        error: Optional[str] = None,
    ) -> None:
        self.query = query
        self._pattern = pattern
        self.error = error

    @property
    def is_active(self) -> bool:
        return bool(self.query.text) and self.error is None

    def matches_line(self, line: str) -> bool:
        if not self.is_active:
            return False
        if self._pattern is not None:
            return self._pattern.search(line) is not None
        if self.query.case_sensitive:
            return self.query.text in line
        return self.query.text.lower() in line.lower()

    def find_spans(self, line: str) -> List[Tuple[int, int]]:
        """Return non-overlapping (start, end) character offsets matching in `line`."""
        if not self.is_active:
            return []
        if self._pattern is not None:
            spans: List[Tuple[int, int]] = []
            for m in self._pattern.finditer(line):
                if m.start() == m.end():
                    continue
                spans.append((m.start(), m.end()))
            return spans

        needle = self.query.text if self.query.case_sensitive else self.query.text.lower()
        haystack = line if self.query.case_sensitive else line.lower()
        spans = []
        start = 0
        step = len(needle)
        while True:
            idx = haystack.find(needle, start)
            if idx == -1:
                break
            spans.append((idx, idx + step))
            start = idx + step
        return spans


def compile_search_matcher(query: SearchQuery) -> SearchMatcher:
    """Compile a SearchQuery into a SearchMatcher, capturing regex errors safely."""
    if not query.text:
        return SearchMatcher(query=query)
    if query.use_regex:
        flags = 0 if query.case_sensitive else re.IGNORECASE
        try:
            compiled = re.compile(query.text, flags)
        except re.error as exc:
            return SearchMatcher(query=query, error=str(exc))
        return SearchMatcher(query=query, pattern=compiled)
    return SearchMatcher(query=query)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_pulsetail.py -k TestSearchMatcher -v`
Expected: PASS

- [ ] **Step 5: Commit (if auto_commit enabled)**

Check `.agent/config.yml` for `auto_commit` setting. If `auto_commit: true` (default when absent), commit `pulsetail/search.py` and `tests/test_pulsetail.py` with message `"feat: add SearchQuery and SearchMatcher in pulsetail/search.py"`.

---

### Task 5: Create `SearchBar` Inline Widget

**Files:**
- Create: `pulsetail/ui/search_bar.py`

- [ ] **Step 1: Implement `SearchBar` frame**

Create `pulsetail/ui/search_bar.py` with:
- `query_var` (`tk.StringVar`), `case_var` (`tk.BooleanVar`), `regex_var` (`tk.BooleanVar`), `filter_var` (`tk.BooleanVar`)
- Entry widget (`self.entry`), `Prev` / `Next` buttons, `Aa` (`Case`), `.*` (`Regex`), `Filter` checkbuttons, `self.status_label`, and `×` close button
- Debounced change notification (~120 ms) when typing, immediate on `Return` (Next) / `Shift-Return` (Prev) / toggle click, and `Escape` to close
- `apply_palette(palette: ThemePalette)`, `focus_entry(enable_filter: Optional[bool] = None)`, `set_status(text: str, is_error: bool = False)`, `get_query() -> SearchQuery`

- [ ] **Step 2: Run test suite to verify import/syntax cleanliness**

Run: `python -m unittest discover -s tests -v`
Expected: PASS

- [ ] **Step 3: Commit (if auto_commit enabled)**

Check `.agent/config.yml` for `auto_commit` setting. If `auto_commit: true` (default when absent), commit `pulsetail/ui/search_bar.py` with message `"feat: add inline SearchBar widget"`.

---

### Task 6: Add Raw Line Buffer, Search Highlighting, and Live Filter Mode to `LogViewerTab`

**Files:**
- Modify: `pulsetail/ui/log_view.py`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write the failing tests**

Add `TestLogViewerSearchAndFilter` to `tests/test_pulsetail.py` (using a hidden `tk.Tk()` root):
1. `test_search_matches_and_navigation`: opens a temp log file, sets `SearchQuery(text="error")`, verifies match count (`2`), `search_match` / `search_current` tag ranges, and `find_next()` / `find_prev()` cycling.
2. `test_filter_mode_preserves_line_numbers_and_tails_live`: opens a temp log file with 3 lines (`INFO a\nERROR b\nINFO c\n`), activates `SearchQuery(text="ERROR", filter_mode=True)`, verifies `text` only contains `ERROR b`, `gutter` shows `2`, appends `INFO d\nERROR e\n` to disk and calls `poll_and_update()`, verifies `text` shows `ERROR b` and `ERROR e` with gutter `2` and `5`, then disables filter and verifies all 5 lines and gutter `1..5` are restored.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests/test_pulsetail.py -k TestLogViewerSearchAndFilter -v`
Expected: FAIL with `AttributeError: 'LogViewerTab' object has no attribute 'set_search_query'`

- [ ] **Step 3: Implement raw line buffer, search tags, and filter mode in `pulsetail/ui/log_view.py`**

Key implementation details in `LogViewerTab`:
- Track `self._raw_lines: List[str] = []`, `self._trailing_incomplete: bool = False`, `self._search_query: SearchQuery = SearchQuery()`, `self._search_matcher: SearchMatcher = compile_search_matcher(self._search_query)`, `self._match_positions: List[Tuple[int, int, int]] = []` (`(text_line_no, start_col, end_col)`), `self._current_match_idx: int = -1`.
- Embed `self.search_bar = SearchBar(self, on_query_change=..., on_next=..., on_prev=..., on_close=...)` at `row=2, column=0, columnspan=3, sticky="ew"`, initially hidden via `grid_remove()`.
- `_update_raw_lines(chunk: str, reset: bool)` updates `_raw_lines` and `_trailing_incomplete` cleanly.
- When `filter_mode` is `False`: `_append_text(chunk)` works incrementally as before, then applies `_apply_search_tags_range(start_line, end_line)` if search is active.
- When `filter_mode` is `True` and `query.text` is non-empty (and valid):
  - `_rebuild_view_from_buffer()` clears `text` and `gutter`, iterates `enumerate(self._raw_lines, start=1)`, inserts matching lines and their original 1-based line numbers into `gutter`, highlights them, and tags search matches.
  - Incremental `poll_and_update()` while filtered updates `_raw_lines`, appends only newly matching lines (or rebuilds if the last incomplete line changed match state).
- `open_search_bar(filter_mode: Optional[bool] = None)` grids and focuses `self.search_bar`.
- `close_search_bar()` hides `self.search_bar`, clears search tags, and if `filter_mode` was active, resets `filter_mode=False` and rebuilds the full view.
- `find_next()` / `find_prev()` update `_current_match_idx`, move `search_current` tag, pause `follow_tail` if configured, and call `self.text.see(...)` + sync `gutter`.
- `search_match` / `search_current` tags are configured in `apply_preferences()` and raised above `hl_*` tags.
- Allow `<Control-f>`, `<Control-F>`, `<F3>` in `_on_key_press` (don't block them with `"break"`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests/test_pulsetail.py -k TestLogViewerSearchAndFilter -v`
Expected: PASS

- [ ] **Step 5: Commit (if auto_commit enabled)**

Check `.agent/config.yml` for `auto_commit` setting. If `auto_commit: true` (default when absent), commit `pulsetail/ui/log_view.py` and `tests/test_pulsetail.py` with message `"feat: add raw line buffer, inline search, and live filter mode to LogViewerTab"`.

---

### Task 7: Wire Shortcuts, Edit Menu, and Status Indicator in `MainWindow`

**Files:**
- Modify: `pulsetail/ui/main_window.py`
- Test: `tests/test_pulsetail.py`

- [ ] **Step 1: Write the failing test**

Add `test_search_and_filter_shortcuts` to `TestMainWindowSmoke` in `tests/test_pulsetail.py`:
- Open a temp file in `MainWindow`
- Call `window._open_search(filter_mode=True)` (and `_find_next()`, `_find_prev()`), verify active tab's `search_bar` is mapped/visible and `filter_var` is `True`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_pulsetail.py -k test_search_and_filter_shortcuts -v`
Expected: FAIL with `AttributeError: 'MainWindow' object has no attribute '_open_search'`

- [ ] **Step 3: Update `MainWindow`**

In `pulsetail/ui/main_window.py`:
- In `_build_menu`, add to `edit_menu`:
  - `Find...` (`Ctrl+F`) -> `lambda: self._open_search(filter_mode=False)`
  - `Filter...` (`Ctrl+Shift+F`) -> `lambda: self._open_search(filter_mode=True)`
  - `Find Next` (`F3`) -> `self._find_next`
  - `Find Previous` (`Shift+F3`) -> `self._find_prev`
- In `_bind_shortcuts`, bind `<Control-f>`, `<Control-F>`, `<Control-Shift-F>`, `<F3>`, `<Shift-F3>`.
- In `_sync_controls_from_active`, if the active tab is filtered (`tab.is_filtered`), append `  [Filtered: {tab.visible_line_count}/{tab.total_line_count}]` to `self.info_bar`.

- [ ] **Step 4: Run full test suite**

Run: `python -m unittest discover -s tests -v`
Expected: All tests PASS.

- [ ] **Step 5: Commit (if auto_commit enabled)**

Check `.agent/config.yml` for `auto_commit` setting. If `auto_commit: true` (default when absent), commit `pulsetail/ui/main_window.py` and `tests/test_pulsetail.py` with message `"feat: wire search and filter shortcuts and menu items in MainWindow"`.
