"""Command-line entry points.

``setshine``          open the app window (default)
``setshine chat``     text conversation in the terminal
``setshine voice``    voice conversation in the terminal (diagnostics)
``setshine doctor``   check the environment and report what works
``setshine version``  print the version
"""

from __future__ import annotations

import time

# Taken as early as possible so "App startup" covers imports and window creation.
PROCESS_START = time.monotonic()

import argparse  # noqa: E402
import asyncio  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from typing import Any  # noqa: E402

from setshine import __version__  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="setshine", description="Setshine AI companion")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("app", help="open the Setshine window (default)")
    sub.add_parser("chat", help="talk to Setshine by text in this terminal")
    voice = sub.add_parser("voice", help="talk to Setshine by voice in this terminal")
    voice.add_argument("--hands-free", action="store_true", help="listen continuously")
    doctor = sub.add_parser("doctor", help="check models, audio and permissions")
    doctor.add_argument("--json", action="store_true")
    sub.add_parser("version")
    parser.add_argument("--debug", action="store_true", help="log to the terminal")
    args = parser.parse_args(argv)

    command = args.command or "app"
    if command == "version":
        print(f"Setshine {__version__}")
        return 0
    if command == "doctor":
        from setshine.observability.diagnostics import run_doctor

        return asyncio.run(run_doctor(as_json=args.json))
    if command == "chat":
        return asyncio.run(_chat(debug=args.debug))
    if command == "voice":
        return asyncio.run(_voice(hands_free=args.hands_free, debug=args.debug))
    from setshine.ui.app import exit_after_window_closed, run_app

    exit_after_window_closed(run_app(debug=args.debug))
    return 0


def _printer() -> Any:
    def on_event(event: Any) -> None:
        t, p = event.type, event.payload
        if t == "assistant_delta":
            sys.stdout.write(p["text"])
            sys.stdout.flush()
        elif t == "state" and p.get("detail"):
            sys.stderr.write(f"\n\033[2m[{p['state']}] {p['detail']}\033[0m\n")
        elif t == "transcript" and p.get("final") and p.get("text"):
            sys.stdout.write(f"\n\033[1myou\033[0m: {p['text']}\n")
        elif t == "error":
            sys.stderr.write(
                f"\n\033[31m{p['title']}\033[0m {p.get('reason') or ''} {p.get('action') or ''}\n"
            )
        elif t == "notice":
            sys.stderr.write(f"\n\033[33m{p['text']}\033[0m\n")
        elif t == "tool_activity":
            sys.stderr.write(
                f"\n\033[36m[tool] {p['action']} {p.get('target') or ''}: {p['status']}\033[0m\n"
            )
        elif t == "turn_done":
            sys.stdout.write("\n")

    return on_event


async def _chat(*, debug: bool) -> int:
    from setshine.bootstrap import build

    c = build(console_log=debug)
    await c.start()
    done = asyncio.Event()

    def on_event(event: Any) -> None:
        _printer()(event)
        if event.type == "turn_done":
            done.set()
        if event.type == "approval_request":
            p = event.payload
            sys.stdout.write(f"\nSetshine wants to: {p['action']} — {p['target']}. Allow? [y/N] ")
            sys.stdout.flush()
            pending["id"] = p["id"]

    pending: dict[str, str] = {}
    c.bus.subscribe(on_event)
    print(f"Setshine {__version__} — model {c.settings.get().llm.model}. Type /quit to exit.\n")
    try:
        while True:
            line = await asyncio.to_thread(input, "› ")
            if pending.get("id"):
                c.assistant.respond_confirmation(
                    pending.pop("id"), line.strip().lower() == "y", False
                )
                continue
            if line.strip() in ("/quit", "/exit"):
                break
            if not line.strip():
                continue
            done.clear()
            await c.assistant.submit_text(line)
            while not done.is_set():
                if pending.get("id"):
                    answer = await asyncio.to_thread(input, "")
                    c.assistant.respond_confirmation(
                        pending.pop("id"), answer.strip().lower() == "y", False
                    )
                await asyncio.sleep(0.05)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        await c.shutdown()
    return 0


async def _voice(*, hands_free: bool, debug: bool) -> int:
    from setshine.bootstrap import build

    c = build(console_log=debug)
    if hands_free:
        await c.settings.update({"voice": {"talk_mode": "hands_free"}})
    await c.start()
    c.bus.subscribe(_printer())
    print(f"Setshine {__version__} voice — {c.settings.get().llm.model}.")
    if hands_free:
        print("Hands-free: just talk. Talk over Setshine to interrupt. Ctrl+C to quit.")
    else:
        print(
            "Press Enter to start talking, Enter again to send. Enter while Setshine speaks interrupts. Ctrl+C to quit."
        )
    try:
        while True:
            await asyncio.to_thread(input, "")
            if hands_free:
                continue
            await c.assistant.ptt_press()
            await asyncio.to_thread(input, "")
            await c.assistant.ptt_release()
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        if hands_free:
            await c.settings.update({"voice": {"talk_mode": "push_to_talk"}})
        await c.shutdown()
    return 0


def _dump(data: Any) -> str:
    return json.dumps(data, indent=2, default=str)
