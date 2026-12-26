"""Pictures of the board and schematic, KiCad's checks after a board, and the preview that can be zoomed."""
import json
import shutil

import pytest
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtWidgets import QApplication, QSplitter, QWidget

from grafit.modes.pcb import check, design as pcb, drawings
from grafit.ui.sidepanel import SidePanel, outputs
from grafit.ui.zoomview import QSvgRenderer, ZoomView

APP = QApplication.instance() or QApplication([])
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect width="200" height="100" fill="red"/></svg>'


@pytest.mark.skipif(QSvgRenderer is None, reason="QtSvg not installed")
def test_zoom_keeps_the_point_under_the_mouse(tmp_path):
    drawing = tmp_path / "a-schemat.svg"
    drawing.write_text(SVG)
    view = ZoomView()
    view.resize(400, 400)
    view.show_file(drawing)
    assert not view.is_empty() and view.target().width() == 400
    at = QPointF(100, 200)
    before = (at.x() - view.target().x()) / view.target().width()
    view.zoom_by(4, at)
    assert view.target().width() == 1600
    assert abs((at.x() - view.target().x()) / view.target().width() - before) < 1e-9
    view.zoom_by(0.001)
    assert view.zoom == 1 and view.offset == QPointF()
    view.show_file(None)
    assert view.is_empty()


def test_panel_lists_drawings_and_widens(tmp_path):
    folder = tmp_path / ".grafit" / "previews"
    folder.mkdir(parents=True)
    (folder / "div-plytka.svg").write_text(SVG)
    assert [p.name for p in outputs(tmp_path)] == ["div-plytka.svg"]
    split = QSplitter(Qt.Orientation.Horizontal)
    panel = SidePanel(QWidget(), QWidget())
    split.addWidget(QWidget())
    split.addWidget(panel)
    split.resize(1200, 600)
    split.show()
    split.setSizes([900, 300])
    panel.set_project(tmp_path)
    panel.show_picture(folder / "div-plytka.svg")
    assert not panel.preview.is_empty()
    chat = split.widget(0)
    panel.btn_wide.setChecked(True)
    APP.processEvents()
    assert not chat.isVisible() and panel.width() > 1100
    panel.show_tab(0)                          # leaving the drawings brings the chat back
    assert chat.isVisible() and not panel.btn_wide.isChecked()
    split.close()


def test_without_kicad_it_says_so(tmp_path):
    found = drawings.after_board(tmp_path, tmp_path / "out", "x", cli=[])
    assert found["erc"] is None and found["pictures"] == [] and "KiCad" in found["why"]


@pytest.mark.skipif(not (shutil.which("kicad-cli") and pcb.pcbnew_python() and pcb.footprint_dirs()),
                    reason="KiCad not installed")
def test_a_real_board_gets_two_pictures(tmp_path):
    source = tmp_path / "div.json"
    source.write_text(json.dumps({"components": [
        {"ref": "R1", "value": "1k", "footprint": "Resistor_SMD:R_0603_1608Metric"},
        {"ref": "R2", "value": "1k", "footprint": "Resistor_SMD:R_0603_1608Metric"}],
        "nets": {"A": ["R1.1", "R2.1"], "B": ["R1.2", "R2.2"]}}))
    errors, _warnings, _files = pcb.build(source, tmp_path / "out")
    assert not errors
    assert not pcb.board(source, tmp_path / "out" / "div.kicad_pcb").get("error")
    found = drawings.after_board(tmp_path / "out", tmp_path / "pictures", "div", check.find_cli())
    assert [p.rsplit("/", 1)[1] for p in found["pictures"]] == ["div-plytka.svg", "div-schemat.svg"]
    # KiCad 7 cannot run the checks from the command line; 8 and newer report rows
    assert (found["erc"] is None and found["why"]) or isinstance(found["erc"], list)
    view = ZoomView()
    for picture in found["pictures"]:
        view.show_file(picture)
        assert not view.is_empty()
