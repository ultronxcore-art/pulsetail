"""GitHub Releases update checker for PulseTail."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Tuple

from . import __version__

GITHUB_OWNER = "ultronxcore-art"
GITHUB_REPO = "pulsetail"
RELEASES_API_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"


class UpdateCheckError(RuntimeError):
    """Raised when checking for updates fails."""


class UpdateInstallError(RuntimeError):
    """Raised when downloading or applying an update fails."""


@dataclass
class UpdateInfo:
    """Result of checking GitHub Releases for a newer version."""

    current_version: str
    latest_version: str
    update_available: bool
    release_url: str
    download_url: Optional[str] = None
    release_notes: str = ""


def parse_version(raw: str) -> Tuple[int, ...]:
    """Parse a version tag like 'v1.0.2' or '1.0.2-beta' into an integer tuple."""
    cleaned = raw.strip().lstrip("vV")
    core = re.split(r"[-+]", cleaned, maxsplit=1)[0]
    parts = []
    for token in core.split("."):
        if not token:
            continue
        match = re.match(r"^(\d+)", token)
        if not match:
            break
        parts.append(int(match.group(1)))
    return tuple(parts) if parts else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """Return True if `latest` is strictly newer than `current`."""
    lat = list(parse_version(latest))
    cur = list(parse_version(current))
    max_len = max(len(lat), len(cur))
    lat.extend([0] * (max_len - len(lat)))
    cur.extend([0] * (max_len - len(cur)))
    return tuple(lat) > tuple(cur)


def parse_release_payload(payload: dict, current_version: str = __version__) -> UpdateInfo:
    """Convert a GitHub Release JSON dict into an UpdateInfo object."""
    tag_name = str(payload.get("tag_name") or "").strip()
    if not tag_name:
        raise UpdateCheckError("Release metadata is missing 'tag_name'.")

    latest_version = tag_name.lstrip("vV")
    release_url = str(payload.get("html_url") or RELEASES_PAGE_URL)
    release_notes = str(payload.get("body") or "").strip()

    download_url: Optional[str] = None
    for asset in payload.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        if name.lower().endswith(".exe") and asset.get("browser_download_url"):
            download_url = str(asset["browser_download_url"])
            break

    return UpdateInfo(
        current_version=current_version.lstrip("vV"),
        latest_version=latest_version,
        update_available=is_newer_version(latest_version, current_version),
        release_url=release_url,
        download_url=download_url,
        release_notes=release_notes,
    )


_CACHED_GH_TOKEN: Optional[str] = None
_GH_TOKEN_CHECKED: bool = False


def _get_gh_cli_token() -> Optional[str]:
    """Try reading an auth token from GitHub CLI if installed and signed in."""
    global _CACHED_GH_TOKEN, _GH_TOKEN_CHECKED
    if _GH_TOKEN_CHECKED:
        return _CACHED_GH_TOKEN

    _GH_TOKEN_CHECKED = True
    kwargs = {
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "text": True,
        "timeout": 2.0,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0  # SW_HIDE
        kwargs["startupinfo"] = si
    try:
        proc = subprocess.run(["gh", "auth", "token"], **kwargs)
    except Exception:
        return None
    if proc.returncode == 0:
        tok = proc.stdout.strip()
        _CACHED_GH_TOKEN = tok or None
    return _CACHED_GH_TOKEN


def _fetch_release_json(
    api_url: str, current_version: str, token: Optional[str], timeout: float
) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"PulseTail/{current_version}",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(api_url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_for_updates(
    current_version: str = __version__,
    timeout: float = 5.0,
    token: Optional[str] = None,
    api_url: str = RELEASES_API_URL,
) -> UpdateInfo:
    """Query GitHub Releases API for the latest PulseTail release."""
    auth_token = token or os.environ.get("PULSETAIL_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    try:
        data = _fetch_release_json(api_url, current_version, auth_token, timeout)
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and not auth_token:
            cli_token = _get_gh_cli_token()
            if cli_token:
                try:
                    data = _fetch_release_json(api_url, current_version, cli_token, timeout)
                except Exception as retry_exc:
                    raise UpdateCheckError(f"Failed to check for updates: {retry_exc}") from retry_exc
            else:
                raise UpdateCheckError(
                    "No published releases found (or repository is private without PULSETAIL_GITHUB_TOKEN)."
                ) from exc
        elif exc.code == 404:
            raise UpdateCheckError("No published releases found.") from exc
        else:
            raise UpdateCheckError(f"GitHub API returned HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise UpdateCheckError(f"Network error while checking for updates: {exc.reason}") from exc
    except Exception as exc:
        raise UpdateCheckError(f"Failed to check for updates: {exc}") from exc

    if not isinstance(data, dict):
        raise UpdateCheckError("Unexpected response format from GitHub API.")
    return parse_release_payload(data, current_version=current_version)


def is_frozen_app() -> bool:
    """Return True when running as a frozen Windows executable."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def get_executable_path() -> Optional[Path]:
    """Return the running executable path when frozen, or None otherwise."""
    if not is_frozen_app():
        return None
    return Path(sys.executable).resolve()


def _ps_single_quote(value: str) -> str:
    """Escape a string for use inside PowerShell single quotes."""
    return "'" + value.replace("'", "''") + "'"


