"""Lofyn desktop controller. Run with the installation's Python/pythonw."""
from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.runtime_identity import installation_id

APP_URL = "http://127.0.0.1:8000"
OLLAMA_URL = "http://127.0.0.1:11434"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(url, timeout=1.5):
    """Read a bounded local response without redirects or proxies."""
    try:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        )
        with opener.open(url, timeout=timeout) as response:
            if response.status != 200:
                return None
            data = json.loads(response.read(1024 * 1024))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def is_our_server(data, expected_id):
    return bool(
        isinstance(data, dict)
        and data.get("status") == "ok"
        and data.get("application") == "Lofyn"
        and data.get("installation_id") == expected_id
    )


def port_in_use(port):
    # Check bind availability, not just whether an HTTP service responds.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if os.name == "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return True
    return False


class InstanceLock:
    """OS-held lock: crash/exit releases it, even if the file remains."""
    def __init__(self, path):
        self.path = Path(path)
        self.file = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = self.path.open("a+b")
        try:
            if handle.seek(0, os.SEEK_END) == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return False
        self.file = handle
        return True

    def close(self):
        if self.file is not None:
            self.file.close()
            self.file = None


def find_ollama():
    paths = []
    from_path = shutil.which("ollama.exe" if os.name == "nt" else "ollama")
    if from_path:
        paths.append(Path(from_path))
    for variable, suffix in (
        ("LOCALAPPDATA", "Programs/Ollama/ollama.exe"),
        ("ProgramFiles", "Ollama/ollama.exe"),
    ):
        value = os.environ.get(variable)
        if value:
            paths.append(Path(value) / suffix)
    return next((str(path) for path in paths if path.is_file()), None)


def ollama_ready():
    version = get_json(OLLAMA_URL + "/api/version")
    return bool(version and isinstance(version.get("version"), str))


class LaunchCancelled(Exception):
    pass


