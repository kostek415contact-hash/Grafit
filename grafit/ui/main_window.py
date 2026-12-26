"""Main window: start, close and the parts that make it up (see grafit/ui/window/)."""
import shutil

from collections import deque
from pathlib import Path
from PyQt6 import sip
from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtWidgets import QMainWindow

from ..modes import comfy
from ..system import diagnostics
from ..llm import discovery, loopguard
from ..llm import server as srv
from ..workspace.runner import CommandRunner
from ..extensions.downloads import Downloads
from ..chat.sessions import SessionStore
from ..system.sysinfo import GpuPoller
from . import theme
from ..workspace import restore
from .pages.terminal import Shell
from ..core.i18n import tr
from ..agent.loop import ToolLoop
from .window import (
    BuildMixin, ModesMixin, ServerMixin, PagesMixin, ImagesMixin, ModelsMixin, ComposerMixin, ChatsMixin,
    GenerationMixin, AgentMixin, ChangesMixin, ActionsMixin, ViewMixin, ProjectsMixin, PluginRunsMixin,
    OutsideMixin)


class MainWindow(BuildMixin, ModesMixin, ServerMixin, PagesMixin, ImagesMixin, ModelsMixin, ComposerMixin,
                 ChatsMixin, ProjectsMixin, GenerationMixin, AgentMixin, PluginRunsMixin, OutsideMixin,
                 ChangesMixin, ActionsMixin, ViewMixin, QMainWindow):
    def __init__(self, cfg, store: SessionStore):
        super().__init__()
        self.setWindowTitle("Grafit")
        self.resize(1360, 780)
        self.cfg, self.store = cfg, store
        self.session = None
        self.worker = None
        self.pending = None          # generation waiting for the model to become ready
        self.project = None
        self.toolbox = None
        self.mcp_servers = {}                # (plugin, name) -> connected ext.Server
        self.mcp_failed = {}                 # (plugin, name) -> what went wrong this time
        self.mcp_connecting = []
        self.kicad_call = None
        self.agent = None                    # (tool call, AgentWorker)
        self.mcp_table = {}                  # tool name the model sees -> (server, tool)
        self.mcp_call = None                 # waiting for consent or for the server
        self.mcp_always = set()              # (chat, tool) the user let run without asking again
        self.ext_job = 0                     # number of the background plugin job we wait for
        self.ext_seq = 0
        self.stop_hooked = False
        self.edits = []              # PendingEdit objects of this project/session
        self.awaiting = None         # (call, PendingEdit) waiting for the user's decision
        self.measured = None         # (VRAM, RAM) bytes of the last started server
        self.launched_vision = False
        self.spawn = QProcess.startDetached
        self.load_after_stop = False  # another model was picked while one was loaded
        self.chat_open = {}          # blocks of the chat the user folded or unfolded
        self.loop_guard, self.looped, self.loop_retried = loopguard.LoopGuard(), False, False
        self.under = None            # the page the settings lie on
        self.page = None             # settings / models / project / logs shown instead of the chat
        self.page_widget = None
        self.run_changed = False     # code changed since the last test/build offer
        self.fix_rounds = 0
        self.auto_check = ""         # "test"/"build" if the user said not to ask again in this chat
        self.checking = None
        self.runner = CommandRunner(self)
        self.runner.finished.connect(self._check_done)
        self.hibernated = None       # {"model": path, "saved": bool, "auto": bool}
        self.slot_worker = None      # saving or restoring the prompt cache
        self.bench_worker = None
        self.comfy_url = comfy.URL
        self.comfy = comfy.ComfyServer(self)
        self.image_job = None        # parameters of the picture being made
        self.image_worker = None
        self.image_status = ""
        self.last_image = ""
        self.image_waited = 0.0
        self.wake_after_image = False
        self.image_timer = QTimer(self, interval=1000)
        self.image_timer.timeout.connect(self._image_wait_comfy)
        self.web_call = None         # (call, args) waiting for permission or for the answer
        self.web_worker = None
        self.web_count = 0
        self.remote_ok = False       # the user confirmed sending data to the network model
        self.quitting = False
        self.tray = None
        self.design = ""             # PCB or UI file changed in this run
        self.prop_script = ""        # prop script changed in this run, waiting to be built
        self.summary_worker = None
        self.after_summary = None    # generation to start once the history is summarized
        self.task_no = 0
        self.file_cache = None       # project files for @ completion
        self.watch_seen = set()      # watched programs already running when the model started
        self.stats = diagnostics.Stats(self.store.dir.parent / "stats.json")
        self.chunks = 0
        self.requests = deque(maxlen=200)     # finished model calls, for the monitor page
        self.ctx_used = 0
        self.launched = None         # profile actually running (for remembering)
        self.t_start = 0.0
        self.dirty = False
        self.logs = None
        self.loop = ToolLoop(self)
        self.downloads = Downloads(cfg, lambda text: self._notify(text), lambda text: self.lbl_stats.setText(text))
        self.news_text = ""
        self.downloads.watchers.append(self._downloads_badge)
        self.gpu_total = 0.0         # GiB of video memory, 0 until it is known
        self.server = srv.LlamaServer(self)
        self.server.state_changed.connect(self.on_state)
        theme.use(cfg.data.get("theme"))         # the style sheet itself is applied at start, in __main__
        self._build_ui()
        self._shortcuts()

        self.watch_timer = QTimer(self, interval=8000)
        self.watch_timer.timeout.connect(self._watch)
        self.apply_watch_settings()
        self.mem_shown = 0.0
        self.render_timer = QTimer(self, interval=80)
        self.render_timer.timeout.connect(self._tick)
        self.render_timer.start()
        self.save_timer = QTimer(self, interval=1000)
        self.save_timer.timeout.connect(self._autosave)
        self.save_timer.start()
        self.news_card = None
        self.shell = Shell(self)
        self.recording, self.transcribing = None, False
        self.record_timer = QTimer(self, singleShot=True)
        self.record_timer.timeout.connect(self.toggle_dictation)
        self.planning = False                # the current request may only read and answer with a plan
        self.restore_id = restore.new_id()
        self.editing = None                  # (session id, index) of a message being rewritten
        self.play_seen = 0                   # how far Editor.log was read for Play mode errors
        self.unity_project = False
        self.unity_mark = None               # size of Editor.log before the model's first script change
        self.unity_since = 0.0
        self.unity_timer = QTimer(self, interval=3000)
        self.unity_timer.timeout.connect(self._unity_poll)

        self.gpu = GpuPoller(self)
        self.gpu.updated.connect(self._on_gpu)
        self.gpu.start()
        self._gpu_text = "VRAM: —"
        self._refresh_profiles()
        self.on_state(srv.STOPPED, "")
        self._update_option_chips()
        self._refresh_projects()
        self.changes.set_project(None)
        self._sync_panel()
        lp = cfg.data.get("last_project", "")
        if lp and Path(lp).is_dir():
            self.open_project(lp)
        else:
            self._refresh_sessions()
            self._select_first_session()
        self._startup_hints()

    # ---------- startup
    def _startup_hints(self):
        hints = []
        if not shutil.which(self.cfg.data["server_binary"]):
            found = discovery.find_binaries()
            if found:
                self.cfg.data["server_binary"] = found[0]
                self.cfg.save()
                hints.append(tr("Wykryto llama-server: %s (w Ustawieniach sprawdź, czy widzi GPU).") % found[0])
            else:
                hints.append(tr("Nie znaleziono llama-server. Ustawienia → Aplikacja → Wykryj automatycznie."))
        if not self.profile().get("model_path"):
            hints.append(tr("Wybierz model na dole pola wpisywania."))
        if hints:
            self.lbl_stats.setText("  ".join(hints))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        card = getattr(self, "news_card", None)
        if card is not None and not sip.isdeleted(card):
            card.place()

    # ---------- lifecycle
    def closeEvent(self, e):
        if self.cfg.data.get("close_to_tray") and self.tray and self.tray.icon and not self.quitting:
            self.hide()
            e.ignore()
            return
        if self.web_worker:
            self.web_worker.wait(3000)
        self.loop.cancelled = True
        self.shell.stop()
        download = getattr(self, "voice_download", None)
        if download and download.isRunning():
            download.requestInterruption()
            download.wait(5000)
        if self.recording:
            self.record_timer.stop()
            self.recording.discard()
            self.recording = None
        self.runner.kill()
        if self.worker:
            self.worker.stop()
            self.worker.wait(2000)
        if hasattr(self.page_widget, "stop"):
            self.page_widget.stop()
        self._save_now()
        self.cfg.save()
        self.downloads.shutdown()
        self.gpu.stop()
        self.watch_timer.stop()
        self.image_timer.stop()
        if self.image_worker:
            self.image_worker.cancel()
            self.image_worker.wait(3000)
        self.comfy.stop()
        self.ext_job = 0
        self.unity_timer.stop()
        if self.agent:
            self.agent[1].stop()
            self.agent[1].wait(3000)
        self.mcp_reset()
        for w in (self.slot_worker, self.bench_worker, self.summary_worker):
            if w:
                w.wait(3000)
        self.render_timer.stop()
        self.save_timer.stop()
        self.server.shutdown_blocking(8000)
        super().closeEvent(e)
