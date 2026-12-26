"""Taking a picture of the screen with the desktop's own tool (Spectacle on KDE)."""
import shutil

REGION, SCREEN = "region", "screen"


def command(mode: str, target: str) -> list:
    """The program and arguments that save a screenshot to target, or [] when there is no tool."""
    if shutil.which("spectacle"):
        return ["spectacle", "-b", "-n", "-r" if mode == REGION else "-f", "-o", target]
    if shutil.which("gnome-screenshot"):
        return ["gnome-screenshot"] + (["-a"] if mode == REGION else []) + ["-f", target]
    return []
