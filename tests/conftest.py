"""Make the integration's pure-Python modules importable without Home Assistant.

The package's __init__.py imports Home Assistant. The codec, the state and the
client do not, so the tests register an empty package pointing at the folder
and import those modules from it.
"""

from __future__ import annotations

import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = "samsung_hvac_bus"

if PACKAGE not in sys.modules:
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(ROOT / "custom_components" / PACKAGE)]
    sys.modules[PACKAGE] = package

CAPTURE = (ROOT / "tests" / "fixtures" / "capture_ar50f_2026-12-19.bin").read_bytes()
