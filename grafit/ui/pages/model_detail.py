"""The page of one model in the hub: its files, what fits this computer, its description, and getting it."""
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QVBoxLayout, QWidget

from ...core.i18n import tr
from ...extensions import model_download, model_pages, model_search
from ...extensions.downloads import GIB
from ...llm import discovery
from ..hubparts import Avatar, Readme, background, button, label
from ..modelcards import quant_of
from ..rows import Combo, Switch
from .model_text import TASKS, best_choice, fit_note, short_count, short_name


class ModelDetail:
    """For DownloadPanel: the second view of its stack."""

    # ---------- one model
    def back(self):
        self.row = None
        self.stack.setCurrentIndex(0)
        if self.from_local:
            self.from_local = False
            self.hub.show_tab(0, save=False)

    def open_local(self, group: dict):
        repo = group["variants"][0]["repo"]
        self.from_local = True
        row = next((r for r in self.rows + self.trending if r["repo"] == repo), None)
        self.open_model(row or {"repo": repo})
        if row is None:                      # fill in the numbers and tags when they arrive
            background(self, lambda info, error: self._informed(repo, info), model_search.model_info, repo)

    def _informed(self, repo, info):
        if info and self.row and self.row["repo"] == repo:
            self.open_model(info)

    def open_model(self, row: dict):
        repo = row["repo"]
        self.row = row
        self.status.setText("")
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 8, 0)
        v.setSpacing(10)
        line = QHBoxLayout()
        line.addWidget(button(tr("‹  Wróć do moich modeli") if self.from_local else tr("‹  Wróć do listy"), self.back))
        line.addStretch(1)
        v.addLayout(line)
        head = QHBoxLayout()
        head.setSpacing(14)
        head.addWidget(Avatar(short_name(repo), self._org(row), 60))
        text = QVBoxLayout()
        title = QHBoxLayout()
        title.addWidget(label(repo.partition("/")[2], "bigname"))
        title.addWidget(button("⧉", lambda: QApplication.clipboard().setText(repo), "iconbtn", tr("Kopiuj nazwę")))
        title.addWidget(button("↗", lambda: QDesktopServices.openUrl(QUrl("https://huggingface.co/" + repo)),
                               "iconbtn", tr("Otwórz w przeglądarce")))
        title.addStretch(1)
        text.addLayout(title)
        text.addWidget(label(repo.partition("/")[0], "muted"))
        head.addLayout(text, 1)
        v.addLayout(head)
        self.tags = QHBoxLayout()
        for tag in (TASKS.get(row.get("task"), ""), tr("Wizja") if row.get("task") == "image-text-to-text" else "",
                    tr("Myślenie") if row.get("thinks") else "", tr("Baza ") + row["base"] if row.get("base") else "",
                    "↓ " + short_count(row["downloads"]) if row.get("downloads") else "",
                    "♡ " + short_count(row["likes"]) if row.get("likes") else ""):
            if tag:
                self.tags.addWidget(label(tag, "tag"))
        self.tags.addStretch(1)
        v.addLayout(self.tags)

        picker = QFrame(objectName="picker")
        p = QHBoxLayout(picker)
        p.setContentsMargins(10, 8, 8, 8)
        self.quant = Combo()
        self.quant.setMinimumWidth(360)
        self.quant.currentIndexChanged.connect(lambda _: self._update_pick())
        p.addWidget(self.quant)
        self.fit = label("", "muted")
        p.addWidget(self.fit)
        p.addStretch(1)
        self.vision = Switch()
        self.vision.toggled.connect(lambda _: self.row and self._update_pick())
        self.vision_text = label("", "muted")
        p.addWidget(self.vision_text)
        p.addWidget(self.vision)
        self.gear = button("⚙", self._configure, "iconbtn", tr("Ustawienia i profile tego modelu"))
        p.addWidget(self.gear)
        self.run = button(tr("Pobierz"), self._run_or_get, "primary")
        self.run.setMinimumWidth(120)
        p.addWidget(self.run)
        v.addWidget(picker)

        self.about = Readme()
        self.about.setMinimumHeight(340)
        v.addWidget(self.about, 1)
        self.detail.setWidget(page)
        self.stack.setCurrentIndex(1)
        self._fill_files()
        if repo not in self.files:
            background(self, lambda found, error: self._listed(repo, found, error), self.list_files, repo)
        if repo in self.readmes:
            self._about(repo, self.readmes[repo], "")
        else:
            self.about.setPlainText(tr("Czytam opis modelu…"))
            background(self, lambda md, error: self._about(repo, md, error), model_pages.readme, repo)

    def _about(self, repo, text, error):
        if not error:
            self.readmes[repo] = text
        if self.row and self.row["repo"] == repo:
            if error:
                self.about.setPlainText(tr("Brak opisu (%s).") % error)
            else:
                self.about.show_markdown(text)

    def _listed(self, repo, found, error):
        self.files[repo] = found if not error else {"error": error}
        if self.row and self.row["repo"] == repo:
            self._fill_files()

    def local_variants(self, repo: str) -> list:
        return [v for g in (self.hub.groups if self.hub else []) for v in g["variants"] if v.get("repo") == repo]

    def local_path(self, repo: str, model: dict) -> str:
        """Where this file already is on the computer ("" when it is not)."""
        for variant in self.local_variants(repo):
            if variant["name"] == model["label"]:
                return variant["path"]
        folder = model_download.model_folder(self.win.cfg.data["models_dir"], repo)
        paths = [folder / f["path"].rsplit("/", 1)[-1] for f in model["files"]]
        return str(paths[0]) if paths and all(x.is_file() for x in paths) else ""

    def _fill_files(self):
        repo = self.row["repo"]
        found = self.files.get(repo)
        self.quant.blockSignals(True)
        self.quant.clear()
        models = list((found or {}).get("models", []))
        listed = {m["label"] for m in models}          # what is on disk can be run even without the internet
        models += [{"label": v["name"], "size": v["size"], "files": []}
                   for v in self.local_variants(repo) if v["name"] not in listed]
        for m in models:
            self.quant.addItem("%s     %.1f GB%s" % (quant_of(m["label"]), m["size"] / GIB,
                                                     tr("     ● na dysku") if self.local_path(repo, m) else ""), m)
        if models:
            on_disk = [i for i, m in enumerate(models) if self.local_path(repo, m)]
            current = self.win.switches.profile().get("model_path", "")
            on_disk.sort(key=lambda i: self.local_path(repo, models[i]) != current)
            self.quant.setCurrentIndex(on_disk[0] if on_disk
                                       else best_choice(models, self.win.models.gpu_total, self.ram))
        elif found is None:
            self.quant.addItem(tr("Czytam listę plików…"))
        else:
            self.quant.addItem(found.get("error") or tr("Brak plików modelu GGUF"))
        self.quant.blockSignals(False)
        vision = (found or {}).get("mmproj") or []
        self.vision.setVisible(bool(vision))
        self.vision_text.setVisible(bool(vision))
        if vision:
            self.vision_text.setText(tr("Z wizją (+%.1f GB)") % (vision[0]["size"] / GIB))
        self._update_pick()

    def _chosen(self):
        data = self.quant.currentData()
        return data if isinstance(data, dict) else None

    def _update_pick(self):
        m = self._chosen()
        path = self.local_path(self.row["repo"], m) if m else ""
        self.fit.setText(fit_note(m["size"], self.win.models.gpu_total, self.ram) if m else "")
        extra = self._missing_vision(path)
        wanted = extra or m
        state = self.win.downloads.state(self.row["repo"], wanted["label"]) if wanted and (extra or not path) else ""
        self.run.setText(tr("Pobieram…") if state == "active" else tr("W kolejce") if state else
                         tr("Pobierz wizję (%.1f GB)") % (extra["size"] / GIB) if extra else
                         tr("▶  Uruchom") if path else
                         tr("Do kolejki") if self.win.downloads.running else tr("Pobierz"))
        self.run.setEnabled(bool(m) and not state)
        self.gear.setEnabled(bool(path))

    def _run_or_get(self):
        m = self._chosen()
        if not m:
            return
        repo = self.row["repo"]
        path = self.local_path(repo, m)
        vision = self.files.get(repo, {}).get("mmproj") or []
        wanted = bool(vision) and self.vision.isChecked()
        if not path:
            self.win.downloads.start(repo, m, vision[0] if wanted else None)
            return
        extra = self._missing_vision(path)
        if extra:                              # the model is here already, only its "eyes" are not
            win = self.win
            win.downloads.start(repo, {"label": extra["label"], "files": []}, extra, Path(path).parent,
                                lambda: win.models.vision_ready(path))
            return
        if vision:
            self.win.models.set_vision(path, wanted)
        self.hub.choose(path)

    def _missing_vision(self, path: str):
        """The projector still to be downloaded for a model that is already on disk."""
        found = (self.files.get(self.row["repo"]) or {}).get("mmproj") or [] if self.row else []
        if path and found and self.vision.isChecked() and not discovery.find_mmproj(path):
            return found[0]
        return None

    def _configure(self):
        m = self._chosen()
        path = self.local_path(self.row["repo"], m) if m else ""
        if path:
            self.hub.configure_model(path)
