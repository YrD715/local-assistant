import json

from local_assistant import bootstrap


def test_doctor_success(monkeypatch, capsys):
    monkeypatch.setattr(bootstrap, "collect_diagnostics", lambda: {"runtime_ready": True})
    assert bootstrap.main(["--doctor"]) == 0
    assert json.loads(capsys.readouterr().out)["runtime_ready"] is True


def test_doctor_failure(monkeypatch, capsys):
    monkeypatch.setattr(bootstrap, "collect_diagnostics", lambda: {"runtime_ready": False})
    assert bootstrap.main(["--doctor"]) == 1
    assert json.loads(capsys.readouterr().out)["runtime_ready"] is False
