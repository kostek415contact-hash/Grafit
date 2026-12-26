"""llama-server: start and stop, sleep, saved context, benchmark."""
import copy
import time

from PyQt6.QtCore import QTimer

from ...llm import budget, discovery, engine
from ...system import diagnostics
from ...llm import server as srv
from ..pages.diag_page import DiagnosticsPage
from ...core.paths import data_dir
from ...llm import estimate
from ...core.i18n import tr
from .common import STATE_TEXT
from .component import Component


class Serving(Component):
    def __init__(self, app):
        super().__init__(app)
        self.pending = None          # generation waiting for the model to become ready
        self.measured = None         # (VRAM, RAM) bytes of the last started server
        self.launched_vision = False
        self.load_after_stop = False  # another model was picked while one was loaded
        self.hibernated = None       # {"model": path, "saved": bool, "auto": bool}
        self.slot_worker = None      # saving or restoring the prompt cache
        self.bench_worker = None
        self.watch_seen = set()      # watched programs already running when the model started
        self.launched = None         # profile actually running (for remembering)
        self.watch_timer = QTimer(self.app, interval=8000)
        self.watch_timer.timeout.connect(self._watch)

    # ---------- server
    def toggle_server(self):
        self.load_after_stop = False
        if self.app.server.state in (srv.LOADING, srv.READY):
            self.pending = None
            self.hibernated = None
            self.app.server.stop()
        elif self.app.server.state != srv.STOPPING:
            self._start_server()
    def _start_server(self):
        p = self.app.switches.profile()
        gpu = budget.gpu_memory() if p.get("memory_mode") == "budget" else None
        size = budget.model_size(p["model_path"]) if p.get("model_path") else 0
        eff, notes = budget.effective_profile(p, gpu, size)
        self.launched = copy.deepcopy(p)
        slots = data_dir() / "slots"
        slots.mkdir(parents=True, exist_ok=True)
        eff["slot_dir"] = str(slots)
        if eff.get("vision"):
            eff["mmproj_path"] = eff.get("mmproj") or discovery.find_mmproj(eff.get("model_path") or "")
            if not eff["mmproj_path"]:
                notes.append(tr("Wizja włączona, ale nie ma pliku mmproj obok modelu."))
        if eff.get("chat_template"):
            template = data_dir() / "chat_template.jinja"
            template.write_text(eff["chat_template"], encoding="utf-8")
            eff["chat_template_file"] = str(template)
        self.launched_vision = bool(eff.get("mmproj_path"))
        if notes:
            self.ui.lbl_stats.setText("  ".join(notes))
        self.app.server.start(eff, self.app.cfg.data["server_binary"])
    def on_state(self, state, detail):
        self.ui.pill.setText(STATE_TEXT[state])
        self.ui.pill.setProperty("state", state)
        self.ui.pill.style().unpolish(self.ui.pill)
        self.ui.pill.style().polish(self.ui.pill)
        if state == srv.STOPPED and self.load_after_stop:
            self.load_after_stop = False
            QTimer.singleShot(0, self._start_server)
        QTimer.singleShot(0, self.app.models._update_model_chip)
        self._update_sleep_button()
        if state == srv.STOPPED and self.app.imaging.image_job and not self.app.imaging.image_worker and self.hibernated is not None \
                and not self.app.imaging.image_timer.isActive():
            QTimer.singleShot(0, self.app.imaging._image_start_comfy)
        if state == srv.READY and self.app.server.proc is not None:
            self.measured = estimate.process_memory(int(self.app.server.proc.processId()))
        if state == srv.ERROR:
            self.pending = None
            tail = "\n".join(list(self.app.server.lines)[-60:]).lower()
            if "out of memory" in tail or "failed to allocate" in tail or "fit" in tail and "failed" in tail:
                detail += tr(" Wygląda na brak pamięci: zmniejsz kontekst lub limit VRAM albo zamknij inne programy na GPU.")
            self.ui.lbl_stats.setText(detail)
        if state == srv.STOPPED and self.app.answers.worker:
            self.app.answers.worker.stop()
        if state == srv.READY:
            self.watch_seen = self._watched_now() if self.app.cfg.data.get("auto_hibernate") else set()
            if self._restore_cache():
                self.app.view._update_buttons()
                return
        if state == srv.READY and self.pending and not self.app.answers.worker:
            mode, self.pending = self.pending, None
            self.app.answers._start_worker(mode)
        self._update_sleep_button()
        self.app.view._update_buttons()
    def _update_sleep_button(self):
        st = self.app.server.state
        asleep = self.hibernated is not None and st in (srv.STOPPED, srv.ERROR)
        self.ui.btn_sleep.setText(tr("Wybudź") if asleep else tr("Hibernuj"))
        self.ui.btn_sleep.setVisible(asleep or st == srv.READY)
        self.ui.btn_sleep.setEnabled(not self.app.switches.busy)
        if asleep:
            self.ui.pill.setText(tr("Uśpiony"))
    def toggle_hibernation(self):
        if self.hibernated is not None and self.app.server.state in (srv.STOPPED, srv.ERROR):
            self._start_server()
        elif self.app.server.state == srv.READY:
            self.hibernate()
    def hibernate(self, auto=False):
        if self.app.switches.busy or self.app.server.state != srv.READY or not self.launched:
            return
        p = self.launched
        self.hibernated = {"model": p.get("model_path"), "saved": False, "auto": auto}
        self.ui.lbl_stats.setText(tr("Hibernacja: zapisuję cache…"))
        self._slot(p, "save", self._saved)
    def _slot(self, p, action, done):
        w = engine.SlotWorker(p["host"], p["port"], action, self.app)
        w.done.connect(done)
        self.slot_worker = w
        w.start()
        self._update_sleep_button()
        self.app.view._update_buttons()
    def _end_slot(self):
        w, self.slot_worker = self.slot_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
    def _saved(self, ok, detail):
        self._end_slot()
        if self.hibernated is None:
            return
        self.hibernated["saved"] = ok
        self.app.stats.add(hibernations=1)
        self.ui.lbl_stats.setText(tr("Model uśpiony, pamięć zwolniona. ") +
                               (tr("Cache zapisany (%s).") % detail if ok else
                                tr("Cache się nie zapisał (%s), po wybudzeniu kontekst policzy się od nowa.") % detail[:80]))
        self.app.server.stop()
    def _restore_cache(self) -> bool:
        """After a start: load the saved cache if it belongs to this model. True while restoring."""
        h = self.hibernated
        if h is None:
            return False
        self.hibernated = None
        if not h["saved"] or not self.launched or self.launched.get("model_path") != h["model"]:
            return False
        self.ui.lbl_stats.setText(tr("Wybudzanie: wczytuję cache…"))
        self._slot(self.launched, "restore", self._restored)
        return True
    def _restored(self, ok, detail):
        self._end_slot()
        self.ui.lbl_stats.setText(tr("Wybudzono, cache wczytany (%s).") % detail if ok else
                               tr("Wybudzono bez cache: %s") % detail[:100])
        try:
            (data_dir() / "slots" / engine.SLOT_FILE).unlink()
        except OSError:
            pass
        self._update_sleep_button()
        if self.pending and not self.app.answers.worker and self.app.server.state == srv.READY:
            mode, self.pending = self.pending, None
            self.app.answers._start_worker(mode)
        self.app.view._update_buttons()

    # ---------- watched GPU programs
    def apply_watch_settings(self):
        if self.app.cfg.data.get("auto_hibernate"):
            if not self.watch_timer.isActive():
                self.watch_seen = self._watched_now()
                self.watch_timer.start()
        else:
            self.watch_timer.stop()
    def _watched_now(self) -> set:
        names = self.app.cfg.data.get("watch_programs", "").split(",")
        return diagnostics.watched_running(diagnostics.gpu_processes(), names)
    def _watch(self):
        now = self._watched_now()
        started = now - self.watch_seen
        asleep_auto = bool(self.hibernated and self.hibernated["auto"])
        if started and self.app.server.state == srv.READY and not self.app.switches.busy:
            self.ui.lbl_stats.setText(tr("Uruchomiono %s, usypiam model.") % ", ".join(sorted(started)))
            self.hibernate(auto=True)
        elif started and self.app.server.state == srv.READY:
            return                               # busy: look again on the next tick
        elif not now and asleep_auto and not self.app.imaging.image_job and self.app.cfg.data.get("auto_wake") and self.app.server.state == srv.STOPPED:
            self._start_server()
        self.watch_seen = now

    # ---------- speed test
    def run_benchmark(self):
        page = self.app.pages._tool_page(DiagnosticsPage)
        if self.app.switches.busy or self.app.server.state != srv.READY or not self.launched:
            if page:
                page.bench_status.setText(tr("Najpierw uruchom model i poczekaj, aż skończy pracę."))
            return
        p = self.launched
        w = engine.BenchWorker(p["host"], p["port"], self.app)
        w.done.connect(self._bench_done)
        self.bench_worker = w
        w.start()
        if page:
            page.bench_status.setText(tr("Mierzę…"))
        self.app.view._update_buttons()
    def _bench_done(self, result, error):
        w, self.bench_worker = self.bench_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        if result:
            gpu = diagnostics.gpu_status()
            result.update(profile=self.launched["name"], ctx=self.app.server.n_ctx or self.launched.get("ctx", 0),
                          vram=round(gpu["used"], 1) if gpu else None, date=time.strftime("%Y-%m-%d"))
            self.app.cfg.data["benchmarks"] = (self.app.cfg.data.get("benchmarks", []) + [result])[-12:]
            self.app.cfg.save()
        page = self.app.pages._tool_page(DiagnosticsPage)
        if page:
            page.bench_status.setText(tr("Błąd pomiaru: %s") % error if error else tr("Gotowe."))
            page.show_benchmarks()
        self.app.view._update_buttons()
