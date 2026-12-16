"""Native Windows clipboard helper for copying files as CF_HDROP."""

from __future__ import annotations

import ctypes
import os
import sys
import time
from ctypes import wintypes
from typing import Sequence

CF_HDROP = 15
GMEM_MOVEABLE = 0x0002
GMEM_ZEROINIT = 0x0040


class DROPFILES(ctypes.Structure):
    """Win32 DROPFILES header preceding the double-null-terminated file list."""

    _fields_ = [
        ("pFiles", wintypes.DWORD),
        ("pt", wintypes.POINT),
        ("fNC", wintypes.BOOL),
        ("fWide", wintypes.BOOL),
    ]


def build_dropfiles_payload(file_paths: Sequence[str]) -> bytes:
    """Build a Win32 CF_HDROP payload (DROPFILES header + UTF-16LE paths)."""
    normalized = [os.path.normpath(os.path.abspath(p)) for p in file_paths if p]
    if not normalized:
        raise ValueError("At least one file path is required.")
    header = DROPFILES(
        pFiles=ctypes.sizeof(DROPFILES),
        pt=wintypes.POINT(0, 0),
        fNC=0,
        fWide=1,
    )
    encoded_paths = ("\0".join(normalized) + "\0\0").encode("utf-16-le")
    return bytes(header) + encoded_paths


def copy_file_to_clipboard(file_path: str, hwnd: int = 0) -> bool:
    """Place a single existing file onto the Windows clipboard using CF_HDROP."""
    if sys.platform != "win32":
        return False

    abs_path = os.path.normpath(os.path.abspath(file_path))
    if not os.path.isfile(abs_path):
        return False

    payload = build_dropfiles_payload([abs_path])
    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32

    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL

    user32.GetActiveWindow.argtypes = []
    user32.GetActiveWindow.restype = wintypes.HWND
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL

    hglobal = kernel32.GlobalAlloc(GMEM_MOVEABLE | GMEM_ZEROINIT, len(payload))
    if not hglobal:
        return False

    ptr = kernel32.GlobalLock(hglobal)
    if not ptr:
        kernel32.GlobalFree(hglobal)
        return False

    try:
        ctypes.memmove(ptr, payload, len(payload))
    finally:
        kernel32.GlobalUnlock(hglobal)

    owner_hwnd = hwnd or user32.GetActiveWindow() or None
    opened = False
    for _ in range(5):
        if user32.OpenClipboard(owner_hwnd):
            opened = True
            break
        time.sleep(0.01)

    if not opened:
        kernel32.GlobalFree(hglobal)
        return False

    try:
        if not user32.EmptyClipboard():
            kernel32.GlobalFree(hglobal)
            return False
        if not user32.SetClipboardData(CF_HDROP, hglobal):
            kernel32.GlobalFree(hglobal)
            return False
        return True
    finally:
        user32.CloseClipboard()
