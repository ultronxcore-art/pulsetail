"""UI themes and ttk styling for PulseTail."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
import sys
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Tuple


from .icons import get_rounded_rect_image


_DEFAULT_ERROR_COLORS = ("#800000", "#FFD2D2")
_DEFAULT_INFO_COLORS = ("#055160", "#CFF4FC")
_DEFAULT_WARN_COLORS = ("#F8FAFC", "#7F1D1D")


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg_root: str
    bg_surface: str
    bg_elevated: str
    bg_editor: str
    bg_gutter: str
    fg_primary: str
    fg_muted: str
    fg_gutter: str
    accent: str
    accent_hover: str
    border: str
    status_unchanged: str
    status_changed: str
    status_error: str
    selection_bg: str
    selection_fg: str
    bg_empty: str
    bg_info_bar: str
    label: str = ""
    is_dark: bool = False
    accent_fg: str = "#FFFFFF"
    hl_error_fg: str = "#800000"
    hl_error_bg: str = "#FFD2D2"
    hl_info_fg: str = "#055160"
    hl_info_bg: str = "#CFF4FC"
    hl_warn_fg: str = "#7C4A03"
    hl_warn_bg: str = "#FEF3C7"
    status_error_bg: str = "#FEE2E2"
    status_error_fg: str = "#991B1B"
    banner_bg: str = "#EFF6FF"
    banner_fg: str = "#1E3A8A"
    search_match_bg: str = "#FEF08A"
    search_match_fg: str = "#111111"
    search_current_bg: str = "#F59E0B"
    search_current_fg: str = "#111111"


LIGHT_THEME = ThemePalette(
    name="light",
    label="Light",
    is_dark=False,
    bg_root="#F3F4F6",
    bg_surface="#FFFFFF",
    bg_elevated="#EEF2F6",
    bg_editor="#FFFFFF",
    bg_gutter="#F8FAFC",
    fg_primary="#111827",
    fg_muted="#64748B",
    fg_gutter="#8C96A6",
    accent="#0066CC",
    accent_hover="#0052A3",
    accent_fg="#FFFFFF",
    border="#D4D8DF",
    status_unchanged="#15803D",
    status_changed="#D97706",
    status_error="#DC2626",
    selection_bg="#CCE8FF",
    selection_fg="#111827",
    bg_empty="#F3F4F6",
    bg_info_bar="#FFF9C4",
    hl_error_fg="#800000",
    hl_error_bg="#FFD2D2",
    hl_info_fg="#055160",
    hl_info_bg="#CFF4FC",
    hl_warn_fg="#92400E",
    hl_warn_bg="#FEF3C7",
    status_error_bg="#FEE2E2",
    status_error_fg="#991B1B",
    banner_bg="#EFF6FF",
    banner_fg="#1E3A8A",
    search_match_bg="#FDE047",
    search_match_fg="#111827",
    search_current_bg="#F59E0B",
    search_current_fg="#111827",
)

DARK_THEME = ThemePalette(
    name="dark",
    label="Dark",
    is_dark=True,
    bg_root="#0B1120",
    bg_surface="#162032",
    bg_elevated="#24324A",
    bg_editor="#0F172A",
    bg_gutter="#111827",
    fg_primary="#F1F5F9",
    fg_muted="#94A3B8",
    fg_gutter="#64748B",
    accent="#38BDF8",
    accent_hover="#0EA5E9",
    accent_fg="#0F172A",
    border="#3B4D6B",
    status_unchanged="#22C55E",
    status_changed="#F59E0B",
    status_error="#EF4444",
    selection_bg="#1D4ED8",
    selection_fg="#FFFFFF",
    bg_empty="#0B1120",
    bg_info_bar="#172554",
    hl_error_fg="#FCA5A5",
    hl_error_bg="#450A0A",
    hl_info_fg="#7DD3FC",
    hl_info_bg="#0C2D48",
    hl_warn_fg="#FCD34D",
    hl_warn_bg="#33250E",
    status_error_bg="#450A0A",
    status_error_fg="#FCA5A5",
    banner_bg="#172554",
    banner_fg="#DBEAFE",
    search_match_bg="#78350F",
    search_match_fg="#FEF3C7",
    search_current_bg="#0284C7",
    search_current_fg="#FFFFFF",
)

CATPPUCCIN_MOCHA_THEME = ThemePalette(
    name="catppuccin_mocha",
    label="Catppuccin Mocha",
    is_dark=True,
    bg_root="#11111B",
    bg_surface="#181825",
    bg_elevated="#313244",
    bg_editor="#1E1E2E",
    bg_gutter="#181825",
    fg_primary="#CDD6F4",
    fg_muted="#A6ADC8",
    fg_gutter="#6C7086",
    accent="#CBA6F7",
    accent_hover="#B4BEFE",
    accent_fg="#11111B",
    border="#45475A",
    status_unchanged="#A6E3A1",
    status_changed="#F9E2AF",
    status_error="#F38BA8",
    selection_bg="#3E4A70",
    selection_fg="#FFFFFF",
    bg_empty="#11111B",
    bg_info_bar="#26273B",
    hl_error_fg="#F38BA8",
    hl_error_bg="#3A1E2B",
    hl_info_fg="#89DCEB",
    hl_info_bg="#1B323D",
    hl_warn_fg="#F9E2AF",
    hl_warn_bg="#352D22",
    status_error_bg="#3A1E2B",
    status_error_fg="#F38BA8",
    banner_bg="#24273A",
    banner_fg="#B4BEFE",
    search_match_bg="#493B2A",
    search_match_fg="#F9E2AF",
    search_current_bg="#89B4FA",
    search_current_fg="#11111B",
)

CATPPUCCIN_LATTE_THEME = ThemePalette(
    name="catppuccin_latte",
    label="Catppuccin Latte",
    is_dark=False,
    bg_root="#DCE0E8",
    bg_surface="#E6E9EF",
    bg_elevated="#FFFFFF",
    bg_editor="#EFF1F5",
    bg_gutter="#E6E9EF",
    fg_primary="#4C4F69",
    fg_muted="#6C6F85",
    fg_gutter="#8C8FA1",
    accent="#8839EF",
    accent_hover="#7287FD",
    accent_fg="#FFFFFF",
    border="#BCC0CC",
    status_unchanged="#40A02B",
    status_changed="#DF8E1D",
    status_error="#D20F39",
    selection_bg="#BCC7E8",
    selection_fg="#4C4F69",
    bg_empty="#DCE0E8",
    bg_info_bar="#EFE4C8",
    hl_error_fg="#D20F39",
    hl_error_bg="#F5D0D8",
    hl_info_fg="#046E9C",
    hl_info_bg="#D4ECFA",
    hl_warn_fg="#8F5300",
    hl_warn_bg="#F9E6C4",
    status_error_bg="#F5D0D8",
    status_error_fg="#D20F39",
    banner_bg="#DCE4FA",
    banner_fg="#1E66F5",
    search_match_bg="#F5E0A3",
    search_match_fg="#4C4F69",
    search_current_bg="#FE640B",
    search_current_fg="#FFFFFF",
)

DRACULA_THEME = ThemePalette(
    name="dracula",
    label="Dracula",
    is_dark=True,
    bg_root="#191A21",
    bg_surface="#21222C",
    bg_elevated="#343746",
    bg_editor="#282A36",
    bg_gutter="#21222C",
    fg_primary="#F8F8F2",
    fg_muted="#9EA8C7",
    fg_gutter="#6272A4",
    accent="#BD93F9",
    accent_hover="#FF79C6",
    accent_fg="#21222C",
    border="#44475A",
    status_unchanged="#50FA7B",
    status_changed="#FFB86C",
    status_error="#FF5555",
    selection_bg="#44475A",
    selection_fg="#F8F8F2",
    bg_empty="#191A21",
    bg_info_bar="#2F2B47",
    hl_error_fg="#FF6E6E",
    hl_error_bg="#43232D",
    hl_info_fg="#8BE9FD",
    hl_info_bg="#213845",
    hl_warn_fg="#FFB86C",
    hl_warn_bg="#3B2D24",
    status_error_bg="#43232D",
    status_error_fg="#FF6E6E",
    banner_bg="#2F2B47",
    banner_fg="#BD93F9",
    search_match_bg="#4D4226",
    search_match_fg="#F1FA8C",
    search_current_bg="#BD93F9",
    search_current_fg="#21222C",
)

NORD_THEME = ThemePalette(
    name="nord",
    label="Nord",
    is_dark=True,
    bg_root="#20252E",
    bg_surface="#272D38",
    bg_elevated="#3B4252",
    bg_editor="#2E3440",
    bg_gutter="#272D38",
    fg_primary="#ECEFF4",
    fg_muted="#AEB8CA",
    fg_gutter="#67738B",
    accent="#88C0D0",
    accent_hover="#81A1C1",
    accent_fg="#242933",
    border="#4C566A",
    status_unchanged="#A3BE8C",
    status_changed="#EBCB8B",
    status_error="#BF616A",
    selection_bg="#434C5E",
    selection_fg="#ECEFF4",
    bg_empty="#20252E",
    bg_info_bar="#2E3A4D",
    hl_error_fg="#E5A4AA",
    hl_error_bg="#412B32",
    hl_info_fg="#88C0D0",
    hl_info_bg="#273B47",
    hl_warn_fg="#EBCB8B",
    hl_warn_bg="#3C372B",
    status_error_bg="#412B32",
    status_error_fg="#E5A4AA",
    banner_bg="#2E3A4D",
    banner_fg="#88C0D0",
    search_match_bg="#4E432C",
    search_match_fg="#EBCB8B",
    search_current_bg="#5E81AC",
    search_current_fg="#ECEFF4",
)

TOKYO_NIGHT_THEME = ThemePalette(
    name="tokyo_night",
    label="Tokyo Night",
    is_dark=True,
    bg_root="#16161E",
    bg_surface="#1F2335",
    bg_elevated="#292E42",
    bg_editor="#1A1B26",
    bg_gutter="#16161E",
    fg_primary="#C0CAF5",
    fg_muted="#737AA2",
    fg_gutter="#565F89",
    accent="#7AA2F7",
    accent_hover="#7DCFFF",
    accent_fg="#16161E",
    border="#3B4261",
    status_unchanged="#9ECE6A",
    status_changed="#E0AF68",
    status_error="#F7768E",
    selection_bg="#33467C",
    selection_fg="#FFFFFF",
    bg_empty="#16161E",
    bg_info_bar="#24283B",
    hl_error_fg="#F7768E",
    hl_error_bg="#361E2B",
    hl_info_fg="#7DCFFF",
    hl_info_bg="#1B2E42",
    hl_warn_fg="#E0AF68",
    hl_warn_bg="#352B1E",
    status_error_bg="#361E2B",
    status_error_fg="#F7768E",
    banner_bg="#24283B",
    banner_fg="#7AA2F7",
    search_match_bg="#473B23",
    search_match_fg="#E0AF68",
    search_current_bg="#7AA2F7",
    search_current_fg="#16161E",
)

ONE_DARK_THEME = ThemePalette(
    name="one_dark",
    label="One Dark",
    is_dark=True,
    bg_root="#1B1F27",
    bg_surface="#21252B",
    bg_elevated="#2C313A",
    bg_editor="#282C34",
    bg_gutter="#21252B",
    fg_primary="#E6E9EF",
    fg_muted="#9DA5B4",
    fg_gutter="#5C6370",
    accent="#61AFEF",
    accent_hover="#528BFF",
    accent_fg="#21252B",
    border="#3E4451",
    status_unchanged="#98C379",
    status_changed="#E5C07B",
    status_error="#E06C75",
    selection_bg="#3E4451",
    selection_fg="#FFFFFF",
    bg_empty="#1B1F27",
    bg_info_bar="#283140",
    hl_error_fg="#E06C75",
    hl_error_bg="#3B2327",
    hl_info_fg="#56B6C2",
    hl_info_bg="#1D3238",
    hl_warn_fg="#E5C07B",
    hl_warn_bg="#362F22",
    status_error_bg="#3B2327",
    status_error_fg="#E06C75",
    banner_bg="#283140",
    banner_fg="#61AFEF",
    search_match_bg="#4A3D23",
    search_match_fg="#E5C07B",
    search_current_bg="#61AFEF",
    search_current_fg="#21252B",
)

GRUVBOX_DARK_THEME = ThemePalette(
    name="gruvbox_dark",
    label="Gruvbox Dark",
    is_dark=True,
    bg_root="#1D2021",
    bg_surface="#282828",
    bg_elevated="#3C3836",
    bg_editor="#242424",
    bg_gutter="#1D2021",
    fg_primary="#EBDBB2",
    fg_muted="#A89984",
    fg_gutter="#7C6F64",
    accent="#FE8019",
    accent_hover="#FABD2F",
    accent_fg="#1D2021",
    border="#504945",
    status_unchanged="#B8BB26",
    status_changed="#FABD2F",
    status_error="#FB4934",
    selection_bg="#504945",
    selection_fg="#FBF1C7",
    bg_empty="#1D2021",
    bg_info_bar="#32302F",
    hl_error_fg="#FB4934",
    hl_error_bg="#3C211E",
    hl_info_fg="#83A598",
    hl_info_bg="#223331",
    hl_warn_fg="#FABD2F",
    hl_warn_bg="#3B311E",
    status_error_bg="#3C211E",
    status_error_fg="#FB4934",
    banner_bg="#32302F",
    banner_fg="#FABD2F",
    search_match_bg="#54421E",
    search_match_fg="#FABD2F",
    search_current_bg="#FE8019",
    search_current_fg="#1D2021",
)


THEMES: Dict[str, ThemePalette] = {
    palette.name: palette
    for palette in (
        LIGHT_THEME,
        DARK_THEME,
        CATPPUCCIN_MOCHA_THEME,
        CATPPUCCIN_LATTE_THEME,
        DRACULA_THEME,
        NORD_THEME,
        TOKYO_NIGHT_THEME,
        ONE_DARK_THEME,
        GRUVBOX_DARK_THEME,
    )
}

_THEME_ALIASES: Dict[str, str] = {
    "catppuccin": "catppuccin_mocha",
    "catppuccin_mocha": "catppuccin_mocha",
    "catppuccin_latte": "catppuccin_latte",
    "tokyo_night": "tokyo_night",
    "tokyonight": "tokyo_night",
    "one_dark": "one_dark",
    "onedark": "one_dark",
    "gruvbox": "gruvbox_dark",
    "gruvbox_dark": "gruvbox_dark",
}


def get_available_themes() -> List[ThemePalette]:
    """Return all built-in themes in display order."""
    return list(THEMES.values())


def get_palette(theme_name: str) -> ThemePalette:
    """Resolve a theme name or display label to its ThemePalette."""
    normalized = (theme_name or "").strip().lower().replace("-", "_").replace(" ", "_")
    normalized = _THEME_ALIASES.get(normalized, normalized)
    return THEMES.get(normalized, LIGHT_THEME)


def resolve_highlight_colors(
    fg_color: str, bg_color: str, palette: ThemePalette
) -> Tuple[str, str]:
    """Adapt built-in default highlight rule colors to match the active theme."""
    pair = (fg_color.strip().upper(), bg_color.strip().upper())
    if pair == _DEFAULT_ERROR_COLORS:
        return palette.hl_error_fg, palette.hl_error_bg
    if pair == _DEFAULT_INFO_COLORS:
        return palette.hl_info_fg, palette.hl_info_bg
    if pair == _DEFAULT_WARN_COLORS:
        return palette.hl_warn_fg, palette.hl_warn_bg
    return fg_color, bg_color


def _hex_to_colorref(hex_color: str) -> int:
    clean = hex_color.lstrip("#")
    r = int(clean[0:2], 16)
    g = int(clean[2:4], 16)
    b = int(clean[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_window_chrome(win: tk.Misc, palette: ThemePalette) -> None:
    """Apply Windows DWM dark mode and caption colors to a top-level window."""
    if sys.platform != "win32":
        return
    try:
        win.update_idletasks()
        hwnd = int(win.winfo_id())
        parent = ctypes.windll.user32.GetParent(hwnd)
        target = ctypes.c_void_p(parent or hwnd)
        dwmapi = ctypes.windll.dwmapi

        dark_val = ctypes.c_int(1 if palette.is_dark else 0)
        hr = dwmapi.DwmSetWindowAttribute(target, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val))
        if hr != 0:
            dwmapi.DwmSetWindowAttribute(target, 19, ctypes.byref(dark_val), ctypes.sizeof(dark_val))

        if palette.name == "light":
            caption = ctypes.c_uint(0xFFFFFFFF)
            text = ctypes.c_uint(0xFFFFFFFF)
        else:
            caption = ctypes.c_uint(_hex_to_colorref(palette.bg_root))
            text = ctypes.c_uint(_hex_to_colorref(palette.fg_primary))
        dwmapi.DwmSetWindowAttribute(target, 35, ctypes.byref(caption), ctypes.sizeof(caption))
        dwmapi.DwmSetWindowAttribute(target, 36, ctypes.byref(text), ctypes.sizeof(text))
    except Exception:
        pass


def apply_menu_theme(menu: tk.Menu, palette: ThemePalette) -> None:
    """Recursively style a tk.Menu and its cascaded submenus for the active palette."""
    if palette.name == "light":
        opts = {
            "bg": "SystemMenu",
            "fg": "SystemMenuText",
            "activebackground": "SystemHighlight",
            "activeforeground": "SystemHighlightText",
            "disabledforeground": "SystemDisabledText",
            "selectcolor": "SystemMenuText",
            "activeborderwidth": 1,
        }
    else:
        opts = {
            "bg": palette.bg_surface,
            "fg": palette.fg_primary,
            "activebackground": palette.selection_bg,
            "activeforeground": palette.selection_fg,
            "disabledforeground": palette.fg_muted,
            "selectcolor": palette.accent,
            "activeborderwidth": 0,
        }

    try:
        menu.configure(**opts)
    except tk.TclError:
        pass

    try:
        end_idx = menu.index(tk.END)
    except tk.TclError:
        return
    if end_idx is None:
        return

    for idx in range(end_idx + 1):
        try:
            if menu.type(idx) == "cascade":
                sub_name = menu.entrycget(idx, "menu")
                if sub_name:
                    sub_menu = menu.nametowidget(sub_name)
                    if isinstance(sub_menu, tk.Menu):
                        apply_menu_theme(sub_menu, palette)
        except tk.TclError:
            continue


def _configure_toggle_style(
    style: ttk.Style,
    style_name: str,
    bg_color: str,
    palette: ThemePalette,
) -> None:
    style.configure(
        style_name,
        background=bg_color,
        foreground=palette.fg_primary,
        indicatorbackground=palette.bg_editor,
        indicatorforeground=palette.accent_fg,
        upperbordercolor=palette.border,
        lowerbordercolor=palette.border,
        focuscolor=bg_color,
        focusthickness=0,
        padding=(2, 2),
    )
    style.map(
        style_name,
        background=[("active", bg_color), ("disabled", bg_color)],
        foreground=[("disabled", palette.fg_muted)],
        indicatorbackground=[("selected", palette.accent), ("disabled", palette.bg_surface)],
        indicatorforeground=[("selected", palette.accent_fg)],
        upperbordercolor=[("active", palette.accent), ("selected", palette.accent)],
        lowerbordercolor=[("active", palette.accent), ("selected", palette.accent)],
    )


def _refresh_combobox_popdowns(widget: tk.Misc, palette: ThemePalette) -> None:
    for child in widget.winfo_children():
        if isinstance(child, ttk.Combobox):
            try:
                popdown = widget.tk.call("ttk::combobox::PopdownWindow", child)
                widget.tk.call(
                    f"{popdown}.f.l",
                    "configure",
                    "-background",
                    palette.bg_elevated,
                    "-foreground",
                    palette.fg_primary,
                    "-selectbackground",
                    palette.selection_bg,
                    "-selectforeground",
                    palette.selection_fg,
                )
            except tk.TclError:
                pass
        _refresh_combobox_popdowns(child, palette)


def _apply_rounded_button_layout(
    root: tk.Tk,
    style: ttk.Style,
    style_name: str,
    fill_normal: str,
    border_normal: str,
    fill_active: str,
    border_active: str,
    fg_normal: str,
    fg_active: str,
    fg_disabled: str,
    padding: Tuple[int, int] = (9, 3),
    radius: int = 7,
) -> None:
    """Apply an anti-aliased 9-slice rounded-rectangle border to a ttk.Button style."""
    elem_name = f"{style_name}.rborder"
    normal_img = get_rounded_rect_image(root, 24, 24, radius, fill_normal, border_normal)
    active_img = get_rounded_rect_image(root, 24, 24, radius, fill_active, border_active)
    if not hasattr(root, "_rounded_style_imgs"):
        root._rounded_style_imgs = {}  # type: ignore[attr-defined]
    root._rounded_style_imgs[style_name] = (normal_img, active_img)  # type: ignore[attr-defined]

    # Create or recreate the image element via unique theme suffix to allow live theme switches
    safe_suffix = fill_normal.lstrip("#") + border_normal.lstrip("#") + fill_active.lstrip("#")
    uid_elem = f"{elem_name}.{safe_suffix}"
    if uid_elem not in style.element_names():
        try:
            style.element_create(
                uid_elem,
                "image",
                normal_img,
                ("active", active_img),
                ("pressed", active_img),
                border=radius + 1,
                sticky="nsew",
            )
        except tk.TclError:
            return
    style.layout(
        style_name,
        [
            (
                uid_elem,
                {
                    "sticky": "nsew",
                    "children": [
                        (
                            "Button.padding",
                            {
                                "sticky": "nsew",
                                "children": [("Button.label", {"sticky": "nsew"})],
                            },
                        )
                    ],
                },
            )
        ],
    )
    style.configure(
        style_name,
        background=fill_normal,
        foreground=fg_normal,
        padding=padding,
        anchor="center",
    )
    style.map(
        style_name,
        background=[("active", fill_active), ("pressed", fill_active)],
        foreground=[("active", fg_active), ("pressed", fg_active), ("disabled", fg_disabled)],
    )


def apply_ttk_theme(root: tk.Tk, palette: ThemePalette) -> None:
    """Configure ttk widget styles and window chrome to match the active palette."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=palette.bg_root)
    apply_window_chrome(root, palette)

    root.option_add("*TCombobox*Listbox.background", palette.bg_elevated)
    root.option_add("*TCombobox*Listbox.foreground", palette.fg_primary)
    root.option_add("*TCombobox*Listbox.selectBackground", palette.selection_bg)
    root.option_add("*TCombobox*Listbox.selectForeground", palette.selection_fg)

    style.configure("TFrame", background=palette.bg_root)
    style.configure("Surface.TFrame", background=palette.bg_surface)
    style.configure("StatusBar.TFrame", background=palette.bg_surface)
    style.configure("TLabel", background=palette.bg_root, foreground=palette.fg_primary)
    style.configure("Surface.TLabel", background=palette.bg_surface, foreground=palette.fg_primary)
    style.configure("Muted.TLabel", background=palette.bg_surface, foreground=palette.fg_muted)
    style.configure("StatusBar.TLabel", background=palette.bg_surface, foreground=palette.fg_muted)

    btn_bg = palette.bg_elevated if palette.is_dark else "#FFFFFF"
    tool_bg = palette.bg_elevated if palette.is_dark else "#FFFFFF"
    tool_hover = palette.selection_bg if palette.is_dark else "#EEF2F6"
    tool_border = palette.border if palette.is_dark else "#D4D8DF"

    # Clean standard flat TButton/Accent.TButton in dialogs (never inherit white rounded image!)
    style.configure(
        "TButton",
        background=btn_bg,
        foreground=palette.fg_primary,
        bordercolor=palette.border,
        lightcolor=btn_bg,
        darkcolor=btn_bg,
        focuscolor=palette.accent,
        relief="solid",
        padding=(10, 3),
    )
    style.map(
        "TButton",
        background=[("active", tool_hover), ("pressed", palette.selection_bg), ("disabled", palette.bg_surface)],
        foreground=[("active", palette.fg_primary), ("pressed", palette.selection_fg), ("disabled", palette.fg_muted)],
        bordercolor=[("active", palette.accent), ("focus", palette.accent)],
    )
    style.configure(
        "Accent.TButton",
        background=palette.accent,
        foreground=palette.accent_fg,
        bordercolor=palette.accent,
        lightcolor=palette.accent,
        darkcolor=palette.accent,
        focuscolor=palette.accent_fg,
        relief="solid",
        padding=(12, 3),
    )
    style.map(
        "Accent.TButton",
        background=[("active", palette.accent_hover), ("pressed", palette.accent_hover), ("disabled", palette.bg_surface)],
        foreground=[("active", palette.accent_fg), ("pressed", palette.accent_fg), ("disabled", palette.fg_muted)],
        bordercolor=[("active", palette.accent_hover)],
    )
    style.configure(
        "Tool.TButton",
        background=tool_bg,
        foreground=palette.fg_primary,
        bordercolor=tool_border,
        lightcolor=tool_bg,
        darkcolor=tool_bg,
        padding=(7, 3),
    )
    style.configure(
        "Pill.TButton",
        background=palette.bg_surface,
        foreground=palette.fg_muted,
        bordercolor=palette.border,
        padding=(7, 2),
    )
    style.configure(
        "PillActive.TButton",
        background=palette.accent,
        foreground=palette.accent_fg,
        bordercolor=palette.accent,
        padding=(7, 2),
    )

    _configure_toggle_style(style, "TCheckbutton", palette.bg_root, palette)
    _configure_toggle_style(style, "Surface.TCheckbutton", palette.bg_surface, palette)
    _configure_toggle_style(style, "TRadiobutton", palette.bg_root, palette)

    style.configure(
        "TLabelframe",
        background=palette.bg_root,
        foreground=palette.fg_primary,
        bordercolor=palette.border,
        lightcolor=palette.bg_root,
        darkcolor=palette.bg_root,
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "TLabelframe.Label",
        background=palette.bg_root,
        foreground=palette.accent,
    )

    style.configure(
        "TEntry",
        fieldbackground=palette.bg_editor,
        foreground=palette.fg_primary,
        insertcolor=palette.fg_primary,
        bordercolor=palette.border,
        lightcolor=palette.bg_editor,
        darkcolor=palette.bg_editor,
        selectbackground=palette.selection_bg,
        selectforeground=palette.selection_fg,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", palette.accent)],
        fieldbackground=[("disabled", palette.bg_surface)],
        foreground=[("disabled", palette.fg_muted)],
    )

    style.configure(
        "TCombobox",
        fieldbackground=palette.bg_editor,
        foreground=palette.fg_primary,
        background=palette.bg_elevated,
        arrowcolor=palette.fg_primary,
        bordercolor=palette.border,
        lightcolor=palette.bg_editor,
        darkcolor=palette.bg_editor,
        insertcolor=palette.fg_primary,
        selectbackground=palette.selection_bg,
        selectforeground=palette.selection_fg,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", palette.bg_editor), ("disabled", palette.bg_surface)],
        foreground=[("readonly", palette.fg_primary), ("disabled", palette.fg_muted)],
        selectbackground=[("readonly", "focus", palette.selection_bg), ("readonly", palette.bg_editor)],
        selectforeground=[("readonly", "focus", palette.selection_fg), ("readonly", palette.fg_primary)],
        background=[("active", palette.accent_hover), ("pressed", palette.accent)],
        arrowcolor=[("disabled", palette.fg_muted), ("!disabled", palette.fg_primary)],
        bordercolor=[("focus", palette.accent), ("active", palette.accent)],
    )

    style.configure(
        "TSpinbox",
        fieldbackground=palette.bg_editor,
        foreground=palette.fg_primary,
        background=palette.bg_elevated,
        arrowcolor=palette.fg_primary,
        bordercolor=palette.border,
        lightcolor=palette.bg_editor,
        darkcolor=palette.bg_editor,
        insertcolor=palette.fg_primary,
        selectbackground=palette.selection_bg,
        selectforeground=palette.selection_fg,
    )
    style.map(
        "TSpinbox",
        fieldbackground=[("disabled", palette.bg_surface)],
        foreground=[("disabled", palette.fg_muted)],
        background=[("active", palette.accent_hover), ("pressed", palette.accent)],
        arrowcolor=[("disabled", palette.fg_muted), ("!disabled", palette.fg_primary)],
        bordercolor=[("focus", palette.accent)],
    )

    for scroll_style in ("TScrollbar", "Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(
            scroll_style,
            troughcolor=palette.bg_root,
            background=palette.border,
            bordercolor=palette.bg_root,
            lightcolor=palette.border,
            darkcolor=palette.bg_surface,
            arrowcolor=palette.fg_muted,
            gripcount=0,
        )
        style.map(
            scroll_style,
            background=[("active", palette.fg_muted), ("pressed", palette.accent)],
            arrowcolor=[("active", palette.fg_primary), ("pressed", palette.accent_fg)],
        )

    style.configure(
        "Horizontal.TProgressbar",
        troughcolor=palette.bg_surface,
        background=palette.accent,
        bordercolor=palette.border,
        lightcolor=palette.accent,
        darkcolor=palette.accent,
        thickness=10,
    )

    style.configure(
        "TNotebook",
        background=palette.bg_root,
        bordercolor=palette.border,
        lightcolor=palette.bg_root,
        darkcolor=palette.bg_root,
        tabmargins=(2, 2, 2, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=palette.bg_surface,
        foreground=palette.fg_muted,
        bordercolor=palette.border,
        lightcolor=palette.bg_surface,
        darkcolor=palette.bg_surface,
        focuscolor=palette.bg_elevated,
        padding=(14, 6),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", palette.bg_elevated), ("active", palette.bg_elevated)],
        foreground=[("selected", palette.fg_primary), ("active", palette.fg_primary)],
        expand=[("selected", (1, 1, 1, 0))],
    )

    _refresh_combobox_popdowns(root, palette)


class ThemedMenuPopup:
    """Borderless themed popup menu mirroring a tk.Menu for non-native themes."""

    def __init__(
        self,
        master: tk.Misc,
        palette: ThemePalette,
        on_outside_click: Optional[Callable[[int, int], bool]] = None,
        on_close: Optional[Callable[[], None]] = None,
    ) -> None:
        self.master = master
        self.palette = palette
        self.on_outside_click = on_outside_click
        self.on_close = on_close
        self.active_popup: Optional[tk.Toplevel] = None
        self.active_subpopup: Optional[tk.Toplevel] = None

    @property
    def is_open(self) -> bool:
        return self.active_popup is not None

    def set_palette(self, palette: ThemePalette) -> None:
        self.palette = palette

    def show(self, menu: tk.Menu, x: int, y: int) -> None:
        self.close()
        self.active_popup = self._create_popup_window(menu, x, y, is_sub=False)
        try:
            self.active_popup.focus_set()
            self.active_popup.grab_set()
        except tk.TclError:
            pass

    def close(self) -> None:
        was_open = self.active_popup is not None or self.active_subpopup is not None
        for attr in ("active_subpopup", "active_popup"):
            win = getattr(self, attr, None)
            setattr(self, attr, None)
            if win is not None:
                try:
                    win.grab_release()
                except tk.TclError:
                    pass
                try:
                    win.destroy()
                except tk.TclError:
                    pass
        if was_open and self.on_close is not None:
            self.on_close()

    @staticmethod
    def _point_in_widget(widget: Optional[tk.Widget], x_root: int, y_root: int) -> bool:
        if widget is None:
            return False
        try:
            if not widget.winfo_exists():
                return False
            wx = widget.winfo_rootx()
            wy = widget.winfo_rooty()
            return (
                wx <= x_root <= wx + widget.winfo_width()
                and wy <= y_root <= wy + widget.winfo_height()
            )
        except tk.TclError:
            return False

    def _create_popup_window(
        self, menu: tk.Menu, x: int, y: int, is_sub: bool = False
    ) -> tk.Toplevel:
        root = self.master.winfo_toplevel()
        win = tk.Toplevel(root)
        win.withdraw()
        win.overrideredirect(True)
        win.transient(root)
        win.configure(bg=self.palette.border)

        inner = tk.Frame(win, bg=self.palette.bg_surface, padx=4, pady=4)
        inner.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

        def close_sub() -> None:
            if self.active_subpopup is not None:
                try:
                    self.active_subpopup.destroy()
                except tk.TclError:
                    pass
                self.active_subpopup = None

        end_idx = menu.index(tk.END)
        if end_idx is not None:
            for idx in range(end_idx + 1):
                item_type = menu.type(idx)
                if item_type == "separator":
                    tk.Frame(inner, bg=self.palette.border, height=1).pack(
                        fill=tk.X, padx=6, pady=4
                    )
                    continue

                label = str(menu.entrycget(idx, "label"))
                state = str(menu.entrycget(idx, "state"))
                disabled = state == tk.DISABLED
                accel = ""
                mark = "  "

                if item_type == "command":
                    accel = str(menu.entrycget(idx, "accelerator") or "")
                elif item_type == "checkbutton":
                    var_name = str(menu.entrycget(idx, "variable"))
                    onval = str(menu.entrycget(idx, "onvalue"))
                    if var_name and str(root.getvar(var_name)) == onval:
                        mark = "✓"
                elif item_type == "radiobutton":
                    var_name = str(menu.entrycget(idx, "variable"))
                    val = str(menu.entrycget(idx, "value"))
                    if var_name and str(root.getvar(var_name)) == val:
                        mark = "●"
                elif item_type == "cascade":
                    accel = "▸"

                row = tk.Frame(inner, bg=self.palette.bg_surface)
                row.pack(fill=tk.X)

                fg_color = self.palette.fg_muted if disabled else self.palette.fg_primary
                mark_color = self.palette.accent if mark.strip() else fg_color

                mark_lbl = tk.Label(
                    row,
                    text=mark,
                    width=2,
                    anchor="center",
                    bg=self.palette.bg_surface,
                    fg=fg_color if disabled else mark_color,
                    font=("Segoe UI", 9),
                    pady=3,
                )
                mark_lbl.pack(side=tk.LEFT)

                text_lbl = tk.Label(
                    row,
                    text=label,
                    anchor="w",
                    bg=self.palette.bg_surface,
                    fg=fg_color,
                    font=("Segoe UI", 9),
                    padx=2,
                    pady=3,
                )
                text_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

                accel_lbl = tk.Label(
                    row,
                    text=accel,
                    anchor="e",
                    bg=self.palette.bg_surface,
                    fg=self.palette.fg_muted,
                    font=("Segoe UI", 8),
                    padx=8,
                    pady=3,
                )
                accel_lbl.pack(side=tk.RIGHT)

                if disabled:
                    continue

                row_parts = (row, mark_lbl, text_lbl, accel_lbl)

                def set_hover(active: bool, parts=row_parts, m_col=mark_color) -> None:
                    if not parts[0].winfo_exists():
                        return
                    bg = self.palette.selection_bg if active else self.palette.bg_surface
                    fg = self.palette.selection_fg if active else self.palette.fg_primary
                    afg = self.palette.selection_fg if active else self.palette.fg_muted
                    parts[0].configure(bg=bg)
                    parts[1].configure(bg=bg, fg=fg if active else m_col)
                    parts[2].configure(bg=bg, fg=fg)
                    parts[3].configure(bg=bg, fg=afg)

                if item_type == "cascade":
                    sub_name = str(menu.entrycget(idx, "menu"))
                    sub_menu = menu.nametowidget(sub_name) if sub_name else None

                    def open_cascade(_e=None, r=row, sm=sub_menu, parts=row_parts) -> None:
                        close_sub()
                        set_hover(True, parts)
                        if isinstance(sm, tk.Menu):
                            sx = win.winfo_rootx() + win.winfo_width() - 2
                            sy = r.winfo_rooty() - 4
                            self.active_subpopup = self._create_popup_window(
                                sm, sx, sy, is_sub=True
                            )

                    for w in row_parts:
                        w.bind("<Enter>", open_cascade)
                        w.bind("<Leave>", lambda _e, p=row_parts: set_hover(False, p))
                        w.bind("<Button-1>", open_cascade)
                else:
                    def on_enter(_e=None, p=row_parts) -> None:
                        if not is_sub:
                            close_sub()
                        set_hover(True, p)

                    def on_click(_e=None, target_menu=menu, item_idx=idx) -> str:
                        self.close()
                        target_menu.invoke(item_idx)
                        return "break"

                    for w in row_parts:
                        w.bind("<Enter>", on_enter)
                        w.bind("<Leave>", lambda _e, p=row_parts: set_hover(False, p))
                        w.bind("<Button-1>", on_click)

        win.update_idletasks()
        pw = max(180, win.winfo_reqwidth())
        ph = win.winfo_reqheight()
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight() - 40
        px = max(0, min(x, sw - pw))
        py = max(0, min(y, sh - ph))
        win.geometry(f"{pw}x{ph}+{px}+{py}")
        win.deiconify()

        if not is_sub:
            def on_global_click(event: tk.Event) -> None:
                xr, yr = event.x_root, event.y_root
                if self._point_in_widget(self.active_popup, xr, yr) or self._point_in_widget(
                    self.active_subpopup, xr, yr
                ):
                    return
                self.close()
                if self.on_outside_click is not None:
                    self.on_outside_click(xr, yr)

            win.bind("<ButtonPress-1>", on_global_click)
            win.bind("<ButtonPress-3>", on_global_click)
            win.bind("<Escape>", lambda _e: self.close())
            win.bind(
                "<FocusOut>",
                lambda _e: root.after(
                    60,
                    lambda: self.close() if root.focus_get() is None else None,
                ),
            )
        return win


class Tooltip:
    """Lightweight hover tooltip balloon attached to any Tk/ttk widget."""

    def __init__(
        self,
        widget: tk.Widget,
        text: str,
        delay_ms: int = 380,
        position: str = "below",
    ) -> None:
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self.position = position
        self._job: Optional[str] = None
        self._win: Optional[tk.Toplevel] = None

        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")
        widget.bind("<Destroy>", self._on_destroy, add="+")

    def set_text(self, text: str) -> None:
        self.text = text

    def _schedule(self, _event: Optional[tk.Event] = None) -> None:
        self._cancel()
        if not self.text:
            return
        self._job = self.widget.after(self.delay_ms, self._show)

    def _cancel(self) -> None:
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _hide(self, _event: Optional[tk.Event] = None) -> None:
        self._cancel()
        if self._win is not None:
            try:
                self._win.destroy()
            except tk.TclError:
                pass
            self._win = None

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self.widget:
            self._hide()

    def _show(self) -> None:
        self._job = None
        if not self.text or not self.widget.winfo_exists():
            return
        try:
            if not self.widget.winfo_ismapped():
                return
        except tk.TclError:
            return
        self._hide()
        win = tk.Toplevel(self.widget.winfo_toplevel())
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        frame = tk.Frame(
            win,
            bg="#111827",
            highlightthickness=1,
            highlightbackground="#374151",
            padx=8,
            pady=4,
        )
        frame.pack()
        tk.Label(
            frame,
            text=self.text,
            bg="#111827",
            fg="#F8FAFC",
            font=("Segoe UI", 8),
        ).pack()
        win.update_idletasks()
        tw = win.winfo_reqwidth()
        th = win.winfo_reqheight()
        root = self.widget.winfo_toplevel()
        wx = self.widget.winfo_rootx() + (self.widget.winfo_width() - tw) // 2
        if self.position == "above":
            wy = self.widget.winfo_rooty() - th - 6
        else:
            wy = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        right_edge = min(win.winfo_screenwidth() - 6, root.winfo_rootx() + root.winfo_width() - 6)
        left_edge = max(6, root.winfo_rootx() + 6)
        sh = win.winfo_screenheight() - 40
        px = max(left_edge, min(wx, right_edge - tw))
        py = max(4, min(wy, sh - th - 4))
        win.geometry(f"+{px}+{py}")
        self._win = win


def attach_tooltip(
    widget: tk.Widget,
    text: str,
    position: str = "below",
) -> Tooltip:
    """Attach a hover tooltip balloon to `widget` and return the Tooltip handle."""
    return Tooltip(widget, text, position=position)
