"""UI mode: HTML mockups with a picture preview."""
import importlib.util
import shlex
import sys
from pathlib import Path

from . import props

DESIGN_DIR = "Tools/UI"
SHOT = Path(__file__).with_name("ui_shot.py")
INSTALL_HINT = "sudo dnf install python3-pyqt6-webengine"

UI_PROMPT = (
    "Mode: UI design. Create the mockup as ONE self-contained HTML file saved with create_file (or changed with "
    "edit_file) at " + DESIGN_DIR + "/<snake_case_name>.html: inline CSS only, no JavaScript, no external files, "
    "fonts or images, fixed layout for a 1280x720 screen, realistic sample text. If the project is Unity and the "
    "user asks for UI Toolkit, additionally write matching UXML and USS files under Assets/UI. "
    "Then describe the layout in two sentences.")


def engine_available() -> bool:
    return importlib.util.find_spec("PyQt6.QtWebEngineWidgets") is not None


def command(page: Path, png: Path, sandbox: bool, size=(1280, 720)) -> str:
    cmd = [sys.executable or "python3", str(SHOT), str(page), str(png), str(size[0]), str(size[1])]
    if sandbox:
        box = ["bwrap", "--die-with-parent", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
               "--tmpfs", "/tmp", "--unshare-net", "--setenv", "HOME", "/tmp"]
        for p in (SHOT.parent, page.parent):
            box += ["--ro-bind", str(p), str(p)]
        box += ["--bind", str(png.parent), str(png.parent)]
        cmd = box + cmd
    return shlex.join(cmd)


report = props.report
