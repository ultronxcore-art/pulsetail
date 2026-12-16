# Project Map

- `main.py` — Application entry point launching Tkinter `MainWindow`.
- `README.md` — Project overview, CLI options, PyInstaller build, and test instructions.
- `.github/workflows/release.yml` — GitHub Actions workflow syncing `__version__` and building `PulseTail.exe`.
- `pulsetail/__init__.py` — Package root exposing `__version__`.
- `pulsetail/models.py` — Dataclasses and enums (`HighlightRule`, `AppPreferences`, `FileStatus`, `FollowDeactivateMode`, `TabShowThreshold`).
- `pulsetail/preferences.py` — JSON and Windows Registry preferences persistence.
- `pulsetail/updater.py` — GitHub Releases update checker and version comparison utilities.
- `pulsetail/ui/dialogs.py` — Modal dialogs (`HighlightingDialog`, `OptionsDialog`, `AboutDialog`, `UpdateDialog`, etc.).
- `pulsetail/ui/log_view.py` — `LogViewerTab` widget with log tailing, gutter, highlighting, search, line buffer cap, and text context menu.
- `pulsetail/ui/main_window.py` — `MainWindow` managing menus, toolbar, tabs, tab context menu, copy status flash, polling, and update banner.
- `pulsetail/ui/theme.py` — Light and dark `ThemePalette` definitions and ttk style configuration.
- `pulsetail/ui/win_dnd.py` — Native Windows `WM_DROPFILES` drag-and-drop handler via `ctypes`.
- `pulsetail/ui/win_clipboard.py` — Native Windows `CF_HDROP` clipboard helper for copying real files via `ctypes`.
- `tests/test_pulsetail.py` — Unit and integration test suite for PulseTail.
