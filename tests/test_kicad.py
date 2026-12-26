"""ERC/DRC: which files are checked and how the report is read (a stand-in for kicad-cli 8+)."""
import json
import stat
import sys

import pytest

from grafit.modes.pcb import check as kicad
from .test_agent import ask, env, roles, wait  # noqa: F401

FAKE = """#!%s
import json, sys
a = sys.argv[1:]
out = a[a.index("-o") + 1]
item = {"severity": "error", "description": "Pin not connected", "items": [{"description": "Symbol R1 Pin 1", "pos": {"x": 1, "y": 2}}]}
report = {"sheets": [{"violations": [item]}]} if a[0] == "sch" else {"violations": [], "unconnected_items": [dict(item, severity="warning")]}
json.dump(report, open(out, "w"))
""" % sys.executable


@pytest.fixture
def cli(tmp_path, monkeypatch):
    f = tmp_path / "bin" / "kicad-cli"
    f.parent.mkdir()
    f.write_text(FAKE)
    f.chmod(f.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(kicad, "find_cli", lambda: [str(f)])


def test_checks_top_sheets_and_boards(cli, tmp_path):
    root = tmp_path / "p"
    root.mkdir()
    (root / "a.kicad_sch").write_text('(property "Sheetfile" "sub.kicad_sch")')
    (root / "sub.kicad_sch").write_text("")
    (root / "a.kicad_pcb").write_text("")
    got = kicad.check(root)
    assert got["files"] == ["a.kicad_pcb", "a.kicad_sch"] and (got["errors"], got["warnings"]) == (1, 1)
    assert "ERC a.kicad_sch: 1 errors" in got["text"] and "Symbol R1 Pin 1 @(1, 2)" in got["text"]


def test_model_can_run_the_check(cli, env):
    win, proj, H = env
    (proj.root / "b.kicad_sch").write_text("")
    win.ui.kind_box.setCurrentIndex(4)
    H.script = [{"tool_calls": [{"name": "kicad_check", "arguments": {}}]}, {"text": ["ok"]}]
    ask(win, "sprawdź płytkę")
    assert wait(lambda: not win.switches.busy and win.chats.session.messages[-1]["content"] == "ok")
    assert "Pin not connected" in win.chats.session.messages[2]["content"] and not win.ui.btn_kicad.isHidden()
    win.outside.check_kicad()
    assert wait(lambda: not win.ui.ask.isHidden())


def test_report_shapes():
    assert kicad.parse(json.loads('{"violations": [{"severity": "error", "excluded": true}]}')) == []
