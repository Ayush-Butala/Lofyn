"""Native Windows window for the existing local Lofyn workspace."""

from __future__ import annotations

import html
import importlib.metadata
import os
from pathlib import Path
import queue
import sys
import threading
import time
import traceback

from launcher.windows_branding import set_process_identity, apply_window_icon

WEBVIEW_VERSION = "6.2.1"
WEBVIEW_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def valid_runtime_version(value):
    try:
        parts = tuple(int(part) for part in str(value).split("."))
    except (ValueError, TypeError):
        return False
    return len(parts) == 4 and all(part >= 0 for part in parts) and any(parts)


def webview2_version():
    if os.name != "nt":
        return None
    import winreg
    key_name = r"SOFTWARE\Microsoft\EdgeUpdate\Clients" + "\\" + WEBVIEW_GUID
    locations = (
        (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
        (winreg.HKEY_CURRENT_USER, winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_CURRENT_USER, winreg.KEY_WOW64_32KEY),
    )
    for hive, view in locations:
        try:
            with winreg.OpenKey(hive, key_name, 0, winreg.KEY_READ | view) as key:
                version, _ = winreg.QueryValueEx(key, "pv")
                if valid_runtime_version(version):
                    return version
        except OSError:
            continue
    return None


def check_desktop():
    if os.name != "nt":
        raise RuntimeError("This native desktop launcher currently supports Windows.")
    version = webview2_version()
    if not version:
        raise RuntimeError("Microsoft WebView2 Runtime is missing. Run installer/lofyn_desktop_setup.ps1 -Install.")
    try:
        if importlib.metadata.version("pywebview") != WEBVIEW_VERSION:
            raise RuntimeError(f"Expected pywebview {WEBVIEW_VERSION}. Run desktop setup again.")
        import webview
    except ImportError as exc:
        raise RuntimeError("pywebview is unavailable. Run installer/lofyn_desktop_setup.ps1 -Install.") from exc
    except importlib.metadata.PackageNotFoundError as exc:
        raise RuntimeError("pywebview is not installed. Run desktop setup first.") from exc
    return webview, version


def message_box(message):
    # Only used for startup errors or if another launcher is still starting.
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(message), "Lofyn", 0x30)
    else:
        print(message, file=sys.stderr)


def focus_existing(pid_path):
    """Bring a visible Lofyn window owned by the recorded process forward."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes
    try:
        pid = int(Path(pid_path).read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return False
    user32 = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found = []

    @callback_type
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid or not user32.IsWindowVisible(hwnd):
            return True
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, len(title))
        if title.value == "Lofyn":
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.FlashWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
    user32.EnumWindows(visit, 0)
    if not found:
        return False
    hwnd = found[0]
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    if not user32.SetForegroundWindow(hwnd):
        user32.FlashWindow(hwnd, True)
    return True


def status_html(message, *, error=False, log_path=None):
    heading = "Unable to open Lofyn" if error else "Lofyn"
    details = f'<p class="log">Log: {html.escape(str(log_path))}</p>' if log_path else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Lofyn</title>
<style>
html {{ color-scheme: dark; background:#1e2520; color:#e4eee8; }}
body {{ margin:0; font:16px 'Segoe UI',sans-serif; min-height:100vh;
display:flex; align-items:center; justify-content:center; }}
main {{ max-width:560px; padding:32px; }}
h1 {{ margin:0 0 16px; font-size:30px; font-weight:650; }}
p {{ color:#b8cabf; line-height:1.65; overflow-wrap:anywhere; }}
.log {{ color:#9fb3a6; font-size:13px; }}
</style></head><body><main>
<h1>{heading}</h1><p>{html.escape(message)}</p>{details}
</main></body></html>"""


