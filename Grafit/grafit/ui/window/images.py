"""Pictures made with ComfyUI."""
import time

from ...modes import comfy
from ...llm import server as srv
from ..pages.images_page import ImagesPage
from ...workspace.project import ToolError
from ...core.i18n import tr
from PyQt6.QtCore import QTimer
from .component import Component


class Imaging(Component):
    def __init__(self, app):
        super().__init__(app)
        self.comfy_url = comfy.URL
        self.comfy = comfy.ComfyServer(self.app)
        self.image_job = None        # parameters of the picture being made
        self.image_worker = None
        self.image_status = ""
        self.last_image = ""
        self.image_waited = 0.0
        self.wake_after_image = False
        self.image_timer = QTimer(self.app, interval=1000)
        self.image_timer.timeout.connect(self._image_wait_comfy)

    # ---------- images (ComfyUI); the language model sleeps meanwhile to free VRAM
    def open_images(self):
        self.app.pages.show_page(tr("Obrazy"), ImagesPage(self.app))
    def _image_note(self, text):
        self.image_status = text
        self.ui.lbl_stats.setText(text)
        if isinstance(self.app.pages.page_widget, ImagesPage):
            self.app.pages.page_widget.sync()
    def generate_image(self, params: dict):
        if self.app.switches.busy or self.app.server.state in (srv.LOADING, srv.STOPPING):
            self._image_note(tr("Poczekaj, aż model skończy pracę."))
            return
        if params["seed"] < 0:
            params["seed"] = comfy.random_seed()
        self.image_job = params
        self.wake_after_image = False
        if self.app.server.state == srv.READY:
            self.image_job = None            # hibernate() refuses while something is running
            self.app.serving.hibernate()
            self.image_job = params
            if self.app.serving.hibernated is None:
                self.image_job = None
                self._image_note(tr("Nie udało się uśpić modelu, przerwano."))
                return
            self.wake_after_image = True
            self._image_note(tr("Usypiam model, żeby zwolnić VRAM…"))
        else:
            self._image_start_comfy()
        self.app.view._update_buttons()
    def _image_start_comfy(self):
        if self.image_job is None:
            return
        if comfy.alive(self.comfy_url):
            self._image_run()
            return
        folder = comfy.find_comfy(self.app.cfg.data.get("comfy_dir", ""))
        if not folder:
            self._image_finish([], tr("nie znaleziono ComfyUI (Ustawienia → Narzędzia)"))
            return
        self.comfy.start(folder)
        self.image_waited = time.monotonic()
        self.image_timer.start()
        self._image_note(tr("Uruchamiam ComfyUI…"))
    def _image_wait_comfy(self):
        if comfy.alive(self.comfy_url):
            self.image_timer.stop()
            self._image_run()
        elif self.comfy.proc is None or time.monotonic() - self.image_waited > 240:
            self.image_timer.stop()
            self._image_finish([], tr("ComfyUI się nie uruchomiło: ") + " | ".join(self.comfy.lines[-4:]))
    def _image_run(self):
        p = self.image_job
        try:
            if p["workflow"]:
                flow = comfy.custom_workflow(p["workflow"], p)
            else:
                if not p["checkpoint"]:
                    names = comfy.checkpoints(self.comfy_url)
                    if isinstance(self.app.pages.page_widget, ImagesPage):
                        self.app.pages.page_widget.load_checkpoints()
                    if not names:
                        raise ValueError(tr("brak modelu obrazów. Pobierz SD 1.5:\n") + comfy.CHECKPOINT_COMMAND)
                    p["checkpoint"] = comfy.pick(names)
                flow = comfy.build_workflow(p)
            target = comfy.output_dir(self.app.projects.project.root if self.app.projects.project else None)
            if self.app.projects.project:
                self.app.projects.project.resolve(str(target))       # no link leading out of the project
        except (OSError, ValueError, KeyError, ToolError) as e:
            self._image_finish([], str(e))
            return
        w = comfy.GenerateWorker(flow, target, self.comfy_url, self.app)
        w.done.connect(self._image_finish)
        self.image_worker = w
        w.start()
        self._image_note(tr("Generuję obraz (ziarno %d)…") % p["seed"])
    def _image_finish(self, paths, error):
        w, self.image_worker = self.image_worker, None
        if w:
            w.wait(5000)
            w.deleteLater()
        self.image_timer.stop()
        self.image_job = None
        if paths:
            self.last_image = paths[0]
            self._image_note(tr("Zapisano: %s") % paths[0])
            self.app.offers._notify(tr("Obraz gotowy."))
        else:
            self._image_note(tr("Nie wygenerowano: %s") % error)
        if self.wake_after_image and self.app.serving.hibernated is not None and self.app.server.state in (srv.STOPPED, srv.ERROR):
            self.wake_after_image = False
            self.app.serving._start_server()
        self.app.view._update_buttons()
    def stop_image(self):
        if self.image_worker:
            self.image_worker.cancel()
        elif self.image_job:
            self._image_finish([], tr("przerwano"))
