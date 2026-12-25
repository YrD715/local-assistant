"""Explicit, per-user installation of Local Assistant's own shell entries.

No shell commands are executed. Explorer launches the registered executable directly.
Do not use this module to modify any other application's registrations.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

OWNER = "YrD715.LocalAssistant.integration.v1"
VERB = "LocalAssistant.Context"
CLASSES = r"Software\Classes"
LINK_NAME = "Local Assistant.lnk"


@dataclass(frozen=True)
class Launcher:
    executable: Path
    arguments: tuple[str, ...] = ()

    @property
    def command(self) -> str:
        # Percent signs are Explorer substitution syntax in a static verb.
        if any("%" in part for part in (str(self.executable), *self.arguments)):
            raise ValueError("Install from a path without percent signs.")
        return subprocess.list2cmdline([str(self.executable), *self.arguments])


@dataclass(frozen=True)
class Verb:
    key: str
    command: str
    single_selection: bool


def verb_plan(launcher: Launcher, desktop: Path) -> tuple[Verb, ...]:
    prefix = launcher.command
    if "%" in str(desktop):
        raise ValueError("Desktop path contains unsupported percent signs.")
    # Directory arguments append . so a root's final backslash cannot escape a quote.
    return (
        Verb(r"*\shell" + "\\" + VERB, prefix + ' --target "%1"', True),
        Verb(r"Directory\shell" + "\\" + VERB, prefix + ' --target "%1\\."', True),
        Verb(r"Directory\Background\shell" + "\\" + VERB, prefix + ' --target "%V\\."', False),
        Verb(r"DesktopBackground\Shell" + "\\" + VERB,
             prefix + " --target " + subprocess.list2cmdline([str(desktop / ".") + "\\."]),
             False),
    )


def _digest(path: Path) -> bytes:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").digest()


def stable_launcher(root: Path) -> Launcher:
    if not getattr(sys, "frozen", False):
        script = Path(__file__).resolve().parents[2] / "launch_local_assistant.py"
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        if not script.is_file() or not pythonw.is_file():
            raise OSError("Development launcher is missing. Run setup.bat.")
        return Launcher(pythonw, (str(script),))
    source = Path(sys.executable).resolve()
    target = root / "LocalAssistant.exe"
    if target.exists():
        if target.is_symlink() or not target.is_file():
            raise OSError("Installed executable path is occupied.")
        if source == target.resolve() or _digest(source) == _digest(target):
            return Launcher(target)
        raise OSError("A different executable already exists. Update replacement is not supported yet.")
    root.mkdir(parents=True, exist_ok=True)
    # On Windows rename does not replace an existing file. Never overwrite an installed build.
    fd, name = tempfile.mkstemp(prefix="la-install-", suffix=".tmp", dir=root)
    os.close(fd)
    temp = Path(name)
    try:
        shutil.copyfile(source, temp)
        if _digest(temp) != _digest(source):
            raise OSError("Installed copy failed integrity check.")
        temp.rename(target)
    finally:
        temp.unlink(missing_ok=True)
    return Launcher(target)


class Registry:
    """Read/write only known Local Assistant verb keys in HKCU."""
    def __init__(self, base: str = CLASSES):
        import winreg

        self.reg = winreg
        self.base = base

    def _path(self, key: str) -> str:
        return self.base + "\\" + key

    def inspect(self, verb: Verb) -> str:
        r = self.reg
        try:
            handle = r.OpenKey(r.HKEY_CURRENT_USER, self._path(verb.key))
        except FileNotFoundError:
            return "absent"
        with handle:
            try:
                owner, _ = r.QueryValueEx(handle, "LocalAssistantOwner")
            except FileNotFoundError:
                return "conflict"
            if owner != OWNER:
                return "conflict"
            subkeys, values, _ = r.QueryInfoKey(handle)
            names = {r.EnumValue(handle, i)[0] for i in range(values)}
            if names - {"", "LocalAssistantOwner", "MultiSelectModel"}:
                return "conflict"
            children = {r.EnumKey(handle, i).lower() for i in range(subkeys)}
            if children - {"command"}:
                return "conflict"
            if "command" in children:
                with r.OpenKey(handle, "command") as command:
                    count, vals, _ = r.QueryInfoKey(command)
                    if count or any(r.EnumValue(command, i)[0] != "" for i in range(vals)):
                        return "conflict"
        return "owned"

    def install(self, verb: Verb) -> None:
        if self.inspect(verb) == "conflict":
            raise OSError("A context menu entry belongs to another application.")
        r = self.reg
        with r.CreateKey(r.HKEY_CURRENT_USER, self._path(verb.key)) as key:
            r.SetValueEx(key, "LocalAssistantOwner", 0, r.REG_SZ, OWNER)
            r.SetValueEx(key, "", 0, r.REG_SZ, "Local Assistant")
            if verb.single_selection:
                r.SetValueEx(key, "MultiSelectModel", 0, r.REG_SZ, "Single")
            with r.CreateKey(key, "command") as command:
                r.SetValueEx(command, "", 0, r.REG_SZ, verb.command)

    def remove(self, verb: Verb) -> bool:
        state = self.inspect(verb)
        if state == "absent":
            return True
        if state != "owned":
            return False
        r = self.reg
        try:
            r.DeleteKey(r.HKEY_CURRENT_USER, self._path(verb.key) + r"\command")
        except FileNotFoundError:
            pass
        r.DeleteKey(r.HKEY_CURRENT_USER, self._path(verb.key))
        return True


class Shortcuts:
    """WScript Shell is used only to create/read Local Assistant's own .lnk files."""
    def __init__(self):
        from win32com.client import Dispatch

        self.shell = Dispatch("WScript.Shell")
        self.desktop = Path(str(self.shell.SpecialFolders("Desktop")))
        self.programs = Path(str(self.shell.SpecialFolders("Programs")))
        if not self.desktop.is_absolute() or not self.programs.is_absolute():
            raise OSError("Windows user shortcut folders are unavailable.")

    @property
    def paths(self) -> tuple[Path, ...]:
        return tuple(dict.fromkeys((self.desktop / LINK_NAME, self.programs / LINK_NAME)))

    def inspect(self, path: Path) -> str:
        if not path.exists():
            return "absent"
        if path.is_symlink() or not path.is_file():
            return "conflict"
        shortcut = self.shell.CreateShortcut(str(path))
        return "owned" if shortcut.Description == OWNER else "conflict"

    def install(self, path: Path, launcher: Launcher) -> None:
        if self.inspect(path) == "conflict":
            raise OSError("An existing shortcut is not owned by Local Assistant.")
        link = self.shell.CreateShortcut(str(path))
        link.TargetPath = str(launcher.executable)
        link.Arguments = subprocess.list2cmdline(list(launcher.arguments))
        link.WorkingDirectory = str(launcher.executable.parent)
        link.Description = OWNER
        link.IconLocation = str(launcher.executable) + ",0"
        link.Save()

    def remove(self, path: Path) -> bool:
        state = self.inspect(path)
        if state == "absent":
            return True
        if state != "owned":
            return False
        path.unlink()
        return True


