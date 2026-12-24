"""Data models for PulseTail."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List


class FileStatus(Enum):
    """Observed state of a monitored log file."""

    UNKNOWN = "unknown"
    UNCHANGED = "unchanged"
    CHANGED = "changed"
    ERROR = "error"


class FollowDeactivateMode(Enum):
    """When Follow Tail mode should automatically pause."""

    NEVER = "never"
    ON_SELECT = "on_select"
    ON_SCROLL_OR_SELECT = "on_scroll_or_select"


class TabShowThreshold(Enum):
    """When the tab strip is visible."""

    ALWAYS = "always"
    AT_LEAST_ONE = "at_least_one"
    AT_LEAST_TWO = "at_least_two"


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


@dataclass
class WindowGeometry:
    """Saved window placement."""

    x: int = 120
    y: int = 80
    width: int = 1080
    height: int = 700
    state: str = "normal"  # "normal", "maximized", "minimized"


def default_highlight_rules() -> List[HighlightRule]:
    """Return the built-in default highlight rules."""
    return [
        HighlightRule(pattern="ERROR", fg_color="#800000", bg_color="#FFD2D2", ignore_case=True),
        HighlightRule(pattern="INFO", fg_color="#055160", bg_color="#CFF4FC", ignore_case=True),
    ]


def default_highlight_presets() -> Dict[str, List[HighlightRule]]:
    """Return built-in highlight rule presets for common log formats."""
    return {
        "Default": default_highlight_rules(),
        "Web / IIS": [
            HighlightRule(pattern=r"\b5\d{2}\b", fg_color="#800000", bg_color="#FFD2D2", ignore_case=False, use_regex=True),
            HighlightRule(pattern=r"\b4\d{2}\b", fg_color="#664D03", bg_color="#FFF3CD", ignore_case=False, use_regex=True),
            HighlightRule(pattern=r"\b3\d{2}\b", fg_color="#055160", bg_color="#CFF4FC", ignore_case=False, use_regex=True),
            HighlightRule(pattern=r"\b2\d{2}\b", fg_color="#0F5132", bg_color="#D1E7DD", ignore_case=False, use_regex=True),
        ],
        "SQL": [
            HighlightRule(pattern=r"ERROR|DEADLOCK|TIMEOUT", fg_color="#800000", bg_color="#FFD2D2", ignore_case=True, use_regex=True),
            HighlightRule(pattern=r"WARN|SLOW", fg_color="#664D03", bg_color="#FFF3CD", ignore_case=True, use_regex=True),
            HighlightRule(pattern=r"\b(SELECT|INSERT|UPDATE|DELETE)\b", fg_color="#055160", bg_color="#CFF4FC", ignore_case=True, use_regex=True),
        ],
        "Python / Java": [
            HighlightRule(pattern=r"Traceback|Exception|ERROR|FATAL", fg_color="#800000", bg_color="#FFD2D2", ignore_case=True, use_regex=True),
            HighlightRule(pattern=r"WARNING|WARN", fg_color="#664D03", bg_color="#FFF3CD", ignore_case=True, use_regex=True),
            HighlightRule(pattern="INFO", fg_color="#055160", bg_color="#CFF4FC", ignore_case=True),
            HighlightRule(pattern="DEBUG", fg_color="#495057", bg_color="#E9ECEF", ignore_case=True),
        ],
    }


@dataclass
class AppPreferences:
    """Application-wide user preferences."""

    font_family: str = "Consolas"
    font_size: int = 9
    line_spacing: int = 0
    wrap_column: int = 0  # 0 = no wrap
    tab_width: int = 4
    max_lines: int = 50000
    show_line_markers: bool = True
    update_interval_ms: int = 250
    always_on_top: bool = False
    hide_main_menu: bool = False
    follow_tail_auto_activate: bool = True
    follow_tail_deactivate: FollowDeactivateMode = FollowDeactivateMode.ON_SCROLL_OR_SELECT
    tab_position: str = "top"  # "top" or "bottom"
    tab_show_threshold: TabShowThreshold = TabShowThreshold.AT_LEAST_ONE
    save_window_position: bool = True
    check_updates_on_startup: bool = True
    max_recent_files: int = 10
    theme: str = "light"
    config_version: int = 3
    geometry: WindowGeometry = field(default_factory=WindowGeometry)
    highlight_rules: List[HighlightRule] = field(default_factory=default_highlight_rules)
    highlight_presets: Dict[str, List[HighlightRule]] = field(default_factory=default_highlight_presets)
    active_highlight_preset: str = "Default"
    recent_files: List[str] = field(default_factory=list)
    open_files: List[str] = field(default_factory=list)
    open_file_encodings: Dict[str, str] = field(default_factory=dict)
    tab_groups: Dict[str, str] = field(default_factory=dict)
    file_groups: Dict[str, str] = field(default_factory=dict)
    active_tab_group: str = ""
    current_tab_index: int = 0
