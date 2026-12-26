"""What goes into a message: files, pictures, @mentions, dictation, shortcuts."""
import re
import shutil
import time

from pathlib import Path
from PyQt6.QtGui import QKeySequence, QShortcut

from .. import pictures
from ..pictures import PicturePage
from ...workspace import pdftext
from ...workspace import attach
from ...extensions import plugins
from ...llm import server as srv
from .. import plusmenu, sidepanel
from ..pages.files_page import FilesPage
from ...workspace.project import ToolError
from ..hubparts import background
from ...system import screenshot, voice
from ...core.i18n import tr
from PyQt6.QtCore import QPoint, QProcess, QTimer
from .component import Component


class Composer(Component):
    def __init__(self, app):
        super().__init__(app)
        self.voice_download = None   # the speech model being fetched (see voice_page)
        self.file_cache = None       # project files for @ completion
        self.shooting = None         # the screenshot program while it runs
        self.file_folder = None      # where the last file from the computer came from
        self.recording, self.transcribing = None, False
        self.record_timer = QTimer(self.app, singleShot=True)
        self.record_timer.timeout.connect(self.toggle_dictation)
        self.pictures = []

    # ---------- composer and sidebar buttons
    def toggle_search(self):
        web_cfg = self.app.cfg.data["web"]
        if web_cfg.get("mode", "off") == "off":
            web_cfg["mode"] = web_cfg.get("last_mode") or "ask"
        else:
            web_cfg["last_mode"], web_cfg["mode"] = web_cfg["mode"], "off"
        self.app.cfg.save()
        self.app.models._update_option_chips()
    def toggle_tools(self):
        self.app.cfg.data["tools_on"] = self.ui.btn_tools.isChecked()
        self.app.cfg.save()
    def show_plus_menu(self):
        menu = plusmenu.build(self.app)
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(self.ui.btn_add.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 4)))

    def screenshot(self, mode: str):
        """A picture of the screen goes into the message. Grafit steps out of the way first."""
        if not self.app.projects.project:
            self.app.projects.open_project_dialog()
            return
        if self.shooting:
            return
        target = self._attach_dir() / ("zrzut-%d.png" % int(time.time() * 1000))
        command = screenshot.command(mode, str(target))
        if not command:
            self.ui.lbl_stats.setText(tr("Nie ma programu do zrzutów ekranu (sudo dnf install spectacle)."))
            return
        process = self.shooting = QProcess(self)

        def done(*_):
            if self.shooting is not process:
                return
            self.shooting = None
            process.deleteLater()
            self.app.showNormal()
            self.app.activateWindow()
            if target.is_file() and target.stat().st_size:
                self._add_picture(self.app.projects.project.rel(target))
            else:
                self.ui.lbl_stats.setText(tr("Zrzut ekranu nie powstał."))
        process.finished.connect(done)
        process.errorOccurred.connect(done)
        self.app.showMinimized()
        QTimer.singleShot(400, lambda: self.shooting is process and process.start(command[0], command[1:]))

    def open_files(self):
        """Pick files from the computer, on a page of this window."""
        if not self.app.projects.project:
            self.app.projects.open_project_dialog()
            return
        page = FilesPage(self.file_folder or Path.home())
        page.chosen.connect(self._files_chosen)
        self.app.pages.show_page(tr("Dodaj plik z komputera"), page)

    def _files_chosen(self, paths: list):
        self.file_folder = Path(paths[0]).parent         # start here next time
        self.app.pages.close_page()
        self.attach_files(paths)

    def put(self, text: str):
        """Start the message with a command or a request; what you already typed stays after it."""
        self.ui.input.setPlainText(text + self.ui.input.toPlainText())
        self.ui.input.moveCursor(self.ui.input.textCursor().MoveOperation.End)
        self.ui.mentions.hide()
        self.ui.input.setFocus()

    def pick_theme(self, name: str):
        old = self.app.cfg.data.get("theme") or {}
        self.app.cfg.data["theme"] = dict(old, name=name)
        self.app.cfg.save()
        self.app.view.apply_theme(self.app.cfg.data["theme"])

    def toggle_festive(self):
        choice = "auto" if self.app.cfg.data.get("festive") == "off" else "off"
        self.app.cfg.data["festive"] = choice
        self.app.cfg.save()
        self.ui.festive.set_choice(choice)

    def toggle_festive_pause(self):
        self.app.cfg.data["festive_pause"] = not self.app.cfg.data.get("festive_pause", False)
        self.app.cfg.save()

    def add_file(self):
        if not self.app.projects.project:
            self.app.projects.open_project_dialog()
            return
        typed = self.ui.input.toPlainText()
        cursor = self.ui.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.ui.input.setTextCursor(cursor)
        self.ui.input.insertPlainText(("" if not typed or typed[-1].isspace() else " ") + "@")
        self.ui.input.setFocus()

    # ---------- files dropped or pasted into the message
    def _attach_dir(self) -> Path:
        folder = self.app.projects.project.ensure_kod() / "attachments"
        folder.mkdir(exist_ok=True)
        ignore = folder / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n", encoding="utf-8")
        self.app.projects.project.resolve(str(folder))          # not a link leading outside
        return folder
    def _mention(self, rel: str):
        cur = self.ui.input.textCursor()
        lead = "" if not cur.block().text()[:cur.positionInBlock()].strip() else " "
        cur.insertText(lead + attach.quote(rel) + " ")
        self.ui.input.setFocus()
    def attach_files(self, paths: list):
        if not self.app.projects.project:
            self.ui.lbl_stats.setText(tr("Żeby dodać plik do czatu, najpierw otwórz projekt."))
            return
        for path in paths[:10]:
            source = Path(path)
            try:
                if not source.is_file():
                    raise OSError(tr("to nie jest plik"))
                real = source.resolve()
                if real.is_relative_to(self.app.projects.project.root):
                    target = real                     # already in the project
                else:                                 # you dropped it, so a copy goes in
                    limit = pdftext.MAX_SIZE if source.suffix.lower() == ".pdf" else attach.MAX_IMAGE
                    if source.stat().st_size > limit:
                        raise OSError(tr("plik większy niż %d MB") % (limit // 1_000_000))
                    target = self._attach_dir() / re.sub(r'[^\w ._-]', "_", source.name)
                    shutil.copyfile(source, target)
                if target.suffix.lower() in attach.IMAGE_TYPES:
                    self._add_picture(self.app.projects.project.rel(target))
                else:
                    self._mention(self.app.projects.project.rel(target))
            except (OSError, ToolError) as e:
                self.ui.lbl_stats.setText(tr("Nie dodano %s: %s") % (source.name, e))
    def attach_image(self, image):
        if not self.app.projects.project:
            self.ui.lbl_stats.setText(tr("Żeby wkleić obraz, najpierw otwórz projekt."))
            return
        try:
            target = self._attach_dir() / ("wklejone-%d.png" % int(time.time() * 1000))
            if not image.save(str(target), "PNG"):
                raise OSError(tr("nie udało się zapisać"))
        except (OSError, ToolError, AttributeError) as e:
            self.ui.lbl_stats.setText(tr("Nie dodano obrazu: %s") % e)
            return
        self._add_picture(self.app.projects.project.rel(target))
    def _add_picture(self, rel: str):
        try:
            path = self.app.projects.project.resolve(rel)
            if path.stat().st_size > attach.MAX_IMAGE:
                raise OSError(tr("plik większy niż 8 MB"))
            if not pictures.thumb(path):
                raise OSError(tr("to nie jest obraz"))
        except (OSError, ToolError) as e:
            self.ui.lbl_stats.setText(tr("Nie dodano obrazu: %s") % e)
            return
        if rel not in self.pictures:
            self.pictures.append(rel)
        self._show_pictures()
        self.ui.input.setFocus()
    def _drop_picture(self, rel: str):
        self.pictures = [r for r in self.pictures if r != rel]
        self._show_pictures()
    def _clear_pictures(self):
        self.pictures = []
        self._show_pictures()
    def _show_pictures(self):
        items = []
        for rel in self.pictures if self.app.projects.project else []:
            try:
                items.append((rel, self.app.projects.project.resolve(rel)))
            except ToolError:
                pass
        note = ""
        if self.app.switches.use_remote:
            note = tr("Model sieciowy nie dostaje obrazów.")
        elif self.app.server.state == srv.READY and not self.app.serving.launched_vision:
            note = tr("Ten model nie widzi obrazów. %s") % self._vision_help()
        self.ui.strip.show_pictures(items, note)
    def _vision_help(self) -> str:
        if self.app.serving.launched and self.app.serving.launched.get("vision"):
            return tr("Brakuje pliku wizji: otwórz ten model w Centrum modeli i kliknij „Pobierz wizję”.")
        return tr("Włącz „Wizja” w ustawieniach modelu.")
    def preview_picture(self, rel: str):
        try:
            path = self.app.projects.project.resolve(rel)
        except (ToolError, AttributeError):
            return
        self.app.pages.show_page(path.name, PicturePage(path))
    def _update_vision(self):
        known = not self.app.switches.use_remote and self.app.server.state == srv.READY
        self.ui.lbl_vision.setVisible(known)
        if known:
            self.ui.lbl_vision.setText("   " + tr("◉ Widzi obrazy") if self.app.serving.launched_vision else "   " + tr("○ Bez wizji"))
            self.ui.lbl_vision.setToolTip(tr("Możesz przeciągnąć lub wkleić obraz.") if self.app.serving.launched_vision
                                       else self._vision_help())
    def toggle_dictation(self):
        if self.transcribing:
            return
        if self.recording is None:
            if voice.missing(self.app.cfg.data["voice"].get("model", "")):
                self.app.pages.open_voice()
                return
            try:
                self.recording = voice.Recording()
            except OSError as e:
                self.ui.lbl_stats.setText(tr("Nie można nagrywać: %s") % e)
                return
            self.ui.btn_mic.setText(tr("■ nagrywam"))
            self.record_timer.start(voice.MAX_SECONDS * 1000)
            return
        self.record_timer.stop()
        path, self.recording = self.recording.stop(), None
        self.transcribing = True
        self.ui.btn_mic.setText("…")
        conf = self.app.cfg.data["voice"]

        def done(text, error):
            self.transcribing = False
            self.ui.btn_mic.setText("")
            if error:
                self.ui.lbl_stats.setText(tr("Dyktowanie: %s") % error)
            elif text:
                before = self.ui.input.toPlainText()
                self.ui.input.setPlainText((before.rstrip() + " " if before.strip() else "") + text)
                self.ui.input.moveCursor(self.ui.input.textCursor().MoveOperation.End)
                self.ui.input.setFocus()
                self.ui.lbl_stats.setText(tr("Sprawdź tekst i wyślij."))
        background(self.app, done, voice.transcribe, path, voice.model(conf.get("model", "")), conf.get("language", "pl"))
    def _shortcuts(self):
        for keys, slot in (("Ctrl+N", self.app.chats.new_session), ("Ctrl+U", self.open_files), ("Ctrl+F", self.app.chats.toggle_chat_search),
                           ("Ctrl+.", lambda: self.app.switches.busy and self.app.answers.stop_generation()), ("Ctrl+R", self.app.chats.regenerate),
                           ("Ctrl+Shift+A", lambda: self._key_decide(self.app.changes.approve_edit)),
                           ("Ctrl+Shift+R", lambda: self._key_decide(self.app.changes.reject_edit)), ("F1", self.app.pages.open_help)):
            QShortcut(QKeySequence(keys), self.app, activated=slot)
    def _key_decide(self, act):
        if not self.app.agent.awaiting:
            return
        if self.app.pages.page is not None or not self.ui.changes.isVisible():
            self.app.pages.close_page()                 # never decide on a change that is not on screen
            self.ui.changes.show_tab(sidepanel.CHANGES)
            self.ui.changes.setVisible(True)
            self.app.changes._refresh_edit_list(select=self.app.agent.awaiting[1])
            return
        act()

    # ---------- @ files
    def _mention_prefix(self):
        """Text typed after the @ the cursor is in (may contain spaces); None outside a mention."""
        cur = self.ui.input.textCursor()
        before = cur.block().text()[:cur.positionInBlock()]
        at = before.rfind("@")
        if at < 0 or (at and (before[at - 1].isalnum() or before[at - 1] in "_@")):
            return None
        q = before[at + 1:]
        if q.startswith('"'):
            q = q[1:]
            if '"' in q:
                return None
        return q if len(q) <= 80 else None
    def _mention_update(self):
        typed = self.ui.input.toPlainText()
        if typed.startswith("/") and not any(c.isspace() for c in typed):
            names = sorted(plugins.commands(self.app.switches._proj_key() or None))
            self.ui.mentions.show_matches(["/" + n for n in names if n.lower().startswith(typed[1:].lower())][:8])
            return
        q = self._mention_prefix()
        if q is None or not self.app.projects.project:
            self.file_cache = None
            self.ui.mentions.show_matches([])
            return
        if self.file_cache is None:          # listed once per mention, so new files show up
            self.file_cache = attach.list_files(self.app.projects.project)
        self.ui.mentions.show_matches(attach.match(self.file_cache, q))
    def _insert_mention(self, rel):
        if rel.startswith("/") and self.ui.input.toPlainText().startswith("/"):
            self.ui.input.setPlainText(rel + " ")
            self.ui.input.moveCursor(self.ui.input.textCursor().MoveOperation.End)
            self.ui.mentions.hide()
            self.ui.input.setFocus()
            return
        q = self._mention_prefix()
        if q is None:
            return
        cur = self.ui.input.textCursor()
        before = cur.block().text()[:cur.positionInBlock()]
        at = before.rfind("@")
        cur.movePosition(cur.MoveOperation.Left, cur.MoveMode.KeepAnchor, len(before) - at)
        if Path(rel).suffix.lower() in attach.IMAGE_TYPES:    # a picture: a thumbnail, not a path in the text
            cur.removeSelectedText()
            self.ui.input.setTextCursor(cur)
            self.ui.mentions.hide()
            self._add_picture(rel)
            return
        gap = " " if at and not before[at - 1].isspace() else ""
        cur.insertText(gap + attach.quote(rel) + " ")
        self.ui.input.setTextCursor(cur)
        self.ui.mentions.hide()
        self.ui.input.setFocus()
