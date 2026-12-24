"""Pure-Python anti-aliased Lucide-style RGBA PNG icons & rounded pill backgrounds (zero deps)."""

from __future__ import annotations

import math
import struct
import tkinter as tk
from typing import Dict, List, Optional, Tuple
import zlib


def _parse_hex(hex_color: str) -> Tuple[int, int, int]:
    clean = hex_color.lstrip("#")
    if len(clean) == 3:
        clean = "".join(c * 2 for c in clean)
    try:
        return int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16)
    except ValueError:
        return 180, 190, 210


def _dist_seg(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    vx, vy = x2 - x1, y2 - y1
    wx, wy = px - x1, py - y1
    c1 = vx * wx + vy * wy
    if c1 <= 0.0:
        return math.hypot(px - x1, py - y1)
    c2 = vx * vx + vy * vy
    if c2 <= c1:
        return math.hypot(px - x2, py - y2)
    b = c1 / c2
    return math.hypot(px - (x1 + b * vx), py - (y1 + b * vy))


def _dist_arc(
    px: float,
    py: float,
    cx: float,
    cy: float,
    r: float,
    a_start_deg: float,
    a_end_deg: float,
) -> float:
    dx, dy = px - cx, py - cy
    ang = math.degrees(math.atan2(dy, dx)) % 360.0
    s = a_start_deg % 360.0
    e = a_end_deg % 360.0
    span = (e - s) % 360.0
    rel = (ang - s) % 360.0
    if span == 0.0 or rel <= span:
        return abs(math.hypot(dx, dy) - r)
    x1, y1 = cx + r * math.cos(math.radians(s)), cy + r * math.sin(math.radians(s))
    x2, y2 = cx + r * math.cos(math.radians(e)), cy + r * math.sin(math.radians(e))
    return min(math.hypot(px - x1, py - y1), math.hypot(px - x2, py - y2))


def _dist_rounded_rect(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float, r: float
) -> float:
    cx, cy = (x1 + x2) * 0.5, (y1 + y2) * 0.5
    hx, hy = max(0.0, (x2 - x1) * 0.5 - r), max(0.0, (y2 - y1) * 0.5 - r)
    dx = abs(px - cx) - hx
    dy = abs(py - cy) - hy
    return math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0) - r


def _encode_rgba_png(w: int, h: int, raw: bytes) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )


