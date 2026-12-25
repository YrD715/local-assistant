"""Read-only readiness checks. Never starts external processes or accesses the web."""

import platform
import shutil
import sqlite3
import struct
import sys
from importlib import import_module
from typing import Any

from local_assistant import __version__


def check_fts5() -> bool:
    """Test the actual SQLite connection instead of relying on compile flags."""
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE VIRTUAL TABLE probe USING fts5(content)")
        connection.execute("INSERT INTO probe(content) VALUES (?)", ("local assistant",))
        result = connection.execute(
            "SELECT count(*) FROM probe WHERE probe MATCH ?", ("assistant",)
        ).fetchone()
        return result == (1,)
    except sqlite3.Error:
        return False
    finally:
        connection.close()


def collect_diagnostics() -> dict[str, Any]:
    python_ok = sys.version_info[:2] == (3, 13) and struct.calcsize("P") == 8
    try:
        qt_core = import_module("PyQt6.QtCore")
        qt_version = qt_core.QT_VERSION_STR
        pyqt_version = qt_core.PYQT_VERSION_STR
        qt_error = None
    except (ImportError, OSError) as exc:
        qt_version = None
        pyqt_version = None
        qt_error = str(exc)
    fts5 = check_fts5()
    server = shutil.which("llama-server")
    return {
        "app_version": __version__,
        "python_version": platform.python_version(),
        "python_64bit": struct.calcsize("P") == 8,
        "python_supported": python_ok,
        "platform": platform.system(),
        "qt_version": qt_version,
        "pyqt_version": pyqt_version,
        "qt_error": qt_error,
        "sqlite_version": sqlite3.sqlite_version,
        "sqlite_fts5": fts5,
        "llama_server_on_path": server is not None,
        "runtime_ready": python_ok and qt_version is not None and fts5,
    }
