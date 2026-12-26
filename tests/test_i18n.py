"""Every text wrapped in tr() has an English version with the same placeholders."""
import ast
import re
from pathlib import Path

from grafit.core.en import EN

HOLE = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?[sdifr%]|\{\w*\}")


def wrapped():
    for path in sorted((Path(__file__).parent.parent / "grafit").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr" and node.args \
                    and isinstance(node.args[0], ast.Constant):
                yield path.name, node.args[0].value


def test_english_is_complete():
    missing = [(f, t) for f, t in wrapped() if t not in EN]
    assert not missing


def test_placeholders_match():
    bad = [k for k, v in EN.items() if sorted(HOLE.findall(k)) != sorted(HOLE.findall(v))]
    assert not bad
