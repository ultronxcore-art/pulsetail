"""Preferences persistence (JSON file and optional Windows Registry)."""

from __future__ import annotations

import copy
import json
import os
from dataclasses import asdict
from typing import Any, Dict, List, Optional

from .models import (
    AppPreferences,
    FollowDeactivateMode,
    HighlightRule,
    TabShowThreshold,
    WindowGeometry,
)

REGISTRY_PATH = r"Software\PulseTail"


def default_config_path() -> str:
    """Return default per-user JSON configuration path."""
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(appdata, "PulseTail", "preferences.json")


def _prefs_to_dict(prefs: AppPreferences) -> Dict[str, Any]:
    data = asdict(prefs)
    data["follow_tail_deactivate"] = prefs.follow_tail_deactivate.value
    data["tab_show_threshold"] = prefs.tab_show_threshold.value
    return data


def _parse_highlight_rules(raw_rules: Any) -> Optional[List[HighlightRule]]:
    if not isinstance(raw_rules, list):
        return None
    rules: List[HighlightRule] = []
    for item in raw_rules:
        if isinstance(item, dict) and "pattern" in item:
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
    return rules


def _dict_to_prefs(data: Dict[str, Any]) -> AppPreferences:
    prefs = AppPreferences()
    for key in (
        "font_family",
        "font_size",
        "line_spacing",
        "wrap_column",
        "tab_width",
        "max_lines",
        "show_line_markers",
        "update_interval_ms",
        "always_on_top",
        "hide_main_menu",
        "follow_tail_auto_activate",
        "tab_position",
        "save_window_position",
        "check_updates_on_startup",
        "max_recent_files",
        "theme",
        "config_version",
        "active_tab_group",
        "current_tab_index",
    ):
        if key in data:
            setattr(prefs, key, data[key])

    try:
        prefs.max_lines = max(0, int(prefs.max_lines))
    except (TypeError, ValueError):
        prefs.max_lines = 50000

    # Migrate v1 configs (which defaulted to dark) to v2 classic light defaults.
    if int(data.get("config_version", 1)) < 2:
        prefs.theme = "light"
        prefs.font_size = 9
        prefs.line_spacing = 0

    # Migrate v1/v2 configs to v3 default highlight rules (ERROR and INFO only).
    if int(data.get("config_version", 1)) < 3:
        prefs.highlight_rules = AppPreferences().highlight_rules
        prefs.config_version = 3

    if "follow_tail_deactivate" in data:
        try:
            prefs.follow_tail_deactivate = FollowDeactivateMode(data["follow_tail_deactivate"])
        except ValueError:
            pass

    if "tab_show_threshold" in data:
        try:
            prefs.tab_show_threshold = TabShowThreshold(data["tab_show_threshold"])
        except ValueError:
            pass

    if isinstance(data.get("geometry"), dict):
        g = data["geometry"]
        prefs.geometry = WindowGeometry(
            x=int(g.get("x", 120)),
            y=int(g.get("y", 80)),
            width=int(g.get("width", 1080)),
            height=int(g.get("height", 700)),
            state=str(g.get("state", "normal")),
        )

    parsed_rules = _parse_highlight_rules(data.get("highlight_rules"))
    if parsed_rules is not None:
        prefs.highlight_rules = parsed_rules

    if isinstance(data.get("highlight_presets"), dict):
        presets: Dict[str, List[HighlightRule]] = {}
        for name, raw_rules in data["highlight_presets"].items():
            clean_name = str(name).strip()
            parsed = _parse_highlight_rules(raw_rules)
            if clean_name and parsed is not None:
                presets[clean_name] = parsed
        if presets:
            prefs.highlight_presets = presets
    elif parsed_rules is not None:
        # Preserve custom rules from older configs inside the Default preset.
        prefs.highlight_presets["Default"] = copy.deepcopy(parsed_rules)

    active_preset = data.get("active_highlight_preset")
    if isinstance(active_preset, str) and active_preset in prefs.highlight_presets:
        prefs.active_highlight_preset = active_preset
    elif "Default" in prefs.highlight_presets:
        prefs.active_highlight_preset = "Default"
    else:
        prefs.active_highlight_preset = next(iter(prefs.highlight_presets))

    if isinstance(data.get("recent_files"), list):
        prefs.recent_files = [str(p) for p in data["recent_files"]]

    if isinstance(data.get("open_files"), list):
        prefs.open_files = [str(p) for p in data["open_files"]]

    if isinstance(data.get("open_file_encodings"), dict):
        prefs.open_file_encodings = {str(k): str(v) for k, v in data["open_file_encodings"].items()}

    if isinstance(data.get("tab_groups"), dict):
        prefs.tab_groups = {str(k): str(v) for k, v in data["tab_groups"].items() if str(k).strip()}

    if isinstance(data.get("file_groups"), dict):
        prefs.file_groups = {str(k): str(v) for k, v in data["file_groups"].items() if str(v).strip()}

    return prefs


class PreferencesManager:
    """Loads and saves AppPreferences to JSON files or the Windows Registry."""

    @staticmethod
    def save_to_file(prefs: AppPreferences, path: Optional[str] = None) -> str:
        target = path or default_config_path()
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(_prefs_to_dict(prefs), handle, indent=2)
        return target

    @staticmethod
    def load_from_file(path: Optional[str] = None) -> AppPreferences:
        target = path or default_config_path()
        if not os.path.exists(target):
            return AppPreferences()
        with open(target, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            return AppPreferences()
        return _dict_to_prefs(data)

    @staticmethod
    def save_to_registry(prefs: AppPreferences) -> None:
        import winreg

        payload = json.dumps(_prefs_to_dict(prefs))
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRY_PATH) as key:
            winreg.SetValueEx(key, "PreferencesJson", 0, winreg.REG_SZ, payload)

    @staticmethod
    def load_from_registry() -> Optional[AppPreferences]:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_PATH) as key:
                payload, _ = winreg.QueryValueEx(key, "PreferencesJson")
        except OSError:
            return None
        data = json.loads(payload)
        return _dict_to_prefs(data) if isinstance(data, dict) else None
