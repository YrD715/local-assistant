"""Application entry point. No automatic downloads, model launches or installation."""

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from local_assistant import __version__
from local_assistant.core.diagnostics import collect_diagnostics


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local Assistant development foundation")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--doctor", action="store_true", help="Print local readiness information")
    mode.add_argument("--smoke-report", type=Path, help="Run Qt smoke check and write JSON report")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    if args.doctor:
        report = collect_diagnostics()
        print(json.dumps(report, indent=2))
        return 0 if report["runtime_ready"] else 1

    # Import Qt only for GUI mode; doctor can diagnose missing Qt dependencies.
    try:
        from local_assistant.ui.foundation import launch
    except ImportError as exc:
        if sys.stderr is not None:
            print(f"Qt is unavailable: {exc}. Run setup.bat.", file=sys.stderr)
        if args.smoke_report:
            args.smoke_report.write_text(
                json.dumps({"ok": False, "error": str(exc)}), encoding="utf-8"
            )
        return 1
    return launch(smoke_report=args.smoke_report)
