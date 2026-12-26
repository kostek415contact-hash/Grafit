"""Manages the llama-server process: build arguments, start, health check, stop."""
import collections
import json
import os
import shlex
import shutil
import urllib.error
import urllib.request
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QTimer, pyqtSignal
from ..core.i18n import tr

STOPPED, LOADING, READY, STOPPING, ERROR = "stopped", "loading", "ready", "stopping", "error"
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def build_args(profile: dict, binary: str) -> list:
    a = [binary, "-m", profile["model_path"]]
    if profile.get("ctx", 0) > 0:            # 0 = let llama-server decide
        a += ["-c", str(profile["ctx"])]
    if profile.get("ngl", 99) >= 0:          # -1 = leave to llama-server (--fit)
        a += ["-ngl", str(profile["ngl"])]
    a += ["--host", profile["host"], "--port", str(profile["port"])]
    if profile.get("n_cpu_moe", 0) > 0:
        a += ["--n-cpu-moe", str(profile["n_cpu_moe"])]
    if profile.get("fit") in ("on", "off"):
        a += ["-fit", profile["fit"]]
    if str(profile.get("fit_target", "")).strip():
        a += ["-fitt", str(profile["fit_target"]).strip()]
    if profile.get("fit_ctx", 0) > 0:
        a += ["-fitc", str(profile["fit_ctx"])]
    if profile.get("flash_attn") in ("on", "off", "auto"):
        a += ["-fa", profile["flash_attn"]]
    if profile.get("cache_k", "f16") != "f16":
        a += ["-ctk", profile["cache_k"]]
    if profile.get("cache_v", "f16") != "f16":
        a += ["-ctv", profile["cache_v"]]
    if profile.get("threads", 0) > 0:
        a += ["-t", str(profile["threads"])]
    if profile.get("batch"):
        a += ["-b", str(profile["batch"])]
    if profile.get("ubatch"):
        a += ["-ub", str(profile["ubatch"])]
    if "-np" not in profile.get("extra_args", "") and "--parallel" not in profile.get("extra_args", ""):
        slots = profile.get("parallel", 0) or 1
        a += ["-np", str(slots)]              # one user: less memory, and the cache lives in slot 0
        if slots > 1:
            a.append("-kvu")                  # shared cache, so the chat keeps the whole context
    if profile.get("spec") == "ngram":
        a.append("--spec-default")
    if profile.get("tensor_split"):
        a += ["-sm", "tensor"]
    if profile.get("vision") and profile.get("mmproj_path"):
        a += ["--mmproj", profile["mmproj_path"]]
    if profile.get("reasoning_budget", -1) >= 0:
        a += ["--reasoning-budget", str(profile["reasoning_budget"])]
        if profile.get("reasoning_message", "").strip():
            a += ["--reasoning-budget-message", profile["reasoning_message"].strip()]
    if profile.get("chat_template_file"):
        a += ["--chat-template-file", profile["chat_template_file"]]
    if profile.get("load_mode", "auto") != "auto":
        a += ["-lm", profile["load_mode"]]
    if profile.get("ctx_checkpoints", -1) >= 0:
        a += ["-ctxcp", str(profile["ctx_checkpoints"])]
    if profile.get("cache_ram", -1) >= 0:
        a += ["-cram", str(profile["cache_ram"])]
    if profile.get("lora", "").strip():
        a += ["--lora", os.path.expanduser(profile["lora"].strip())]
    if profile.get("slot_dir"):
        a += ["--slot-save-path", profile["slot_dir"]]
    if profile.get("jinja"):
        a.append("--jinja")
    if profile.get("extra_args", "").strip():
        a += shlex.split(profile["extra_args"])
    return a


def command_text(profile: dict, binary: str) -> str:
    return shlex.join(build_args(profile, binary or "llama-server"))


class LlamaServer(QObject):
    state_changed = pyqtSignal(str, str)   # state, detail
    log = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = STOPPED
        self.proc = None
        self.base_url = ""
        self.n_ctx = 0
        self.lines = collections.deque(maxlen=3000)
        self._buf = ""
        self._health = QTimer(self)
        self._health.setInterval(500)
        self._health.timeout.connect(self._check_health)
        self._kill = QTimer(self)
        self._kill.setSingleShot(True)
        self._kill.timeout.connect(self._force_kill)

    def _set(self, state: str, detail: str = "") -> None:
        self.state = state
        self.state_changed.emit(state, detail)

    def _emit_line(self, line: str) -> None:
        self.lines.append(line)
        self.log.emit(line)

    def start(self, profile: dict, binary: str) -> None:
        if self.state in (LOADING, READY, STOPPING):
            return
        exe = shutil.which(binary) if binary else None
        if not exe:
            self._set(ERROR, tr("Nie znaleziono llama-server. Wskaż plik w Ustawieniach."))
            return
        model = Path(profile["model_path"]).expanduser() if profile.get("model_path") else None
        if not model or not model.is_file():
            self._set(ERROR, tr("Nie znaleziono pliku modelu. Wskaż go w Ustawieniach."))
            return
        profile = dict(profile, model_path=str(model))
        args = build_args(profile, exe)
        self.base_url = "http://%s:%s" % (profile["host"], profile["port"])
        self._buf = ""
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(self._error)
        self._emit_line("$ " + shlex.join(args))
        self.proc.start(args[0], args[1:])
        self._set(LOADING, "")
        self._health.start()

    def stop(self) -> None:
        if self.proc is not None and self.state in (LOADING, READY):
            self._set(STOPPING, "")
            self._health.stop()
            self.proc.terminate()
            self._kill.start(10000)
        elif self.state == ERROR:
            self._set(STOPPED, "")

    def shutdown_blocking(self, ms: int = 8000) -> None:
        proc = self.proc
        self.stop()
        if proc is not None:
            if not proc.waitForFinished(ms):
                proc.kill()
                proc.waitForFinished(2000)

    def _force_kill(self) -> None:
        if self.proc is not None:
            self.proc.kill()

    def _read(self) -> None:
        if self.proc is None:
            return
        self._buf += bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        *done, self._buf = self._buf.split("\n")
        for line in done:
            self._emit_line(line.rstrip("\r"))

    def _check_health(self) -> None:
        try:
            with _opener.open(self.base_url + "/health", timeout=0.4) as r:
                if r.status == 200:
                    self._health.stop()
                    self.n_ctx = self._read_n_ctx()
                    self._set(READY, "")
        except (urllib.error.URLError, OSError, ValueError):
            pass  # still loading (503) or not listening yet

    def _read_n_ctx(self) -> int:
        try:
            with _opener.open(self.base_url + "/props", timeout=1) as r:
                return int(json.load(r)["default_generation_settings"]["n_ctx"])
        except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError):
            return 0

    def _finished(self, code, _status) -> None:
        self._health.stop()
        self._kill.stop()
        if self._buf:
            self._emit_line(self._buf)
            self._buf = ""
        was_stopping = self.state == STOPPING
        self.proc = None
        if was_stopping:
            self._set(STOPPED, "")
        else:
            self._set(ERROR, tr("Serwer zakończył działanie (kod %s). Sprawdź logi.") % code)

    def _error(self, err) -> None:
        if err == QProcess.ProcessError.FailedToStart:
            self._health.stop()
            self.proc = None
            self._set(ERROR, tr("Nie udało się uruchomić llama-server."))
