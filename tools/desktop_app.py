#!/usr/bin/env python3
"""LeagueHelper Windows desktop supervisor.

The core web server and AutoCoach remain independently runnable. This module
owns desktop-only dependencies and supervises the server, PowerShell coach,
tray icon, and optional WebView2 overlay.
"""
from __future__ import annotations

import argparse
import ctypes
import faulthandler
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

# Start-LeagueHelper.cmd runs this file by path, which puts only tools/ on sys.path.
if not getattr(sys, "frozen", False):
    _SOURCE_ROOT = str(Path(__file__).resolve().parents[1])
    if _SOURCE_ROOT not in sys.path:
        sys.path.insert(0, _SOURCE_ROOT)

from tools import desktop_diagnostics, installer_updater, single_instance
from ui import debugmode

APP_NAME = "LeagueHelper"
DEFAULT_PORT = 7777
SERVER_START_TIMEOUT = 240.0
HEALTH_INTERVAL = 0.25
HANG_DUMP_SECONDS = 30.0
HEARTBEAT_SECONDS = 5.0
QUIT_LIMIT_SECONDS = 45.0
GAME_STATE_POLL_SECONDS = 3.0
OVERLAY_DESTROY_TIMEOUT_SECONDS = 3.0
CHILD_CLEANUP_NAMES = ("msedgewebview2.exe", "gemini_worker.exe", "leaguehelper_packs.exe")
AUTO_UPDATE_START_DELAY = 60.0
AUTO_UPDATE_INTERVAL = 6 * 60 * 60.0
AUTO_UPDATE_GAME_RETRY = 15 * 60.0
LOG_MAX_BYTES = 2 * 1024 * 1024
LOG_BACKUPS = 5
OVERLAY_TITLE = "LeagueHelper Overlay"
# The overlay window covers one whole display; cards are placed inside the page.
# The limits only reject corrupt saved values. They allow multi-monitor and 8K.
OVERLAY_MAX_WIDTH = 16384
OVERLAY_MAX_HEIGHT = 16384


