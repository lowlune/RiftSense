#!/usr/bin/env python3
"""LeagueHelper Windows desktop supervisor.

The core web server and AutoCoach remain independently runnable. This module
owns desktop-only dependencies and supervises the server, PowerShell coach,
tray icon, and optional WebView2 overlay.
"""
from __future__ import annotations

import argparse
import ctypes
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

from tools import desktop_diagnostics, installer_updater

APP_NAME = "LeagueHelper"
DEFAULT_PORT = 7777
SERVER_START_TIMEOUT = 240.0
HEALTH_INTERVAL = 1.0
AUTO_UPDATE_START_DELAY = 60.0
AUTO_UPDATE_INTERVAL = 6 * 60 * 60.0
AUTO_UPDATE_GAME_RETRY = 15 * 60.0
LOG_MAX_BYTES = 2 * 1024 * 1024
LOG_BACKUPS = 5
OVERLAY_TITLE = "LeagueHelper Overlay"
OVERLAY_WIDTH = 500
OVERLAY_HEIGHT = 310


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
        if probe_health(port, timeout=min(2.0, max(0.1, interval)), opener=opener):
            return True
        if process is not None and process.poll() is not None:
            return False
        sleeper(interval)
    return False


def load_overlay_geometry(data_dir: Path, screen_width: int = 1920):
    """Load saved overlay bounds, defaulting to the top-right of the primary display."""
    default = {"x": max(0, int(screen_width) - OVERLAY_WIDTH - 24), "y": 32,
               "width": OVERLAY_WIDTH, "height": OVERLAY_HEIGHT}
    try:
        value = json.loads((Path(data_dir) / "overlay_layout.json").read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            return default
        return {"x": int(value.get("x", default["x"])),
                "y": int(value.get("y", default["y"])),
                "width": max(320, min(1400, int(value.get("width", default["width"])))),
                "height": max(180, min(1000, int(value.get("height", default["height"]))))}
    except (OSError, ValueError, TypeError):
        return default


def save_overlay_geometry(data_dir: Path, bounds: dict):
    """Atomically persist overlay bounds without touching other user settings."""
    path = Path(data_dir) / "overlay_layout.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = {"x": int(bounds["x"]), "y": int(bounds["y"]),
            "width": max(320, min(1400, int(bounds["width"]))),
            "height": max(180, min(1000, int(bounds["height"])))}
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(safe, indent=2), encoding="utf-8")
    temporary.replace(path)


def configure_logging(data_dir: Path) -> logging.Logger:
    logs_dir = data_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("leaguehelper.desktop")
    logger.setLevel(logging.INFO)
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


def verification_menu_action(callback, check_id, label):
    """Create a pystray-compatible two-argument action with captured test context."""
    def action(icon, item):
        callback(check_id, label)
    return action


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


