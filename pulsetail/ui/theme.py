"""UI themes and ttk styling for PulseTail."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
import sys
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Tuple

from .icons import (
    get_checkbox_image,
    get_rounded_pill_padded_image,
    get_rounded_rect_image,
)


_DEFAULT_ERROR_COLORS = ("#800000", "#FFD2D2")
_DEFAULT_INFO_COLORS = ("#055160", "#CFF4FC")
_DEFAULT_WARN_COLORS = ("#F8FAFC", "#7F1D1D")
_ACTIVE_PALETTE: Optional["ThemePalette"] = None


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


def apply_popup_rounding(
    win: tk.Misc,
    palette: ThemePalette,
    radius: int = 8,
) -> bool:
    """Apply rounded corners (and border on Windows 11 DWM) to a popup/menu window.

    Returns True when DWM handled both rounding and border natively.
    """
    if sys.platform != "win32":
        return False
    try:
        win.update_idletasks()
        hwnd = int(win.winfo_id())
        parent = ctypes.windll.user32.GetParent(hwnd)
        target_hwnd = parent or hwnd
        target = ctypes.c_void_p(target_hwnd)
        dwmapi = ctypes.windll.dwmapi

        # Windows 11: DWMWA_WINDOW_CORNER_PREFERENCE (33) = DWMWCP_ROUND (2)
        corner = ctypes.c_int(2)
        hr_corner = dwmapi.DwmSetWindowAttribute(
            target, 33, ctypes.byref(corner), ctypes.sizeof(corner)
        )
        if hr_corner == 0:
            border_color = ctypes.c_uint(_hex_to_colorref(palette.border))
            hr_border = dwmapi.DwmSetWindowAttribute(
                target, 34, ctypes.byref(border_color), ctypes.sizeof(border_color)
            )
            if hr_border == 0:
                return True
            return False

        # Fallback for Windows 10: clip window to a rounded rectangle region
        w = max(1, win.winfo_width())
        h = max(1, win.winfo_height())
        rgn = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, radius * 2, radius * 2)
        if rgn:
            ctypes.windll.user32.SetWindowRgn(target_hwnd, rgn, True)
    except Exception:
        pass
    return False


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
    root: tk.Tk,
    style: ttk.Style,
    style_name: str,
    bg_color: str,
    palette: ThemePalette,
) -> None:
    if "Checkbutton" in style_name:
        off_img = get_checkbox_image(
            root, 15, palette.bg_editor, palette.border, None, radius=4, pad_right=6
        )
        off_hover_img = get_checkbox_image(
            root, 15, palette.bg_editor, palette.accent, None, radius=4, pad_right=6
        )
        on_img = get_checkbox_image(
            root, 15, palette.accent, palette.accent, palette.accent_fg, radius=4, pad_right=6
        )
        on_hover_img = get_checkbox_image(
            root, 15, palette.accent_hover, palette.accent_hover, palette.accent_fg, radius=4, pad_right=6
        )
        dis_off_img = get_checkbox_image(
            root, 15, palette.bg_surface, palette.border, None, radius=4, pad_right=6
        )
        dis_on_img = get_checkbox_image(
            root, 15, palette.bg_surface, palette.border, palette.fg_muted, radius=4, pad_right=6
        )

        if not hasattr(root, "_rounded_style_imgs"):
            root._rounded_style_imgs = {}  # type: ignore[attr-defined]
        root._rounded_style_imgs[style_name] = (  # type: ignore[attr-defined]
            off_img,
            off_hover_img,
            on_img,
            on_hover_img,
            dis_off_img,
            dis_on_img,
        )

        safe_suffix = (
            palette.bg_editor.lstrip("#")
            + palette.border.lstrip("#")
            + palette.accent.lstrip("#")
            + palette.accent_fg.lstrip("#")
        )
        uid_elem = f"{style_name}.cb.{safe_suffix}"
        if uid_elem not in style.element_names():
            try:
                style.element_create(
                    uid_elem,
                    "image",
                    off_img,
                    ("selected", "disabled", dis_on_img),
                    ("disabled", dis_off_img),
                    ("selected", "active", on_hover_img),
                    ("selected", on_img),
                    ("active", off_hover_img),
                    sticky="",
                )
            except tk.TclError:
                uid_elem = ""
        if uid_elem:
            style.layout(
                style_name,
                [
                    (
                        "Checkbutton.padding",
                        {
                            "sticky": "nswe",
                            "children": [
                                (uid_elem, {"side": "left", "sticky": ""}),
                                (
                                    "Checkbutton.focus",
                                    {
                                        "side": "left",
                                        "sticky": "w",
                                        "children": [("Checkbutton.label", {"sticky": "nswe"})],
                                    },
                                ),
                            ],
                        },
                    )
                ],
            )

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


def refresh_combobox_popdowns(widget: tk.Misc, palette: ThemePalette) -> None:
    """Style and round all ttk.Combobox dropdown popdowns under ``widget``."""
    for child in widget.winfo_children():
        if isinstance(child, ttk.Combobox):
            try:
                popdown = widget.tk.call("ttk::combobox::PopdownWindow", child)
                widget.tk.call(
                    f"{popdown}.f",
                    "configure",
                    "-relief",
                    "flat",
                    "-borderwidth",
                    0,
                    "-background",
                    palette.bg_elevated,
                )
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
                    "-borderwidth",
                    0,
                    "-highlightthickness",
                    0,
                )
                try:
                    pop_win = widget.nametowidget(str(popdown))
                    pop_win.configure(bg=palette.bg_elevated)

                    def _round_pop(_e=None, pw=pop_win, pal=palette) -> None:
                        try:
                            pw.after_idle(
                                lambda: apply_popup_rounding(pw, pal, radius=6)
                            )
                        except tk.TclError:
                            pass

                    # Re-apply rounding every time the popdown maps (Windows needs live size/HWND).
                    pop_win.bind("<Map>", _round_pop)
                    _round_pop()
                except (tk.TclError, KeyError):
                    pass
            except tk.TclError:
                pass
        refresh_combobox_popdowns(child, palette)


_refresh_combobox_popdowns = refresh_combobox_popdowns


def _configure_notebook_style(
    root: tk.Tk, style: ttk.Style, palette: ThemePalette
) -> None:
    """Style ttk.Notebook and its tabs as compact spaced rounded pills."""
    style.configure(
        "TNotebook",
        background=palette.bg_root,
        bordercolor=palette.border,
        lightcolor=palette.bg_root,
        darkcolor=palette.bg_root,
        borderwidth=1,
        tabmargins=(0, 0, 0, 4),
    )

    tab_fill = palette.bg_surface
    tab_active_fill = palette.bg_elevated
    tab_sel_fill = palette.accent
    tab_border = palette.border
    tab_active_border = palette.accent
    tab_sel_border = palette.accent
    radius = 5
    gap_x = 2
    gap_y = 0

    normal_img = get_rounded_pill_padded_image(
        root, 20, 20, radius, tab_fill, tab_border, pad_x=gap_x, pad_y=gap_y
    )
    active_img = get_rounded_pill_padded_image(
        root, 20, 20, radius, tab_active_fill, tab_active_border, pad_x=gap_x, pad_y=gap_y
    )
    selected_img = get_rounded_pill_padded_image(
        root, 20, 20, radius, tab_sel_fill, tab_sel_border, pad_x=gap_x, pad_y=gap_y
    )

    if not hasattr(root, "_rounded_style_imgs"):
        root._rounded_style_imgs = {}  # type: ignore[attr-defined]
    root._rounded_style_imgs["TNotebook.Tab"] = (  # type: ignore[attr-defined]
        normal_img,
        active_img,
        selected_img,
    )

    safe_suffix = (
        tab_fill.lstrip("#")
        + tab_sel_fill.lstrip("#")
        + tab_border.lstrip("#")
        + tab_sel_border.lstrip("#")
    )
    uid_elem = f"TNotebook.Tab.pill.{safe_suffix}"
    if uid_elem not in style.element_names():
        try:
            style.element_create(
                uid_elem,
                "image",
                normal_img,
                ("selected", selected_img),
                ("active", active_img),
                border=(radius + gap_x, radius),
                sticky="nsew",
            )
        except tk.TclError:
            uid_elem = ""

    if uid_elem:
        style.layout(
            "TNotebook.Tab",
            [
                (
                    uid_elem,
                    {
                        "sticky": "nsew",
                        "children": [
                            (
                                "Notebook.padding",
                                {
                                    "sticky": "nsew",
                                    "children": [("Notebook.label", {"sticky": "nsew"})],
                                },
                            )
                        ],
                    },
                )
            ],
        )

    style.configure(
        "TNotebook.Tab",
        background=tab_fill,
        foreground=palette.fg_muted,
        bordercolor=tab_border,
        lightcolor=tab_fill,
        darkcolor=tab_fill,
        focuscolor=tab_sel_fill,
        font=("Segoe UI", 9),
        padding=(8, 2),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", tab_sel_fill), ("active", tab_active_fill)],
        foreground=[("selected", palette.accent_fg), ("active", palette.fg_primary)],
        bordercolor=[("selected", tab_sel_border), ("active", tab_active_border)],
        expand=[("selected", (0, 0, 0, 0))],
    )


def _configure_rounded_combobox_style(
    root: tk.Tk, style: ttk.Style, palette: ThemePalette
) -> None:
    """Apply a compact anti-aliased rounded 9-slice border to ttk.Combobox widgets."""
    radius = 5
    normal_img = get_rounded_rect_image(root, 22, 22, radius, palette.bg_editor, palette.border)
    focus_img = get_rounded_rect_image(root, 22, 22, radius, palette.bg_editor, palette.accent)
    dis_img = get_rounded_rect_image(root, 22, 22, radius, palette.bg_surface, palette.border)

    if not hasattr(root, "_rounded_style_imgs"):
        root._rounded_style_imgs = {}  # type: ignore[attr-defined]
    root._rounded_style_imgs["TCombobox"] = (normal_img, focus_img, dis_img)  # type: ignore[attr-defined]

    safe_suffix = (
        palette.bg_editor.lstrip("#")
        + palette.border.lstrip("#")
        + palette.accent.lstrip("#")
        + palette.bg_surface.lstrip("#")
    )
    uid_elem = f"TCombobox.rborder.{safe_suffix}"
    if uid_elem not in style.element_names():
        try:
            style.element_create(
                uid_elem,
                "image",
                normal_img,
                ("disabled", dis_img),
                ("focus", focus_img),
                ("active", focus_img),
                border=radius + 1,
                sticky="nsew",
            )
        except tk.TclError:
            uid_elem = ""

    if uid_elem:
        style.layout(
            "TCombobox",
            [
                (
                    uid_elem,
                    {
                        "sticky": "nswe",
                        "children": [
                            (
                                "Combobox.padding",
                                {
                                    "expand": "1",
                                    "sticky": "nswe",
                                    "children": [
                                        (
                                            "Combobox.downarrow",
                                            {"side": "right", "sticky": "ns"},
                                        ),
                                        (
                                            "Combobox.textarea",
                                            {"sticky": "nswe"},
                                        ),
                                    ],
                                },
                            ),
                        ],
                    },
                )
            ],
        )


def apply_ttk_theme(root: tk.Tk, palette: ThemePalette) -> None:
    """Configure ttk widget styles and window chrome to match the active palette."""
    global _ACTIVE_PALETTE
    _ACTIVE_PALETTE = palette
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

    _configure_toggle_style(root, style, "TCheckbutton", palette.bg_root, palette)
    _configure_toggle_style(root, style, "Surface.TCheckbutton", palette.bg_surface, palette)
    _configure_toggle_style(root, style, "TRadiobutton", palette.bg_root, palette)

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

    _configure_rounded_combobox_style(root, style, palette)
    style.configure(
        "TCombobox",
        fieldbackground=palette.bg_editor,
        foreground=palette.fg_primary,
        background=palette.bg_editor,
        arrowcolor=palette.fg_muted,
        bordercolor=palette.bg_editor,
        lightcolor=palette.bg_editor,
        darkcolor=palette.bg_editor,
        borderwidth=0,
        relief="flat",
        insertcolor=palette.fg_primary,
        selectbackground=palette.selection_bg,
        selectforeground=palette.selection_fg,
        padding=(6, 1, 2, 1),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", palette.bg_editor), ("disabled", palette.bg_surface)],
        foreground=[("readonly", palette.fg_primary), ("disabled", palette.fg_muted)],
        selectbackground=[("readonly", "focus", palette.selection_bg), ("readonly", palette.bg_editor)],
        selectforeground=[("readonly", "focus", palette.selection_fg), ("readonly", palette.fg_primary)],
        background=[("active", palette.bg_editor), ("pressed", palette.bg_editor)],
        bordercolor=[("active", palette.bg_editor), ("pressed", palette.bg_editor), ("focus", palette.bg_editor)],
        arrowcolor=[("disabled", palette.fg_muted), ("active", palette.accent), ("!disabled", palette.fg_primary)],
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

    _configure_notebook_style(root, style, palette)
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

        # Invoke tk.Menu postcommand so dynamic submenus (e.g. Highlight Presets) stay current.
        try:
            postcmd = str(menu.cget("postcommand") or "")
            if postcmd:
                menu.tk.call(postcmd)
        except tk.TclError:
            pass

        active_cascade_parts: List[Optional[Tuple[tk.Widget, ...]]] = [None]

        def _paint_row(parts: Tuple[tk.Widget, ...], active: bool, m_col: str) -> None:
            row_cv = parts[0]
            if not row_cv.winfo_exists():
                return
            bg = self.palette.selection_bg if active else self.palette.bg_surface
            fg = self.palette.selection_fg if active else self.palette.fg_primary
            afg = self.palette.selection_fg if active else self.palette.fg_muted
            if isinstance(row_cv, tk.Canvas):
                row_cv.delete("hover_bg")
                if active:
                    rw = max(24, int(row_cv.winfo_width()) or int(row_cv.winfo_reqwidth()))
                    rh = max(18, int(row_cv.winfo_height()) or int(row_cv.winfo_reqheight()))
                    h_img = get_rounded_rect_image(row_cv, rw, rh, 6, bg, bg)
                    row_cv._hover_img = h_img  # type: ignore[attr-defined]
                    row_cv.create_image(0, 0, image=h_img, anchor="nw", tags="hover_bg")
                    row_cv.tag_lower("hover_bg")
            else:
                row_cv.configure(bg=bg)
            parts[1].configure(bg=bg)
            parts[2].configure(bg=bg, fg=fg if active else m_col)
            parts[3].configure(bg=bg, fg=fg)
            parts[4].configure(bg=bg, fg=afg)

        def close_sub() -> None:
            if self.active_subpopup is not None:
                try:
                    self.active_subpopup.destroy()
                except tk.TclError:
                    pass
                self.active_subpopup = None
            prev_parts = active_cascade_parts[0]
            active_cascade_parts[0] = None
            if prev_parts is not None:
                _paint_row(prev_parts, False, self.palette.fg_primary)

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

                row = tk.Canvas(
                    inner,
                    bg=self.palette.bg_surface,
                    bd=0,
                    highlightthickness=0,
                    height=26,
                )
                row.pack(fill=tk.X, padx=2, pady=1)

                row_body = tk.Frame(row, bg=self.palette.bg_surface, bd=0, highlightthickness=0)

                fg_color = self.palette.fg_muted if disabled else self.palette.fg_primary
                mark_color = self.palette.accent if mark.strip() else fg_color

                mark_lbl = tk.Label(
                    row_body,
                    text=mark,
                    width=2,
                    anchor="center",
                    bg=self.palette.bg_surface,
                    fg=fg_color if disabled else mark_color,
                    font=("Segoe UI", 9),
                    pady=2,
                )
                mark_lbl.pack(side=tk.LEFT)

                text_lbl = tk.Label(
                    row_body,
                    text=label,
                    anchor="w",
                    bg=self.palette.bg_surface,
                    fg=fg_color,
                    font=("Segoe UI", 9),
                    padx=2,
                    pady=2,
                )
                text_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

                accel_lbl = tk.Label(
                    row_body,
                    text=accel,
                    anchor="e",
                    bg=self.palette.bg_surface,
                    fg=self.palette.fg_muted,
                    font=("Segoe UI", 8),
                    padx=8,
                    pady=2,
                )
                accel_lbl.pack(side=tk.RIGHT)

                row_body.update_idletasks()
                rw_req = max(172, row_body.winfo_reqwidth() + 12)
                row.configure(width=rw_req, height=26)
                row.create_window(6, 13, window=row_body, anchor="w", tags="row_win")
                row.bind(
                    "<Configure>",
                    lambda e, c=row: c.itemconfigure("row_win", width=max(100, e.width - 12)),
                )

                if disabled:
                    continue

                row_parts = (row, row_body, mark_lbl, text_lbl, accel_lbl)

                def set_hover(active: bool, parts=row_parts, m_col=mark_color) -> None:
                    _paint_row(parts, active, m_col)

                if item_type == "cascade":
                    sub_name = str(menu.entrycget(idx, "menu"))
                    sub_menu = menu.nametowidget(sub_name) if sub_name else None

                    def open_cascade(_e=None, r=row, sm=sub_menu, parts=row_parts) -> None:
                        if active_cascade_parts[0] is not parts:
                            close_sub()
                            active_cascade_parts[0] = parts
                            set_hover(True, parts)
                            if isinstance(sm, tk.Menu):
                                sx = win.winfo_rootx() + win.winfo_width() - 2
                                sy = r.winfo_rooty() - 4
                                sub_win = self._create_popup_window(
                                    sm, sx, sy, is_sub=True
                                )
                                sw = sub_win.winfo_screenwidth()
                                sub_w = sub_win.winfo_width()
                                if sx + sub_w > sw:
                                    alt_x = max(0, win.winfo_rootx() - sub_w + 2)
                                    sub_win.geometry(f"+{alt_x}+{sub_win.winfo_y()}")
                                try:
                                    sub_win.lift(win)
                                except tk.TclError:
                                    pass
                                self.active_subpopup = sub_win

                    def on_cascade_leave(_e=None, p=row_parts) -> None:
                        if active_cascade_parts[0] is not p:
                            set_hover(False, p)

                    for w in row_parts:
                        w.bind("<Enter>", open_cascade)
                        w.bind("<Leave>", on_cascade_leave)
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
        if apply_popup_rounding(win, self.palette, radius=8):
            inner.pack_configure(padx=0, pady=0)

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
        p = _ACTIVE_PALETTE or LIGHT_THEME
        tip_bg = p.bg_elevated
        tip_bd = p.border
        tip_fg = p.fg_primary
        frame = tk.Frame(
            win,
            bg=tip_bg,
            highlightthickness=1,
            highlightbackground=tip_bd,
            padx=8,
            pady=4,
        )
        frame.pack()
        tk.Label(
            frame,
            text=self.text,
            bg=tip_bg,
            fg=tip_fg,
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
        if apply_popup_rounding(win, p, radius=6):
            frame.configure(highlightthickness=0)
        self._win = win


def attach_tooltip(
    widget: tk.Widget,
    text: str,
    position: str = "below",
) -> Tooltip:
    """Attach a hover tooltip balloon to `widget` and return the Tooltip handle."""
    return Tooltip(widget, text, position=position)