def resource_root() -> Path:
    """Return read-only resources, both in source mode and PyInstaller mode."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)).resolve()
    return Path(__file__).resolve().parents[1]


def resolve_data_dir(environ=None, platform=None, home=None) -> Path:
    """Resolve the writable user-data directory without touching resources."""
    env = os.environ if environ is None else environ
    platform = os.name if platform is None else platform
    override = env.get("LEAGUEHELPER_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if platform == "nt":
        base = env.get("LOCALAPPDATA") or str(Path.home() if home is None else home)
        return (Path(base).expanduser() / APP_NAME).resolve()
    base = env.get("XDG_DATA_HOME")
    if not base:
        base = str((Path.home() if home is None else Path(home)) / ".local" / "share")
    return (Path(base).expanduser() / "leaguehelper").resolve()


def resolve_port(environ=None) -> int:
    env = os.environ if environ is None else environ
    raw = env.get("LEAGUEHELPER_PORT", str(DEFAULT_PORT))
    try:
        port = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("LEAGUEHELPER_PORT must be an integer from 1 to 65535") from exc
    if not 1 <= port <= 65535:
        raise ValueError("LEAGUEHELPER_PORT must be an integer from 1 to 65535")
    return port


def dashboard_url(port: int) -> str:
    return "http://127.0.0.1:%d" % int(port)


def health_url(port: int) -> str:
    return dashboard_url(port) + "/api/health"


def game_state_url(port: int) -> str:
    return dashboard_url(port) + "/api/game"


def probe_game_active(port: int, timeout: float = 2.0, opener=None):
    """Return True during an active match, False when idle, or None when unknown."""
    open_url = urllib.request.urlopen if opener is None else opener
    try:
        with open_url(game_state_url(port), timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                return None
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, TypeError, urllib.error.URLError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    status = str(payload.get("status") or "")
    if payload.get("inGame") is True and status == "live":
        return True
    if status == "api_error":
        return None
    if status == "no_game" or payload.get("inGame") is False:
        return False
    return None


def league_game_running(runner=None):
    """Return True/False for the game process, or None when status is unknown."""
    if os.name != "nt":
        return False
    run = subprocess.run if runner is None else runner
    try:
        result = run(
            ["tasklist.exe", "/FI", "IMAGENAME eq League of Legends.exe", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=5, check=False,
            creationflags=_creation_flags(False)
        )
        if result.returncode != 0:
            return None
        return '"league of legends.exe"' in (result.stdout or "").casefold()
    except (OSError, subprocess.SubprocessError):
        return None


def seed_user_config(resources: Path, data_dir: Path) -> None:
    """Seed defaults once. Never overwrite user-owned configuration."""
    data_dir.mkdir(parents=True, exist_ok=True)
    for name in ("build_intent.txt", "coach_modes.json"):
        source = resources / name
        target = data_dir / name
        if source.is_file() and not target.exists():
            try:
                with source.open("rb") as input_file, target.open("xb") as output_file:
                    shutil.copyfileobj(input_file, output_file)
            except FileExistsError:
                pass
            except OSError:
                try:
                    target.unlink()
                except OSError:
                    pass
                raise


def probe_health(port: int, timeout: float = 2.0, opener=None) -> bool:
    """True only for a responding LeagueHelper health endpoint."""
    open_url = urllib.request.urlopen if opener is None else opener
    try:
        with open_url(health_url(port), timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                return False
            payload = json.loads(response.read().decode("utf-8"))
        return isinstance(payload, dict) and isinstance(payload.get("app"), str) and isinstance(
            payload.get("status"), str
        )
    except (OSError, ValueError, TypeError, urllib.error.URLError, json.JSONDecodeError):
        return False


def wait_for_health(port: int, timeout: float = SERVER_START_TIMEOUT,
                    interval: float = HEALTH_INTERVAL, process=None,
                    opener=None, clock=time.monotonic, sleeper=time.sleep) -> bool:
    deadline = clock() + timeout
    while clock() < deadline:
        if probe_health(port, timeout=min(2.0, max(1.0, interval)), opener=opener):
            return True
        if process is not None and process.poll() is not None:
            return False
        sleeper(interval)
    return False


def load_overlay_geometry(data_dir: Path, screen=(0, 0, 1920, 1080)):
    """Load the last overlay display bounds, defaulting to the primary display."""
    default = {"x": int(screen[0]), "y": int(screen[1]),
               "width": int(screen[2]), "height": int(screen[3])}
    try:
        value = json.loads((Path(data_dir) / "overlay_layout.json").read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            return default
        return {"x": int(value.get("x", default["x"])),
                "y": int(value.get("y", default["y"])),
                "width": max(320, min(OVERLAY_MAX_WIDTH, int(value.get("width", default["width"])))),
                "height": max(180, min(OVERLAY_MAX_HEIGHT, int(value.get("height", default["height"]))))}
    except (OSError, ValueError, TypeError):
        return default


def save_overlay_geometry(data_dir: Path, bounds: dict):
    """Atomically persist overlay bounds without touching other user settings."""
    path = Path(data_dir) / "overlay_layout.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = {"x": int(bounds["x"]), "y": int(bounds["y"]),
            "width": max(320, min(OVERLAY_MAX_WIDTH, int(bounds["width"]))),
            "height": max(180, min(OVERLAY_MAX_HEIGHT, int(bounds["height"])))}
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(safe, indent=2), encoding="utf-8")
    temporary.replace(path)


def list_monitors():
    """Return display rectangles as (x, y, width, height), primary display first."""
    if os.name != "nt":
        return [(0, 0, 1920, 1080)]

    class RECT(ctypes.Structure):
        _fields_ = [(name, ctypes.c_long) for name in ("left", "top", "right", "bottom")]

    found = []
    callback_type = ctypes.WINFUNCTYPE(
        ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(RECT), ctypes.c_ssize_t
    )

    @callback_type
    def callback(_monitor, _dc, rect, _data):
        r = rect.contents
        found.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
        return 1

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.EnumDisplayMonitors.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, callback_type, ctypes.c_ssize_t
    ]
    user32.EnumDisplayMonitors(None, None, callback, 0)
    found.sort(key=lambda item: (item[:2] != (0, 0), item))
    return found or [(0, 0, 1920, 1080)]


def monitor_index(bounds, monitors):
    """Pick the display holding the centre of bounds, or the primary display."""
    x = bounds["x"] + bounds["width"] // 2
    y = bounds["y"] + bounds["height"] // 2
    for index, (left, top, width, height) in enumerate(monitors):
        if left <= x < left + width and top <= y < top + height:
            return index
    return 0


def overlay_window_bounds(monitor):
    """Cover the display, minus one pixel row.

    Windows treats a topmost window of the exact display size as a full-screen
    application, which changes taskbar and notification behaviour.
    """
    x, y, width, height = monitor
    return {"x": x, "y": y, "width": width, "height": height - 1}


def make_surface_transparent(native):
    """Remove the two opaque layers behind transparent WebView2 content.

    pywebview leaves the form's default grey background in place and, on Windows
    11, enables the Mica system backdrop. Either one shows as a grey box behind
    the cards. Must run on the GUI thread; pywebview turns Mica back on after a
    theme change, so this is repeated whenever the overlay is shown.
    """
    from System.Drawing import Color

    class MARGINS(ctypes.Structure):
        _fields_ = [(name, ctypes.c_int) for name in ("left", "right", "top", "bottom")]

    hwnd = ctypes.c_void_p(native.Handle.ToInt64())
    dwm = ctypes.WinDLL("dwmapi")
    no_backdrop = ctypes.c_int(1)  # DWMSBT_NONE; ignored before Windows 11
    dwm.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(no_backdrop), 4)
    native.BackColor = Color.Black
    return dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(MARGINS(-1, -1, -1, -1))) == 0


def configure_logging(data_dir: Path) -> logging.Logger:
    logs_dir = data_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("leaguehelper.desktop")
    logger.setLevel(logging.DEBUG if debugmode.enabled(data_dir) else logging.INFO)
    logger.propagate = False
    if not any(getattr(handler, "_leaguehelper_file", False) for handler in logger.handlers):
        handler = RotatingFileHandler(
            logs_dir / "desktop.log", maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUPS, encoding="utf-8"
        )
        handler._leaguehelper_file = True
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(handler)
    return logger


def clear_bundled_download_marks(resources: Path, platform=None, logger=None) -> int:
    """Remove Mark-of-the-Web only from the app's bundled .NET runtime assemblies.

    Windows can propagate Zone.Identifier from a downloaded ZIP to extracted DLLs.
    .NET Framework refuses to load those assemblies, which prevents pywebview from
    starting even though the files are present. Limit cleanup to Python.NET and
    pywebview's own interop DLL directory.
    """
    platform = os.name if platform is None else platform
    if platform != "nt":
        return 0

    root = Path(resources)
    candidates = [root / "pythonnet" / "runtime" / "Python.Runtime.dll"]
    webview_lib = root / "webview" / "lib"
    if webview_lib.is_dir():
        candidates.extend(sorted(webview_lib.rglob("*.dll")))

    cleared = 0
    for assembly in candidates:
        if not assembly.is_file():
            continue
        try:
            os.unlink(str(assembly) + ":Zone.Identifier")
            cleared += 1
            if logger:
                logger.info("Removed Windows download mark from bundled runtime assembly: %s",
                            assembly.name)
        except FileNotFoundError:
            continue
        except OSError as exc:
            if logger:
                logger.warning(
                    "Could not remove the Windows download mark from %s: %s. "
                    "If the overlay still fails, unblock this bundled DLL in File Properties.",
                    assembly, exc
                )
    return cleared


def _creation_flags(console: bool) -> int:
    if os.name != "nt":
        return 0
    flags = 0x00000200  # CREATE_NEW_PROCESS_GROUP
    if not console:
        flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return flags


def terminate_process_tree(process, logger=None, timeout: float = 12.0) -> bool:
    """Stop a process and its descendants; taskkill /T is the Windows path."""
    if process is None:
        return True
    if process.poll() is not None:
        return True
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                check=False, capture_output=True, text=True, timeout=timeout
            )
        except (OSError, subprocess.SubprocessError) as exc:
            if logger:
                logger.warning("taskkill failed for PID %s: %s", process.pid, exc)
    else:
        try:
            process.terminate()
        except OSError:
            pass
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
            process.wait(timeout=5)
        except (OSError, subprocess.SubprocessError):
            return False
    return process.poll() is not None


def list_child_pids(parent_pid=None, names=CHILD_CLEANUP_NAMES):
    """Return descendant PIDs of parent_pid matching allowed worker/WebView2 image names."""
    if os.name != "nt":
        return []
    root_pid = os.getpid() if parent_pid is None else int(parent_pid)
    allowed = {name.casefold() for name in names}

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", ctypes.c_uint32), ("cntUsage", ctypes.c_uint32),
                    ("pid", ctypes.c_uint32), ("heap", ctypes.c_size_t),
                    ("module", ctypes.c_uint32), ("threads", ctypes.c_uint32),
                    ("parent", ctypes.c_uint32), ("priority", ctypes.c_long),
                    ("flags", ctypes.c_uint32), ("name", ctypes.c_wchar * 260)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
    kernel.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel.Process32FirstW.restype = ctypes.c_int
    kernel.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel.Process32NextW.restype = ctypes.c_int
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.restype = ctypes.c_int

    snapshot = kernel.CreateToolhelp32Snapshot(0x2, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return []
    children_by_parent = {}
    names_by_pid = {}
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            pid = int(entry.pid)
            parent = int(entry.parent)
            children_by_parent.setdefault(parent, []).append(pid)
            names_by_pid[pid] = entry.name.casefold()
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)

    found = []
    seen = {root_pid}
    queue = list(children_by_parent.get(root_pid, ()))
    while queue:
        pid = queue.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
        if names_by_pid.get(pid) in allowed:
            found.append(pid)
        queue.extend(children_by_parent.get(pid, ()))
    return found


def terminate_child_processes(parent_pid=None, names=CHILD_CLEANUP_NAMES,
                              logger=None, timeout: float = 8.0, runner=None) -> list:
    """Force-terminate leftover WebView2 and worker descendant process trees."""
    if os.name != "nt":
        return []
    pids = list_child_pids(parent_pid=parent_pid, names=names)
    run = subprocess.run if runner is None else runner
    terminated = []
    for pid in pids:
        try:
            run(
                ["taskkill.exe", "/PID", str(pid), "/T", "/F"],
                check=False, capture_output=True, text=True, timeout=timeout,
                creationflags=_creation_flags(False)
            )
            terminated.append(pid)
        except (OSError, subprocess.SubprocessError) as exc:
            if logger:
                logger.warning("Could not terminate child process tree PID %s: %s", pid, exc)
    return terminated


def open_child_log(data_dir: Path, label: str):
    """Open logs/<label>.log as a child's direct output.

    Children must not write into a pipe read by this process: when the desktop
    process hung, the pipe filled and AutoCoach froze inside Write-Host for the
    rest of the game. A file never blocks the writer.
    """
    path = Path(data_dir) / "logs" / ("%s.log" % label)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if path.stat().st_size > LOG_MAX_BYTES:
            path.replace(path.with_name(path.name + ".1"))
    except OSError:
        pass  # missing, or still held by a previous child
    handle = path.open("ab")
    handle.write(("--- %s started %s ---\n" % (label, time.strftime("%Y-%m-%d %H:%M:%S"))).encode("utf-8"))
    handle.flush()
    return handle


class WindowsJob:
    """Kill-on-close Job Object to clean AutoCoach descendants on Windows."""
    def __init__(self):
        if os.name != "nt":
            raise OSError("Windows Job Objects are only available on Windows")
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        self.kernel.CreateJobObjectW.restype = ctypes.c_void_p
        self.kernel.SetInformationJobObject.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32
        ]
        self.kernel.SetInformationJobObject.restype = ctypes.c_int
        self.kernel.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.kernel.AssignProcessToJobObject.restype = ctypes.c_int
        self.kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        self.kernel.CloseHandle.restype = ctypes.c_int
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())

        class BasicLimitInformation(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", ctypes.c_uint32),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class IoCounters(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class ExtendedLimitInformation(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", BasicLimitInformation),
                ("IoInfo", IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        info = ExtendedLimitInformation()
        info.BasicLimitInformation.LimitFlags = 0x00002000  # KILL_ON_JOB_CLOSE
        if not self.kernel.SetInformationJobObject(
            self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)
        ):
            error = ctypes.get_last_error()
            self.close()
            raise ctypes.WinError(error)

    def assign(self, process) -> bool:
        process_handle = getattr(process, "_handle", None)
        if not self.handle or process_handle is None:
            return False
        return bool(self.kernel.AssignProcessToJobObject(
            self.handle, ctypes.c_void_p(int(process_handle))
        ))

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


class DesktopSupervisor:
    def __init__(self, resources=None, data_dir=None, port=None, console=False,
                 process_factory=subprocess.Popen, opener=None, logger=None):
        self.resources = Path(resources or resource_root()).resolve()
        self.data_dir = Path(data_dir or resolve_data_dir()).resolve()
        self.port = resolve_port() if port is None else int(port)
        if not 1 <= self.port <= 65535:
            raise ValueError("port must be from 1 to 65535")
        self.console = bool(console)
        self.process_factory = process_factory
        self.opener = opener
        self.logger = logger or configure_logging(self.data_dir)
        self.server_process = None
        self.server_owned = False
        self.server_job = None
        self.coach_process = None
        self.coach_job = None
        self._lock = threading.RLock()
        self._shutdown = False

    def child_environment(self):
        env = os.environ.copy()
        env["LEAGUEHELPER_DATA_DIR"] = str(self.data_dir)
        env["LEAGUEHELPER_PORT"] = str(self.port)
        env["LEAGUEHELPER_DEBUG"] = "1" if debugmode.enabled(self.data_dir) else "0"
        env["LEAGUEHELPER_FROZEN"] = "1" if getattr(sys, "frozen", False) else "0"
        if getattr(sys, "frozen", False):
            app_dir = Path(sys.executable).resolve().parent
            worker = app_dir / "workers" / "gemini_worker" / "gemini_worker.exe"
            packs = app_dir / "workers" / "leaguehelper_packs" / "leaguehelper_packs.exe"
            if worker.is_file():
                env["LEAGUEHELPER_GEMINI_WORKER_EXE"] = str(worker)
            if packs.is_file():
                env["LEAGUEHELPER_PACKS_EXE"] = str(packs)
        return env

    def _server_command(self):
        if getattr(sys, "frozen", False):
            return [sys.executable, "--server"]
        return [sys.executable, str(Path(__file__).resolve()), "--server"]

    def _spawn(self, command, label):
        output = open_child_log(self.data_dir, label)
        try:
            return self.process_factory(
                command, cwd=str(self.resources), env=self.child_environment(),
                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                creationflags=_creation_flags(self.console)
            )
        finally:
            output.close()

    def _assign_job(self, process, label):
        if os.name != "nt" or process is None:
            return None
        try:
            job = WindowsJob()
            if not job.assign(process):
                self.logger.warning("%s Job Object assignment failed; using taskkill /T fallback", label)
                job.close()
                return None
            return job
        except Exception:
            self.logger.exception("Could not assign %s to a Job Object; using taskkill /T fallback", label)
            return None

    def ensure_server(self, timeout=SERVER_START_TIMEOUT):
        if probe_health(self.port, opener=self.opener):
            self.server_owned = False
            self.logger.info("Reusing an already-running LeagueHelper server at %s",
                             dashboard_url(self.port))
            return
        command = self._server_command()
        self.logger.info("Starting server: %s", command[0])
        self.server_process = self._spawn(command, "server")
        self.server_owned = True
        self.server_job = self._assign_job(self.server_process, "Server")
        if not wait_for_health(self.port, timeout=timeout, process=self.server_process,
                               opener=self.opener):
            code = self.server_process.poll()
            if code is None:
                terminate_process_tree(self.server_process, self.logger)
            if self.server_job is not None:
                self.server_job.close()
                self.server_job = None
            self.server_process = None
            self.server_owned = False
            raise RuntimeError(
                "LeagueHelper server did not become ready at %s within %.0f seconds. "
                "Check %s" % (health_url(self.port), timeout, self.data_dir / "logs" / "server.log")
            )
        self.logger.info("Server ready at %s", dashboard_url(self.port))

    def start_autocoach(self):
        with self._lock:
            if self._shutdown:
                raise RuntimeError("desktop app is shutting down")
            if self.coach_process is not None and self.coach_process.poll() is None:
                return self.coach_process
            script = self.resources / "AutoCoach.ps1"
            if not script.is_file():
                raise FileNotFoundError("AutoCoach.ps1 is missing from %s" % self.resources)
            powershell = shutil.which("powershell.exe") or shutil.which("powershell") or shutil.which("pwsh")
            if not powershell:
                raise RuntimeError("PowerShell was not found. Install Windows PowerShell 5.1 or PowerShell 7.")
            command = [
                powershell, "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-WindowStyle", "Hidden", "-File", str(script),
                "-TimelineUrl", dashboard_url(self.port) + "/api/events"
            ]
            if getattr(sys, "frozen", False):
                command.append("-NoUpdateCheck")
            self.logger.info("Starting AutoCoach")
            self.coach_process = self._spawn(command, "autocoach")
            self.coach_job = self._assign_job(self.coach_process, "AutoCoach")
            return self.coach_process

    def restart_autocoach(self):
        with self._lock:
            current = self.coach_process
            if current is not None:
                self.logger.info("Restarting AutoCoach")
                terminate_process_tree(current, self.logger)
                self.coach_process = None
            if self.coach_job is not None:
                self.coach_job.close()
                self.coach_job = None
            return self.start_autocoach()

    def start(self, health_timeout=SERVER_START_TIMEOUT):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        seed_user_config(self.resources, self.data_dir)
        self.ensure_server(timeout=health_timeout)
        try:
            self.start_autocoach()
        except Exception:
            self.logger.exception("AutoCoach could not be started; dashboard remains available")

    def open_dashboard(self):
        url = dashboard_url(self.port)
        self.logger.info("Opening dashboard: %s", url)
        return webbrowser.open(url)

    def open_logs(self):
        folder = self.data_dir / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(folder))
        else:
            webbrowser.open(folder.as_uri())

    def shutdown(self):
        with self._lock:
            if self._shutdown:
                return
            self._shutdown = True
            self.logger.info("Shutting down LeagueHelper")
            try:
                if self.coach_process is not None:
                    stopped = terminate_process_tree(self.coach_process, self.logger)
                    self.logger.info("AutoCoach process tree stopped: %s", stopped)
                    self.coach_process = None
            finally:
                if self.coach_job is not None:
                    self.coach_job.close()
                    self.coach_job = None
            try:
                if self.server_owned and self.server_process is not None:
                    stopped = terminate_process_tree(self.server_process, self.logger)
                    self.logger.info("Owned server process tree stopped: %s", stopped)
                    self.server_process = None
                    self.server_owned = False
            finally:
                if self.server_job is not None:
                    self.server_job.close()
                    self.server_job = None


def create_tray_image(resources: Path):
    """Load a shipped icon or draw a simple LeagueHelper fallback with Pillow."""
    from PIL import Image, ImageDraw
    for candidate in (resources / "LeagueHelper.ico", resources / "assets" / "LeagueHelper.ico"):
        if candidate.is_file():
            try:
                return Image.open(candidate).convert("RGBA")
            except OSError:
                pass
    image = Image.new("RGBA", (64, 64), (18, 24, 34, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((3, 3, 61, 61), radius=13, fill=(26, 40, 58, 255),
                           outline=(214, 174, 88, 255), width=3)
    draw.line((16, 45, 28, 17, 39, 45, 48, 25), fill=(245, 241, 230, 255), width=5)
    draw.ellipse((41, 12, 52, 23), fill=(111, 227, 160, 255))
    return image


def find_overlay_hwnd(title=OVERLAY_TITLE, pid=None):
    if os.name != "nt":
        return None
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    target_pid = os.getpid() if pid is None else int(pid)
    found = []
    enum_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t)
    user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    user32.GetWindowThreadProcessId.restype = ctypes.c_uint32
    user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.EnumWindows.argtypes = [enum_type, ctypes.c_ssize_t]
    user32.EnumWindows.restype = ctypes.c_int

    @enum_type
    def callback(hwnd, _):
        window_pid = ctypes.c_uint32()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
        if window_pid.value != target_pid:
            return 1
        buffer = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buffer, len(buffer))
        if title.casefold() in buffer.value.casefold():
            found.append(int(hwnd))
            return 0
        return 1

    user32.EnumWindows(callback, 0)
    return found[0] if found else None


def windows_is_shutting_down():
    """True while Windows signs out or shuts down, which must not be blocked."""
    return os.name == "nt" and bool(ctypes.windll.user32.GetSystemMetrics(0x2000))


def overlay_extended_style(current, interactive=False):
    """Return extended window styles for a tray-only, editable/click-through overlay."""
    layered, tool_window, app_window = 0x00080000, 0x00000080, 0x00040000
    transparent, no_activate = 0x00000020, 0x08000000
    current |= tool_window
    current &= ~app_window
    if interactive:
        # A layered window passes clicks through its transparent pixels, so cards
        # could not be grabbed reliably while editing.
        current &= ~(layered | transparent | no_activate)
    else:
        current |= layered | transparent | no_activate
    return current


def set_overlay_interactive_styles(hwnd, interactive=False):
    """Switch the overlay between editable input and League click-through mode."""
    if os.name != "nt" or not hwnd:
        return False
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    pointer_bits = ctypes.sizeof(ctypes.c_void_p) * 8
    get_name = "GetWindowLongPtrW" if pointer_bits == 64 else "GetWindowLongW"
    set_name = "SetWindowLongPtrW" if pointer_bits == 64 else "SetWindowLongW"
    get_long, set_long = getattr(user32, get_name), getattr(user32, set_name)
    get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
    get_long.restype = ctypes.c_ssize_t
    set_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    set_long.restype = ctypes.c_ssize_t
    user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
    user32.SetWindowPos.restype = ctypes.c_int
    exstyle = -20
    ctypes.set_last_error(0)
    current = int(get_long(hwnd, exstyle))
    last_error = ctypes.get_last_error()
    if current == 0 and last_error:
        raise ctypes.WinError(last_error)
    current = overlay_extended_style(current, interactive=interactive)
    ctypes.set_last_error(0)
    previous = int(set_long(hwnd, exstyle, current))
    last_error = ctypes.get_last_error()
    if previous == 0 and last_error:
        raise ctypes.WinError(last_error)
    if not user32.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(-1), 0, 0, 0, 0,
                               0x0001 | 0x0002 | 0x0010 | 0x0020):
        raise ctypes.WinError(ctypes.get_last_error())
    return True


def apply_clickthrough_styles(hwnd):
    """Compatibility wrapper for normal, non-interactive overlay mode."""
    return set_overlay_interactive_styles(hwnd, interactive=False)


class OverlayBridge:
    """pywebview bridge for the overlay page's own edit controls.

    Keep every attribute private. pywebview scans public attributes recursively
    to build the JavaScript API; a public reference to the application led it
    into the native .NET window, which recursed without end and froze the app.
    """
    def __init__(self, application):
        self._application = application

    def end_overlay_edit_mode(self):
        """Exit edit mode from the overlay's own Done control."""
        self._application._set_overlay_edit_mode(False)
        return True

    def next_overlay_display(self):
        """Move the full-screen overlay to the next display while editing."""
        if not self._application._overlay_edit_mode:
            return False
        return self._application._dispatch_ui(self._application._next_overlay_display_ui)


