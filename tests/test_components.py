"""The main window is made of parts (grafit/ui/window/). Each part keeps its own state; this checks that the
borders stay where they are: the window holds only shared services and the parts, a part declares its
state in __init__, and nobody uses a name that the part it asks does not have."""
import ast
from pathlib import Path

from PyQt6.QtWidgets import QMainWindow

UI = Path(__file__).resolve().parent.parent / "grafit" / "ui"
MAIN = UI / "main_window.py"
SERVICES = {"cfg", "store", "stats", "logs", "downloads", "server"}


def tree(path):
    return ast.parse(path.read_text(encoding="utf-8"))


def stored(node):
    """Names written as self.<name> = ... anywhere under a node."""
    return {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store)
            and isinstance(n.value, ast.Name) and n.value.id == "self"}


def parts():
    """{attribute of the window: class of the part}"""
    classes = {c.name: c for f in (UI / "window").glob("*.py") for c in tree(f).body if isinstance(c, ast.ClassDef)
               and any(getattr(b, "id", "") == "Component" for b in c.bases)}
    made = {}
    for n in ast.walk(tree(MAIN)):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") in classes:
            made[n.targets[0].attr] = classes[n.value.func.id]
    assert len(made) == len(classes), "every part is created by the window"
    return made


def members(cls):
    names = {f.name for f in cls.body if isinstance(f, ast.FunctionDef)}
    names |= {t.id for a in cls.body if isinstance(a, ast.Assign) for t in a.targets if isinstance(t, ast.Name)}
    return names | stored(cls) | {"app", "ui"}


def is_window(node):
    """self.app, self.win, win or app.win: an expression that means the main window."""
    if isinstance(node, ast.Name):
        return node.id == "win"
    return (isinstance(node, ast.Attribute) and node.attr in ("app", "win")
            and isinstance(node.value, ast.Name) and node.value.id == "self")


def test_window_holds_only_services_and_parts():
    assert stored(tree(MAIN)) - SERVICES - set(parts()) == set()


def test_parts_declare_their_state_in_init():
    bad = []
    for attr, cls in parts().items():
        if attr == "ui":
            continue                               # the widgets are built in steps by its build methods
        init = next((stored(f) for f in cls.body if isinstance(f, ast.FunctionDef) and f.name == "__init__"), set())
        bad += ["%s.%s" % (attr, name) for name in sorted(stored(cls) - init - {"app"})]
    assert not bad, "\n".join(bad)


def test_every_name_asked_of_the_window_exists():
    made = parts()
    known = {attr: members(cls) for attr, cls in made.items()}
    window = SERVICES | set(made) | set(dir(QMainWindow))
    bad = []
    for path in UI.rglob("*.py"):
        for n in ast.walk(tree(path)):
            if not isinstance(n, ast.Attribute):
                continue
            if is_window(n.value) and n.attr not in window:
                bad.append("%s:%d window.%s" % (path.relative_to(UI), n.lineno, n.attr))
            owner = n.value
            if isinstance(owner, ast.Attribute) and owner.attr in known:
                mine = owner.attr == "ui" and isinstance(owner.value, ast.Name) and owner.value.id == "self" \
                    and UI / "window" in path.parents
                if (is_window(owner.value) or mine) and n.attr not in known[owner.attr]:
                    bad.append("%s:%d %s.%s" % (path.relative_to(UI), n.lineno, owner.attr, n.attr))
    assert not bad, "\n".join(bad)
