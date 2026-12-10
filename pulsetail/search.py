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
        """Return True when the query has text and compiled without error."""
        return bool(self.query.text) and self.error is None

    def matches_line(self, line: str) -> bool:
        """Return True if `line` matches the active query."""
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
