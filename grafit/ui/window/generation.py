"""One answer of the model: the request, the stream, its end."""
import copy
import time

from ...workspace import attach
from ...llm import engine, loopguard, remote
from ...llm import server as srv
from ...llm.client import StreamWorker
from ..chatview import thousands
from ...core.i18n import tr
from ...workspace import docs
from ...agent import request
from ...agent.prompts import THINK_LIMIT
from collections import deque
from .component import Component


class Answers(Component):
    def __init__(self, app):
        super().__init__(app)
        self.ready_due, self.calm = False, 0    # the "answer is ready" notification, held back
        self.worker = None
        self.loop_guard, self.looped, self.loop_retried = loopguard.LoopGuard(), False, False
        self.summary_worker = None
        self.after_summary = None    # generation to start once the history is summarized
        self.chunks = 0
        self.requests = deque(maxlen=200)     # finished model calls, for the monitor page
        self.ctx_used = 0
        self.t_start = 0.0
        self.dirty = False
        self.think_note = ''
        self.thinking_off = False
        self.overthought = False
        self.think_tokens = 0
        self.prompt_progress = {}
        self.t_first = 0.0
        self.request_ctx = 0

    def forget_context(self):
        """Another chat is on screen: its context size is not known until the next answer."""
        self.ctx_used = 0

    # ---------- compaction
    def _ctx_size(self) -> int:
        return self.app.server.n_ctx or self.app.switches.profile().get("ctx", 0)
    def _needs_compaction(self) -> bool:
        n = self._ctx_size()
        return bool(not self.app.switches.use_remote and self.app.cfg.data["compact_mode"] == "auto" and self.app.server.state == srv.READY and n
                    and self.ctx_used * 100 >= n * self.app.cfg.data["compact_at"] and self.app.chats.session.compact_point())
    def compact(self, then=None):
        if self.worker or self.summary_worker or not self.app.chats.session:
            return
        upto = self.app.chats.session.compact_point()
        if upto is None or self.app.server.state != srv.READY or not self.app.serving.launched and then is None:
            if then:
                self._begin(then)
            else:
                self.ui.lbl_stats.setText(tr("Nie ma jeszcze czego streszczać albo model nie jest uruchomiony."))
            return
        p = self.app.switches.profile()
        chars = int((self._ctx_size() or 8192) * 0.5 * 3)
        w = engine.SummaryWorker(p["host"], p["port"], self.app.chats.session.transcript(upto, chars), self.app, self._warm(upto))
        sid = self.app.chats.session.id
        w.done.connect(lambda text, error: self._summarized(text, error, sid, upto))
        self.summary_worker, self.after_summary, self.app.agent.loop.cancelled = w, then, False
        self.ui.lbl_stats.setText(tr("Streszczam starszą część czatu…"))
        w.start()
        self.app.view._update_buttons()
    def _summarized(self, text, error, sid, upto):
        w, self.summary_worker = self.summary_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        then, self.after_summary = self.after_summary, None
        same = self.app.chats.session and self.app.chats.session.id == sid
        if same and text and not self.app.agent.loop.cancelled:
            self.app.chats.session.set_summary(text, upto)
            self.ctx_used = 0
            self.app.models._update_ctx()
            self.app.chats._save_now()
            self.ui.lbl_stats.setText(tr("Starsza część czatu streszczona."))
        elif error:
            self.ui.lbl_stats.setText(tr("Nie udało się streścić: %s") % error[:120])
        if same and then:
            if self.app.agent.loop.cancelled:
                self.app.chats.session.drop_empty_partial()
                self.app.chats._save_now()
            else:
                self._begin(then)
        self.app.view.render()
        self.app.view._update_buttons()
    def continue_generation(self):
        if self.app.switches.busy or not self.app.chats.session or not self.app.chats.session.has_partial:
            return
        self.app.agent.loop.cancelled = False
        self._begin("continue")
    def _begin(self, mode):
        if self.app.plugins._connect_mcp(lambda: self._begin(mode)):
            return
        if self.app.switches.use_remote:
            self._start_worker("chat")
            return
        st = self.app.server.state
        if st == srv.READY:
            self._start_worker(mode)
            return
        self.app.serving.pending = mode
        if st in (srv.STOPPED, srv.ERROR):
            self.app.serving._start_server()
            if self.app.server.state == srv.ERROR:
                self.app.serving.pending = None
                self.app.chats.session.drop_empty_partial()
        self.ui.lbl_stats.setText(tr("Czekam na załadowanie modelu…"))
        self.app.view.render()
        self.app.view._update_buttons()
    def _system_prompt(self) -> str:
        project, chat, notes = self.app.projects.project, self.app.chats.session, None
        if project and chat and self.app.cfg.data.get("keep_prefix", True):
            notes = chat.project_notes(project.root, docs.context(project))
        return request.system_prompt(self.app.switches.profile().get("system_prompt", ""), project,
                                     self.app.cfg.data.get("tools_on", True), self.app.switches.work_kind(),
                                     self.app.switches._proj_key() or None, notes)
    def _prompt(self, n_ctx, far=None, upto=None) -> tuple:
        """(messages, tools, keep thinking) as they are sent; upto stops before a later message."""
        # about 3 characters per token; leave room for the prompt, tool schemas and the answer
        sp = self._system_prompt()
        keep = bool(self.app.cfg.data.get("keep_prefix", True)) and not far
        session = self.app.chats.session
        msgs = session.api_messages(max(2000, int(n_ctx * 0.7 * 3) - len(sp)) if n_ctx else 0, keep, upto)
        if self.app.serving.launched_vision and not far and self.app.projects.project:
            msgs = attach.with_images(msgs, session.messages[:upto], self.app.projects.project)
        if sp:
            msgs = [{"role": "system", "content": sp}] + msgs
        tools, self.app.plugins.mcp_table = request.tool_list(self.app.cfg.data, self.app.projects.toolbox, list(self.app.plugins.mcp_servers.values()),
                                                  self.app.switches.work_kind(), self.app.switches._proj_key() or None, self.app.chats.planning)
        if self.app.chats.planning:
            msgs = request.with_plan_prompt(msgs)
        return msgs, tools or None, keep
    def _warm(self, upto) -> dict | None:
        """The chat up to `upto` while the server still has it: it was answered here and there is room."""
        n = self._ctx_size()
        if self.app.switches.use_remote or not self.ctx_used or not n or self.ctx_used + 1500 > n:
            return None
        return dict(zip(("messages", "tools", "keep"), self._prompt(n, None, upto)))
    def _start_worker(self, mode):
        p = self.app.switches.profile()
        far = None
        if self.app.switches.use_remote:
            try:
                far = remote.endpoint(self.app.cfg.data["remote"])
            except ValueError as e:
                self.app.chats.session.drop_empty_partial()
                self.app.chats._save_now()
                self.ui.lbl_stats.setText(str(e))
                self.app.view._update_buttons()
                return
        n_ctx = int(self.app.cfg.data["remote"].get("context", 32768)) if far else (self.app.server.n_ctx or p.get("ctx", 0))
        msgs, tools, keep = self._prompt(n_ctx, far)
        partial = self.app.chats.session.partial_answer() if mode == "continue" else None
        self.chunks, self.t_start = 0, time.monotonic()
        self.loop_guard, self.looped = loopguard.LoopGuard(), False
        sampling = copy.deepcopy(p)
        sampling["keep_thinking"] = keep
        if self.loop_retried:
            sampling.update(loopguard.penalties(sampling))
        note, self.think_note = self.think_note, ""
        self.thinking_off, self.overthought, self.think_tokens = bool(note), False, 0
        self.prompt_progress, self.t_first = {}, 0.0
        if note and msgs:                               # the retry after too much thinking
            sampling["no_think"] = True
            msgs[-1] = dict(msgs[-1], content="%s\n\n%s" % (msgs[-1].get("content") or "", note))
        w = StreamWorker(p["host"], p["port"], mode, msgs, partial, sampling, self.app, tools, far)
        w.chunk.connect(self.on_chunk)
        w.progress.connect(self.on_progress)
        w.done.connect(self.on_done)
        self.request_ctx = n_ctx
        w.failed.connect(self.on_failed)
        self.worker = w
        w.start()
        self.app.view.render()
        self.app.view._update_buttons()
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
                    or self.looped or self.app.chats.session.messages[-1].get("content"))):
                self.overthought = True
                self.worker.stop()
        if kind != "tool":
            self.app.chats.session.append_assistant(kind, text)
        self.chunks += 1
        self.dirty = True
    def on_progress(self, data: dict):
        self.prompt_progress = data
        if data.get("total"):               # the size of this request is known before it is answered
            self.ctx_used = int(data["total"])
            self.app.models._update_ctx()
    def tell_when_ready(self):
        """Say "ready" once the board, the checks and whatever they start have all finished."""
        if not self.ready_due:
            return
        self.calm = self.calm + 1 if self.app.driver.quiet() else 0
        if self.calm >= 8:                                  # a moment of nothing at all
            self.ready_due = False
            self.app.offers._notify(tr("Odpowiedź gotowa."))

    @property
    def think_limit(self) -> int:
        """Tokens of thinking allowed for one step; 0 = no limit."""
        return int(self.app.switches.profile().get("think_limit", THINK_LIMIT))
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
        tail = (self.app.chats.session.messages[-1].get("reasoning") or "")[-1500:]
        self.think_note = ("[Grafit: you have thought about this step for too long. The end of your notes:\n%s\n"
                           "Do not deliberate any further. Act now with your best choice and say what is "
                           "unverified.]" % tail)
        self.ui.lbl_stats.setText(tr("Myślenie przekroczyło limit. Pytam jeszcze raz bez myślenia."))
        self.app.chats._save_now()
        self._begin("chat")
    def _keep_run(self, info: dict):
        """Numbers of one request, kept with the answer and shown under it."""
        msg = self.app.chats.session.messages[-1] if self.app.chats.session.messages else None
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
        first = next((m.get("content", "") for m in self.app.chats.session.messages if m["role"] == "user"), "")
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
        if self.app.chats.session.has_partial:
            self.app.chats.session.messages.pop()                 # the endless text is of no use
        self.app.chats.session.start_assistant()
        if not self.loop_retried and not self.app.agent.loop.cancelled:
            self.loop_retried = True
            self.ui.lbl_stats.setText(tr("Model się zapętlił. Przerwałem i pytam jeszcze raz, z karą za powtórzenia."))
            self.app.chats._save_now()
            self.app.view.render()
            self._begin("chat")
            return
        self.app.chats.session.drop_empty_partial()
        self.app.chats._save_now()
        self.app.offers._add_note(tr("**Model znów się zapętlił.** Napisz polecenie prościej, podziel je na części "
                          "albo wybierz inny model."))
        self.ui.lbl_stats.setText(tr("Przerwano: model się zapętlił."))
        self.app.view._update_buttons()
    def on_done(self, info):
        self._end_worker()
        self._log_request(info)
        self._keep_run(info)
        if self.looped and not self.app.agent.loop.cancelled:
            self._break_loop()
            return
        if self.overthought and not self.app.agent.loop.cancelled:
            self._cut_thinking()
            return
        calls = [] if self.app.agent.loop.wrapped else info.get("tool_calls") or []
        if info.get("tokens"):
            self.app.stats.add(answers=0 if calls else 1, tokens=info["tokens"],
                           seconds=max(0.0, time.monotonic() - self.t_start))
        self.ctx_used = info.get("ctx_used") or self.ctx_used
        if info.get("tps") and not info["stopped"] and self.app.serving.launched and not self.app.switches.use_remote:
            self.app.cfg.remember_model(self.app.serving.launched, info["tps"], time.strftime("%Y-%m-%d"))
            self.app.cfg.save()
        self.app.models._update_ctx()
        if calls and not info["stopped"]:
            self.app.chats.session.set_tool_calls(calls)
            calls = self.app.chats.session.messages[-1]["tool_calls"]
            self.app.chats._save_now()
            self.ui.lbl_stats.setText("")
            self.app.view.render()
            self.app.agent.loop.start(calls)
            self.app.view._update_buttons()
            return
        silent = self.app.agent.loop.steps and not self.app.chats.session.messages[-1].get("content")
        if not info["stopped"] and info["finish"] != "length":
            self.app.chats.session.finish()
        self.app.chats.session.drop_empty_partial()
        if silent and not info["stopped"] and self.app.agent.wrap_up(tr("Prośba o podsumowanie")):
            return
        if not info["stopped"] and info["finish"] != "length" and self.app.agent.update_notes():
            return
        self.app.chats._save_now()
        self.app.chats._refresh_sessions(self.app.chats.session.id)
        if info["stopped"]:
            msg = tr("Przerwano. Możesz kliknąć „Kontynuuj”.")
        elif info["finish"] == "length":
            msg = tr("Odpowiedź ucięta limitem. Możesz kliknąć „Kontynuuj”.")
        else:
            msg = ""
        tps = "  ·  %.1f tok/s" % info["tps"] if info["tps"] else ""
        self.ui.lbl_stats.setText(tr("%s%d tokenów%s") % (msg + "  ·  " if msg else "", info["tokens"], tps))
        self.app.view.render()
        self.app.view._update_buttons()
        self.app.changes._refresh_tasks()
        if info["stopped"]:
            self.ready_due = False
        elif time.monotonic() - self.t_start > 20:
            self.ready_due, self.calm = True, 0             # said later: a check may still send the model back
        if not info["stopped"]:
            self.app.projects._unity_wait()
        if not info["stopped"] and info["finish"] != "length" and not self.app.plugins._stop_hooks():
            if self.app.chats.planning:
                self.app.chats._offer_plan()
            elif self.app.offers.design:
                self.app.offers._offer_design()
            elif self.app.offers.prop_script:
                self.app.offers._offer_prop()
            else:
                self.app.offers._offer_check()
    def on_failed(self, err):
        self._end_worker()
        self.app.agent.loop.queue.clear()
        self.app.chats.session.drop_empty_partial()
        self.app.chats._save_now()
        if "context" in err.lower() and ("exceed" in err.lower() or "larger" in err.lower()):
            err = tr("Kontekst jest pełny. Zacznij nową sesję albo zwiększ kontekst w Ustawieniach. (%s)") % err[:120]
        self.ui.lbl_stats.setText(tr("Błąd: ") + err)
        self.app.view.render()
        self.app.view._update_buttons()
    def stop_generation(self):
        self.app.serving.pending = None
        self.app.agent.loop.cancelled, self.app.agent.loop.halted = True, ""
        if self.app.plugins.ext_job or self.app.plugins.mcp_call:
            self.app.plugins._stop_ext()
        if self.app.plugins.subagent:
            self.app.plugins._stop_agent()
        if self.app.imaging.image_job:
            self.app.imaging.stop_image()
        self.ui.ask.close_bar()
        if self.app.offers.runner.running:
            self.app.offers.runner.kill()
        for call in self.app.agent.loop.queue:
            self._tool_result(call, "Cancelled by the user.", tr("anulowano"))
        self.app.agent.loop.queue.clear()
        if self.app.agent.awaiting:
            self.app.changes._decide(False, "Interrupted by the user.", tr("przerwano"))
        if self.app.agent.question:
            self.app.agent.reply("Cancelled by the user.", tr("anulowano"), go_on=False)
        if self.app.outside.web_call:
            self.app.outside._web_finish("Error: cancelled by the user.", tr("anulowano"))
        if self.worker:
            self.worker.stop()
        elif self.app.chats.session:
            self.app.chats.session.drop_empty_partial()
            self.app.chats._save_now()
        self.app.view._update_buttons()
        self.app.view.render()

    # ---------- tool loop
    def _tool_result(self, call, text, ui):
        self.app.chats.session.add_tool_result(call["id"], call["function"]["name"], text, ui)
        if not text.startswith("Error:") and not text.startswith("The user rejected") and not self.app.agent.loop.cancelled:
            self.app.agent.loop.followups.append((call, text))
        self.dirty = True
