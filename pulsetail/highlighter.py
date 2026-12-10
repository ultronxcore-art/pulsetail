"""Rule-based line highlighting engine."""

from __future__ import annotations

from typing import Iterable, Optional

from .models import HighlightRule


class HighlightEngine:
    """Evaluates ordered HighlightRule items against log lines."""

    def __init__(self, rules: Optional[Iterable[HighlightRule]] = None) -> None:
        self.rules = list(rules) if rules is not None else []

    def set_rules(self, rules: Iterable[HighlightRule]) -> None:
        self.rules = list(rules)

    def match_line(self, line: str) -> Optional[HighlightRule]:
        """Return the first enabled HighlightRule that matches `line`, or None."""
        for rule in self.rules:
            if not rule.enabled or not rule.pattern:
                continue
            if self._matches(line, rule):
                return rule
        return None

    @staticmethod
    def _matches(line: str, rule: HighlightRule) -> bool:
        if rule.ignore_case:
            contains = rule.pattern.lower() in line.lower()
        else:
            contains = rule.pattern in line
        return (not contains) if rule.invert_match else contains
