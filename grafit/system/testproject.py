"""A small throw-away project the test prompts work on, so tests never touch your own projects."""
import shutil
import subprocess
from pathlib import Path

FILES = {
    "ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 6000.7.0f1\n",
    "Assets/Scenes/Main.unity": "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!1 &1\nGameObject:\n  m_Name: Gracz\n",
    "Assets/Scripts/Player.cs": """using UnityEngine;

public class Player : MonoBehaviour
{
    public float speed = 5f;
    Rigidbody body;

    void Awake() { body = GetComponent<Rigidbody>(); }

    void Update()
    {
        float x = Input.GetAxis("Horizontal");
        transform.Translate(x * speed * Time.deltaTime, 0, 0);
    }

    void Jump()
    {
    }
}
""",
    "Assets/Scripts/Inventory.cs": """using System.Collections.Generic;

public class Inventory
{
    readonly List<string> items = new List<string>();

    public void Add(string item) { items.Add(item); }

    public bool Has(string item) { return items.Contains(item); }
}
""",
    "narzedzia/licz.py": '''def srednia(liczby):
    """Średnia z listy; dla pustej listy 0."""
    return sum(liczby) / len(liczby)


def suma_parzystych(liczby):
    return sum(x for x in liczby if x % 2 == 1)
''',
    "check.py": """from narzedzia.licz import srednia, suma_parzystych

assert srednia([2, 4]) == 3
assert srednia([]) == 0, "pusta lista"
assert suma_parzystych([1, 2, 3, 4]) == 6, "suma parzystych"
print("OK")
""",
    "CLAUDE.md": "# Zasady projektu\n- Komentarze w kodzie pisz po polsku.\n",
    "ROADMAP.md": "# Roadmapa\n\n## Teraz\n- [ ] Dodać skok graczowi\n\n## Następne\n- [ ] Dodać usuwanie z ekwipunku\n\n"
                  "## Zrobione\n",
    ".claude/commands/powitaj.md": "---\ndescription: Przywitaj się po polsku\n---\nPrzywitaj się jednym zdaniem po polsku. $ARGUMENTS\n",
    ".claude/skills/komentarze/SKILL.md": "---\nname: komentarze\ndescription: Jak pisać komentarze w tym projekcie\n---\n"
                                          "Każdy komentarz zaczynaj od słowa UWAGA i pisz po polsku.\n",
    ".gitignore": ".grafit/\n__pycache__/\n",
}


def folder() -> Path:
    return Path.home() / "Grafit-test"


def create(target: Path | None = None) -> Path:
    """Make the folder. An existing one is left exactly as it is."""
    target = target or folder()
    if target.exists():
        return target
    for rel, content in FILES.items():
        path = target / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    if shutil.which("git"):
        git = ["git", "-C", str(target), "-c", "user.name=Grafit", "-c", "user.email=grafit@localhost",
               "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "Projekt testowy"]):
            subprocess.run(git + args, capture_output=True, timeout=30)
    return target
