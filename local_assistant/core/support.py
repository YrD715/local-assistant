"""Local support events. Never record prompts, raw exceptions, paths or secrets."""

import json
import logging
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from local_assistant.core.diagnostics import collect_diagnostics

LOGGER = logging.getLogger("local_assistant.lifecycle")


def event(code: str, exc: BaseException | None = None) -> None:
    """Call with fixed internal codes only. Traceback locations omit paths and values."""
    details = ""
    if exc is not None:
        frames = traceback.extract_tb(exc.__traceback__)
        locations = " > ".join(
            f"{Path(frame.filename).name}:{frame.lineno}:{frame.name}"
            for frame in frames[-12:]
        )
        details = f" [{type(exc).__name__}] {locations}"
    LOGGER.error("%s%s", code, details)


def install_exception_hook() -> Any:
    previous = sys.excepthook

    def hook(kind, value, tb):
        event("UNHANDLED_PYTHON_EXCEPTION", value)
        # Do not print arbitrary exception text into the support log.
        if sys.stderr is not None:
            print("Local Assistant: unhandled exception; see support report.", file=sys.stderr)

    sys.excepthook = hook
    return previous


def support_report(root: Path) -> dict:
    runtime = collect_diagnostics()
    # Dynamic import errors can contain paths.
    runtime.pop("qt_error", None)
    report = {
        "generated_utc": datetime.now(UTC).isoformat(),
        "runtime": runtime,
        "events": [],
        "note": "Local diagnostic events only. Review before sharing. No prompts or model output.",
    }
    for filename in ("assistant.log.2", "assistant.log.1", "assistant.log"):
        try:
            with (root / "logs" / filename).open("rb") as stream:
                stream.seek(0, 2)
                stream.seek(max(0, stream.tell() - 65536))
                report["events"].extend(
                    stream.read(65536).decode("utf-8", errors="replace").splitlines()[-150:]
                )
        except FileNotFoundError:
            continue
        except OSError:
            report["events"].append("Could not read a lifecycle log")
    report["events"] = report["events"][-300:]
    return report


def report_text(root: Path) -> str:
    return json.dumps(support_report(root), indent=2, ensure_ascii=False)
