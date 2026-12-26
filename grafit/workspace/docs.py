"""Project documents: instructions, roadmap, design. Read first, created when missing."""
from pathlib import Path
from ..core.i18n import tr

INSTRUCTIONS = ("CLAUDE.md", "AGENTS.md")
ROADMAP = ("ROADMAP.md",)
DESIGN = ("GAME_DESIGN.md", "DESIGN.md", "PROJECT_DESIGN.md", "PROJECT.md")

CLAUDE_TEMPLATE = tr("""# Zasady projektu

Model czyta ten plik jako pierwszy. Uzupełnij go.

## O projekcie
- Projekt: {name} ({kind})

## Zasady pracy
- Czytaj ROADMAP.md, żeby wiedzieć, na jakim etapie jest projekt.
- Zanim przeczytasz cały plik, sprawdź jego symbole w API_SUMMARY.md (narzędzie api_summary).
- Rób małe, punktowe zmiany.
- Po skończonym zadaniu zaktualizuj ROADMAP.md.
""")

ROADMAP_TEMPLATE = tr("""# Roadmap – {name}

## Teraz
- [ ] (opisz bieżące zadanie)

## Następne

## Zrobione
""")


def find(root: Path, names) -> Path | None:
    for n in names:
        f = Path(root) / n
        if f.is_file():
            return f
    return None


def is_design(rel: str) -> bool:
    """The design document holds the user's decisions: it is changed only after asking, in every mode."""
    return rel.rsplit("/", 1)[-1].lower() in [n.lower() for n in DESIGN]


def ensure(project) -> list:
    """Create missing CLAUDE.md and ROADMAP.md. Existing files are never touched."""
    made = []
    for names, template in ((INSTRUCTIONS, CLAUDE_TEMPLATE), (ROADMAP, ROADMAP_TEMPLATE)):
        if find(project.root, names):
            continue
        f = project.root / names[0]
        if f.is_symlink():
            continue
        try:
            with open(f, "x", encoding="utf-8") as h:
                h.write(template.format(name=project.name, kind=project.kind))
            made.append(f.name)
        except OSError:
            pass
    return made


def context(project, limit: int = 9000) -> str:
    """The documents for the system prompt: instructions first, then roadmap, then design."""
    parts, left = [], limit
    for title, names, cap in (("Project instructions", INSTRUCTIONS, 4000), ("Roadmap", ROADMAP, 3000),
                              ("Design", DESIGN, 3000)):
        f = find(project.root, names)
        if not f or left <= 200:
            continue
        try:
            real = project.resolve(f.name)           # refuses links that leave the project
            text = real.read_text(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            continue
        cap = min(cap, left)
        more = "\n[… file continues, use read_file]" if len(text) > cap else ""
        parts.append("## %s (%s)\n%s%s" % (title, f.name, text[:cap], more))
        left -= min(len(text), cap)
    return "\n\n".join(parts)
