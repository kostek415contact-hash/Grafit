"""Project root, rules (.grafit/rules.json) and path sandboxing for the tools."""
import functools
import os
import re
from pathlib import Path

from ..core.config import atomic_write_json
from ..core.i18n import tr


class ToolError(Exception):
    """A tool failed in a way the model should be told about."""


@functools.lru_cache(maxsize=256)
def glob_to_regex(pat: str):
    i, out = 0, ""
    while i < len(pat):
        if pat.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pat.startswith("**", i):
            out += ".*"
            i += 2
        elif pat[i] == "*":
            out += "[^/]*"
            i += 1
        elif pat[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pat[i])
            i += 1
    return re.compile("^" + out + "$")


def match_any(rel: str, patterns) -> bool:
    return any(glob_to_regex(p).match(rel) for p in patterns)


BASE_IGNORE = [".git", "node_modules", "__pycache__", ".venv", "venv", ".idea", ".vs", ".grafit", ".kod"]
UNITY_IGNORE = ["Library", "Temp", "obj", "Logs", "Builds", "UserSettings"]
UNITY_PROTECTED = ["**/*.meta", "**/*.unity", "**/*.prefab", "**/*.asset"]
NOTES_FILES = ("PROJECT.md", "AGENTS.md", "CLAUDE.md")
# Hard blocks: enforced in code for every project; rules.json and approval cannot lift them.
BLOCKED_SUFFIXES = (".unity", ".prefab", ".meta", ".asset", ".mat", ".anim", ".controller",
                    ".overridecontroller", ".playable")
BLOCKED_DIRS = (".git", ".grafit", ".kod")


def find_unity_root(path: Path):
    """The folder itself or a parent that is a Unity project (the user may open just Assets)."""
    path = Path(path)
    for d in (path, *path.parents):
        if (d / "ProjectSettings" / "ProjectVersion.txt").is_file():
            return d
    return None


def unity_version(root: Path) -> str:
    f = Path(root) / "ProjectSettings" / "ProjectVersion.txt"
    try:
        m = re.search(r"m_EditorVersion:\s*(\S+)", f.read_text(encoding="utf-8", errors="replace"))
        return m.group(1) if m else ""
    except OSError:
        return "" if not f.exists() else "?"


def is_unity_file(full: Path) -> bool:
    """A serialized Unity file: inside a Unity project, paired with a .meta, or Unity YAML."""
    if not full.name.lower().endswith(BLOCKED_SUFFIXES):
        return False
    if find_unity_root(full.parent):
        return True
    if full.name.lower().endswith(".meta"):
        if full.with_name(full.name[:-5]).exists():
            try:
                return b"guid:" in full.read_bytes()[:500] or not full.exists()
            except OSError:
                return True
    elif full.with_name(full.name + ".meta").exists():
        return True
    try:
        with open(full, "rb") as f:
            head = f.read(200)
        return head.startswith(b"%YAML") and b"unity3d.com" in head
    except OSError:
        return False


MARKERS = (("package.json", "JavaScript / Node.js", ["dist", "build", ".next", "coverage"]),
           ("pyproject.toml", "Python", ["dist", "build", ".mypy_cache", ".pytest_cache", ".ruff_cache"]),
           ("requirements.txt", "Python", ["dist", "build", ".mypy_cache", ".pytest_cache"]),
           ("Cargo.toml", "Rust", ["target"]),
           ("go.mod", "Go", ["vendor"]),
           ("platformio.ini", "PlatformIO", [".pio"]),
           ("CMakeLists.txt", "C/C++ (CMake)", ["build", "cmake-build-debug", "cmake-build-release"]),
           ("pom.xml", "Java (Maven)", ["target"]),
           ("build.gradle", "Java / Kotlin (Gradle)", ["build", ".gradle"]))


def suggest_commands(root: Path) -> dict:
    """Likely test/build commands. They are only suggestions until the user saves them."""
    root = Path(root)
    for marker, test, build in (("Cargo.toml", "cargo test", "cargo build"), ("go.mod", "go test ./...", "go build ./..."),
                                ("package.json", "npm test", "npm run build"), ("platformio.ini", "pio test", "pio run"),
                                ("CMakeLists.txt", "ctest --test-dir build --output-on-failure", "cmake --build build"),
                                ("pyproject.toml", "python3 -m pytest -q", ""), ("requirements.txt", "python3 -m pytest -q", "")):
        if (root / marker).is_file():
            return {"test": test, "build": build}
    return {"test": "", "build": ""}


def detect_stacks(root: Path) -> tuple:
    """(names, extra ignored folders) based on marker files in the project root."""
    names, ignore = [], []
    for marker, name, dirs in MARKERS:
        if (Path(root) / marker).is_file():
            if name not in names:
                names.append(name)
            ignore += [d for d in dirs if d not in ignore]
    if any(Path(root).glob("*.sln")) or any(Path(root).glob("*.csproj")):
        if not is_unity(root):
            names.append(".NET")
            ignore += ["bin", "obj"]
    return names, ignore


