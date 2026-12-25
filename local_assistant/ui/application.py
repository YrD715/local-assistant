"""Application lifecycle with isolated frozen smoke tests."""

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox

from local_assistant.core.app_logging import close_logging, configure_logging
from local_assistant.core.diagnostics import collect_diagnostics
from local_assistant.core.paths import AppPaths
from local_assistant.core.settings import load_settings
from local_assistant.core.store import SessionStore
from local_assistant.core.support import event, install_exception_hook
from local_assistant.core.targets import TargetRequest
from local_assistant.ui.main_window import MainWindow
from local_assistant.windows.ipc import InstanceGate


def launch(request: TargetRequest, smoke_report: Path | None = None,
           data_dir: Path | None = None) -> int:
    app = QApplication(["Local Assistant"])
    app.setApplicationName("Local Assistant")
    app.setOrganizationName("Local Assistant")
    temp = tempfile.TemporaryDirectory(prefix="local-assistant-smoke-") if smoke_report else None
    gate = None
    store = None
    logger = None
    previous_hook = None
    window = None
    try:
        paths = AppPaths(Path(temp.name)) if temp else (
            AppPaths(data_dir) if data_dir else AppPaths.default()
        )
        paths.prepare()
        gate = InstanceGate(paths.root)
        if not gate.acquire():
            if gate.forward(request):
                return 0
            raise OSError("An existing assistant instance did not acknowledge the selection.")
        logger = configure_logging(paths.root / "logs")
        previous_hook = install_exception_hook()
        logger.info("Application started")
        settings = load_settings(paths.settings)
        store = SessionStore(paths.database)
        window = MainWindow(paths, settings, store)
        # Bare dashboard launches focus the existing window instead of creating empty tabs.
        def receive(incoming: TargetRequest) -> None:
            if incoming.paths or incoming.private:
                window.receive(incoming)
            else:
                window.focus_workspace()

        gate.listen(receive)
        if request.paths or request.private:
            window.receive(request, focus=False)
        window.show()
        if not smoke_report and data_dir is None:
            window.initialize_desktop()
        if smoke_report:
            def finish() -> None:
                try:
                    probe = collect_diagnostics()
                    ok = bool(probe["runtime_ready"] and window.isVisible()
                              and gate.server.isListening())
                    smoke_report.write_text(
                        json.dumps({"ok": ok, "diagnostics": probe}, indent=2),
                        encoding="utf-8",
                    )
                    app.exit(0 if ok else 1)
                except OSError:
                    app.exit(1)

            QTimer.singleShot(0, finish)
        return app.exec()
    except (OSError, ValueError, sqlite3.Error) as exc:
        event("APPLICATION_START_FAILED", exc)
        if smoke_report:
            smoke_report.write_text(
                json.dumps({"ok": False, "error": "Application initialization failed"}),
                encoding="utf-8",
            )
        else:
            QMessageBox.critical(
                None, "Local Assistant",
                "Unable to initialize or contact Local Assistant. Existing data was not "
                "reset. Run run.bat --support-report to collect available diagnostics.",
            )
        return 1
    finally:
        if window is not None:
            window.shutdown_desktop()
            if not window.engine.closed:
                window.engine.close()
        if previous_hook is not None:
            sys.excepthook = previous_hook
        if gate is not None:
            gate.close()
        if store is not None:
            store.close()
        if logger is not None:
            logger.info("Application stopped")
            close_logging(logger)
        if temp is not None:
            temp.cleanup()
