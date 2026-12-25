"""Read-only evidence preview. Worker never writes target data or logs excerpts."""

import threading

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from local_assistant.core.support import event
from local_assistant.inspection.evidence import inspect_targets


class Inspector(QThread):
    report = pyqtSignal(str)

    def __init__(self, paths, contents, recursive, parent=None):
        super().__init__(parent)
        self.paths = paths
        self.contents = contents
        self.recursive = recursive
        self.cancelled = threading.Event()

    def run(self):
        try:
            result = inspect_targets(self.paths, contents=self.contents, recursive=self.recursive,
                                     cancelled=self.cancelled.is_set)
            self.report.emit(result.render())
        except Exception as exc:
            event("INSPECTION_WORKER_FAILED", exc)
            self.report.emit("Inspection failed. See Support report.")


class InspectionDialog(QDialog):
    def __init__(self, paths, contents, recursive, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Inspect selected targets")
        self.resize(780, 580)
        layout = QVBoxLayout(self)
        message = QLabel("Read-only local preview. No model, execution or web access. "
                         "Results are limited and are not saved by this preview.")
        message.setWordWrap(True)
        layout.addWidget(message)
        self.report = QPlainTextEdit("Inspecting selected targets…")
        self.report.setReadOnly(True)
        layout.addWidget(self.report, 1)
        self.button = QPushButton("Cancel inspection")
        self.button.clicked.connect(self.stop_or_close)
        layout.addWidget(self.button)
        self.worker = Inspector(paths, contents, recursive, self)
        self.worker.report.connect(self.report.setPlainText)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def stop_or_close(self):
        if self.worker.isRunning():
            self.worker.cancelled.set()
            self.button.setText("Stopping…")
            self.button.setEnabled(False)
        else:
            self.accept()

    def finished(self):
        self.button.setText("Close")
        self.button.setEnabled(True)

    def reject(self):
        if self.worker.isRunning():
            self.stop_or_close()
        else:
            super().reject()

    def closeEvent(self, event):
        if self.worker.isRunning():
            self.stop_or_close()
            event.ignore()
        else:
            super().closeEvent(event)
