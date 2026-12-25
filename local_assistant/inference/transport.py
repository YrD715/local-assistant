"""Bounded local HTTP transport. No proxy, redirects, or externally supplied URLs."""

import http.client
import json
import socket
import threading
import time
from dataclasses import dataclass
from typing import Callable

from local_assistant.inference.protocol import MAX_LINE, StreamParser


class ServerHTTPError(ValueError):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f"Local server returned HTTP {status}.")


@dataclass(frozen=True)
class Completion:
    text: str
    elapsed: float
    first_text: float | None
    completion_tokens: int | None
    tokens_per_second: float | None


class StreamInterrupt:
    """Own the active transport socket, not the server. Shutdown wakes blocked reads."""
    def __init__(self):
        self.lock = threading.Lock()
        self.socket = None
        self.interrupted = False

    def attach(self, sock):
        with self.lock:
            self.socket = sock
            if self.interrupted:
                self._shutdown()

    def _shutdown(self):
        if self.socket is not None:
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def interrupt(self):
        with self.lock:
            self.interrupted = True
            self._shutdown()

    def detach(self):
        with self.lock:
            self.socket = None


class InterruptibleConnection(http.client.HTTPConnection):
    def __init__(self, port, timeout, interrupt):
        super().__init__("127.0.0.1", port, timeout=timeout)
        self.interrupt = interrupt

    def connect(self):
        super().connect()
        if self.interrupt is not None:
            self.interrupt.attach(self.sock)


def stream_completion(port: int, key: str, payload: dict,
                      cancelled: Callable[[], bool], on_text: Callable[[str], None],
                      timeout: float = 180,
                      interrupt: StreamInterrupt | None = None) -> Completion | None:
    conn = InterruptibleConnection(port, timeout, interrupt)
    start = time.monotonic()
    first = None
    try:
        if cancelled():
            return None
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        conn.request(
            "POST", "/v1/chat/completions", body=json.dumps(payload).encode("utf-8"),
            headers=headers
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ServerHTTPError(response.status)
        parser = StreamParser()
        parts = []
        count = 0
        while not cancelled() and not parser.done:
            data = response.readline(MAX_LINE + 1)
            if not data:
                break
            for text in parser.feed(data):
                if not text:
                    continue
                if first is None:
                    first = time.monotonic() - start
                count += len(text)
                if count > 100000:
                    raise ValueError("Response exceeded safety limit.")
                parts.append(text)
                on_text(text)
            if time.monotonic() - start > 600:
                raise ValueError("Generation exceeded its time limit.")
        if cancelled():
            return None
        if not parser.done or not parts:
            raise ValueError("Server returned an incomplete or empty answer.")
        return Completion("".join(parts), time.monotonic() - start, first,
                          parser.completion_tokens, parser.tokens_per_second)
    except (OSError, http.client.HTTPException):
        if cancelled():
            return None
        raise
    finally:
        if interrupt is not None:
            interrupt.detach()
        conn.close()
