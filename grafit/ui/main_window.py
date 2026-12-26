"""Main window: start, close and the components that make it up (see grafit/ui/window/)."""
import shutil

from pathlib import Path
from PyQt6 import sip
from PyQt6.QtWidgets import QMainWindow

from ..system import diagnostics
from ..llm import discovery
from ..llm import server as srv
from ..extensions.downloads import Downloads
from ..chat.sessions import SessionStore
from . import theme
from ..core.i18n import tr
from .window import (
    Layout, Switches, Serving, Pages, Imaging, Models, Composer, Chats, Projects, Answers, Agent, Plugins,
    Outside, Changes, Offers, Boards, AutoTest, View,
    Driver, TaskRunner, Compare)


class MainWindow(QMainWindow):
    def __init__(self, cfg, store: SessionStore):
        super().__init__()
        self.setWindowTitle("Grafit")
        self.resize(1360, 780)
        self.cfg, self.store = cfg, store
        self.stats = diagnostics.Stats(self.store.dir.parent / "stats.json")
        self.logs = None
        self.downloads = Downloads(cfg, lambda text: self.offers._notify(text), lambda text: self.ui.lbl_stats.setText(text))
        self.server = srv.LlamaServer(self)
        # one object for each part of the window; each keeps its own state
        self.ui = Layout(self)
        self.switches = Switches(self)
        self.serving = Serving(self)
        self.pages = Pages(self)
        self.imaging = Imaging(self)
        self.models = Models(self)
        self.composer = Composer(self)
        self.chats = Chats(self)
        self.projects = Projects(self)
        self.answers = Answers(self)
        self.agent = Agent(self)
        self.plugins = Plugins(self)
        self.outside = Outside(self)
        self.changes = Changes(self)
        self.offers = Offers(self)
        self.boards = Boards(self)
        self.view = View(self)
        self.driver = Driver(self)
        self.autotest = AutoTest(self)
        self.taskrunner = TaskRunner(self)
        self.comparer = Compare(self)
        self.downloads.watchers.append(self.pages._downloads_badge)
        self.server.state_changed.connect(self.serving.on_state)
        theme.use(cfg.data.get("theme"))
        self.ui._build_ui()
        self.composer._shortcuts()
        self.serving.apply_watch_settings()
        self.models._refresh_profiles()
        self.serving.on_state(srv.STOPPED, "")
        self.models._update_option_chips()
        self.chats._refresh_projects()
        self.ui.changes.set_project(None)
        self.projects._sync_panel()
        lp = cfg.data.get("last_project", "")
        if lp and Path(lp).is_dir():
            self.projects.open_project(lp)
        else:
            self.chats._refresh_sessions()
            self.chats._select_first_session()
        self._startup_hints()

    # ---------- startup, resize, close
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
        if not self.switches.profile().get("model_path"):
            hints.append(tr("Wybierz model na dole pola wpisywania."))
        if hints:
            self.ui.lbl_stats.setText("  ".join(hints))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        card = getattr(self.pages, "news_card", None)
        if card is not None and not sip.isdeleted(card):
            card.place()

    def closeEvent(self, e):
        if self.cfg.data.get("close_to_tray") and self.view.tray and self.view.tray.icon and not self.pages.quitting:
            self.hide()
            e.ignore()
            return
        if self.outside.web_worker:
            self.outside.web_worker.wait(3000)
        self.driver.timer.stop()
        self.taskrunner._allow_sleep()
        self.agent.loop.cancelled = True
        self.pages.shell.stop()
        download = self.composer.voice_download
        if download and download.isRunning():
            download.requestInterruption()
            download.wait(5000)
        if self.composer.recording:
            self.composer.record_timer.stop()
            self.composer.recording.discard()
            self.composer.recording = None
        self.offers.runner.kill()
        if self.answers.worker:
            self.answers.worker.stop()
            self.answers.worker.wait(2000)
        if hasattr(self.pages.page_widget, "stop"):
            self.pages.page_widget.stop()
        self.chats._save_now()
        self.cfg.save()
        self.downloads.shutdown()
        self.models.gpu.stop()
        self.serving.watch_timer.stop()
        self.imaging.image_timer.stop()
        if self.imaging.image_worker:
            self.imaging.image_worker.cancel()
            self.imaging.image_worker.wait(3000)
        self.imaging.comfy.stop()
        self.plugins.ext_job = 0
        self.projects.unity_timer.stop()
        if self.plugins.subagent:
            self.plugins.subagent[1].stop()
            self.plugins.subagent[1].wait(3000)
        self.plugins.mcp_reset()
        for w in (self.serving.slot_worker, self.serving.bench_worker, self.answers.summary_worker):
            if w:
                w.wait(3000)
        self.view.render_timer.stop()
        self.chats.save_timer.stop()
        self.server.shutdown_blocking(8000)
        super().closeEvent(e)
