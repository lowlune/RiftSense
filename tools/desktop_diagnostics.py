"""Privacy-conscious desktop verification capture.

Starts automatically while debug mode is on (see ui/debugmode.py); otherwise opt-in.
Everything stays on this computer until the user exports and shares a bundle.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import platform
import sys
import threading
import uuid
import zipfile

MAX_EVENT_LOG_BYTES = 5 * 1024 * 1024

VERIFICATION_CHECKS = (
    ("launch", "Dashboard, backend and AutoCoach startup"),
    ("tray", "Tray icon and tray menu actions"),
    ("taskbar", "Overlay does not add a taskbar button"),
    ("hotkeys", "Ctrl+Shift+F10 and Ctrl+Shift+F11"),
    ("window_edit", "Move and resize the whole overlay"),
    ("card_edit", "Move and scale individual cards"),
    ("clickthrough", "Done restores click-through over League"),
    ("preferences", "Opacity and layout persist after restart"),
    ("idle_game", "Hide-when-idle and live-game visibility"),
    ("updater", "Update handoff, relaunch and user-data preservation"),
)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DebugRun:
    """Persist an explicit test session and export only selected diagnostic logs.

    The bundle intentionally excludes API keys, user configuration, SQLite
    history, runtime game snapshots, screenshots and arbitrary environment data.
    """

    def __init__(self, data_dir: Path, logger=None):
        self.data_dir = Path(data_dir)
        self.logs_dir = self.data_dir / "logs"
        self.state_path = self.data_dir / "diagnostics" / "active_debug_run.json"
        self.logger = logger or logging.getLogger("leaguehelper.desktop")
        self._lock = threading.RLock()
        self._state = None
        self._load_active_state()

    def _load_active_state(self):
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            filename = str(state.get("event_log") or "")
            if (state.get("active") and filename.startswith("debug-run-")
                    and filename.endswith(".jsonl") and Path(filename).name == filename):
                event_path = self.logs_dir / filename
                if event_path.is_file():
                    self._state = state
                    self.record("debug_run_resumed_after_restart")
        except (OSError, ValueError, TypeError, AttributeError):
            self._state = None

    @property
    def active(self):
        return self._state is not None

    def _persist_state(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(self._state, indent=2), encoding="utf-8")
        temporary.replace(self.state_path)

    def start(self, app_version="unknown", frozen=False):
        with self._lock:
            if self._state is not None:
                return False
            self.logs_dir.mkdir(parents=True, exist_ok=True)
            run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
            self._state = {
                "active": True,
                "run_id": run_id,
                "started_at": utc_now(),
                "event_log": "debug-run-%s.jsonl" % run_id,
                "app_version": str(app_version),
                "frozen": bool(frozen),
            }
            self._persist_state()
            self.record(
                "debug_run_started",
                app_version=str(app_version),
                frozen=bool(frozen),
                windows_version=platform.version(),
            )
            return True

    def record(self, event, **details):
        with self._lock:
            if self._state is None:
                return False
            self.logs_dir.mkdir(parents=True, exist_ok=True)
            payload = {"at": utc_now(), "event": str(event), "details": details}
            path = self.logs_dir / self._state["event_log"]
            if path.is_file() and path.stat().st_size > MAX_EVENT_LOG_BYTES:
                return False
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
            return True

    def export_bundle(self):
        with self._lock:
            if self._state is None:
                raise RuntimeError("No debugging run is active.")
            self.record("debug_bundle_exported")
            state = dict(self._state)
            ended_at = utc_now()
            manifest = {
                "product": "LeagueHelper",
                "run_id": state["run_id"],
                "started_at": state["started_at"],
                "ended_at": ended_at,
                "app_version": state.get("app_version", "unknown"),
                "frozen": state.get("frozen", False),
                "operating_system": platform.system(),
                "os_release": platform.release(),
                "os_version": platform.version(),
                "python_version": platform.python_version(),
                "included_files": [],
                "excluded": [
                    "API keys and credentials",
                    "user configuration and preferences",
                    "SQLite timeline/history database",
                    "runtime game-state snapshots",
                    "screenshots and screen recordings",
                    "unrelated environment variables",
                ],
            }
            target = self.logs_dir / ("LeagueHelper-Debug-%s.zip" % state["run_id"])
            event_path = self.logs_dir / state["event_log"]
            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                if event_path.is_file():
                    archive.write(event_path, state["event_log"])
                    manifest["included_files"].append(state["event_log"])
                for pattern in ("desktop.log*", "update.log*", "autocoach.log*", "server.log*",
                                "hang.log"):
                    for candidate in sorted(self.logs_dir.glob(pattern)):
                        if candidate.is_file():
                            archive.write(candidate, "logs/" + candidate.name)
                            manifest["included_files"].append("logs/" + candidate.name)
                archive.writestr("manifest.json", json.dumps(manifest, indent=2))
            try:
                self.state_path.unlink(missing_ok=True)
            except OSError:
                self._state = state
                raise
            self._state = None
            if self.logger:
                self.logger.info("Debugging bundle exported to %s", target)
            return target
