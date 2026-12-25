"""One answer of the model: the request, the stream, its end."""
import copy
import time

from .. import (
    agents, attach, docs, engine, ext, kicad, kicad_symbols, loopguard, pcb, plugins, props, remote, uimode,
    web)
from .. import server as srv
from ..client import StreamWorker
from ..project import is_unity
from ..chatview import thousands
from .. import workkind
from ..i18n import tr
from .common import TOOLS_PROMPT, PLAN_TOOLS, THINK_LIMIT, PLAN_PROMPT


class GenerationMixin:
    # ---------- compaction
    def _ctx_size(self) -> int:
        return self.server.n_ctx or self.profile().get("ctx", 0)

    def _needs_compaction(self) -> bool:
        n = self._ctx_size()
        return bool(not self.use_remote and self.cfg.data["compact_mode"] == "auto" and self.server.state == srv.READY and n
                    and self.ctx_used * 100 >= n * self.cfg.data["compact_at"] and self.session.compact_point())

    def compact(self, then=None):
        if self.worker or self.summary_worker or not self.session:
            return
        upto = self.session.compact_point()
        if upto is None or self.server.state != srv.READY or not self.launched and then is None:
            if then:
                self._begin(then)
            else:
                self.lbl_stats.setText(tr("Nie ma jeszcze czego streszczać albo model nie jest uruchomiony."))
            return
        p = self.profile()
        chars = int((self._ctx_size() or 8192) * 0.5 * 3)
        w = engine.SummaryWorker(p["host"], p["port"], self.session.transcript(upto, chars), self)
        sid = self.session.id
        w.done.connect(lambda text, error: self._summarized(text, error, sid, upto))
        self.summary_worker, self.after_summary, self.cancel_run = w, then, False
        self.lbl_stats.setText(tr("Streszczam starszą część czatu…"))
        w.start()
        self._update_buttons()

    def _summarized(self, text, error, sid, upto):
        w, self.summary_worker = self.summary_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        then, self.after_summary = self.after_summary, None
        same = self.session and self.session.id == sid
        if same and text and not self.cancel_run:
            self.session.set_summary(text, upto)
            self.ctx_used = 0
            self._update_ctx()
            self._save_now()
            self.lbl_stats.setText(tr("Starsza część czatu streszczona."))
        elif error:
            self.lbl_stats.setText(tr("Nie udało się streścić: %s") % error[:120])
        if same and then:
            if self.cancel_run:
                self.session.drop_empty_partial()
                self._save_now()
            else:
                self._begin(then)
        self.render()
        self._update_buttons()

    def continue_generation(self):
        if self.busy or not self.session or not self.session.has_partial:
            return
        self.cancel_run = False
        self._begin("continue")

    def _begin(self, mode):
        if self._connect_mcp(lambda: self._begin(mode)):
            return
        if self.use_remote:
            self._start_worker("chat")
            return
        st = self.server.state
        if st == srv.READY:
            self._start_worker(mode)
            return
        self.pending = mode
        if st in (srv.STOPPED, srv.ERROR):
            self._start_server()
            if self.server.state == srv.ERROR:
                self.pending = None
                self.session.drop_empty_partial()
        self.lbl_stats.setText(tr("Czekam na załadowanie modelu…"))
        self.render()
        self._update_buttons()

    def _system_prompt(self) -> str:
        p = self.profile()
        parts = [p.get("system_prompt", "")]
        if self.project:
            if self.cfg.data.get("tools_on", True):
                parts.append(TOOLS_PROMPT)
            if is_unity(self.project.root):
                parts.append("This is a Unity project: scenes, prefabs, .meta and .asset files and "
                             "ProjectSettings are blocked; ask the user to change them in the Unity Editor.")
            parts.append("Project: %s (%s)." % (self.project.name, self.project.kind))
            text = docs.context(self.project)
            if text:
                parts.append(text)
            extra = {1: props.PROP_PROMPT, 2: uimode.UI_PROMPT, 3: pcb.PCB_PROMPT}.get(self.work_kind())
            if extra:
                parts.append(extra)
            if self.project.rules.get("docs"):
                parts.append("After finishing a task, update ROADMAP.md with edit_file. "
                             "API_SUMMARY.md is updated automatically; never edit it.")
        found = plugins.skills(self._proj_key() or None)
        if found:
            parts.append("Skills you can load with use_skill(name):\n" +
                         "\n".join("- %s: %s" % (n, s["description"]) for n, s in sorted(found.items())))
        return "\n\n".join(x for x in parts if x)

    def _start_worker(self, mode):
        p = self.profile()
        far = None
        if self.use_remote:
            try:
                far = remote.endpoint(self.cfg.data["remote"])
            except ValueError as e:
                self.session.drop_empty_partial()
                self._save_now()
                self.lbl_stats.setText(str(e))
                self._update_buttons()
                return
        n_ctx = int(self.cfg.data["remote"].get("context", 32768)) if far else (self.server.n_ctx or p.get("ctx", 0))
        # about 3 characters per token; leave room for the prompt, tool schemas and the answer
        sp = self._system_prompt()
        msgs = self.session.api_messages(max(2000, int(n_ctx * 0.7 * 3) - len(sp)) if n_ctx else 0)
        if self.launched_vision and not far and self.project:
            msgs = attach.with_images(msgs, self.session.messages, self.project)
        if sp:
            msgs = [{"role": "system", "content": sp}] + msgs
        partial = self.session.partial_answer() if mode == "continue" else None
        tools_on = self.cfg.data.get("tools_on", True)
        tools = list(self.toolbox.schemas()) if self.toolbox and tools_on else []
        if self.cfg.data["web"].get("mode", "off") != "off":
            tools += web.SCHEMAS
        if tools_on and plugins.skills(self._proj_key() or None):
            tools.append(plugins.SKILL_SCHEMA)
        self.mcp_table = {}
        if tools_on:
            extra, self.mcp_table = ext.schemas(list(self.mcp_servers.values()), self.cfg.data.get("mcp_off"))
            tools += extra
            found = agents.agents(self._proj_key() or None)
            if found and self.toolbox:
                tools.append(agents.schema(found))
            if self.toolbox and self.work_kind() == workkind.PCB and kicad_symbols.symbol_dirs():
                tools.append(kicad_symbols.SCHEMA)
            if self.toolbox and self.work_kind() == workkind.PCB and kicad.find_cli():
                tools.append(kicad.SCHEMA)
        if self.planning:
            tools = [t for t in tools if t["function"]["name"] in PLAN_TOOLS]
            if msgs and msgs[0]["role"] == "system":
                msgs[0] = dict(msgs[0], content=msgs[0]["content"] + "\n\n" + PLAN_PROMPT)
            else:
                msgs = [{"role": "system", "content": PLAN_PROMPT}] + msgs
        tools = tools or None
        self.chunks, self.t_start = 0, time.monotonic()
        self.loop_guard, self.looped = loopguard.LoopGuard(), False
        sampling = copy.deepcopy(p)
        if self.loop_retried:
            sampling.update(loopguard.penalties(sampling))
        note, self.think_note = self.think_note, ""
        self.thinking_off, self.overthought, self.think_tokens = bool(note), False, 0
        self.prompt_progress, self.t_first = {}, 0.0
        if note and msgs:                               # the retry after too much thinking
            sampling["no_think"] = True
            msgs[-1] = dict(msgs[-1], content="%s\n\n%s" % (msgs[-1].get("content") or "", note))
        w = StreamWorker(p["host"], p["port"], mode, msgs, partial, sampling, self, tools, far)
        w.chunk.connect(self.on_chunk)
        w.progress.connect(self.on_progress)
        w.done.connect(self.on_done)
        self.request_ctx = n_ctx
        w.failed.connect(self.on_failed)
        self.worker = w
        w.start()
        self.render()
        self._update_buttons()

    def on_chunk(self, kind, text):
        if self.loop_guard.add(kind, text) and self.worker and not self.looped:
            self.looped = True
            self.worker.stop()
        if not self.t_first:
            self.t_first = time.monotonic()
        if kind == "reasoning":
            self.think_tokens += 1
            limit = self.think_limit
            if (limit and self.think_tokens > limit and self.worker and not (self.thinking_off or self.overthought
                    or self.looped or self.session.messages[-1].get("content"))):
                self.overthought = True
                self.worker.stop()
        if kind != "tool":
            self.session.append_assistant(kind, text)
        self.chunks += 1
        self.dirty = True

    def on_progress(self, data: dict):
        self.prompt_progress = data

    @property
    def think_limit(self) -> int:
        """Tokens of thinking allowed for one step; 0 = no limit."""
        return int((self.cfg.data.get("chat") or {}).get("think_limit", THINK_LIMIT))

    def _progress_text(self) -> str:
        """How far the model is with reading the prompt ("" when unknown or done)."""
        d = self.prompt_progress
        if not d or self.chunks:
            return ""
        total, done, cached = (int(d.get(k) or 0) for k in ("total", "processed", "cache"))
        if total <= cached:
            return ""
        share = min(100, max(0, 100 * (done - cached) // (total - cached)))
        return tr("Przetwarzam prompt… %d%% (%s tokenów, %s z pamięci)") % (share, thousands(total), thousands(cached))

    def _cut_thinking(self):
        """Thinking went on and on: the same step once more, without it."""
        tail = (self.session.messages[-1].get("reasoning") or "")[-1500:]
        self.think_note = ("[Grafit: you have thought about this step for too long. The end of your notes:\n%s\n"
                           "Do not deliberate any further. Act now with your best choice and say what is "
                           "unverified.]" % tail)
        self.lbl_stats.setText(tr("Myślenie przekroczyło limit. Pytam jeszcze raz bez myślenia."))
        self._save_now()
        self._begin("chat")

    def _keep_run(self, info: dict):
        """Numbers of one request, kept with the answer and shown under it."""
        msg = self.session.messages[-1] if self.session.messages else None
        if not msg or msg["role"] != "assistant":
            return
        tm = info.get("timings") or {}
        run = {"tokens": int(tm.get("predicted_n") or info.get("tokens") or 0),
               "seconds": round(max(0.0, time.monotonic() - self.t_start), 1),
               "tps": round(float(tm.get("predicted_per_second") or info.get("tps") or 0), 1),
               "prompt_n": int(tm.get("prompt_n") or 0), "cache_n": int(tm.get("cache_n") or 0),
               "prompt_s": round(float(tm.get("prompt_ms") or 0) / 1000, 1),
               "ctx": int(info.get("ctx_used") or 0),
               "gen_s": round(float(tm.get("predicted_ms") or 0) / 1000, 2),
               "first_s": round(float(info.get("first_token_s") or 0), 2),
               "chunks": int(info.get("tokens") or 0),
               "draft_n": int(tm.get("draft_n") or 0), "draft_ok": int(tm.get("draft_n_accepted") or 0),
               "finish": "stopped" if info.get("stopped") else str(info.get("finish") or "")}
        if run["tokens"] or run["prompt_n"]:
            msg.setdefault("runs", []).append(run)

    def _end_worker(self):
        w, self.worker = self.worker, None
        if w:
            w.wait(2000)
            w.deleteLater()

    def _log_request(self, info):
        tm = info.get("timings") or {}
        first = next((m.get("content", "") for m in self.session.messages if m["role"] == "user"), "")
        self.requests.append({
            "t": time.time(), "title": " ".join(str(first).split()) or tr("Czat"), "ctx": getattr(self, "request_ctx", 0),
            "prompt_n": int(tm.get("prompt_n") or 0), "cache_n": int(tm.get("cache_n") or 0),
            "predicted_n": int(tm.get("predicted_n") or info.get("tokens") or 0),
            "prompt_tps": float(tm.get("prompt_per_second") or 0),
            "gen_tps": float(tm.get("predicted_per_second") or info.get("tps") or 0),
            "first_s": float(info.get("first_token_s") or 0)})

    def _break_loop(self):
        """The model said the same thing over and over: once more with a penalty, then give up."""
        self.looped = False
        if self.session.has_partial:
            self.session.messages.pop()                 # the endless text is of no use
        self.session.start_assistant()
        if not self.loop_retried and not self.cancel_run:
            self.loop_retried = True
            self.lbl_stats.setText(tr("Model się zapętlił. Przerwałem i pytam jeszcze raz, z karą za powtórzenia."))
            self._save_now()
            self.render()
            self._begin("chat")
            return
        self.session.drop_empty_partial()
        self._save_now()
        self._add_note(tr("**Model znów się zapętlił.** Napisz polecenie prościej, podziel je na części "
                          "albo wybierz inny model."))
        self.lbl_stats.setText(tr("Przerwano: model się zapętlił."))
        self._update_buttons()

    def on_done(self, info):
        self._end_worker()
        self._log_request(info)
        self._keep_run(info)
        if self.looped and not self.cancel_run:
            self._break_loop()
            return
        if self.overthought and not self.cancel_run:
            self._cut_thinking()
            return
        calls = info.get("tool_calls") or []
        if info.get("tokens"):
            self.stats.add(answers=0 if calls else 1, tokens=info["tokens"],
                           seconds=max(0.0, time.monotonic() - self.t_start))
        self.ctx_used = info.get("ctx_used") or self.ctx_used
        if info.get("tps") and not info["stopped"] and self.launched and not self.use_remote:
            self.cfg.remember_model(self.launched, info["tps"], time.strftime("%Y-%m-%d"))
            self.cfg.save()
        self._update_ctx()
        if calls and not info["stopped"]:
            self.session.set_tool_calls(calls)
            calls = self.session.messages[-1]["tool_calls"]
            self._save_now()
            self.lbl_stats.setText("")
            self.render()
            self.tool_queue = list(calls)
            self.steps += 1
            self._next_tool()
            self._update_buttons()
            return
        if not info["stopped"] and info["finish"] != "length":
            self.session.finish()
        self.session.drop_empty_partial()
        self._save_now()
        self._refresh_sessions(self.session.id)
        if info["stopped"]:
            msg = tr("Przerwano. Możesz kliknąć „Kontynuuj”.")
        elif info["finish"] == "length":
            msg = tr("Odpowiedź ucięta limitem. Możesz kliknąć „Kontynuuj”.")
        else:
            msg = ""
        tps = "  ·  %.1f tok/s" % info["tps"] if info["tps"] else ""
        self.lbl_stats.setText(tr("%s%d tokenów%s") % (msg + "  ·  " if msg else "", info["tokens"], tps))
        self.render()
        self._update_buttons()
        self._refresh_tasks()
        if not info["stopped"] and time.monotonic() - self.t_start > 20:
            self._notify(tr("Odpowiedź gotowa."))
        if not info["stopped"]:
            self._unity_wait()
        if not info["stopped"] and info["finish"] != "length" and not self._stop_hooks():
            if self.planning:
                self._offer_plan()
            elif self.design:
                self._offer_design()
            elif self.prop_script:
                self._offer_prop()
            else:
                self._offer_check()

    def on_failed(self, err):
        self._end_worker()
        self.tool_queue.clear()
        self.session.drop_empty_partial()
        self._save_now()
        if "context" in err.lower() and ("exceed" in err.lower() or "larger" in err.lower()):
            err = tr("Kontekst jest pełny. Zacznij nową sesję albo zwiększ kontekst w Ustawieniach. (%s)") % err[:120]
        self.lbl_stats.setText(tr("Błąd: ") + err)
        self.render()
        self._update_buttons()

    def stop_generation(self):
        self.pending = None
        self.cancel_run = True
        if self.ext_job or self.mcp_call:
            self._stop_ext()
        if self.agent:
            self._stop_agent()
        if self.image_job:
            self.stop_image()
        self.ask.close_bar()
        if self.runner.running:
            self.runner.kill()
        for call in self.tool_queue:
            self._tool_result(call, "Cancelled by the user.", tr("anulowano"))
        self.tool_queue.clear()
        if self.awaiting:
            self._decide(False, "Interrupted by the user.", tr("przerwano"))
        if self.web_call:
            self._web_finish("Error: cancelled by the user.", tr("anulowano"))
        if self.worker:
            self.worker.stop()
        elif self.session:
            self.session.drop_empty_partial()
            self._save_now()
        self._update_buttons()
        self.render()

    # ---------- tool loop
    def _tool_result(self, call, text, ui):
        self.session.add_tool_result(call["id"], call["function"]["name"], text, ui)
        if not text.startswith("Error:") and not text.startswith("The user rejected") and not self.cancel_run:
            self.post_hooks.append((call, text))
        self.dirty = True