class Runtime:
    def __init__(self, root=ROOT, log=None):
        self.root = Path(root)
        self.identity = installation_id(self.root)
        self.log = log
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.lock = InstanceLock(self.root / "data" / "lofyn_launcher.lock")
        self.worker = None
        self.server_thread = None
        self.server = None

    def emit(self, state, message):
        print(f"{state}: {message}", flush=True)
        self.events.put((state, message))

    def healthy(self):
        return is_our_server(get_json(APP_URL + "/api/health"), self.identity)

    def check_cancelled(self):
        if self.cancel.is_set():
            raise LaunchCancelled()

    def ensure_ollama(self):
        if ollama_ready():
            self.emit("starting", "Local AI engine is ready.")
            return
        self.check_cancelled()
        if port_in_use(11434):
            # Ollama's own app may still be coming online.
            process = None
        else:
            executable = find_ollama()
            if not executable:
                raise RuntimeError("Ollama is not installed. Run Lofyn setup first.")
            self.emit("starting", "Starting the local AI engine...")
            env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11434")
            process = subprocess.Popen(
                [executable, "serve"], cwd=str(self.root), env=env,
                stdin=subprocess.DEVNULL,
                stdout=self.log if self.log is not None else subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        # Ollama is a shared engine. Once ready, leave it running for other apps.
        deadline = time.monotonic() + 60
        try:
            while time.monotonic() < deadline:
                self.check_cancelled()
                if ollama_ready():
                    return
                if process is not None and process.poll() is not None:
                    break
                self.cancel.wait(0.5)
            # Allow a separately started Ollama server to win the bind race.
            if ollama_ready():
                return
            raise RuntimeError(
                "Ollama did not become ready. Check Ollama and port 11434."
            )
        except BaseException:
            if process is not None and process.poll() is None:
                # Only terminate an unsuccessful process started by us.
                process.terminate()
            raise

    def serve(self):
        try:
            self.server.run()
        except BaseException:
            traceback.print_exc()

    def startup(self):
        try:
            if self.lock.file is None and not self.lock.acquire():
                self.emit("starting", "Another Lofyn launcher is already running...")
                deadline = time.monotonic() + 25
                while time.monotonic() < deadline:
                    self.check_cancelled()
                    if self.healthy():
                        self.emit("duplicate", "Opening the existing Lofyn workspace.")
                        return
                    self.cancel.wait(0.5)
                raise RuntimeError("Lofyn is already starting or stopping. Please try again.")
            self.check_cancelled()
            if self.healthy():
                self.emit("external", "Lofyn is already running outside this launcher.")
                return
            if port_in_use(8000):
                raise RuntimeError(
                    "Port 8000 is in use. Stop the other server before opening Lofyn. "
                    "No existing program was stopped."
                )
            self.emit("starting", "Checking the local AI engine...")
            self.ensure_ollama()
            self.check_cancelled()
            self.emit("starting", "Starting Lofyn backend...")
            import uvicorn
            from backend.operations import registry
            registry.reopen()
            # Disable reload/workers: our single local server is owned by this window.
            self.server = uvicorn.Server(uvicorn.Config(
                "backend.api:app", host="127.0.0.1", port=8000,
                reload=False, workers=1, loop="asyncio", access_log=False,
                timeout_graceful_shutdown=None,
            ))
            self.check_cancelled()
            self.server_thread = threading.Thread(target=self.serve, name="lofyn-api")
            self.server_thread.start()
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                self.check_cancelled()
                if not self.server_thread.is_alive():
                    raise RuntimeError("The backend exited during startup. Check the launcher log.")
                if self.server.started and self.healthy():
                    self.emit("owned", "Lofyn is ready.")
                    return
                self.cancel.wait(0.4)
            raise RuntimeError("Lofyn backend startup timed out. Check the launcher log.")
        except LaunchCancelled:
            self.request_stop()
        except Exception as exc:
            traceback.print_exc()
            # If startup failed, shut down only the server assigned to this runtime.
            if self.server is not None:
                self.server.should_exit = True
            self.emit("error", str(exc))

    def start(self):
        self.worker = threading.Thread(target=self.startup, name="lofyn-startup")
        self.worker.start()

    def request_stop(self):
        self.cancel.set()
        if self.server is not None:
            from backend.operations import registry
            registry.shutdown()
            self.server.should_exit = True

    def stopped(self):
        return not (
            (self.worker is not None and self.worker.is_alive())
            or (self.server_thread is not None and self.server_thread.is_alive())
        )

    def close(self):
        if not self.stopped():
            raise RuntimeError("Lofyn is still shutting down.")
        self.lock.close()


def browser_main():
    import tkinter as tk
    from tkinter import messagebox, ttk

    os.chdir(ROOT)
    logs = ROOT / "data" / "launcher_logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_path = logs / f"lofyn-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.log"
    # pythonw has no console; retain local diagnostics for startup failures.
    log = log_path.open("a", encoding="utf-8", buffering=1, errors="replace")
    sys.stdout = sys.stderr = log
    window = tk.Tk()
    window.title("Lofyn")
    window.minsize(440, 225)
    window.resizable(False, False)
    try:
        window.iconbitmap(str(ROOT / "frontend" / "lofyn.ico"))
    except tk.TclError:
        pass

    runtime = Runtime(log=log)
    state = "starting"
    closing = False
    opened = False

    panel = ttk.Frame(window, padding=22)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Lofyn", font=("Segoe UI", 19, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Local AI workspace").pack(anchor="w", pady=(0, 15))
    status = tk.StringVar(value="Preparing Lofyn...")
    ttk.Label(panel, textvariable=status, wraplength=395).pack(anchor="w", fill="x")
    bar = ttk.Frame(panel)
    bar.pack(fill="x", pady=(18, 12))

    def open_workspace():
        try:
            if not webbrowser.open(APP_URL):
                status.set("Open " + APP_URL + " in your browser.")
        except Exception:
            status.set("Open " + APP_URL + " in your browser.")

    def open_logs():
        try:
            if os.name == "nt":
                os.startfile(str(log_path))
            else:
                webbrowser.open(log_path.as_uri())
        except Exception as exc:
            messagebox.showerror("Lofyn", str(exc))

    def shutdown():
        nonlocal closing
        if closing:
            return
        closing = True
        runtime.request_stop()
        status.set("Stopping Lofyn. Waiting for any active requests to finish...")
        open_button.configure(state="disabled")
        stop_button.configure(state="disabled")

    def on_close():
        if state in ("owned", "starting") and not closing:
            if not messagebox.askyesno("Lofyn", "Stop Lofyn and close the launcher?"):
                return
        shutdown()

    open_button = ttk.Button(bar, text="Open workspace", command=open_workspace, state="disabled")
    open_button.pack(side="left")
    ttk.Button(bar, text="Open log", command=open_logs).pack(side="left", padx=8)
    stop_button = ttk.Button(bar, text="Stop & exit", command=shutdown)
    stop_button.pack(side="right")
    ttk.Label(panel, text="Ollama stays available as a shared local engine.",
              wraplength=395).pack(anchor="w")
    window.protocol("WM_DELETE_WINDOW", on_close)

    def tick():
        nonlocal state, opened
        while True:
            try:
                new_state, message = runtime.events.get_nowait()
            except queue.Empty:
                break
            if closing:
                continue
            state = new_state
            status.set(message)
            if state in ("owned", "external", "duplicate"):
                open_button.configure(state="normal")
                if state != "owned":
                    stop_button.configure(text="Close")
                if not opened:
                    opened = True
                    open_workspace()
                if state == "duplicate":
                    shutdown()
                elif state == "owned":
                    window.iconify()
            elif state == "error":
                stop_button.configure(text="Close")
        if not closing and state == "owned" and runtime.stopped():
            state = "error"
            status.set("The Lofyn server stopped. Check the log and reopen Lofyn.")
            open_button.configure(state="disabled")
            stop_button.configure(text="Close")
        if closing and runtime.stopped():
            runtime.close()
            window.destroy()
            return
        window.after(150, tick)

    runtime.start()
    window.after(150, tick)
    try:
        window.mainloop()
    finally:
        runtime.request_stop()
        if runtime.worker is not None:
            runtime.worker.join()
        if runtime.server_thread is not None:
            runtime.server_thread.join()
        runtime.close()
        log.flush()


def main():
    # Preserve the previous controller as an explicitly requested diagnostic fallback.
    if sys.argv[1:] == ["--browser"]:
        browser_main()
        return 0
    from launcher.desktop_window import check_desktop, run_desktop, WEBVIEW_VERSION
    if sys.argv[1:] == ["--check-desktop"]:
        try:
            _, version = check_desktop()
            import clr
            print(f"PASS: pywebview {WEBVIEW_VERSION}, WebView2 {version}, .NET bridge ready.")
            return 0
        except Exception as exc:
            print(f"DESKTOP CHECK FAILED: {exc}", file=sys.stderr)
            return 1
    if sys.argv[1:]:
        print("Usage: lofyn_launcher.py [--browser | --check-desktop]", file=sys.stderr)
        return 2
    return run_desktop(Runtime, ROOT, APP_URL)


if __name__ == "__main__":
    raise SystemExit(main())
