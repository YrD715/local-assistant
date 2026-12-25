from local_assistant.core import diagnostics


def test_fts5():
    assert diagnostics.check_fts5()


def test_missing_server_does_not_prevent_readiness(monkeypatch):
    monkeypatch.setattr(diagnostics.shutil, "which", lambda _: None)
    report = diagnostics.collect_diagnostics()
    assert report["llama_server_on_path"] is False
    assert report["runtime_ready"] == (
        report["python_supported"]
        and report["qt_version"] is not None
        and report["sqlite_fts5"]
    )


def test_server_is_only_discovered(monkeypatch):
    monkeypatch.setattr(diagnostics.shutil, "which", lambda _: "fake-server.exe")
    assert diagnostics.collect_diagnostics()["llama_server_on_path"] is True


def test_missing_qt_is_reported(monkeypatch):
    def fail(_):
        raise ImportError("test missing Qt")

    monkeypatch.setattr(diagnostics, "import_module", fail)
    report = diagnostics.collect_diagnostics()
    assert report["qt_version"] is None
    assert report["runtime_ready"] is False
    assert "test missing Qt" in report["qt_error"]
