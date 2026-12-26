"""Image generation through a local ComfyUI: start it, send a workflow, fetch the results."""
import json
import os
import random
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QThread, pyqtSignal

from ..workspace.project import find_unity_root
from ..core.i18n import tr

URL = "http://127.0.0.1:8188"
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
CHECKPOINT_COMMAND = (
    '~/ComfyUI/.venv/bin/python -c "from huggingface_hub import hf_hub_download as d; '
    "d('Comfy-Org/stable-diffusion-v1-5-archive', 'v1-5-pruned-emaonly-fp16.safetensors', "
    "local_dir='$HOME/ComfyUI/models/checkpoints')\"")


def image_models() -> tuple:
    """What the Images page offers to download: (title, note, repository, file)."""
    return (("Stable Diffusion 1.5  ·  2 GB", tr("Polecany na start. Szybki, mieści się w 8 GB VRAM. Rozmiar 512 × 512."),
             "Comfy-Org/stable-diffusion-v1-5-archive", "v1-5-pruned-emaonly-fp16.safetensors"),
            ("Stable Diffusion XL  ·  7 GB", tr("Ładniejsze obrazy, wolniej. Rozmiar 1024 × 1024."),
             "stabilityai/stable-diffusion-xl-base-1.0", "sd_xl_base_1.0.safetensors"),
            ("SDXL Turbo  ·  7 GB", tr("Bardzo szybki: 4 kroki. Trochę mniej dokładny."),
             "stabilityai/sdxl-turbo", "sd_xl_turbo_1.0_fp16.safetensors"))


def preset(name: str) -> tuple:
    """Settings that suit a model, guessed from its name: (size, steps, CFG)."""
    low = name.lower()
    if any(w in low for w in ("turbo", "lightning", "hyper")):
        return "512 × 512" if "xl_turbo" in low or "sdxl-turbo" in low else "1024 × 1024", 4, 1.5
    if "xl" in low:
        return "1024 × 1024", 25, 7.0
    return "512 × 512", 25, 7.0


def checkpoint_folder(folder: str) -> Path:
    return Path(folder) / "models" / "checkpoints"


def on_disk(folder: str) -> list:
    """Image models in ComfyUI's folder, also while ComfyUI is not running."""
    base = checkpoint_folder(folder)
    if not folder or not base.is_dir():
        return []
    return sorted(f.relative_to(base).as_posix() for f in base.rglob("*")
                  if f.suffix.lower() in (".safetensors", ".ckpt") and f.is_file())


def find_comfy(configured: str = "") -> str:
    for c in ([configured] if configured else ["~/ComfyUI", "~/comfyui", "~/Aplikacje/ComfyUI"]):
        d = Path(os.path.expanduser(c))
        if (d / "main.py").is_file():
            return str(d)
    return ""


def python_of(folder: str) -> str:
    for p in (".venv/bin/python", "venv/bin/python"):
        if (Path(folder) / p).exists():
            return str(Path(folder) / p)
    return "python3"


def request(url: str, body=None, timeout=10) -> bytes:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with _opener.open(req, timeout=timeout) as r:
        return r.read()


def alive(base: str = URL) -> bool:
    try:
        request(base + "/system_stats", timeout=0.6)
        return True
    except (OSError, ValueError):
        return False


def checkpoints(base: str = URL) -> list:
    info = json.loads(request(base + "/object_info/CheckpointLoaderSimple"))
    field = info["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"]
    if isinstance(field[0], list):
        return field[0]
    return list(field[1].get("options", []))


def pick(names: list) -> str:
    """The model to use when none was chosen: a .pt or .ckpt in the folder is often something else."""
    return next((n for n in names if n.lower().endswith(".safetensors")), names[0])


def build_workflow(p: dict) -> dict:
    """Plain text-to-image for checkpoint models (SD 1.5, SDXL), in ComfyUI's API format."""
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": p["checkpoint"]}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": p["prompt"], "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": p["negative"], "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": p["width"], "height": p["height"], "batch_size": 1}},
        "5": {"class_type": "KSampler", "inputs": {
            "seed": p["seed"], "steps": p["steps"], "cfg": p["cfg"], "sampler_name": "euler",
            "scheduler": "normal", "denoise": 1.0, "model": ["1", 0], "positive": ["2", 0],
            "negative": ["3", 0], "latent_image": ["4", 0]}},
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"filename_prefix": "grafit", "images": ["6", 0]}},
    }


