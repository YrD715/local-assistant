"""Owned llama-server process and local streaming client; no model tool execution."""

import ctypes
import http.client
import json
import logging
import os
import secrets
import socket
import subprocess
import sys
import threading
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from local_assistant.core.settings import Settings
from local_assistant.core.support import event
from local_assistant.inference.gguf import GGUFError, select_model
from local_assistant.inference.launch import arguments, clean_environment, find_server
from local_assistant.inference.protocol import MAX_LINE, StreamParser, build_request

LOG = logging.getLogger("local_assistant.lifecycle")
STARTUP_TIMEOUT = 300
STARTUP_HINTS = {
    "out of memory": "SERVER_OUT_OF_MEMORY",
    "failed to allocate": "SERVER_ALLOCATION_FAILED",
    "cuda error": "SERVER_CUDA_ERROR",
    "vulkan error": "SERVER_VULKAN_ERROR",
    "failed to load model": "SERVER_MODEL_LOAD_FAILED",
    "failed to load mmproj": "SERVER_PROJECTOR_LOAD_FAILED",
    "unknown argument": "SERVER_UNSUPPORTED_ARGUMENT",
    "address already in use": "SERVER_PORT_IN_USE",
    "unsupported model architecture": "SERVER_UNSUPPORTED_ARCHITECTURE",
}


def spawn(executable, args, **kwargs):
    env = clean_environment()
    frozen = os.name == "nt" and getattr(sys, "frozen", False)
    if frozen:
        # Restore external DLL lookup for the child; the process remains owned by us.
        bundled = str(getattr(sys, "_MEIPASS", ""))
        env["PATH"] = os.pathsep.join(
            part for part in env.get("PATH", "").split(os.pathsep)
            if bundled and os.path.normcase(part) != os.path.normcase(bundled)
        )
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        return subprocess.Popen(
            [str(executable), *args], cwd=str(executable.parent), env=env,
            shell=False, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **kwargs
        )
    finally:
        if frozen:
            ctypes.windll.kernel32.SetDllDirectoryW(bundled)


