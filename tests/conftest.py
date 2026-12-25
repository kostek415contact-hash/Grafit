import gc

import pytest

from grafit import market


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No test reaches the internet: the hub and the plugin centre get a closed port."""
    for name in ("HF", "RAW", "CODELOAD"):
        monkeypatch.setattr(market, name, "http://127.0.0.1:1")


@pytest.fixture(autouse=True)
def collect_windows():
    """Free the windows of a finished test here, not in the middle of painting in a later one."""
    yield
    gc.collect()
