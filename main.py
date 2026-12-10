"""Entry point for PulseTail."""

from __future__ import annotations

import tkinter as tk

from pulsetail.cli import parse_args
from pulsetail.ui.main_window import MainWindow


def main() -> None:
    cli = parse_args()
    root = tk.Tk()
    MainWindow(root, cli)
    root.mainloop()


if __name__ == "__main__":
    main()
