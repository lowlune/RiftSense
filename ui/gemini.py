"""Local Gemini connection, encrypted key storage, and inference for LeagueHelper.

Uses Google's Interactions API over HTTPS. API keys are never returned by
status endpoints or written to application logs. On Windows, DPAPI protects
the key for the current Windows user on this machine.
"""
import ctypes
import json
import os
import time
import urllib.error
import urllib.request

MODEL = "gemini-3.8-flash"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"


def key_path():
    override = os.environ.get("LEAGUEHELPER_DATA_DIR")
    if override:
        folder = os.path.abspath(os.path.expanduser(override))
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "LeagueHelper")
    else:
        folder = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share"), "leaguehelper")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "gemini_api_key.dpapi")


if os.name == "nt":
    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

    def _dpapi(data, protect):
        crypt = ctypes.WinDLL("Crypt32.dll", use_last_error=True)
        kernel = ctypes.WinDLL("Kernel32.dll", use_last_error=True)
        source = ctypes.create_string_buffer(data)
        in_blob = _Blob(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_ubyte)))
        out_blob = _Blob()
        if protect:
            fn = crypt.CryptProtectData
            fn.argtypes = [ctypes.POINTER(_Blob), ctypes.c_wchar_p, ctypes.POINTER(_Blob),
                           ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(_Blob)]
            fn.restype = ctypes.c_int
            ok = fn(ctypes.byref(in_blob), "LeagueHelper Gemini API key", None, None, None, 0, ctypes.byref(out_blob))
        else:
            fn = crypt.CryptUnprotectData
            fn.argtypes = [ctypes.POINTER(_Blob), ctypes.POINTER(ctypes.c_wchar_p), ctypes.POINTER(_Blob),
                           ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(_Blob)]
            fn.restype = ctypes.c_int
            ok = fn(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob))
        if not ok:
            raise OSError(ctypes.get_last_error(), "Windows credential protection failed")
        try:
            return ctypes.string_at(out_blob.pbData, out_blob.cbData)
        finally:
            kernel.LocalFree.argtypes = [ctypes.c_void_p]
            kernel.LocalFree.restype = ctypes.c_void_p
            kernel.LocalFree(ctypes.cast(out_blob.pbData, ctypes.c_void_p))
else:
    def _dpapi(data, protect):
        return data


def save_key(value):
    key = str(value or "").strip()
    if len(key) < 20 or len(key) > 512 or any(ch.isspace() for ch in key):
        raise ValueError("That does not look like a valid Gemini API key.")
    raw = key.encode("utf-8")
    protected = _dpapi(raw, True)
    path = key_path()
    temp = path + ".tmp"
    with open(temp, "wb") as handle:
        handle.write(protected)
    try:
        os.chmod(temp, 0o600)
    except OSError:
        pass
    os.replace(temp, path)


def load_key():
    path = key_path()
    try:
        with open(path, "rb") as handle:
            protected = handle.read()
        if not protected:
            return None
        return _dpapi(protected, False).decode("utf-8")
    except (OSError, ValueError):
        return None


def has_key():
    key = load_key()
    return bool(key)


def delete_key():
    try:
        os.remove(key_path())
    except FileNotFoundError:
        pass


def _request(payload, api_key, timeout=45):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Keep server diagnostics useful without echoing credentials or request data.
        try:
            detail = exc.read(2048).decode("utf-8", "replace")
            parsed = json.loads(detail)
            message = parsed.get("error", {}).get("message") or parsed.get("message") or "Gemini request rejected"
        except Exception:
            message = "Gemini request rejected (HTTP %s)" % exc.code
        message = str(message).replace(api_key, "[redacted]")[:500]
        raise RuntimeError("%s (HTTP %s)" % (message, exc.code))
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError("Could not reach Gemini: %s" % str(exc)[:240])
    return result


def _extract_text(result):
    chunks = []
    output_text = result.get("output_text")
    if isinstance(output_text, str) and output_text.strip():
        chunks.append(output_text.strip())
    for step in result.get("steps", []) if isinstance(result.get("steps"), list) else []:
        if not isinstance(step, dict) or step.get("type") != "model_output":
            continue
        for part in step.get("content", []) if isinstance(step.get("content"), list) else []:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                chunks.append(part["text"])
    if not chunks:
        raise RuntimeError("Gemini returned no text output.")
    return "\n".join(chunks).strip()


def generate(prompt, api_key=None, timeout=120):
    key = api_key or load_key()
    if not key:
        raise RuntimeError("Gemini is not connected. Add an API key in Dashboard → Setup.")
    result = _request({"model": MODEL, "input": str(prompt)}, key, timeout=timeout)
    if result.get("status") not in (None, "completed"):
        raise RuntimeError("Gemini response status: %s" % result.get("status"))
    return _extract_text(result)


def test_connection(api_key=None):
    key = api_key or load_key()
    if not key:
        raise RuntimeError("No Gemini API key is saved.")
    started = time.monotonic()
    result = _request(
        {"model": MODEL, "input": "Reply with exactly this text and nothing else: LEAGUEHELPER_GEMINI_OK"},
        key,
        timeout=45,
    )
    text = _extract_text(result)
    if "LEAGUEHELPER_GEMINI_OK" not in text:
        raise RuntimeError("Gemini responded, but the connection check did not match.")
    return {"ok": True, "model": MODEL, "latencyMs": int((time.monotonic() - started) * 1000)}
