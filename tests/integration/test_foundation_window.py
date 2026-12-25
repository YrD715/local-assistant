import json

from local_assistant.ui.foundation import FoundationWindow


def test_window_reports_runtime(qtbot):
    window = FoundationWindow()
    qtbot.addWidget(window)
    window.show()
    report = json.loads(window.details.toPlainText())
    assert "sqlite_fts5" in report
    assert "Development foundation" in window.windowTitle()
    window.refresh()
    assert "runtime_ready" in json.loads(window.details.toPlainText())
