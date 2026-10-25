"""Run the browser page script in a real WebKit view against a test form.

    uv run python scripts/browser_page_check.py [--snapshot out.png]

This is the same JavaScript Setshine sends to Safari or a Chromium browser,
evaluated in WKWebView (Safari's engine), so it checks reading, clicking,
typing, choosing, ticking, scrolling and the refusals without needing your
browser's "Allow JavaScript from Apple Events" setting.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FORM = ROOT / "tests" / "fixtures" / "browser_form.html"
RESULTS: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{('  — ' + detail) if detail else ''}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", help="save a PNG of the page while the glow shows")
    opts = parser.parse_args()

    import webview

    from setshine.tools.browser.page_script import PAGE_JS
    from setshine.tools.browser.tools import render
    from setshine.ui.native import snapshot

    created = webview.create_window(
        "Setshine page check", html=FORM.read_text(), width=900, height=700
    )
    assert created is not None
    window = created

    def page(cmd: dict[str, Any]) -> dict[str, Any]:
        return json.loads(window.evaluate_js(PAGE_JS + "(" + json.dumps(cmd) + ")"))

    def log() -> str:
        return str(window.evaluate_js("document.getElementById('log').textContent"))

    def run() -> None:
        try:
            deadline = time.time() + 15
            while time.time() < deadline and not window.evaluate_js(
                "!!document.getElementById('log')"
            ):
                time.sleep(0.2)
            snap = page({"op": "snapshot", "max": 80})
            data = snap.get("data") or {}
            els = {e["name"]: e for e in data.get("elements", [])}
            record("snapshot works", snap.get("ok") is True, f"{len(els)} elements")
            record("title and url read", data.get("title") == "Checkout — Test Shop")
            record(
                "hidden and invisible elements left out",
                "Invisible" not in els and not any(e.get("name") == "x" for e in els.values()),
            )
            record(
                "password and card fields marked sensitive, values not read",
                els.get("Password", {}).get("sensitive") is True
                and els.get("Card number", {}).get("sensitive") is True
                and "value" not in els.get("Password", {}),
            )
            record("email field is a textbox", els.get("Email", {}).get("role") == "textbox")
            record(
                "dropdown lists its options",
                els.get("Country", {}).get("options") == ["Choose…", "India", "United States"],
            )
            record("off-screen button marked below", els.get("Load more", {}).get("below") is True)
            record(
                "badge text not in page text",
                "Setshine is working" not in data.get("text", ""),
            )
            view = render(data)
            record(
                "render produces a page view",
                "[" in view and "untrusted" in view,
                f"{len(view)} chars",
            )

            ref = {name: e["ref"] for name, e in els.items()}
            d = page({"op": "describe", "ref": ref["Place order"]})["data"]
            record(
                "describe: order button submits a form with secret fields",
                d["submits"] is True and d["formHasSensitive"] is True,
            )
            d = page({"op": "describe", "ref": ref["Search products"]})["data"]
            record("describe: search box form has no secret fields", d["formHasSensitive"] is False)

            r = page({"op": "type", "ref": ref["Email"], "text": 'a@b.co"; alert(1);//'})
            value = window.evaluate_js("document.getElementById('email').value")
            record(
                "type sets the value and fires input events",
                r.get("ok") is True and value == 'a@b.co"; alert(1);//' and "input:a@b.co" in log(),
            )
            r = page({"op": "type", "ref": ref["Password"], "text": "hunter2"})
            pw = window.evaluate_js("document.getElementById('pw').value")
            record(
                "type refuses password fields",
                r == {"ok": False, "error": "sensitive_field"} and pw == "",
            )
            r = page({"op": "type", "ref": ref["Card number"], "text": "4111111111111111"})
            record("type refuses card fields", r.get("error") == "sensitive_field")

            r = page({"op": "select", "ref": ref["Country"], "option": "india"})
            record(
                "select picks by visible text and fires change",
                r.get("data") == {"selected": "India"} and "country:IN" in log(),
            )
            r = page({"op": "select", "ref": ref["Country"], "option": "Narnia"})
            record("select reports a missing option", r.get("error") == "no_option")
            r = page({"op": "select", "ref": ref["Email"], "option": "x"})
            record("select refuses non-dropdowns", r.get("error") == "not_select")

            page({"op": "check", "ref": ref["Send me the newsletter"], "checked": True})
            page({"op": "check", "ref": ref["Send me the newsletter"], "checked": True})
            ticked = window.evaluate_js("document.getElementById('news').checked")
            record("check ticks once and is idempotent", ticked is True)

            r = page(
                {"op": "type", "ref": ref["Search products"], "text": "kettle", "submit": True}
            )
            record("type with submit submits the form", "search:kettle" in log())
            record("submitting search didn't submit the order form", "order-submitted" not in log())

            page({"op": "click", "ref": ref["Shipping help"]})
            record("click fires the element's handler", "help;" in log())

            page({"op": "scroll", "direction": "bottom"})
            time.sleep(0.3)
            after = page({"op": "snapshot", "max": 80})["data"]
            moved = next(e for e in after["elements"] if e["name"] == "Load more")
            record(
                "scroll moves the page and refs stay stable",
                after["scroll"] > 90 and "below" not in moved and moved["ref"] == ref["Load more"],
                f"scroll {after['scroll']}%",
            )
            record(
                "stale refs are reported",
                page({"op": "click", "ref": 9999}).get("error") == "stale_ref",
            )
            record(
                "unknown ops are refused",
                page({"op": "eval", "code": "1"}).get("error") == "unknown_op",
            )
            glow = window.evaluate_js("!!document.getElementById('__setshine_glow')")
            record("glow shows while working", glow is True)
            if opts.snapshot:
                page({"op": "scroll", "direction": "top"})
                time.sleep(0.6)
                record("snapshot saved", snapshot(window, opts.snapshot), opts.snapshot)
        except Exception as exc:  # report, don't hang the window
            record("check crashed", False, repr(exc))
        finally:
            window.destroy()

    webview.start(run)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
    return 1 if failed or not RESULTS else 0


if __name__ == "__main__":
    sys.exit(main())
