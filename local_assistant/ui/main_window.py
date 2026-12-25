"""Session workspace with honest no-model behavior and local persistence."""

import os
import sqlite3

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from local_assistant.core.paths import AppPaths
from local_assistant.core.settings import Settings, save_settings
from local_assistant.core.store import MAX_HISTORY, MAX_QUESTION, Session, SessionStore
from local_assistant.core.targets import TargetRequest
from local_assistant.ui.foundation import FoundationWindow
from local_assistant.ui.settings_dialog import SettingsDialog

HELP = """Local Assistant — offline help

• Open a file or folder using the buttons, drag it into the window, or start
  run.bat --target "C:\\path\\to\\file". Selected paths are recorded as context;
  they are not opened, executed, or analyzed at this stage.
• Saved sessions and questions survive restarts. A private session keeps
  questions and selected paths in memory only; closing its tab discards them.
• Settings lets you choose a GGUF and prepare CPU/GPU and context preferences.
  Model loading and answers are not available until the inference phase.
• Diagnostics checks Python, Qt, SQLite and llama-server on PATH. It does not
  launch the server. Run setup.bat if development dependencies are missing.
• Data is stored under your Windows local application data folder. SQLite is
  not encrypted. Removing a saved session deletes its active database records,
  but is not a guarantee of forensic erasure or removal from backups.
• The assistant will teach and explain, never perform automated repairs.
• Explorer context menu installation, web research and indexing are later phases.
"""


class SessionPage(QWidget):
    def __init__(self, session: Session, store: SessionStore, changed) -> None:
        super().__init__()
        self.session = session
        self.store = store
        self.changed = changed
        self.private_questions: list[str] = []
        layout = QVBoxLayout(self)
        target = QLabel("Selected target(s):" if session.paths else "General assistance")
        layout.addWidget(target)
        if session.paths:
            paths = QPlainTextEdit("\n".join(session.paths))
            paths.setReadOnly(True)
            paths.setMaximumHeight(100)
            layout.addWidget(paths)
        status = QLabel(
            ("Private session • " if session.private else "Saved session • ")
            + "No model loaded. Questions can be recorded; answers are not available yet."
        )
        status.setWordWrap(True)
        layout.addWidget(status)
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setAccessibleName("Recorded questions")
        layout.addWidget(self.history, 1)
        self.composer = QPlainTextEdit()
        self.composer.setPlaceholderText("Write a question to keep for the inference phase…")
        self.composer.setAccessibleName("Question")
        self.composer.setMaximumHeight(120)
        layout.addWidget(self.composer)
        button = QPushButton("Keep question in memory" if session.private else "Save question")
        button.clicked.connect(self.save_question)
        layout.addWidget(button)
        self.refresh()

    def refresh(self) -> None:
        questions = (
            self.private_questions if self.session.private else self.store.questions(self.session)
        )
        header = f"Latest {MAX_HISTORY} questions (maximum)\n\n"
        self.history.setPlainText(
            header + "\n\n".join(f"You: {question}" for question in questions)
            if questions else "No recorded questions."
        )

    def save_question(self) -> None:
        text = self.composer.toPlainText().strip()
        if not text or len(text) > MAX_QUESTION:
            QMessageBox.warning(self, "Question", "Enter between 1 and 16,000 characters.")
            return
        try:
            if self.session.private:
                if len(self.private_questions) >= MAX_HISTORY:
                    QMessageBox.warning(self, "Private session", "Private question limit reached.")
                    return
                self.private_questions.append(text)
            else:
                self.store.add_question(self.session, text)
            self.composer.clear()
            self.refresh()
            if not self.session.private:
                self.changed()
        except (sqlite3.Error, ValueError):
            QMessageBox.warning(self, "Save failed", "Question was not saved. Try again.")


