"""Structured logging with secret redaction.

Logs are key=value lines in the app's ``logs`` directory, rotated by size.
Conversation text is never logged: call sites log lengths, ids and timings.
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

from setshine.security.redaction import redact


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def configure_logging(level: str, logs_dir: Path | None, *, console: bool = False) -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    root.setLevel(level)
    fmt = RedactingFormatter(
        "ts=%(asctime)s level=%(levelname)s logger=%(name)s msg=%(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    if logs_dir is not None:
        logs_dir.mkdir(parents=True, exist_ok=True)
        path = logs_dir / "setshine.log"
        file_handler = logging.handlers.RotatingFileHandler(
            path, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)
        path.chmod(0o600)
    if console:
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(fmt)
        root.addHandler(stream)
    # Third-party libraries can log request bodies or headers at DEBUG.
    for noisy in (
        "httpx",
        "httpcore",
        "openai",
        "anthropic",
        "google_genai",
        "urllib3",
        "pywebview",
    ):
        logging.getLogger(noisy).setLevel(logging.WARNING)
