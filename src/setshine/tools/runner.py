"""The only way tools start processes.

Commands are argument arrays (never a shell string), the program must be one
of a few absolute paths, the environment is minimal, and every run has a
timeout after which the process is killed.
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass

from setshine.core.errors import ToolExecutionFailed, ToolTimeout

ALLOWED_PROGRAMS = frozenset(
    {
        "/usr/bin/open",
        "/usr/bin/osascript",
        "/usr/bin/shortcuts",
        "/usr/sbin/networksetup",  # Wi-Fi power only (see tools/macos/controls.py)
        "/usr/sbin/ipconfig",  # read-only: is Wi-Fi connected
    }
)
MAX_OUTPUT = 64_000
_ENV = {"PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"}


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


async def run_command(argv: list[str], *, timeout_s: float) -> CommandResult:
    if not argv or argv[0] not in ALLOWED_PROGRAMS:
        raise ToolExecutionFailed(
            "Setshine refused to run that.", reason="The program isn't on the allowed list."
        )
    if any(not isinstance(a, str) or "\x00" in a for a in argv):
        raise ToolExecutionFailed("Setshine refused to run that.", reason="Invalid argument.")
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_ENV,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout_s)
    except TimeoutError as exc:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        await proc.wait()
        raise ToolTimeout(
            "The action took too long and was stopped.",
            reason=f"No result within {timeout_s:.0f} seconds.",
        ) from exc
    except asyncio.CancelledError:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        await proc.wait()
        raise
    return CommandResult(
        proc.returncode or 0,
        out[:MAX_OUTPUT].decode("utf-8", "replace"),
        err[:MAX_OUTPUT].decode("utf-8", "replace"),
    )
