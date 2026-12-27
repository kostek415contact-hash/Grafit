"""The preview view: reading 3D models, turning them, one entry per thing, ordering files."""
import struct

from PyQt6.QtWidgets import QApplication

from grafit.modes import catalog, model3d
from grafit.modes.pcb import production
from grafit.ui.meshview import MeshView

APP = QApplication.instance() or QApplication([])
CUBE = "mtllib c.mtl\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nusemtl red\nf 1 2 3 4\n"


def test_obj_with_colours_and_both_kinds_of_stl(tmp_path):
    (tmp_path / "c.mtl").write_text("newmtl red\nKd 1 0 0\n")
    (tmp_path / "c.obj").write_text(CUBE)
    mesh = model3d.load(tmp_path / "c.obj")
    assert len(mesh.triangles) == 2 and mesh.triangles[0][3] == (255, 0, 0)
    assert mesh.size() == (1, 0, 1)                        # Y up in the file, Z up in the view
    text = "solid a\n" + "".join("facet\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 %d\nendloop\nendfacet\n" % i
                                 for i in range(3))
    (tmp_path / "a.stl").write_text(text)
    assert len(model3d.load(tmp_path / "a.stl").triangles) == 3
    binary = b"\0" * 80 + struct.pack("<I", 1) + struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
    (tmp_path / "b.stl").write_bytes(binary)
    assert len(model3d.load(tmp_path / "b.stl").triangles) == 1


def test_a_broken_model_says_so_and_does_not_crash(tmp_path):
    view = MeshView()
    for name, content in (("a.obj", "f 1 2 3\n"), ("b.obj", "v a b c\n"), ("c.stl", "")):
        (tmp_path / name).write_text(content)
        view.show_file(tmp_path / name)
        assert view.is_empty() and view.problem


def test_the_view_paints_turns_and_zooms(tmp_path):
    (tmp_path / "c.obj").write_text(CUBE)
    view = MeshView()
    view.resize(400, 300)
    view.show_file(tmp_path / "c.obj")
    assert not view.is_empty() and view.faces == 2 and view.tree            # painted in exact order
    before = [p.boundingRect() for _d, p, _c in view.projected()]
    view.yaw += 40
    view.zoom_by(2)
    assert [p.boundingRect() for _d, p, _c in view.projected()] != before
    view.grab()
    view.reset()
    assert view.zoom == 1


def test_one_entry_for_a_prop_and_its_files(tmp_path):
    previews = tmp_path / ".grafit" / "previews"
    previews.mkdir(parents=True)
    (tmp_path / "props").mkdir()
    for path in (tmp_path / "props" / "stol.fbx", previews / "stol.png", previews / "stol.obj",
                 previews / "led-plytka.svg", previews / "menu.png"):
        path.write_text("x")
    (tmp_path / "pcb" / "led").mkdir(parents=True)
    (tmp_path / "pcb" / "led" / "led.kicad_pcb").write_text("x")
    found = {(i.kind, i.name): i for i in catalog.items(tmp_path)}
    assert set(found) == {("model", "stol"), ("board", "led"), ("picture", "menu.png")}
    assert found["model", "stol"].mesh == previews / "stol.obj" and found["model", "stol"].file.suffix == ".fbx"
    assert found["board", "led"].board.name == "led.kicad_pcb"


def test_the_shopping_list(tmp_path):
    bom = tmp_path / "bom.csv"
    bom.write_text('refs,qty,value,footprint\nR1 R2,2,=1k,Resistor_SMD:R_0603_1608Metric\nU1,1,NE555,Package_DIP:DIP-8\n')
    text = production.shopping_list(bom)
    assert "rezystor;'=1k;R_0603_1608Metric;2;4;R1 R2" in text and "NE555;DIP-8;1;1;U1" in text


def test_the_plus_menu_and_adding_a_file_from_the_computer(tmp_path):
    from grafit.chat.sessions import SessionStore
    from grafit.core.config import Config
    from grafit.ui import plusmenu, theme
    from grafit.ui.main_window import MainWindow
    (tmp_path / "proj").mkdir()
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "note.txt").write_text("x")
    win = MainWindow(Config(tmp_path / "c.json"), SessionStore(tmp_path / "s"))
    win.projects.open_project(str(tmp_path / "proj"))
    menu = plusmenu.build(win)
    texts = [a.text().split("\t")[0] for a in menu.actions()]
    assert "Dodaj plik z komputera" in texts and "Pluginy" in texts and "Szukaj w internecie" in texts
    themes = next(a for a in menu.actions() if a.text() == "Motyw").menu()
    next(a for a in themes.actions() if a.text() == "Ocean").trigger()
    assert win.cfg.data["theme"]["name"] == "Ocean"
    win.composer.file_folder = tmp_path / "outside"
    win.composer.open_files()
    page = win.pages.page_widget
    assert not page.btn_add.isEnabled()
    page.list.item(0).setSelected(True)
    page.take()
    assert "note.txt" in win.ui.input.toPlainText()
    assert (tmp_path / "proj" / ".grafit" / "attachments" / "note.txt").exists()
    win.composer.put("/review ")
    assert win.ui.input.toPlainText().startswith("/review ")
    theme.use(None)
    win.close()


def test_a_part_flush_with_a_surface_is_painted_as_one_piece():
    """Faces in one plane used to show through each other in a pattern of triangles."""
    from grafit.modes import bsp, model3d
    big = [(0, 0, 0), (4, 0, 0), (4, 0, 4), (0, 0, 4)]
    small = [(1, 0, 1), (3, 0, 1), (3, 0, 3), (1, 0, 3)]
    red, blue = (200, 0, 0), (0, 0, 200)
    mesh = model3d.Mesh(big + small, [(0, 1, 2, red), (0, 2, 3, red), (4, 5, 6, blue), (4, 6, 7, blue)])
    colours = [f.colour for f in bsp.ordered(bsp.build(mesh.vertices, mesh.triangles), (0, -1, 0))]
    assert colours == [red, red, blue, blue]
    behind = model3d.Mesh(big + [(x, 1, z) for x, _y, z in small], mesh.triangles)
    for view, first in (((0, -1, 0), blue), ((0, 1, 0), red)):
        assert bsp.ordered(bsp.build(behind.vertices, behind.triangles), view)[0].colour == first
