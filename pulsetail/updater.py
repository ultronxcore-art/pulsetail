"""GitHub Releases update checker for PulseTail."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Optional, Tuple

from . import __version__

GITHUB_OWNER = "ultronxcore-art"
GITHUB_REPO = "pulsetail"
RELEASES_API_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases"


class UpdateCheckError(RuntimeError):
    """Raised when checking for updates fails."""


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


def check_for_updates(
    current_version: str = __version__,
    timeout: float = 5.0,
    token: Optional[str] = None,
    api_url: str = RELEASES_API_URL,
) -> UpdateInfo:
    """Query GitHub Releases API for the latest PulseTail release."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"PulseTail/{current_version}",
    }
    auth_token = token or os.environ.get("PULSETAIL_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    req = urllib.request.Request(api_url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateCheckError(
                "No published releases found (or repository is private without PULSETAIL_GITHUB_TOKEN)."
            ) from exc
        raise UpdateCheckError(f"GitHub API returned HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise UpdateCheckError(f"Network error while checking for updates: {exc.reason}") from exc
    except Exception as exc:
        raise UpdateCheckError(f"Failed to check for updates: {exc}") from exc

    if not isinstance(data, dict):
        raise UpdateCheckError("Unexpected response format from GitHub API.")
    return parse_release_payload(data, current_version=current_version)
