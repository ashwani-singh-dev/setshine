"""Where Setshine keeps its files.

Everything lives under one directory so it is easy to inspect and delete:
``~/Library/Application Support/Setshine`` by default, or ``$SETSHINE_HOME``
(used by tests and for portable setups).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from setshine import APP_NAME


@dataclass(frozen=True)
class AppPaths:
    root: Path

    @classmethod
    def default(cls) -> AppPaths:
        override = os.environ.get("SETSHINE_HOME")
        if override:
            return cls(Path(override).expanduser().resolve())
        return cls(Path.home() / "Library" / "Application Support" / APP_NAME)

    @property
    def settings_file(self) -> Path:
        return self.root / "settings.json"

    @property
    def database_file(self) -> Path:
        return self.root / "setshine.db"

    @property
    def models_dir(self) -> Path:
        return self.root / "models"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    @property
    def tmp_dir(self) -> Path:
        """Short-lived audio files for speech engines; emptied on startup."""
        return self.root / "tmp"

    def ensure(self) -> None:
        """Create the directories with owner-only permissions."""
        for path in (self.root, self.models_dir, self.logs_dir, self.tmp_dir):
            path.mkdir(parents=True, exist_ok=True)
            path.chmod(0o700)

    def clear_tmp(self) -> None:
        if not self.tmp_dir.exists():
            return
        for child in self.tmp_dir.iterdir():
            if child.is_file() or child.is_symlink():
                child.unlink(missing_ok=True)
