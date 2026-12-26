"""Git for the project folder. Everything here runs only because the user clicked something."""
import os
import shutil
import subprocess
import time
from pathlib import Path
from ..core.i18n import tr

MAX_DIFF = 200_000


class GitError(Exception):
    pass


def run(root, *args, hooks: bool = False, timeout: int = 60, ok=(0,)) -> str:
    if not shutil.which("git"):
        raise GitError(tr("nie znaleziono programu git (sudo dnf install git)"))
    cmd = ["git", "-C", str(root), "-c", "core.quotepath=false", "-c", "core.fsmonitor=false"]
    if not hooks:                      # a hook may be a project file, which the model can edit
        cmd += ["-c", "core.hooksPath=/dev/null"]
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_EDITOR="true", GIT_LITERAL_PATHSPECS="1")
    try:
        done = subprocess.run(cmd + list(args), capture_output=True, timeout=timeout, env=env,
                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise GitError(tr("git nie odpowiada (limit %d s)") % timeout) from None
    if done.returncode not in ok:
        raise GitError(done.stderr.decode("utf-8", "replace").strip()[-400:] or tr("git: błąd %d") % done.returncode)
    return done.stdout.decode("utf-8", "replace")


def is_repo(root) -> bool:
    try:
        return run(root, "rev-parse", "--is-inside-work-tree").strip() == "true"
    except GitError:
        return False


def branch(root) -> str:
    return run(root, "branch", "--show-current").strip() or tr("(bez gałęzi)")


def changes(root) -> list:
    """[(state, path relative to the project)], state: "nowy", "zmieniony", "usunięty", "przeniesiony"."""
    prefix = run(root, "rev-parse", "--show-prefix").strip()
    raw = run(root, "--no-optional-locks", "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", ".")
    parts, out, i = raw.split("\0"), [], 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        code, path = entry[:2], entry[3:]
        if "R" in code or "C" in code:
            i += 1                                     # the old name follows
        if not path.startswith(prefix):
            continue
        rel = path[len(prefix):]
        if rel.startswith(".grafit/"):
            continue
        state = (tr("nowy") if code == "??" or "A" in code else tr("usunięty") if "D" in code
                 else tr("przeniesiony") if "R" in code else tr("zmieniony"))
        out.append((state, rel))
    return out


def _tracked(root, rel: str) -> bool:
    return bool(run(root, "ls-tree", "--name-only", "HEAD", "--", rel, ok=(0, 128)).strip())


def diff(root, rel: str) -> str:
    if _tracked(root, rel):
        text = run(root, "diff", "--no-ext-diff", "--no-textconv", "HEAD", "--", rel)
    else:
        path = Path(root) / rel
        if path.is_symlink() or not path.is_file():
            return ""
        data = path.read_bytes()[:MAX_DIFF]
        if b"\0" in data[:8192]:
            return tr("(plik binarny)")
        text = "\n".join("+" + line for line in data.decode("utf-8", "replace").splitlines())
    return text[:MAX_DIFF]


def review_text(root, paths: list, limit: int = 14000) -> str:
    """The differences of the chosen files, cut to what a small model can read."""
    parts, left = [], limit
    for i, rel in enumerate(paths):
        text = diff(root, rel)
        share = max(left // (len(paths) - i), 0)
        if len(text) > share:
            text = text[:share] + "\n[... cut, read the file %s for the rest]" % rel
        left -= min(len(text), share)
        parts.append(text)
    return "\n".join(parts)


def auto_message(paths: list) -> str:
    """A plain description for when you do not want to write one."""
    names = [p.rsplit("/", 1)[-1] for p in paths]
    more = tr(" i jeszcze %d") % (len(names) - 3) if len(names) > 3 else ""
    return tr("Zmiany: %s") % (", ".join(names[:3]) + more)


def has_remote(root) -> bool:
    try:
        return bool(run(root, "remote").strip())
    except GitError:
        return False


def merge(root, name: str, hooks: bool = False) -> None:
    """Bring another branch into the current one. On a conflict nothing stays half merged."""
    if name.startswith("-"):
        raise GitError(tr("zła nazwa gałęzi"))
    try:
        run(root, "merge", "--no-edit", name, hooks=hooks)
    except GitError as e:
        try:
            run(root, "merge", "--abort")
        except GitError:
            raise e from None                       # it never started
        raise GitError(tr("obie gałęzie zmieniły to samo miejsce, scalenie przerwane")) from None


def delete_branch(root, name: str) -> None:
    """Git refuses when the branch has work that was not merged anywhere."""
    if name.startswith("-"):
        raise GitError(tr("zła nazwa gałęzi"))
    run(root, "branch", "-d", name)


def commit(root, paths: list, message: str, hooks: bool = False) -> str:
    if not message.strip():
        raise GitError(tr("wpisz opis commita"))
    if not paths:
        raise GitError(tr("zaznacz przynajmniej jeden plik"))
    run(root, "add", "-A", "--", *paths)
    run(root, "commit", "-m", message.strip(), "--", *paths, hooks=hooks)
    return run(root, "log", "-1", "--format=%h %s").strip()


def discard(root, rel: str) -> str:
    """Back to the last commit. What is lost is first copied to .grafit/backups."""
    path = Path(root) / rel
    saved = ""
    if path.is_file() and not path.is_symlink():
        folder = Path(root) / ".grafit" / "backups" / "git"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / ("%d-%s" % (int(time.time() * 1000), rel.replace("/", "__")))
        shutil.copy2(path, target)
        saved = target.relative_to(root).as_posix()
    if _tracked(root, rel):
        run(root, "checkout", "HEAD", "--", rel)
    else:
        run(root, "rm", "--cached", "--force", "--quiet", "--ignore-unmatch", "--", rel)
        path.unlink(missing_ok=True)
    return saved


def history(root, count: int = 8) -> list:
    return run(root, "log", "-%d" % count, "--format=%h  %s  (%cr)", "--", ".", ok=(0, 128)).splitlines()


def init(root):
    run(root, "init")
    ignore = Path(root) / ".gitignore"
    if not ignore.exists():
        unity = (Path(root) / "ProjectSettings" / "ProjectVersion.txt").is_file()
        ignore.write_text(("Library/\nTemp/\nObj/\nLogs/\nBuild/\nBuilds/\nUserSettings/\n" if unity else "")
                          + ".grafit/\n", encoding="utf-8")


def branches(root) -> list:
    """Local branches, then those that exist only on the server."""
    local = run(root, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()
    far = [n.split("/", 3)[3] for n in run(root, "for-each-ref", "--format=%(refname)", "refs/remotes").splitlines()]
    return local + sorted({n for n in far if n != "HEAD" and n not in local})


def switch(root, name: str, create: bool = False, hooks: bool = False) -> str:
    """Git itself refuses when switching would overwrite your uncommitted changes."""
    name = name.strip()
    if not name or name.startswith("-"):
        raise GitError(tr("zła nazwa gałęzi"))
    run(root, "check-ref-format", "--branch", name)
    run(root, "switch", *(["-c"] if create else []), name, hooks=hooks)
    return name


def pull(root, hooks: bool = False) -> str:
    """Only a plain fast-forward: never a merge you did not ask for."""
    out = run(root, "pull", "--ff-only", hooks=hooks, timeout=120)
    return tr("nic nowego") if "up to date" in out else tr("pobrano zmiany")


def push(root, hooks: bool = False) -> str:
    run(root, "push", hooks=hooks, timeout=120)
    return tr("wysłano")
