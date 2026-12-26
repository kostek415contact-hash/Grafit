"""The draft board: placement and routing, and the real thing when KiCad is installed."""
import json

import pytest

from grafit.modes.pcb import symbols as kicad_symbols, design as pcb
from grafit.modes.pcb.boardlib import placing, router, rules

R = "Resistor_SMD:R_0805_2012Metric"


def pad(net, x, y, layers=(0,)):
    return {"net": net, "layers": list(layers), "box": (x - 0.5, y - 0.6, x + 0.5, y + 0.6)}


def test_crossing_nets_are_both_routed():
    pads = [pad("A", 3, 3), pad("A", 17, 17), pad("B", 17, 3), pad("B", 3, 17)]
    routed, failed = router.route(20, 20, pads, ["A", "B"])
    assert not failed and len(routed) == 2
    assert any(vias for _n, _s, vias, _t in routed)              # one of them has to use the other side


def test_rows_do_not_overlap():
    sizes = {"R%d" % i: (4.0, 2.0) for i in range(7)}
    centres, width, height = placing.place(sizes, list(sizes), 2.0)
    for a in sizes:
        x, y = centres[a]
        assert 2 <= x <= width - 2 and 1 <= y <= height - 1
        assert all(abs(x - u) >= 6 or abs(y - v) >= 4 for b, (u, v) in centres.items() if b != a)


@pytest.mark.skipif(not (pcb.pcbnew_python() and pcb.footprint_dirs()), reason="KiCad with pcbnew not installed")
def test_board_with_tracks(tmp_path):
    design = {"title": "divider", "components": [{"ref": r, "value": "10k", "footprint": R} for r in ("R1", "R2", "R3")],
              "nets": {"IN": ["R1.1", "R3.1"], "OUT": ["R1.2", "R2.1"], "GND": ["R2.2", "R3.2"]}}
    source = tmp_path / "divider.json"
    source.write_text(json.dumps(design))
    target = tmp_path / "divider.kicad_pcb"
    found = pcb.board(source, target)
    assert found["unrouted"] == [] and found["tracks"] > 2 and not found["mains"]
    assert "(segment" in target.read_text()


def test_old_complaint_goes_away(monkeypatch):
    from grafit.system import testplan
    testplan.mark("T10", "bad", "lista pusta")
    monkeypatch.setattr(testplan, "__version__", "99")
    testplan.mark("T10", "ok", "lista pusta")
    assert testplan.results()["T10"]["note"] == ""


def test_fine_pitch_is_noticed():
    assert rules.fine_pitch([[("1", 0, 0), ("2", 0, 0.5)]])
    assert not rules.fine_pitch([[("1", 0, 0), ("2", 0, 1.27)], [("39", 0, 0), ("39", 0, 0.1)]])


def test_a_keepout_is_not_crossed():
    pads = [{"net": "A", "layers": [0], "box": (2, 5, 3, 6)}, {"net": "A", "layers": [0], "box": (17, 5, 18, 6)}]
    routed, failed = router.route(20, 12, pads, ["A"], [(9, 0, 11, 9)])
    assert not failed
    cells = [(a, b) for a, b, _ in routed[0][1]]
    assert max(max(a[1], b[1]) for a, b in cells) * rules.PITCH > 9        # went around


def test_known_parts_are_checked_against_the_kicad_symbols():
    symbols = kicad_symbols.symbol_dirs()
    if not symbols:
        pytest.skip("no KiCad symbol libraries")
    bad = {"components": [{"ref": "U1", "value": "NE555", "footprint": "Package_DIP:DIP-6_W7.62mm"}],
           "nets": {"GND": ["U1.1", "U1.4"], "VCC": ["U1.6", "U1.2"]}}
    errors = pcb.check(bad, [], symbols)[0]
    assert len(errors) == 1 and "has 8 pins" in errors[0]
    bad["components"][0] = {"ref": "U1", "value": "CD4017BE", "footprint": "Package_DIP:DIP-16_W7.62mm"}
    assert "VDD" in pcb.check(bad, [], symbols)[0][0]