class DesktopApplication:
    def __init__(self, supervisor: DesktopSupervisor, console=False, no_browser=False,
                 disable_clickthrough=False):
        self.supervisor = supervisor
        self.console = console
        self.no_browser = no_browser
        self.disable_clickthrough = disable_clickthrough
        self.icon = None
        self.window = None
        self._overlay_visible = False
        self._overlay_destroyed = threading.Event()
        self._overlay_game_active = None
        self._overlay_wanted = False  # the user's choice; survives automatic hiding
        self._game_watch_thread = None
        self._quit_event = threading.Event()
        self._quit_done = threading.Event()
        self._tray_thread = None
        self._hotkey_thread = None
        self._hotkey_thread_id = 0
        self._window_lock = threading.RLock()
        self._pending_ui_actions = []
        self._ui_ready_thread = None
        self._overlay_edit_mode = False
        self._dashboard_requested = False
        self._backend_ready = False
        self._watchdog_lock = threading.Lock()
        self._watchdog_file = None
        self.instance_guard = None
        self._overlay_display = None
        self.debug_run = desktop_diagnostics.DebugRun(supervisor.data_dir, logger=supervisor.logger)
        self._update_lock = threading.Lock()
        self._auto_update_thread = None
        if debugmode.enabled(supervisor.data_dir):
            self.debug_run.start(self._app_version(), getattr(sys, "frozen", False))
        self.debug_run.record("application_attached", app_version=self._app_version())

    def _app_version(self):
        try:
            return (self.supervisor.resources / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            return "unknown"

    def _record_debug_event(self, event, **details):
        debug_run = getattr(self, "debug_run", None)
        if debug_run is not None:
            debug_run.record(event, **details)

    def _native_window_ready(self, native):
        if native is None:
            return False
        try:
            return bool(native.IsHandleCreated) and not bool(native.IsDisposed)
        except AttributeError:
            return True

    def _schedule_ui_callback(self, native, callback, args):
        from System import Action
        native.BeginInvoke(Action(lambda callback=callback, args=args: callback(*args)))

    def _dispatch_ui(self, callback, *args):
        """Run native WebView operations on pywebview's owning WinForms UI thread."""
        with self._window_lock:
            native = getattr(self.window, "native", None) if self.window is not None else None
            if not self._native_window_ready(native):
                self._pending_ui_actions.append((callback, args))
                return True

        try:
            self._schedule_ui_callback(native, callback, args)
            return True
        except Exception:
            self.supervisor.logger.exception(
                "Could not dispatch a desktop action to the WebView2 UI thread"
            )
            return False

    def _flush_pending_ui_actions(self):
        """Schedule requests queued before pywebview created its native WinForms handle."""
        with self._window_lock:
            native = getattr(self.window, "native", None) if self.window is not None else None
            if not self._native_window_ready(native):
                return False
            pending = self._pending_ui_actions
            self._pending_ui_actions = []
        for callback, args in pending:
            try:
                self._schedule_ui_callback(native, callback, args)
            except Exception:
                self.supervisor.logger.exception("Could not schedule a queued WebView2 UI action")
        return True

    def _wait_for_native_window(self):
        """Wait briefly for pywebview to create its WinForms handle, then flush requests."""
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            if self._flush_pending_ui_actions():
                return
            if self.window is None:
                return
            time.sleep(0.05)
        if self._pending_ui_actions:
            self.supervisor.logger.warning(
                "WebView2 native window did not become ready; %d desktop action(s) remain queued",
                len(self._pending_ui_actions)
            )

    def _toggle_overlay(self, *_):
        return self._dispatch_ui(self._toggle_overlay_ui)

    def _toggle_overlay_ui(self):
        with self._window_lock:
            if self.window is None:
                self.supervisor.logger.warning(
                    "Overlay unavailable. Install the desktop requirements and ensure WebView2 Runtime is installed."
                )
                return
            try:
                if self._overlay_visible:
                    self.window.hide()
                    self._overlay_visible = False
                    self._overlay_wanted = False
                    self._record_debug_event("overlay_hidden")
                else:
                    if not getattr(self, "_overlay_edit_mode", False) and getattr(
                        self, "_overlay_game_active", None
                    ) is False:
                        self._overlay_wanted = not getattr(self, "_overlay_wanted", False)
                        self.supervisor.logger.info(
                            "Overlay will %s when a match starts "
                            "(use Edit Overlay Layout to preview)",
                            "appear" if self._overlay_wanted else "stay hidden"
                        )
                        self._record_debug_event("overlay_show_blocked_no_game")
                        return
                    self._show_overlay_ui()
                    self._overlay_wanted = True
                    self._record_debug_event("overlay_shown")
                    if not self.disable_clickthrough:
                        timer = threading.Timer(0.8, self._apply_overlay_clickthrough)
                        timer.daemon = True
                        timer.start()
            except Exception:
                self.supervisor.logger.exception("Could not toggle overlay")

    def _hide_overlay_ui(self):
        """Hide the overlay outside an active match unless Edit Mode is active."""
        with self._window_lock:
            if self.window is None:
                return
            if getattr(self, "_overlay_edit_mode", False) or getattr(
                self, "_overlay_game_active", None
            ) is True:
                return
            try:
                self.window.hide()
                self._overlay_visible = False
                self.supervisor.logger.info("Overlay hidden: no active match")
                self._record_debug_event("overlay_hidden_no_game")
            except Exception:
                self.supervisor.logger.exception("Could not hide overlay outside an active match")

    def _sync_overlay_visibility_for_game(self, active):
        self._overlay_game_active = active
        if active is False and getattr(self, "_overlay_visible", False) and not getattr(
            self, "_overlay_edit_mode", False
        ):
            self._dispatch_ui(self._hide_overlay_ui)
        elif active is True and getattr(self, "_overlay_wanted", False) and not getattr(
            self, "_overlay_visible", False
        ):
            self._dispatch_ui(self._restore_overlay_ui)

    def _restore_overlay_ui(self):
        """Show the overlay again for a new match if the user had it on."""
        with self._window_lock:
            if self.window is None or self._overlay_visible or not self._overlay_wanted:
                return
            try:
                self._show_overlay_ui()
                self.supervisor.logger.info("Overlay shown: match active")
                self._record_debug_event("overlay_shown_for_match")
            except Exception:
                self.supervisor.logger.exception("Could not show the overlay for the match")
                return
        if not self.disable_clickthrough:
            # Never on the GUI thread: applying styles also calls evaluate_js.
            timer = threading.Timer(0.25, self._apply_overlay_clickthrough)
            timer.daemon = True
            timer.start()

    def _game_visibility_loop(self):
        while not self._quit_event.wait(GAME_STATE_POLL_SECONDS):
            active = probe_game_active(
                self.supervisor.port, opener=getattr(self.supervisor, "opener", None)
            )
            self._sync_overlay_visibility_for_game(active)

    def _show_overlay_ui(self):
        """Show the overlay transparent and covering its display (GUI thread)."""
        self._prepare_overlay_surface_ui()
        self.window.show()
        self._overlay_visible = True
        self._fit_overlay_ui()

    def _prepare_overlay_surface_ui(self):
        native = getattr(self.window, "native", None)
        if os.name != "nt" or native is None:
            return
        try:
            if not make_surface_transparent(native):
                self.supervisor.logger.warning("Windows rejected the overlay transparency request")
        except Exception:
            self.supervisor.logger.exception("Could not make the overlay background transparent")

    def _fit_overlay_ui(self):
        """Size the window in physical pixels, which is correct at any DPI scale."""
        hwnd = find_overlay_hwnd()
        if not hwnd:
            return False
        monitors = list_monitors()
        if self._overlay_display is None:
            saved = load_overlay_geometry(self.supervisor.data_dir, monitors[0])
            self._overlay_display = monitor_index(saved, monitors)
        bounds = overlay_window_bounds(monitors[self._overlay_display % len(monitors)])
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.SetWindowPos.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_uint32
        ]
        user32.SetWindowPos.restype = ctypes.c_int
        # SWP_NOZORDER | SWP_NOACTIVATE
        fitted = bool(user32.SetWindowPos(
            ctypes.c_void_p(hwnd), None, bounds["x"], bounds["y"],
            bounds["width"], bounds["height"], 0x0004 | 0x0010
        ))
        self.supervisor.logger.debug("Overlay fitted to display %s: %s", self._overlay_display, bounds)
        self._record_debug_event("overlay_fitted", success=fitted, **bounds)
        try:
            save_overlay_geometry(self.supervisor.data_dir, bounds)
        except OSError:
            self.supervisor.logger.exception("Could not save the overlay display")
        return fitted

    def _next_overlay_display_ui(self):
        self._overlay_display = ((self._overlay_display or 0) + 1) % len(list_monitors())
        return self._fit_overlay_ui()

    def _on_overlay_loaded(self, *_):
        self._dispatch_ui(self._settle_overlay_ui)
        self._apply_overlay_clickthrough()

    def _settle_overlay_ui(self):
        # pywebview shows a transparent window on navigation even when it was
        # created hidden. Keep the documented "starts hidden" behaviour and
        # keep the overlay hidden outside active matches unless Edit Mode is active.
        if self.window is None:
            return
        self._prepare_overlay_surface_ui()
        outside_game = getattr(self, "_overlay_game_active", None) is False
        if (not self._overlay_visible or outside_game) and not self._overlay_edit_mode:
            try:
                self.window.hide()
                self._overlay_visible = False
            except Exception:
                self.supervisor.logger.exception("Could not hide the overlay after loading")

    def _apply_overlay_clickthrough(self, *_):
        if self.disable_clickthrough:
            return
        hwnd = find_overlay_hwnd()
        if not hwnd:
            self.supervisor.logger.warning("Overlay HWND not found; click-through styles were not applied")
            return
        try:
            if set_overlay_interactive_styles(hwnd, interactive=self._overlay_edit_mode):
                mode = "edit mode" if self._overlay_edit_mode else "click-through"
                self.supervisor.logger.info("Overlay %s styles applied to HWND %s", mode, hwnd)
                self._record_debug_event("overlay_native_styles_applied", mode=mode)
            if self.window is not None:
                try:
                    self.window.evaluate_js("window.__leagueHelperSetEditMode(%s)" %
                                            ("true" if self._overlay_edit_mode else "false"))
                except Exception:
                    pass
        except Exception:
            self.supervisor.logger.exception("Failed to apply overlay click-through styles")

    def _on_overlay_closing(self):
        # pywebview cancels the close when a handler returns False. Quit must
        # return True: the reverse left a hidden process running after every Quit.
        if self._quit_event.is_set() or windows_is_shutting_down():
            return True
        try:
            self.window.hide()
            self._overlay_visible = False
            return False
        except Exception:
            self.supervisor.logger.exception("Could not hide overlay during a user close")
            return True

    def _on_quit(self, *_):
        if self._quit_event.is_set():
            return
        self._quit_event.set()
        self._arm_watchdog(QUIT_LIMIT_SECONDS, exit_process=True)
        if self._hotkey_thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(
                    self._hotkey_thread_id, 0x0012, 0, 0  # WM_QUIT
                )
            except Exception:
                pass
        try:
            self._record_debug_event("application_shutdown_requested")
        except Exception:
            self.supervisor.logger.exception("Could not record the shutdown event")
        try:
            if self.icon is not None:
                self.icon.stop()
        except Exception:
            self.supervisor.logger.exception("Could not stop the system tray icon")
        try:
            self.supervisor.shutdown()
        except Exception:
            self.supervisor.logger.exception("Could not stop the desktop supervisor during shutdown")
        finally:
            dispatched = self._dispatch_ui(self._destroy_overlay_window)
            destroyed = getattr(self, "_overlay_destroyed", None)
            if (
                dispatched
                and destroyed is not None
                and getattr(self, "window", None) is not None
                and threading.current_thread() is not threading.main_thread()
            ):
                destroyed.wait(OVERLAY_DESTROY_TIMEOUT_SECONDS)
            try:
                terminate_child_processes(logger=self.supervisor.logger)
            except Exception:
                self.supervisor.logger.exception("Could not clean up overlay/worker child processes")
            guard = getattr(self, "instance_guard", None)
            if guard is not None:
                guard.close()
            done = getattr(self, "_quit_done", None)
            if done is not None:
                done.set()

    def _arm_watchdog(self, seconds, exit_process=False):
        """Dump all thread stacks to logs/hang.log if Python stops responding.

        faulthandler's timer runs outside the interpreter lock, so it also works
        when every Python thread is blocked. On Quit it ends the process, because
        a leftover instance would keep the port, hotkeys and instance lock.
        """
        handle = getattr(self, "_watchdog_file", None)
        if handle is None:
            return
        with self._watchdog_lock:
            if self._quit_event.is_set() and not exit_process:
                return
            faulthandler.dump_traceback_later(seconds, exit=exit_process, file=handle)

    def _start_watchdog(self):
        try:
            path = self.supervisor.data_dir / "logs" / "hang.log"
            if path.is_file() and path.stat().st_size > LOG_MAX_BYTES:
                path.unlink()
            self._watchdog_file = path.open("a", encoding="utf-8")
        except OSError:
            self.supervisor.logger.exception("Hang diagnostics are unavailable")
            return

        def beat():
            while True:
                self._arm_watchdog(HANG_DUMP_SECONDS)
                if self._quit_event.wait(HEARTBEAT_SECONDS):
                    return

        threading.Thread(target=beat, name="LeagueHelperHeartbeat", daemon=True).start()

    def _in_background(self, callback):
        """Wrap a tray action so the tray's own thread never waits for it."""
        def action(icon, item):
            threading.Thread(target=callback, name="LeagueHelperTrayAction", daemon=True).start()
        return action

    def _set_tray_status(self, status):
        if self.icon is None:
            return
        try:
            self.icon.title = ("%s %s - %s" % (APP_NAME, self._app_version(), status))[:120]
        except Exception:
            self.supervisor.logger.debug("Could not update the tray tooltip", exc_info=True)

    def _request_dashboard(self):
        """Open the dashboard now, or as soon as the server is ready."""
        if self._backend_ready:
            self.supervisor.open_dashboard()
        else:
            self._dashboard_requested = True

    def _destroy_overlay_window(self):
        """Close the native form on its owning GUI thread, even if it was never shown."""
        try:
            if self.window is not None:
                try:
                    native = getattr(self.window, "native", None)
                    if native is not None:
                        # Window.destroy() waits for pywebview's shown event. This
                        # overlay starts hidden, so close the owning WinForms form.
                        native.Close()
                    else:
                        self.window.destroy()
                except Exception:
                    self.supervisor.logger.exception("Could not destroy the WebView2 overlay window")
        finally:
            self._overlay_visible = False
            destroyed = getattr(self, "_overlay_destroyed", None)
            if destroyed is not None:
                destroyed.set()

    def _make_tray(self):
        import pystray
        verification_items = [
            pystray.MenuItem(
                label,
                self._in_background(
                    lambda check_id=check_id, label=label:
                        self._record_verification_result(check_id, label)
                )
            )
            for check_id, label in desktop_diagnostics.VERIFICATION_CHECKS
        ]
        menu = pystray.Menu(
            pystray.MenuItem("Open Dashboard", self._in_background(self._request_dashboard)),
            pystray.MenuItem("Check for Updates", self._in_background(self._check_for_updates)),
            pystray.MenuItem("Start Debugging Run", self._in_background(self._start_debug_run)),
            pystray.MenuItem("Record Test Result", pystray.Menu(*verification_items)),
            pystray.MenuItem("Export Debug Bundle", self._in_background(self._export_debug_bundle)),
            pystray.MenuItem("Toggle Borderless Overlay", self._toggle_overlay),
            pystray.MenuItem("Edit Overlay Layout", self._toggle_overlay_edit_mode),
            pystray.MenuItem("Reset Overlay Layout", self._reset_overlay_layout),
            pystray.MenuItem("Restart AutoCoach", self._in_background(self._restart_from_tray)),
            pystray.MenuItem("Open Logs Folder", self._in_background(self._open_logs_folder)),
            pystray.MenuItem("Quit", self._in_background(self._on_quit))
        )
        return pystray.Icon(APP_NAME, create_tray_image(self.supervisor.resources),
                            "LeagueHelper - starting", menu)

    def _open_logs_folder(self):
        self.supervisor.open_logs()

    def _toggle_overlay_edit_mode(self, *_):
        """Toggle pointer editing on the WebView2 UI thread."""
        return self._dispatch_ui(self._toggle_overlay_edit_mode_ui)

    def _toggle_overlay_edit_mode_ui(self):
        return self._set_overlay_edit_mode_ui(not self._overlay_edit_mode)

    def _set_overlay_edit_mode(self, enabled):
        """Request a pointer-editing state change on the WebView2 UI thread."""
        return self._dispatch_ui(self._set_overlay_edit_mode_ui, bool(enabled))

    def _set_overlay_edit_mode_ui(self, enabled):
        self._overlay_edit_mode = bool(enabled)
        if self.window is None:
            self._overlay_edit_mode = False
            self.supervisor.logger.warning("Cannot edit overlay: WebView2 window is unavailable")
            return False
        if enabled:
            self._overlay_wanted = True  # after editing, show it in the next match
        if enabled and not self._overlay_visible:
            try:
                self._show_overlay_ui()
            except Exception:
                self.supervisor.logger.exception("Could not show overlay for layout editing")
                self._overlay_edit_mode = False
                return False
        if not self._overlay_edit_mode and self._overlay_visible and getattr(
            self, "_overlay_game_active", None
        ) is False:
            try:
                self.window.hide()
                self._overlay_visible = False
                self.supervisor.logger.info("Overlay hidden after exiting edit mode (no active match)")
                self._record_debug_event("overlay_hidden_no_game")
            except Exception:
                self.supervisor.logger.exception("Could not hide overlay after exiting edit mode")
        timer = threading.Timer(0.25, self._apply_overlay_clickthrough)
        timer.daemon = True
        timer.start()
        self.supervisor.logger.info("Overlay layout edit mode %s",
                                    "enabled" if self._overlay_edit_mode else "disabled")
        self._record_debug_event("overlay_edit_mode", enabled=self._overlay_edit_mode)
        return True

    def _reset_overlay_layout(self, *_):
        """Request a layout reset on the WebView2 UI thread."""
        return self._dispatch_ui(self._reset_overlay_layout_ui)

    def _reset_overlay_layout_ui(self):
        if self.window is None:
            return
        try:
            self._overlay_display = 0
            self._fit_overlay_ui()
            # evaluate_js waits for the GUI thread, so it must not run on it.
            threading.Thread(
                target=self.window.evaluate_js, args=("window.__leagueHelperResetLayout()",),
                name="LeagueHelperOverlayReset", daemon=True
            ).start()
            self.supervisor.logger.info("Overlay layout reset to defaults")
        except Exception:
            self.supervisor.logger.exception("Could not reset overlay layout")

    def _start_debug_run(self, *_):
        prompt = (
            "Start an opt-in LeagueHelper debugging run?\n\n"
            "It records technical app events and the selected desktop log files. "
            "It does not capture screenshots or intentionally collect API keys, "
            "configuration files, the timeline database or game snapshots.\n\n"
            "You can record Pass/Fail/Blocked for each test from the tray and "
            "export a ZIP when finished."
        )
        if ctypes.windll.user32.MessageBoxW(None, prompt, APP_NAME, 0x34) != 6:
            return
        started = self.debug_run.start(self._app_version(), getattr(sys, "frozen", False))
        if started:
            self.supervisor.logger.info("Opt-in debugging run started")
            ctypes.windll.user32.MessageBoxW(
                None, "Debugging run started. Perform the acceptance checks, "
                "record their results from the tray, then choose Export Debug Bundle.",
                APP_NAME, 0x40
            )
        else:
            ctypes.windll.user32.MessageBoxW(None, "A debugging run is already active.", APP_NAME, 0x40)

    def _record_verification_result(self, check_id, label):
        if not self.debug_run.active:
            ctypes.windll.user32.MessageBoxW(None, "Start a Debugging Run first.", APP_NAME, 0x30)
            return
        prompt = (
            "Did this test pass?\n\n%s\n\n"
            "Yes = Pass\nNo = Fail\nCancel = Blocked / could not test"
        ) % label
        answer = ctypes.windll.user32.MessageBoxW(None, prompt, APP_NAME, 0x23)
        result = {6: "pass", 7: "fail", 2: "blocked"}.get(answer)
        if result:
            self._record_debug_event("verification_result", check_id=check_id, label=label, result=result)
            self.supervisor.logger.info("Debug verification result: %s = %s", check_id, result)

    def _export_debug_bundle(self, *_):
        if not self.debug_run.active:
            ctypes.windll.user32.MessageBoxW(None, "There is no active debugging run to export.", APP_NAME, 0x30)
            return
        prompt = (
            "Finish the debugging run and create a ZIP?\n\n"
            "The bundle includes the run event log and desktop.log plus its "
            "rotated copies. Desktop logs can contain technical error details "
            "and child-process output; inspect the ZIP before sharing it."
        )
        if ctypes.windll.user32.MessageBoxW(None, prompt, APP_NAME, 0x34) != 6:
            return
        try:
            path = self.debug_run.export_bundle()
            if debugmode.enabled(self.supervisor.data_dir):
                self.debug_run.start(self._app_version(), getattr(sys, "frozen", False))
            ctypes.windll.user32.MessageBoxW(
                None, "Debug bundle created:\n\n%s\n\nIt is in the LeagueHelper logs folder." % path,
                APP_NAME, 0x40
            )
            if os.name == "nt":
                os.startfile(str(path.parent))
        except Exception:
            self.supervisor.logger.exception("Could not export debugging bundle")
            ctypes.windll.user32.MessageBoxW(None, "Could not export the debug bundle. See desktop.log.", APP_NAME, 0x10)

    def _check_for_updates(self, *_):
        """Manually check GitHub Releases and offer a verified in-place upgrade."""
        if not getattr(sys, "frozen", False):
            ctypes.windll.user32.MessageBoxW(
                None, "Automatic updates are available in the installed Windows build.",
                APP_NAME, 0x40
            )
            return
        threading.Thread(
            target=self._perform_update_check, kwargs={"source": "manual"},
            name="LeagueHelper-UpdateCheck", daemon=True
        ).start()

    def _start_automatic_update_checks(self):
        if not getattr(sys, "frozen", False) or self._auto_update_thread is not None:
            return
        self._auto_update_thread = threading.Thread(
            target=self._automatic_update_loop, name="LeagueHelper-AutoUpdate", daemon=True
        )
        self._auto_update_thread.start()
        self.supervisor.logger.info(
            "Automatic update checks scheduled: startup in %.0fs, then every %.1fh",
            AUTO_UPDATE_START_DELAY, AUTO_UPDATE_INTERVAL / 3600.0
        )
        self._record_debug_event("automatic_update_scheduler_started")

    def _automatic_update_loop(self):
        delay = AUTO_UPDATE_START_DELAY
        while not self._quit_event.wait(delay):
            game_status = league_game_running()
            if game_status is not False:
                reason = "game_running" if game_status else "game_status_unknown"
                self.supervisor.logger.info(
                    "Automatic update check deferred (%s); retrying in %.0f minutes",
                    reason, AUTO_UPDATE_GAME_RETRY / 60.0
                )
                self._record_debug_event("automatic_update_deferred", reason=reason)
                delay = AUTO_UPDATE_GAME_RETRY
                continue
            result = self._perform_update_check(source="automatic")
            delay = AUTO_UPDATE_GAME_RETRY if result in ("failed", "deferred", "busy") else AUTO_UPDATE_INTERVAL

    def _perform_update_check(self, source="manual"):
        if not self._update_lock.acquire(False):
            self.supervisor.logger.info("Update check skipped: another check is already running")
            self._record_debug_event("update_check_skipped", reason="already_running", source=source)
            return "busy"
        try:
            game_status = league_game_running()
            if game_status is not False:
                reason = "game_running" if game_status else "game_status_unknown"
                self.supervisor.logger.info("Update check deferred (%s)", reason)
                self._record_debug_event("update_check_deferred", reason=reason, source=source)
                if source == "manual":
                    ctypes.windll.user32.MessageBoxW(
                        None, "LeagueHelper will check for updates after the game is closed. "
                        "No update was downloaded or installed.", APP_NAME, 0x40
                    )
                return "deferred"

            self._record_debug_event("update_check_started", source=source)
            current = (self.supervisor.resources / "VERSION").read_text(encoding="utf-8").strip()
            result = installer_updater.fetch_latest_release(current)
            if not result.get("ok"):
                raise RuntimeError(result.get("error") or "Update check failed.")
            self._record_debug_event(
                "update_check_result", source=source, status=result.get("status"),
                current=current, latest=result.get("latest")
            )
            if result.get("status") == "up_to_date":
                self.supervisor.logger.info("Update check complete: already on %s", current)
                if source == "manual":
                    ctypes.windll.user32.MessageBoxW(
                        None, "LeagueHelper is up to date (version %s)." % current, APP_NAME, 0x40
                    )
                return "up_to_date"

            prompt = (
                "LeagueHelper %s is available (you have %s).\n\n"
                "Install the update now? Your Gemini key and settings will be preserved."
                % (result["latest"], current)
            )
            answer = ctypes.windll.user32.MessageBoxW(None, prompt, APP_NAME, 0x24)
            if answer != 6:
                self.supervisor.logger.info("User deferred LeagueHelper %s update", result["latest"])
                self._record_debug_event("update_install_declined", version=result["latest"])
                return "declined"

            game_status = league_game_running()
            if game_status is not False:
                reason = "game_running" if game_status else "game_status_unknown"
                self.supervisor.logger.info("Update handoff deferred after prompt (%s)", reason)
                self._record_debug_event("update_handoff_deferred", reason=reason)
                return "deferred"

            downloaded = installer_updater.download_verified_installer(result, self.supervisor.data_dir)
            if not downloaded.get("ok"):
                raise RuntimeError(downloaded.get("error") or "Installer download failed.")
            helper = self.supervisor.resources / "tools" / "apply_installer_update.ps1"
            if not helper.is_file():
                raise RuntimeError("The update helper is missing from this installation.")
            powershell = shutil.which("powershell.exe") or shutil.which("powershell")
            if not powershell:
                raise RuntimeError("Windows PowerShell could not be found.")
            command = [
                powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                "-File", str(helper), "-ParentProcessId", str(os.getpid()),
                "-InstallerPath", downloaded["path"], "-AppPath", str(Path(sys.executable).resolve()),
            ]
            self._record_debug_event(
                "update_handoff_started", version=result["latest"],
                installer_bytes=downloaded.get("bytes")
            )
            subprocess.Popen(
                command, cwd=str(self.supervisor.resources), stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=_creation_flags(False)
            )
            self.supervisor.logger.info(
                "Verified LeagueHelper %s installer downloaded; handing off update.", result["latest"]
            )
            self._on_quit()
            return "installing"
        except Exception as exc:
            self.supervisor.logger.exception("In-app update failed")
            self._record_debug_event("update_check_failed", source=source, error_type=type(exc).__name__)
            if source == "manual":
                ctypes.windll.user32.MessageBoxW(
                    None, "LeagueHelper could not update.\n\n%s\n\nSee desktop.log in the LeagueHelper logs folder." % exc,
                    APP_NAME, 0x10
                )
            return "failed"
        finally:
            self._update_lock.release()

    def _restart_from_tray(self):
        try:
            self.supervisor.restart_autocoach()
        except Exception:
            self.supervisor.logger.exception("AutoCoach restart failed")

    def _hotkey_loop(self):
        """Global recovery shortcuts: Ctrl+Shift+F10 show/hide, F11 edit/lock."""
        if os.name != "nt":
            return

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        class MSG(ctypes.Structure):
            _fields_ = [
                ("hwnd", ctypes.c_void_p), ("message", ctypes.c_uint),
                ("wParam", ctypes.c_size_t), ("lParam", ctypes.c_ssize_t),
                ("time", ctypes.c_ulong), ("pt", POINT)
            ]

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        thread_id = kernel32.GetCurrentThreadId()
        self._hotkey_thread_id = int(thread_id)
        user32.RegisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                          ctypes.c_uint, ctypes.c_uint]
        user32.RegisterHotKey.restype = ctypes.c_int
        user32.UnregisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.UnregisterHotKey.restype = ctypes.c_int
        user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), ctypes.c_void_p,
                                       ctypes.c_uint, ctypes.c_uint]
        user32.GetMessageW.restype = ctypes.c_int
        user32.PeekMessageW.argtypes = [ctypes.POINTER(MSG), ctypes.c_void_p,
                                        ctypes.c_uint, ctypes.c_uint, ctypes.c_uint]
        user32.PeekMessageW.restype = ctypes.c_int
        user32.PostThreadMessageW.argtypes = [ctypes.c_uint, ctypes.c_uint,
                                              ctypes.c_size_t, ctypes.c_ssize_t]
        user32.PostThreadMessageW.restype = ctypes.c_int

        message = MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # create this thread's message queue
        modifiers = 0x0002 | 0x0004 | 0x4000  # CTRL | SHIFT | MOD_NOREPEAT
        registered = []
        try:
            for hotkey_id, virtual_key, description in (
                (1, 0x79, "Ctrl+Shift+F10 show/hide overlay"),
                (2, 0x7A, "Ctrl+Shift+F11 edit/lock overlay"),
            ):
                if user32.RegisterHotKey(None, hotkey_id, modifiers, virtual_key):
                    registered.append(hotkey_id)
                else:
                    self.supervisor.logger.warning(
                        "Could not register %s (possibly already in use)", description
                    )
            if not registered:
                return
            self.supervisor.logger.info(
                "Overlay shortcuts active: Ctrl+Shift+F10 show/hide; Ctrl+Shift+F11 edit/lock"
            )
            self._record_debug_event("overlay_hotkeys_registered", hotkey_ids=registered)
            while not self._quit_event.is_set():
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result <= 0:
                    break
                if message.message == 0x0312:  # WM_HOTKEY
                    if message.wParam == 1:
                        self._record_debug_event("overlay_hotkey_pressed", hotkey="Ctrl+Shift+F10")
                        self._toggle_overlay()
                    elif message.wParam == 2:
                        self._record_debug_event("overlay_hotkey_pressed", hotkey="Ctrl+Shift+F11")
                        self._toggle_overlay_edit_mode()
        except Exception:
            self.supervisor.logger.exception("Global overlay hotkey loop failed")
        finally:
            for hotkey_id in registered:
                try:
                    user32.UnregisterHotKey(None, hotkey_id)
                except Exception:
                    pass
            self._hotkey_thread_id = 0

    def run(self):
        if os.name != "nt":
            raise RuntimeError("The unified desktop launcher is currently supported on Windows.")
        try:
            self._start_watchdog()
            if self.instance_guard is not None:
                self.instance_guard.listen(self._request_dashboard)
            # The tray comes first, with its complete static menu. Nothing slow
            # (server start, updates, WebView2) runs on the tray thread.
            self.icon = self._make_tray()
            # Keep the Windows notification-area icon on its own message-loop
            # thread. This is the documented Windows integration pattern and
            # leaves the WebView2 GUI loop on the main thread.
            self._tray_thread = threading.Thread(
                target=self.icon.run, name="LeagueHelperTray", daemon=True
            )
            self._tray_thread.start()
            self._record_debug_event("tray_thread_started")
            self._hotkey_thread = threading.Thread(
                target=self._hotkey_loop, name="LeagueHelperOverlayHotkeys", daemon=True
            )
            self._hotkey_thread.start()

            try:
                self.supervisor.start()
            except Exception:
                if self._quit_event.is_set():
                    return 0  # Quit was chosen while the server was starting.
                raise
            if self._quit_event.is_set():
                return 0
            self._record_debug_event("desktop_supervisor_started", app_version=self._app_version())
            self._backend_ready = True
            self._overlay_game_active = probe_game_active(
                self.supervisor.port, opener=getattr(self.supervisor, "opener", None)
            )
            self._game_watch_thread = threading.Thread(
                target=self._game_visibility_loop, name="LeagueHelperGameWatch", daemon=True
            )
            self._game_watch_thread.start()
            self._set_tray_status("running")
            if self._dashboard_requested or not self.no_browser:
                self.supervisor.open_dashboard()
            self._start_automatic_update_checks()

            try:
                if getattr(sys, "frozen", False):
                    clear_bundled_download_marks(
                        self.supervisor.resources, logger=self.supervisor.logger
                    )
                import webview
                overlay_url = dashboard_url(self.supervisor.port) + "/overlay?bg=transparent&preset=corner"
                self.window = webview.create_window(
                    # Created off screen: pywebview flashes the window during
                    # navigation. _fit_overlay_ui covers the display when shown.
                    OVERLAY_TITLE, overlay_url, width=640, height=360,
                    x=-20000, y=-20000, frameless=True, transparent=True, on_top=True,
                    easy_drag=False, hidden=True, resizable=True, confirm_close=False,
                    js_api=OverlayBridge(self)
                )
                try:
                    self.window.events.shown += self._apply_overlay_clickthrough
                    self.window.events.loaded += self._on_overlay_loaded
                    self.window.events.closing += self._on_overlay_closing
                except Exception:
                    self.supervisor.logger.debug("Some WebView2 window events are unavailable")
                self.supervisor.logger.info("WebView2 overlay initialized (initially hidden)")
                self._record_debug_event("webview_overlay_initialized")
                # pywebview creates its native WinForms STA thread inside start().
                # Tray/hotkey requests are marshalled to that form with BeginInvoke.
                self._ui_ready_thread = threading.Thread(
                    target=self._wait_for_native_window,
                    name="LeagueHelperWebViewReady", daemon=True
                )
                self._ui_ready_thread.start()
                webview.start(
                    gui="edgechromium", debug=self.console, private_mode=False,
                    storage_path=str(self.supervisor.data_dir / "webview")
                )
            except ImportError:
                self.supervisor.logger.exception(
                    "pywebview is not installed; desktop tray/dashboard remain available, overlay is disabled"
                )
                self._quit_event.wait()
            except Exception:
                self.supervisor.logger.exception(
                    "WebView2 overlay could not start; desktop tray/dashboard remain available"
                )
                self._quit_event.wait()
            return 0
        except Exception as exc:
            self.supervisor.logger.exception("Desktop supervisor startup failed")
            if self.console:
                raise
            if os.name == "nt":
                try:
                    message = (
                        "LeagueHelper could not start.\n\n"
                        + str(exc)
                        + "\n\nLogs: "
                        + str(self.supervisor.data_dir / "logs")
                    )
                    ctypes.windll.user32.MessageBoxW(None, message, "LeagueHelper", 0x10)
                except Exception:
                    pass
            return 1
        finally:
            self._on_quit()
            # Quit may still be stopping AutoCoach on another thread.
            self._quit_done.wait(QUIT_LIMIT_SECONDS)
            if self._tray_thread and self._tray_thread.is_alive():
                self._tray_thread.join(timeout=3)
            if self._hotkey_thread and self._hotkey_thread.is_alive():
                self._hotkey_thread.join(timeout=3)


