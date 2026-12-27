"""3D prop mode: the model writes a Blender script, the app runs it (sandboxed, with consent)."""
import glob
import os
import shlex
import shutil
from pathlib import Path

from ..workspace import isolate
from ..workspace.isolate import sandbox_works  # noqa: F401 - used from here
from ..workspace.project import find_unity_root

SCRIPT_DIR = "Tools/Props"
WRAPPER = Path(__file__).with_name("blender_prop.py")
FLATPAK = "flatpak:org.blender.Blender"

PROP_PROMPT = (
    "Mode: 3D prop. Create the prop as ONE Blender Python script saved with create_file (or changed with "
    "edit_file) at " + SCRIPT_DIR + "/<snake_case_name>.py. Use only bpy, bmesh, mathutils and math. Units are "
    "metres, real-world size, origin at the centre of the base (nothing below z=0). primitive_cube_add(size=1) makes "
    "a cube with 1 m sides: scale it by the full width, depth and height, not by half. Build from primitives and "
    "simple modifiers. An object used only for collision has 'Collider' in its name. Visible faces of two parts never lie in the same plane: a panel, frame or label sticks out "
    "at least 2 mm from the surface under it. Give each part a clear object name and a simple coloured material, keep it low-poly. "
    "Do not export, render, delete files, read other files or use the network: the app does export and preview. "
    "Ask nothing else to be run; after writing the script, describe the prop in two sentences.")

UNITY_SCRIPT = "Assets/Editor/GrafitPrefabBuilder.cs"
UNITY_BUILDER = """// Created by Grafit. Menu: Tools > Grafit > Build prefabs from Assets/Props
using System.IO;
using UnityEditor;
using UnityEngine;

public static class GrafitPrefabBuilder
{
    [MenuItem("Tools/Grafit/Build prefabs from Assets\\u2215Props")]
    public static void Build()
    {
        const string source = "Assets/Props";
        const string target = "Assets/Props/Prefabs";
        if (!AssetDatabase.IsValidFolder(source)) { Debug.LogWarning("No Assets/Props folder."); return; }
        if (!AssetDatabase.IsValidFolder(target)) AssetDatabase.CreateFolder(source, "Prefabs");
        int made = 0;
        foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { source }))
        {
            var path = AssetDatabase.GUIDToAssetPath(guid);
            var prefabPath = target + "/" + Path.GetFileNameWithoutExtension(path) + ".prefab";
            if (File.Exists(prefabPath)) continue;   // existing prefabs are never overwritten
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(model);
            var renderers = instance.GetComponentsInChildren<Renderer>();
            if (renderers.Length > 0 && instance.GetComponentInChildren<Collider>(true) == null)
            {
                var bounds = renderers[0].bounds;
                foreach (var r in renderers) bounds.Encapsulate(r.bounds);
                var box = instance.AddComponent<BoxCollider>();
                box.center = instance.transform.InverseTransformPoint(bounds.center);
                var scale = instance.transform.lossyScale;
                var size = instance.transform.InverseTransformVector(bounds.size);
                box.size = new Vector3(Mathf.Abs(size.x), Mathf.Abs(size.y), Mathf.Abs(size.z));
            }
            PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
            Object.DestroyImmediate(instance);
            made++;
        }
        AssetDatabase.SaveAssets();
        Debug.Log("Grafit: created " + made + " prefab(s).");
    }
}

// Objects with "Collider" in their name become real colliders as soon as the model is imported
public class GrafitColliderImport : AssetPostprocessor
{
    public override uint GetVersion() => 1;

    void OnPostprocessModel(GameObject root)
    {
        if (!assetPath.StartsWith("Assets/Props/")) return;
        foreach (var part in root.GetComponentsInChildren<Transform>(true))
        {
            if (part == root.transform || part.name.IndexOf("collider", System.StringComparison.OrdinalIgnoreCase) < 0) continue;
            var filter = part.GetComponent<MeshFilter>();
            if (filter == null || filter.sharedMesh == null) continue;
            var bounds = filter.sharedMesh.bounds;
            var renderer = part.GetComponent<MeshRenderer>();
            if (renderer != null) Object.DestroyImmediate(renderer);
            Object.DestroyImmediate(filter);
            var box = part.gameObject.AddComponent<BoxCollider>();
            box.center = bounds.center;
            box.size = bounds.size;
            part.gameObject.SetActive(true);
        }
    }
}
"""