def download_update(
    download_url: str,
    dest_dir: Optional[Path] = None,
    progress_callback: Optional[Callable[[int, Optional[int]], None]] = None,
    cancel_event: Optional[threading.Event] = None,
    timeout: float = 30.0,
    token: Optional[str] = None,
    verify_pe: bool = True,
) -> Path:
    """Download an update executable to a temporary file and return its path."""
    parsed = urllib.parse.urlparse(download_url)
    if parsed.scheme not in ("https", "http"):
        raise UpdateInstallError(f"Unsupported download URL scheme: {parsed.scheme or 'none'}")

    target_dir = Path(dest_dir) if dest_dir is not None else Path(tempfile.gettempdir())
    target_dir.mkdir(parents=True, exist_ok=True)
    part_path = target_dir / f"PulseTail_update_{os.getpid()}.part"
    final_path = target_dir / f"PulseTail_update_{os.getpid()}.exe"

    headers = {"User-Agent": f"PulseTail/{__version__}"}
    auth_token = token or os.environ.get("PULSETAIL_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    req = urllib.request.Request(download_url, headers=headers)
    downloaded = 0
    first_chunk = b""

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_len = resp.headers.get("Content-Length") if resp.headers else None
            total_bytes = int(raw_len) if raw_len and raw_len.isdigit() else None
            if progress_callback is not None:
                progress_callback(0, total_bytes)

            with open(part_path, "wb") as handle:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise UpdateInstallError("Update download cancelled.")
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    if not first_chunk:
                        first_chunk = chunk[:2]
                    handle.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback is not None:
                        progress_callback(downloaded, total_bytes)

        if downloaded == 0:
            raise UpdateInstallError("Downloaded update file is empty.")
        if total_bytes is not None and downloaded != total_bytes:
            raise UpdateInstallError(
                f"Incomplete download ({downloaded} of {total_bytes} bytes)."
            )
        if verify_pe and first_chunk != b"MZ":
            raise UpdateInstallError("Downloaded file is not a valid Windows executable.")

        if final_path.exists():
            final_path.unlink()
        part_path.replace(final_path)
        return final_path
    except UpdateInstallError:
        part_path.unlink(missing_ok=True)
        raise
    except urllib.error.HTTPError as exc:
        part_path.unlink(missing_ok=True)
        raise UpdateInstallError(f"Download failed with HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        part_path.unlink(missing_ok=True)
        raise UpdateInstallError(f"Network error during download: {exc.reason}") from exc
    except Exception as exc:
        part_path.unlink(missing_ok=True)
        raise UpdateInstallError(f"Failed to download update: {exc}") from exc


def build_windows_updater_script(
    target_exe: Path,
    new_exe: Path,
    pid: int,
) -> str:
    """Build a PowerShell script that waits for `pid`, replaces `target_exe`, and relaunches it."""
    target_q = _ps_single_quote(str(target_exe))
    new_q = _ps_single_quote(str(new_exe))
    return "\n".join(
        [
            f"$targetExe = {target_q}",
            f"$newExe = {new_q}",
            f"$appPid = {int(pid)}",
            "for ($i = 0; $i -lt 60; $i++) {",
            "    if (-not (Get-Process -Id $appPid -ErrorAction SilentlyContinue)) { break }",
            "    Start-Sleep -Milliseconds 500",
            "}",
            "$moved = $false",
            "for ($attempt = 0; $attempt -lt 10; $attempt++) {",
            "    try {",
            "        Move-Item -LiteralPath $newExe -Destination $targetExe -Force -ErrorAction Stop",
            "        $moved = $true",
            "        break",
            "    } catch [System.UnauthorizedAccessException] {",
            "        $cmd = \"Move-Item -LiteralPath '\" + $newExe.Replace(\"'\", \"''\") + \"' -Destination '\" + $targetExe.Replace(\"'\", \"''\") + \"' -Force\"",
            "        $proc = Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -PassThru -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-Command', $cmd)",
            "        if ($proc -and $proc.ExitCode -eq 0) { $moved = $true }",
            "        break",
            "    } catch {",
            "        Start-Sleep -Milliseconds 500",
            "    }",
            "}",
            "if ($moved -and (Test-Path -LiteralPath $targetExe)) {",
            "    Start-Process -LiteralPath $targetExe",
            "}",
            "Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue",
            "",
        ]
    )


def launch_windows_updater(
    new_exe: Path,
    target_exe: Optional[Path] = None,
    pid: Optional[int] = None,
) -> Path:
    """Write and launch the detached PowerShell updater script, returning the script path."""
    resolved_target = target_exe or get_executable_path()
    if resolved_target is None:
        raise UpdateInstallError("Self-update is only supported in the packaged executable.")

    app_pid = os.getpid() if pid is None else pid
    script_path = Path(tempfile.gettempdir()) / f"pulsetail_update_{app_pid}.ps1"
    script_path.write_text(
        build_windows_updater_script(resolved_target, Path(new_exe), app_pid),
        encoding="utf-8",
    )

    creationflags = (
        getattr(subprocess, "CREATE_NO_WINDOW", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "DETACHED_PROCESS", 0)
    )
    subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-WindowStyle",
            "Hidden",
            "-File",
            str(script_path),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=True,
    )
    return script_path
