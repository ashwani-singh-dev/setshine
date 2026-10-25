import json
import re
from importlib.metadata import version
from pathlib import Path

import setshine

ROOT = Path(__file__).resolve().parents[2]


def test_version_is_consistent_everywhere() -> None:
    v = setshine.__version__
    assert re.fullmatch(r"\d+\.\d+\.\d+", v)
    assert version("setshine") == v  # package metadata reads __init__
    assert json.loads((ROOT / "ui" / "package.json").read_text())["version"] == v
    assert f"## [{v}]" in (ROOT / "CHANGELOG.md").read_text()