class LocalEngine(QObject):
    state_changed = pyqtSignal(str)
    delta = pyqtSignal(str)
    answer = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = "unloaded"
        self.worker = None
        self.process = None
        self.guard = threading.Lock()
        self.cancelled = threading.Event()
        self.port = 0
        self.key = ""
        self.settings = None
        self.last_used = 0.0
        self.starting = False
        self.closed = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(1000)

    def _state(self, value):
        self.state = value
        self.state_changed.emit(value)

    def busy(self):
        return self.worker is not None and self.worker.is_alive()

    def _new_worker(self, action):
        self.cancelled.clear()
        self.worker = threading.Thread(target=action, daemon=True)
        self.worker.start()

    def load(self, settings: Settings):
        if self.closed or self.busy() or self.process is not None:
            return
        if not settings.model_path:
            self.failed.emit("Choose a GGUF model in Settings first.")
            return
        self.settings = settings
        self._state("starting")
        self._new_worker(lambda: self._load(settings))

    def _load(self, settings):
        try:
            executable = find_server(settings.server_path)
            selected = select_model(settings.model_path, settings.projector_path)
            if self.cancelled.is_set():
                return
            LOG.info("MODEL_SELECTION profile=%s context=%d threads=%d projector=%s",
                     settings.hardware, settings.context_size, settings.threads,
                     "selected" if selected.projector else "not selected")
            # Help is collected from the user's explicitly selected executable.
            with self.guard:
                if self.cancelled.is_set():
                    return
                probe = spawn(executable, ["--help"], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT)
                self.process = probe
            try:
                raw, _ = probe.communicate(timeout=25)
            except subprocess.TimeoutExpired:
                probe.kill()
                probe.communicate()
                raise ValueError("llama-server help probe timed out.") from None
            finally:
                with self.guard:
                    if self.process is probe:
                        self.process = None
            if self.cancelled.is_set():
                return
            if probe.returncode != 0:
                raise ValueError("llama-server help probe failed. Check the server build.")
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                self.port = listener.getsockname()[1]
            self.key = secrets.token_urlsafe(32)
            args = arguments(settings, selected, raw.decode("utf-8", errors="replace"),
                             self.port, self.key)
            with self.guard:
                if self.cancelled.is_set():
                    return
                self.starting = True
                proc = spawn(executable, args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                self.process = proc
            threading.Thread(target=self._drain, args=(proc,), daemon=True).start()
            deadline = time.monotonic() + STARTUP_TIMEOUT
            while time.monotonic() < deadline and not self.cancelled.is_set():
                if proc.poll() is not None:
                    LOG.error("SERVER_EXIT_STARTUP exit_code=%s", proc.returncode)
                    raise ValueError("llama-server exited while loading. See Support report.")
                try:
                    # Require authenticated endpoint, not merely a public health response.
                    if self._status("/health") == 200 and self._status("/v1/models") == 200:
                        if self._status("/v1/models", authenticated=False) not in (401, 403):
                            raise ValueError("Server did not enforce local API authentication.")
                        if proc.poll() is not None:
                            raise ValueError("Owned server exited before readiness.")
                        if self.cancelled.is_set():
                            break
                        self.starting = False
                        self.last_used = time.monotonic()
                        LOG.info("SERVER_READY projector_status=%s", selected.projector_status)
                        self._state("ready")
                        return
                except (OSError, http.client.HTTPException):
                    pass
                self.cancelled.wait(0.5)
            if not self.cancelled.is_set():
                raise ValueError("Model startup timed out after five minutes.")
        except (GGUFError, ValueError) as exc:
            if not self.cancelled.is_set():
                event("MODEL_START_FAILED", exc)
                self.failed.emit(str(exc))
        except Exception as exc:
            if not self.cancelled.is_set():
                event("MODEL_START_EXCEPTION", exc)
                self.failed.emit("Unable to start the model. See Support report.")
        finally:
            if self.state != "ready" or self.cancelled.is_set():
                self._dispose()
                self._state("unloaded")

    def _drain(self, proc):
        # Only classify fixed startup patterns. Never store raw server output, which may
        # contain personal paths, credentials or (after startup) conversation content.
        seen = set()
        try:
            while True:
                data = proc.stdout.readline(16384)
                if not data:
                    break
                if self.starting and self.process is proc:
                    text = data.decode("utf-8", errors="replace").lower()
                    for pattern, code in STARTUP_HINTS.items():
                        if pattern in text and code not in seen:
                            seen.add(code)
                            LOG.error(code)
        except (OSError, ValueError):
            pass
        finally:
            proc.stdout.close()

    def _status(self, route, authenticated=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            headers = {"Authorization": "Bearer " + self.key} if authenticated else {}
            conn.request("GET", route, headers=headers)
            response = conn.getresponse()
            return response.status
        finally:
            conn.close()

    def generate(self, question, history):
        if self.state != "ready" or self.busy():
            return False
        try:
            payload = build_request(question, history, self.settings.context_size)
        except ValueError as exc:
            self.failed.emit(str(exc))
            return False
        self._state("generating")
        self._new_worker(lambda: self._generate(payload))
        return True

    def _generate(self, payload):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=180)
        try:
            conn.request(
                "POST", "/v1/chat/completions", body=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": "Bearer " + self.key, "Content-Type": "application/json"}
            )
            response = conn.getresponse()
            if response.status != 200:
                LOG.error("CHAT_HTTP_ERROR status=%d", response.status)
                raise ValueError("Server rejected the request. See Support report.")
            parser = StreamParser()
            parts = []
            count = 0
            start = time.monotonic()
            while not self.cancelled.is_set() and not parser.done:
                data = response.readline(MAX_LINE + 1)
                if not data:
                    break
                for text in parser.feed(data):
                    count += len(text)
                    if count > 100000:
                        raise ValueError("Response exceeded safety limit.")
                    parts.append(text)
                    self.delta.emit(text)
                if time.monotonic() - start > 600:
                    raise ValueError("Generation exceeded its time limit.")
            if not self.cancelled.is_set():
                if not parser.done or not parts:
                    raise ValueError("Server returned an incomplete or empty answer.")
                self.answer.emit("".join(parts))
        except Exception as exc:
            if not self.cancelled.is_set():
                event("GENERATION_FAILED", exc)
                self.failed.emit("Generation failed. See Support report.")
        finally:
            conn.close()
            self.last_used = time.monotonic()
            if self.cancelled.is_set():
                self._dispose()
                self._state("unloaded")
            else:
                self._state("ready")

    def _dispose(self):
        with self.guard:
            proc = self.process
            self.process = None
            self.starting = False
        if proc is not None:
            try:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=3)
            except OSError as exc:
                event("SERVER_STOP_FAILED", exc)

    def stop(self):
        self.cancelled.set()
        self._state("stopping")
        with self.guard:
            proc = self.process
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                except OSError as exc:
                    event("SERVER_STOP_FAILED", exc)
        if not self.busy():
            self._dispose()
            self._state("unloaded")

    def poll(self):
        if self.busy():
            return
        if self.state == "ready":
            if self.process is None or self.process.poll() is not None:
                LOG.error("SERVER_EXIT_UNEXPECTED")
                self._dispose()
                self._state("unloaded")
                self.failed.emit("The server stopped. Reload the model to retry.")
            elif self.settings.idle_minutes and (
                time.monotonic() - self.last_used > self.settings.idle_minutes * 60
            ):
                self.stop()
        elif self.state == "stopping":
            self._dispose()
            self._state("unloaded")

    def close(self):
        self.closed = True
        self.timer.stop()
        self.stop()
        # The cancellation flag and guard prevent a later process spawn.
        if self.worker and self.worker.is_alive():
            self.worker.join(timeout=4)
        self._dispose()
