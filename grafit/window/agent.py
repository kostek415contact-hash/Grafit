"""The tool loop: which calls run, hooks, MCP, subagents, web."""
import copy
import json

from PyQt6 import sip

from .. import agents, ext, keyring, kicad, kicad_symbols, market, plugins, remote, web
from ..project import ToolError
from ..sessions import Session
from ..tools import PendingEdit
from ..i18n import tr
from .common import MAX_STEPS, PLAN_TOOLS


class AgentMixin:
    def _next_tool(self):
        while self.tool_queue and not self.awaiting and not self.cancel_run:
            call = self.tool_queue.pop(0)
            name = call["function"]["name"]
            raw = call["function"]["arguments"] or ""
            try:
                args = json.loads(raw) if raw.strip() else {}
                if not isinstance(args, dict):
                    raise ValueError
            except ValueError:
                self.recent_calls.append((name, "broken arguments"))
                if self.recent_calls[-6:].count((name, "broken arguments")) >= 5:
                    self._tool_result(call, "Error: repeated broken call.", tr("pętla"))
                    self.cancel_run = True
                    self.lbl_stats.setText(tr("Model 5 razy podał błędne argumenty narzędzia. Zatrzymano."))
                    continue
                self._tool_result(call, "Error: the arguments were not a valid JSON object. "
                                        "Call the tool again with valid JSON.", tr("błąd argumentów"))
                continue
            key = (name, json.dumps(args, sort_keys=True))
            self.recent_calls.append(key)
            repeats = self.recent_calls[-6:].count(key)
            if repeats >= 5:
                self._tool_result(call, "Error: repeated call.", tr("pętla"))
                self.cancel_run = True
                self.lbl_stats.setText(tr("Wykryto pętlę (to samo wywołanie 5 razy). Zatrzymano."))
                continue
            if self.recent_calls[-3:].count(key) == 3:
                self._tool_result(call, "Error: you already made this exact call. Change your approach "
                                        "or answer with what you know.", tr("powtórzone wywołanie"))
                continue
            if self.planning and name not in PLAN_TOOLS:
                self._tool_result(call, "Error: plan mode is on, nothing may be changed yet. Answer with the plan.",
                                  tr("odmówiono: tryb planu"))
                continue
            if call["id"] not in self.pre_passed and self._pre_hooks(call, name, args):
                return
            if name == "run_agent" and self.project:
                if self._agent_start(call, args):
                    return
                continue
            if name.startswith("mcp__"):
                if self._mcp_start(call, name, args):
                    return
                continue
            if name == "kicad_check" and self.project:
                self._kicad_tool(call)
                return
            if name in web.NAMES:
                if self._web_start(call, name, args):
                    return
                continue
            if name == "kicad_pins":
                part = str(args.get("part", ""))[:80]
                try:
                    text = kicad_symbols.describe(part)
                    self._tool_result(call, text, tr("znalezione") if "Pins (" in text else tr("brak w bibliotece"))
                except OSError as e:
                    self._tool_result(call, "Error: %s" % e, tr("błąd"))
                continue
            if name == "use_skill":
                found = plugins.skills(self._proj_key() or None).get(str(args.get("name", "")))
                self._tool_result(call, found["body"][:8000] if found else "Error: no such skill.",
                                  tr("wczytano") if found else tr("błąd"))
                continue
            try:
                if self.toolbox is None:
                    raise ToolError("No project is open.")
                res = self.toolbox.execute(name, args)
            except ToolError as e:
                blocked = str(e).startswith("BLOCKED") or "protected file" in str(e) or "read-only" in str(e)
                self._tool_result(call, "Error: %s" % e,
                                  tr("ZABLOKOWANE (plik chroniony)") if blocked else tr("błąd: %s") % str(e)[:60])
                continue
            except Exception as e:  # noqa: BLE001 - never let a tool crash the app
                self._tool_result(call, "Error: tool failed (%s)." % e, tr("błąd narzędzia"))
                continue
            if isinstance(res, PendingEdit):
                res.call_id = call["id"]
                self._add_edit(res)
                if self.auto_edits or res.auto:
                    self.awaiting = (call, res)
                    self._decide(True)
                    return
                else:
                    self.awaiting = (call, res)
                    self.lbl_stats.setText(tr("Czeka na Twoją decyzję: zmiana w prawym panelu."))
                    self._notify(tr("Zmiana w pliku czeka na Twoją decyzję."))
                    self._update_edit_buttons()
                    self.render()
                    return
            else:
                self._tool_result(call, res.text, res.ui)
        if not self.tool_queue and not self.awaiting:
            self._finish_tools()

    # ---------- plugins: MCP servers and hooks (other people's programs, see ext.py)
    def _ext_run(self, label, fn, then):
        """Run fn in a thread; then(result, error) unless the user pressed Stop in the meantime."""
        self.ext_seq += 1
        number = self.ext_job = self.ext_seq

        def done(result, error):
            if sip.isdeleted(self) or self.ext_job != number:
                return
            self.ext_job = 0
            then(result, error)
            self._update_buttons()
        task = market.Task(fn)
        task.done.connect(done)
        task.start()
        self.lbl_stats.setText(label)
        self._update_buttons()

    def _stop_ext(self):
        self.ext_job = 0
        if self.kicad_call:
            if not self.session.tool_result_for(self.kicad_call["id"]):
                self._tool_result(self.kicad_call, "Cancelled by the user.", tr("anulowano"))
            self.kicad_call = None
        if self.mcp_call:
            call = self.mcp_call[0]
            self.mcp_call = None
            self.ask.close_bar()
            self._tool_result(call, "Cancelled by the user.", tr("anulowano"))
        self.mcp_reset()                               # one may be stuck: start afresh later

    def _project_dir(self) -> str:
        return str(self.project.root) if self.project else ""

    def _connect_mcp(self, then) -> bool:
        """Start the switched-on servers that are not running yet. True while the caller has to wait."""
        if not self.cfg.data.get("tools_on", True):
            return False
        project = self._project_dir()
        wanted = {(pid, name): spec for pid, name, spec in ext.active(self.cfg)[0]}
        for key in list(self.mcp_servers):
            s = self.mcp_servers[key]
            if key not in wanted or not s.alive or s.project != project:
                self.mcp_servers.pop(key).close()
        missing = [k for k in wanted if k not in self.mcp_servers and k not in self.mcp_failed]
        if not missing:
            return False
        known = copy.deepcopy(self.cfg.data.get("plugin_env", {}))
        servers = [ext.Server(pid, name, wanted[pid, name], {}, project) for pid, name in missing]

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
                    self._add_note(tr("Serwer MCP „%s” nie działa: %s") % (server.name, problem))
                else:
                    self.mcp_servers[key] = server
                    self.cfg.data["mcp_tools"].setdefault(server.pid, {})[server.name] = ext.tool_list(server)
                    self.cfg.save()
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
        if not found or not self.cfg.data.get("tools_on", True):
            self._tool_result(call, "Error: unknown tool.", tr("błąd"))
            return False
        server, tool = found
        self.mcp_call = (call, server, tool, args)
        key = (self.session.id, name)
        if key in self.mcp_always and not self.web_tainted:
            self._mcp_go()
            return True
        shown = json.dumps(args, ensure_ascii=False)
        actions = [(tr("Zezwól raz"), lambda _: self._mcp_go())]
        if not self.web_tainted:
            def always(_):
                self.mcp_always.add(key)
                self._mcp_go()
            actions.append((tr("Zawsze w tym czacie"), always))
        actions.append((tr("Odmów"), lambda _: self._mcp_finish("Error: the user refused this call.", tr("odmówiono"))))
        self.ask.ask(tr("Plugin chce użyć narzędzia „%s” (serwer %s).\n%s") % (
            tool, server.name, shown[:600] + ("…" if len(shown) > 600 else "")), actions)
        self._notify(tr("Model czeka na zgodę na użycie narzędzia pluginu."))
        self.render()
        self._update_buttons()
        return True

    def _mcp_go(self):
        if not self.mcp_call:
            return
        call, server, tool, args = self.mcp_call

        def done(result, error):
            if not error:
                self.session.data["web"] = True        # outside text is in the chat: nothing auto-approved
            self._mcp_finish("Error: %s" % error if error else result,
                             tr("błąd: %s") % error[:60] if error else tr("serwer %s") % server.name)
        self._ext_run(tr("Narzędzie pluginu: %s…") % tool, lambda: server.call(tool, args), done)

    def _mcp_finish(self, text, status):
        if not self.mcp_call:
            return
        call = self.mcp_call[0]
        self.mcp_call = None
        self._tool_result(call, text, status)
        self._save_now()
        self._next_tool()
        self._update_buttons()

    def _payload(self, **more) -> dict:
        return dict(more, session_id=self.session.id)

    def _hook_notes(self, problems):
        if problems:
            self.lbl_stats.setText("; ".join(problems)[:300])

    def _prompt_hooks(self, text, then):
        hooks = ext.active(self.cfg)[1]
        first = sum(m["role"] == "user" for m in self.session.messages) == 1
        events = [e for e in ("SessionStart", "UserPromptSubmit")
                  if ext.has_hooks(hooks, e) and (first or e != "SessionStart")]
        if not events:
            then()
            return
        payload, project = self._payload(prompt=text), self._project_dir()

        def run():
            return [ext.run_hooks(hooks, e, payload, project) for e in events]

        def done(result, error):
            block = next((b for b, _c, _p in result or [] if b), "")
            context = "\n".join(c for _b, c, _p in result or [] if c)
            if block:
                self.session.drop_empty_partial()
                self._add_note(tr("Plugin zatrzymał to polecenie: %s") % block)
                return
            user = next((m for m in reversed(self.session.messages) if m["role"] == "user"), None)
            if context and user is not None:
                user.setdefault("display", user["content"])
                user.setdefault("files", [])
                user["files"] = user["files"] + [tr("hooki pluginów")]
                user["content"] += "\n\n[Added by a plugin hook]\n" + context[:6000]
            then()
            self._hook_notes([x for _b, _c, p in result or [] for x in p] + ([error] if error else []))
        self._ext_run(tr("Hooki pluginów…"), run, done)

    def _pre_hooks(self, call, name, args) -> bool:
        hooks = ext.active(self.cfg)[1]
        shown, data = ext.hook_input(name, args, self._project_dir())
        if not ext.has_hooks(hooks, "PreToolUse", shown):
            return False
        payload, project = self._payload(tool_name=shown, tool_input=data), self._project_dir()

        def done(result, error):
            block, context, problems = result or ("", "", [error])
            if block:
                self._tool_result(call, "Error: blocked by a plugin hook: %s" % block, tr("zablokował plugin"))
            else:
                self.pre_passed.add(call["id"])
                self.tool_queue.insert(0, call)
                self.recent_calls = self.recent_calls[:-1]      # it is counted again
            self._hook_notes([p for p in problems if p])
            self._next_tool()
        self._ext_run(tr("Hooki pluginów…"), lambda: ext.run_hooks(hooks, "PreToolUse", payload, project), done)
        return True

    def _post_hooks(self) -> bool:
        hooks = ext.active(self.cfg)[1]
        root, todo = self._project_dir(), []
        for call, text in self.post_hooks:
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
                shown, data = ext.hook_input(call["function"]["name"], args, root)
            except (ValueError, TypeError, AttributeError):
                continue
            if ext.has_hooks(hooks, "PostToolUse", shown):
                todo.append((call["id"], self._payload(tool_name=shown, tool_input=data,
                                                       tool_response=text[:4000])))
        self.post_hooks = []
        if not todo:
            return False

        def run():
            return [(cid, ext.run_hooks(hooks, "PostToolUse", payload, root)) for cid, payload in todo]

        def done(result, error):
            problems = [error] if error else []
            for cid, (block, context, trouble) in result or []:
                message = self.session.tool_result_for(cid)
                extra = "\n".join(x for x in (block, context) if x)
                if message and extra:
                    message["content"] += "\n\n[Plugin hook]\n" + extra[:4000]
                    message["ui"] += " · hook"
                problems += trouble
            self._finish_tools()
            self._hook_notes(problems)
        self._ext_run(tr("Hooki pluginów…"), run, done)
        return True

    def _stop_hooks(self) -> bool:
        """True when Stop hooks run first; what the answer offers next then follows them."""
        hooks = ext.active(self.cfg)[1]
        if self.stop_hooked or not ext.has_hooks(hooks, "Stop"):
            return False
        self.stop_hooked = True                       # once per request: a hook cannot loop the model
        payload, project = self._payload(stop_hook_active=False), self._project_dir()

        def done(result, error):
            block, _context, problems = result or ("", "", [error])
            self._hook_notes([p for p in problems if p])
            if block:
                self.session.add_user("A plugin hook asks you to continue: %s" % block[:4000])
                self.session.messages[-1]["auto"] = tr("hook pluginu prosi o dokończenie")
                self.session.start_assistant()
                self.steps, self.recent_calls, self.cancel_run = 0, [], False
                self._save_now()
                self._begin("chat")
            elif self.design:
                self._offer_design()
            elif self.prop_script:
                self._offer_prop()
            else:
                self._offer_check()
        self._ext_run(tr("Hooki pluginów…"), lambda: ext.run_hooks(hooks, "Stop", payload, project), done)
        return True

    # ---------- plugin agents: a read-only helper with its own context
    def _agent_start(self, call, args) -> bool:
        found = agents.agents(self._proj_key() or None).get(str(args.get("name", "")))
        task = str(args.get("task", "")).strip()
        if not found or not task or not self.toolbox:
            self._tool_result(call, "Error: no such helper, or the task is empty.", tr("błąd"))
            return False
        profile = copy.deepcopy(self.profile())
        far = None
        if self.use_remote:
            try:
                far = remote.endpoint(self.cfg.data["remote"])
            except ValueError as e:
                self._tool_result(call, "Error: %s" % e, tr("błąd"))
                return False
        w = agents.AgentWorker(profile["host"], profile["port"], far, profile, found["body"], task, self.toolbox,
                               ext.active(self.cfg)[1], self)
        name = str(args.get("name", ""))
        w.step.connect(lambda what: self.lbl_stats.setText(tr("Pomocnik %s: %s") % (name, what)))

        def done(report, error):
            if sip.isdeleted(self) or self.agent is None or self.agent[1] is not w:
                return
            self.agent = None
            w.wait(3000)
            w.deleteLater()
            self._tool_result(call, "Error: %s" % error if error else report,
                              tr("błąd: %s") % error[:60] if error else tr("pomocnik %s, użył narzędzi: %d") % (name, w.used))
            self._save_now()
            self._next_tool()
            self._update_buttons()
        w.done.connect(done)
        self.agent = (call, w)
        w.start()
        self.lbl_stats.setText(tr("Pomocnik %s pracuje…") % name)
        self.render()
        self._update_buttons()
        return True

    def _stop_agent(self):
        call, w = self.agent
        self.agent = None
        w.stop()
        w.wait(3000)
        self._tool_result(call, "Cancelled by the user.", tr("anulowano"))

    # ---------- KiCad ERC / DRC (only reads the project, so it runs without asking)
    def _kicad_tool(self, call):
        root = self.project.root

        def done(result, error):
            self._tool_result(call, "Error: %s" % error if error else result["text"],
                              tr("błąd: %s") % error[:60] if error else
                              tr("błędy: %d, ostrzeżenia: %d") % (result["errors"], result["warnings"]))
            self._save_now()
            self._next_tool()
        self.kicad_call = call
        self._ext_run(tr("KiCad sprawdza projekt…"), lambda: kicad.check(root), done)

    def check_kicad(self):
        """The button: run the checks and offer to hand the errors to the model."""
        if self.busy or not self.project:
            return
        if self.session is None:
            self.session = Session.new(self._proj_key())
            self._bind_session()
        root, self.cancel_run = self.project.root, False

        def done(result, error):
            if error:
                self.lbl_stats.setText("KiCad: %s" % error)
                return
            summary = tr("błędy: %d, ostrzeżenia: %d") % (result["errors"], result["warnings"])
            self.lbl_stats.setText("%s KiCad: %s" % ("✗" if result["errors"] else "✓", summary))
            self._add_note("**KiCad (%s):** %s\n```\n%s\n```" % (", ".join(result["files"]), summary,
                                                                 result["text"]))
            if result["errors"] or result["warnings"]:
                def fix(_):
                    self.input.setPlainText(tr("Popraw problemy z KiCada:\n") + result["text"][:6000])
                    self.send()
                self.ask.ask(tr("KiCad znalazł problemy (%s). Przekazać je modelowi?") % summary,
                             [(tr("Popraw"), fix), (tr("Zostaw"), lambda _: None)])
        self._ext_run(tr("KiCad sprawdza projekt…"), lambda: kicad.check(root), done)

    # ---------- internet (permission first)
    def _web_start(self, call, name, args) -> bool:
        """True if the loop has to wait; False if the call was already answered."""
        cfg = self.cfg.data["web"]
        mode = cfg.get("mode", "off")
        try:
            if mode == "off":
                raise ToolError("Internet access is turned off by the user.")
            self.web_count += 1
            if self.web_count > web.MAX_PER_REQUEST:
                raise ToolError("Too many web requests for one task; answer with what you have.")
            url, host = web.target(name, args, cfg.get("searx", ""))
            if name == "web_search" and not cfg.get("searx") and web.search_paused():
                self._tool_result(call, web.NO_SEARCH, tr("wyszukiwarka odmawia: za dużo pytań"))
                return False                        # no point in asking you to allow it
        except ToolError as e:
            self._tool_result(call, "Error: %s" % e, tr("odmowa"))
            return False
        self.web_call = (call, args)
        listed = web.host_allowed(host, cfg.get("allowed", []))
        if mode == "allowed":
            if listed or name == "web_search":
                self._web_run()
                return True
            self.web_call = None
            self._tool_result(call, "Error: %s is not on the user's list of allowed domains." % host, tr("domena zabroniona"))
            return False
        if listed:
            self._web_run()
            return True

        def always(_):
            if host not in cfg.setdefault("allowed", []):
                cfg["allowed"].append(host)
                self.cfg.save()
            self._web_run()
        what = tr("Wyszukać: „%s”") % args.get("query") if name == "web_search" else tr("Otworzyć stronę:\n%s") % url
        self.ask.ask(tr("Model prosi o dostęp do internetu (%s).\n%s") % (host, what),
                     [(tr("Zezwól raz"), lambda _: self._web_run()), (tr("Zawsze dla tej domeny"), always),
                      (tr("Odmów"), lambda _: self._web_finish("Error: the user refused this request.", tr("odmówiono")))])
        self._notify(tr("Model czeka na zgodę na dostęp do internetu."))
        self.render()
        self._update_buttons()
        return True

    def _web_run(self):
        if not self.web_call:
            return
        call, args = self.web_call
        w = web.WebWorker(call["function"]["name"], args, self.cfg.data["web"].get("searx", ""), self)
        w.done.connect(self._web_done)
        self.web_worker = w
        w.start()
        self.lbl_stats.setText(tr("Internet: pobieram…"))
        self._update_buttons()

    def _web_done(self, text, status, ok):
        w, self.web_worker = self.web_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        if ok and self.web_call:
            self.session.data["web"] = True
        self._web_finish(text, status)

    def _web_finish(self, text, status):
        if not self.web_call:
            return
        call, _ = self.web_call
        self.web_call = None
        self._tool_result(call, text, status)
        self._save_now()
        self._next_tool()
        self._update_buttons()

    def _finish_tools(self):
        if self.post_hooks and not self.cancel_run and self._post_hooks():
            return
        self.post_hooks = []
        self.render()
        if self.cancel_run:
            self._save_now()
            self._update_buttons()
            return
        if self.steps >= MAX_STEPS:
            self.lbl_stats.setText(tr("Limit %d kroków agenta. Napisz „kontynuuj”, żeby pracować dalej.") % MAX_STEPS)
            self._save_now()
            self._update_buttons()
            return
        self.session.start_assistant()
        self._save_now()
        self._begin("chat")
