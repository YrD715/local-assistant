"""Conservative local path gate. Never follow links, remote drives or credential stores."""

import ctypes
import os
import re
import stat
from pathlib import Path

BLOCKED_NAMES = {
    ".ssh", ".gnupg", ".aws", ".azure", ".kube", ".git", "credentials",
    "credential", "passwords", "login data", "cookies", "web data",
    "sam", "security", "ntds.dit", "id_rsa", "id_ed25519", "local state",
}
BLOCKED_SUFFIXES = {".pem", ".key", ".pfx", ".p12", ".kdbx", ".rdp"}
SECRET_LINE = re.compile(
    r"(?i)(password|passwd|api[_ -]?key|access[_ -]?token|refresh[_ -]?token|"
    r"client[_ -]?secret|private[_ -]?key|authorization|cookie|secret|token)"
    r"[\w\"']*\s*[:=]"
)
TOKEN = re.compile(r"(?i)\b(?:sk-[a-z0-9_-]{16,}|gh[pousr]_[a-z0-9]{16,}|"
                   r"eyJ[a-z0-9_-]+\.[a-z0-9_-]+\.[a-z0-9_-]+)\b")


class ScopeError(ValueError):
    pass


def sensitive(path: Path) -> bool:
    return any(
        part.casefold() in BLOCKED_NAMES or part.casefold().startswith(".env")
        or Path(part).suffix.lower() in BLOCKED_SUFFIXES
        or any(word in part.casefold() for word in ("password", "credential", "secret", "token"))
        for part in path.parts
    )


def local_path(raw: str | Path) -> Path:
    text = str(raw)
    if not text or any(ord(c) < 32 for c in text):
        raise ScopeError("Invalid path")
    if text.startswith(("\\\\", "//")):
        raise ScopeError("Network and device paths are not inspected")
    path = Path(os.path.abspath(text))
    if not Path(text).is_absolute() or sensitive(path):
        raise ScopeError("Relative or protected credential path")
    if os.name == "nt":
        if ":" in str(path)[2:] or not path.drive:
            raise ScopeError("Device or alternate data stream path")
        drive_type = ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(path.anchor))
        if drive_type not in (2, 3, 5, 6):
            raise ScopeError("Network or unavailable drive")
    # Check each component without following it, including directory junctions.
    for item in (*reversed(path.parents), path):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ScopeError("Symbolic links and reparse points are skipped")
    info = path.lstat()
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        raise ScopeError("Not a regular local file or directory")
    return path


def redact(text: str) -> str:
    lines = []
    for line in text.splitlines():
        if SECRET_LINE.search(line) or "PRIVATE KEY-----" in line:
            lines.append("[possible credential line omitted]")
        else:
            lines.append(TOKEN.sub("[possible token omitted]", line))
    return "\n".join(lines)
