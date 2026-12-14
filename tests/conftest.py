"""Shared helpers for the tests of the build tools.

The tools are scripts, not a package, and several have a hyphen in their name
(tools/diff-build-rules.py), so they are loaded from their path.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"

# tools/ is on the path so a tool's own `from suite_vars import ...` works
sys.path.insert(0, str(TOOLS))


def load_tool(filename: str):
    """Import tools/<filename> as a module named after it (hyphens -> _)."""
    name = Path(filename).stem.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT
