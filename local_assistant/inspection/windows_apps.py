"""Read Windows shortcut and executable metadata without opening applications."""

import os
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
