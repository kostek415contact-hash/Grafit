"""Working without a person at the computer: a script is run step by step, and whatever would wait for a click
is answered for you. The automatic tests and the task queue both use it.

A script is a generator. "yield" waits until nothing is being worked on any more; "yield check" also waits until
check() is true. What the script returns is handed to the function given to begin()."""
import time

from PyQt6.QtCore import QTimer

from ...core.i18n import tr
from .component import Component

SETTLED = 3          # quiet ticks before a step counts as finished
TICK_MS = 500
FINISHED, STOPPED, TIMEOUT, FAILED, HALTED = "finished", "stopped", "timeout", "failed", "halted"


class Now:
    """A check that does not wait for quiet: "yield Now(check)" goes on as soon as check() is true."""

    def __init__(self, check):
        self.check = check

    def __call__(self) -> bool:
        return self.check()


class Driver(Component):
    def __init__(self, app):
        super().__init__(app)
        self.script = None
        self.on_end = None
        self.waiting = None            # what the script waits for, besides quiet
        self.on_ask = None             # a script may answer a question itself; True when it did
        self.approve = False           # what to do with a change that waits for approval
        self.idle = 0
        self.started = 0.0
        self.limit = 600
        self.timed_out = False
        self.own_stop = False          # the script stopped the model itself (not you)
        self.sending = False
        self.timer = QTimer(app)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.tick)

    @property
    def running(self) -> bool:
        return self.script is not None

    def begin(self, script, on_end, limit: float = 600):
        """on_end(kind, value): what the script returned, or why it did not get to the end."""
        self.script, self.on_end, self.limit = script, on_end, limit
        self.waiting = self.on_ask = None
        self.approve = self.timed_out = self.own_stop = False
        self.idle, self.started = SETTLED - 1, time.monotonic()
        self.app.agent.loop.cancelled, self.app.agent.loop.halted = False, ""
        self.timer.start()                  # the first step comes from the timer: the window stays responsive
        self.app.view._update_buttons()

    # ---------- what a script does
    def send(self, text: str):
        """Put a message into the box and send it, as you would."""
        self.own_stop = False
        self.ui.input.setPlainText(text)
        self.sending = True
        try:
            self.app.chats.send()
        finally:
            self.sending = False

    def stop_model(self):
        self.own_stop = True
        self.app.answers.stop_generation()

    # ---------- running it
    def quiet(self) -> bool:
        app = self.app
        return not (app.switches.busy or app.offers.checking or app.boards.pending)

    def answer_questions(self):
        app = self.app
        if app.agent.awaiting:
            ok = self.approve(app.agent.awaiting[1]) if callable(self.approve) else self.approve
            app.changes._decide(bool(ok), "Refused: nobody is at the computer.", tr("odmówiono"))
            return
        if app.agent.question:
            self.ui.ask.buttons[-1].click()                     # "decide yourself"
            return
        if not self.ui.ask.isHidden() and self.ui.ask.buttons:
            if not (self.on_ask and self.on_ask()):
                self.ui.ask.buttons[-1].click()         # the last button always means "no"
        if app.outside.web_call and not app.outside.web_worker and self.ui.ask.isHidden():
            app.outside._web_finish("Error: nobody is at the computer to allow this.", tr("odmówiono"))

    def tick(self):
        if self.script is None:
            return
        if self.app.agent.loop.cancelled and not self.own_stop:
            why = self.app.agent.loop.halted          # loop protection is a failed step, not your Stop
            self.end(HALTED if why else STOPPED, why or None)
            return
        self.answer_questions()
        if self.script is None:
            return
        late = time.monotonic() - self.started > self.limit
        if late and not self.timed_out:
            self.timed_out = True
            self.stop_model()
        if isinstance(self.waiting, Now) and self.waiting():
            self.step()                             # this one is waited for while the model still works
            return
        if not self.quiet():
            self.idle = 0
            if late and time.monotonic() - self.started > self.limit + 60:
                self.end(TIMEOUT, None)             # it does not even stop
            return
        self.idle += 1
        if self.idle < SETTLED:
            return
        if self.timed_out:
            self.end(TIMEOUT, None)
        elif self.waiting is None or self.waiting():
            self.step()

    def step(self):
        script = self.script
        try:
            self.waiting = next(script)
            self.idle = 0
        except StopIteration as e:
            self.end(FINISHED, e.value)
        except Exception as e:  # noqa: BLE001 - one broken step must not leave the window half set up
            self.end(FAILED, e)

    def end(self, kind: str, value):
        script, self.script = self.script, None
        if script is None:
            return
        self.timer.stop()
        self.waiting = self.on_ask = None
        try:
            script.close()
        except Exception:  # noqa: BLE001
            pass
        if not self.app.switches.busy:
            self.ui.ask.close_bar()
        self.app.view._update_buttons()
        self.on_end(kind, value)

    # ---------- the window as you left it
    def remember(self) -> dict:
        app, data = self.app, self.app.cfg.data
        return {"project": app.projects.project.root if app.projects.project else None,
                "mode": self.ui.mode_box.currentIndex(), "kind": self.ui.kind_box.currentIndex(),
                "plan": self.ui.btn_plan.isChecked(), "web": data["web"].get("mode", "off"),
                "tools": data.get("tools_on", True), "last": data.get("last_project", ""),
                "recent": list(data.get("recent_projects", []))}

    def set_switches(self, auto: bool, web: str = "off", tools: bool = True):
        self.ui.mode_box.setCurrentIndex(1 if auto else 0)
        self.ui.btn_plan.setChecked(False)
        self.app.cfg.data["web"]["mode"] = web
        self.app.cfg.data["tools_on"] = tools
        self.ui.btn_tools.setChecked(tools)
        self.app.models._update_option_chips()

    def restore(self, saved: dict):
        data = self.app.cfg.data
        self.set_switches(False, saved["web"], saved["tools"])
        self.ui.mode_box.setCurrentIndex(saved["mode"])
        self.ui.kind_box.setCurrentIndex(saved["kind"])
        self.ui.btn_plan.setChecked(saved["plan"])
        if saved["project"] and saved["project"].is_dir():
            self.app.projects.open_project(str(saved["project"]))
        elif not saved["project"]:
            self.app.projects.close_project()
        data["last_project"], data["recent_projects"] = saved["last"], saved["recent"]
        self.app.cfg.save()
        self.app.chats._refresh_projects()