def _pipe_child_output(stream, logger, label):
    try:
        for line in iter(stream.readline, ""):
            if not line:
                break
            logger.info("[%s] %s", label, line.rstrip())
    except (OSError, ValueError) as exc:
        logger.debug("Output reader for %s stopped: %s", label, exc)
    finally:
        try:
            stream.close()
        except OSError:
            pass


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
        self.coach_process = None
        self.coach_job = None
        self._lock = threading.RLock()
        self._shutdown = False

    def child_environment(self):
        env = os.environ.copy()
        env["LEAGUEHELPER_DATA_DIR"] = str(self.data_dir)
        env["LEAGUEHELPER_PORT"] = str(self.port)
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

    def _start_reader(self, process, label):
        if process.stdout is not None:
            thread = threading.Thread(
                target=_pipe_child_output, args=(process.stdout, self.logger, label),
                name="LeagueHelper-%s-logs" % label, daemon=True
            )
            thread.start()

    def ensure_server(self, timeout=SERVER_START_TIMEOUT):
        if probe_health(self.port, opener=self.opener):
            self.server_owned = False
            self.logger.info("Reusing an already-running LeagueHelper server at %s",
                             dashboard_url(self.port))
            return
        command = self._server_command()
        self.logger.info("Starting server: %s", command[0])
        self.server_process = self.process_factory(
            command, cwd=str(self.resources), env=self.child_environment(),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
            creationflags=_creation_flags(self.console)
        )
        self.server_owned = True
        self._start_reader(self.server_process, "server")
        if not wait_for_health(self.port, timeout=timeout, process=self.server_process,
                               opener=self.opener):
            code = self.server_process.poll()
            if code is None:
                terminate_process_tree(self.server_process, self.logger)
            self.server_process = None
            self.server_owned = False
            raise RuntimeError(
                "LeagueHelper server did not become ready at %s within %.0f seconds. "
                "Check %s" % (health_url(self.port), timeout, self.data_dir / "logs" / "desktop.log")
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
            self.coach_process = self.process_factory(
                command, cwd=str(self.resources), env=self.child_environment(),
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                creationflags=_creation_flags(self.console)
            )
            self._start_reader(self.coach_process, "autocoach")
            if os.name == "nt":
                try:
                    self.coach_job = WindowsJob()
                    if not self.coach_job.assign(self.coach_process):
                        self.logger.warning("AutoCoach Job Object assignment failed; using taskkill /T fallback")
                        self.coach_job.close()
                        self.coach_job = None
                except Exception:
                    self.logger.exception("Could not assign AutoCoach to a Job Object; using taskkill /T fallback")
                    self.coach_job = None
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
            if self.coach_process is not None:
                stopped = terminate_process_tree(self.coach_process, self.logger)
                self.logger.info("AutoCoach process tree stopped: %s", stopped)
                self.coach_process = None
            if self.coach_job is not None:
                self.coach_job.close()
                self.coach_job = None
            if self.server_owned and self.server_process is not None:
                try:
                    self.server_process.terminate()
                    self.server_process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    self.server_process.kill()
                    self.server_process.wait(timeout=5)
                except OSError as exc:
                    self.logger.warning("Could not stop server process: %s", exc)
                self.logger.info("Owned server stopped")
                self.server_process = None
                self.server_owned = False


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


def overlay_extended_style(current, interactive=False):
    """Return extended window styles for a tray-only, editable/click-through overlay."""
    layered, tool_window, app_window = 0x00080000, 0x00000080, 0x00040000
    transparent, no_activate = 0x00000020, 0x08000000
    current |= layered | tool_window
    current &= ~app_window
    if interactive:
        current &= ~(transparent | no_activate)
    else:
        current |= transparent | no_activate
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
    """pywebview bridge for native whole-window dragging while editing."""
    def __init__(self, application):
        self.application = application

    def end_overlay_edit_mode(self):
        """Exit edit mode from the overlay's own Done control."""
        self.application._set_overlay_edit_mode(False)
        return True

    def begin_overlay_drag(self):
        if not self.application._overlay_edit_mode or os.name != "nt":
            return False
        return self.application._dispatch_ui(self.application._begin_overlay_drag_ui)

    def resize_overlay(self, bounds):
        """Resize the native overlay window while layout edit mode is active."""
        if not self.application._overlay_edit_mode or os.name != "nt":
            return False
        if not isinstance(bounds, dict):
            return False
        try:
            width = max(320, min(1400, int(bounds.get("width", OVERLAY_WIDTH))))
            height = max(180, min(1000, int(bounds.get("height", OVERLAY_HEIGHT))))
        except (TypeError, ValueError):
            return False
        return self.application._dispatch_ui(
            self.application._resize_overlay_ui, width, height
        )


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
        self._quit_event = threading.Event()
        self._tray_thread = None
        self._hotkey_thread = None
        self._hotkey_thread_id = 0
        self._window_lock = threading.RLock()
        self._pending_ui_actions = []
        self._ui_ready_thread = None
        self._overlay_edit_mode = False
        self._geometry_save_timer = None
        self.debug_run = desktop_diagnostics.DebugRun(supervisor.data_dir, logger=supervisor.logger)
        self._update_lock = threading.Lock()
        self._auto_update_thread = None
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
                    self._record_debug_event("overlay_hidden")
                else:
                    self.window.show()
                    self._overlay_visible = True
                    self._record_debug_event("overlay_shown")
                    if not self.disable_clickthrough:
                        timer = threading.Timer(0.8, self._apply_overlay_clickthrough)
                        timer.daemon = True
                        timer.start()
            except Exception:
                self.supervisor.logger.exception("Could not toggle overlay")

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
        # pywebview treats True as "cancel FormClosing". A user close hides
        # the overlay; explicit tray Quit must allow the native form to close.
        if self._quit_event.is_set():
            return False
        try:
            self.window.hide()
            self._overlay_visible = False
            return True
        except Exception:
            self.supervisor.logger.exception("Could not hide overlay during a user close")
            return False

    def _on_quit(self, *_):
        if self._quit_event.is_set():
            return
        self._quit_event.set()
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
            self._save_overlay_geometry()
        except Exception:
            self.supervisor.logger.exception("Could not save overlay geometry during shutdown")
        try:
            self.supervisor.shutdown()
        except Exception:
            self.supervisor.logger.exception("Could not stop the desktop supervisor during shutdown")
        finally:
            self._dispatch_ui(self._destroy_overlay_window)

    def _destroy_overlay_window(self):
        """Close the native form on its owning GUI thread, even if it was never shown."""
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

    def _make_tray(self):
        import pystray
        verification_items = [
            pystray.MenuItem(
                label,
                verification_menu_action(self._record_verification_result, check_id, label)
            )
            for check_id, label in desktop_diagnostics.VERIFICATION_CHECKS
        ]
        menu = pystray.Menu(
            pystray.MenuItem("Open Dashboard", lambda icon, item: self.supervisor.open_dashboard()),
            pystray.MenuItem("Check for Updates", self._check_for_updates),
            pystray.MenuItem("Start Debugging Run", self._start_debug_run),
            pystray.MenuItem("Record Test Result", pystray.Menu(*verification_items)),
            pystray.MenuItem("Export Debug Bundle", self._export_debug_bundle),
            pystray.MenuItem("Toggle Borderless Overlay", self._toggle_overlay),
            pystray.MenuItem("Edit Overlay Layout", self._toggle_overlay_edit_mode),
            pystray.MenuItem("Reset Overlay Layout", self._reset_overlay_layout),
            pystray.MenuItem("Restart AutoCoach", lambda icon, item: self._restart_from_tray()),
            pystray.MenuItem("Open Logs Folder", lambda icon, item: self.supervisor.open_logs()),
            pystray.MenuItem("Quit", self._on_quit)
        )
        return pystray.Icon(APP_NAME, create_tray_image(self.supervisor.resources),
                            "LeagueHelper", menu)

    def _begin_overlay_drag_ui(self):
        if not self._overlay_edit_mode or os.name != "nt":
            return False
        hwnd = find_overlay_hwnd()
        if not hwnd:
            return False
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.ReleaseCapture.restype = ctypes.c_int
        user32.SendMessageW.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t
        ]
        user32.SendMessageW.restype = ctypes.c_ssize_t
        user32.ReleaseCapture()
        user32.SendMessageW(ctypes.c_void_p(hwnd), 0x00A1, 2, 0)
        self._record_debug_event("overlay_native_drag_requested")
        return True

    def _resize_overlay_ui(self, width, height):
        if not self._overlay_edit_mode or os.name != "nt":
            return False
        hwnd = find_overlay_hwnd()
        if not hwnd:
            return False
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.SetWindowPos.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_uint32
        ]
        user32.SetWindowPos.restype = ctypes.c_int
        # SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE
        changed = bool(user32.SetWindowPos(
            ctypes.c_void_p(hwnd), None, 0, 0, width, height, 0x0002 | 0x0004 | 0x0010
        ))
        self._record_debug_event(
            "overlay_resize_requested", width=width, height=height, success=changed
        )
        return changed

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
        if enabled and not self._overlay_visible:
            try:
                self.window.show()
                self._overlay_visible = True
            except Exception:
                self.supervisor.logger.exception("Could not show overlay for layout editing")
                self._overlay_edit_mode = False
                return False
        timer = threading.Timer(0.25, self._apply_overlay_clickthrough)
        timer.daemon = True
        timer.start()
        self.supervisor.logger.info("Overlay layout edit mode %s",
                                    "enabled" if self._overlay_edit_mode else "disabled")
        self._record_debug_event("overlay_edit_mode", enabled=self._overlay_edit_mode)
        return True

    def _schedule_save_overlay_geometry(self, *_):
        if self._geometry_save_timer is not None:
            self._geometry_save_timer.cancel()
        self._geometry_save_timer = threading.Timer(0.35, self._save_overlay_geometry)
        self._geometry_save_timer.daemon = True
        self._geometry_save_timer.start()

    def _reset_overlay_layout(self, *_):
        """Request a layout reset on the WebView2 UI thread."""
        return self._dispatch_ui(self._reset_overlay_layout_ui)

    def _reset_overlay_layout_ui(self):
        if self.window is None:
            return
        try:
            screen_width = ctypes.windll.user32.GetSystemMetrics(0)
            x = max(0, screen_width - OVERLAY_WIDTH - 24)
            self.window.move(x, 32)
            self.window.resize(OVERLAY_WIDTH, OVERLAY_HEIGHT)
            self.window.evaluate_js("window.__leagueHelperResetLayout()")
            self._schedule_save_overlay_geometry()
            self.supervisor.logger.info("Overlay layout reset to defaults")
        except Exception:
            self.supervisor.logger.exception("Could not reset overlay layout")

    def _save_overlay_geometry(self, *_):
        if os.name != "nt":
            return
        hwnd = find_overlay_hwnd()
        if not hwnd:
            return
        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
        rect = RECT()
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(RECT)]
        user32.GetWindowRect.restype = ctypes.c_int
        if not user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect)):
            return
        try:
            save_overlay_geometry(self.supervisor.data_dir, {
                "x": rect.left, "y": rect.top,
                "width": rect.right - rect.left, "height": rect.bottom - rect.top})
        except (OSError, ValueError, TypeError):
            self.supervisor.logger.exception("Could not save overlay window geometry")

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
            self.supervisor.start()
            self._record_debug_event("desktop_supervisor_started", app_version=self._app_version())
            if not self.no_browser:
                self.supervisor.open_dashboard()
            # Do not silently wait forever if the tray backend is unavailable:
            # the dashboard has already been opened as a recovery path.
            self.icon = self._make_tray()
            # Keep the Windows notification-area icon on its own message-loop
            # thread. This is the documented Windows integration pattern and
            # leaves the WebView2 GUI loop on the main thread.
            self._tray_thread = threading.Thread(
                target=self.icon.run, name="LeagueHelperTray", daemon=True
            )
            self._tray_thread.start()
            self._record_debug_event("tray_thread_started")
            self._start_automatic_update_checks()
            self._hotkey_thread = threading.Thread(
                target=self._hotkey_loop, name="LeagueHelperOverlayHotkeys", daemon=True
            )
            self._hotkey_thread.start()

            try:
                if getattr(sys, "frozen", False):
                    clear_bundled_download_marks(
                        self.supervisor.resources, logger=self.supervisor.logger
                    )
                import webview
                screen_width = 1920
                try:
                    screen_width = ctypes.windll.user32.GetSystemMetrics(0)
                except Exception:
                    pass
                bounds = load_overlay_geometry(self.supervisor.data_dir, screen_width)
                overlay_url = dashboard_url(self.supervisor.port) + "/overlay?bg=transparent&preset=corner"
                self.window = webview.create_window(
                    OVERLAY_TITLE, overlay_url, width=bounds["width"], height=bounds["height"],
                    x=bounds["x"], y=bounds["y"], frameless=True, transparent=True, on_top=True,
                    easy_drag=False, hidden=True, resizable=True, confirm_close=False,
                    js_api=OverlayBridge(self)
                )
                try:
                    self.window.events.shown += self._apply_overlay_clickthrough
                    self.window.events.loaded += self._apply_overlay_clickthrough
                    self.window.events.closing += self._on_overlay_closing
                    self.window.events.moved += self._schedule_save_overlay_geometry
                    self.window.events.resized += self._schedule_save_overlay_geometry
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
        app = DesktopApplication(
            supervisor, console=args.console, no_browser=args.no_browser,
            disable_clickthrough=args.disable_clickthrough
        )
        return app.run()
    except Exception as exc:
        logger = configure_logging(resolve_data_dir())
        logger.exception("LeagueHelper desktop startup failed: %s", exc)
        if args.console:
            raise
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
