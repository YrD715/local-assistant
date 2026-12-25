"""Bounded local HTTP transport. No proxy, redirects, or externally supplied URLs."""

import http.client
import json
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


def stream_completion(port: int, key: str, payload: dict,
                      cancelled: Callable[[], bool], on_text: Callable[[str], None],
                      timeout: float = 180) -> Completion | None:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    start = time.monotonic()
    first = None
    try:
        if cancelled():
            return None
        conn.request(
            "POST", "/v1/chat/completions", body=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}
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
    finally:
        conn.close()
