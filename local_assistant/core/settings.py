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

    def __post_init__(self) -> None:
        for name in ("model_path", "server_path", "projector_path"):
            value = getattr(self, name)
            if not isinstance(value, str) or len(value) > 32767 or "\0" in value:
                raise ValueError(f"Invalid {name}")
        if self.hardware not in ("cpu", "gpu", "hybrid", "auto"):
            raise ValueError("Invalid hardware profile")
        if self.web_mode not in ("offline", "automatic", "always", "deep"):
            raise ValueError("Invalid web mode")
        for name, low, high in (
            ("context_size", 512, 262144), ("threads", 1, 256),
            ("gpu_layers", 0, 999), ("idle_minutes", 0, 1440), ("text_size", 9, 32),
        ):
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"Invalid {name}")
        for name in ("advanced", "always_on_top"):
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
