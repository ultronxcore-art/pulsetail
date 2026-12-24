"""True anti-aliased rounded button and pill widgets for Tkinter (zero square corners)."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, Optional, Tuple

from .icons import get_icon, get_rounded_rect_image


class RoundedButton(tk.Canvas):
    """Compact pill / rounded button rendered with a true RGBA anti-aliased PNG background."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str = "",
        icon_name: Optional[str] = None,
        icon_size: int = 14,
        command: Optional[Callable[[], None]] = None,
        parent_bg: str = "#FFFFFF",
        fill: str = "#FFFFFF",
        fill_hover: str = "#EEF2F6",
        border: str = "#D4D8DF",
        border_hover: str = "#0066CC",
        fg: str = "#111827",
        fg_hover: Optional[str] = None,
        icon_color: Optional[str] = None,
        icon_color_hover: Optional[str] = None,
        radius: int = 7,
        pad_x: int = 9,
        pad_y: int = 4,
        height: Optional[int] = None,
        font_spec: Tuple = ("Segoe UI", 9),
        cursor: str = "hand2",
        style_tag: str = "Tool.TButton",
    ) -> None:
        self._parent_bg = parent_bg
        self._text = text
        self._icon_name = icon_name
        self._icon_size = icon_size
        self._command = command
        self._fill = fill
        self._fill_hover = fill_hover
        self._border = border
        self._border_hover = border_hover
        self._fg = fg
        self._fg_hover = fg_hover if fg_hover is not None else fg
        self._icon_color = icon_color if icon_color is not None else fg
        self._icon_color_hover = (
            icon_color_hover if icon_color_hover is not None else self._fg_hover
        )
        self._radius = radius
        self._pad_x = pad_x
        self._pad_y = pad_y
        self._fixed_height = height
        self._font_spec = font_spec
        self._style_tag = style_tag
        self._hovered = False
        self._bg_img: Optional[tk.PhotoImage] = None
        self._icon_img: Optional[tk.PhotoImage] = None
        self._btn_w = 24
        self._btn_h = 24

        super().__init__(
            parent,
            width=self._btn_w,
            height=self._btn_h,
            bg=parent_bg,
            bd=0,
            highlightthickness=0,
            takefocus=0,
            cursor=cursor,
        )

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)
        self._redraw()

    def _measure(self) -> Tuple[int, int]:
        f = tkfont.Font(font=self._font_spec)
        tw = f.measure(self._text) if self._text else 0
        th = f.metrics("linespace")
        has_icon = bool(self._icon_name)
        has_text = bool(self._text)
        gap = 5 if (has_icon and has_text) else 0
        iw = self._icon_size if has_icon else 0
        ih = self._icon_size if has_icon else 0
        w = self._pad_x * 2 + iw + gap + tw
        h = self._fixed_height if self._fixed_height is not None else max(th, ih) + self._pad_y * 2
        return max(w, h if not has_text else w), max(18, h)

    def _redraw(self) -> None:
        w, h = self._measure()
        self._btn_w, self._btn_h = w, h
        super().configure(width=w, height=h, bg=self._parent_bg)
        self.delete("all")

        fill = self._fill_hover if self._hovered else self._fill
        border = self._border_hover if self._hovered else self._border
        fg = self._fg_hover if self._hovered else self._fg
        ic = self._icon_color_hover if self._hovered else self._icon_color

        self._bg_img = get_rounded_rect_image(self, w, h, self._radius, fill, border)
        self.create_image(0, 0, image=self._bg_img, anchor="nw")

        cy = h * 0.5
        if self._icon_name and self._text:
            f = tkfont.Font(font=self._font_spec)
            tw = f.measure(self._text)
            total = self._icon_size + 5 + tw
            x0 = (w - total) * 0.5
            self._icon_img = get_icon(self, self._icon_name, ic, size=self._icon_size)
            if self._icon_img is not None:
                self.create_image(round(x0 + self._icon_size * 0.5), round(cy), image=self._icon_img, anchor="center")
            self.create_text(
                round(x0 + self._icon_size + 5),
                round(cy),
                text=self._text,
                fill=fg,
                font=self._font_spec,
                anchor="w",
            )
        elif self._icon_name:
            self._icon_img = get_icon(self, self._icon_name, ic, size=self._icon_size)
            if self._icon_img is not None:
                self.create_image(round(w * 0.5), round(cy), image=self._icon_img, anchor="center")
        elif self._text:
            self.create_text(
                round(w * 0.5),
                round(cy),
                text=self._text,
                fill=fg,
                font=self._font_spec,
                anchor="center",
            )

    def _on_enter(self, _event: tk.Event) -> None:
        if not self._hovered:
            self._hovered = True
            self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        if self._hovered:
            self._hovered = False
            self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        if 0 <= event.x <= self._btn_w and 0 <= event.y <= self._btn_h:
            if self._command is not None:
                self._command()

    def invoke(self) -> None:
        if self._command is not None:
            self._command()

    def update_appearance(
        self,
        *,
        text: Optional[str] = None,
        icon_name: Optional[str] = None,
        parent_bg: Optional[str] = None,
        fill: Optional[str] = None,
        fill_hover: Optional[str] = None,
        border: Optional[str] = None,
        border_hover: Optional[str] = None,
        fg: Optional[str] = None,
        fg_hover: Optional[str] = None,
        icon_color: Optional[str] = None,
        icon_color_hover: Optional[str] = None,
        font_spec: Optional[Tuple] = None,
        style_tag: Optional[str] = None,
    ) -> None:
        if text is not None:
            self._text = text
        if icon_name is not None:
            self._icon_name = icon_name
        if parent_bg is not None:
            self._parent_bg = parent_bg
        if fill is not None:
            self._fill = fill
        if fill_hover is not None:
            self._fill_hover = fill_hover
        if border is not None:
            self._border = border
        if border_hover is not None:
            self._border_hover = border_hover
        if fg is not None:
            self._fg = fg
            if fg_hover is None:
                self._fg_hover = fg
        if fg_hover is not None:
            self._fg_hover = fg_hover
        if icon_color is not None:
            self._icon_color = icon_color
            if icon_color_hover is None:
                self._icon_color_hover = icon_color
        if icon_color_hover is not None:
            self._icon_color_hover = icon_color_hover
        if font_spec is not None:
            self._font_spec = font_spec
        if style_tag is not None:
            self._style_tag = style_tag
        self._redraw()

    def keys(self):  # type: ignore[override]
        return list(super().keys()) + ["text", "style"]

    def cget(self, key: str):  # type: ignore[override]
        if key == "text":
            return self._text
        if key == "style":
            return self._style_tag
        return super().cget(key)
