"""Running one task on two models, each on its own copy of the project (system/compare.py)."""
import time
from pathlib import Path

from ...core.i18n import tr
from ...llm import server as srv
from ...system import autotest, compare
from . import driver
from .component import Component

LIMIT = 2400         # seconds for one model, loading included


class Compare(Component):
    def __init__(self, app):
        super().__init__(app)
        self.models = []             # paths still to run
        self.folders = []
        self.rows = []
        self.task = ""
        self.saved = {}
        self.before = ("", False, 0)          # model path, was it loaded, profile
        self.started = 0.0
        self.edits_before = 0
        self.limit = LIMIT

    def blocker(self, first: str, second: str, task: str) -> str:
        if self.app.driver.running or self.app.switches.busy:
            return tr("Poczekaj, aż model skończy pracę.")
        if not self.app.projects.project:
            return tr("Najpierw otwórz projekt.")
        if self.app.switches.use_remote:
            return tr("Porównanie działa tylko z modelami na tym komputerze.")
        if not (first and second) or first == second:
            return tr("Wybierz dwa różne modele.")
        if not task.strip():
            return tr("Opisz zadanie.")
        return ""

    def start(self, first: str, second: str, task: str) -> str:
        why = self.blocker(first, second, task)
        if why:
            return why
        try:
            self.folders = compare.copies(self.app.projects.project.root)
        except OSError as e:
            return str(e)
        self.app.pages.close_page()
        running = self.app.server.state in (srv.LOADING, srv.READY)
        self.before = (self.app.switches.profile().get("model_path", ""), running, self.app.cfg.active_index)
        self.saved = self.app.driver.remember()
        self.models, self.rows, self.task = [first, second], [], task.strip()
        self._next()
        return ""

    def _next(self):
        if len(self.rows) >= len(self.models):
            self._finish()
            return
        i = len(self.rows)
        self.started = time.monotonic()
        self.app.driver.begin(self._script(self.models[i], self.folders[i]), self._ended, self.limit)

    def _loaded(self, path: str) -> bool:
        app = self.app
        if app.server.state == srv.ERROR and not app.serving.load_after_stop:
            return True
        return app.server.state == srv.READY and not app.serving.load_after_stop \
            and (app.serving.launched or {}).get("model_path") == path

    def _script(self, path: str, folder: Path):
        app, drive = self.app, self.app.driver
        app.projects.open_project(str(folder))
        if not app.projects.project or app.projects.project.root != folder.resolve():
            return tr("nie udało się otworzyć projektu")
        app.projects.project.rules["docs"] = False      # a measurement on a throwaway copy: no notes step
        app.chats.new_session()
        self.edits_before = len(app.changes.edits)
        app.models.load_model(path)
        yield driver.Now(lambda: self._loaded(path))
        if app.server.state != srv.READY:
            return tr("model się nie wczytał")
        drive.set_switches(auto=True)
        self.ui.kind_box.setCurrentIndex(0)
        self.started = time.monotonic()          # loading is not the model's work
        drive.send(self.task)
        app.chats.save_now_titled()
        yield
        return ""

    def _ended(self, kind, value):
        note = {driver.STOPPED: tr("przerwane przez Ciebie"), driver.TIMEOUT: tr("limit czasu"),
                driver.FAILED: str(value)[:200]}.get(kind, value or "")
        messages = self.app.chats.session.messages if self.app.chats.session else []
        answers = [m["content"] for m in messages if m["role"] == "assistant" and m.get("content")]
        edits = self.app.changes.edits[self.edits_before:]
        i = len(self.rows)
        self.rows.append({"name": Path(self.models[i]).stem, "note": note,
                          "numbers": autotest.numbers(messages, time.monotonic() - self.started) if answers else None,
                          "files": sorted({e.rel for e in edits if e.status == "applied"}),
                          "answer": answers[-1] if answers else "", "folder": str(self.folders[i])})
        if kind == driver.STOPPED:
            self._finish()
        else:
            self._next()

    def _finish(self):
        text = compare.report(self.task, self.rows)
        self.app.driver.restore(self.saved)
        self._model_back()
        self.app.chats.new_session()
        self.app.offers._add_note(text)
        self.app.offers._notify(tr("Porównanie modeli skończone."))

    def _model_back(self):
        """The model and profile that were in use before."""
        path, running, profile = self.before
        if running and path and Path(path).is_file():
            self.app.models.load_model(path)
        elif self.app.server.state in (srv.LOADING, srv.READY):
            self.app.serving.load_after_stop = False
            self.app.server.stop()
        if profile < len(self.app.cfg.profiles):
            self.app.cfg.active_index = profile
            self.app.cfg.save()
            self.app.models._refresh_profiles()
