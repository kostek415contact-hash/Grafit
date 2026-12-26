"""Plugins while the model works: MCP servers, hooks and plugin agents."""
import copy
import json

from PyQt6 import sip

from ...extensions import agents, keyring, hubnet, ext_config, hook_runs, mcp
from ...llm import remote
from ...core.i18n import tr
from .component import Component


class Plugins(Component):
    def __init__(self, app):
        super().__init__(app)
        self.mcp_servers = {}                # (plugin, name) -> connected ext.Server
        self.mcp_failed = {}                 # (plugin, name) -> what went wrong this time
        self.mcp_connecting = []
        self.subagent = None                    # (tool call, AgentWorker)
        self.mcp_table = {}                  # tool name the model sees -> (server, tool)
        self.mcp_call = None                 # waiting for consent or for the server
        self.mcp_always = set()              # (chat, tool) the user let run without asking again
        self.ext_job = 0                     # number of the background plugin job we wait for
        self.ext_seq = 0
        self.stop_hooked = False

    # ---------- plugins: MCP servers and hooks (other people's programs, see ext.py)
    def _ext_run(self, label, fn, then):
        """Run fn in a thread; then(result, error) unless the user pressed Stop in the meantime."""
        self.ext_seq += 1
        number = self.ext_job = self.ext_seq

        def done(result, error):
            if sip.isdeleted(self.app) or self.ext_job != number:
                return
            self.ext_job = 0
            then(result, error)
            self.app.view._update_buttons()
        task = hubnet.Task(fn)
        task.done.connect(done)
        task.start()
        self.ui.lbl_stats.setText(label)
        self.app.view._update_buttons()
    def _stop_ext(self):
        self.ext_job = 0
        if self.app.outside.kicad_call:
            if not self.app.chats.session.tool_result_for(self.app.outside.kicad_call["id"]):
                self.app.answers._tool_result(self.app.outside.kicad_call, "Cancelled by the user.", tr("anulowano"))
            self.app.outside.kicad_call = None
        if self.mcp_call:
            call = self.mcp_call[0]
            self.mcp_call = None
            self.ui.ask.close_bar()
            self.app.answers._tool_result(call, "Cancelled by the user.", tr("anulowano"))
        self.mcp_reset()
    def _project_dir(self) -> str:
        return str(self.app.projects.project.root) if self.app.projects.project else ""
    def _connect_mcp(self, then) -> bool:
        """Start the switched-on servers that are not running yet. True while the caller has to wait."""
        if not self.app.cfg.data.get("tools_on", True):
            return False
        project = self._project_dir()
        wanted = {(pid, name): spec for pid, name, spec in ext_config.active(self.app.cfg)[0]}
        for key in list(self.mcp_servers):
            s = self.mcp_servers[key]
            if key not in wanted or not s.alive or s.project != project:
                self.mcp_servers.pop(key).close()
        missing = [k for k in wanted if k not in self.mcp_servers and k not in self.mcp_failed]
        if not missing:
            return False
        known = copy.deepcopy(self.app.cfg.data.get("plugin_env", {}))
        servers = [mcp.Server(pid, name, wanted[pid, name], {}, project) for pid, name in missing]

        self.mcp_connecting = servers

        def connect():
            out = []
            for server in servers:
                try:
                    # tokens come from the wallet here: it may wait for you to unlock it
                    server.fill(keyring.values(known.get(server.pid, {}), server.pid))
                    server.start()
                    out.append((server, ""))
                except Exception as e:  # noqa: BLE001 - one broken server must not stop the chat
                    server.close()
                    out.append((server, str(e)))
            return out

        def connected(result, error):
            self.mcp_connecting = []
            for server, problem in result or []:
                key = (server.pid, server.name)
                if problem:
                    self.mcp_failed[key] = problem
                    self.app.offers._add_note(tr("Serwer MCP „%s” nie działa: %s") % (server.name, problem))
                else:
                    self.mcp_servers[key] = server
                    self.app.cfg.data["mcp_tools"].setdefault(server.pid, {})[server.name] = mcp.tool_list(server)
                    self.app.cfg.save()
            if error:
                self.mcp_failed.update({k: error for k in missing})
            then()
        self._ext_run(tr("Łączę z serwerem MCP (pierwszy raz może potrwać)…"), connect, connected)
        return True
    def mcp_reset(self):
        """A plugin's permissions or tokens changed: connect again with the new ones."""
        for server in list(self.mcp_servers.values()) + self.mcp_connecting:
            server.close()
        self.mcp_servers, self.mcp_failed, self.mcp_connecting = {}, {}, []
    def _mcp_start(self, call, name, args) -> bool:
        """True if the loop has to wait; False if the call was already answered."""
        found = self.mcp_table.get(name)
        if not found or not self.app.cfg.data.get("tools_on", True):
            self.app.answers._tool_result(call, "Error: unknown tool.", tr("błąd"))
            return False
        server, tool = found
        self.mcp_call = (call, server, tool, args)
        key = (self.app.chats.session.id, name)
        if key in self.mcp_always and not self.app.switches.web_tainted:
            self._mcp_go()
            return True
        shown = json.dumps(args, ensure_ascii=False)
        actions = [(tr("Zezwól raz"), lambda _: self._mcp_go())]
        if not self.app.switches.web_tainted:
            def always(_):
                self.mcp_always.add(key)
                self._mcp_go()
            actions.append((tr("Zawsze w tym czacie"), always))
        actions.append((tr("Odmów"), lambda _: self._mcp_finish("Error: the user refused this call.", tr("odmówiono"))))
        self.ui.ask.ask(tr("Plugin chce użyć narzędzia „%s” (serwer %s).\n%s") % (
            tool, server.name, shown[:600] + ("…" if len(shown) > 600 else "")), actions)
        self.app.offers._notify(tr("Model czeka na zgodę na użycie narzędzia pluginu."))
        self.app.view.render()
        self.app.view._update_buttons()
        return True
    def _mcp_go(self):
        if not self.mcp_call:
            return
        call, server, tool, args = self.mcp_call

        def done(result, error):
            if not error:
                self.app.chats.session.data["web"] = True        # outside text is in the chat: nothing auto-approved
            self._mcp_finish("Error: %s" % error if error else result,
                             tr("błąd: %s") % error[:60] if error else tr("serwer %s") % server.name)
        self._ext_run(tr("Narzędzie pluginu: %s…") % tool, lambda: server.call(tool, args), done)
    def _mcp_finish(self, text, status):
        if not self.mcp_call:
            return
        call = self.mcp_call[0]
        self.mcp_call = None
        self.app.answers._tool_result(call, text, status)
        self.app.chats._save_now()
        self.app.agent._next_tool()
        self.app.view._update_buttons()
    def _payload(self, **more) -> dict:
        return dict(more, session_id=self.app.chats.session.id)
    def _hook_notes(self, problems):
        if problems:
            self.ui.lbl_stats.setText("; ".join(problems)[:300])
    def _prompt_hooks(self, text, then):
        hooks = ext_config.active(self.app.cfg)[1]
        first = sum(m["role"] == "user" for m in self.app.chats.session.messages) == 1
        events = [e for e in ("SessionStart", "UserPromptSubmit")
                  if hook_runs.has_hooks(hooks, e) and (first or e != "SessionStart")]
        if not events:
            then()
            return
        payload, project = self._payload(prompt=text), self._project_dir()

        def run():
            return [hook_runs.run_hooks(hooks, e, payload, project) for e in events]

        def done(result, error):
            block = next((b for b, _c, _p in result or [] if b), "")
            context = "\n".join(c for _b, c, _p in result or [] if c)
            if block:
                self.app.chats.session.drop_empty_partial()
                self.app.offers._add_note(tr("Plugin zatrzymał to polecenie: %s") % block)
                return
            user = next((m for m in reversed(self.app.chats.session.messages) if m["role"] == "user"), None)
            if context and user is not None:
                user.setdefault("display", user["content"])
                user.setdefault("files", [])
                user["files"] = user["files"] + [tr("hooki pluginów")]
                user["content"] += "\n\n[Added by a plugin hook]\n" + context[:6000]
            then()
            self._hook_notes([x for _b, _c, p in result or [] for x in p] + ([error] if error else []))
        self._ext_run(tr("Hooki pluginów…"), run, done)
    def _pre_hooks(self, call, name, args) -> bool:
        hooks = ext_config.active(self.app.cfg)[1]
        shown, data = hook_runs.hook_input(name, args, self._project_dir())
        if not hook_runs.has_hooks(hooks, "PreToolUse", shown):
            return False
        payload, project = self._payload(tool_name=shown, tool_input=data), self._project_dir()

        def done(result, error):
            block, context, problems = result or ("", "", [error])
            if block:
                self.app.answers._tool_result(call, "Error: blocked by a plugin hook: %s" % block, tr("zablokował plugin"))
            else:
                self.app.agent.loop.put_back(call)
            self._hook_notes([p for p in problems if p])
            self.app.agent._next_tool()
        self._ext_run(tr("Hooki pluginów…"), lambda: hook_runs.run_hooks(hooks, "PreToolUse", payload, project), done)
        return True
    def _post_hooks(self) -> bool:
        hooks = ext_config.active(self.app.cfg)[1]
        root, todo = self._project_dir(), []
        for call, text in self.app.agent.loop.followups:
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
                shown, data = hook_runs.hook_input(call["function"]["name"], args, root)
            except (ValueError, TypeError, AttributeError):
                continue
            if hook_runs.has_hooks(hooks, "PostToolUse", shown):
                todo.append((call["id"], self._payload(tool_name=shown, tool_input=data,
                                                       tool_response=text[:4000])))
        self.app.agent.loop.followups = []
        if not todo:
            return False

        def run():
            return [(cid, hook_runs.run_hooks(hooks, "PostToolUse", payload, root)) for cid, payload in todo]

        def done(result, error):
            problems = [error] if error else []
            for cid, (block, context, trouble) in result or []:
                message = self.app.chats.session.tool_result_for(cid)
                extra = "\n".join(x for x in (block, context) if x)
                if message and extra:
                    message["content"] += "\n\n[Plugin hook]\n" + extra[:4000]
                    message["ui"] += " · hook"
                problems += trouble
            self.app.agent._finish_tools()
            self._hook_notes(problems)
        self._ext_run(tr("Hooki pluginów…"), run, done)
        return True
    def _stop_hooks(self) -> bool:
        """True when Stop hooks run first; what the answer offers next then follows them."""
        hooks = ext_config.active(self.app.cfg)[1]
        if self.stop_hooked or not hook_runs.has_hooks(hooks, "Stop"):
            return False
        self.stop_hooked = True                       # once per request: a hook cannot loop the model
        payload, project = self._payload(stop_hook_active=False), self._project_dir()

        def done(result, error):
            block, _context, problems = result or ("", "", [error])
            self._hook_notes([p for p in problems if p])
            if block:
                self.app.chats.session.add_user("A plugin hook asks you to continue: %s" % block[:4000])
                self.app.chats.session.messages[-1]["auto"] = tr("hook pluginu prosi o dokończenie")
                self.app.chats.session.start_assistant()
                self.app.agent.loop.reset()
                self.app.chats._save_now()
                self.app.answers._begin("chat")
            elif self.app.offers.design:
                self.app.offers._offer_design()
            elif self.app.offers.prop_script:
                self.app.offers._offer_prop()
            else:
                self.app.offers._offer_check()
        self._ext_run(tr("Hooki pluginów…"), lambda: hook_runs.run_hooks(hooks, "Stop", payload, project), done)
        return True

    # ---------- plugin agents: a read-only helper with its own context
    def _agent_start(self, call, args) -> bool:
        found = agents.agents(self.app.switches._proj_key() or None).get(str(args.get("name", "")))
        task = str(args.get("task", "")).strip()
        if not found or not task or not self.app.projects.toolbox:
            self.app.answers._tool_result(call, "Error: no such helper, or the task is empty.", tr("błąd"))
            return False
        profile = copy.deepcopy(self.app.switches.profile())
        far = None
        if self.app.switches.use_remote:
            try:
                far = remote.endpoint(self.app.cfg.data["remote"])
            except ValueError as e:
                self.app.answers._tool_result(call, "Error: %s" % e, tr("błąd"))
                return False
        w = agents.AgentWorker(profile["host"], profile["port"], far, profile, found["body"], task, self.app.projects.toolbox,
                               ext_config.active(self.app.cfg)[1], self.app)
        name = str(args.get("name", ""))
        w.step.connect(lambda what: self.ui.lbl_stats.setText(tr("Pomocnik %s: %s") % (name, what)))

        def done(report, error):
            if sip.isdeleted(self.app) or self.subagent is None or self.subagent[1] is not w:
                return
            self.subagent = None
            w.wait(3000)
            w.deleteLater()
            self.app.answers._tool_result(call, "Error: %s" % error if error else report,
                              tr("błąd: %s") % error[:60] if error else tr("pomocnik %s, użył narzędzi: %d") % (name, w.used))
            self.app.chats._save_now()
            self.app.agent._next_tool()
            self.app.view._update_buttons()
        w.done.connect(done)
        self.subagent = (call, w)
        w.start()
        self.ui.lbl_stats.setText(tr("Pomocnik %s pracuje…") % name)
        self.app.view.render()
        self.app.view._update_buttons()
        return True
    def _stop_agent(self):
        call, w = self.subagent
        self.subagent = None
        w.stop()
        w.wait(3000)
        self.app.answers._tool_result(call, "Cancelled by the user.", tr("anulowano"))
