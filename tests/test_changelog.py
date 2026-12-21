"""Every version in the manifest needs release notes in CHANGELOG.md."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def section(version: str) -> str:
    """The CHANGELOG text under '## <version>', as the release workflow reads it."""
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(version)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1).strip() if match else ""


def test_manifest_version_has_release_notes():
    manifest = json.loads((ROOT / "custom_components/samsung_hvac_bus/manifest.json").read_text(encoding="utf-8"))
    assert section(manifest["version"]), f"CHANGELOG.md has no notes under '## {manifest['version']}'"
