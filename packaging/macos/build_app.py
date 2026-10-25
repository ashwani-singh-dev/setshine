"""Build Setshine.app for this Mac.

    uv run python packaging/macos/build_app.py [--install]

Creates ``dist/Setshine.app``: a small native launcher with Setshine's icon,
identifier and microphone usage description. The Python app it starts is
installed (not linked) into ``~/Library/Application Support/Setshine/runtime``,
so launching never reads from ~/Documents — a protected folder that would make
macOS stop the app behind a file-access prompt. ``--install`` copies the app to
~/Applications. Re-run after changing the code.

This is a local build, not a distributable package: it uses this Mac's uv
Python and is ad-hoc signed (no Developer ID, no notarisation). See
docs/roadmap.md.
"""

from __future__ import annotations

import argparse
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from setshine import APP_IDENTIFIER, APP_NAME, __version__  # noqa: E402

HERE = Path(__file__).resolve().parent
MIC_REASON = (
    "Setshine listens while you hold ⌥Space or the mic button, or continuously in "
    "hands-free mode if you turn it on. Audio is transcribed on this Mac and not kept."
)


def run(*args: str) -> None:
    subprocess.run(list(args), check=True)


def install_runtime(runtime: Path) -> Path:
    """A fresh virtual environment with Setshine installed from this checkout."""
    if runtime.exists():
        shutil.rmtree(runtime)
    run("uv", "venv", "--quiet", "--python", "3.12", str(runtime))
    python = runtime / "bin" / "python"
    run("uv", "pip", "install", "--quiet", "--python", str(python), f"{ROOT}[kokoro,cloud]")
    return python


def build(dist: Path) -> Path:
    if not (ROOT / "src" / "setshine" / "ui" / "static" / "index.html").exists():
        sys.exit("The interface isn't built. Run `make ui` first.")
    runtime = Path.home() / "Library" / "Application Support" / APP_NAME / "runtime"
    python = install_runtime(runtime)
    app = dist / f"{APP_NAME}.app"
    if app.exists():
        shutil.rmtree(app)
    macos, resources = app / "Contents" / "MacOS", app / "Contents" / "Resources"
    macos.mkdir(parents=True)
    resources.mkdir(parents=True)

    run("xcrun", "swiftc", "-O", "-o", str(macos / APP_NAME), str(HERE / "Launcher.swift"))
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / f"{APP_NAME}.iconset"
        run("xcrun", "swift", str(HERE / "make_icon.swift"), str(iconset))
        run("iconutil", "-c", "icns", str(iconset), "-o", str(resources / f"{APP_NAME}.icns"))

    info = {
        "CFBundleIdentifier": APP_IDENTIFIER,
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleExecutable": APP_NAME,
        "CFBundleIconFile": APP_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "LSMinimumSystemVersion": "13.0",
        "LSApplicationCategoryType": "public.app-category.productivity",
        "LSUIElement": True,  # the window process shows the Dock icon, not the launcher
        "NSHighResolutionCapable": True,
        "NSMicrophoneUsageDescription": MIC_REASON,
        "NSBluetoothAlwaysUsageDescription": (
            "Setshine turns Bluetooth on or off and connects your paired devices when you ask it to."
        ),
        "NSAppleEventsUsageDescription": (
            "Setshine controls your browser when you ask it to do something on a website."
        ),
        "SetshinePython": str(python),
        "SetshineRoot": str(runtime),
    }
    with (app / "Contents" / "Info.plist").open("wb") as fh:
        plistlib.dump(info, fh)
    run("codesign", "--force", "--sign", "-", "--timestamp=none", str(app))
    return app


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true", help="copy to ~/Applications")
    args = parser.parse_args()
    app = build(ROOT / "dist")
    print(f"Built {app.relative_to(ROOT)} ({APP_IDENTIFIER}, version {__version__})")
    if args.install:
        target = Path.home() / "Applications" / app.name
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(app, target, symlinks=True)
        print(f"Installed to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
