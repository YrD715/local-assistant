"""Validated, atomic, non-secret app preferences."""

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    model_path: str = ""
    server_path: str = ""
    projector_path: str = ""
    hardware: str = "cpu"
    context_size: int = 4096
    threads: int = 4
    gpu_layers: int = 99
    idle_minutes: int = 15
    web_mode: str = "offline"
    advanced: bool = False
    text_size: int = 11
    always_on_top: bool = False
    batch_size: int = 0
    micro_batch_size: int = 0
    cache_k: str = "default"
    cache_v: str = "default"
    flash_attention: str = "default"
    mmap_mode: str = "default"
    reasoning: str = "auto"
    max_output: int = 512
    temperature: float = 0.3
    top_p: float = 0.95
    top_k: int = 40
    projector_mode: str = "auto"
    startup_timeout: int = 300
    response_timeout: int = 180
    connection_mode: str = "managed"
    external_port: int = 8080
    hotkey_enabled: bool = True
    hotkey_modifier: str = "Ctrl+Alt"
    hotkey_key: str = "A"

    def __post_init__(self) -> None:
        for name in ("model_path", "server_path", "projector_path"):
            value = getattr(self, name)
            if not isinstance(value, str) or len(value) > 32767 or "\0" in value:
                raise ValueError(f"Invalid {name}")
        if self.hardware not in ("cpu", "gpu", "hybrid", "auto"):
            raise ValueError("Invalid hardware profile")
        if self.web_mode not in ("offline", "automatic", "always", "deep"):
            raise ValueError("Invalid web mode")
        for name, allowed in (
            ("cache_k", ("default", "f16", "bf16", "q8_0", "q4_0")),
            ("cache_v", ("default", "f16", "bf16", "q8_0", "q4_0")),
            ("flash_attention", ("default", "on", "off", "auto")),
            ("mmap_mode", ("default", "on", "off")),
            ("reasoning", ("auto", "off", "on")),
            ("projector_mode", ("auto", "text-only")),
            ("connection_mode", ("managed", "existing-local")),
        ):
            if getattr(self, name) not in allowed:
                raise ValueError(f"Invalid {name}")
        for name, low, high in (
            ("temperature", 0.0, 2.0), ("top_p", 0.01, 1.0),
        ):
            value = getattr(self, name)
            if type(value) not in (int, float) or not low <= value <= high:
                raise ValueError(f"Invalid {name}")
        for name, low, high in (
            ("context_size", 512, 262144), ("threads", 1, 256),
            ("batch_size", 0, 8192), ("micro_batch_size", 0, 8192),
            ("max_output", 64, 16384), ("top_k", 0, 1000),
            ("startup_timeout", 15, 3600), ("response_timeout", 15, 1800),
            ("external_port", 1, 65535),
            ("gpu_layers", 0, 999), ("idle_minutes", 0, 1440), ("text_size", 9, 32),
        ):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"Invalid {name}")
        if self.batch_size and self.micro_batch_size > self.batch_size:
            raise ValueError("Micro batch must not exceed batch size")
        if self.hotkey_modifier not in ("Ctrl+Alt", "Ctrl+Shift", "Alt+Shift"):
            raise ValueError("Invalid hotkey modifier")
        if not isinstance(self.hotkey_key, str) or len(self.hotkey_key) != 1 or not (
            "A" <= self.hotkey_key <= "Z"
        ):
            raise ValueError("Invalid hotkey key")
        for name in ("advanced", "always_on_top", "hotkey_enabled"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"Invalid {name}")


def load_settings(path: Path) -> Settings:
    try:
        with path.open("rb") as handle:
            data = handle.read(262145)
    except FileNotFoundError:
        return Settings()
    if len(data) > 262144:
        raise ValueError("Settings file exceeds size limit")
    obj = json.loads(data)
    if not isinstance(obj, dict):
        raise ValueError("Settings must be an object")
    known = {field.name for field in fields(Settings)}
    if set(obj) - known:
        raise ValueError("Settings contain unsupported fields; original file preserved")
    return Settings(**obj)


def save_settings(path: Path, settings: Settings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as handle:
            temp = Path(handle.name)
            json.dump(asdict(settings), handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
