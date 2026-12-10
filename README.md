[Português (PT-PT)](README.pt-PT.md) | **English**

# PulseTail — Real-Time Log File Viewer

A lightweight, real-time multi-tab log file viewer for Windows built in Python and Tkinter.

![PulseTail Preview](docs/preview.png)

## Features

- **Real-time incremental tailing**: Monitors growing log files from byte offsets (tailing the last 512 KB on initial load of huge files), detects file truncation/rotation, and handles missing or locked files gracefully.
- **Multi-tab workspace**: Per-tab status indicators (`unchanged`, `changed`, `error`), tab context menu (`Close`, `Close Others`, `Close All`), configurable tab position (`top` / `bottom`), and visibility threshold (`always`, `at_least_one`, `at_least_two`).
- **Rule-based line highlighting**: Ordered highlight rules with custom foreground/background colors, `Ignore Case`, `Invert Match`, and enable/disable toggles (includes default `ERROR` and `INFO` rules).
- **Follow Tail mode**: Automatic scrolling to new lines with configurable deactivation (`never`, `on_select`, `on_scroll_or_select`), plus `Jump to Top` and `Jump to Bottom`.
- **Encoding & typography**: `UTF-8` (with `cp1252` fallback), `ANSI` (`cp1252`), and `ASCII` decoding, plus configurable font family, font size, line spacing, tab width, line markers/numbers, and wrap column.
- **Window management & preferences**: Always-on-top, hide main menu, vertical tiling presets (`Top Half`, `Bottom Half`, `1 Top Third`, `2 Middle Third`, `3 Bottom Third`), recent files history, and JSON (`%APPDATA%\PulseTail\preferences.json`) or Windows Registry (`HKCU\Software\PulseTail`) persistence.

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
