"""Runs the test suite of the example shop (examples/shop) in its own process."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SHOP = Path(__file__).resolve().parent.parent / "examples" / "shop"


@pytest.mark.skipif(not SHOP.is_dir(), reason="the example is not shipped in the package")
def test_example_shop() -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("KEMYPAY_", "DJANGO_SETTINGS_MODULE"))}
    result = subprocess.run(
        [sys.executable, "manage.py", "test", "shop", "-v", "1"], cwd=SHOP, env=env, capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK" in result.stderr
