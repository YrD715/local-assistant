"""Session workspace with honest no-model behavior and local persistence."""

import os
import sqlite3

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QTextCursor
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStyle,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from local_assistant.core.paths import AppPaths
from local_assistant.core.settings import Settings, save_settings
from local_assistant.core.store import MAX_HISTORY, MAX_QUESTION, Session, SessionStore
from local_assistant.core.support import event
from local_assistant.core.targets import TargetRequest
from local_assistant.inference.engine import LocalEngine
from local_assistant.ui.foundation import FoundationWindow
from local_assistant.ui.integration_dialog import IntegrationDialog
from local_assistant.ui.settings_dialog import SettingsDialog
from local_assistant.ui.support_dialog import SupportDialog
from local_assistant.windows.hotkey import Hotkey

HELP = """Local Assistant — offline help

• Open a file or folder using the buttons, drag it into the window, or start
  run.bat --target "C:\\path\\to\\file". Selected paths are recorded as context;
  they are not opened, executed, or analyzed at this stage.
• Saved sessions and questions survive restarts. A private session keeps
  questions and selected paths in memory only; closing its tab discards them.
• Settings lets you choose a GGUF and prepare CPU/GPU and context preferences.
  Use Load model and Ask to generate local answers. Test vision before attaching\n  an image for a single question. Other selected files are not read yet.
• Diagnostics checks Python, Qt, SQLite and llama-server on PATH. Support report
  collects local error codes and traceback locations. Review it before sharing.
• Data is stored under your Windows local application data folder. SQLite is
  not encrypted. Removing a saved session deletes its active database records,
  but is not a guarantee of forensic erasure or removal from backups.
• The assistant will teach and explain, never perform automated repairs.
• Use Windows integration to install or remove your own Explorer entries and
  desktop/Start menu shortcuts. On Windows 11 look under Show more options.
  Right-click a single item, or drag several items into the workspace.
• The global hotkey (default Ctrl+Alt+A) selects the foreground executable when
  available while the assistant is running. Hide to tray keeps it running.
• Shortcut resolution, detailed application inspection, web research and indexing
  are later phases.
"""


class SessionPage(QWidget):
    def __init__(self, session: Session, store: SessionStore, changed) -> None:
        super().__init__()
        self.session = session
        self.store = store
        self.changed = changed
        self.private_questions: list[str] = []
        self.private_messages: list[tuple[str, str]] = []
        self.image_path = None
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
            + "Selected paths are labels only; file contents are not inspected yet."
        )
        status.setWordWrap(True)
        layout.addWidget(status)
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setAccessibleName("Recorded questions")
        layout.addWidget(self.history, 1)
        self.composer = QPlainTextEdit()
        self.composer.setPlaceholderText("Write a question…")
        self.composer.setAccessibleName("Question")
        self.composer.setMaximumHeight(120)
        layout.addWidget(self.composer)
        attachment = QHBoxLayout()
        self.image_label = QLabel("No image attached")
        self.image_label.setTextFormat(Qt.TextFormat.PlainText)
        attachment.addWidget(self.image_label, 1)
        attach = QPushButton("Attach image…")
        attach.clicked.connect(self.attach_image)
        attachment.addWidget(attach)
        clear = QPushButton("Remove image")
        clear.clicked.connect(self.clear_image)
        attachment.addWidget(clear)
        layout.addLayout(attachment)
        button = QPushButton("Keep question in memory" if session.private else "Save question")
        button.clicked.connect(self.save_question)
        layout.addWidget(button)
        self.refresh()

    def attach_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Attach an image for the next question", "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if path:
            self.image_path = path
            self.image_label.setText(os.path.basename(path) + " (next question only)")

    def clear_image(self):
        self.image_path = None
        self.image_label.setText("No image attached")

    def refresh(self) -> None:
        messages = self.messages()
        self.history.setPlainText(
            "\n\n".join(
                f"{'You' if role == 'user' else 'Assistant'}: {text}"
                for role, text in messages
            ) if messages else "No recorded questions."
        )
        self.history.moveCursor(QTextCursor.MoveOperation.End)

    def messages(self):
        return (
            self.private_messages if self.session.private else self.store.messages(self.session)
        )

    def record_answer(self, answer):
        if self.session.private:
            self.private_messages.append(("assistant", answer))
        else:
            self.store.add_answer(self.session, answer)
        self.refresh()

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
                self.private_messages.append(("user", text))
            else:
                self.store.add_question(self.session, text)
            self.composer.clear()
            self.refresh()
            if not self.session.private:
                self.changed()
        except (sqlite3.Error, ValueError) as exc:
            event("QUESTION_SAVE_FAILED", exc)
            QMessageBox.warning(self, "Save failed", "Question was not saved. Try again.")


