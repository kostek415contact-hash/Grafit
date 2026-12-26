"""Ready-made blocks and the drawn schematic."""
import json
import re
import shutil
import subprocess

import pytest

from grafit.modes.pcb import blocks, design as pcb, schematic, symbols

DESIGN = {"title": "t", "blocks": [
    {"type": "usb_c", "nets": {"DP": "USB_DP", "DM": "USB_DM"}},
    {"type": "usb_uart", "nets": {"DP": "USB_DP", "DM": "USB_DM"}},
    {"type": "auto_reset"}, {"type": "ldo_3v3", "nets": {"VIN": "VBUS"}}, {"type": "led"}, {"type": "led"},
    {"type": "button_reset", "nets": {"SIG": "EN"}}], "components": [], "nets": {}}
libs = pytest.mark.skipif(not (symbols.symbol_dirs() and pcb.footprint_dirs()), reason="KiCad libraries not installed")


def test_blocks_become_parts_with_free_references():
    own = {"components": [{"ref": "R1", "value": "1", "footprint": "a:b"}], "nets": {"IN": ["R1.1"]},
           "blocks": [{"type": "led"}, {"type": "led", "nets": {"IN": "OTHER"}}]}
    out, errors = blocks.expand(own)
    assert not errors and [c["ref"] for c in out["components"]] == ["R1", "R2", "D1", "R3", "D2"]
    assert out["nets"]["IN"] == ["R1.1", "R2.1"] and out["nets"]["OTHER"] == ["R3.1"]
    assert own["nets"] == {"IN": ["R1.1"]} and len(own["components"]) == 1        # the input is left alone


def test_wrong_blocks_are_reported():
    assert "Unknown block" in blocks.expand({"blocks": [{"type": "nope"}]})[1][0]
    assert "ports" in blocks.expand({"blocks": [{"type": "led", "nets": {"X": "Y"}}]})[1][0]
    assert blocks.expand({"blocks": "led"})[1]


def test_every_block_is_listed_for_the_model_and_well_formed():
    for name, block in blocks.library().items():
        assert name in pcb.PCB_PROMPT
        refs = {c["ref"] for c in block["components"]}
        nodes = [n for found in block["nets"].values() for n in found] + block.get("no_connect", [])
        assert len(nodes) == len(set(nodes)), name                        # no pin in two places
        assert {n.split(".")[0] for n in nodes} <= refs, name
        assert set(block["ports"]) == {p for p in block["nets"] if not p.startswith("~")}, name


@libs
def test_blocks_pass_the_checks_against_the_kicad_libraries():
    errors, warnings, _d = pcb.check(DESIGN)
    assert not errors
    assert not [w for w in warnings if "unconnected pads" in w and not w.startswith("J")], warnings


@libs
def test_schematic_is_written_and_kept_once_saved_in_kicad(tmp_path):
    source = tmp_path / "b.json"
    source.write_text(json.dumps(DESIGN))
    errors, _w, files = pcb.build(source, tmp_path / "out")
    drawing = tmp_path / "out" / "b.kicad_sch"
    assert not errors and drawing in files
    text = drawing.read_text()
    assert text.count("(") == text.count(")") and schematic.ours(text)
    drawing.write_text(text.replace("(generator grafit)", "(generator eeschema)", 1))
    errors, warnings, files = pcb.build(source, tmp_path / "out")
    assert drawing not in files and any("is kept" in w for w in warnings)


@libs
@pytest.mark.skipif(not shutil.which("kicad-cli"), reason="kicad-cli not installed")
def test_kicad_reads_the_same_connections_from_the_schematic(tmp_path):
    source = tmp_path / "b.json"
    source.write_text(json.dumps(DESIGN))
    pcb.build(source, tmp_path)
    out = tmp_path / "kicad.net"
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", str(out), str(tmp_path / "b.kicad_sch")],
                   check=True, capture_output=True, timeout=120)
    got = {}
    for chunk in out.read_text().split("(net (code")[1:]:
        name = re.search(r'\(name "([^"]*)"\)', chunk).group(1).lstrip("/")
        got[name] = set(re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', chunk))
    for name, nodes in pcb.check(DESIGN)[2]["nets"].items():
        assert got.get(name) == set(nodes), name
