"""No test may replace the application's own files with a download."""
import gc

import pytest

from grafit.system import updater


@pytest.fixture(autouse=True)
def no_real_updates(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise OSError("tests do not download or install updates")
    monkeypatch.setattr(updater, "fetch", refuse)


@pytest.fixture(autouse=True)
def own_data(tmp_path_factory, monkeypatch):
    """Tests never read or write the real data of whoever runs them."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path_factory.mktemp("data")))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("config")))


@pytest.fixture(autouse=True)
def windows_do_not_pile_up():
    """A window left over from one test must not be torn down in the middle of a later one."""
    yield
    gc.collect()
    from PyQt6.QtWidgets import QApplication
    if QApplication.instance():
        QApplication.instance().processEvents()
