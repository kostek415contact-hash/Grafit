"""The window's side of the tool loop (grafit/agent/): carries a call out and asks you when needed."""


from ...extensions import web
from ...workspace.tools import PendingEdit
from ...core.i18n import tr
from ...agent import builtin
from ...agent.prompts import MAX_STEPS


class AgentMixin:
    # ---------- what the tool loop (agent/loop.py) asks its host
    @property
    def waiting(self) -> bool:
        return bool(self.awaiting)

    def answer(self, call, text, status):
        self._tool_result(call, text, status)

    def halt(self, message):
        self.lbl_stats.setText(message)

    def tools_done(self):
        self._finish_tools()

    def run(self, call, name, args) -> bool:
        """Carry out one call the loop let through. True when the loop has to wait for the outcome."""
        if call["id"] not in self.loop.passed and self._pre_hooks(call, name, args):
            return True
        if name == "run_agent" and self.project:
            return self._agent_start(call, args)
        if name.startswith("mcp__"):
            return self._mcp_start(call, name, args)
        if name == "kicad_check" and self.project:
            self._kicad_tool(call)
            return True
        if name in web.NAMES:
            return self._web_start(call, name, args)
        result = builtin.run(name, args, self.toolbox, self._proj_key() or None)
        if not isinstance(result, PendingEdit):
            self._tool_result(call, *result)
            return False
        result.call_id = call["id"]
        self._add_edit(result)
        self.awaiting = (call, result)
        if self.auto_edits or result.auto:
            self._decide(True)
        else:
            self.lbl_stats.setText(tr("Czeka na Twoją decyzję: zmiana w prawym panelu."))
            self._notify(tr("Zmiana w pliku czeka na Twoją decyzję."))
            self._update_edit_buttons()
            self.render()
        return True

    def _next_tool(self):
        self.loop.advance()

    def _finish_tools(self):
        if self.loop.followups and not self.loop.cancelled and self._post_hooks():
            return
        self.loop.followups = []
        self.render()
        if self.loop.cancelled:
            self._save_now()
            self._update_buttons()
            return
        if self.loop.over_limit:
            self.lbl_stats.setText(tr("Limit %d kroków agenta. Napisz „kontynuuj”, żeby pracować dalej.") % MAX_STEPS)
            self._save_now()
            self._update_buttons()
            return
        self.session.start_assistant()
        self._save_now()
        self._begin("chat")
