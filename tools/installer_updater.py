"""Verified in-app updater for the installed Windows desktop build.

Updates are distributed as the same per-user Inno Setup installer used for
first installs. Re-running that installer upgrades the existing AppId in place
and leaves %LOCALAPPDATA%\\LeagueHelper user data untouched.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from pathlib import Path

REPO = "leaguebuilderguy/LeagueHelper"
API_URL = "https://api.github.com/repos/%s/releases/latest" % REPO
MAX_INSTALLER_BYTES = 120 * 1024 * 1024


def version_key(value):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?", str(value or "").strip())
    return tuple(int(part) for part in match.groups()) if match else None


def fetch_latest_release(current_version, opener=None, timeout=12):
    """Return latest release metadata, requiring a strictly newer stable tag."""
    open_url = urllib.request.urlopen if opener is None else opener
    request = urllib.request.Request(
        API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "LeagueHelper-Updater",
        },
    )
    try:
        with open_url(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        return {"ok": False, "status": "check_failed", "error": str(exc)}
    if not isinstance(payload, dict) or payload.get("draft") or payload.get("prerelease"):
        return {"ok": False, "status": "invalid_release", "error": "GitHub did not return a stable release."}
    tag = str(payload.get("tag_name") or "").lstrip("vV")
    current = version_key(current_version)
    latest = version_key(tag)
    if current is None or latest is None:
        return {"ok": False, "status": "invalid_version", "error": "Current or release version is not valid semantic versioning."}
    if latest <= current:
        return {"ok": True, "status": "up_to_date", "current": current_version, "latest": tag}
    expected_name = "LeagueHelper-Setup-%s.exe" % tag
    assets = payload.get("assets") if isinstance(payload.get("assets"), list) else []
    asset = next((item for item in assets if isinstance(item, dict) and item.get("name") == expected_name), None)
    if not asset:
        return {"ok": False, "status": "missing_installer", "error": "The release does not contain %s." % expected_name}
    digest = asset.get("digest")
    if not isinstance(digest, str) or not digest.lower().startswith("sha256:"):
        return {"ok": False, "status": "missing_checksum", "error": "GitHub has not published a SHA-256 digest for this installer."}
    url = asset.get("browser_download_url")
    if not isinstance(url, str) or not url.startswith("https://github.com/"):
        return {"ok": False, "status": "invalid_asset_url", "error": "The installer download URL is not trusted."}
    return {
        "ok": True, "status": "update_available", "current": current_version,
        "latest": tag, "name": expected_name, "url": url,
        "sha256": digest.split(":", 1)[1].lower(), "size": asset.get("size"),
        "html_url": payload.get("html_url"),
    }


def download_verified_installer(release, data_dir, opener=None, timeout=90):
    """Download a release installer and verify its GitHub SHA-256 digest."""
    open_url = urllib.request.urlopen if opener is None else opener
    if not isinstance(release, dict) or release.get("status") != "update_available":
        return {"ok": False, "error": "No verified update is available."}
    target_dir = Path(data_dir) / ".updates"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / str(release["name"])
    request = urllib.request.Request(
        release["url"], headers={"User-Agent": "LeagueHelper-Updater", "Accept": "application/octet-stream"}
    )
    try:
        with open_url(request, timeout=timeout) as response:
            data = response.read(MAX_INSTALLER_BYTES + 1)
        if len(data) > MAX_INSTALLER_BYTES:
            raise ValueError("Installer exceeds the 120 MB safety limit.")
        expected_size = release.get("size")
        if isinstance(expected_size, int) and expected_size > 0 and len(data) != expected_size:
            raise ValueError("Installer size does not match the published release metadata.")
        actual = hashlib.sha256(data).hexdigest()
        if actual != release["sha256"]:
            raise ValueError("Installer SHA-256 verification failed.")
        temporary = target.with_suffix(target.suffix + ".download")
        temporary.write_bytes(data)
        temporary.replace(target)
        return {"ok": True, "path": str(target), "sha256": actual, "bytes": len(data)}
    except Exception as exc:
        try:
            target.with_suffix(target.suffix + ".download").unlink(missing_ok=True)
        except OSError:
            pass
        return {"ok": False, "error": str(exc)}
