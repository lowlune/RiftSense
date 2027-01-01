"""One desktop instance per Windows session.

A named mutex decides ownership. A second launch asks the owner to come forward
and waits for an acknowledgement, so a hung owner is detected instead of
silently blocking every later start. Other platforms use a lock file.

Ownership is the existence of the mutex object, not thread ownership: closing
the handle from any thread (or the process dying) releases it.
"""
from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import threading
import time

MUTEX_NAME = "Local\\LeagueHelperDesktop"
ACTIVATE_NAME = "Local\\LeagueHelperDesktopActivate"
ACK_NAME = "Local\\LeagueHelperDesktopAck"
RECORD_NAME = "desktop_instance.json"
ACK_TIMEOUT = 5.0
_ERROR_ALREADY_EXISTS = 183
_WAIT_OBJECT_0 = 0


def _kernel32():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle, text, flag, dword = ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint32
    for name, result, arguments in (
        ("CreateMutexW", handle, [handle, flag, text]),
        ("CreateEventW", handle, [handle, flag, flag, text]),
        ("SetEvent", flag, [handle]),
        ("ResetEvent", flag, [handle]),
        ("WaitForSingleObject", dword, [handle, dword]),
        ("CloseHandle", flag, [handle]),
        ("OpenProcess", handle, [dword, flag, dword]),
        ("QueryFullProcessImageNameW", flag, [handle, dword, text, ctypes.POINTER(dword)]),
        ("GetProcessTimes", flag, [handle] + [ctypes.POINTER(ctypes.c_uint64)] * 4),
        ("CreateToolhelp32Snapshot", handle, [dword, dword]),
        ("Process32FirstW", flag, [handle, handle]),
        ("Process32NextW", flag, [handle, handle]),
    ):
        function = getattr(kernel, name)
        function.restype, function.argtypes = result, arguments
    return kernel


class InstanceGuard:
    def __init__(self, data_dir, names=None, platform=None):
        self.data_dir = Path(data_dir)
        self.names = names or (MUTEX_NAME, ACTIVATE_NAME, ACK_NAME)
        self.platform = os.name if platform is None else platform
        self.owned = False
        self._mutex = self._activate = self._ack = self._file = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

    @property
    def record_path(self):
        return self.data_dir / RECORD_NAME

    def acquire(self):
        """Become the owner. Returns False when another instance holds the lock."""
        if self.owned:
            return True
        if self.platform == "nt":
            kernel = _kernel32()
            ctypes.set_last_error(0)
            mutex = kernel.CreateMutexW(None, 0, self.names[0])
            error = ctypes.get_last_error()
            if not mutex:
                raise ctypes.WinError(error)
            if error == _ERROR_ALREADY_EXISTS:
                kernel.CloseHandle(mutex)
                return False
            self._mutex = mutex
            self._activate = kernel.CreateEventW(None, 0, 0, self.names[1])
            self._ack = kernel.CreateEventW(None, 0, 0, self.names[2])
        else:
            import fcntl
            self.data_dir.mkdir(parents=True, exist_ok=True)
            handle = open(self.data_dir / "desktop_instance.lock", "a+")
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                handle.close()
                return False
            self._file = handle
        self.owned = True
        self._write_record()
        return True

    def _write_record(self):
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self.record_path.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
        except OSError:
            pass

    def owner_pid(self):
        try:
            pid = json.loads(self.record_path.read_text(encoding="utf-8")).get("pid")
            return pid if isinstance(pid, int) and pid > 0 and pid != os.getpid() else None
        except (OSError, ValueError, AttributeError):
            return None

    def listen(self, callback):
        """Owner: acknowledge later launches and run callback for each one."""
        if self.platform != "nt" or not self._activate:
            return None

        def loop():
            kernel = _kernel32()
            while not self._stop.is_set():
                with self._lock:
                    if not self._activate:
                        return
                    signalled = kernel.WaitForSingleObject(self._activate, 0) == _WAIT_OBJECT_0
                    if signalled:
                        kernel.SetEvent(self._ack)
                if signalled:
                    callback()
                self._stop.wait(0.2)

        thread = threading.Thread(target=loop, name="LeagueHelperInstance", daemon=True)
        thread.start()
        return thread

    def activate_existing(self, timeout=ACK_TIMEOUT):
        """Second launch: surface the owner. False means it did not respond."""
        if self.platform != "nt":
            return True
        kernel = _kernel32()
        activate = kernel.CreateEventW(None, 0, 0, self.names[1])
        ack = kernel.CreateEventW(None, 0, 0, self.names[2])
        try:
            kernel.ResetEvent(ack)
            kernel.SetEvent(activate)
            return kernel.WaitForSingleObject(ack, int(timeout * 1000)) == _WAIT_OBJECT_0
        finally:
            kernel.CloseHandle(activate)
            kernel.CloseHandle(ack)

    def acquire_within(self, timeout):
        deadline = time.monotonic() + timeout
        while not self.acquire():
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.2)
        return True

    def close(self):
        self._stop.set()
        with self._lock:
            if self.platform == "nt":
                kernel = _kernel32() if self._mutex else None
                for name in ("_activate", "_ack", "_mutex"):
                    handle = getattr(self, name)
                    setattr(self, name, None)
                    if handle:
                        kernel.CloseHandle(handle)
            elif self._file is not None:
                self._file.close()
                self._file = None
            if self.owned:
                self.owned = False
                try:
                    self.record_path.unlink()
                except OSError:
                    pass


def process_info(pid):
    """Return (image path, creation time) for a process, or None."""
    kernel = _kernel32()
    handle = kernel.OpenProcess(0x1000, 0, int(pid))  # QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        size = ctypes.c_uint32(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        times = [ctypes.c_uint64() for _ in range(4)]
        if not kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return None
        if not kernel.GetProcessTimes(handle, *[ctypes.byref(item) for item in times]):
            return None
        return buffer.value, times[0].value
    finally:
        kernel.CloseHandle(handle)


def older_processes(executable_name):
    """PIDs with this image name that started before the current process.

    Versions up to 1.0.5 have no instance lock, and a failed Quit could leave one
    behind. Newer processes are ignored: they are later launches about to exit.
    """
    if os.name != "nt":
        return []

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", ctypes.c_uint32), ("cntUsage", ctypes.c_uint32),
                    ("pid", ctypes.c_uint32), ("heap", ctypes.c_size_t),
                    ("module", ctypes.c_uint32), ("threads", ctypes.c_uint32),
                    ("parent", ctypes.c_uint32), ("priority", ctypes.c_long),
                    ("flags", ctypes.c_uint32), ("name", ctypes.c_wchar * 260)]

    kernel = _kernel32()
    mine = process_info(os.getpid())
    snapshot = kernel.CreateToolhelp32Snapshot(0x2, 0)
    if not mine or not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return []
    found = []
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.name.casefold() == executable_name.casefold() and entry.pid != os.getpid():
                info = process_info(entry.pid)
                if info and info[1] < mine[1]:
                    found.append(int(entry.pid))
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    return found