class _CanvasSDF:
    """Fast SDF rasterizer with bounding-box culling for 16x16 Lucide-style icons."""

    def __init__(self, size: int = 16, stroke: float = 1.25) -> None:
        self.size = size
        self.stroke = stroke
        self._buf: List[float] = [0.0] * (size * size)

    def _bbox(self, x1: float, y1: float, x2: float, y2: float, pad: float) -> Tuple[int, int, int, int]:
        s = self.size
        bx0 = max(0, int(math.floor(min(x1, x2) - pad)))
        bx1 = min(s, int(math.ceil(max(x1, x2) + pad)))
        by0 = max(0, int(math.floor(min(y1, y2) - pad)))
        by1 = min(s, int(math.ceil(max(y1, y2) + pad)))
        return bx0, bx1, by0, by1

    def _blend_dist(self, d: float, idx: int, half_w: float) -> None:
        cov = max(0.0, min(1.0, half_w + 0.55 - d))
        if cov > self._buf[idx]:
            self._buf[idx] = cov

    def line(self, x1: float, y1: float, x2: float, y2: float, width: Optional[float] = None) -> None:
        hw = (width if width is not None else self.stroke) * 0.5
        s = self.size
        bx0, bx1, by0, by1 = self._bbox(x1, y1, x2, y2, hw + 1.0)
        for y in range(by0, by1):
            py = y + 0.5
            row = y * s
            for x in range(bx0, bx1):
                self._blend_dist(_dist_seg(x + 0.5, py, x1, y1, x2, y2), row + x, hw)

    def polyline(
        self,
        pts: List[Tuple[float, float]],
        closed: bool = False,
        width: Optional[float] = None,
    ) -> None:
        n = len(pts)
        for i in range(n - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width)
        if closed and n >= 2:
            self.line(pts[-1][0], pts[-1][1], pts[0][0], pts[0][1], width)

    def circle(
        self, cx: float, cy: float, r: float, filled: bool = False, width: Optional[float] = None
    ) -> None:
        hw = (width if width is not None else self.stroke) * 0.5
        s = self.size
        pad = r + hw + 1.0
        bx0, bx1, by0, by1 = self._bbox(cx, cy, cx, cy, pad)
        for y in range(by0, by1):
            py = y + 0.5
            row = y * s
            for x in range(bx0, bx1):
                dist = math.hypot(x + 0.5 - cx, py - cy) - r
                if filled:
                    cov = max(0.0, min(1.0, 0.55 - dist))
                    idx = row + x
                    if cov > self._buf[idx]:
                        self._buf[idx] = cov
                else:
                    self._blend_dist(abs(dist), row + x, hw)

    def arc(
        self,
        cx: float,
        cy: float,
        r: float,
        a_start_deg: float,
        a_end_deg: float,
        width: Optional[float] = None,
    ) -> None:
        hw = (width if width is not None else self.stroke) * 0.5
        s = self.size
        bx0, bx1, by0, by1 = self._bbox(cx, cy, cx, cy, r + hw + 1.0)
        for y in range(by0, by1):
            py = y + 0.5
            row = y * s
            for x in range(bx0, bx1):
                d = _dist_arc(x + 0.5, py, cx, cy, r, a_start_deg, a_end_deg)
                self._blend_dist(d, row + x, hw)

    def round_rect(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        r: float = 1.8,
        width: Optional[float] = None,
    ) -> None:
        hw = (width if width is not None else self.stroke) * 0.5
        s = self.size
        bx0, bx1, by0, by1 = self._bbox(x1, y1, x2, y2, hw + 1.0)
        for y in range(by0, by1):
            py = y + 0.5
            row = y * s
            for x in range(bx0, bx1):
                d = abs(_dist_rounded_rect(x + 0.5, py, x1, y1, x2, y2, r))
                self._blend_dist(d, row + x, hw)

    def to_png_bytes(self, color_hex: str) -> bytes:
        r, g, b = _parse_hex(color_hex)
        s = self.size
        raw = bytearray()
        for y in range(s):
            raw.append(0)
            row_off = y * s
            for x in range(s):
                a = int(round(self._buf[row_off + x] * 255.0))
                raw.extend((r, g, b, a))
        return _encode_rgba_png(s, s, bytes(raw))


