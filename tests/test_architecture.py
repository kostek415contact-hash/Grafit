"""The layers of the code. A package may use itself and the packages below it, never one above."""
import ast
import importlib
import inspect
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "grafit"
LAYERS = [("core",), ("llm", "workspace", "chat"), ("modes",), ("extensions",), ("agent",), ("system",), ("ui",)]
LEVEL = {name: i for i, names in enumerate(LAYERS) for name in names}
TOP = ("__init__.py", "__main__.py")


def imports(path):
    """Dotted names inside grafit that a file imports."""
    parts = path.relative_to(ROOT).with_suffix("").parts
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.level:
            base = list(parts[:len(parts) - node.level])
            base += node.module.split(".") if node.module else []
            for alias in node.names:
                yield base + [alias.name]


def modules():
    return [p for p in ROOT.rglob("*.py") if not (p.parent == ROOT and p.name in TOP)]


def test_every_module_lives_in_a_layer():
    assert not [str(p) for p in modules() if p.relative_to(ROOT).parts[0] not in LEVEL]


def test_no_package_uses_one_above_it():
    bad = []
    for path in modules():
        mine = path.relative_to(ROOT).parts[0]
        for target in imports(path):
            other = target[0] if target else ""
            if other in LEVEL and other != mine and LEVEL[other] >= LEVEL[mine]:
                bad.append("%s uses %s" % (path.relative_to(ROOT), ".".join(target)))
    assert not bad, "\n".join(sorted(set(bad)))


def test_only_the_interface_uses_widgets():
    scripts = {"ui_shot.py"}                       # runs as its own process
    bad = [str(p.relative_to(ROOT)) for p in modules()
           if p.relative_to(ROOT).parts[0] != "ui" and p.name not in scripts
           and ("PyQt6.QtWidgets" in p.read_text(encoding="utf-8") or "PyQt6.QtGui" in p.read_text(encoding="utf-8"))]
    assert not bad


def test_every_name_taken_from_a_module_exists():
    """A moved class leaves "module.Name" behind that only fails when that line runs."""
    bad = []
    for path in modules():
        parts = path.relative_to(ROOT).with_suffix("").parts
        if path.name in ("ui_shot.py", "blender_prop.py", "blender_obj.py", "board.py"):
            continue                                           # need WebEngine, Blender or pcbnew
        module = importlib.import_module(".".join(("grafit",) + parts).removesuffix(".__init__"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                base = getattr(module, node.value.id, None)
                if inspect.ismodule(base) and base.__name__.startswith("grafit") and not hasattr(base, node.attr):
                    bad.append("%s: %s.%s" % (path.relative_to(ROOT), node.value.id, node.attr))
    assert not bad, "\n".join(bad)


def test_files_stay_small():
    """A file that grows past this has two subjects; split it. (en.py is one long table of translations.)"""
    long = {str(p.relative_to(ROOT)): n for p in modules() if p.name != "en.py"
            for n in [len(p.read_text(encoding="utf-8").splitlines())] if n > 400}
    assert not long, long
