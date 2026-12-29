"""Check-only update notifier for TinyTufan (never downloads or auto-installs)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

DEFAULT_REPO = "rahat4528/TinyTufan"
_NUM_RE = re.compile(r"\d+")


class UpdateCheckError(RuntimeError):
    """Raised when an explicit update check fails (offline, auth, or bad URL)."""


@dataclass(frozen=True)
class UpdateInfo:
    """Metadata describing a newer available TinyTufan release."""

    current_version: str
    latest_version: str
    url: str
    notes: str = ""
    source: str = "github"  # "github" or "manifest"


def parse_version(raw: str) -> tuple[int, ...]:
    """Parse version strings like 'v1.2.3' or '1.0.0-rc1' into numeric tuples."""
    clean = raw.strip().lstrip("vV")
    core = clean.split("-", 1)[0].split("+", 1)[0]
    nums = [int(m) for m in _NUM_RE.findall(core)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """Return True if latest semantic version is strictly greater than current."""
    lv = list(parse_version(latest))
    cv = list(parse_version(current))
    max_len = max(len(lv), len(cv))
    lv.extend([0] * (max_len - len(lv)))
    cv.extend([0] * (max_len - len(cv)))
    if tuple(lv) != tuple(cv):
        return tuple(lv) > tuple(cv)
    latest_pre = "-" in latest.split("+", 1)[0]
    current_pre = "-" in current.split("+", 1)[0]
    # Final release (e.g. 2.0.0) is newer than a pre-release (e.g. 2.0.0-rc.1).
    return (not latest_pre) and current_pre


def _default_open(req: urllib.request.Request, timeout: float) -> bytes:
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read(64 * 1024)


def check_for_update(
    current_version: str,
    github_token: str = "",
    manifest_url: str = "",
    repo: str = DEFAULT_REPO,
    timeout: float = 6.0,
    opener: Callable[[urllib.request.Request, float], bytes] | None = None,
) -> UpdateInfo | None:
    """Check for a newer release without installing or transmitting user data.

    For a private GitHub repository, pass either a read-only fine-grained PAT
    (``Contents: read``) or a public HTTPS ``version.json`` manifest URL.
    """
    fetch = opener or _default_open
    clean_manifest = manifest_url.strip()
    clean_token = github_token.strip()

    if clean_manifest:
        parsed = urlparse(clean_manifest)
        if parsed.scheme != "https" or not parsed.netloc:
            raise UpdateCheckError("Manifest URL must start with https://")
        headers = {"User-Agent": "TinyTufan-UpdateCheck/1.0", "Accept": "application/json"}
        req = urllib.request.Request(clean_manifest, headers=headers, method="GET")
        source = "manifest"
    else:
        url = f"https://api.github.com/repos/{repo}/releases/latest"
        headers = {
            "User-Agent": "TinyTufan-UpdateCheck/1.0",
            "Accept": "application/vnd.github+json",
        }
        if clean_token:
            headers["Authorization"] = f"Bearer {clean_token}"
        req = urllib.request.Request(url, headers=headers, method="GET")
        source = "github"

    try:
        raw_bytes = fetch(req, timeout)
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and source == "github" and not clean_token:
            raise UpdateCheckError(
                "Private repository returned 404. Add a read-only GitHub token or a public version.json URL in Settings."
            ) from exc
        if exc.code in (401, 403):
            raise UpdateCheckError(
                "Update check was unauthorized (401/403). Verify your read-only GitHub token."
            ) from exc
        raise UpdateCheckError(f"Update server returned HTTP {exc.code}.") from exc
    except Exception as exc:
        raise UpdateCheckError(f"Could not reach update server: {exc}") from exc

    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise UpdateCheckError("Update response was not valid JSON.") from exc

    if source == "manifest":
        latest = str(data.get("version", "")).strip()
        release_url = str(data.get("url", "")).strip()
        notes = str(data.get("notes", "")).strip()
    else:
        latest = str(data.get("tag_name", "")).strip()
        release_url = str(data.get("html_url", "")).strip()
        notes = str(data.get("body", "")).strip()

    if not latest:
        raise UpdateCheckError("Update response did not contain a version.")
    if release_url and urlparse(release_url).scheme != "https":
        release_url = ""

    if is_newer_version(latest, current_version):
        return UpdateInfo(
            current_version=current_version,
            latest_version=latest.lstrip("vV"),
            url=release_url,
            notes=notes[:240],
            source=source,
        )
    return None
