"""Running a plugin's program with limits: bubblewrap, when it is installed."""
import os
import shutil
from pathlib import Path

from ..core.paths import data_dir
from .plugins import installed_dir
from ..workspace import isolate
from ..workspace.isolate import sandbox_works
from ..core.i18n import tr
from . import mcp


# ---------- the sandbox
def sandbox(argv: list, pid: str, project: str, env: dict, network: bool) -> tuple:
    """(command, environment) running argv with the home folder hidden and the project read-only."""
    if not sandbox_works():
        raise mcp.ExtError(tr("brak piaskownicy (bwrap). Zainstaluj: sudo dnf install bubblewrap"))
    home = Path.home().resolve()
    files = (installed_dir() / pid / "files").resolve()
    own = (data_dir() / "plugin-home" / pid).resolve()
    own.mkdir(parents=True, exist_ok=True)
    files.mkdir(parents=True, exist_ok=True)
    path = os.environ.get("PATH", "/usr/bin:/bin")
    cmd = ["bwrap", "--die-with-parent", "--new-session", "--unshare-pid", "--ro-bind", "/", "/",
           "--dev", "/dev", "--proc", "/proc", *isolate.hide(home)]
    if os.path.isdir("/run/systemd/resolve"):
        cmd += ["--ro-bind", "/run/systemd/resolve", "/run/systemd/resolve"]       # DNS on Fedora
    cmd += isolate.programs(home, path)
    cmd += ["--bind", str(own), str(own), "--ro-bind", str(files), str(files)]
    if project:
        root = Path(project).resolve()
        if root != home and root not in home.parents:
            cmd += ["--ro-bind", str(root), str(root), "--chdir", str(root)]
    if not network:
        cmd.append("--unshare-net")
    clean = {"PATH": path, "HOME": str(own), "LANG": os.environ.get("LANG", "C.UTF-8"),
             "CLAUDE_PLUGIN_ROOT": str(files), "CLAUDE_PROJECT_DIR": str(project or "")}
    clean.update({k: str(v) for k, v in env.items()})
    return cmd + argv, clean


def can_sandbox() -> bool:
    return bool(shutil.which("bwrap")) and sandbox_works()
