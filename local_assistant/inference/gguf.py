"""Bounded GGUF v2/v3 metadata reader and conservative projector selection."""

import re
import struct
from dataclasses import dataclass
from pathlib import Path

MAX_HEADER = 32 * 1024 * 1024
MAX_ITEMS = 100_000
MAX_CANDIDATES = 128
SIZES = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
INTEREST = {
    "general.name", "general.architecture", "general.basename", "general.finetune",
    "general.file_type", "general.size_label", "clip.projector_type", "split.count",
    "split.no", "general.base_model.0.name",
}
SHARD = re.compile(r"^(.*)-(\d{5})-of-(\d{5})\.gguf$", re.I)
QUANT = re.compile(r"(?i)(?:[-_.](?:ud[-_])?(?:i?q\d[\w]*|bf16|f16|f32|fp16|fp32))+$")


class GGUFError(ValueError):
    pass


def metadata(path: Path) -> dict:
    with path.open("rb") as handle:
        size = path.stat().st_size

        def take(n):
            if n < 0 or handle.tell() + n > min(size, MAX_HEADER):
                raise GGUFError("GGUF metadata exceeds bounds or is truncated")
            result = handle.read(n)
            if len(result) != n:
                raise GGUFError("Truncated GGUF metadata")
            return result

        def number(fmt):
            return struct.unpack("<" + fmt, take(struct.calcsize("<" + fmt)))[0]

        def string(keep=False):
            n = number("Q")
            if n > MAX_HEADER or (keep and n > 65536):
                raise GGUFError("GGUF string exceeds limit")
            raw = take(n)
            return raw.decode("utf-8", errors="replace") if keep else None

        def value(kind, keep=False):
            if kind == 8:
                return string(keep)
            if kind == 9:
                subtype, count = number("I"), number("Q")
                if subtype == 9 or count > 4_000_000:
                    raise GGUFError("Unsupported GGUF array")
                if subtype in SIZES:
                    take(count * SIZES[subtype])
                elif subtype == 8:
                    for _ in range(count):
                        string()
                else:
                    raise GGUFError("Unknown GGUF array type")
                return None
            if kind not in SIZES:
                raise GGUFError("Unknown GGUF value type")
            raw = take(SIZES[kind])
            if keep and kind in (0, 2, 4, 10):
                return int.from_bytes(raw, "little")
            return None

        if take(4) != b"GGUF" or number("I") not in (2, 3):
            raise GGUFError("Not a supported little-endian GGUF v2/v3 file")
        number("Q")  # tensor count
        count = number("Q")
        if count > MAX_ITEMS:
            raise GGUFError("Too many GGUF metadata entries")
        result = {}
        for _ in range(count):
            key = string(True)
            kind = number("I")
            selected = key in INTEREST or key.endswith(".context_length")
            item = value(kind, selected)
            if selected and item is not None:
                result[key] = item
        return result


def first_shard(path: Path) -> Path:
    match = SHARD.match(path.name)
    if not match:
        return path
    stem, selected, total = match.groups()
    count = int(total)
    if not 1 <= int(selected) <= count <= 512:
        raise GGUFError("Invalid split GGUF shard numbering")
    for i in range(1, count + 1):
        if not (path.parent / f"{stem}-{i:05d}-of-{count:05d}.gguf").is_file():
            raise GGUFError("Split GGUF is missing a shard")
    return path.parent / f"{stem}-00001-of-{count:05d}.gguf"


def identity(text: str) -> str:
    text = SHARD.sub(r"\1", text)
    text = re.sub(r"(?i)\.gguf$", "", text)
    text = re.sub(r"(?i)^mmproj[-_. ]*", "", text)
    text = QUANT.sub("", text)
    return re.sub(r"[^a-z0-9]", "", text.lower())


@dataclass(frozen=True)
class ModelSelection:
    model: Path
    projector: Path | None
    architecture: str
    projector_status: str


def select_model(model_path: str, override: str = "", text_only: bool = False) -> ModelSelection:
    model = first_shard(Path(model_path).expanduser())
    if not model.is_file() or model.suffix.lower() != ".gguf":
        raise GGUFError("Select an available GGUF model")
    info = metadata(model)
    if info.get("general.architecture") == "clip" or model.name.lower().startswith("mmproj"):
        raise GGUFError("Select the language model, not its projector")
    architecture = str(info.get("general.architecture", "unknown"))
    if text_only:
        return ModelSelection(model, None, architecture, "explicit text-only mode")
    if override:
        projector = Path(override).expanduser()
        if not projector.is_file() or projector == model:
            raise GGUFError("Selected projector is unavailable or is the model itself")
        pinfo = metadata(projector)
        if pinfo.get("general.architecture") != "clip" and "clip.projector_type" not in pinfo:
            raise GGUFError("Selected file is not a recognized vision projector")
        return ModelSelection(model, projector, architecture, "manual; compatibility unverified")
    candidates = []
    inspected = 0
    for index, entry in enumerate(model.parent.iterdir()):
        if index >= 10000:
            return ModelSelection(model, None, architecture, "folder scan limit; choose manually")
        if entry.suffix.lower() != ".gguf" or not entry.name.lower().startswith("mmproj"):
            continue
        inspected += 1
        if inspected > MAX_CANDIDATES:
            return ModelSelection(model, None, architecture, "too many candidates; choose manually")
        try:
            pinfo = metadata(entry)
        except (OSError, GGUFError):
            continue
        if pinfo.get("general.architecture") == "clip" or "clip.projector_type" in pinfo:
            candidates.append((entry, pinfo))
    model_ids = {
        identity(str(value)) for value in (
            model.name, info.get("general.name", ""), info.get("general.basename", "")
        ) if value
    } - {""}
    matches = []
    for path, pinfo in candidates:
        ids = {
            identity(str(value)) for value in (
                path.name, pinfo.get("general.name", ""),
                pinfo.get("general.base_model.0.name", "")
            ) if value
        } - {""}
        # Explicit base-model identity takes precedence over a misleading filename.
        base = identity(str(pinfo.get("general.base_model.0.name", "")))
        if base and base not in model_ids:
            continue
        if model_ids & ids:
            matches.append(path)
    if len(matches) == 1:
        return ModelSelection(model, matches[0], architecture, "matched; compatibility unverified")
    if len(candidates) == 1 and not identity(candidates[0][0].name):
        return ModelSelection(model, None, architecture, "generic projector; choose manually")
    if candidates:
        return ModelSelection(model, None, architecture, "ambiguous/unmatched; choose manually")
    return ModelSelection(model, None, architecture, "no recognized projector found")
