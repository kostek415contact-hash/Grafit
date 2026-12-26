"""The list of chats and sending a message."""
import re

from pathlib import Path
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QListWidgetItem

from ...workspace import attach
from ...extensions import plugins
from ...chat.sessions import Session, markdown
from ...workspace import restore
from ...core.i18n import tr


class ChatsMixin:
    def toggle_chat_search(self):
        self.search.setVisible(self.search.isHidden())
        if self.search.isHidden():
            self.search.clear()
        else:
            self.search.setFocus()

    def _filter_sessions(self, *_):
        needle = self.search.text().strip()
        found = self.store.search(needle) if needle else set()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(needle) and item.data(Qt.ItemDataRole.UserRole) not in found)

    def _refresh_projects(self):
        self.projects.clear()
        found = [r for r in self.cfg.data.get("recent_projects", []) if Path(r).is_dir()][:5]
        for root in found:
            item = QListWidgetItem(Path(root).name)
            item.setData(Qt.ItemDataRole.UserRole, root)
            item.setToolTip(root)
            self.projects.addItem(item)
            if self.project and root == str(self.project.root):
                self.projects.setCurrentItem(item)
        self.projects.setVisible(bool(found))
        self.no_projects.setVisible(not found)
        self.projects.setFixedHeight(sum(max(34, self.projects.sizeHintForRow(i)) for i in range(len(found))) + 4)

    def _pick_project(self, root: str):
        if not self.busy and not (self.project and str(self.project.root) == root):
            self.open_project(root)
        self.close_page()

    def _clear_edits(self):
        self.edits.clear()
        self.edit_list.clear()
        self.diff.clear()
        self._sync_panel()
        self._update_edit_buttons()

    # ---------- sessions
    def _refresh_sessions(self, select_id=None):
        if self.viewing is not None:
            select_id = self.viewing.id             # the selection stays on what is on screen
        self.list.blockSignals(True)
        self.list.clear()
        for m in self.store.list_meta():
            if m.get("project", "") != self._proj_key():
                continue
            it = QListWidgetItem(("↻ " if m["partial"] else "") + (m["title"] or tr("Sesja")))
            it.setData(Qt.ItemDataRole.UserRole, m["id"])
            self.list.addItem(it)
            if m["id"] == select_id:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)

    def export_chat(self):
        if not self.session or not self.session.messages:
            return
        folder = next((Path.home() / n for n in ("Dokumenty", "Documents") if (Path.home() / n).is_dir()),
                      Path.home() / "Documents") / "Grafit"
        name = re.sub(r"[^\w ._-]", "", self.session.title or tr("czat")).strip(" .")[:60] or tr("czat")
        try:
            folder.mkdir(parents=True, exist_ok=True)
            target, i = folder / (name + ".md"), 1
            while target.exists():
                i += 1
                target = folder / ("%s %d.md" % (name, i))
            target.write_text(markdown(self.session), encoding="utf-8")
        except OSError as e:
            self.lbl_stats.setText(tr("Nie zapisano czatu: %s") % e)
            return
        self.lbl_stats.setText(tr("Czat zapisany: %s") % target)

    def _select_first_session(self):
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.render()
        self._update_buttons()

    def _session_picked(self, item, _prev):
        if item is None:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)
        if self.session and sid == self.session.id:
            if self.viewing is not None:
                self._view(self.session)
            else:
                self.close_page()
            return
        if self.busy:
            self._view(self.store.load(sid))
            return
        self.viewing = None
        self.close_page()
        self.ask.close_bar()
        self._drop_edit()
        self._clear_pictures()
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self._save_now()
        self.session = self.store.load(item.data(Qt.ItemDataRole.UserRole))
        self.ctx_used = 0
        self._update_ctx()
        self._bind_session()
        if self.session.has_partial:
            self.lbl_stats.setText(tr("Ta sesja ma przerwaną odpowiedź. Kliknij „Kontynuuj”."))
        self.render()
        self._update_buttons()

    def _bind_session(self):
        if self.toolbox and self.session:
            self.toolbox.session_id = self.session.id

    def _drop_edit(self):
        if self.editing:
            self.editing = None
            self.input.clear()
            self._clear_pictures()

    def new_session(self):
        self.close_page()
        if self.busy:
            self.list.blockSignals(True)
            self.list.setCurrentItem(None)
            self.list.blockSignals(False)
            self._view(Session.new(self._proj_key()))
            self.input.setFocus()
            return
        self.viewing = None
        self.ask.close_bar()
        self._drop_edit()
        self._clear_pictures()
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self._save_now()
        self.session = Session.new(self._proj_key())
        self._bind_session()
        self.ctx_used = 0
        self._update_ctx()
        self.list.blockSignals(True)
        self.list.setCurrentItem(None)
        self.list.blockSignals(False)
        self.render()
        self._update_buttons()
        self.input.setFocus()

    def delete_session(self):
        target = self.viewing or self.session
        if not target:
            return
        if self.busy and target is self.session:
            self.lbl_stats.setText(tr("Model pracuje w tym czacie — najpierw go zatrzymaj."))
            return
        self.close_page()
        sid = target.id

        def yes(_checked):
            if self.viewing is not None and self.viewing.id == sid:
                self.store.delete(sid)
                self._view(self.session)
                if not self.busy:
                    self._refresh_sessions(self.session.id if self.session else None)
                return
            if self.busy or not self.session or self.session.id != sid:
                return
            self.store.delete(sid)
            self.session = None
            self._clear_pictures()
            self._refresh_sessions()
            self._select_first_session()
        self.ask.ask(tr("Usunąć czat „%s” bezpowrotnie?") % target.title, [(tr("Usuń"), yes), (tr("Anuluj"), lambda _: None)])

    def _save_now(self):
        if self.session and self.session.messages:
            self.store.save(self.session)

    def _autosave(self):
        if self.dirty and self.session:
            self._save_now()
            self.dirty = False

    # ---------- generation
    def send(self):
        text = self.input.toPlainText().strip()
        if self.pictures and not text:
            text = tr("Co widać na obrazie?")
        if not text:
            return
        if self.busy:
            if self.viewing is not None:
                self.lbl_stats.setText(tr("Model pracuje w innym czacie. Poczekaj, aż skończy, albo go zatrzymaj."))
            return
        self._adopt_view()
        if self.session is None:
            self.session = Session.new(self._proj_key())
            self._bind_session()
        if self.editing and self.editing[0] == self.session.id:
            self.session.truncate(self.editing[1])
        self.editing = None
        if self.session.has_partial:
            self.session.finish()
        self.session.repair()
        prompt, command = plugins.expand(text, plugins.commands(self._proj_key() or None))
        full, files = attach.expand(prompt, self.project)
        if command:
            files = [tr("komenda /%s") % command] + files
        self.session.add_user(text, full, files, self.pictures)
        self._detect_kind(text)
        self._clear_pictures()
        self._update_buttons()
        compact_first = self._needs_compaction()
        self.input.clear()
        self._new_answer()
        self._prompt_hooks(text, lambda: self.compact(then="chat") if compact_first else self._begin("chat"))

    def _new_answer(self):
        """Reset what belongs to one request and open an empty answer."""
        self.follow = True
        self.task_no += 1
        self.restore_id = restore.new_id()
        self.planning = self.btn_plan.isChecked()
        self.session.start_assistant()
        self.ask.close_bar()
        self.loop.reset()
        self.loop_retried = False
        self.fix_rounds = 0
        self.prop_script = self.design = ""
        self.web_count = 0
        self._save_now()
        self._refresh_sessions(self.session.id)
        self.stop_hooked, self.mcp_failed = False, {}
        self.unity_timer.stop()                  # watching restarts after this answer

    def edit_message(self, index: int):
        """Put an earlier message back into the input; nothing is removed until it is sent again."""
        if self.busy or not self.session or not 0 <= index < len(self.session.messages):
            return
        m = self.session.messages[index]
        if m["role"] != "user":
            return
        self.editing = (self.session.id, index)
        self.input.setPlainText(m.get("display") or m["content"])
        self.pictures = list(m.get("images", []))
        self._show_pictures()
        self.input.moveCursor(self.input.textCursor().MoveOperation.End)
        self.input.setFocus()

        def cancel(_):
            self.editing = None
            self.input.clear()
        self.ask.ask(tr("Edytujesz wiadomość. Wysłanie zastąpi ją i wszystko po niej. Zmiany w plikach zostają."),
                     [(tr("Anuluj edycję"), cancel)])

    def regenerate(self):
        if self.busy or not self.session or self.awaiting:
            return
        users = [i for i, m in enumerate(self.session.messages) if m["role"] == "user"]
        if not users or users[-1] == len(self.session.messages) - 1:
            return
        self.editing = None
        self.session.truncate(users[-1] + 1)
        compact_first = self._needs_compaction()
        self._new_answer()
        self.lbl_stats.setText(tr("Odpowiadam jeszcze raz. Zmiany w plikach z poprzedniej próby zostały."))
        self.compact(then="chat") if compact_first else self._begin("chat")

    # ---------- plan mode
    def _offer_plan(self):
        sid = self.session.id

        def run(_):
            if self.busy or not self.session or self.session.id != sid:
                return
            self.btn_plan.setChecked(False)
            self.session.add_user("The plan is accepted. Carry it out now, step by step.")
            self.session.messages[-1]["auto"] = tr("Plan zatwierdzony")
            self._new_answer()
            self._begin("chat")

        def change(_):
            self.input.setFocus()
            self.lbl_stats.setText(tr("Napisz, co zmienić w planie, i wyślij. Tryb planu jest nadal włączony."))
        self.ask.ask(tr("Wykonać ten plan?"), [(tr("Wykonaj"), run), (tr("Popraw"), change)])

    # ---------- names of chats
    def rename_session(self, item=None):
        item = item or self.list.currentItem()
        if item is None:
            return
        self.list.blockSignals(True)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
        if item.text().startswith("↻ "):
            item.setText(item.text()[2:])
        self.list.blockSignals(False)
        self.list.editItem(item)

    def _renamed(self, item):
        sid, title = item.data(Qt.ItemDataRole.UserRole), item.text().strip()
        current = self.session and self.session.id == sid
        viewed = self.viewing if self.viewing is not None and self.viewing.id == sid else None
        try:
            session = self.session if current else viewed or self.store.load(sid)
        except (OSError, ValueError, KeyError):
            return
        if title and title != session.title:
            session.rename(title)
            self.store.save(session)
        QTimer.singleShot(0, lambda: self._refresh_sessions(self.session.id if self.session else None))