def find_blender(configured: str = "") -> str:
    """Path to Blender (or the flatpak marker), '' if not found."""
    if configured:
        if configured == FLATPAK:
            return configured
        return shutil.which(os.path.expanduser(configured)) or ""
    found = shutil.which("blender")
    if found:
        return found
    for pattern in ("~/.local/share/Steam/steamapps/common/Blender/blender",
                    "/mnt/*/Steam/steamapps/common/Blender/blender",
                    "/mnt/*/SteamLibrary/steamapps/common/Blender/blender", "/opt/blender*/blender",
                    "~/blender*/blender", "~/Aplikacje/blender*/blender"):
        for p in sorted(glob.glob(os.path.expanduser(pattern)), reverse=True):
            if os.access(p, os.X_OK):
                return p
    for base in ("/var/lib/flatpak/app", os.path.expanduser("~/.local/share/flatpak/app")):
        if os.path.isdir(os.path.join(base, "org.blender.Blender")):
            return FLATPAK
    return ""


def outputs(project_root: Path, script_rel: str) -> tuple:
    """(fbx, preview png) for a prop script."""
    root = Path(project_root)
    name = Path(script_rel).stem
    unity = find_unity_root(root)
    folder = (root / "Assets" / "Props") if unity == root else (root / "props")
    return folder / (name + ".fbx"), root / ".grafit" / "previews" / (name + ".png")


def stage(project_root: Path, script_rel: str) -> Path:
    """An empty folder for one run: the script writes here and nowhere else."""
    folder = Path(project_root) / ".grafit" / "stage" / Path(script_rel).stem
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    return folder


def publish(folder: Path, fbx: Path, png: Path) -> None:
    """Only the model, its plain copy and the picture leave the stage. A link is never followed.
    Nothing of the old version stays, also a file this run did not make; Unity's .meta files are left alone."""
    wanted = [(fbx.name, fbx)] + [(png.stem + ext, png.with_suffix(ext)) for ext in (".png", ".obj", ".mtl")]
    for _name, target in wanted:
        target.unlink(missing_ok=True)
    for name, target in wanted:
        source = folder / name
        if source.is_file() and not source.is_symlink():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


def _closed() -> list:
    """The start of a bwrap command: no network, nothing to write, home and sockets hidden."""
    return ["bwrap", "--die-with-parent", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
            *isolate.hide(Path.home().resolve()), "--unshare-net", "--setenv", "HOME", "/tmp"]


def command(blender: str, script: Path, fbx: Path, png: Path, sandbox: bool) -> str:
    """Shell command. In the sandbox the disk is read-only except two output folders, and there is no network."""
    args = ["--background", "--factory-startup", "--python-exit-code", "1", "--python", str(WRAPPER),
            "--", str(script), str(fbx), str(png)]
    if blender == FLATPAK:
        cmd = ["flatpak", "run", "--unshare=network", "org.blender.Blender"] + args
    elif sandbox:
        cmd = _closed()
        for p in (WRAPPER.parent, script.parent, Path(blender).resolve().parent):
            cmd += ["--ro-bind", str(p), str(p)]          # visible even if they live under /tmp
        for p in (fbx.parent, png.parent):
            cmd += ["--bind", str(p), str(p)]
        cmd += [blender] + args
    else:
        cmd = [blender] + args
    return shlex.join(cmd)


def convert_command(blender: str, fbx: Path, obj: Path, sandbox: bool) -> str:
    """FBX to OBJ for the 3D view, with the same limits as a prop script: no network, one output folder."""
    script = WRAPPER.with_name("blender_obj.py")
    args = ["--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script),
            "--", str(fbx), str(obj)]
    if blender == FLATPAK:
        cmd = ["flatpak", "run", "--unshare=network", "org.blender.Blender"] + args
    elif sandbox:
        cmd = _closed()
        for p in (script.parent, fbx.parent, Path(blender).resolve().parent):
            cmd += ["--ro-bind", str(p), str(p)]
        cmd += ["--bind", str(obj.parent), str(obj.parent), blender] + args
    else:
        cmd = [blender] + args
    return shlex.join(cmd)


def defects(output: str) -> str:
    """What the check of the exported model wants changed; empty when it is fine."""
    return "\n".join(x[len("GRAFIT_FIX: "):] for x in output.splitlines() if x.startswith("GRAFIT_FIX: "))


def report(output: str) -> str:
    for line in output.splitlines():
        if line.startswith("GRAFIT_OK "):
            return line[len("GRAFIT_OK "):]
    return ""
