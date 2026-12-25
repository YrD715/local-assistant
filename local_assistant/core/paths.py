"""App-owned paths. No inspection of the user's selected files."""

from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QStandardPaths


@dataclass(frozen=True)
class AppPaths:
    root: Path

    @classmethod
    def default(cls) -> "AppPaths":
        # GenericDataLocation is LocalAppData on Windows.
        location = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.GenericDataLocation
        )
        if not location:
            raise OSError("Windows local application data location is unavailable")
        return cls(Path(location) / "LocalAssistant")

    def prepare(self) -> None:
        for folder in (self.root, self.root / "data", self.root / "logs",
                       self.root / "backups", self.root / "cache"):
            folder.mkdir(parents=True, exist_ok=True)

    @property
    def settings(self) -> Path:
        return self.root / "settings.json"

    @property
    def database(self) -> Path:
        return self.root / "data" / "knowledge.db"
