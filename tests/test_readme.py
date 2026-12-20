"""Check the installation terminology shown to readers."""

import re
from pathlib import Path


def test_marketplace_name():
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    # My Home Assistant still uses hacs_repository in its URLs.
    text = re.sub(r"https?://[^\s)]+", "", readme)
    assert not re.search(r"\bHACS\b", text, re.IGNORECASE)
