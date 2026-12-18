[Português (PT-PT)](README.pt-PT.md) | **English**

# PulseTail — Real-Time Log File Viewer

A lightweight, real-time multi-tab log file viewer for Windows built in Python and Tkinter.

![PulseTail Preview — Light Theme & Regex Search](docs/preview.png)

![PulseTail Preview — Tokyo Night Theme & Live Filter](docs/preview-dark.png)

### Interactive Demos

![PulseTail Demo — Tab Groups & Ctrl+P Quick Switcher](docs/demo-groups.gif)

![PulseTail Demo — 9 Built-in Themes](docs/demo-themes.gif)

## Features

- **Real-time incremental tailing**: Monitors growing log files from byte offsets (tailing the last 512 KB on initial load of huge files), detects file truncation/rotation, enforces a configurable `max_lines` buffer cap (default `50,000` lines), and handles missing or locked files gracefully.
- **Live search & line filtering**: Inline search bar (`Ctrl+F` to find, `Ctrl+Shift+F` to filter) with case-sensitive (`Aa`), regular expression (`.*`), and `Filter` toggles, match counters, `F3`/`Shift+F3` navigation, and live tailing in filtered mode while preserving original line numbers.
- **Themes & custom chrome**: 9 built-in themes (`Light`, `Dark`, `Catppuccin Mocha`, `Catppuccin Latte`, `Dracula`, `Nord`, `Tokyo Night`, `One Dark`, `Gruvbox Dark`) with Windows DWM dark title bars, themed popups/menus, and automatic highlight adaptation for built-in color rules.
- **Multi-tab workspace, tab groups & context menus**: Per-tab status indicators (`unchanged`, `changed`, `error`), flicker-free Chrome-style drag-and-drop tab reordering, hover tooltips, middle-click close, color-coded tab groups with tinted filter pills, top color bars, drag-to-group assignment, tab and viewer context menus (`Reload`, `Clear View`, `Copy`, `Select All`, `Copy Full Path`, native Windows `CF_HDROP` `Copy File`, `Open Containing Folder`, `Move Left`, `Move Right`, `Close`, `Close Others`, `Close All`), configurable tab position (`top` / `bottom`), and visibility threshold (`always`, `at_least_one`, `at_least_two`).
- **Rule-based line highlighting**: Ordered highlight rules with custom foreground/background colors, `Ignore Case`, `Invert Match`, `Use Regex` (with validation), and enable/disable toggles (includes default `ERROR` and `INFO` rules).
- **Follow Tail & quick navigation**: Automatic scrolling to new lines with configurable deactivation (`never`, `on_select`, `on_scroll_or_select`), `Clear View` (`Ctrl+L`), `Reload` (`F5`), `Jump to Top`, `Jump to Bottom`, `Ctrl+P` Quick Tab Switcher (search by name, path, or group), and tab shortcuts (`Ctrl+Tab`, `Ctrl+Shift+Tab`, `Ctrl+1`–`Ctrl+9`).
- **Encoding, drag-and-drop & typography**: `UTF-8` (with `cp1252` fallback), `ANSI` (`cp1252`), and `ASCII` decoding with per-tab session encoding persistence, native Windows `WM_DROPFILES` drag-and-drop, plus configurable font family, font size, line spacing, tab width, line numbers, and wrap column.
- **Window management, preferences & in-app auto-updater**: Always-on-top, hide main menu (`Alt+M`), vertical tiling presets (`Top Half`, `Bottom Half`, `1 Top Third`, `2 Middle Third`, `3 Bottom Third`), recent files history, in-app GitHub Releases auto-updater with Windows self-update relaunch, and JSON (`%APPDATA%\PulseTail\preferences.json`) or Windows Registry (`HKCU\Software\PulseTail`) persistence.

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+O` | Open log file(s) |
| `Ctrl+W` / `Middle-click` | Close active or clicked tab |
| `Ctrl+P` | Open Quick Tab Switcher (search by name, path, or group) |
| `Ctrl+Tab` / `Ctrl+Shift+Tab` | Switch to next / previous tab |
| `Ctrl+Shift+Left` / `Ctrl+Shift+Right` | Move active tab left / right (also `Ctrl+Shift+PageUp` / `PageDown`) |
| `Ctrl+1` – `Ctrl+9` | Jump to tab 1–9 |
| `Ctrl+F` | Open inline Find bar |
| `Ctrl+Shift+F` | Open inline Filter bar |
| `F3` / `Shift+F3` | Find next / previous match |
| `Ctrl+L` | Clear active view |
| `F5` | Reload active tab from disk |
| `Ctrl+C` / `Ctrl+A` | Copy selection / Select all |
| `Alt+M` | Show or hide main menu |

## Installation

### Download Binary
Download the latest `PulseTail.exe` from the [GitHub Releases](../../releases) page.

### Build from Source
Requires **Python 3.12** or newer and **PyInstaller**:

```powershell
git clone https://github.com/ultronxcore-art/pulsetail.git
cd pulsetail
python -m pip install pyinstaller
pyinstaller --clean --noconfirm PulseTail.spec
```

The compiled executable will be generated at `dist\PulseTail.exe`.

## Usage

### GUI Mode
Run `PulseTail.exe` with no arguments (or double-click it) to launch the desktop interface. You can also run it directly from Python:

```powershell
python main.py
```

### CLI Options
Pass log file paths and optional window/configuration flags on startup:

```powershell
# Open one or more log files on startup
.\PulseTail.exe C:\logs\app.log C:\logs\error.log

# Load a custom JSON preferences file
.\PulseTail.exe --config .\custom-prefs.json C:\logs\app.log

# Tile two instances vertically (top and bottom halves)
.\PulseTail.exe --tile-window-count 2 --tile-window-index 0 C:\logs\app.log
.\PulseTail.exe --tile-window-count 2 --tile-window-index 1 C:\logs\error.log

# Set explicit window geometry and state
.\PulseTail.exe --window-position 100,100,1200,800 --window-state normal C:\logs\app.log
```

#### CLI Flags

| Flag | Description |
| :--- | :--- |
| `files` | One or more log file paths to open on startup |
| `--config <path>` | Path to a JSON preferences file |
| `--tile-window-count <n>` | Number of tiled windows |
| `--tile-window-index <i>` | 0-based index of this tiled window |
| `--window-position <x,y,w,h>` | Explicit window geometry as `x,y,width,height` |
| `--window-state <state>` | Initial window state: `normal`, `maximized`, or `minimized` |

## Development

Run the test suite:

```powershell
python -m unittest discover -s tests -v
```
