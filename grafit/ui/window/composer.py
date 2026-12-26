"""What goes into a message: files, pictures, @mentions, dictation, shortcuts."""
import re
import shutil
import time

from pathlib import Path
from PyQt6.QtGui import QKeySequence, QShortcut

from .. import pictures
from ..pictures import PicturePage
from ...workspace import attach
from ...extensions import plugins
from ...llm import server as srv
from .. import sidepanel
from ...workspace.project import ToolError
from ..hubparts import background
from ...system import voice
from ...core.i18n import tr


class ComposerMixin:
    # ---------- composer and sidebar buttons
    def toggle_search(self):
        web_cfg = self.cfg.data["web"]
        if web_cfg.get("mode", "off") == "off":
            web_cfg["mode"] = web_cfg.get("last_mode") or "ask"
        else:
            web_cfg["last_mode"], web_cfg["mode"] = web_cfg["mode"], "off"
        self.cfg.save()
        self._update_option_chips()

    def toggle_tools(self):
        self.cfg.data["tools_on"] = self.btn_tools.isChecked()
        self.cfg.save()

    def add_file(self):
        if not self.project:
            self.open_project_dialog()
            return
        typed = self.input.toPlainText()
        cursor = self.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input.setTextCursor(cursor)
        self.input.insertPlainText(("" if not typed or typed[-1].isspace() else " ") + "@")
        self.input.setFocus()

    # ---------- files dropped or pasted into the message
    def _attach_dir(self) -> Path:
        folder = self.project.ensure_kod() / "attachments"
        folder.mkdir(exist_ok=True)
        ignore = folder / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n", encoding="utf-8")
        self.project.resolve(str(folder))          # not a link leading outside
        return folder

    def _mention(self, rel: str):
        cur = self.input.textCursor()
        lead = "" if not cur.block().text()[:cur.positionInBlock()].strip() else " "
        cur.insertText(lead + attach.quote(rel) + " ")
        self.input.setFocus()

    def attach_files(self, paths: list):
        if not self.project:
            self.lbl_stats.setText(tr("Żeby dodać plik do czatu, najpierw otwórz projekt."))
            return
        for path in paths[:10]:
            source = Path(path)
            try:
                if not source.is_file():
                    raise OSError(tr("to nie jest plik"))
                real = source.resolve()
                if real.is_relative_to(self.project.root):
                    target = real                     # already in the project
                else:                                 # you dropped it, so a copy goes in
                    if source.stat().st_size > attach.MAX_IMAGE:
                        raise OSError(tr("plik większy niż 8 MB"))
                    target = self._attach_dir() / re.sub(r'[^\w ._-]', "_", source.name)
                    shutil.copyfile(source, target)
                if target.suffix.lower() in attach.IMAGE_TYPES:
                    self._add_picture(self.project.rel(target))
                else:
                    self._mention(self.project.rel(target))
            except (OSError, ToolError) as e:
                self.lbl_stats.setText(tr("Nie dodano %s: %s") % (source.name, e))

    def attach_image(self, image):
        if not self.project:
            self.lbl_stats.setText(tr("Żeby wkleić obraz, najpierw otwórz projekt."))
            return
        try:
            target = self._attach_dir() / ("wklejone-%d.png" % int(time.time() * 1000))
            if not image.save(str(target), "PNG"):
                raise OSError(tr("nie udało się zapisać"))
        except (OSError, ToolError, AttributeError) as e:
            self.lbl_stats.setText(tr("Nie dodano obrazu: %s") % e)
            return
        self._add_picture(self.project.rel(target))

    def _add_picture(self, rel: str):
        try:
            path = self.project.resolve(rel)
            if path.stat().st_size > attach.MAX_IMAGE:
                raise OSError(tr("plik większy niż 8 MB"))
            if not pictures.thumb(path):
                raise OSError(tr("to nie jest obraz"))
        except (OSError, ToolError) as e:
            self.lbl_stats.setText(tr("Nie dodano obrazu: %s") % e)
            return
        if rel not in self.pictures:
            self.pictures.append(rel)
        self._show_pictures()
        self.input.setFocus()

    def _drop_picture(self, rel: str):
        self.pictures = [r for r in self.pictures if r != rel]
        self._show_pictures()

    def _clear_pictures(self):
        self.pictures = []
        self._show_pictures()

    def _show_pictures(self):
        items = []
        for rel in self.pictures if self.project else []:
            try:
                items.append((rel, self.project.resolve(rel)))
            except ToolError:
                pass
        note = ""
        if self.use_remote:
            note = tr("Model sieciowy nie dostaje obrazów.")
        elif self.server.state == srv.READY and not self.launched_vision:
            note = tr("Ten model nie widzi obrazów. %s") % self._vision_help()
        self.strip.show_pictures(items, note)

    def _vision_help(self) -> str:
        if self.launched and self.launched.get("vision"):
            return tr("Brakuje pliku wizji: otwórz ten model w Centrum modeli i kliknij „Pobierz wizję”.")
        return tr("Włącz „Wizja” w ustawieniach modelu.")

    def preview_picture(self, rel: str):
        try:
            path = self.project.resolve(rel)
        except (ToolError, AttributeError):
            return
        self.show_page(path.name, PicturePage(path))

    def _update_vision(self):
        known = not self.use_remote and self.server.state == srv.READY
        self.lbl_vision.setVisible(known)
        if known:
            self.lbl_vision.setText("   " + tr("◉ Widzi obrazy") if self.launched_vision else "   " + tr("○ Bez wizji"))
            self.lbl_vision.setToolTip(tr("Możesz przeciągnąć lub wkleić obraz.") if self.launched_vision
                                       else self._vision_help())

    def toggle_dictation(self):
        if self.transcribing:
            return
        if self.recording is None:
            if voice.missing(self.cfg.data["voice"].get("model", "")):
                self.open_voice()
                return
            try:
                self.recording = voice.Recording()
            except OSError as e:
                self.lbl_stats.setText(tr("Nie można nagrywać: %s") % e)
                return
            self.btn_mic.setText(tr("■ nagrywam"))
            self.record_timer.start(voice.MAX_SECONDS * 1000)
            return
        self.record_timer.stop()
        path, self.recording = self.recording.stop(), None
        self.transcribing = True
        self.btn_mic.setText("…")
        conf = self.cfg.data["voice"]

        def done(text, error):
            self.transcribing = False
            self.btn_mic.setText("")
            if error:
                self.lbl_stats.setText(tr("Dyktowanie: %s") % error)
            elif text:
                before = self.input.toPlainText()
                self.input.setPlainText((before.rstrip() + " " if before.strip() else "") + text)
                self.input.moveCursor(self.input.textCursor().MoveOperation.End)
                self.input.setFocus()
                self.lbl_stats.setText(tr("Sprawdź tekst i wyślij."))
        background(self, done, voice.transcribe, path, voice.model(conf.get("model", "")), conf.get("language", "pl"))

    def _shortcuts(self):
        for keys, slot in (("Ctrl+N", self.new_session), ("Ctrl+F", self.toggle_chat_search),
                           ("Ctrl+.", lambda: self.busy and self.stop_generation()), ("Ctrl+R", self.regenerate),
                           ("Ctrl+Shift+A", lambda: self._key_decide(self.approve_edit)),
                           ("Ctrl+Shift+R", lambda: self._key_decide(self.reject_edit)), ("F1", self.open_help)):
            QShortcut(QKeySequence(keys), self, activated=slot)

    def _key_decide(self, act):
        if not self.awaiting:
            return
        if self.page is not None or not self.changes.isVisible():
            self.close_page()                 # never decide on a change that is not on screen
            self.changes.show_tab(sidepanel.CHANGES)
            self.changes.setVisible(True)
            self._refresh_edit_list(select=self.awaiting[1])
            return
        act()

    # ---------- @ files
    def _mention_prefix(self):
        """Text typed after the @ the cursor is in (may contain spaces); None outside a mention."""
        cur = self.input.textCursor()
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
        typed = self.input.toPlainText()
        if typed.startswith("/") and not any(c.isspace() for c in typed):
            names = sorted(plugins.commands(self._proj_key() or None))
            self.mentions.show_matches(["/" + n for n in names if n.lower().startswith(typed[1:].lower())][:8])
            return
        q = self._mention_prefix()
        if q is None or not self.project:
            self.file_cache = None
            self.mentions.show_matches([])
            return
        if self.file_cache is None:          # listed once per mention, so new files show up
            self.file_cache = attach.list_files(self.project)
        self.mentions.show_matches(attach.match(self.file_cache, q))

    def _insert_mention(self, rel):
        if rel.startswith("/") and self.input.toPlainText().startswith("/"):
            self.input.setPlainText(rel + " ")
            self.input.moveCursor(self.input.textCursor().MoveOperation.End)
            self.mentions.hide()
            self.input.setFocus()
            return
        q = self._mention_prefix()
        if q is None:
            return
        cur = self.input.textCursor()
        before = cur.block().text()[:cur.positionInBlock()]
        at = before.rfind("@")
        cur.movePosition(cur.MoveOperation.Left, cur.MoveMode.KeepAnchor, len(before) - at)
        if Path(rel).suffix.lower() in attach.IMAGE_TYPES:    # a picture: a thumbnail, not a path in the text
            cur.removeSelectedText()
            self.input.setTextCursor(cur)
            self.mentions.hide()
            self._add_picture(rel)
            return
        gap = " " if at and not before[at - 1].isspace() else ""
        cur.insertText(gap + attach.quote(rel) + " ")
        self.input.setTextCursor(cur)
        self.mentions.hide()
        self.input.setFocus()
