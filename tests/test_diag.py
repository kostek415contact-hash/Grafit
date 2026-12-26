import os, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from grafit.system import diagnostics
from grafit.llm import server as srv
from grafit.core.config import DEFAULT_PROFILE
from grafit.ui.pages.diag_page import DiagnosticsPage
from grafit.llm.server import build_args
from .test_agent import app, env, ask, wait  # noqa: F401

XML = """<nvidia_smi_log><gpu><processes>
<process_info><pid>10</pid><type>G</type><process_name>/usr/bin/kwin_wayland</process_name><used_memory>135 MiB</used_memory></process_info>
<process_info><pid>11</pid><type>C+G</type><process_name>/home/u/Unity/Editor/Unity -projectPath /x</process_name><used_memory>150 MiB</used_memory></process_info>
<process_info><pid>12</pid><type>G</type><process_name>/opt/unityhub/unityhub-bin</process_name><used_memory>25 MiB</used_memory></process_info>
</processes></gpu></nvidia_smi_log>"""


def test_gpu_processes_and_watch():
    procs = diagnostics.parse_gpu_processes(XML)
    assert [p["name"] for p in procs] == ["Unity", "kwin_wayland", "unityhub-bin"]
    assert diagnostics.watched_running(procs, ["unity", " blender "]) == {"Unity"}
    assert diagnostics.parse_gpu_processes("not xml") == []


def test_stats_and_cpu(tmp_path):
    s = diagnostics.Stats(tmp_path / "s.json")
    s.add(tokens=10, answers=1)
    s.add(tokens=5)
    again = diagnostics.Stats(tmp_path / "s.json")
    assert again.total(7)["tokens"] == 15 and again.series("tokens", 3) == [0, 0, 15]
    stat = tmp_path / "stat"
    m = diagnostics.CpuMeter(str(stat))
    stat.write_text("cpu 100 0 100 800 0 0 0 0\n")
    assert m.percent() == 0.0
    stat.write_text("cpu 150 0 150 900 0 0 0 0\n")
    assert m.percent() == 50.0


def test_server_args_single_slot():
    p = dict(DEFAULT_PROFILE, model_path="/m", slot_dir="/tmp/s")
    a = build_args(p, "ls")
    assert a[a.index("-np") + 1] == "1" and a[a.index("--slot-save-path") + 1] == "/tmp/s"
    assert build_args(dict(p, extra_args="--parallel 4"), "ls").count("-np") == 0


def fake_launch(win):
    """Pretend the server process: stop/start only change the state."""
    win.serving.launched = dict(win.switches.profile(), model_path="/m/q.gguf", name="Kodowanie")
    win.server.stop = lambda: win.server._set(srv.STOPPED)
    def start():
        win.serving.launched = dict(win.switches.profile(), model_path="/m/q.gguf", name="Kodowanie")
        win.server._set(srv.READY)
    win.serving._start_server = start


def paths(H):
    return [p for p, _ in H.log]


def test_hibernate_and_wake_restores_cache(env):
    win, proj, H = env
    fake_launch(win)
    win.serving.on_state(srv.READY, "")
    assert not win.ui.btn_sleep.isHidden() and win.ui.btn_sleep.text() == "Hibernuj"
    win.serving.toggle_hibernation()
    assert wait(lambda: win.serving.slot_worker is None and win.server.state == srv.STOPPED)
    assert win.ui.pill.text() == "Uśpiony" and win.ui.btn_sleep.text() == "Wybudź" and "321" in win.ui.lbl_stats.text()
    H.script = [{"text": ["po pobudce"]}]
    ask(win, "hej")                                   # sending wakes the model, restores, then answers
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1].get("content") == "po pobudce")
    p = paths(H)
    assert p.index("/slots/0?action=save") < p.index("/slots/0?action=restore") < p.index("/v1/chat/completions")
    assert win.serving.hibernated is None and win.stats.total(1)["hibernations"] == 1


def test_watched_program_hibernates_and_wakes(env):
    win, proj, H = env
    fake_launch(win)
    running = set()
    win.serving._watched_now = lambda: set(running)
    win.cfg.data["auto_wake"] = True
    win.serving.on_state(srv.READY, "")
    win.serving._watch()
    assert win.server.state == srv.READY
    running.add("Unity")
    win.serving._watch()
    assert wait(lambda: win.server.state == srv.STOPPED and win.serving.slot_worker is None)
    assert win.serving.hibernated["auto"]
    running.clear()
    win.serving._watch()
    assert wait(lambda: win.server.state == srv.READY and win.serving.slot_worker is None and win.serving.hibernated is None)


def test_benchmark_and_page(env):
    win, proj, H = env
    fake_launch(win)
    win.pages.open_diagnostics()
    page = win.pages.page_widget.sections.current_widget()
    assert isinstance(page, DiagnosticsPage)
    page.show_processes("<nvidia_smi_log><gpu><fb_memory_usage><total>8192 MiB</total></fb_memory_usage>"
                        "<processes><process_info><pid>5</pid><process_name>/opt/a&amp;b/Unity</process_name>"
                        "<used_memory>1024 MiB</used_memory></process_info></processes></gpu></nvidia_smi_log>")
    assert "Unity" in page.procs.text() and "1.00 z 8.00" in page.vram.text()
    page.show_processes("")
    assert "nvidia-smi" in page.procs.text()
    page.set_period(30)
    assert page.periods[1][1].isChecked()
    win.serving.run_benchmark()
    assert wait(lambda: win.serving.bench_worker is None)
    assert win.cfg.data["benchmarks"][-1]["gen_tps"] == 38.0 and "38.0" in page.bench_table.text()
    page.watch.setText("blender")
    page.auto_sleep.setChecked(True)
    assert win.cfg.data["watch_programs"] == "blender" and win.serving.watch_timer.isActive()
    page.auto_sleep.setChecked(False)
    assert not win.serving.watch_timer.isActive()
    win.pages.close_page()


def test_rpm_download_checks_content(tmp_path, monkeypatch):
    import pytest
    from grafit.system import updater
    monkeypatch.setattr(updater, "fetch", lambda url, limit=0: b"\xed\xab\xee\xdbdata")
    p = updater.download_rpm("0.9.0", tmp_path)
    assert p.name == "grafit-0.9.0-1.noarch.rpm" and p.exists()
    with pytest.raises(ValueError):
        updater.download_rpm("../x", tmp_path)
    monkeypatch.setattr(updater, "fetch", lambda url, limit=0: b"<html>")
    with pytest.raises(ValueError):
        updater.download_rpm("0.9.0", tmp_path)
