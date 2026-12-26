"""Running the task queue (system/taskqueue.py): one new chat per task, nobody at the computer."""
import shutil
import time
from pathlib import Path

from PyQt6.QtCore import QDateTime, QProcess, QTime, QTimer

from ...core.i18n import tr
from ...llm import server as srv
from ...modes import props
from ...system import autotest, taskqueue
from . import driver
from .component import Component

LIMIT = 1800         # seconds for one task


class TaskRunner(Component):
    def __init__(self, app):
        super().__init__(app)
        self.done = []               # (text, ok, seconds, files, note)
        self.current = None
        self.saved = {}
        self.options = {}
        self.started = 0.0
        self.edits_before = 0
        self.alarm = QTimer(app, singleShot=True)
        self.alarm.timeout.connect(self._rang)
        self.planned = ""            # the hour the queue waits for, "" when it does not
        self.awake = None            # the program that keeps the computer from sleeping
        self.limit = LIMIT

    @property
    def running(self) -> bool:
        return self.current is not None

    def blocker(self) -> str:
        if self.app.driver.running or self.app.switches.busy:
            return tr("Poczekaj, aż model skończy pracę.")
        if not any(r["state"] != taskqueue.DONE for r in taskqueue.load()):
            return tr("Kolejka jest pusta.")
        ready = self.app.switches.use_remote or self.app.server.state == srv.READY
        if not ready and not self.app.switches.profile().get("model_path"):
            return tr("Najpierw wybierz model.")
        return ""

    def start(self, run_code: bool = False, sleep_after: bool = False):
        why = self.blocker()
        if why:
            self.ui.lbl_stats.setText(why)
            return
        self.cancel()
        self.app.pages.close_page()
        for r in taskqueue.load():
            if r["state"] in (taskqueue.RUNNING, taskqueue.FAILED):
                taskqueue.update(r["id"], state=taskqueue.WAITING, result="")
        self.saved = self.app.driver.remember()
        self.options = {"run_code": run_code, "sleep_after": sleep_after}
        self.done = []
        self._stay_awake()
        self._next()

    def schedule(self, hour: int, minute: int, run_code: bool = False, sleep_after: bool = False):
        """Start at the given hour (today, or tomorrow when that has passed). Grafit has to stay open."""
        why = self.blocker()
        if why:
            self.ui.lbl_stats.setText(why)
            return
        now = QDateTime.currentDateTime()
        when = QDateTime(now.date(), QTime(hour, minute))
        if when <= now:
            when = when.addDays(1)
        self.cancel()
        self.options = {"run_code": run_code, "sleep_after": sleep_after}
        self.planned = "%02d:%02d" % (hour, minute)
        self.alarm.start(int(now.msecsTo(when)))
        self._stay_awake()
        self.ui.lbl_stats.setText(tr("Kolejka wystartuje o %s. Nie zamykaj Grafita.") % self.planned)

    def cancel(self):
        if self.planned:
            self.alarm.stop()
            self.planned = ""
            self._allow_sleep()

    def _rang(self):
        options, self.planned = dict(self.options), ""
        self._allow_sleep()
        why = self.blocker()
        if why:
            self.app.offers._add_note(tr("Kolejka nie wystartowała: %s") % why)
            self.app.offers._notify(tr("Kolejka nie wystartowała: %s") % why)
            return
        self.start(**options)

    def _next(self):
        row = next((r for r in taskqueue.load() if r["state"] == taskqueue.WAITING), None)
        if row is None:
            self._finish()
            return
        self.current, self.started = row, time.monotonic()
        taskqueue.update(row["id"], state=taskqueue.RUNNING)
        if row["project"] and not Path(row["project"]).is_dir():
            self._task_done(False, tr("nie ma folderu projektu"))
            return
        self.app.driver.begin(self._script(row), self._ended, self.limit)

    def _script(self, row: dict):
        app, drive = self.app, self.app.driver
        if row["project"]:
            app.projects.open_project(row["project"])
            if not app.projects.project or str(app.projects.project.root) != row["project"]:
                return False, tr("nie udało się otworzyć projektu")
        app.chats.new_session()
        self.edits_before = len(app.changes.edits)
        drive.set_switches(auto=True)                # changes go in; restore points keep the old files
        self.ui.kind_box.setCurrentIndex(0)
        drive.on_ask = self._answer
        drive.send(row["text"])
        app.chats.save_now_titled()
        yield
        messages = app.chats.session.messages if app.chats.session else []
        if not any(m["role"] == "assistant" and (m.get("content") or m.get("tool_calls")) for m in messages):
            return None, self.ui.lbl_stats.text() or tr("brak odpowiedzi")     # the model does not work at all
        if autotest.looped(messages):
            return False, tr("model się zapętlił")
        return True, ""

    def _answer(self) -> bool:
        """Tests and Blender run only if you ticked that before leaving; Blender only in the sandbox."""
        offers = self.app.offers
        if not self.options.get("run_code"):
            return False
        if offers.prop_script and props.sandbox_works():
            blender = props.find_blender(self.app.cfg.data.get("blender", ""))
            if blender and blender != props.FLATPAK:
                script = offers.prop_script
                self.ui.ask.close_bar()
                offers._run_prop(script, blender, True)
                return True
        if offers.run_changed and "test" in offers._commands():
            self.ui.ask.close_bar()
            offers._run_check("test")
            return True
        return False

    def _ended(self, kind, value):
        if kind == driver.STOPPED:
            self._task_done(False, tr("przerwane przez Ciebie"), go_on=False)
        elif kind == driver.TIMEOUT:
            self._task_done(False, tr("limit czasu"))
        elif kind in (driver.FAILED, driver.HALTED):
            self._task_done(False, str(value)[:200])
        else:
            ok, note = value
            self._task_done(bool(ok), note, go_on=ok is not None)

    def _task_done(self, ok: bool, note: str, go_on: bool = True):
        row, self.current = self.current, None
        edits = self.app.changes.edits[self.edits_before:]
        files = sorted({e.rel for e in edits if e.status == "applied"})
        self.edits_before = len(self.app.changes.edits)
        self.done.append((row["text"], ok, round(time.monotonic() - self.started), files, note))
        taskqueue.update(row["id"], state=taskqueue.DONE if ok else taskqueue.FAILED, result=note)
        if go_on:
            self._next()
        else:
            self._finish()

    def _finish(self):
        self.current = None
        text = taskqueue.report(self.done, sum(r["state"] == taskqueue.WAITING for r in taskqueue.load()))
        try:
            where = tr("Raport zapisany: %s") % taskqueue.save_report(text)
        except OSError as e:
            where = tr("Nie zapisano raportu: %s") % e
        self.app.driver.restore(self.saved)
        self.app.chats.new_session()
        self.app.offers._add_note(text + "\n" + where)
        self.ui.lbl_stats.setText(where)
        self.app.offers._notify(tr("Kolejka zadań skończona."))
        self._allow_sleep()
        if self.options.get("sleep_after") and self.app.server.state == srv.READY:
            self.app.serving.hibernate()

    # ---------- the computer must not fall asleep in the middle of the night's work
    def _stay_awake(self):
        if not shutil.which("systemd-inhibit"):
            return
        self.awake = QProcess(self)
        # "cat" ends when the pipe is closed, and with it the lock is gone, also if Grafit crashes
        self.awake.start("systemd-inhibit", ["--what=sleep:idle", "--who=Grafit", "--why=" + tr("Kolejka zadań"), "cat"])

    def _allow_sleep(self):
        process, self.awake = self.awake, None
        if process:
            process.closeWriteChannel()
            process.finished.connect(process.deleteLater)
