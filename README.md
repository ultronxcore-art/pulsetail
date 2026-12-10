# PulseTail

An independent, original real-time log file viewer built from scratch in Python and Tkinter.

## Features
- **Real-time incremental tailing** (`LogFileReader`): monitors growing log files, detects file truncation/rotation, and handles missing/locked files gracefully.
- **Multi-tab workspace**: per-tab status indicators (unchanged, changed, error), configurable tab position (top/bottom) and visibility threshold.
- **Line highlighting**: ordered rules with foreground/background colors, `Ignore Case`, and `Invert Match`.
- **Follow Tail mode**: automatic scrolling with configurable deactivation on scroll or text selection.
- **Encoding & typography**: UTF-8 / ASCII switching, configurable font, size, line spacing, tab width, line numbers, and line wrapping.
- **Window & preferences**: always-on-top, vertical tiling presets (halves/thirds), CLI options, and JSON or Windows Registry preference persistence.

## Running
```powershell
python main.py
python main.py path\to\app.log path\to\err.log
```

## Testing
```powershell
python -m unittest discover -s tests -v
```
