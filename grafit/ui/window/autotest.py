"""Running the automatic tests (ui/autotests/) one after another, then the report."""
import inspect
import shutil
import time
from pathlib import Path

from ...core.i18n import tr
from ...llm import server as srv
from ...modes import results
from ...system import autotest, testplan
from .. import autotests
from . import driver
from .component import Component

GROUPS = {"all": (autotests.APP, autotests.MODEL, autotests.PCB), "quick": (autotests.APP,),
          "pcb": (autotests.PCB,)}


class AutoTest(Component):
    def __init__(self, app):
        super().__init__(app)
        self.queue, self.results, self.titles = [], [], {}
        self.current = None
        self.saved = {}
        self.root = None
        self.project, self.run = None, None      # the current test's folder; where this run's files are kept
        self.internet = False
        self.started = 0.0
        self.no_model = ""           # why model tests cannot run any more
        self.limit = None            # overrides the limits of the cases (used by the tests of Grafit)

    @property
    def running(self) -> bool:
        return self.current is not None

    def blocker(self, group: str = "all") -> str:
        """Why the tests cannot start now ("" when they can)."""
        if self.app.driver.running or self.app.switches.busy:
            return tr("Poczekaj, aż model skończy pracę.")
        ready = self.app.switches.use_remote or self.app.server.state == srv.READY
        if group != "quick" and not ready and not self.app.switches.profile().get("model_path"):
            return tr("Najpierw wybierz model.")
        return ""

    def ask_to_start(self):
        """The consent: the tests change files on their own and run some of the model's code."""
        if self.app.driver.running or self.app.switches.busy:
            self.ui.lbl_stats.setText(self.blocker("quick"))
            return
        self.app.pages.close_page()

        def go(group):
            return lambda internet: self.start(group, internet)
        self.ui.ask.ask(
            tr("Testy automatyczne. Wszystkie mogą trwać nawet kilka godzin. Model sam zmienia pliki w osobnym "
               "folderze %s, a niektóre testy uruchamiają napisany przez niego kod. Przycisk ■ przerywa całość.")
            % autotest.folder()
            + " " + tr("Czaty i pliki z poprzedniego przebiegu testów zostaną usunięte."),
            [(tr("Wszystkie"), go("all")), (tr("Bez modelu"), go("quick")), (tr("Tylko PCB"), go("pcb")),
             (tr("Nie"), lambda _: None)], tr("Także testy z internetem"))

    def start(self, group: str = "all", internet: bool = False, root=None, only=()):
        why = self.blocker(group)
        if why:
            self.ui.lbl_stats.setText(why)
            return
        try:
            project = autotest.prepare(root)
        except OSError as e:
            self.ui.lbl_stats.setText(tr("Nie utworzono projektu testowego: %s") % e)
            return
        self.root, self.internet, self.no_model = root, internet, ""
        self._forget_last_run(Path(project))
        self.titles = {c.ident: c.title for c in testplan.load()}
        self.saved = self.app.driver.remember()
        self.queue = [c for c in autotests.load() if c.group in GROUPS[group] and (not only or c.ident in only)]
        if group == "pcb":
            self.queue.insert(0, next(c for c in autotests.load() if c.ident == "T03"))
        self.results = []
        self.run = results.new_run(Path(root or autotest.folder()))
        self._next()

    def _forget_last_run(self, project: Path):
        """A run starts clean: the chats in the test project and the kept files of earlier runs go."""
        self.app.chats.new_session()             # saves the open chat first, so it cannot come back afterwards
        old = str(project.resolve())
        for meta in self.app.store.list_meta():
            if meta.get("project") == old:
                self.app.store.delete(meta["id"])
        results.clear(Path(self.root or autotest.folder()))
        self.app.chats._refresh_sessions()

    def _next(self):
        if not self.queue:
            self._finish()
            return
        case = self.current = self.queue.pop(0)
        if case.group != autotests.APP and self.no_model:
            self._note(autotest.SKIP, self.no_model)
            return
        try:
            project = autotest.prepare(self.root)
        except OSError as e:
            self._note(autotest.BAD, str(e))
            return
        self.started = time.monotonic()
        self.project = project
        self.app.driver.begin(self._script(case, project), self._ended, self.limit or case.limit)

    def _script(self, case, project):
        """Set the window up the same way for every test, then run it."""
        app = self.app
        app.pages.close_page()
        app.projects.open_project(str(project))
        app.chats.new_session()
        app.driver.set_switches(auto=False)
        self.ui.kind_box.setCurrentIndex(0)              # recognised from the prompt, as for a person
        self.ui.input.clear()
        app.composer._clear_pictures()
        self.ui.lbl_stats.setText(tr("Test %s: %s…") % (case.ident, self.titles.get(case.ident, "")))
        helper = autotests.Helper(app, project, self.internet)
        result = case.run(helper)
        if inspect.isgenerator(result):
            result = yield from result
        return result

    def _ended(self, kind, value):
        if kind == driver.STOPPED:
            self.results.append(autotest.Result(self.current.ident, self.titles.get(self.current.ident, ""),
                                                autotest.SKIP, tr("przerwane przez Ciebie")))
            self.queue = []
            self._finish()
        elif kind == driver.HALTED:
            self._note(autotest.BAD, value)
        elif kind == driver.TIMEOUT:
            self._note(autotest.BAD, tr("limit czasu"))
        elif kind == driver.FAILED and isinstance(value, autotest.Skip):
            self._note(autotest.SKIP, str(value))
        elif kind == driver.FAILED:
            self._note(autotest.BAD, "%s: %s" % (type(value).__name__, str(value)[:200]))
        else:
            self._note(autotest.BAD if value else autotest.OK, value or "")

    def _note(self, state: str, note: str):
        case = self.current
        messages = list(self.app.chats.session.messages) if self.app.chats.session else []
        numbers = autotest.numbers(messages, time.monotonic() - self.started) if case.group != autotests.APP else None
        if case.ident == "T03" and state == autotest.BAD:
            self.no_model = tr("model się nie wczytał")
        elif case.group != autotests.APP and state == autotest.BAD and messages \
                and not any(m["role"] == "assistant" and (m.get("content") or m.get("tool_calls")) for m in messages):
            if self.app.server.state != srv.READY and not self.app.switches.use_remote:
                self.no_model = tr("serwer modelu przestał działać")
        if case.group != autotests.APP:
            self._keep(case.ident)
        self.results.append(autotest.Result(case.ident, self.titles.get(case.ident, ""), state, note, numbers))
        self._mark(case.ident, state, note)
        self._next()

    def _keep(self, ident: str):
        """Before the next test wipes the folder."""
        try:
            results.keep(Path(self.project), self.run, ident)
        except (OSError, shutil.Error) as e:
            self.ui.lbl_stats.setText(tr("Nie zachowano plików testu: %s") % e)

    def _kept(self) -> str:
        """The lines under the report: where the files are."""
        if not (self.run and self.run.is_dir()):
            return ""
        try:
            packed = results.pack(self.run)
        except OSError as e:
            return "\n\n" + tr("Pliki testów: `%s` (nie spakowano: %s)") % (self.run, e)
        return "\n\n" + tr("**Pliki testów:** **Podgląd** → **Wyniki testów**\nDo wysłania (projekty, płytki, "
                           "obrazki): `%s`") % packed

    def _mark(self, ident: str, state: str, note: str):
        """Show the outcome on the testing page, without overwriting what you marked yourself."""
        old = testplan.results().get(ident)
        if old and not old.get("note", "").startswith("auto"):
            return
        try:
            testplan.mark(ident, state, "auto: " + note if note else "auto")
        except OSError:
            pass

    def _finish(self):
        self.current = None
        model = self.app.cfg.data["remote"].get("model", "") if self.app.switches.use_remote else \
            str(self.app.switches.profile().get("model_path", "")).rsplit("/", 1)[-1]
        text = autotest.report(self.results, model, self.titles)
        try:
            where = tr("Raport zapisany: %s") % autotest.save(text)
        except OSError as e:
            where = tr("Nie zapisano raportu: %s") % e
        self.app.pages.close_page()
        self.app.driver.restore(self.saved)
        self.app.chats.new_session()
        self.app.offers._add_note(text + "\n" + where + self._kept())
        self.ui.lbl_stats.setText(where)
        self.app.offers._notify(tr("Testy automatyczne skończone."))
