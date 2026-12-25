"""Read Windows shortcut and executable metadata without opening applications."""

import ntpath
import os
import time
from pathlib import Path

from local_assistant.inspection.scope import local_path


def shortcut_target(path: Path) -> str | None:
    if os.name != "nt":
        return None
    import pythoncom
    from win32com.shell import shell

    pythoncom.CoInitialize()
    try:
        link = pythoncom.CoCreateInstance(
            shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink
        )
        persist = link.QueryInterface(pythoncom.IID_IPersistFile)
        persist.Load(str(path), 0)
        # Raw path only. Never call Resolve, GetArguments, ShellExecute or Save.
        target, _ = link.GetPath(4)
        return target or None
    finally:
        pythoncom.CoUninitialize()


def executable_info(path: Path) -> list[str]:
    if os.name != "nt":
        return []
    import win32api

    fields = ("ProductName", "FileDescription", "CompanyName", "ProductVersion", "FileVersion")
    result = []
    try:
        translations = win32api.GetFileVersionInfo(str(path), r"\VarFileInfo\Translation")
    except Exception:
        return result
    for language, codepage in translations[:8]:
        for field in fields:
            try:
                value = win32api.GetFileVersionInfo(
                    str(path), f"\\StringFileInfo\\{language:04x}{codepage:04x}\\{field}"
                )
            except Exception:
                continue
            if isinstance(value, str) and value.strip():
                result.append(f"{field}: {value.strip()[:256]}")
        if result:
            break
    return result


def local_documentation(path: Path) -> list[Path]:
    # Only obvious named docs in the executable's own directory, no recursion.
    results = []
    for name in ("README.md", "README.txt", "README", "HELP.txt", "MANUAL.txt",
                 "CHANGELOG.md", "CHANGELOG.txt"):
        try:
            candidate = local_path(path.parent / name)
            if candidate.is_file():
                results.append(candidate)
        except (OSError, ValueError):
            continue
    return results[:3]


def installation_match(executable: str, location: str) -> bool:
    """Lexical Windows containment; never execute or follow uninstall commands."""
    if not location or "%" in location or not ntpath.isabs(location):
        return False
    if location.startswith(("\\\\", "//")) or executable.startswith(("\\\\", "//")):
        return False
    root = ntpath.normcase(ntpath.normpath(location))
    target = ntpath.normcase(ntpath.normpath(executable))
    # Ignore drive roots and common catch-all directories.
    if len([part for part in root.split("\\") if part]) < 3:
        return False
    try:
        return ntpath.commonpath((target, root)) == root and target != root
    except ValueError:
        return False


def installed_app_info(path: Path) -> list[str]:
    """Match relevant uninstall metadata by install directory, not display name."""
    if os.name != "nt":
        return []
    import winreg

    key_name = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    deadline = time.monotonic() + 3
    visited = 0
    matches = []
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, key_name, 0, winreg.KEY_READ | view) as base:
                    count = winreg.QueryInfoKey(base)[0]
                    for index in range(min(count, 2000)):
                        if time.monotonic() > deadline or visited >= 4000:
                            break
                        visited += 1
                        try:
                            name = winreg.EnumKey(base, index)
                            with winreg.OpenKey(base, name) as item:
                                location, _ = winreg.QueryValueEx(item, "InstallLocation")
                                if not isinstance(location, str) or not installation_match(
                                    str(path), location
                                ):
                                    continue
                                fields = []
                                for key in ("DisplayName", "DisplayVersion", "Publisher"):
                                    try:
                                        value, _ = winreg.QueryValueEx(item, key)
                                        if isinstance(value, str) and value.strip():
                                            fields.append(f"{key}: {value.strip()[:256]}")
                                    except OSError:
                                        continue
                                if fields:
                                    matches.append((len(ntpath.normpath(location)), fields))
                        except OSError:
                            continue
            except OSError:
                continue
    if not matches:
        return []
    best = max(length for length, _ in matches)
    unique = {tuple(fields) for length, fields in matches if length == best}
    if len(unique) != 1:
        return ["Multiple installed-app registry records match; identity not confirmed."]
    return list(next(iter(unique)))