def _run_server_mode():
    root = resource_root()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    if sys.stdout is None or sys.stderr is None:
        logs = resolve_data_dir() / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        handle = open(logs / "server.log", "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = handle
        if sys.stderr is None:
            sys.stderr = handle
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        except (AttributeError, ValueError, OSError):
            pass
    from ui import server
    server.main()


def _self_test():
    root = resource_root()
    data_dir = resolve_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    logger = configure_logging(data_dir)
    if os.name == "nt":
        clear_bundled_download_marks(root, logger=logger)
    import pystray
    from PIL import Image  # noqa: F401
    import webview  # noqa: F401
    if os.name == "nt":
        # Load the exact pywebview backend used at runtime, including its
        # Python.NET bootstrap and bundled WebView2 interop assemblies.
        import webview.platforms.edgechromium  # noqa: F401

    # Construct the complete tray menu and let pystray validate every action.
    probe = DesktopApplication.__new__(DesktopApplication)
    probe.supervisor = type("SelfTestSupervisor", (), {"resources": root})()
    probe._make_tray()

    ok = bool(root.is_dir() and data_dir.is_dir())
    print("LeagueHelper packaged self-test: %s" % ("passed" if ok else "failed"))
    return ok


def _ask(message, flags):
    return ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, flags)


def _stop_leftover_processes(pids, logger):
    """End leftover LeagueHelper processes that the user agreed to close."""
    for pid in pids:
        logger.warning("Closing leftover LeagueHelper process %s at the user's request", pid)
        try:
            subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], check=False,
                           capture_output=True, timeout=12, creationflags=_creation_flags(False))
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("Could not close process %s: %s", pid, exc)