def _notify_shell():
    import ctypes

    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


def manage_integration(root: Path, install: bool) -> str:
    """Run only after explicit user consent, on a COM-initialized worker."""
    if os.name != "nt":
        raise OSError("Windows integration is only available on Windows.")
    import pythoncom

    pythoncom.CoInitialize()
    try:
        registry = Registry()
        shortcuts = Shortcuts()
        if install:
            launcher = stable_launcher(root)
        else:
            # Removal uses only known key names and ownership markers, not launcher paths.
            launcher = Launcher(root / "LocalAssistant.exe")
        verbs = verb_plan(launcher, shortcuts.desktop)
        if install:
            if any(registry.inspect(verb) == "conflict" for verb in verbs):
                raise OSError("A conflicting registry entry exists; no existing entries overwritten.")
            if any(shortcuts.inspect(path) == "conflict" for path in shortcuts.paths):
                raise OSError("A conflicting shortcut exists; no existing entries overwritten.")
            for verb in verbs:
                registry.install(verb)
            for path in shortcuts.paths:
                shortcuts.install(path, launcher)
            return "Installed or refreshed 4 context menu entries and user shortcuts."
        conflicts = sum(not registry.remove(verb) for verb in verbs)
        conflicts += sum(not shortcuts.remove(path) for path in shortcuts.paths)
        if conflicts:
            return "Removed owned integration. Conflicting entries were left untouched."
        return "Removed owned context menus and shortcuts. Executable and saved data retained."
    finally:
        _notify_shell()
        pythoncom.CoUninitialize()
