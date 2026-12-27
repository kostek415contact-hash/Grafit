"""Choosing, loading, profiling and deleting models."""
import os

from pathlib import Path

from ...llm import discovery, remote
from ...system import remove
from ...llm import server as srv
from ..pages.settings_fields import model_rows
from ..modelhub import ModelHub
from ..pages.model_list import DownloadPanel
from ...system.sysinfo import ram_gb
from .. import theme
from ...core.i18n import tr
from ...system.sysinfo import GpuPoller
from .component import Component


class Models(Component):
    def __init__(self, app):
        super().__init__(app)
        self.remote_ok = False       # the user confirmed sending data to the network model
        self.gpu_total = 0.0         # GiB of video memory, 0 until it is known
        self.gpu = GpuPoller(self.app)
        self.gpu.updated.connect(self._on_gpu)
        self.gpu.start()
        self._gpu_text = "VRAM: —"

    def _refresh_profiles(self):
        self.ui.profile_box.blockSignals(True)
        self.ui.profile_box.clear()
        for i in self.app.cfg.profiles_of(self.app.switches.profile().get("model_path", "")):
            self.ui.profile_box.addItem(self.app.cfg.profiles[i]["name"], i)
        self.ui.profile_box.setCurrentIndex(self.ui.profile_box.findData(self.app.cfg.active_index))
        self.ui.profile_box.blockSignals(False)
        self._update_model_chip()
        self._update_option_chips()
    def _update_option_chips(self):
        mode = self.app.cfg.data["web"].get("mode", "off")
        self.ui.btn_search.setChecked(mode != "off")
        r = self.app.cfg.data["remote"]
        configured = bool(r.get("url") and r.get("model"))
        self.ui.where_box.setVisible(configured)
        self.ui.profile_box.setVisible(self.ui.profile_box.count() > 1)
        if not configured:
            self.ui.where_box.setCurrentIndex(0)
    def _where_picked(self, index):
        if index != 1:
            self.ui.lbl_stats.setText(tr("Model lokalny."))
            return
        self.ui.where_box.setCurrentIndex(0)

        def yes(_):
            self.remote_ok = True
            self.ui.where_box.setCurrentIndex(1)
            self.ui.lbl_stats.setText(tr("Model sieciowy: czat i czytane pliki idą na zewnętrzny serwer."))
        try:
            e = remote.endpoint(self.app.cfg.data["remote"])
        except ValueError as ex:
            self.ui.lbl_stats.setText(str(ex))
            return
        if self.remote_ok:
            yes(False)
        else:
            self.ui.ask.ask(tr("Wysyłać czat i treść czytanych plików na %s (model %s)?") % (e["host"], e["model"]),
                         [(tr("Tak, użyj sieciowego"), yes), (tr("Zostań przy lokalnym"), lambda _: None)])
    def _update_model_chip(self):
        path = self.app.switches.profile().get("model_path", "")
        path = path if path and Path(path).is_file() else ""      # a deleted model is not offered
        st = self.app.server.state
        asleep = self.app.serving.hibernated is not None and st in (srv.STOPPED, srv.ERROR)
        name = Path(path).stem.split("-00001-of-")[0] if path else ""
        name = name if len(name) <= 34 else name[:33] + "…"
        if st == srv.LOADING:
            text = tr("Ładowanie: ") + name
        elif st == srv.READY:
            text = name
        elif asleep:
            text = tr("Uśpiony: ") + name
        else:
            text = tr("Wybierz model")
        short = text if len(text) <= 22 else text[:21] + "…"
        self.ui.btn_model.setText(short + "  ▾")
        self.ui.btn_model.setToolTip((tr("Ostatnio wybrany: ") if text == tr("Wybierz model") and path else "") + path)
    def model_files(self) -> list:
        """Models on this computer, plus the selected file when it lives somewhere else."""
        rows = discovery.find_models(discovery.default_model_roots(self.app.cfg.data["models_dir"]))
        rows = [m for m in rows if m["kind"] == "model"]
        current = self.app.switches.profile().get("model_path", "")
        if current and all(m["path"] != current for m in rows) and Path(current).is_file():
            rows.append({"path": current, "name": Path(current).stem, "repo": "", "size": 0, "parts": 1,
                         "kind": "model"})
        return rows
    def show_model_menu(self):
        """Picking a model in the panel loads it; there is no separate start button."""
        if self.ui.model_panel.isVisible():
            self.ui.model_panel.close_panel()
        else:
            self.ui.model_panel.open_list(self.model_files(), self.ui.composer)
    def set_vision(self, path: str, on: bool):
        """Turn vision on or off in this model's profile; a running model is loaded again if it changed."""
        self.app.cfg.select_model(path)
        self.app.switches.profile()["vision"] = on
        self.app.cfg.save()
        self._refresh_profiles()
        if self.app.serving.launched and self.app.serving.launched.get("model_path") == path and bool(self.app.serving.launched.get("vision")) != on:
            self.app.serving.launched = None
    def vision_ready(self, path: str):
        """The projector arrived: switch vision on and reload the model when it is the one running."""
        loaded = self.app.serving.launched and self.app.serving.launched.get("model_path") == path \
            and self.app.server.state in (srv.LOADING, srv.READY) and not self.app.switches.busy
        if self.app.switches.profile().get("model_path") == path or loaded:
            self.set_vision(path, True)
            if loaded:
                self.load_model(path, reload=True)
        self.ui.lbl_stats.setText(tr("Wizja pobrana. Możesz wysyłać obrazy."))
    def load_model(self, path: str, reload: bool = False):
        if self.app.switches.busy:
            self.ui.lbl_stats.setText(tr("Poczekaj, aż model skończy pracę, albo kliknij Stop."))
            return
        msg = ""
        if self.app.switches.profile().get("model_path") != path:
            msg = self.app.cfg.select_model(path)
            self.app.cfg.save()
            self._refresh_profiles()
        self.ui.where_box.setCurrentIndex(0)
        st = self.app.server.state
        if st in (srv.LOADING, srv.READY) and not reload and self.app.serving.launched \
                and self.app.serving.launched.get("model_path") == path:
            self._update_model_chip()
            return
        self.ui.lbl_stats.setText(msg)
        if self.app.serving.hibernated is not None and (self.app.serving.hibernated["model"] != path or reload):
            self.app.serving.hibernated = None
        if st in (srv.LOADING, srv.READY, srv.STOPPING):
            self.app.serving.hibernated = None
            self.app.serving.load_after_stop = True
            if st != srv.STOPPING:
                self.app.server.stop()
        else:
            self.app.serving._start_server()
        self._update_model_chip()
    def _profile_changed(self, i):
        if i >= 0:
            self.app.cfg.active_index = self.ui.profile_box.itemData(i)
            self.app.cfg.data["model_profile"][self.app.switches.profile().get("model_path", "")] = self.app.switches.profile()["name"]
            self.app.cfg.save()
            self._update_model_chip()
            if self.app.server.state in (srv.LOADING, srv.READY) and self.app.serving.launched \
                    and self.app.serving.launched.get("model_path") == self.app.switches.profile().get("model_path"):
                self.load_model(self.app.switches.profile()["model_path"], reload=True)
    def _update_ctx(self, written: int = 0):
        n_ctx = self.app.server.n_ctx or self.app.switches.profile().get("ctx", 0)
        used = self.app.answers.ctx_used + written
        if not used or not n_ctx:
            self.ui.lbl_ctx.setText("")
            return
        pct = 100 * used / n_ctx
        self.ui.lbl_ctx.setText(tr("kontekst %.1fk / %.1fk (%d%%)") % (used / 1000, n_ctx / 1000, pct))
        self.ui.lbl_ctx.setStyleSheet("color:" + theme.c("#e3c58a") if pct >= 80 else "")
    def delete_model(self, path: str) -> str:
        """Remove a downloaded model from the disk; returns why not, or ""."""
        if self.app.switches.busy:
            return tr("Poczekaj, aż model skończy pracę, albo kliknij Stop.")
        if self.app.serving.launched and self.app.serving.launched.get("model_path") == path \
                and self.app.server.state in (srv.LOADING, srv.READY):
            self.app.serving.hibernated = None
            self.app.server.stop()
        try:
            remove.delete_gguf(path, discovery.default_model_roots(self.app.cfg.data["models_dir"]))
        except OSError as e:
            return str(e)
        self._update_model_chip()
        return ""
    def open_library(self):
        if self.app.switches.busy:
            return
        cores = os.cpu_count() or 0
        ram = ram_gb()
        dlg = ModelHub(model_rows(self.app.cfg), self.app.cfg, self.app.switches.profile().get("model_path", ""), self.app,
                       download=DownloadPanel(self.app), on_delete=self.delete_model,
                       resources=["%.0f GB VRAM" % self.gpu_total if self.gpu_total else "VRAM —",
                                  "%.0f GB RAM" % ram[1] if ram else "RAM —", tr("%d wątków CPU") % cores])

        dlg.on_settings = self.app.pages.settings_in_hub

        def done(result):
            if not (result and dlg.selected):
                return
            if not dlg.configure:
                self.load_model(dlg.selected)
                return
            self.app.pages.open_model_settings(dlg.selected)
        self.app.pages.show_page(tr("Centrum modeli"), dlg, done)
    def _on_gpu(self, val):
        if val:
            self.gpu_total = val[1]
        self._gpu_text = "VRAM: %.1f / %.1f GB" % val if val else "VRAM: —"
        self._update_mem()
    def _update_mem(self):
        r = ram_gb()
        ram = "RAM: %.1f / %.1f GB" % r if r else "RAM: —"
        self.ui.lbl_mem.setText(self._gpu_text + "   " + ram)