def claim_single_instance(guard, logger, ask=_ask, older=None, stop=_stop_leftover_processes,
                          process_info=None, leftover_wait=5.0):
    """Return True when this process may run as the only desktop instance."""
    older = single_instance.older_processes if older is None else older
    process_info = single_instance.process_info if process_info is None else process_info
    executable = Path(sys.executable).name
    if not guard.acquire():
        if guard.activate_existing():
            logger.info("LeagueHelper is already running; its dashboard was brought forward")
            return False
        pid = guard.owner_pid()
        info = process_info(pid) if pid else None
        # Never end an unrelated process that happens to reuse a recorded PID.
        if not info or Path(info[0]).name.casefold() != executable.casefold():
            logger.error("Another LeagueHelper holds the instance lock but does not respond")
            ask("LeagueHelper is already running but does not respond.\n\n"
                "End LeagueHelper in Task Manager, then start it again.", 0x30)
            return False
        if ask("LeagueHelper is already running but does not respond.\n\n"
               "Close it and start again?", 0x34) != 6:
            return False
        stop([pid], logger)
        if not guard.acquire_within(10.0):
            logger.error("The previous LeagueHelper instance could not be closed")
            return False
    if getattr(sys, "frozen", False):
        leftovers = older(executable)
        # After an update or a normal Quit the previous process may still be closing.
        deadline = time.monotonic() + leftover_wait
        while leftovers and time.monotonic() < deadline:
            time.sleep(0.25)
            leftovers = older(executable)
        if leftovers:
            logger.warning("Older LeagueHelper processes without an instance lock: %s", leftovers)
            if ask("Another LeagueHelper (an older version, or one that did not close "
                   "properly) is still running.\n\nRunning both stops coaching advice from "
                   "appearing. Close the other one and continue?", 0x34) != 6:
                guard.close()
                return False
            stop(leftovers, logger)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="LeagueHelper Windows desktop launcher")
    parser.add_argument("--console", action="store_true", help="show child process consoles for debugging")
    parser.add_argument("--no-browser", action="store_true", help="do not open the dashboard automatically")
    parser.add_argument("--disable-clickthrough", action="store_true",
                        help="debug overlay interaction without native click-through")
    parser.add_argument("--server", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--self-test", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.console and os.name == "nt" and sys.stdout is None:
        try:
            ctypes.windll.kernel32.AllocConsole()
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)
        except Exception:
            pass
    if args.server:
        _run_server_mode()
        return 0
    if args.self_test:
        return 0 if _self_test() else 1
    try:
        data_dir = resolve_data_dir()
        supervisor = DesktopSupervisor(
            resources=resource_root(), data_dir=data_dir,
            port=resolve_port(), console=args.console
        )
        guard = single_instance.InstanceGuard(data_dir)
        if not claim_single_instance(guard, supervisor.logger):
            return 0
        try:
            app = DesktopApplication(
                supervisor, console=args.console, no_browser=args.no_browser,
                disable_clickthrough=args.disable_clickthrough
            )
            app.instance_guard = guard
            return app.run()
        finally:
            if guard is not None:
                guard.close()
    except Exception as exc:
        logger = configure_logging(resolve_data_dir())
        logger.exception("LeagueHelper desktop startup failed: %s", exc)
        if args.console:
            raise
        return 1


if __name__ == "__main__":
    exit_code = main()
    logging.shutdown()
    for output in (sys.stdout, sys.stderr):
        try:
            output.flush()
        except (AttributeError, ValueError, OSError):
            pass
    # Background WebView2 callbacks can wait forever for a closed page. Everything
    # is already stopped and saved, so do not let them keep a hidden process alive.
    os._exit(int(exit_code or 0))