def _draw_icon(name: str, size: int = 16) -> Optional[_CanvasSDF]:
    sc = size / 16.0
    c = _CanvasSDF(size=size, stroke=1.25 * sc)

    def pt(x: float, y: float) -> Tuple[float, float]:
        return (x * sc, y * sc)

    if name == "open":
        c.polyline(
            [
                pt(2.4, 5.2),
                pt(2.4, 3.6),
                pt(6.2, 3.6),
                pt(7.6, 5.2),
                pt(13.6, 5.2),
                pt(13.6, 12.6),
                pt(2.4, 12.6),
            ],
            closed=True,
        )
    elif name == "reload":
        c.arc(8.0 * sc, 8.0 * sc, 4.9 * sc, 35, 315)
        c.polyline([pt(10.6, 2.8), pt(12.2, 5.1), pt(9.4, 5.4)])
    elif name == "clear":
        c.line(*pt(2.8, 4.4), *pt(13.2, 4.4))
        c.polyline([pt(6.0, 4.4), pt(6.0, 2.8), pt(10.0, 2.8), pt(10.0, 4.4)])
        c.polyline([pt(4.0, 4.4), pt(4.6, 13.0), pt(11.4, 13.0), pt(12.0, 4.4)])
        c.line(*pt(6.7, 7.0), *pt(6.7, 10.6), width=1.1 * sc)
        c.line(*pt(9.3, 7.0), *pt(9.3, 10.6), width=1.1 * sc)
    elif name == "follow":
        c.line(*pt(8.0, 2.8), *pt(8.0, 12.2))
        c.polyline([pt(4.3, 8.8), pt(8.0, 12.6), pt(11.7, 8.8)])
    elif name == "highlight":
        c.polyline([pt(3.0, 13.0), pt(3.8, 9.8), pt(10.8, 2.8), pt(13.2, 5.2), pt(6.2, 12.2)], closed=True)
        c.line(*pt(2.6, 13.6), *pt(12.8, 13.6), width=1.15 * sc)
    elif name == "split":
        c.round_rect(2.2 * sc, 2.6 * sc, 13.8 * sc, 13.4 * sc, r=2.0 * sc)
        c.line(*pt(8.0, 2.8), *pt(8.0, 13.2))
    elif name == "search":
        c.circle(7.0 * sc, 7.0 * sc, 4.1 * sc)
        c.line(*pt(10.1, 10.1), *pt(13.5, 13.5), width=1.45 * sc)
    elif name == "filter":
        c.polyline(
            [pt(2.5, 3.4), pt(13.5, 3.4), pt(9.2, 8.2), pt(9.2, 12.8), pt(6.8, 11.4), pt(6.8, 8.2)],
            closed=True,
        )
    elif name == "copy":
        c.round_rect(5.4 * sc, 5.4 * sc, 13.2 * sc, 13.4 * sc, r=1.8 * sc)
        c.polyline([pt(3.6, 10.6), pt(2.6, 10.6), pt(2.6, 2.8), pt(10.2, 2.8), pt(10.2, 4.0)])
    elif name == "pin":
        c.polyline([pt(5.5, 2.8), pt(10.5, 2.8), pt(9.8, 7.2), pt(11.8, 9.2), pt(4.2, 9.2), pt(6.2, 7.2)], closed=True)
        c.line(*pt(8.0, 9.2), *pt(8.0, 13.6))
    elif name == "settings":
        c.circle(8.0 * sc, 8.0 * sc, 2.1 * sc)
        c.circle(8.0 * sc, 8.0 * sc, 4.6 * sc, width=1.15 * sc)
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            c.line(
                (8.0 + 4.8 * math.cos(rad)) * sc,
                (8.0 + 4.8 * math.sin(rad)) * sc,
                (8.0 + 6.4 * math.cos(rad)) * sc,
                (8.0 + 6.4 * math.sin(rad)) * sc,
                width=1.35 * sc,
            )
    elif name == "theme":
        c.arc(8.0 * sc, 8.0 * sc, 5.4 * sc, 115, 395)
        c.polyline([pt(5.7, 12.9), pt(7.2, 10.8), pt(9.8, 10.4), pt(13.0, 8.8)])
        c.circle(5.5 * sc, 6.2 * sc, 0.85 * sc, filled=True)
        c.circle(8.3 * sc, 4.8 * sc, 0.85 * sc, filled=True)
        c.circle(11.0 * sc, 6.2 * sc, 0.85 * sc, filled=True)
    elif name == "wrap":
        c.line(*pt(2.6, 4.2), *pt(13.0, 4.2))
        c.line(*pt(2.6, 8.2), *pt(11.4, 8.2))
        c.arc(11.4 * sc, 10.2 * sc, 2.0 * sc, -90, 90)
        c.line(*pt(11.4, 12.2), *pt(7.8, 12.2))
        c.polyline([pt(9.2, 10.8), pt(7.4, 12.2), pt(9.2, 13.6)])
        c.line(*pt(2.6, 12.2), *pt(5.6, 12.2))
    elif name == "hash":
        c.line(*pt(3.0, 6.0), *pt(13.0, 6.0))
        c.line(*pt(2.6, 10.0), *pt(12.6, 10.0))
        c.line(*pt(6.6, 2.8), *pt(5.2, 13.2))
        c.line(*pt(10.8, 2.8), *pt(9.4, 13.2))
    elif name == "swap":
        c.line(*pt(3.0, 5.4), *pt(12.6, 5.4))
        c.polyline([pt(10.2, 3.0), pt(12.8, 5.4), pt(10.2, 7.8)])
        c.line(*pt(13.0, 10.6), *pt(3.4, 10.6))
        c.polyline([pt(5.8, 8.2), pt(3.2, 10.6), pt(5.8, 13.0)])
    elif name == "sync":
        c.arc(8.0 * sc, 8.0 * sc, 4.7 * sc, 200, 350)
        c.polyline([pt(10.6, 4.4), pt(12.8, 6.4), pt(13.4, 3.6)])
        c.arc(8.0 * sc, 8.0 * sc, 4.7 * sc, 20, 170)
        c.polyline([pt(5.4, 11.6), pt(3.2, 9.6), pt(2.6, 12.4)])
    elif name == "up":
        c.line(*pt(8.0, 12.8), *pt(8.0, 3.4))
        c.polyline([pt(4.5, 6.8), pt(8.0, 3.2), pt(11.5, 6.8)])
    elif name == "down":
        c.line(*pt(8.0, 3.2), *pt(8.0, 12.6))
        c.polyline([pt(4.5, 9.2), pt(8.0, 12.8), pt(11.5, 9.2)])
    elif name == "plus":
        c.line(*pt(8.0, 3.4), *pt(8.0, 12.6))
        c.line(*pt(3.4, 8.0), *pt(12.6, 8.0))
    elif name == "menu":
        c.line(*pt(2.8, 4.2), *pt(13.2, 4.2))
        c.line(*pt(2.8, 8.0), *pt(13.2, 8.0))
        c.line(*pt(2.8, 11.8), *pt(13.2, 11.8))
    elif name == "close":
        c.line(*pt(4.2, 4.2), *pt(11.8, 11.8))
        c.line(*pt(11.8, 4.2), *pt(4.2, 11.8))
    else:
        return None
    return c


