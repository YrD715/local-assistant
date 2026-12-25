"""Bounded IPC envelope. A selected path is data, never a command."""

import json
import os
import uuid
from dataclasses import dataclass, field
from typing import Sequence

MAX_FRAME = 65536
MAX_PATHS = 32


@dataclass(frozen=True)
class TargetRequest:
    paths: tuple[str, ...] = ()
    private: bool = False
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def __post_init__(self) -> None:
        if type(self.private) is not bool:
            raise ValueError("Invalid privacy flag")
        if not isinstance(self.request_id, str) or len(self.request_id) != 32:
            raise ValueError("Invalid request ID")
        if any(c not in "0123456789abcdef" for c in self.request_id):
            raise ValueError("Invalid request ID")
        if not isinstance(self.paths, tuple) or len(self.paths) > MAX_PATHS:
            raise ValueError("Too many paths")
        for path in self.paths:
            if (
                not isinstance(path, str) or not path or len(path) > 32767
                or any(ord(c) < 32 for c in path) or not os.path.isabs(path)
            ):
                raise ValueError("Target must be an absolute path without control characters")

    @classmethod
    def from_cli(cls, paths: Sequence[str], private: bool = False) -> "TargetRequest":
        return cls(tuple(os.path.abspath(p) for p in paths), private)

    def encode(self) -> bytes:
        payload = json.dumps(
            {"version": 1, "id": self.request_id, "paths": self.paths,
             "private": self.private}, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8") + b"\n"
        if len(payload) > MAX_FRAME:
            raise ValueError("Selection exceeds IPC size limit")
        return payload

    @classmethod
    def decode(cls, frame: bytes) -> "TargetRequest":
        if len(frame) > MAX_FRAME or not frame.endswith(b"\n"):
            raise ValueError("Invalid IPC frame")
        obj = json.loads(frame)
        if not isinstance(obj, dict) or set(obj) != {"version", "id", "paths", "private"}:
            raise ValueError("Invalid IPC fields")
        if type(obj["version"]) is not int or obj["version"] != 1:
            raise ValueError("Unsupported IPC version")
        if not isinstance(obj["paths"], list):
            raise ValueError("Invalid path list")
        return cls(tuple(obj["paths"]), obj["private"], obj["id"])
