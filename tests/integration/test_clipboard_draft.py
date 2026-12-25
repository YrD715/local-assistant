from PyQt6.QtWidgets import QApplication

from local_assistant.core.paths import AppPaths
from local_assistant.core.settings import Settings
from local_assistant.core.store import SessionStore
from local_assistant.ui.main_window import MainWindow


def test_clipboard_draft_is_private(qtbot, tmp_path):
    paths = AppPaths(tmp_path)
    paths.prepare()
    store = SessionStore(paths.database)
    window = MainWindow(paths, Settings(), store)
    qtbot.addWidget(window)
    clipboard = QApplication.clipboard()
    previous = clipboard.mimeData()
    # Use synthetic text only; CI clipboard is not a real user's data.
    old_text = clipboard.text() if previous is not None else ""
    try:
        clipboard.setText("Synthetic clipboard question")
        window.ask_clipboard()
        page = window.tabs.currentWidget()
        assert page.session.private
        assert page.composer.toPlainText() == "Synthetic clipboard question"
        assert store.recent() == []
    finally:
        clipboard.setText(old_text)
        window.close()
        store.close()