_ICON_CACHE: Dict[Tuple[tk.Misc, str, str, int], tk.PhotoImage] = {}
_PILL_BG_CACHE: Dict[Tuple[tk.Misc, int, int, int, str, str], tk.PhotoImage] = {}


def get_icon(
    widget: tk.Misc,
    name: str,
    color: str,
    size: int = 15,
) -> Optional[tk.PhotoImage]:
    """Return a cached anti-aliased RGBA tk.PhotoImage for `name` painted in `color`."""
    root = widget.winfo_toplevel()
    key = (root, name, color.lower(), size)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached

    sdf = _draw_icon(name, size=size)
    if sdf is None:
        return None
    img = tk.PhotoImage(master=root, data=sdf.to_png_bytes(color), format="png")
    _ICON_CACHE[key] = img
    return img


def get_rounded_rect_image(
    widget: tk.Misc,
    width: int,
    height: int,
    radius: int,
    fill_hex: str,
    border_hex: str,
) -> tk.PhotoImage:
    """Return a cached anti-aliased rounded-rectangle RGBA PNG for ttk/Canvas button chrome."""
    root = widget.winfo_toplevel()
    w = max(8, width)
    h = max(8, height)
    r = max(2, min(radius, min(w, h) // 2))
    key = (root, w, h, r, fill_hex.lower(), border_hex.lower())
    cached = _PILL_BG_CACHE.get(key)
    if cached is not None:
        return cached

    fr, fg, fb = _parse_hex(fill_hex)
    br, bg, bb = _parse_hex(border_hex)
    raw = bytearray()
    x1, y1, x2, y2 = 0.5, 0.5, w - 0.5, h - 0.5
    for y in range(h):
        raw.append(0)
        py = y + 0.5
        for x in range(w):
            d = _dist_rounded_rect(x + 0.5, py, x1, y1, x2, y2, float(r))
            outer_cov = max(0.0, min(1.0, 0.55 - d))
            if outer_cov <= 0.0:
                raw.extend((0, 0, 0, 0))
                continue
            # 1px crisp border on the inner edge of the rounded rectangle
            border_t = max(0.0, min(1.0, d + 1.15))
            pr = int(round(fr * (1.0 - border_t) + br * border_t))
            pg = int(round(fg * (1.0 - border_t) + bg * border_t))
            pb = int(round(fb * (1.0 - border_t) + bb * border_t))
            pa = int(round(outer_cov * 255.0))
            raw.extend((pr, pg, pb, pa))
    img = tk.PhotoImage(master=root, data=_encode_rgba_png(w, h, bytes(raw)), format="png")
    _PILL_BG_CACHE[key] = img
    return img


def get_rounded_pill_padded_image(
    widget: tk.Misc,
    width: int,
    height: int,
    radius: int,
    fill_hex: str,
    border_hex: str,
    pad_x: int = 3,
    pad_y: int = 0,
) -> tk.PhotoImage:
    """Return a rounded-rect RGBA PNG with transparent outer margin (for spaced ttk tabs)."""
    root = widget.winfo_toplevel()
    w = max(12, width)
    h = max(12, height)
    px_m = max(0, pad_x)
    py_m = max(0, pad_y)
    r = max(2, min(radius, min(w - px_m * 2, h - py_m * 2) // 2))
    key = (root, "pad", w, h, r, px_m, py_m, fill_hex.lower(), border_hex.lower())
    cached = _PILL_BG_CACHE.get(key)
    if cached is not None:
        return cached

    fr, fg, fb = _parse_hex(fill_hex)
    br, bg, bb = _parse_hex(border_hex)
    x1, y1 = px_m + 0.5, py_m + 0.5
    x2, y2 = w - px_m - 0.5, h - py_m - 0.5
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        py = y + 0.5
        for x in range(w):
            d = _dist_rounded_rect(x + 0.5, py, x1, y1, x2, y2, float(r))
            outer_cov = max(0.0, min(1.0, 0.55 - d))
            if outer_cov <= 0.0:
                raw.extend((0, 0, 0, 0))
                continue
            border_t = max(0.0, min(1.0, d + 1.15))
            pr = int(round(fr * (1.0 - border_t) + br * border_t))
            pg = int(round(fg * (1.0 - border_t) + bg * border_t))
            pb = int(round(fb * (1.0 - border_t) + bb * border_t))
            pa = int(round(outer_cov * 255.0))
            raw.extend((pr, pg, pb, pa))
    img = tk.PhotoImage(master=root, data=_encode_rgba_png(w, h, bytes(raw)), format="png")
    _PILL_BG_CACHE[key] = img
    return img


def get_checkbox_image(
    widget: tk.Misc,
    size: int,
    fill_hex: str,
    border_hex: str,
    check_hex: Optional[str] = None,
    radius: int = 4,
    pad_right: int = 0,
) -> tk.PhotoImage:
    """Return a cached anti-aliased rounded checkbox PNG (with optional checkmark)."""
    root = widget.winfo_toplevel()
    s = max(12, size)
    pr_pad = max(0, pad_right)
    w = s + pr_pad
    r = max(2, min(radius, s // 2))
    ck_key = check_hex.lower() if check_hex else ""
    key = (root, "cb", s, pr_pad, r, fill_hex.lower(), border_hex.lower(), ck_key)
    cached = _PILL_BG_CACHE.get(key)
    if cached is not None:
        return cached

    fr, fg, fb = _parse_hex(fill_hex)
    br, bg, bb = _parse_hex(border_hex)
    cr, cg, cb = _parse_hex(check_hex) if check_hex else (0, 0, 0)
    x1, y1, x2, y2 = 0.5, 0.5, s - 0.5, s - 0.5
    # Crisp Lucide-style checkmark coordinates normalized to checkbox size
    p1x, p1y = s * 0.25, s * 0.52
    p2x, p2y = s * 0.43, s * 0.70
    p3x, p3y = s * 0.76, s * 0.32
    half_stroke = max(0.85, s * 0.068)

    raw = bytearray()
    for y in range(s):
        raw.append(0)
        py = y + 0.5
        for x in range(w):
            if x >= s:
                raw.extend((0, 0, 0, 0))
                continue
            px = x + 0.5
            d = _dist_rounded_rect(px, py, x1, y1, x2, y2, float(r))
            outer_cov = max(0.0, min(1.0, 0.55 - d))
            if outer_cov <= 0.0:
                raw.extend((0, 0, 0, 0))
                continue
            border_t = max(0.0, min(1.0, d + 1.15))
            pr = fr * (1.0 - border_t) + br * border_t
            pg = fg * (1.0 - border_t) + bg * border_t
            pb = fb * (1.0 - border_t) + bb * border_t
            if check_hex:
                dc = min(
                    _dist_seg(px, py, p1x, p1y, p2x, p2y),
                    _dist_seg(px, py, p2x, p2y, p3x, p3y),
                )
                ck_cov = max(0.0, min(1.0, half_stroke + 0.5 - dc))
                if ck_cov > 0.0:
                    pr = pr * (1.0 - ck_cov) + cr * ck_cov
                    pg = pg * (1.0 - ck_cov) + cg * ck_cov
                    pb = pb * (1.0 - ck_cov) + cb * ck_cov
            raw.extend((int(round(pr)), int(round(pg)), int(round(pb)), int(round(outer_cov * 255.0))))
    img = tk.PhotoImage(master=root, data=_encode_rgba_png(w, s, bytes(raw)), format="png")
    _PILL_BG_CACHE[key] = img
    return img


def clear_icon_cache(root: Optional[tk.Misc] = None) -> None:
    """Drop cached PhotoImage icons and rounded backgrounds for a destroyed root."""
    if root is None:
        _ICON_CACHE.clear()
        _PILL_BG_CACHE.clear()
        return
    for cache in (_ICON_CACHE, _PILL_BG_CACHE):
        stale = [k for k in cache if k[0] is root]
        for k in stale:
            del cache[k]
