"""The window's side of the tool loop (grafit/agent/): carries a call out and asks you when needed."""


from ...extensions import web
from ...workspace.tool_types import PendingEdit
from ...core.i18n import tr
from ...agent import builtin
from ...agent.prompts import MAX_STEPS
from ...agent.loop import ToolLoop
from .component import Component


class Agent(Component):
    def __init__(self, app):
        super().__init__(app)
        self.awaiting = None         # (call, PendingEdit) waiting for the user's decision
        self.loop = ToolLoop(self)

    @property
    def planning(self) -> bool:
        return self.app.chats.planning

    # ---------- what the tool loop (agent/loop.py) asks its host
    @property
    def waiting(self) -> bool:
        return bool(self.awaiting)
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
            self.ui.lbl_stats.setText(tr("Limit %d kroków agenta. Napisz „kontynuuj”, żeby pracować dalej.") % MAX_STEPS)
            self.app.chats._save_now()
            self.app.view._update_buttons()
            return
        self.app.chats.session.start_assistant()
        self.app.chats._save_now()
        self.app.answers._begin("chat")
