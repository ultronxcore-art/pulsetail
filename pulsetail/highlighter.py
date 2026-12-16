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
        """Replace active rules and pre-compile any regex patterns."""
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
