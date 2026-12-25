"""Explicit own-app installation controls. File copying and COM run off the GUI thread."""

from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from local_assistant.core.support import event
from local_assistant.windows.integration import manage_integration


class IntegrationWorker(QThread):
    result = pyqtSignal(bool, str)

    def __init__(self, root: Path, install: bool, parent=None):
        super().__init__(parent)
        self.root = root
        self.install = install

    def run(self):
        try:
            self.result.emit(True, manage_integration(self.root, self.install))
        except Exception as exc:
            event("SHELL_INTEGRATION_INSTALL_FAILED" if self.install
                  else "SHELL_INTEGRATION_REMOVE_FAILED", exc)
            self.result.emit(
                False, "Integration operation failed. Some owned entries may already have changed. "
                "Retry or remove integration. See Support report; existing unrelated entries "
                "and saved knowledge are not intentionally changed."
            )


class IntegrationDialog(QDialog):
    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = root
        self.worker = None
        self.setWindowTitle("Windows integration")
        self.resize(560, 310)
        layout = QVBoxLayout(self)
        info = QLabel(
            "Install for your Windows account only. Adds Local Assistant to file, folder, "
            "folder background and desktop background menus (Show more options on Windows 11), "
            "plus Desktop and Start menu shortcuts. No administrator privileges. "
            "Choose individual items with the menu; drag several items into the workspace."
        )
        info.setWordWrap(True)
        layout.addWidget(info)
        self.install = QPushButton("Install / refresh integration")
        self.install.clicked.connect(lambda: self.start(True))
        layout.addWidget(self.install)
        self.remove = QPushButton("Remove integration (keep app and knowledge)")
        self.remove.clicked.connect(lambda: self.start(False))
        layout.addWidget(self.remove)
        self.status = QLabel("No changes have been made.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.done = QPushButton("Close")
        self.done.clicked.connect(self.accept)
        layout.addWidget(self.done)

    def start(self, install):
        if self.worker is not None:
            return
        action = "Install/refresh Local Assistant's own Windows integration?" if install else (
            "Remove Local Assistant's own context menus and shortcuts? "
            "The executable, models and knowledge will remain."
        )
        if QMessageBox.question(self, "Confirm integration change", action) != (
            QMessageBox.StandardButton.Yes
        ):
            return
        for button in (self.install, self.remove, self.done):
            button.setEnabled(False)
        self.status.setText("Applying explicitly requested changes…")
        self.worker = IntegrationWorker(self.root, install, self)
        self.worker.result.connect(self.show_result)
        self.worker.finished.connect(self.finished_work)
        self.worker.start()

    def show_result(self, ok, message):
        self.status.setText(message)

    def finished_work(self):
        self.worker.deleteLater()
        self.worker = None
        for button in (self.install, self.remove, self.done):
            button.setEnabled(True)

    def reject(self):
        if self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)
