"""The window's side of the tool loop (grafit/agent/): carries a call out and asks you when needed."""


from ...extensions import web
from ...workspace.tool_types import PendingEdit
from ...core.i18n import tr
from ...agent import ask, builtin
from ...agent.prompts import MAX_STEPS
from ...agent.loop import ToolLoop
from ...workspace import docs
from .component import Component


class Agent(Component):
    def __init__(self, app):
        super().__init__(app)
        self.awaiting = None         # (call, PendingEdit) waiting for the user's decision
        self.question = None         # the call that asks the user something
        self.loop = ToolLoop(self)

    @property
    def planning(self) -> bool:
        return self.app.chats.planning

    # ---------- what the tool loop (agent/loop.py) asks its host
    @property
    def waiting(self) -> bool:
        return bool(self.awaiting or self.question)
    def answer(self, call, text, status):
        self.app.answers._tool_result(call, text, status)
    def halt(self, message):
        self.ui.lbl_stats.setText(message)
    def tools_done(self):
        self._finish_tools()
    def run(self, call, name, args) -> bool:
        """Carry out one call the loop let through. True when the loop has to wait for the outcome."""
        if call["id"] not in self.loop.passed and self.app.plugins._pre_hooks(call, name, args):
            return True
        if name == "ask_user":
            return self._ask(call, args)
        if name == "run_agent" and self.app.projects.project:
            return self.app.plugins._agent_start(call, args)
        if name.startswith("mcp__"):
            return self.app.plugins._mcp_start(call, name, args)
        if name == "kicad_check" and self.app.projects.project:
            self.app.outside._kicad_tool(call)
            return True
        if name in web.NAMES:
            return self.app.outside._web_start(call, name, args)
        result = builtin.run(name, args, self.app.projects.toolbox, self.app.switches._proj_key() or None)
        if not isinstance(result, PendingEdit):
            self.app.answers._tool_result(call, *result)
            return False
        result.call_id = call["id"]
        result.ask = result.ask or docs.is_design(result.rel)
        self.app.changes._add_edit(result)
        self.awaiting = (call, result)
        if (self.app.switches.auto_edits and not result.ask) or result.auto:
            self.app.changes._decide(True)
        else:
            self.ui.lbl_stats.setText(tr("Czeka na Twoją decyzję: zmiana w prawym panelu."))
            self.app.offers._notify(tr("Zmiana w pliku czeka na Twoją decyzję."))
            self.app.changes._update_edit_buttons()
            self.app.view.render()
        return True
    def _ask(self, call, args) -> bool:
        found = ask.parse(args)
        if not found:
            self.answer(call, "Error: give a question and 2 to 4 options.", tr("błąd argumentów"))
            return False
        question, options = found
        self.question = call
        buttons = [(text, lambda _, t=text: self.reply("The user chose: " + t, t)) for text in options]
        # the last button is what happens when nobody is at the computer
        buttons.append((tr("Zdecyduj sam"), lambda _: self.reply("The user leaves the choice to you.",
                                                                  tr("Zdecyduj sam"))))
        self.ui.ask.ask(tr("Model pyta: %s\nMożesz też wpisać własną odpowiedź i nacisnąć Enter.") % question, buttons)
        self.app.offers._notify(tr("Model ma pytanie."))
        self.app.view.render()
        self.app.view._update_buttons()
        return True
    def reply(self, text: str, shown: str, go_on: bool = True):
        """The answer to the model's question."""
        call, self.question = self.question, None
        if call is None:
            return
        self.ui.ask.close_bar()
        self.answer(call, text, shown[:60])
        self.app.chats._save_now()
        if go_on:
            self._next_tool()
        self.app.view._update_buttons()
    def _next_tool(self):
        self.loop.advance()
    def _finish_tools(self):
        if self.loop.followups and not self.loop.cancelled and self.app.plugins._post_hooks():
            return
        self.loop.followups = []
        self.app.view.render()
        if self.loop.cancelled:
            self.app.chats._save_now()
            self.app.view._update_buttons()
            return
        if self.loop.over_limit:
            why = tr("Limit %d kroków agenta. Napisz „kontynuuj”, żeby pracować dalej.") % MAX_STEPS
            if self.wrap_up(why):
                return
            self.ui.lbl_stats.setText(why)
            self.app.chats._save_now()
            self.app.view._update_buttons()
            return
        self.app.chats.session.start_assistant()
        self.app.chats._save_now()
        self.app.answers._begin("chat")

    def update_notes(self) -> bool:
        """After a task that changed files: one more step for ROADMAP.md and CLAUDE.md, when the model
        has not done it by itself. True when it was asked."""
        project = self.app.projects.project
        if self.loop.noted or self.loop.wrapped or self.app.chats.planning or self.app.autotest.running or not project \
                or not project.rules.get("docs") or not self.app.cfg.data.get("tools_on", True) \
                or not (project.root / "ROADMAP.md").is_file():
            return False
        done = [e.rel for e in self.app.changes.edits if e.status == "applied" and e.task == self.app.chats.task_no]
        design = docs.find(project.root, docs.DESIGN)
        if all(rel.lower().endswith(".md") for rel in done) \
                or "ROADMAP.md" in done and (not design or design.name in done):
            return False
        self.loop.noted = True
        chat = self.app.chats.session
        chat.add_user("Before you finish, bring the project notes up to date with edit_file. In ROADMAP.md tick "
                      "what is done now and add what is left. Change CLAUDE.md only if the rules or the structure "
                      "of the project, or the way it is built and tested, changed. "
                      + ("Change %s only if this task changed a game mechanic (the user is asked before it is "
                         "saved). " % design.name if design else "") + "Change no other file. Then say "
                      "in one or two sentences, in the language of the request, what you noted.")
        chat.messages[-1].update(auto=tr("Aktualizacja ROADMAP.md i CLAUDE.md"), retry=True, notes=True)
        chat.start_assistant()
        self.app.chats._save_now()
        self.app.answers._begin("chat")
        return True

    def wrap_up(self, why: str) -> bool:
        """The work ended without an answer: ask once for a short summary. False when it was asked already."""
        if self.loop.wrapped:
            return False
        self.loop.wrapped = True
        chat = self.app.chats.session
        chat.add_user("Stop working now and call no more tools. In a few sentences, in the language of the request, "
                      "say what you made or changed, what is still wrong and what the user should check.")
        chat.messages[-1].update(auto=why, retry=True)       # shown inside the same answer
        chat.start_assistant()
        self.app.chats._save_now()
        self.app.answers._begin("chat")
        return True
