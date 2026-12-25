"""Safe, explicit llama-server invocation plan. No shell or model-supplied arguments."""

import os
import re
import shutil
from pathlib import Path

from local_assistant.core.settings import Settings
from local_assistant.inference.gguf import ModelSelection


def find_server(override: str) -> Path:
    if override:
        path = Path(override).expanduser()
        if path.name.lower() not in ("llama-server.exe", "llama-server") or not path.is_file():
            raise ValueError("Select a valid llama-server executable")
    else:
        found = shutil.which("llama-server")
        if not found:
            raise ValueError("llama-server is not on PATH")
        path = Path(found)
    return path.resolve()


def clean_environment() -> dict[str, str]:
    # Ignore environment-controlled server configuration, tools and remote endpoints.
    return {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith(("LLAMA_", "GGML_"))
        and key.upper() not in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY")
    }


def arguments(settings: Settings, model: ModelSelection, help_text: str,
              port: int, api_key: str) -> list[str]:
    flags = set(re.findall(r"(?<![\w-])--[a-z][a-z0-9-]*", help_text))
    required = {"--model", "--host", "--port", "--ctx-size", "--threads", "--api-key"}
    if not required <= flags:
        raise ValueError("llama-server lacks required safe local launch options; update its build")
    args = [
        "--model", str(model.model.resolve()), "--host", "127.0.0.1", "--port", str(port),
        "--ctx-size", str(settings.context_size), "--threads", str(settings.threads),
        "--api-key", api_key,
    ]
    def option(flag: str, value) -> None:
        if flag not in flags:
            raise ValueError(f"Installed llama-server does not support {flag}; use default settings.")
        args.extend([flag, str(value)])

    if settings.batch_size:
        option("--batch-size", settings.batch_size)
    if settings.micro_batch_size:
        option("--ubatch-size", settings.micro_batch_size)
    if settings.cache_k != "default":
        option("--cache-type-k", settings.cache_k)
    if settings.cache_v != "default":
        option("--cache-type-v", settings.cache_v)
    if settings.flash_attention != "default":
        # Older builds expose a boolean flag; don't pass values to that syntax.
        lines = [line.lower() for line in help_text.splitlines() if "--flash-attn" in line]
        if not any("on" in line and "off" in line and "auto" in line for line in lines):
            raise ValueError("Flash attention syntax is unsupported; leave it at default.")
        option("--flash-attn", settings.flash_attention)
    if settings.mmap_mode == "off":
        if "--no-mmap" not in flags:
            raise ValueError("This build does not expose --no-mmap.")
        args.append("--no-mmap")
    elif settings.mmap_mode == "on":
        if "--mmap" not in flags:
            raise ValueError("This build does not expose --mmap; use default.")
        args.append("--mmap")
    if settings.reasoning == "off" or (settings.reasoning == "auto" and settings.hardware == "cpu"):
        if "--reasoning-budget" in flags:
            args += ["--reasoning-budget", "0"]
        elif settings.reasoning == "off":
            raise ValueError("This build cannot explicitly disable reasoning; use auto.")
    elif settings.reasoning == "on":
        option("--reasoning-budget", -1)
    if "--parallel" in flags:
        args += ["--parallel", "1"]
    if "--no-webui" in flags:
        args += ["--no-webui"]
    elif "--no-ui" in flags:
        args += ["--no-ui"]
    # Do not activate tools, agents, remote model downloads or server router mode.
    if settings.hardware != "auto":
        if "--n-gpu-layers" not in flags:
            raise ValueError("llama-server cannot apply the requested GPU profile")
        args += ["--n-gpu-layers", str(0 if settings.hardware == "cpu" else settings.gpu_layers)]
    if model.projector:
        if "--mmproj" not in flags:
            raise ValueError("This llama-server build lacks projector support")
        args += ["--mmproj", str(model.projector.resolve())]
        if settings.hardware == "cpu":
            if "--no-mmproj-offload" not in flags:
                raise ValueError("This build cannot force the vision projector onto the CPU")
            args += ["--no-mmproj-offload"]
    elif "--no-mmproj" in flags:
        args += ["--no-mmproj"]
    return args
