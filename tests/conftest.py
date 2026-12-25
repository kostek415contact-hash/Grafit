"""No test may replace the application's own files with a download."""
import pytest

from grafit import updater


@pytest.fixture(autouse=True)
def no_real_updates(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise OSError("tests do not download or install updates")
    monkeypatch.setattr(updater, "fetch", refuse)