def custom_workflow(path: str, p: dict) -> dict:
    """A workflow exported from ComfyUI (API format) with {prompt}, {negative} and {seed} placeholders."""
    def fill(v):
        if isinstance(v, dict):
            return {k: fill(x) for k, x in v.items()}
        if isinstance(v, list):
            return [fill(x) for x in v]
        if v == "{seed}":
            return p["seed"]
        if isinstance(v, str):
            return v.replace("{prompt}", p["prompt"]).replace("{negative}", p["negative"])
        return v
    data = json.loads(Path(os.path.expanduser(path)).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "nodes" in data:
        raise ValueError(tr("to nie jest workflow w formacie API (w ComfyUI: Export (API))"))
    return fill(data)


def output_dir(project_root) -> Path:
    if project_root:
        root = Path(project_root)
        return root / ("Assets/Generated" if find_unity_root(root) == root else "generated")
    for name in ("Obrazy", "Pictures"):
        if (Path.home() / name).is_dir():
            return Path.home() / name / "Grafit"
    return Path.home() / "Pictures" / "Grafit"


def random_seed() -> int:
    return random.randrange(1, 2 ** 31)


def reason(messages: list, workflow: dict) -> str:
    """One line from ComfyUI's error report: the step, what went wrong, and the model that was loading."""
    for message in messages:
        if isinstance(message, list) and len(message) == 2 and message[0] == "execution_error":
            data = message[1]
            said = " ".join(str(data.get("exception_message", "")).split())
            text = "%s: %s: %s" % (data.get("node_type", "?"), data.get("exception_type", "?"), said[:300])
            models = [v for node in workflow.values() if isinstance(node, dict)
                      for k, v in node.get("inputs", {}).items() if k == "ckpt_name"]
            return text + (" [%s]" % ", ".join(map(str, models)) if models else "")
    return json.dumps(messages)[-400:]


class GenerateWorker(QThread):
    done = pyqtSignal(list, str)             # saved file paths, error

    def __init__(self, workflow: dict, target: Path, base: str = URL, parent=None):
        super().__init__(parent)
        self.workflow, self.target, self.base = workflow, Path(target), base
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    def run(self):
        try:
            try:
                r = json.loads(request(self.base + "/prompt", {"prompt": self.workflow, "client_id": uuid.uuid4().hex}))
            except urllib.error.HTTPError as e:
                raise RuntimeError(tr("ComfyUI odrzuciło workflow: ") + e.read().decode("utf-8", "replace")[:300])
            pid = r["prompt_id"]
            start = time.monotonic()
            while True:
                if self.cancelled:
                    request(self.base + "/interrupt", {})
                    raise RuntimeError(tr("przerwano"))
                if time.monotonic() - start > 1800:
                    raise RuntimeError(tr("przekroczono 30 minut"))
                entry = json.loads(request(self.base + "/history/" + pid)).get(pid)
                if entry:
                    break
                self.msleep(700)
            if (entry.get("status") or {}).get("status_str") == "error":
                raise RuntimeError(tr("błąd w ComfyUI: ") + reason(entry["status"].get("messages", []), self.workflow))
            saved = []
            self.target.mkdir(parents=True, exist_ok=True)
            for node in entry.get("outputs", {}).values():
                for img in node.get("images", []):
                    query = urllib.parse.urlencode({k: img.get(k, "") for k in ("filename", "subfolder", "type")})
                    data = request(self.base + "/view?" + query, timeout=60)
                    name = Path(img["filename"]).name                 # never a path from the server
                    path = self.target / ("%s_%s" % (time.strftime("%Y%m%d-%H%M%S"), name))
                    with open(path, "xb") as f:
                        f.write(data)
                    saved.append(str(path))
            self.done.emit(saved, "" if saved else tr("ComfyUI nie zwróciło obrazu"))
        except Exception as e:  # noqa: BLE001
            self.done.emit([], str(e))
        finally:
            try:                                   # give the VRAM back for the language model
                request(self.base + "/free", {"unload_models": True, "free_memory": True})
            except (OSError, ValueError):
                pass


class ComfyServer(QObject):
    """ComfyUI started by us (an already running one is used as it is)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc = None
        self.lines = []

    def start(self, folder: str):
        if self.proc is not None:
            return
        p = QProcess(self)
        p.setWorkingDirectory(folder)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.readyReadStandardOutput.connect(self._read)
        p.finished.connect(self._gone)
        self.proc = p
        p.start(python_of(folder), ["main.py", "--listen", "127.0.0.1", "--port", "8188"])

    def _read(self):
        if self.proc is not None:
            text = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
            self.lines = (self.lines + text.splitlines())[-200:]

    def _gone(self, *_):
        self.proc = None

    def stop(self):
        p = self.proc
        if p is not None:
            p.terminate()
            if not p.waitForFinished(4000):
                p.kill()
                p.waitForFinished(2000)
            self.proc = None
