"""Guards against Home Assistant APIs that fail at runtime but not in tests.

The entity modules import Home Assistant and are not loaded here, so these
checks read the source instead.
"""

from __future__ import annotations

import pathlib
import re

SOURCE = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "samsung_hvac_bus"


def _code(path: pathlib.Path) -> str:
    # Drop comments so an explanation of a removed API does not count.
    return "\n".join(line.split("#", 1)[0] for line in path.read_text().splitlines())


def test_no_via_device():
    """HA 2026.12 refuses to add an entity whose device info has via_device.

    It slipped through once because it only failed when the entities were
    re-added after a rename (0.2.1).
    """
    offenders = [p.name for p in SOURCE.glob("*.py") if re.search(r"via_device\b", _code(p))]
    assert offenders == []