class DesktopLifecycle:
    """Manage one webview window and the existing Runtime without a controller."""

    def __init__(self, runtime, window, app_url, log_path):
        self.runtime = runtime
        self.window = window
        self.app_url = app_url
        self.log_path = log_path
        self.closing = threading.Event()
        self.ready_to_close = threading.Event()
        self.stop_thread = None
        self.active_state = "starting"
        self.lock = threading.Lock()

    def render(self, message, error=False):
        try:
            self.window.load_html(status_html(
                message, error=error, log_path=self.log_path if error else None
            ))
        except Exception:
            if not self.closing.is_set():
                traceback.print_exc()
                raise

    def handle_event(self, state, message):
        if self.closing.is_set():
            return
        self.active_state = state
        if state in ("owned", "external"):
            # Runtime already verified the installation-specific health response.
            self.window.load_url(self.app_url)
        elif state == "error":
            self.render(message, error=True)
        elif state == "starting":
            self.render(message)

    def monitor(self):
        # Called by pywebview on a background thread after initializing the GUI.
        try:
            while not self.closing.is_set():
                try:
                    state, message = self.runtime.events.get(timeout=0.2)
                except queue.Empty:
                    if self.active_state == "owned" and self.runtime.stopped():
                        self.handle_event("error", "Lofyn stopped unexpectedly. Close and reopen the app.")
                    continue
                self.handle_event(state, message)
        except Exception:
            traceback.print_exc()
            self.runtime.request_stop()
            if not self.closing.is_set():
                try:
                    self.render("Desktop window failed. Close Lofyn and inspect the log.", error=True)
                except Exception:
                    traceback.print_exc()

    def finish_shutdown(self):
        # Wait until the original closing event returns before calling GUI methods.
        time.sleep(0.15)
        if not self.runtime.stopped():
            try:
                self.render("Closing Lofyn. Cancelling active work and saving completed data...")
            except Exception:
                traceback.print_exc()
        while not self.runtime.stopped():
            time.sleep(0.2)
        self.ready_to_close.set()
        try:
            self.window.destroy()
        except Exception:
            traceback.print_exc()

    def on_closing(self):
        # Only the owned Uvicorn server is signalled. The shared Ollama engine stays up.
        with self.lock:
            if self.ready_to_close.is_set():
                return True
            if self.closing.is_set():
                return False
            self.closing.set()
            self.runtime.request_stop()
            if self.runtime.stopped():
                self.ready_to_close.set()
                return True
            self.stop_thread = threading.Thread(target=self.finish_shutdown, daemon=True)
            self.stop_thread.start()
            return False


def run_desktop(Runtime, root, app_url):
    root = Path(root)
    os.chdir(root)
    logs = root / "data" / "launcher_logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_path = logs / f"lofyn-desktop-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.log"
    pid_path = root / "data" / "lofyn_desktop.pid"
    old_stdout, old_stderr = sys.stdout, sys.stderr
    log = log_path.open("a", encoding="utf-8", buffering=1, errors="replace")
    sys.stdout = sys.stderr = log
    runtime = Runtime(log=log)
    owns_lock = False
    lifecycle = None
    try:
        owns_lock = runtime.lock.acquire()
        if not owns_lock:
            # The same installation already owns its workspace (or is shutting down).
            for _ in range(20):
                if focus_existing(pid_path):
                    return 0
                time.sleep(0.25)
            message_box("Lofyn is already running, starting, or stopping. Check the taskbar and try again.")
            return 0

        try:
            set_process_identity()
        except OSError:
            traceback.print_exc()  # Cosmetic failure must not prevent launch.
        webview, version = check_desktop()
        print(f"WebView2 runtime {version}; pywebview {WEBVIEW_VERSION}", flush=True)
        pid_path.write_text(str(os.getpid()), encoding="ascii")
        # A dedicated persistent WebView2 profile preserves desktop theme and model choice.
        profile = root / "data" / "desktop_profile"
        profile.mkdir(parents=True, exist_ok=True)
        webview.settings["ALLOW_FILE_URLS"] = False
        webview.settings["ALLOW_DOWNLOADS"] = False
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        window = webview.create_window(
            "Lofyn", html=status_html("Starting local workspace..."),
            width=1200, height=850, min_size=(800, 550), text_select=True,
            background_color="#1e2520",
        )
        def brand_window():
            try:
                apply_window_icon(window, root / "frontend" / "lofyn.ico")
            except Exception:
                traceback.print_exc()  # Preserve normal startup if the icon cannot be loaded.

        window.events.before_show += brand_window
        lifecycle = DesktopLifecycle(runtime, window, app_url, log_path)
        window.events.closing += lifecycle.on_closing
        runtime.start()
        # Native Chromium WebView; no application-level browser launch or controller.
        webview.start(
            lifecycle.monitor, gui="edgechromium", debug=False,
            private_mode=False, storage_path=str(profile),
            icon=str(root / "frontend" / "lofyn.ico"),
        )
        return 0
    except Exception as exc:
        traceback.print_exc()
        message_box(f"{exc}\n\nLauncher log: {log_path}")
        return 1
    finally:
        if lifecycle is not None:
            lifecycle.closing.set()
        if owns_lock:
            runtime.request_stop()
            if runtime.worker is not None:
                runtime.worker.join()
            if runtime.server_thread is not None:
                runtime.server_thread.join()
            try:
                pid_path.unlink(missing_ok=True)
            finally:
                runtime.close()
        log.flush()
        sys.stdout, sys.stderr = old_stdout, old_stderr
        log.close()
