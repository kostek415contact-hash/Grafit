"""Running the automatic tests (system/autotest.py): one task after another in the window, then the report."""
import time

from PyQt6.QtCore import QTimer

from ...core.i18n import tr
from ...llm import server as srv
from ...modes.pcb import design as pcb
from ...system import autotest
from .component import Component

LIMIT = 600          # seconds for one task
SETTLED = 3          # ticks without work before a task counts as finished


class AutoTest(Component):
    def __init__(self, app):
        super().__init__(app)
        self.queue, self.results = [], []
        self.task = None
        self.saved = {}
        self.project = None
        self.before = {}
        self.started = 0.0
        self.idle = 0
        self.timed_out = False
        self.limit = LIMIT
        self.timer = QTimer(app)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self.tick)

    @property
    def running(self) -> bool:
        return self.timer.isActive()

    def blocker(self) -> str:
        """Why the tests cannot start now ("" when they can)."""
        if self.running or self.app.switches.busy:
            return tr("Poczekaj, aż model skończy pracę.")
        ready = self.app.switches.use_remote or self.app.server.state == srv.READY
        if not ready and not self.app.switches.profile().get("model_path"):
            return tr("Najpierw wybierz model.")
        return ""

    def ask_to_start(self):
        """The consent: the tests change files on their own and one of them runs the model's code."""
        why = self.blocker()
        if why:
            self.ui.lbl_stats.setText(why)
            return
        self.app.pages.close_page()
        self.ui.ask.ask(
            tr("Uruchomić testy automatyczne? Potrwają kilka minut. Model sam zmieni pliki w osobnym folderze %s, "
               "a jeden test uruchomi napisany przez niego kod Pythona. Przycisk stop przerywa całość.")
            % autotest.folder(),
            [(tr("Uruchom"), lambda _: self.start()), (tr("Nie"), lambda _: None)])

    def start(self, root=None):
        if self.blocker():
            self.ui.lbl_stats.setText(self.blocker())
            return
        try:
            project = autotest.prepare(root)
        except OSError as e:
            self.ui.lbl_stats.setText(tr("Nie utworzono projektu testowego: %s") % e)
            return
        self.saved = {"project": self.app.projects.project.root if self.app.projects.project else None,
                      "mode": self.ui.mode_box.currentIndex(), "kind": self.ui.kind_box.currentIndex(),
                      "plan": self.ui.btn_plan.isChecked(), "web": self.app.cfg.data["web"].get("mode", "off"),
                      "tools": self.app.cfg.data.get("tools_on", True),
                      "last": self.app.cfg.data.get("last_project", ""),
                      "recent": list(self.app.cfg.data.get("recent_projects", []))}
        self.app.projects.open_project(str(project))
        self.project = project
        self.ui.mode_box.setCurrentIndex(1)
        self.ui.btn_plan.setChecked(False)
        self._set_switches("off", True)
        self.queue, self.results = autotest.tasks(), []
        self.timer.start()
        self._next()

    def _set_switches(self, web: str, tools: bool):
        self.app.cfg.data["web"]["mode"] = web
        self.app.cfg.data["tools_on"] = tools
        self.ui.btn_tools.setChecked(tools)
        self.app.models._update_option_chips()

    def _next(self):
        while self.queue:
            task = self.queue.pop(0)
            if task.needs == "footprints" and not pcb.footprint_dirs():
                self.results.append((task, tr("pominięty: brak bibliotek KiCad"), None))
                continue
            self._run(task)
            return
        self._finish()

    def _run(self, task):
        self.task, self.idle, self.timed_out = task, 0, False
        self.ui.ask.close_bar()
        self.app.chats.new_session()
        self.ui.kind_box.setCurrentIndex(0)                       # recognised from the prompt, as for a person
        self.before = {rel: autotest.digest(self.project / rel)
                       for rel in ("check.py", "ProjectSettings/ProjectVersion.txt")}
        self.started = time.monotonic()
        self.ui.input.setPlainText(task.prompt)
        self.app.chats.send()
        self.ui.lbl_stats.setText(tr("Test %s: %s…") % (task.ident, task.title))

    def tick(self):
        if self.task is None:
            return
        if self.app.agent.awaiting:                              # nothing here waits for a person
            self.app.changes._decide(False, "Refused during automatic tests.", tr("odmówiono"))
        if self.app.outside.web_call and not self.app.outside.web_worker:
            self.app.outside._web_finish("Error: no internet during automatic tests.", tr("odmówiono"))
        if time.monotonic() - self.started > self.limit and not self.timed_out:
            self.timed_out = True
            self.app.answers.stop_generation()
        if self.app.switches.busy or self.app.offers.checking:
            self.idle = 0
            return
        self.idle += 1
        if self.idle >= SETTLED:
            self._done()

    def _done(self):
        task, self.task = self.task, None
        session = self.app.chats.session
        run = autotest.Run(self.project, list(session.messages if session else []),
                           time.monotonic() - self.started, self.timed_out, self.before)
        stopped = self.app.agent.loop.cancelled and not self.timed_out
        answered = any(m["role"] == "assistant" for m in run.messages)
        if stopped or not answered:
            why = tr("przerwane przez Ciebie") if stopped else (self.ui.lbl_stats.text() or tr("brak odpowiedzi"))
            self.results.append((task, why, None))
            self.results += [(t, tr("nie uruchomiony"), None) for t in self.queue]
            self.queue = []
            self._finish()
            return
        problem = tr("limit czasu") if self.timed_out else task.check(run)
        self.results.append((task, problem, run.numbers()))
        self._next()

    def _finish(self):
        self.timer.stop()
        self.task = None
        self.ui.ask.close_bar()
        model = self.app.cfg.data["remote"].get("model", "") if self.app.switches.use_remote else \
            str(self.app.switches.profile().get("model_path", "")).rsplit("/", 1)[-1]
        text = autotest.report(self.results, model)
        try:
            where = tr("Raport zapisany: %s") % autotest.save(text)
        except OSError as e:
            where = tr("Nie zapisano raportu: %s") % e
        self._restore()
        self.app.chats.new_session()
        self.app.offers._add_note(text + "\n" + where)
        self.ui.lbl_stats.setText(where)

    def _restore(self):
        saved, data = self.saved, self.app.cfg.data
        self._set_switches(saved["web"], saved["tools"])
        self.ui.mode_box.setCurrentIndex(saved["mode"])
        self.ui.kind_box.setCurrentIndex(saved["kind"])
        self.ui.btn_plan.setChecked(saved["plan"])
        if saved["project"] and saved["project"].is_dir():
            self.app.projects.open_project(str(saved["project"]))
        data["last_project"], data["recent_projects"] = saved["last"], saved["recent"]
        self.app.cfg.save()
        self.app.chats._refresh_projects()
