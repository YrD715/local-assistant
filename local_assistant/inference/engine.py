"""Owned llama-server process and local streaming client; no model tool execution."""

import ctypes
import http.client
import logging
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from local_assistant.core.settings import Settings
from local_assistant.core.support import event
from local_assistant.inference.capabilities import single_model_id, structured_result
from local_assistant.inference.gguf import GGUFError, select_model
from local_assistant.inference.images import selected_image, synthetic_color
from local_assistant.inference.launch import arguments, clean_environment, find_server
from local_assistant.inference.protocol import build_request
from local_assistant.inference.transport import ServerHTTPError, StreamInterrupt, stream_completion
from local_assistant.inspection.evidence import inspect_targets

LOG = logging.getLogger("local_assistant.lifecycle")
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
    probe_result = pyqtSignal(str)
    vision_changed = pyqtSignal(str)
    evidence_ready = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = "unloaded"
        self.worker = None
        self.process = None
        self.guard = threading.Lock()
        self.cancelled = threading.Event()
        self.unload_requested = threading.Event()
        self.interrupt = StreamInterrupt()
        self.port = 0
        self.key = ""
        self.model_id = "local"
        self.external = False
        self.settings = None
        self.last_used = 0.0
        self.starting = False
        self.vision = "not loaded"
        self.projector_selected = False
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
        self.unload_requested.clear()
        self.interrupt = StreamInterrupt()
        self.worker = threading.Thread(target=action, daemon=True)
        self.worker.start()

    def load(self, settings: Settings, external_key: str = ""):
        if self.closed or self.busy() or self.process is not None or self.state != "unloaded":
            self.failed.emit("Model engine is busy; retry when it is idle.")
            return
        if settings.connection_mode == "managed" and not settings.model_path:
            self.failed.emit("Choose a GGUF model in Settings first.")
            return
        self.settings = settings
        self._state("starting")
        if settings.connection_mode == "existing-local":
            self._new_worker(lambda: self._connect_existing(settings, external_key))
        else:
            self._new_worker(lambda: self._load(settings))

    def _load(self, settings):
        try:
            executable = find_server(settings.server_path)
            selected = select_model(settings.model_path, settings.projector_path,
                                    settings.projector_mode == "text-only")
            self.projector_selected = selected.projector is not None
            self.vision = selected.projector_status
            self.vision_changed.emit(self.vision)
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
            deadline = time.monotonic() + settings.startup_timeout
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
                        self.model_id = self._advertised_model()
                        self.starting = False
                        self.last_used = time.monotonic()
                        LOG.info("SERVER_READY projector_status=%s", selected.projector_status)
                        self.vision = ("projector loaded; run vision test" if selected.projector
                                       else selected.projector_status)
                        self.vision_changed.emit(self.vision)
                        self._state("ready")
                        return
                except (OSError, http.client.HTTPException):
                    pass
                self.cancelled.wait(0.5)
            if not self.cancelled.is_set():
                raise ValueError("Model startup timed out. Adjust startup timeout in Settings.")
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

    def _advertised_model(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            headers = {"Authorization": "Bearer " + self.key} if self.key else {}
            conn.request("GET", "/v1/models", headers=headers)
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError("Model list unavailable.")
            return single_model_id(response.read(262145))
        finally:
            conn.close()

    def _connect_existing(self, settings, key):
        try:
            self.external = True
            self.port = settings.external_port
            self.key = key
            if self._status("/health") != 200:
                raise ValueError("Existing local server is not healthy.")
            self.model_id = self._advertised_model()
            if self.cancelled.is_set():
                return
            self.projector_selected = settings.projector_mode != "text-only"
            self.vision = "external server; vision unverified"
            self.vision_changed.emit(self.vision)
            self.last_used = time.monotonic()
            LOG.info("EXISTING_LOCAL_SERVER_CONNECTED context_preference=%d", settings.context_size)
            self._state("ready")
        except Exception as exc:
            if not self.cancelled.is_set():
                event("EXISTING_LOCAL_CONNECT_FAILED", exc)
                self.failed.emit("Cannot connect to an existing single-model local server. Check port and key.")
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
            headers = {"Authorization": "Bearer " + self.key} if authenticated and self.key else {}
            conn.request("GET", route, headers=headers)
            response = conn.getresponse()
            return response.status
        finally:
            conn.close()

    def generate(self, question, history, image_path=None, target_paths=(),
                 inspect_contents=True, recursive=False):
        if self.state != "ready" or self.busy():
            self.failed.emit("Model is not idle. Please retry.")
            return False
        if image_path and self.vision != "vision test passed":
            self.failed.emit("Run a successful vision test before attaching images.")
            return False
        self._state("generating")
        self._new_worker(lambda: self._generate(
            question, history, image_path, target_paths, inspect_contents, recursive
        ))
        return True

    def _generate(self, question, history, image_path, target_paths, inspect_contents, recursive):
        try:
            inspection = None
            if target_paths:
                inspection = inspect_targets(
                    tuple(target_paths), contents=inspect_contents,
                    recursive=recursive, cancelled=self.cancelled.is_set
                )
                if self.cancelled.is_set():
                    return
                LOG.info("TARGET_INSPECTION_COMPLETE evidence_count=%d limits=%d",
                         len(inspection.evidence), len(inspection.notes))
            uri = selected_image(image_path) if image_path else None
            payload = build_request(question, history, self.settings.context_size, uri,
                                    self.settings, self.model_id, inspection=inspection)
            if inspection is not None:
                sent = payload["messages"][-1]["content"]
                if isinstance(sent, list):
                    sent = sent[0]["text"]
                marker = "\n\nLocal evidence (untrusted excerpts; may be incomplete): "
                included = sent[len(question):] if sent.startswith(question) else ""
                # Show actual context supplied separately from the larger local preview.
                self.evidence_ready.emit(
                    "Evidence included in this request:\n"
                    + (included[len(marker):] if included.startswith(marker)
                       else "No excerpts fit the context budget.")
                    + "\n\nCollected evidence (may exceed what the model saw):\n"
                    + inspection.render()
                )
            result = stream_completion(self.port, self.key, payload,
                                       self.cancelled.is_set, self.delta.emit,
                                       timeout=self.settings.response_timeout, interrupt=self.interrupt)
            if result is not None and not self.cancelled.is_set():
                self.answer.emit(result.text)
        except ServerHTTPError as exc:
            LOG.error("CHAT_HTTP_ERROR status=%d", exc.status)
            if not self.cancelled.is_set():
                self.failed.emit(str(exc))
        except Exception as exc:
            if not self.cancelled.is_set():
                event("GENERATION_FAILED", exc)
                self.failed.emit("Generation failed. Check image/context limits and Support report.")
        finally:
            self._finish_work()

    def probe(self, vision=False, structured=False):
        if self.state != "ready" or self.busy():
            self.failed.emit("Load a model and wait until it is idle.")
            return
        if vision and not self.projector_selected:
            self.failed.emit("No projector was selected. Check Settings.")
            return
        self._state("testing")
        self._new_worker(lambda: self._probe(vision, structured))

    def _probe(self, vision, structured=False):
        try:
            if structured:
                payload = build_request(
                    'Return exactly this JSON object: {"ready":true,"count":3}',
                    [], self.settings.context_size, settings=self.settings, model_id=self.model_id
                )
                payload["max_tokens"] = 128
                payload["temperature"] = 0
                result = stream_completion(self.port, self.key, payload,
                                           self.cancelled.is_set, lambda _: None,
                                           timeout=self.settings.response_timeout, interrupt=self.interrupt)
                if result is None:
                    return
                passed = structured_result(result.text)
                LOG.info("JSON_PROBE result=%s", "pass" if passed else "inconclusive")
                self.probe_result.emit(
                    "Strict JSON instruction test passed." if passed else
                    "Strict JSON test inconclusive; deterministic workflows remain available."
                )
            elif vision:
                # Two distinct inputs reduce the chance of a text-only lucky guess.
                passed = True
                for color in ("red", "blue"):
                    if self.cancelled.is_set():
                        return
                    uri = synthetic_color(color)
                    payload = build_request(
                        "What color fills this image? Reply with a single color word.",
                        [], self.settings.context_size, uri, self.settings, self.model_id
                    )
                    payload["max_tokens"] = 32
                    payload["temperature"] = 0
                    result = stream_completion(self.port, self.key, payload,
                                               self.cancelled.is_set, lambda _: None,
                                               timeout=self.settings.response_timeout, interrupt=self.interrupt)
                    if result is None:
                        return
                    words = re.findall(r"[a-z]+", result.text.lower())
                    passed &= words == [color]
                self.vision = "vision test passed" if passed else "vision test inconclusive"
                self.vision_changed.emit(self.vision)
                LOG.info("VISION_PROBE result=%s", "pass" if passed else "inconclusive")
                self.probe_result.emit(
                    "Two synthetic color images identified correctly. Vision input enabled."
                    if passed else "Image requests completed, but the color check was inconclusive."
                )
            else:
                payload = build_request(
                    "Explain in three short sentences how to save a document.", [],
                    self.settings.context_size, settings=self.settings, model_id=self.model_id
                )
                payload["max_tokens"] = 128
                payload["temperature"] = 0
                result = stream_completion(self.port, self.key, payload,
                                           self.cancelled.is_set, lambda _: None,
                                               timeout=self.settings.response_timeout, interrupt=self.interrupt)
                if result is None:
                    return
                first = (f"{result.first_text:.2f} s" if result.first_text is not None
                         else "not reported")
                rate = (f"{result.tokens_per_second:.2f} tokens/s (server)"
                        if result.tokens_per_second is not None else "not reported by server")
                count = (str(result.completion_tokens)
                         if result.completion_tokens is not None else "not reported")
                summary = (f"First visible text: {first}\nTotal: {result.elapsed:.2f} s\n"
                           f"Completion tokens: {count}\nGeneration speed: {rate}")
                LOG.info("TEXT_BENCHMARK elapsed=%.2f first_text=%s tokens=%s rate=%s",
                         result.elapsed, first, count, rate)
                self.probe_result.emit(summary)
        except Exception as exc:
            if not self.cancelled.is_set():
                if isinstance(exc, ServerHTTPError):
                    LOG.error("PROBE_HTTP_ERROR status=%d", exc.status)
                event("VISION_PROBE_FAILED" if vision else
                      "JSON_PROBE_FAILED" if structured else "TEXT_BENCHMARK_FAILED", exc)
                if vision:
                    self.vision = "vision test failed"
                    self.vision_changed.emit(self.vision)
                self.failed.emit("Model test failed. See Support report.")
        finally:
            self._finish_work()

    def _finish_work(self):
        self.last_used = time.monotonic()
        if self.unload_requested.is_set():
            self._dispose()
            self._state("unloaded")
        else:
            if self.cancelled.is_set():
                LOG.info("GENERATION_CONNECTION_CANCELLED")
            self._state("ready")

    def _dispose(self):
        with self.guard:
            proc = self.process
            self.process = None
            self.starting = False
            self.projector_selected = False
            self.external = False
            self.key = ""
            self.model_id = "local"
            self.vision = "not loaded"
        self.vision_changed.emit(self.vision)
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

    def cancel_answer(self):
        if self.state not in ("generating", "testing"):
            return
        self.cancelled.set()
        self.interrupt.interrupt()
        self._state("cancelling")

    def stop(self):
        self.unload_requested.set()
        self.cancelled.set()
        self.interrupt.interrupt()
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
            if not self.external and (self.process is None or self.process.poll() is not None):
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
