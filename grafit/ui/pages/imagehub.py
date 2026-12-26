"""The model centre for pictures: the same two tabs as for chat models ("Odkrywaj", "Na tym komputerze"),
but with checkpoints for ComfyUI."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from ...modes import comfy
from ...extensions import model_search
from ...system import sysinfo
from ..hubparts import Avatar, Grid, background, button, hub_card, label, scroller, strip
from ...core.i18n import tr
from ..icons import icon
from ..modelcards import ConfirmBar, NameLabel, Segmented
from ...extensions.downloads import GIB
from .model_list import SORTS, DownloadPanel
from .model_text import best_choice, fit_note


class ImagePanel(DownloadPanel):
    """"Odkrywaj": recommended image models, search on Hugging Face and a page for one model."""

    def __init__(self, win, hub):
        super().__init__(win)
        self.hub = hub
        self.list_files = model_search.checkpoint_files
        self.author.hide()
        self.sort.setCurrentIndex(max(0, self.sort.findData("downloads")))

    def comfy_folder(self) -> str:
        return comfy.find_comfy(self.win.cfg.data.get("comfy_dir", ""))

    # ---------- the list
    def run_search(self, keep_page: bool = False):
        self.searched = True
        if not keep_page:
            self.back()
        query, sort = self.search.text().strip(), self.sort.currentData()
        asked = self.asked = (query, sort, "")
        self.status.setText("" if keep_page and self.row else tr("Czytam listę z Hugging Face…"))
        self.render()                                    # the recommended ones need no internet
        background(self, lambda rows, error: self._found(rows, error, asked), model_search.search_images, query, sort)

    def render(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 8, 0)
        v.setSpacing(8)
        query = self.asked[0] if self.asked else ""
        if not query:
            v.addWidget(label(tr("Polecane na ten komputer"), "section"))
            v.addWidget(strip([self._pick(*item) for item in comfy.image_models()], 138))
        title = tr("Wyniki") if query else "%s" % dict((b, a) for a, b in SORTS)[
            self.asked[1] if self.asked else "downloads"]
        v.addWidget(label(title, "section"))
        self.cards = {row["repo"]: self._wide(row) for row in self.rows}
        v.addWidget(Grid(list(self.cards.values())))
        v.addStretch(1)
        self.area.setWidget(page)

    def _pick(self, title: str, note: str, repo: str, name: str):
        card, v = hub_card(lambda: self.open_model({"repo": repo, "file": name}))
        card.setFixedSize(250, 122)
        head = QHBoxLayout()
        head.addWidget(Avatar(title, repo.partition("/")[0], 30))
        head.addWidget(NameLabel(title), 1)
        v.addLayout(head)
        v.addWidget(label(note, "muted", True), 1)
        return card

    # ---------- one model
    def open_model(self, row: dict):
        super().open_model(row)
        self.gear.hide()

    def local_variants(self, repo: str) -> list:
        return []

    def local_path(self, repo: str, model: dict) -> str:
        name = model["files"][0]["path"] if model.get("files") else model["label"]
        folder = self.comfy_folder()
        return name if folder and (comfy.checkpoint_folder(folder) / name).is_file() else ""

    def _fill_files(self):
        repo = self.row["repo"]
        found = self.files.get(repo)
        models = list((found or {}).get("models", []))
        self.quant.blockSignals(True)
        self.quant.clear()
        for m in models:
            self.quant.addItem("%s     %.1f GB%s" % (m["label"], m["size"] / GIB,
                                                     tr("     ● na dysku") if self.local_path(repo, m) else ""), m)
        if models:
            names = [m["label"] for m in models]
            wanted = self.row.get("file")
            have = [i for i, m in enumerate(models) if self.local_path(repo, m)]
            self.quant.setCurrentIndex(names.index(wanted) if wanted in names else
                                       have[0] if have else best_choice(models, self.win.models.gpu_total, self.ram))
        elif found is None:
            self.quant.addItem(tr("Czytam listę plików…"))
        else:
            self.quant.addItem(found.get("error") or tr("Brak pliku dla ComfyUI (to dodatek albo inny format)"))
        self.quant.blockSignals(False)
        self.vision.hide()
        self.vision_text.hide()
        self._update_pick()

    def _update_pick(self):
        m = self._chosen()
        path = self.local_path(self.row["repo"], m) if m else ""
        state = self.win.downloads.state(self.row["repo"], m["label"]) if m else ""
        self.fit.setText(fit_note(m["size"], self.win.models.gpu_total, self.ram) if m else "")
        self.run.setText(tr("▶  Użyj") if path else tr("Pobieram…") if state == "active" else
                         tr("W kolejce") if state else tr("Do kolejki") if self.win.downloads.running
                         else tr("Pobierz"))
        self.run.setEnabled(bool(m) and (bool(path) or not state))

    def _run_or_get(self):
        m = self._chosen()
        if not m:
            return
        repo, name = self.row["repo"], m["label"]
        if self.local_path(repo, m):
            self.hub.chosen.emit(name)
            return
        folder = self.comfy_folder()
        if not folder:
            self.status.setText(tr("Najpierw zainstaluj ComfyUI albo wskaż jego folder w Ustawienia → Narzędzia."))
            return
        win = self.win
        win.cfg.data.setdefault("image_repos", {})[name] = repo      # so the card can open its description
        win.cfg.save()
        win.downloads.start(repo, m, None, comfy.checkpoint_folder(folder),
                            lambda: setattr(win.downloads, "text", tr("Pobrano %s. Jest na liście w zakładce Obrazy.") % name))


class ImageModels(QWidget):
    """Both tabs of the centre."""
    chosen = pyqtSignal(str)                          # use this checkpoint
    removed = pyqtSignal(str)

    def __init__(self, win):
        super().__init__()
        self.win = win
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label(tr("Modele do obrazów. Rysuje nimi ComfyUI, nie model czatu."), "muted"), 1)
        ram = sysinfo.ram_gb()
        self.count = label("", "tag")
        for tag in (self.count, label("%.0f GB VRAM" % win.models.gpu_total if win.models.gpu_total else "VRAM —", "tag"),
                    label("%.0f GB RAM" % ram[1] if ram else "RAM —", "tag")):
            head.addWidget(tag)
        outer.addLayout(head)
        self.panel = ImagePanel(win, self)
        bar = QHBoxLayout()
        self.seg = Segmented([tr("Odkrywaj"), tr("Na tym komputerze")], self.show_tab)
        self.seg.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        bar.addWidget(self.seg)
        bar.addWidget(self.panel.controls, 1)
        bar.setAlignment(Qt.AlignmentFlag.AlignLeft)
        outer.addLayout(bar)
        self.stack = QStackedWidget()                 # 0 discover, 1 on this computer
        self.stack.addWidget(self.panel)
        on_disk = QWidget()
        lv = QVBoxLayout(on_disk)
        lv.setContentsMargins(0, 0, 0, 0)
        self.confirm = ConfirmBar()
        lv.addWidget(self.confirm)
        self.local = scroller()
        lv.addWidget(self.local, 1)
        self.stack.addWidget(on_disk)
        outer.addWidget(self.stack, 1)
        self.stars, self.cards = {}, {}
        win.downloads.watchers.append(self.sync)
        self.render_local()
        self.show_tab(0 if not self.names else 1)

    def stop(self):
        self.panel.stop()
        if self.sync in self.win.downloads.watchers:
            self.win.downloads.watchers.remove(self.sync)

    def show_tab(self, index: int):
        self.stack.setCurrentIndex(index)
        self.seg.set_current(index)
        self.panel.controls.setVisible(index == 0)

    def sync(self):
        folder = self.panel.comfy_folder()
        if not self.win.downloads.running and comfy.on_disk(folder) != self.names:
            self.render_local()

    def toggle_favorite(self, name: str):
        fav = self.win.cfg.data.setdefault("favorites", [])
        key = "image:" + name
        fav.remove(key) if key in fav else fav.append(key)
        self.win.cfg.save()
        self.render_local()

    def render_local(self):
        folder = self.panel.comfy_folder()
        self.names = comfy.on_disk(folder)
        self.count.setText(tr("%d na dysku") % len(self.names))
        fav = set(self.win.cfg.data.get("favorites", []))
        current = self.win.cfg.data.get("image", {}).get("checkpoint", "")
        repos = dict({name: repo for _t, _n, repo, name in comfy.image_models()},
                     **self.win.cfg.data.get("image_repos", {}))
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 8, 8, 0)
        self.cards, self.stars = {}, {}
        for name in sorted(self.names, key=lambda n: ("image:" + n not in fav, n.lower())):
            card, box = hub_card(lambda name=name: self.chosen.emit(name))
            row = QHBoxLayout()
            row.addWidget(Avatar(name, "", 32))
            text = QVBoxLayout()
            text.setSpacing(0)
            text.addWidget(NameLabel(name))
            text.addWidget(label(tr("Wybrany") if name == current else "ComfyUI", "muted"))
            row.addLayout(text, 1)
            try:
                size = (comfy.checkpoint_folder(folder) / name).stat().st_size
            except OSError:
                size = 0
            row.addWidget(label("%.1f GB" % (size / GIB), "muted"))
            row.addWidget(button("▶", lambda name=name: self.chosen.emit(name), "iconbtn", tr("Użyj tego modelu")))
            if name in repos:
                row.addWidget(button("ⓘ", lambda name=name: self.describe(name, repos[name]), "iconbtn",
                                     tr("Opis modelu")))
            self.stars[name] = button("★" if "image:" + name in fav else "☆",
                                      lambda name=name: self.toggle_favorite(name), "iconbtn", tr("Ulubiony"))
            row.addWidget(self.stars[name])
            trash = button("", lambda name=name: self.ask_delete(name), "iconbtn", tr("Usuń z dysku"))
            trash.setIcon(icon("trash", "#9a9a9a", 14))
            row.addWidget(trash)
            box.addLayout(row)
            self.cards[name] = card
        if self.cards:
            v.addWidget(Grid(list(self.cards.values())))
        else:
            v.addWidget(label(tr("Nie masz jeszcze modeli obrazów. Pobierz któryś w zakładce „Odkrywaj”.")
                              if folder else
                              tr("Nie znaleziono ComfyUI. Wskaż folder w Ustawienia → Narzędzia."), "muted", True))
        v.addStretch(1)
        self.local.setWidget(page)

    def ask_delete(self, name: str):
        path = comfy.checkpoint_folder(self.panel.comfy_folder()) / name
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        self.confirm.ask(tr("Usunąć %s z dysku (%.1f GB)? Tego nie da się cofnąć.") % (name, size / GIB),
                         lambda: self.delete(name))

    def delete(self, name: str):
        try:
            (comfy.checkpoint_folder(self.panel.comfy_folder()) / name).unlink()
        except OSError as e:
            self.confirm.ask(tr("Nie usunąłem: %s") % e, None)
            return
        data = self.win.cfg.data
        data.get("image_repos", {}).pop(name, None)
        if data.get("image", {}).get("checkpoint") == name:
            data["image"]["checkpoint"] = ""
        self.win.cfg.save()
        self.render_local()
        self.removed.emit(name)

    def describe(self, name: str, repo: str):
        self.show_tab(0)
        self.panel.open_model({"repo": repo, "file": name})
