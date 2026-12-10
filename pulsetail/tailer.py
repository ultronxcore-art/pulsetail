"""Incremental, non-blocking log file reader and monitor."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from .models import FileStatus


@dataclass
class FilePollResult:
    """Result of polling a monitored file for changes."""

    status: FileStatus
    appended_text: str = ""
    reset_required: bool = False
    file_size: int = 0
    error_message: str = ""


class LogFileReader:
    """Reads a log file incrementally from a byte offset.

    Handles initial load (optionally tailing only the last N bytes for huge files),
    incremental appends, file truncation/rotation, and encoding decoding.
    """

    def __init__(
        self,
        path: str,
        encoding: str = "utf-8",
        initial_tail_bytes: int = 512 * 1024,
    ) -> None:
        self.path = path
        self.encoding = encoding
        self.initial_tail_bytes = initial_tail_bytes
        self.offset: int = 0
        self.last_mtime_ns: Optional[int] = None
        self._initialized: bool = False

    def reset(self) -> None:
        """Reset reader state so the file is reloaded on the next poll."""
        self.offset = 0
        self._initialized = False

    def set_encoding(self, encoding: str) -> None:
        """Change decoding encoding and reset offset so the file can be reloaded."""
        self.encoding = encoding
        self.reset()

    def poll(self) -> FilePollResult:
        """Check the file for new bytes, truncation, or access errors."""
        try:
            stat = os.stat(self.path)
        except OSError as exc:
            return FilePollResult(
                status=FileStatus.ERROR,
                error_message=str(exc),
            )

        size = stat.st_size
        mtime_ns = stat.st_mtime_ns

        if not self._initialized:
            return self._read_initial(size, mtime_ns)

        if size < self.offset:
            # File was truncated or rotated: reload from start (or tail window).
            self.offset = 0
            result = self._read_initial(size, mtime_ns)
            result.reset_required = True
            return result

        if size == self.offset:
            self.last_mtime_ns = mtime_ns
            return FilePollResult(status=FileStatus.UNCHANGED, file_size=size)

        return self._read_delta(size, mtime_ns)

    def _read_initial(self, size: int, mtime_ns: int) -> FilePollResult:
        try:
            start_offset = max(0, size - self.initial_tail_bytes) if self.initial_tail_bytes > 0 else 0
            with open(self.path, "rb") as handle:
                if start_offset > 0:
                    handle.seek(start_offset)
                    # Advance to next newline so we don't start mid-line.
                    handle.readline()
                    start_offset = handle.tell()
                raw = handle.read()
                new_offset = handle.tell()
        except OSError as exc:
            return FilePollResult(status=FileStatus.ERROR, error_message=str(exc))

        self.offset = new_offset
        self.last_mtime_ns = mtime_ns
        self._initialized = True
        text = self._decode(raw)
        return FilePollResult(
            status=FileStatus.CHANGED,
            appended_text=text,
            reset_required=True,
            file_size=size,
        )

    def _read_delta(self, size: int, mtime_ns: int) -> FilePollResult:
        try:
            with open(self.path, "rb") as handle:
                handle.seek(self.offset)
                raw = handle.read()
                new_offset = handle.tell()
        except OSError as exc:
            return FilePollResult(status=FileStatus.ERROR, error_message=str(exc))

        self.offset = new_offset
        self.last_mtime_ns = mtime_ns
        text = self._decode(raw)
        return FilePollResult(
            status=FileStatus.CHANGED if text else FileStatus.UNCHANGED,
            appended_text=text,
            reset_required=False,
            file_size=size,
        )

    def _decode(self, raw: bytes) -> str:
        if not raw:
            return ""
        enc = self.encoding.lower()
        if enc == "ascii":
            text = raw.decode("ascii", errors="replace")
        elif enc == "ansi":
            text = raw.decode("cp1252", errors="replace")
        elif enc == "utf-8":
            try:
                text = raw.decode("utf-8", errors="strict")
            except UnicodeDecodeError:
                text = raw.decode("cp1252", errors="replace")
        else:
            text = raw.decode(self.encoding, errors="replace")
        return text.replace("\r\n", "\n").replace("\r", "\n")
