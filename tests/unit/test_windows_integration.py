import os
import sys
import uuid
from pathlib import Path

import pytest

from local_assistant.core.settings import Settings
from local_assistant.windows.integration import Launcher, Registry, Shortcuts, verb_plan


def test_verb_plan_quotes_paths():
    launcher = Launcher(Path(r"C:\Program Files\LocalAssistant.exe"))
    verbs = verb_plan(launcher, Path(r"C:\Users\Test User\Desktop"))
    assert len(verbs) == 4
    assert verbs[0].command.startswith('"C:\\Program Files\\LocalAssistant.exe"')
    assert verbs[0].command.endswith('--target "%1"')
    assert verbs[1].command.endswith('--target "%1\\."')
    assert verbs[2].command.endswith('--target "%V\\."')
    assert verbs[0].single_selection
    assert not verbs[2].single_selection
    assert "cmd.exe" not in verbs[0].command


def test_development_launcher_and_percent_guard():
    launcher = Launcher(Path(r"C:\repo\.venv\Scripts\pythonw.exe"),
                        (r"C:\my repo\launch_local_assistant.py",))
    assert '"C:\\my repo\\launch_local_assistant.py"' in launcher.command
    with pytest.raises(ValueError):
        verb_plan(Launcher(Path(r"C:\bad%1\app.exe")), Path(r"C:\Desktop"))


def test_hotkey_validation():
    assert Settings().hotkey_key == "A"
    assert Settings(hotkey_modifier="Ctrl+Shift", hotkey_key="J").hotkey_enabled
    with pytest.raises(ValueError):
        Settings(hotkey_key="F12")
    with pytest.raises(ValueError):
        Settings(hotkey_modifier="Win")


@pytest.mark.skipif(os.name != "nt", reason="Windows registry")
def test_registry_isolated_namespace(tmp_path):
    import winreg

    base = r"Software\LocalAssistantTests-" + uuid.uuid4().hex
    reg = Registry(base)
    verb = verb_plan(Launcher(tmp_path / "LocalAssistant.exe"), tmp_path)[0]

    def cleanup(key):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                children = [winreg.EnumKey(handle, i)
                            for i in range(winreg.QueryInfoKey(handle)[0])]
        except FileNotFoundError:
            return
        for child in children:
            cleanup(key + "\\" + child)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)

    try:
        assert reg.inspect(verb) == "absent"
        reg.install(verb)
        assert reg.inspect(verb) == "owned"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base + "\\" + verb.key + r"\command") as key:
            assert winreg.QueryValueEx(key, "")[0] == verb.command
        reg.install(verb)
        assert reg.remove(verb)
        assert reg.inspect(verb) == "absent"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + "\\" + verb.key) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "Unrelated entry")
        assert reg.inspect(verb) == "conflict"
        assert not reg.remove(verb)
        with pytest.raises(OSError):
            reg.install(verb)
    finally:
        cleanup(base)


@pytest.mark.skipif(os.name != "nt", reason="Windows COM")
def test_shortcut_in_temporary_directory(tmp_path):
    import pythoncom

    pythoncom.CoInitialize()
    try:
        shortcuts = Shortcuts()
        link = tmp_path / "Local Assistant.lnk"
        launcher = Launcher(Path(sys.executable), ("--version",))
        shortcuts.install(link, launcher)
        assert shortcuts.inspect(link) == "owned"
        loaded = shortcuts.shell.CreateShortcut(str(link))
        assert loaded.Arguments == "--version"
        assert shortcuts.remove(link)
        assert not link.exists()
        other = shortcuts.shell.CreateShortcut(str(link))
        other.TargetPath = sys.executable
        other.Description = "Other application"
        other.Save()
        assert not shortcuts.remove(link)
        with pytest.raises(OSError):
            shortcuts.install(link, launcher)
    finally:
        pythoncom.CoUninitialize()
