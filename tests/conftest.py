import gc

import pytest


@pytest.fixture(autouse=True)
def collect_windows():
    """Free the windows of a finished test here, not in the middle of painting in a later one."""
    yield
    gc.collect()