class MainWindow(QMainWindow):
    def __init__(self, paths: AppPaths, settings: Settings, store: SessionStore) -> None:
        super().__init__()
        self.paths = paths
        self.settings = settings
        self.store = store
        self.setWindowTitle("Local Assistant")
        self.resize(1050, 680)
        self.setAcceptDrops(True)
        root = QWidget()
        outer = QVBoxLayout(root)
        top = QHBoxLayout()
        for label, action in (
            ("New session", lambda: self.receive(TargetRequest())),
            ("New private", lambda: self.receive(TargetRequest(private=True))),
            ("Open files", self.choose_files),
            ("Open folder", self.choose_folder),
            ("Settings", self.edit_settings),
            ("Diagnostics", self.show_diagnostics),
            ("Help", self.show_help),
        ):
            button = QPushButton(label)
            button.clicked.connect(action)
            top.addWidget(button)
        outer.addLayout(top)
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        outer.addWidget(self.banner)
        body = QHBoxLayout()
        sidebar = QVBoxLayout()
        sidebar.addWidget(QLabel("Saved sessions (latest 100)"))
        self.sessions = QListWidget()
        self.sessions.setAccessibleName("Saved sessions")
        self.sessions.itemActivated.connect(self.open_saved)
        self.sessions.itemClicked.connect(self.open_saved)
        sidebar.addWidget(self.sessions, 1)
        delete = QPushButton("Delete selected saved session")
        delete.clicked.connect(self.delete_saved)
        sidebar.addWidget(delete)
        body.addLayout(sidebar, 1)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        body.addWidget(self.tabs, 3)
        outer.addLayout(body, 1)
        self.setCentralWidget(root)
        self.diagnostics = None
        self.refresh_sessions()
        self.apply_settings()

    def apply_settings(self) -> None:
        font = QFont(QApplication.font())
        font.setPointSize(self.settings.text_size)
        self.setFont(font)
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.settings.always_on_top)
        if visible:
            self.show()
        model = "GGUF selected" if self.settings.model_path else "No GGUF selected"
        self.banner.setText(
            f"{model} · {self.settings.hardware.upper()} preference · "
            f"{self.settings.context_size:,} context tokens · Inference not implemented"
        )

    def refresh_sessions(self) -> None:
        self.sessions.clear()
        for session in self.store.recent():
            item = QListWidgetItem(session.title)
            item.setData(Qt.ItemDataRole.UserRole, session.id)
            self.sessions.addItem(item)

    def _tab_for(self, session_id: str) -> int:
        for i in range(self.tabs.count()):
            if self.tabs.widget(i).session.id == session_id:
                return i
        return -1

    def open_session(self, session: Session) -> None:
        existing = self._tab_for(session.id)
        if existing >= 0:
            self.tabs.setCurrentIndex(existing)
            return
        page = SessionPage(session, self.store, self.refresh_sessions)
        label = ("Private: " if session.private else "") + session.title
        self.tabs.setCurrentIndex(self.tabs.addTab(page, label[:65]))

    def receive(self, request: TargetRequest, focus: bool = True) -> None:
        if not request.private and request.paths:
            session = self.store.matching(request.paths)
        else:
            session = None
        if session is None:
            title = "General assistance"
            if request.paths:
                title = os.path.basename(request.paths[0].rstrip("/\\")) or "Selected folder"
                if len(request.paths) > 1:
                    title += f" (+{len(request.paths)-1})"
            session = self.store.create(title, request.paths, request.private)
            if not request.private:
                self.refresh_sessions()
        self.open_session(session)
        if focus:
            self.showNormal()
            self.raise_()
            self.activateWindow()
            QApplication.alert(self, 2500)

    def open_saved(self, item: QListWidgetItem) -> None:
        session = self.store.get(item.data(Qt.ItemDataRole.UserRole))
        if session:
            self.open_session(session)

    def close_tab(self, index: int) -> None:
        page = self.tabs.widget(index)
        self.tabs.removeTab(index)
        page.deleteLater()

    def delete_saved(self) -> None:
        item = self.sessions.currentItem()
        if not item:
            return
        if QMessageBox.question(
            self, "Delete session", "Delete this session and its recorded questions?"
        ) != QMessageBox.StandardButton.Yes:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)
        try:
            self.store.delete(sid)
            index = self._tab_for(sid)
            if index >= 0:
                self.close_tab(index)
            self.refresh_sessions()
        except sqlite3.Error:
            QMessageBox.warning(self, "Delete failed", "The session could not be deleted.")

    def add_paths(self, paths: list[str]) -> None:
        try:
            request = TargetRequest.from_cli(paths)
            request.encode()
            self.receive(request)
        except (ValueError, OSError, sqlite3.Error):
            QMessageBox.warning(self, "Selection failed", "Cannot record this selection.")

    def choose_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Select files")
        if files:
            self.add_paths(files)

    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select folder")
        if path:
            self.add_paths([path])

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls() and all(
            url.isLocalFile() for url in event.mimeData().urls()
        ):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        urls = event.mimeData().urls()
        if urls and all(url.isLocalFile() for url in urls):
            self.add_paths([url.toLocalFile() for url in urls])
            event.acceptProposedAction()

    def edit_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                updated = dialog.value()
                save_settings(self.paths.settings, updated)
                self.settings = updated
                self.apply_settings()
            except (ValueError, OSError):
                QMessageBox.warning(self, "Settings", "Settings could not be saved.")

    def show_diagnostics(self) -> None:
        if self.diagnostics is None:
            self.diagnostics = FoundationWindow()
            self.diagnostics.setParent(self, Qt.WindowType.Window)
        self.diagnostics.refresh()
        self.diagnostics.show()
        self.diagnostics.raise_()

    def show_help(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Offline help")
        dialog.resize(680, 450)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit(HELP)
        text.setReadOnly(True)
        layout.addWidget(text)
        button = QPushButton("Close")
        button.clicked.connect(dialog.accept)
        layout.addWidget(button)
        dialog.exec()