class MainWindow(QMainWindow):
    def __init__(self, paths: AppPaths, settings: Settings, store: SessionStore) -> None:
        super().__init__()
        self.paths = paths
        self.settings = settings
        self.store = store
        self.engine = LocalEngine(self)
        self.active_page = None
        self.hotkey = None
        self.tray = None
        self.desktop_enabled = False
        self.engine.state_changed.connect(self.model_state)
        self.engine.delta.connect(self.stream_text)
        self.engine.answer.connect(self.finish_answer)
        self.engine.failed.connect(self.model_error)
        self.engine.probe_result.connect(self.show_probe_result)
        self.engine.vision_changed.connect(self.show_vision_status)
        self.setWindowTitle("Local Assistant")
        self.resize(1050, 680)
        self.setAcceptDrops(True)
        menu = self.menuBar().addMenu("Windows integration")
        self.integration_action = menu.addAction("Install / remove integration…")
        self.integration_action.triggered.connect(self.show_integration)
        self.integration_action.setEnabled(False)
        self.hide_action = menu.addAction("Hide to tray")
        self.hide_action.triggered.connect(self.hide_to_tray)
        self.hide_action.setEnabled(False)
        clipboard_action = menu.addAction("Ask about clipboard text (private)")
        clipboard_action.triggered.connect(self.ask_clipboard)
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
            ("Support report", self.show_support),
            ("Help", self.show_help),
        ):
            button = QPushButton(label)
            button.clicked.connect(action)
            top.addWidget(button)
        outer.addLayout(top)
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        outer.addWidget(self.banner)
        controls = QHBoxLayout()
        self.load_button = QPushButton("Load model")
        self.load_button.clicked.connect(self.load_model)
        controls.addWidget(self.load_button)
        self.cancel_button = QPushButton("Cancel answer")
        self.cancel_button.clicked.connect(self.engine.cancel_answer)
        controls.addWidget(self.cancel_button)
        self.stop_button = QPushButton("Unload / disconnect")
        self.stop_button.clicked.connect(self.engine.stop)
        controls.addWidget(self.stop_button)
        self.ask_button = QPushButton("Ask selected session")
        self.ask_button.clicked.connect(self.ask)
        controls.addWidget(self.ask_button)
        self.benchmark_button = QPushButton("Text benchmark")
        self.benchmark_button.clicked.connect(lambda: self.engine.probe())
        controls.addWidget(self.benchmark_button)
        self.vision_button = QPushButton("Test vision")
        self.vision_button.clicked.connect(lambda: self.engine.probe(vision=True))
        controls.addWidget(self.vision_button)
        self.json_button = QPushButton("Test JSON")
        self.json_button.clicked.connect(lambda: self.engine.probe(structured=True))
        controls.addWidget(self.json_button)
        self.model_status = QLabel("Model unloaded")
        controls.addWidget(self.model_status, 1)
        outer.addLayout(controls)
        self.vision_status = QLabel("Vision: not loaded")
        self.vision_status.setWordWrap(True)
        outer.addWidget(self.vision_status)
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
        self.model_state("unloaded")

    def initialize_desktop(self):
        """Call only for a normal profile, never from isolated smoke tests."""
        if self.desktop_enabled or os.name != "nt":
            return
        self.desktop_enabled = True
        self.integration_action.setEnabled(True)
        self.hotkey = Hotkey(self.receive_foreground)
        QApplication.instance().installNativeEventFilter(self.hotkey)
        self.configure_hotkey()
        if QSystemTrayIcon.isSystemTrayAvailable():
            icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
            self.setWindowIcon(icon)
            self.tray = QSystemTrayIcon(icon, self)
            self.tray.setToolTip("Local Assistant")
            menu = QMenu(self)
            menu.addAction("Open Local Assistant", self.focus_workspace)
            menu.addAction("Quit Local Assistant", self.quit_from_tray)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self.tray_activated)
            self.tray.show()
            self.hide_action.setEnabled(True)

    def configure_hotkey(self):
        if self.hotkey is not None:
            try:
                message = self.hotkey.configure(self.settings)
            except OSError as exc:
                event("HOTKEY_SETUP_FAILED", exc)
                message = "Global hotkey unavailable; see Support report."
            self.statusBar().showMessage(message)

    def shutdown_desktop(self):
        if self.hotkey is not None:
            self.hotkey.unregister()
            QApplication.instance().removeNativeEventFilter(self.hotkey)
            self.hotkey = None
        if self.tray is not None:
            self.tray.hide()

    def focus_workspace(self):
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        if not self.isActiveWindow():
            QApplication.alert(self, 2500)

    def receive_foreground(self, path):
        if path:
            try:
                request = TargetRequest.from_cli([path])
                request.encode()
                self.receive(request)
                return
            except (ValueError, OSError, sqlite3.Error) as exc:
                event("FOREGROUND_TARGET_FAILED", exc)
        self.focus_workspace()
        self.statusBar().showMessage(
            "No accessible foreground executable; select a file or folder manually.", 8000
        )

    def show_integration(self):
        if self.desktop_enabled:
            IntegrationDialog(self.paths.root, self).exec()

    def tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.focus_workspace()

    def hide_to_tray(self):
        if self.tray is not None and self.tray.isVisible():
            self.hide()

    def quit_from_tray(self):
        self.close()
        QApplication.instance().quit()

    def ask_clipboard(self):
        text = QApplication.clipboard().text()
        if not text.strip() or len(text) > MAX_QUESTION:
            QMessageBox.information(self, "Clipboard", "No text or text exceeds 16,000 characters.")
            return
        self.receive(TargetRequest(private=True), focus=False)
        self.tabs.currentWidget().composer.setPlainText(text)
        self.focus_workspace()
        self.statusBar().showMessage("Clipboard copied to a private draft; review before asking.", 8000)

    def load_model(self):
        key = ""
        if self.settings.connection_mode == "existing-local":
            key, ok = QInputDialog.getText(
                self, "Connect to existing local server",
                f"Connect to 127.0.0.1:{self.settings.external_port}. "
                "Use only a trusted server. Enter its API key (blank if none).",
                QLineEdit.EchoMode.Password
            )
            if not ok:
                return
        self.engine.load(self.settings, key)

    def model_state(self, state):
        self.model_status.setText("Model: " + state)
        self.load_button.setEnabled(state == "unloaded")
        self.ask_button.setEnabled(state == "ready")
        self.benchmark_button.setEnabled(state == "ready")
        self.vision_button.setEnabled(state == "ready" and self.engine.projector_selected)
        self.stop_button.setEnabled(state != "unloaded")
        self.cancel_button.setEnabled(state in ("generating", "testing"))
        self.json_button.setEnabled(state == "ready")
        if state in ("ready", "unloaded") and self.active_page is not None:
            self.active_page.refresh()
            self.active_page = None

    def show_vision_status(self, status):
        self.vision_status.setText("Vision: " + status)

    def show_probe_result(self, result):
        QMessageBox.information(self, "Model test", result)

    def ask(self):
        page = self.tabs.currentWidget()
        if page is None:
            self.receive(TargetRequest(), focus=False)
            page = self.tabs.currentWidget()
        question = page.composer.toPlainText().strip()
        if not question or len(question) > MAX_QUESTION:
            QMessageBox.warning(self, "Question", "Enter a question first.")
            return
        if page.session.private and len(page.private_questions) >= MAX_HISTORY:
            QMessageBox.warning(self, "Question", "Private session question limit reached.")
            return
        if self.engine.state != "ready" or self.engine.busy():
            QMessageBox.warning(self, "Model", "Model is not idle. Retry when ready.")
            return
        if page.image_path and self.engine.vision != "vision test passed":
            QMessageBox.warning(self, "Vision", "Run a successful vision test first.")
            return
        history = list(page.messages())
        image_path = page.image_path
        # Record before sending; errors do not erase the user's question.
        page.save_question()
        if page.composer.toPlainText():
            return
        self.active_page = page
        if not self.engine.generate(question, history, image_path):
            self.active_page = None
            return
        page.clear_image()
        page.history.appendPlainText("\nAssistant: ")

    def stream_text(self, text):
        if self.active_page is not None:
            editor = self.active_page.history
            editor.moveCursor(QTextCursor.MoveOperation.End)
            editor.insertPlainText(text)
            editor.ensureCursorVisible()

    def finish_answer(self, answer):
        if self.active_page is None:
            return
        try:
            self.active_page.record_answer(answer)
        except (sqlite3.Error, ValueError) as exc:
            event("ANSWER_SAVE_FAILED", exc)
            QMessageBox.warning(self, "Save failed", "Answer could not be saved.")
        self.active_page = None

    def model_error(self, message):
        self.model_status.setText(message)
        QMessageBox.warning(self, "Local model", message)

    def show_support(self):
        SupportDialog(self.paths.root, self).exec()

    def closeEvent(self, event):
        self.shutdown_desktop()
        self.engine.close()
        super().closeEvent(event)

    def apply_settings(self) -> None:
        font = QFont(QApplication.font())
        font.setPointSize(self.settings.text_size)
        self.setFont(font)
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.settings.always_on_top)
        if visible:
            self.show()
        model = ("Existing local server" if self.settings.connection_mode == "existing-local"
                 else "GGUF selected" if self.settings.model_path else "No GGUF selected")
        self.banner.setText(
            f"{model} · {self.settings.hardware.upper()} preference · "
            f"{self.settings.context_size:,} context tokens · Local inference"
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
            self.focus_workspace()

    def open_saved(self, item: QListWidgetItem) -> None:
        session = self.store.get(item.data(Qt.ItemDataRole.UserRole))
        if session:
            self.open_session(session)

    def close_tab(self, index: int) -> None:
        page = self.tabs.widget(index)
        if page is self.active_page:
            self.active_page = None
            self.engine.stop()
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
                if updated != self.settings and self.engine.state != "unloaded":
                    self.engine.stop()
                self.settings = updated
                self.apply_settings()
                self.configure_hotkey()
            except (ValueError, OSError) as exc:
                event("SETTINGS_SAVE_FAILED", exc)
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
