from grafit.workspace import docs
from grafit.workspace.apisummary import Summarizer, file_symbols, START, END
from grafit.workspace.project import Project
from grafit.workspace.tools import ToolBox

CS = '''using UnityEngine;
namespace Game {
  public class Player : MonoBehaviour
  {
    [SerializeField] private float speed = 5f;   // comment { with brace
    public int Health { get; private set; }
    string label = "a { b ; c";
    void Update()
    {
        var local = 1;
        if (local > 0) { Debug.Log("x"); }
    }
    public void Jump(float force,
                     bool twice = false) { int z = 0; }
    enum State { Idle, Run }
  }
}
'''
INO = '''#include <Wire.h>
#define PIN 5
const int LED = 13;
struct Cfg { int a; float b; };
void setup() {
  Serial.begin(9600);
}
static float readVolts(int ch) { return 0; }
'''
PY = '''import os
LIMIT: int = 3
class A(B):
    x = 1
    def __init__(self, v):
        self.value = v
    def run(self, n=1) -> int:
        local = 2
        return local
def helper(*a, **k):
    pass
'''
TS = '''import x from "y";
export interface User { id: number; name: string; }
export class Store {
  private items: User[] = [];
  add(u: User): void { const t = 1; }
}
export function load(path: string) { return null; }
'''


def texts(tmp_path, name, src):
    (tmp_path / name).write_text(src)
    return [t for _, _, t in file_symbols(tmp_path / name)]


def test_csharp_members_without_locals(tmp_path):
    t = "\n".join(texts(tmp_path, "Player.cs", CS))
    for want in ("class Player : MonoBehaviour", "[SerializeField] private float speed = 5f", "public int Health",
                 "void Update()", "public void Jump(float force, bool twice = false)", "string label", "enum State", "Idle, Run"):
        assert want in t, (want, t)
    for no in ("local", "Debug.Log", "using", "int z", "comment"):
        assert no not in t, (no, t)


def test_arduino_python_typescript(tmp_path):
    t = "\n".join(texts(tmp_path, "a.ino", INO))
    assert "#define PIN 5" in t and "const int LED = 13" in t and "void setup()" in t and "int a" in t
    assert "readVolts(int ch)" in t and "Serial.begin" not in t
    t = texts(tmp_path, "a.py", PY)
    assert "LIMIT: int" in t and "class A(B)" in t and "self.value" in t and "def run(self, n=1) -> int" in t
    assert "local" not in "".join(t)
    t = "\n".join(texts(tmp_path, "a.ts", TS))
    assert "interface User" in t and "private items: User[] = []" in t and "add(u: User): void" in t
    assert "export function load(path: string)" in t and "const t" not in t


def test_summary_file_keeps_hand_written_text(tmp_path):
    (tmp_path / "a.py").write_text(PY)
    (tmp_path / "API_SUMMARY.md").write_text("# Moje\n\nNotatka ręczna.\n")
    s = Summarizer(Project(tmp_path))
    s.write_file()
    first = (tmp_path / "API_SUMMARY.md").read_text()
    assert "Notatka ręczna." in first and START in first and END in first and "class A(B)" in first
    (tmp_path / "a.py").write_text("def nowa():\n    pass\n")
    s.write_file()
    second = (tmp_path / "API_SUMMARY.md").read_text()
    assert "def nowa()" in second and "class A(B)" not in second and second.count(START) == 1
    assert "Notatka ręczna." in second


def test_api_summary_tool(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").write_text(PY)
    t = ToolBox(Project(tmp_path))
    r = t.execute("api_summary", {"path": "src"})
    assert "### src/a.py" in r.text and r.ui == "1 plików"


def test_docs_created_once_and_read_in_order(tmp_path):
    p = Project(tmp_path)
    assert docs.ensure(p) == ["CLAUDE.md", "ROADMAP.md"]
    (tmp_path / "CLAUDE.md").write_text("MOJE ZASADY")
    assert docs.ensure(p) == []
    (tmp_path / "GAME_DESIGN.md").write_text("WYGLAD " + "x" * 9000)
    c = docs.context(p)
    assert c.index("MOJE ZASADY") < c.index("Roadmap") < c.index("WYGLAD")
    assert "file continues" in c and len(c) < 10000


def test_docs_do_not_follow_links_out(tmp_path):
    (tmp_path / "secret").write_text("TAJNE")
    root = tmp_path / "p"
    root.mkdir()
    (root / "CLAUDE.md").symlink_to(tmp_path / "secret")
    (root / "API_SUMMARY.md").symlink_to(tmp_path / "secret")
    p = Project(root)
    docs.ensure(p)
    assert "TAJNE" not in docs.context(p)
    try:
        Summarizer(p).write_file()
    except OSError:
        pass
    assert (tmp_path / "secret").read_text() == "TAJNE"
