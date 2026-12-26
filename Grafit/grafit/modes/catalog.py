"""What the special modes made in a project, sorted into boards, schematics, 3D models and pictures."""
from dataclasses import dataclass
from pathlib import Path

from . import comfy, model3d, props, uimode
from .pcb import design as pcb

PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".svg")
MODELS = (".fbx", ".prefab", *model3d.SUFFIXES)
BOARD, SCHEMATIC, MODEL, PICTURE = "board", "schematic", "model", "picture"


def outputs(root) -> list:
    """Files the app's special modes produced in a project, newest first."""
    root = Path(root)
    found = []
    for folder, suffixes in ((root / ".grafit" / "previews", PICTURES + model3d.SUFFIXES),
                             (comfy.output_dir(root), PICTURES),
                             (root / "Assets" / "Props", MODELS),
                             (root / "props", MODELS)):
        try:
            if folder.is_dir() and folder.resolve().is_relative_to(root.resolve()):
                found += [p for p in folder.rglob("*") if p.suffix.lower() in suffixes and p.is_file()
                          and not p.is_symlink()]
        except OSError:
            continue
    return sorted(set(found), key=lambda p: p.stat().st_mtime, reverse=True)[:120]


@dataclass
class Item:
    kind: str
    name: str
    file: Path                       # the picture, or the model file
    mesh: Path | None = None         # OBJ/STL the 3D view can show
    board: Path | None = None        # the .kicad_pcb behind a board or schematic picture
    source: Path | None = None       # the text file the model wrote; a change starts there
    group: str = ""                  # the test that made it, in a folder of test results


def _existing(path: Path) -> Path | None:
    return path if path.is_file() and not path.is_symlink() else None


def items(root) -> list:
    """One entry per thing: a prop with its FBX, OBJ and rendered picture is one 3D model."""
    root = Path(root)
    previews = root / ".grafit" / "previews"
    found, models = [], {}
    if (root / ".grafit-results").is_file():
        for test in sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink() and p.name != ".grafit"):
            for item in items(test):
                item.group = test.name
                found.append(item)
    files = outputs(root)
    for p in files:
        if p.suffix.lower() in MODELS:
            entry = models.get(p.stem)
            if entry is None:
                entry = models[p.stem] = Item(MODEL, p.stem, p, source=_existing(root / props.SCRIPT_DIR / (p.stem + ".py")))
                found.append(entry)
            if p.suffix.lower() in model3d.SUFFIXES:
                entry.mesh = entry.mesh or p
            elif entry.file.suffix.lower() != ".fbx":
                entry.file = p
    for p in files:
        if p.suffix.lower() not in PICTURES or (p.parent == previews and p.stem in models):
            continue
        stem, kind = p.stem, PICTURE
        for suffix, what in (("-plytka", BOARD), ("-schemat", SCHEMATIC)):
            if p.parent == previews and p.suffix == ".svg" and stem.endswith(suffix):
                stem, kind = stem[:-len(suffix)], what
        if kind == PICTURE:
            found.append(Item(kind, p.name, p, source=_existing(root / uimode.DESIGN_DIR / (stem + ".html"))))
        else:
            found.append(Item(kind, stem, p, board=_existing(root / "pcb" / stem / (stem + ".kicad_pcb")),
                              source=_existing(root / pcb.DESIGN_DIR / (stem + ".json"))))
    return found
