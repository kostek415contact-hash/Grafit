"""Running code that the model wrote with limits, using bubblewrap: no network, the home folder hidden."""
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from .project import find_unity_root

# sockets (session bus, ssh agent, docker) and other drives stay out of reach
HIDDEN = ("/run", "/mnt", "/media")
# tools installed in the home folder that need more than their bin folder
TOOL_HOMES = (".nvm", ".volta", ".asdf", ".bun", ".cargo")


def sandbox_works() -> bool:
    if not shutil.which("bwrap"):
        return False
    try:
        return subprocess.run(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--unshare-net", "true"],
                              capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def hide(home: Path) -> list:
    """Arguments that empty the home folder, /tmp and the places with sockets and other drives."""
    args = ["--tmpfs", "/tmp", "--tmpfs", str(home)]
    for hidden in HIDDEN:
        if os.path.isdir(hidden):
            args += ["--tmpfs", hidden]
    return args


def programs(home: Path, path: str) -> list:
    """Arguments that bring back, read-only, the programs on PATH that live in the home folder."""
    args = []
    for d in path.split(os.pathsep):
        p = Path(d)
        if not d or not p.is_dir():
            continue
        real = p.resolve()
        if real == home or home not in real.parents:
            continue
        parts = real.relative_to(home).parts
        top = home / parts[0] if parts[0] in TOOL_HOMES else real
        args += ["--ro-bind", str(top), str(top)]
    rustup = home / ".rustup"
    if rustup.is_dir():
        args += ["--ro-bind", str(rustup), str(rustup)]
    return args


def protected_folders(root: Path) -> list:
    """What a test or a build must not change: Git, Grafit's own files, and in Unity the scenes and settings."""
    found = [root / ".git", root / ".grafit"]
    nested = [p for p in root.iterdir() if p.is_dir() and not p.is_symlink()]
    for folder in [find_unity_root(root) or root, *nested]:
        if (folder / "ProjectSettings" / "ProjectVersion.txt").is_file():
            found += [folder / "Assets", folder / "ProjectSettings", folder / "Packages"]
    return [p for p in found if p.is_dir() and not p.is_symlink() and (p == root or root in p.parents)]


def wrap(command: str, root) -> str:
    """The project's test or build command inside the sandbox, or "" when that cannot be done."""
    root, home = Path(root).resolve(), Path.home().resolve()
    if not sandbox_works() or root == home or root in home.parents:
        return ""
    path = os.environ.get("PATH", "/usr/bin:/bin")
    cmd = ["bwrap", "--die-with-parent", "--unshare-net", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc"]
    cmd += hide(home) + programs(home, path) + ["--bind", str(root), str(root)]
    for folder in protected_folders(root):
        cmd += ["--ro-bind", str(folder), str(folder)]
    cmd += ["--clearenv", "--setenv", "PATH", path, "--setenv", "HOME", str(home),
            "--setenv", "LANG", os.environ.get("LANG", "C.UTF-8"), "--chdir", str(root)]
    return shlex.join(cmd + ["bash", "-c", command])
