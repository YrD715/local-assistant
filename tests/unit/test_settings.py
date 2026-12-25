import pytest

from local_assistant.core.settings import Settings, load_settings, save_settings


def test_defaults_and_round_trip(tmp_path):
    path = tmp_path / "settings.json"
    assert load_settings(path) == Settings()
    updated = Settings(model_path="example.gguf", context_size=8192, hardware="gpu")
    save_settings(path, updated)
    assert load_settings(path) == updated
    assert list(tmp_path.iterdir()) == [path]


def test_invalid_settings_preserved(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"context_size": true}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(path)
    assert path.read_text(encoding="utf-8") == '{"context_size": true}'


def test_unknown_settings_rejected(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"execute_commands": true}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(path)
