"""Application entry point. No automatic downloads, model launches or installation."""

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from local_assistant import __version__
from local_assistant.core.diagnostics import collect_diagnostics
from local_assistant.core.targets import TargetRequest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local Assistant")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--doctor", action="store_true", help="Print local readiness information")
    mode.add_argument("--support-report", action="store_true", help="Print local support report")
    mode.add_argument("--smoke-report", type=Path, help="Run isolated Qt smoke check")
    parser.add_argument("--target", action="append", default=[], help="Selected file or folder")
    parser.add_argument("--private", action="store_true", help="Open a private session")
    parser.add_argument("--data-dir", type=Path, help="Explicit development data directory")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    if args.doctor:
        report = collect_diagnostics()
        print(json.dumps(report, indent=2))
        return 0 if report["runtime_ready"] else 1

    if args.support_report:
        from local_assistant.core.paths import AppPaths
        from local_assistant.core.support import report_text

        root = args.data_dir or AppPaths.default().root
        print(report_text(root))
        return 0

    try:
        request = TargetRequest.from_cli(args.target, args.private)
        request.encode()
    except ValueError as exc:
        parser.error(str(exc))

    try:
        from local_assistant.ui.application import launch
    except ImportError as exc:
        if sys.stderr is not None:
            print(f"Qt is unavailable: {exc}. Run setup.bat.", file=sys.stderr)
        if args.smoke_report:
            args.smoke_report.write_text(
                json.dumps({"ok": False, "error": str(exc)}), encoding="utf-8"
            )
        return 1
    return launch(request, smoke_report=args.smoke_report, data_dir=args.data_dir)
