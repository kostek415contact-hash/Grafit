"""The automatic tests themselves. A test is a function that gets the helper below and returns "" when all is
well, otherwise what is wrong; it may "yield" to let the window work (see ui/window/driver.py).

app_cases.py    the parts that work without a model
model_cases.py  what the model has to do
pcb_cases.py    circuit boards
"""
from dataclasses import dataclass

from ...system import autotest, testplan
from ...system.autotest import Skip
from ...llm import server as srv
from ...core.i18n import tr

APP, MODEL, PCB = "app", "model", "pcb"


@dataclass(frozen=True)
class Case:
    ident: str
    group: str
    run: object                  # function(t) -> str, or a generator returning str
    limit: int = 600             # seconds


CASES = []


def case(ident: str, group: str, limit: int = 600):
    def add(fn):
        CASES.append(Case(ident, group, fn, limit))
        return fn
    return add


class Helper:
    """What a test works with."""

    def __init__(self, win, project, internet: bool):
        self.win, self.project, self.internet = win, project, internet
        self.prompts = {c.ident: c.prompts for c in testplan.load()}

    @property
    def drive(self):
        return self.win.driver

    def prompt(self, ident: str, n: int = 0) -> str:
        """The prompt of docs/testy.md, so the list a person follows and these tests stay the same."""
        found = self.prompts.get(ident) or []
        if len(found) <= n:
            raise Skip(tr("brak promptu %s w docs/testy.md") % ident)
        return found[n]

    def send(self, text: str):
        self.drive.send(text)

    def messages(self) -> list:
        return self.win.chats.session.messages if self.win.chats.session else []

    def answer(self) -> str:
        return "\n".join(m.get("content") or "" for m in self.messages() if m["role"] == "assistant")

    def tools(self) -> list:
        """Names of the tools the model called."""
        return [c["function"]["name"] for m in self.messages() for c in m.get("tool_calls") or []]

    def results(self) -> str:
        return "\n".join(str(m.get("content") or "") for m in self.messages() if m["role"] == "tool")

    def read(self, rel: str) -> str:
        try:
            return (self.project / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def digest(self, rel: str) -> str:
        return autotest.digest(self.project / rel)

    def auto(self):
        self.drive.set_switches(auto=True)

    def need_local_model(self):
        if self.win.switches.use_remote or self.win.server.state != srv.READY:
            raise Skip(tr("tylko dla lokalnego modelu"))


def load() -> list:
    from . import app_cases, editor_cases, model_cases, pcb_cases  # noqa: F401 - importing them fills CASES
    return sorted(CASES, key=lambda c: ({APP: 0, MODEL: 1, PCB: 2}[c.group], c.ident))
