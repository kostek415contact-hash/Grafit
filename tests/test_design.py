import json, os, shutil, subprocess
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from grafit.modes.pcb import design as pcb
from grafit.modes import props, uimode
from .test_agent import app, env, ask, wait  # noqa: F401

LIB = "Resistor_SMD:R_0805_2012Metric"


def lib(tmp_path):
    d = tmp_path / "fp"
    (d / "Resistor_SMD.pretty").mkdir(parents=True)
    (d / "Resistor_SMD.pretty/R_0805_2012Metric.kicad_mod").write_text(
        '(footprint "R" (pad "1" smd rect) (pad "2" smd rect))')
    return [d]


def design(**kw):
    d = {"title": "dzielnik", "components": [{"ref": "R1", "value": "10k", "footprint": LIB},
                                              {"ref": "R2", "value": "10k", "footprint": LIB}],
         "nets": {"VIN": ["R1.1", "R2.1"], "OUT": ["R1.2", "R2.2"]}}
    d.update(kw)
    return d


def test_pcb_good_design_writes_files(tmp_path):
    src = tmp_path / "div.json"
    src.write_text(json.dumps(design()))
    errors, warnings, files = pcb.build(src, tmp_path / "out", lib(tmp_path))
    assert not errors and not warnings
    net = (tmp_path / "out/div.net").read_text()
    assert net.count("(comp ") == 2 and '(node (ref "R1") (pin "2"))' in net and net.count("(") == net.count(")")
    assert '"R1 R2",2' not in (tmp_path / "out/bom.csv").read_text()
    assert "R1 R2,2,10k" in (tmp_path / "out/bom.csv").read_text()


def test_pcb_finds_mistakes(tmp_path):
    d = lib(tmp_path)
    bad = design(nets={"A": ["R1.1", "R2.3"], "B": ["R1.1", "R9.1"]})
    bad["components"].append({"ref": "R1", "value": "1", "footprint": "Resistor_SMD:Nope"})
    errors = " ".join(pcb.check(bad, d)[0])
    for want in ("Duplicate ref R1", "does not exist", "no pad 3", "unknown node 'R9.1'"):
        assert want in errors, (want, errors)
    short = design(nets={"A": ["R1.1", "R2.1"], "B": ["R1.1", "R2.2"]})
    assert "shorts them" in " ".join(pcb.check(short, d)[0])
    w = " ".join(pcb.check(design(nets={"L": ["R1.1", "R2.1"]}), d)[1])
    assert "MAINS" in w and "unconnected pads 2" in w
    assert "NOT checked" in " ".join(pcb.check(design(), [])[1])
    assert pcb.check([1], d)[0]
    assert pcb.pads("../x:y", d) is None
    csv = pcb.bom_csv(pcb.check(design(components=[{"ref": "R1", "value": "=1+1", "footprint": LIB}], nets={}), d)[2])
    assert "'=1+1" in csv


@pytest.mark.skipif(not pcb.footprint_dirs(), reason="KiCad footprints not installed")
def test_pcb_against_real_kicad_library():
    assert pcb.pads(LIB, pcb.footprint_dirs()) == {"1", "2"}
    assert len(pcb.pads("Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", pcb.footprint_dirs())) == 8


def test_pcb_flow_sends_errors_back_and_builds(env, monkeypatch, tmp_path):
    win, proj, H = env
    dirs = lib(tmp_path)
    monkeypatch.setattr(pcb, "footprint_dirs", lambda: dirs)
    win.ui.kind_box.setCurrentIndex(4)
    win.ui.mode_box.setCurrentIndex(1)
    wrong = json.dumps(design(nets={"A": ["R1.1", "R2.7"]}, no_connect=["R1.2", "R2.2"]))
    H.script = [{"tool_calls": [{"name": "create_file", "arguments": {"path": "Tools/PCB/div.json", "content": wrong}}]},
                {"text": ["gotowe"]},
                {"tool_calls": [{"name": "edit_file", "arguments": {"path": "Tools/PCB/div.json", "old_str": '"R2.7"', "new_str": '"R2.1"'}}]},
                {"text": ["poprawione"]}]
    ask(win, "dzielnik napięcia")
    assert wait(lambda: not win.switches.busy and (proj.root / "pcb/div/div.net").exists(), 15)
    sent = [b for p, b in H.log if p == "/v1/chat/completions"][2]["messages"][-1]["content"]
    assert "no pad 7" in sent
    assert win.chats.session.messages[-1]["role"] == "note" and "Netlista gotowa" in win.chats.session.messages[-1]["content"]


@pytest.mark.skipif(not uimode.engine_available(), reason="QtWebEngine not installed")
def test_ui_preview_renders_without_scripts(tmp_path):
    page = tmp_path / "ui" / "m.html"
    page.parent.mkdir()
    page.write_text('<body style="margin:0;background:#c00000"><script>document.body.style.background="#00c000"</script></body>')
    png = tmp_path / "out" / "m.png"
    png.parent.mkdir()
    r = subprocess.run(uimode.command(page, png, props.sandbox_works(), (320, 200)), shell=True,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr[-2000:]
    from PyQt6.QtGui import QImage
    c = QImage(str(png)).pixelColor(160, 100)
    assert c.red() > 150 and c.green() < 60          # the script did not run


def test_ui_flow_shows_preview(env, monkeypatch):
    win, proj, H = env
    fake = lambda page, png, sandbox, size=(1280, 720): "printf x > '%s'; echo GRAFIT_OK" % png
    monkeypatch.setattr(uimode, "command", fake)
    monkeypatch.setattr(uimode, "engine_available", lambda: True)
    monkeypatch.setattr(props, "sandbox_works", lambda: True)
    win.ui.kind_box.setCurrentIndex(3)
    win.ui.mode_box.setCurrentIndex(1)
    H.script = [{"tool_calls": [{"name": "create_file", "arguments": {"path": "Tools/UI/menu.html", "content": "<p>x</p>"}}]},
                {"text": ["ok"]}]
    ask(win, "menu gry")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1]["role"] == "note", 15)
    assert win.chats.session.messages[-1]["image"].endswith("menu.png")
