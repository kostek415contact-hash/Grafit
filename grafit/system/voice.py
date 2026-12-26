"""Dictation on your computer: record the microphone, turn it into text with whisper.cpp.
The recording is deleted right after."""
import importlib.util
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from ..core.paths import data_dir
from ..core.i18n import tr

BINARIES = ("whisper-cli", "whisper-cpp")
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin"
MODEL_LIMIT = 700_000_000
MAX_SECONDS = 300


def recorder():
    """The command that records 16 kHz mono into the given file."""
    if shutil.which("pw-record"):
        return ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16"]
    if shutil.which("arecord"):
        return ["arecord", "-q", "-r", "16000", "-c", "1", "-f", "S16_LE"]
    return None


# Fedora's whisper-cpp package has only libraries; the program comes through its Python bindings.
# Run apart from the window, so the memory is freed and a crash in the library cannot close Grafit.
BINDINGS = """import sys
from pywhispercpp.model import Model
options = dict(redirect_whispercpp_logs_to=None, print_progress=False, print_realtime=False)
try:
    model = Model(sys.argv[1], context_params={"use_gpu": False}, **options)
except TypeError:
    model = Model(sys.argv[1], **options)
text = " ".join(s.text.strip() for s in model.transcribe(sys.argv[2], language=sys.argv[3]))
sys.stdout.buffer.write(text.encode("utf-8", "replace"))
"""


def binary():
    return next((shutil.which(n) for n in BINARIES if shutil.which(n)), None)


def engine() -> list:
    """The command that turns (model, recording, language) into text; [] when nothing can."""
    if binary():
        return [binary()]
    importlib.invalidate_caches()                      # it may have been installed a moment ago
    if importlib.util.find_spec("pywhispercpp"):
        return [sys.executable, "-c", BINDINGS]
    return []


def models_dir() -> Path:
    d = data_dir() / "whisper"
    d.mkdir(parents=True, exist_ok=True)
    return d


def model(configured: str = ""):
    if configured and Path(configured).is_file():
        return Path(configured)
    found = sorted(models_dir().glob("ggml-*.bin"), key=lambda p: p.stat().st_size, reverse=True)
    return found[0] if found else None


def missing(configured: str = "") -> list:
    out = []
    if not recorder():
        out.append(tr("program do nagrywania (sudo dnf install pipewire-utils)"))
    if not engine():
        out.append("whisper.cpp (sudo dnf install python3-pywhispercpp)")
    if not model(configured):
        out.append(tr("model mowy (przycisk „Pobierz model” na tej stronie)"))
    return out


class Recording:
    def __init__(self):
        fd, name = tempfile.mkstemp(prefix="grafit-mowa-", suffix=".wav")
        os.close(fd)
        self.path = Path(name)
        self.proc = subprocess.Popen(recorder() + [name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     stdin=subprocess.DEVNULL)

    def stop(self) -> Path:
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)               # lets the recorder finish the file
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        return self.path

    def discard(self):
        self.stop()
        self.path.unlink(missing_ok=True)


def transcribe(path: Path, model_file: Path, language: str = "pl") -> str:
    """Runs on the processor, so the language model keeps the graphics memory."""
    try:
        if not path.is_file() or path.stat().st_size < 4000:
            raise RuntimeError(tr("nagranie jest puste, sprawdź mikrofon"))
        command = engine()
        if len(command) > 1:
            command += [str(model_file), str(path), language]
        else:
            command += ["-m", str(model_file), "-f", str(path), "-l", language, "-nt", "-np", "-ng"]
        r = subprocess.run(command, capture_output=True, timeout=600, stdin=subprocess.DEVNULL)
        if r.returncode:
            lines = r.stderr.decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(lines[-1][-200:] if lines else tr("whisper: błąd %d") % r.returncode)
        return " ".join(r.stdout.decode("utf-8", "replace").split())
    finally:
        path.unlink(missing_ok=True)


def download_model(progress=None, stop=None) -> Path:
    """progress(bytes done, bytes in total or 0); stop() returning True ends the download."""
    target = models_dir() / "ggml-small.bin"
    for old in target.parent.glob("*.part"):                  # left over from a download that was cut off
        if time.time() - old.stat().st_mtime > 3600:
            old.unlink(missing_ok=True)
    fd, name = tempfile.mkstemp(dir=target.parent, suffix=".part")
    part = Path(name)
    try:
        with urllib.request.urlopen(urllib.request.Request(MODEL_URL, headers={"User-Agent": "Grafit"}),
                                    timeout=60) as r, os.fdopen(fd, "wb") as f:
            expected = int(r.headers.get("Content-Length") or 0)
            total = 0
            while True:
                if stop and stop():
                    raise RuntimeError(tr("przerwane"))
                block = r.read(1 << 18)
                if not block:
                    break
                total += len(block)
                if total > MODEL_LIMIT:
                    raise RuntimeError(tr("plik jest za duży"))
                f.write(block)
                if progress:
                    progress(total, expected)
        if expected and total != expected:
            raise RuntimeError(tr("połączenie przerwało się w trakcie, spróbuj jeszcze raz"))
        with open(part, "rb") as f:
            if f.read(4) != b"lmgg" or total < 1_000_000:
                raise RuntimeError(tr("pobrany plik to nie model whisper.cpp"))
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)
    return target