def is_unity(root: Path) -> bool:
    return find_unity_root(root) is not None


def default_rules(root: Path) -> dict:
    unity = is_unity(root)
    log = Path.home() / ".config" / "unity3d" / "Editor.log"
    if unity and not log.exists():
        log = find_unity_root(root) / "Logs" / "Editor.log"
    return {
        "ignore_dirs": BASE_IGNORE + (UNITY_IGNORE if unity else []) + detect_stacks(root)[1],
        "protected": ["**/.git/**", ".grafit/**"] + (UNITY_PROTECTED if unity else []),
        "readonly": ["ProjectSettings/**"] if unity else [],
        "log_path": str(log) if unity and log.exists() else "",
        "docs": True,
    }


class Project:
    def __init__(self, root, rules: dict | None = None):
        self.root = Path(os.path.realpath(os.path.expanduser(str(root))))
        if not self.root.is_dir():
            raise ValueError(tr("Nie jest folderem: %s") % root)
        old = self.root / ".kod"
        if old.is_dir() and not old.is_symlink() and not (self.root / ".grafit").exists():
            try:
                old.rename(self.root / ".grafit")
            except OSError:
                pass
        self.rules = default_rules(self.root)
        try:
            import json
            stored = json.loads(self.rules_path.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                self.rules.update({k: v for k, v in stored.items() if k in self.rules})
        except (OSError, ValueError):
            pass
        if rules:
            self.rules.update(rules)

    @property
    def name(self) -> str:
        return self.root.name

    @property
    def kind(self) -> str:
        if is_unity(self.root):
            v = unity_version(find_unity_root(self.root))
            return "Unity " + v if v else "Unity"
        return ", ".join(detect_stacks(self.root)[0]) or tr("zwykły folder")

    @property
    def rules_path(self) -> Path:
        return self.root / ".grafit" / "rules.json"

    def ensure_kod(self) -> Path:
        d = self.root / ".grafit"
        d.mkdir(exist_ok=True)
        gi = d / ".gitignore"
        if not gi.exists():
            gi.write_text("backups/\n", encoding="utf-8")
        return d

    def save_rules(self) -> None:
        self.ensure_kod()
        atomic_write_json(self.rules_path, self.rules)

    def rel(self, real: Path) -> str:
        return Path(real).relative_to(self.root).as_posix() if Path(real) != self.root else "."

    def resolve(self, path: str) -> Path:
        """Absolute real path of a project-relative path; refuses anything outside the root."""
        if not isinstance(path, str) or not path.strip():
            raise ToolError("Missing path.")
        p = Path(path)
        real = Path(os.path.realpath(p if p.is_absolute() else self.root / p))
        if real != self.root and self.root not in real.parents:
            raise ToolError("Path is outside the project: %s" % path)
        return real

    def check_write(self, rel: str) -> None:
        full = self.root / rel
        parts = [x.lower() for x in full.relative_to(self.root).parts]
        if any(x in BLOCKED_DIRS for x in parts):
            raise ToolError("BLOCKED: files in %s can never be changed by the agent." % "/".join(BLOCKED_DIRS))
        if is_unity_file(full):
            raise ToolError("BLOCKED: %s is a Unity serialized file and can never be changed by the agent. "
                            "Do not try another way; tell the user to change it in the Unity Editor." % rel)
        unity = find_unity_root(full.parent)
        if unity and "projectsettings" in [x.lower() for x in full.relative_to(unity).parts]:
            raise ToolError("BLOCKED: ProjectSettings is read-only for the agent.")
        if match_any(rel, self.rules["protected"]):
            raise ToolError("Editing %s is blocked by the project rules (protected file)." % rel)
        if match_any(rel, self.rules["readonly"]):
            raise ToolError("%s is read-only according to the project rules." % rel)

    def is_ignored_dir(self, name: str) -> bool:
        # the program's own folders always: rules saved by an older version may not name them
        return name in BLOCKED_DIRS or name in self.rules["ignore_dirs"]

    def hidden(self, parent, name: str) -> bool:
        """Is this folder hidden from search? Also prunes Library etc. in Unity projects nested in the root."""
        if self.is_ignored_dir(name):
            return True
        parent = Path(parent)
        return (name in UNITY_IGNORE and parent != self.root
                and (parent / "ProjectSettings" / "ProjectVersion.txt").is_file())

    def notes(self) -> tuple:
        for n in NOTES_FILES:
            f = self.root / n
            if f.is_file():
                try:
                    return n, f.read_text(encoding="utf-8", errors="replace")[:4000]
                except OSError:
                    pass
        return "", ""
