from local_assistant.core.paths import AppPaths
from local_assistant.core.settings import Settings
from local_assistant.core.store import SessionStore
from local_assistant.core.targets import TargetRequest
from local_assistant.ui.main_window import MainWindow


def test_workspace_and_private_session(qtbot, tmp_path):
    paths = AppPaths(tmp_path)
    paths.prepare()
    store = SessionStore(paths.database)
    window = MainWindow(paths, Settings(), store)
    qtbot.addWidget(window)
    window.show()
    request = TargetRequest.from_cli([str(tmp_path / "example.txt")])
    window.receive(request, focus=False)
    page = window.tabs.currentWidget()
    page.composer.setPlainText("Saved question")
    page.save_question()
    window.receive(request, focus=False)
    assert window.tabs.count() == 1
    assert "Saved question" in page.history.toPlainText()
    window.receive(TargetRequest(private=True), focus=False)
    private = window.tabs.currentWidget()
    private.composer.setPlainText("Private question")
    private.save_question()
    assert "Private question" in private.history.toPlainText()
    assert len(store.recent()) == 1
    assert store.questions(page.session) == ["Saved question"]
    window.close_tab(window.tabs.currentIndex())
    assert window.tabs.count() == 1
    window.close()
    store.close()
