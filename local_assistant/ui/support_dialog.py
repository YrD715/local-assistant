"""Preview and explicitly copy/save local diagnostics."""

from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from local_assistant.core.support import report_text


class SupportDialog(QDialog):
    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = root
        self.setWindowTitle("Support report")
        self.resize(780, 560)
        layout = QVBoxLayout(self)
        label = QLabel(
            "Review this report before sharing. Nothing is uploaded automatically. "
            "Conversation text, screenshots, model output and raw server logs are excluded."
        )
        label.setWordWrap(True)
        layout.addWidget(label)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview, 1)
        row = QHBoxLayout()
        for name, action in (
            ("Refresh", self.refresh), ("Copy report", self.copy),
            ("Save report…", self.save), ("Close", self.accept),
        ):
            button = QPushButton(name)
            button.clicked.connect(action)
            row.addWidget(button)
        layout.addLayout(row)
        self.refresh()

    def refresh(self):
        self.preview.setPlainText(report_text(self.root))

    def copy(self):
        QApplication.clipboard().setText(self.preview.toPlainText())

    def save(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save support report", "LocalAssistant-support.json", "JSON (*.json)"
        )
        if filename:
            try:
                Path(filename).write_text(self.preview.toPlainText(), encoding="utf-8")
            except OSError:
                QMessageBox.warning(self, "Save failed", "Could not save the report.")
