"""Bounded SSE parsing and a conservative small-context request builder."""

import json
import math

from local_assistant.core.settings import Settings

MAX_LINE = 262144
SYSTEM = (
    "You are a read-only computer tutor. Give practical, clear instructions. "
    "Only describe an image if it is actually attached. You cannot inspect other files or applications. "
    "Do not claim to execute commands or repair the computer. Say when unsure."
)


def build_request(question: str, history: list[tuple[str, str]], context: int,
                  image_uri: str | None = None, settings: Settings | None = None,
                  model_id: str = "local") -> dict:
    # Conservative UTF-8 byte budget, not a measured tokenizer count.
    config = settings or Settings()
    max_output = min(config.max_output, max(64, context // 4))
    # Vision token counts vary by architecture; reserve extra room, not a guarantee.
    budget = max(0, context - max_output - 128 - (1024 if image_uri else 0))
    used = len(SYSTEM.encode("utf-8")) + len(question.encode("utf-8")) + 32
    if used > budget:
        raise ValueError("Question exceeds the conservative context budget; shorten it or raise context.")
    retained = []
    for role, content in reversed(history):
        cost = len(content.encode("utf-8")) + 16
        if used + cost > budget:
            break
        if role in ("user", "assistant"):
            retained.append({"role": role, "content": content})
            used += cost
    messages = [{"role": "system", "content": SYSTEM}]
    messages.extend(reversed(retained))
    content = question
    if image_uri is not None:
        if not image_uri.startswith("data:image/jpeg;base64,") or len(image_uri) > 3_000_000:
            raise ValueError("Only bounded in-memory JPEG attachments are allowed.")
        content = [
            {"type": "text", "text": question},
            {"type": "image_url", "image_url": {"url": image_uri}},
        ]
    messages.append({"role": "user", "content": content})
    return {"model": model_id, "messages": messages, "stream": True,
            "max_tokens": max_output, "temperature": config.temperature,
            "top_p": config.top_p, "top_k": config.top_k}


class StreamParser:
    def __init__(self):
        self.buffer = bytearray()
        self.done = False
        self.completion_tokens: int | None = None
        self.tokens_per_second: float | None = None

    def feed(self, data: bytes) -> list[str]:
        self.buffer.extend(data)
        chunks = []
        while b"\n" in self.buffer:
            line, _, rest = self.buffer.partition(b"\n")
            self.buffer = bytearray(rest)
            if len(line) > MAX_LINE:
                raise ValueError("Oversized stream event")
            if not line.startswith(b"data:"):
                continue
            payload = line[5:].strip()
            if payload == b"[DONE]":
                self.done = True
                break
            obj = json.loads(payload)
            if "error" in obj:
                raise ValueError("Server returned a stream error")
            usage = obj.get("usage") or {}
            tokens = usage.get("completion_tokens")
            if type(tokens) is int and 0 <= tokens <= 10_000_000:
                self.completion_tokens = tokens
            timings = obj.get("timings") or {}
            rate = timings.get("predicted_per_second")
            if type(rate) in (int, float) and math.isfinite(rate) and 0 <= rate <= 1_000_000:
                self.tokens_per_second = float(rate)
            for choice in obj.get("choices", []):
                text = choice.get("delta", {}).get("content")
                if isinstance(text, str):
                    chunks.append(text)
        if len(self.buffer) > MAX_LINE:
            raise ValueError("Oversized incomplete stream event")
        return chunks
