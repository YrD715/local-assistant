"""Working development readiness window, not a simulated assistant."""

import json
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from local_assistant.core.diagnostics import collect_diagnostics


class FoundationWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Local Assistant — Development foundation")
        self.resize(680, 480)
        content = QWidget()
        layout = QVBoxLayout(content)
        title = QLabel("Local Assistant")
        font = title.font()
        font.setPointSize(19)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        description = QLabel(
            "Development readiness check. Model loading is managed in the main workspace. Windows integration "
            "are not implemented yet."
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        layout.addWidget(self.details, 1)
        refresh = QPushButton("Refresh diagnostics")
        refresh.clicked.connect(self.refresh)
        layout.addWidget(refresh)
        copy = QPushButton("Copy diagnostic report")
        copy.clicked.connect(self.copy_report)
        layout.addWidget(copy)
        self.setCentralWidget(content)
        self.refresh()

    def refresh(self) -> None:
        report = collect_diagnostics()
        self.details.setPlainText(json.dumps(report, indent=2))
        ready = "Runtime checks passed." if report["runtime_ready"] else "Runtime needs attention."
        server = (
            "llama-server found on PATH (not started)."
            if report["llama_server_on_path"]
            else "llama-server not found on PATH; select the executable in Settings."
        )
        self.status.setText(f"{ready} {server}")

    def copy_report(self) -> None:
        QApplication.clipboard().setText(self.details.toPlainText())


def launch(smoke_report: Path | None = None) -> int:
    app = QApplication(["Local Assistant"])
    app.setApplicationName("Local Assistant")
    app.setOrganizationName("Local Assistant")
    window = FoundationWindow()
    window.show()
    if smoke_report is not None:
        def finish() -> None:
            try:
                report = collect_diagnostics()
                ok = bool(report["runtime_ready"] and window.isVisible())
                smoke_report.write_text(
                    json.dumps({"ok": ok, "diagnostics": report}, indent=2), encoding="utf-8"
                )
                app.exit(0 if ok else 1)
            except OSError:
                app.exit(1)

        QTimer.singleShot(0, finish)
    return app.exec()
