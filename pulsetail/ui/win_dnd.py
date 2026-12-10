"""Native Windows Drag & Drop (WM_DROPFILES) support for Tkinter windows."""

from __future__ import annotations

import ctypes
import sys
from collections import deque
from ctypes import wintypes
from typing import Deque, List, Optional

WM_DROPFILES = 0x0233
WM_COPYGLOBALDATA = 0x0049
GWLP_WNDPROC = -4
MSGFLT_ALLOW = 1


class WindowsFileDropHandler:
    """Subclasses a Tk top-level HWND on Windows to accept WM_DROPFILES.

    Dropped paths are queued into a pure-Python deque inside the Win32 WNDPROC
    and drained from the Tk mainloop, avoiding any _tkinter calls while
    Tcl_DoOneEvent has the GIL released.
    """

    def __init__(self, root) -> None:
        self.root = root
        self._pending: Deque[str] = deque()
        self._hwnd: Optional[int] = None
        self._old_wndproc: Optional[int] = None
        self._wndproc_ref = None
        self._user32 = None
        self._shell32 = None

    def pop_pending(self) -> List[str]:
        """Drain and return all queued dropped file paths."""
        paths: List[str] = []
        while self._pending:
            paths.append(self._pending.popleft())
        return paths

    def attach(self) -> bool:
        """Register DragAcceptFiles and subclass the top-level window procedure."""
        if sys.platform != "win32":
            return False

        try:
            self.root.update_idletasks()
            inner_hwnd = self.root.winfo_id()
            if not inner_hwnd:
                return False

            user32 = ctypes.windll.user32
            shell32 = ctypes.windll.shell32

            LRESULT = ctypes.c_ssize_t
            WPARAM = ctypes.c_size_t
            LPARAM = ctypes.c_ssize_t
            HWND = wintypes.HWND
            UINT = wintypes.UINT

            user32.GetParent.argtypes = [HWND]
            user32.GetParent.restype = HWND

            set_win_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
            set_win_long.argtypes = [HWND, ctypes.c_int, ctypes.c_void_p]
            set_win_long.restype = ctypes.c_void_p

            user32.CallWindowProcW.argtypes = [ctypes.c_void_p, HWND, UINT, WPARAM, LPARAM]
            user32.CallWindowProcW.restype = LRESULT

            shell32.DragAcceptFiles.argtypes = [HWND, wintypes.BOOL]
            shell32.DragAcceptFiles.restype = None

            shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, UINT, wintypes.LPWSTR, UINT]
            shell32.DragQueryFileW.restype = UINT

            shell32.DragFinish.argtypes = [ctypes.c_void_p]
            shell32.DragFinish.restype = None

            top_hwnd = user32.GetParent(inner_hwnd) or inner_hwnd
            shell32.DragAcceptFiles(top_hwnd, True)

            # Allow WM_DROPFILES even when elevated on Windows Vista+.
            if hasattr(user32, "ChangeWindowMessageFilterEx"):
                user32.ChangeWindowMessageFilterEx.argtypes = [
                    HWND,
                    UINT,
                    wintypes.DWORD,
                    ctypes.c_void_p,
                ]
                user32.ChangeWindowMessageFilterEx.restype = wintypes.BOOL
                user32.ChangeWindowMessageFilterEx(top_hwnd, WM_DROPFILES, MSGFLT_ALLOW, None)
                user32.ChangeWindowMessageFilterEx(top_hwnd, WM_COPYGLOBALDATA, MSGFLT_ALLOW, None)

            WNDPROC = ctypes.WINFUNCTYPE(LRESULT, HWND, UINT, WPARAM, LPARAM)

            def _wndproc(hwnd, msg, wparam, lparam):
                if msg == WM_DROPFILES:
                    hdrop = ctypes.c_void_p(wparam)
                    try:
                        count = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                        for idx in range(count):
                            length = shell32.DragQueryFileW(hdrop, idx, None, 0)
                            buf = ctypes.create_unicode_buffer(length + 1)
                            shell32.DragQueryFileW(hdrop, idx, buf, length + 1)
                            if buf.value:
                                self._pending.append(buf.value)
                    finally:
                        shell32.DragFinish(hdrop)
                    return 0
                return user32.CallWindowProcW(self._old_wndproc, hwnd, msg, wparam, lparam)

            self._wndproc_ref = WNDPROC(_wndproc)
            ptr = ctypes.cast(self._wndproc_ref, ctypes.c_void_p).value
            self._old_wndproc = set_win_long(top_hwnd, GWLP_WNDPROC, ptr)
            self._hwnd = top_hwnd
            self._user32 = user32
            self._shell32 = shell32
            return True
        except Exception:
            self._hwnd = None
            self._old_wndproc = None
            self._wndproc_ref = None
            return False

    def detach(self) -> None:
        """Restore the original window procedure before destroying the window."""
        if self._hwnd and self._old_wndproc and self._user32:
            try:
                set_win_long = getattr(self._user32, "SetWindowLongPtrW", self._user32.SetWindowLongW)
                set_win_long(self._hwnd, GWLP_WNDPROC, self._old_wndproc)
            except Exception:
                pass
        self._hwnd = None
        self._old_wndproc = None
        self._wndproc_ref = None
