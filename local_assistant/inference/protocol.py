"""Bounded SSE parsing and a conservative small-context request builder."""

import json

MAX_LINE = 262144
SYSTEM = (
    "You are a read-only computer tutor. Give practical, clear instructions. "
    "Never claim to inspect files or applications: this version has no inspection tools. "
    "Do not claim to execute commands or repair the computer. Say when unsure."
)


def build_request(question: str, history: list[tuple[str, str]], context: int) -> dict:
    # Conservative UTF-8 byte budget, not a measured tokenizer count.
    max_output = min(512, max(64, context // 4))
    budget = max(0, context - max_output - 128)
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
    messages.append({"role": "user", "content": question})
    return {"model": "local", "messages": messages, "stream": True,
            "max_tokens": max_output, "temperature": 0.3}


class StreamParser:
    def __init__(self):
        self.buffer = bytearray()
        self.done = False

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
            for choice in obj.get("choices", []):
                text = choice.get("delta", {}).get("content")
                if isinstance(text, str):
                    chunks.append(text)
        if len(self.buffer) > MAX_LINE:
            raise ValueError("Oversized incomplete stream event")
        return chunks
