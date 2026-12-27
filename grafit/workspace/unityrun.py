"""Making Unity compile after the model changed scripts: with the editor closed by running it without a window,
with it open through a small editor script that refreshes on request."""
import os
import shlex
from pathlib import Path

from .project import unity_version

HELPER = "Assets/Editor/GrafitRefresh.cs"
FLAG = "Temp/grafit-refresh"
HELPER_CODE = """// Created by Grafit: compiles changed scripts without you having to switch to the Unity window
using System.IO;
using UnityEditor;
using UnityEngine;

[InitializeOnLoad]
public static class GrafitRefresh
{
    static double next;

    static GrafitRefresh() { EditorApplication.update += Tick; }

    static void Tick()
    {
        if (EditorApplication.timeSinceStartup < next) return;
        next = EditorApplication.timeSinceStartup + 1;
        var flag = Path.Combine(Application.dataPath, "../Temp/grafit-refresh");
        if (EditorApplication.isPlaying || EditorApplication.isCompiling || !File.Exists(flag)) return;
        File.Delete(flag);
        AssetDatabase.Refresh();
    }
}
"""


def find_editor(unity: Path) -> str:
    """The Unity Hub editor of the version the project was saved with; "" when it is not installed."""
    version = unity_version(unity)
    editor = Path.home() / "Unity" / "Hub" / "Editor" / version / "Editor" / "Unity"
    return str(editor) if version and os.access(editor, os.X_OK) else ""


def _editor_running() -> bool:
    for process in Path("/proc").glob("[0-9]*"):
        try:
            if os.path.basename(os.readlink(process / "exe")) == "Unity":
                return True
        except OSError:
            continue
    return False


def editor_open(unity: Path) -> bool:
    """A lock file alone may be left over from a crash, so a Unity process has to be there too."""
    return (Path(unity) / "Temp" / "UnityLockfile").exists() and _editor_running()


def compile_command(editor: str, unity: Path, log: Path) -> str:
    return shlex.join([editor, "-batchmode", "-nographics", "-quit", "-projectPath", str(unity), "-logFile", str(log)])
