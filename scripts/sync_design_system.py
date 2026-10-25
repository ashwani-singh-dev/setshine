"""Copy the design system into the UI source tree and re-apply local patches.

    uv run python scripts/sync_design_system.py

See ui/src/design-system/VENDORED.md for what is patched and why.
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "setshine-design-system"
DST = ROOT / "ui" / "src" / "design-system"


def main() -> int:
    for tsx in (SRC / "components" / "src").glob("*.tsx"):
        shutil.copy2(tsx, DST / tsx.name)
    shutil.copy2(SRC / "tokens.css", DST / "tokens.css")
    shutil.copy2(SRC / "components" / "bundle.css", DST / "components.css")
    shutil.copytree(SRC / "fonts", DST / "fonts", dirs_exist_ok=True)
    layout = DST / "layout.tsx"
    text = layout.read_text()
    text = text.replace(
        "contextPanel && contextOpen && 'has-context'",
        "!!contextPanel && contextOpen && 'has-context'",
    )
    layout.write_text(text)
    print(f"Synced {SRC.name} into {DST.relative_to(ROOT)}. Rebuild with: make ui")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
