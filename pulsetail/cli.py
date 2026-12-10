"""Command-line argument parsing for PulseTail."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass
class CliOptions:
    """Parsed command-line options."""

    files: List[str]
    config_path: Optional[str] = None
    tile_window_count: Optional[int] = None
    tile_window_index: Optional[int] = None
    window_position: Optional[Tuple[int, int, int, int]] = None
    window_state: Optional[str] = None


def _parse_window_position(raw: str) -> Tuple[int, int, int, int]:
    parts = [int(p.strip()) for p in raw.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("Expected x,y,width,height")
    return parts[0], parts[1], parts[2], parts[3]


def parse_args(argv: Optional[List[str]] = None) -> CliOptions:
    """Parse CLI arguments for PulseTail."""
    parser = argparse.ArgumentParser(
        prog="pulsetail",
        description="PulseTail - Real-time multi-tab log file viewer.",
    )
    parser.add_argument("files", nargs="*", help="Log files to open on startup.")
    parser.add_argument("--config", dest="config_path", help="Path to a JSON preferences file.")
    parser.add_argument("--tile-window-count", type=int, help="Number of tiled windows.")
    parser.add_argument("--tile-window-index", type=int, help="0-based index of this tiled window.")
    parser.add_argument(
        "--window-position",
        type=_parse_window_position,
        help="Explicit window geometry as x,y,width,height.",
    )
    parser.add_argument(
        "--window-state",
        choices=["normal", "maximized", "minimized"],
        help="Initial window state.",
    )

    ns = parser.parse_args(argv)
    return CliOptions(
        files=ns.files,
        config_path=ns.config_path,
        tile_window_count=ns.tile_window_count,
        tile_window_index=ns.tile_window_index,
        window_position=ns.window_position,
        window_state=ns.window_state,
    )
