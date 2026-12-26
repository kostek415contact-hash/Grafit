"""Only one window: a second start must not open another one."""
import os
import subprocess
import sys
from pathlib import Path

from grafit.system import single

from .test_agent import app, wait  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent


def test_the_second_one_is_told_to_give_way(tmp_path):
    first, second = single.Instance(tmp_path), single.Instance(tmp_path)
    got = []
    first.asked.connect(got.append)
    assert first.acquire()
    assert not second.acquire()
    assert second.send({"open": "/x", "token": "t"})
    assert wait(lambda: got) and got[0] == {"open": "/x", "token": "t"}
    single.release_current()                     # as before a restart
    assert second.acquire()
    second.release()


def test_a_real_second_start_ends_at_once(tmp_path):
    env = dict(os.environ, XDG_DATA_HOME=str(tmp_path / "d"), XDG_CONFIG_HOME=str(tmp_path / "c"),
               QT_QPA_PLATFORM="offscreen", HOME=str(tmp_path), PYTHONPATH=str(ROOT))
    first = subprocess.Popen([sys.executable, "-m", "grafit"], env=env, cwd=tmp_path,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        lock = tmp_path / "d"
        assert wait(lambda: any(lock.rglob("grafit.lock")), 20)
        done = subprocess.run([sys.executable, "-m", "grafit"], env=env, cwd=tmp_path, capture_output=True, timeout=20)
        assert done.returncode == 0 and first.poll() is None
        first.kill()                             # a crash must not keep the next start out
        first.wait(10)
        third = subprocess.Popen([sys.executable, "-m", "grafit"], env=env, cwd=tmp_path,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            assert not wait(lambda: third.poll() is not None, 4)
        finally:
            third.kill()
            third.wait(10)
    finally:
        first.kill()
