"""UI themes and ttk styling for PulseTail."""

from __future__ import annotations

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk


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


DARK_THEME = ThemePalette(
    name="dark",
    bg_root="#0F172A",
    bg_surface="#1E293B",
    bg_elevated="#334155",
    bg_editor="#0B1120",
    bg_gutter="#111827",
    fg_primary="#F1F5F9",
    fg_muted="#94A3B8",
    fg_gutter="#64748B",
    accent="#38BDF8",
    accent_hover="#0EA5E9",
    border="#334155",
    status_unchanged="#22C55E",
    status_changed="#F59E0B",
    status_error="#EF4444",
    selection_bg="#1D4ED8",
    selection_fg="#FFFFFF",
    bg_empty="#1E293B",
    bg_info_bar="#334155",
)

LIGHT_THEME = ThemePalette(
    name="light",
    bg_root="#F0F0F0",
    bg_surface="#F0F0F0",
    bg_elevated="#FFFFFF",
    bg_editor="#FFFFFF",
    bg_gutter="#F5F5F5",
    fg_primary="#111111",
    fg_muted="#555555",
    fg_gutter="#808080",
    accent="#0066CC",
    accent_hover="#0052A3",
    border="#C8C8C8",
    status_unchanged="#2E7D32",
    status_changed="#ED6C02",
    status_error="#D32F2F",
    selection_bg="#CCE8FF",
    selection_fg="#111111",
    bg_empty="#A0A0A0",
    bg_info_bar="#FFF9C4",
)


def get_palette(theme_name: str) -> ThemePalette:
    return DARK_THEME if theme_name == "dark" else LIGHT_THEME


def apply_ttk_theme(root: tk.Tk, palette: ThemePalette) -> None:
    """Configure ttk widget styles to match the active palette."""
    style = ttk.Style(root)
    if palette.name == "light":
        for candidate in ("vista", "winnative", "clam"):
            if candidate in style.theme_names():
                style.theme_use(candidate)
                break
    else:
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

    root.configure(bg=palette.bg_root)

    style.configure("TFrame", background=palette.bg_root)
    style.configure("Surface.TFrame", background=palette.bg_surface)
    style.configure("TLabel", background=palette.bg_root, foreground=palette.fg_primary)
    style.configure("Surface.TLabel", background=palette.bg_surface, foreground=palette.fg_primary)
    style.configure("Muted.TLabel", background=palette.bg_surface, foreground=palette.fg_muted)
    style.configure("Tool.TButton", padding=(6, 2), relief="flat")

    if palette.name == "dark":
        style.configure(
            "TButton",
            background=palette.bg_elevated,
            foreground=palette.fg_primary,
            bordercolor=palette.border,
            padding=(6, 2),
        )
        style.map(
            "TButton",
            background=[("active", palette.accent_hover), ("pressed", palette.accent)],
            foreground=[("active", "#FFFFFF")],
        )
        style.configure(
            "Accent.TButton",
            background=palette.accent,
            foreground="#0F172A",
            padding=(6, 2),
        )
        style.map(
            "Accent.TButton",
            background=[("active", palette.accent_hover)],
        )
    else:
        style.configure("TButton", padding=(6, 2))
        style.configure("Accent.TButton", foreground=palette.fg_primary, padding=(6, 2))

    style.configure(
        "TCheckbutton",
        background=palette.bg_root,
        foreground=palette.fg_primary,
    )
    style.configure(
        "TRadiobutton",
        background=palette.bg_root,
        foreground=palette.fg_primary,
    )
    style.configure(
        "TLabelframe",
        background=palette.bg_root,
        foreground=palette.fg_primary,
        bordercolor=palette.border,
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
    )
    style.configure(
        "TCombobox",
        fieldbackground=palette.bg_editor,
        foreground=palette.fg_primary,
        background=palette.bg_elevated,
    )
