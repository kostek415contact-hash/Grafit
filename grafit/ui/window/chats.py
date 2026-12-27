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
from .component import Component


class Chats(Component):
    def __init__(self, app):
        super().__init__(app)
        self.session = None
        self.task_no = 0
        self.save_timer = QTimer(self.app, interval=1000)
        self.save_timer.timeout.connect(self._autosave)
        self.save_timer.start()
        self.planning = False                # the current request may only read and answer with a plan
        self.restore_id = restore.new_id()
        self.editing = None                  # (session id, index) of a message being rewritten
        self.viewing = None

    def toggle_chat_search(self):
        self.ui.search.setVisible(self.ui.search.isHidden())
        if self.ui.search.isHidden():
            self.ui.search.clear()
        else:
            self.ui.search.setFocus()
    def _filter_sessions(self, *_):
        needle = self.ui.search.text().strip()
        found = self.app.store.search(needle) if needle else set()
        for i in range(self.ui.list.count()):
            item = self.ui.list.item(i)
            item.setHidden(bool(needle) and item.data(Qt.ItemDataRole.UserRole) not in found)
    def _refresh_projects(self):
        self.ui.projects.clear()
        found = [r for r in self.app.cfg.data.get("recent_projects", []) if Path(r).is_dir()][:5]
        for root in found:
            item = QListWidgetItem(Path(root).name)
            item.setData(Qt.ItemDataRole.UserRole, root)
            item.setToolTip(root)
            self.ui.projects.addItem(item)
            if self.app.projects.project and root == str(self.app.projects.project.root):
                self.ui.projects.setCurrentItem(item)
        self.ui.projects.setVisible(bool(found))
        self.ui.no_projects.setVisible(not found)
        self.ui.projects.setFixedHeight(sum(max(34, self.ui.projects.sizeHintForRow(i)) for i in range(len(found))) + 4)
    def _pick_project(self, root: str):
        if not self.app.switches.busy and not (self.app.projects.project and str(self.app.projects.project.root) == root):
            self.app.projects.open_project(root)
        self.app.pages.close_page()
    def _clear_edits(self):
        self.app.changes.edits.clear()
        self.ui.edit_list.clear()
        self.ui.diff.clear()
        self.app.projects._sync_panel()
        self.app.changes._update_edit_buttons()

    # ---------- sessions
    def _refresh_sessions(self, select_id=None):
        if self.viewing is not None:
            select_id = self.viewing.id             # the selection stays on what is on screen
        self.ui.list.blockSignals(True)
        self.ui.list.clear()
        for m in self.app.store.list_meta():
            if m.get("project", "") != self.app.switches._proj_key():
                continue
            it = QListWidgetItem(("↻ " if m["partial"] else "") + (m["title"] or tr("Sesja")))
            it.setData(Qt.ItemDataRole.UserRole, m["id"])
            self.ui.list.addItem(it)
            if m["id"] == select_id:
                self.ui.list.setCurrentItem(it)
        self.ui.list.blockSignals(False)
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
            self.ui.lbl_stats.setText(tr("Nie zapisano czatu: %s") % e)
            return
        self.ui.lbl_stats.setText(tr("Czat zapisany: %s") % target)
    def _select_first_session(self):
        if self.ui.list.count():
            self.ui.list.setCurrentRow(0)
        else:
            self.app.view.render()
        self.app.view._update_buttons()
    def _session_picked(self, item, _prev):
        if item is None:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)
        if self.session and sid == self.session.id:
            if self.viewing is not None:
                self.app.switches._view(self.session)
            else:
                self.app.pages.close_page()
            return
        if self.app.switches.busy:
            self.app.switches._view(self.app.store.load(sid))
            return
        self.viewing = None
        self.app.pages.close_page()
        self.ui.ask.close_bar()
        self._drop_edit()
        self.app.composer._clear_pictures()
        self.app.offers.forget_answer()
        self._save_now()
        self.session = self.app.store.load(item.data(Qt.ItemDataRole.UserRole))
        self.app.answers.forget_context()
        self.app.models._update_ctx()
        self._bind_session()
        if self.session.has_partial:
            self.ui.lbl_stats.setText(tr("Ta sesja ma przerwaną odpowiedź. Kliknij „Kontynuuj”."))
        self.app.view.render()
        self.app.view._update_buttons()
    def _bind_session(self):
        if self.app.projects.toolbox and self.session:
            self.app.projects.toolbox.session_id = self.session.id
    def _drop_edit(self):
        if self.editing:
            self.editing = None
            self.ui.input.clear()
            self.app.composer._clear_pictures()
    def new_session(self):
        self.app.pages.close_page()
        if self.app.switches.busy:
            self.ui.list.blockSignals(True)
            self.ui.list.setCurrentItem(None)
            self.ui.list.blockSignals(False)
            self.app.switches._view(Session.new(self.app.switches._proj_key()))
            self.ui.input.setFocus()
            return
        self.viewing = None
        self.ui.ask.close_bar()
        self._drop_edit()
        self.app.composer._clear_pictures()
        self.app.offers.forget_answer()
        self._save_now()
        self.session = Session.new(self.app.switches._proj_key())
        self._bind_session()
        self.app.answers.forget_context()
        self.app.models._update_ctx()
        self.ui.list.blockSignals(True)
        self.ui.list.setCurrentItem(None)
        self.ui.list.blockSignals(False)
        self.app.view.render()
        self.app.view._update_buttons()
        self.ui.input.setFocus()
    def delete_session(self):
        target = self.viewing or self.session
        if not target:
            return
        if self.app.switches.busy and target is self.session:
            self.ui.lbl_stats.setText(tr("Model pracuje w tym czacie — najpierw go zatrzymaj."))
            return
        self.app.pages.close_page()
        sid = target.id

        def yes(_checked):
            if self.viewing is not None and self.viewing.id == sid:
                self.app.store.delete(sid)
                self.app.switches._view(self.session)
                if not self.app.switches.busy:
                    self._refresh_sessions(self.session.id if self.session else None)
                return
            if self.app.switches.busy or not self.session or self.session.id != sid:
                return
            self.app.store.delete(sid)
            self.session = None
            self.app.composer._clear_pictures()
            self._refresh_sessions()
            self._select_first_session()
        self.ui.ask.ask(tr("Usunąć czat „%s” bezpowrotnie?") % target.title, [(tr("Usuń"), yes), (tr("Anuluj"), lambda _: None)])
    def _save_now(self):
        if self.session and self.session.messages:
            self.app.store.save(self.session)
    def _autosave(self):
        if self.app.answers.dirty and self.session:
            self._save_now()
            self.app.answers.dirty = False

    # ---------- generation
    def send(self):
        text = self.ui.input.toPlainText().strip()
        if self.app.composer.pictures and not text:
            text = tr("Co widać na obrazie?")
        if not text:
            return
        if self.app.driver.running and not self.app.driver.sending:
            self.ui.lbl_stats.setText(tr("Trwają testy albo kolejka zadań. Najpierw je zatrzymaj (■)."))
            return
        if self.app.agent.question and self.viewing is None:      # typed instead of clicked
            self.ui.input.clear()
            self.app.agent.reply("The user answered: " + text, text)
            return
        if self.app.switches.busy:
            if self.viewing is not None:
                self.ui.lbl_stats.setText(tr("Model pracuje w innym czacie. Poczekaj, aż skończy, albo go zatrzymaj."))
            return
        self.app.switches._adopt_view()
        if self.session is None:
            self.session = Session.new(self.app.switches._proj_key())
            self._bind_session()
        if self.editing and self.editing[0] == self.session.id:
            self.session.truncate(self.editing[1])
        self.editing = None
        if self.session.has_partial:
            self.session.finish()
        self.session.repair()
        prompt, command = plugins.expand(text, plugins.commands(self.app.switches._proj_key() or None))
        full, files = attach.expand(prompt, self.app.projects.project)
        if command:
            files = [tr("komenda /%s") % command] + files
        self.session.add_user(text, full, files, self.app.composer.pictures)
        self.app.switches._detect_kind(text)
        self.app.composer._clear_pictures()
        self.app.view._update_buttons()
        compact_first = self.app.answers._needs_compaction()
        self.ui.input.clear()
        self._new_answer()
        self.app.plugins._prompt_hooks(text, lambda: self.app.answers.compact(then="chat") if compact_first else self.app.answers._begin("chat"))
    def ask_readonly(self, shown: str, full: str):
        """A new chat with a ready question; nothing in the project may be changed while it is answered."""
        if self.app.switches.busy or self.app.driver.running:
            self.ui.lbl_stats.setText(tr("Poczekaj, aż model skończy pracę."))
            return
        self.app.pages.close_page()
        self.new_session()
        self.session.add_user(shown, full, [], [])
        self.app.view._update_buttons()
        self._new_answer()
        self.planning = True                 # read only, as in plan mode
        self.app.answers._begin("chat")

    def save_now_titled(self):
        """Keep the chat and show its name in the list at once."""
        self._save_now()
        if self.session:
            self._refresh_sessions(self.session.id)

    def _new_answer(self):
        """Reset what belongs to one request and open an empty answer."""
        self.app.view.follow = True
        self.task_no += 1
        self.restore_id = restore.new_id()
        self.planning = self.ui.btn_plan.isChecked()
        self.session.start_assistant()
        self.ui.ask.close_bar()
        self.app.agent.loop.reset()
        self.app.answers.loop_retried = False
        self.app.offers.fix_rounds, self.app.offers.prop_tries = 0, {}
        self.app.offers.prop_script = self.app.offers.design = ""
        self.app.outside.web_count = 0
        self._save_now()
        self._refresh_sessions(self.session.id)
        self.app.plugins.stop_hooked, self.app.plugins.mcp_failed = False, {}
        self.app.projects.unity_timer.stop()
    def edit_message(self, index: int):
        """Put an earlier message back into the input; nothing is removed until it is sent again."""
        if self.app.switches.busy or not self.session or not 0 <= index < len(self.session.messages):
            return
        m = self.session.messages[index]
        if m["role"] != "user":
            return
        self.editing = (self.session.id, index)
        self.ui.input.setPlainText(m.get("display") or m["content"])
        self.app.composer.pictures = list(m.get("images", []))
        self.app.composer._show_pictures()
        self.ui.input.moveCursor(self.ui.input.textCursor().MoveOperation.End)
        self.ui.input.setFocus()

        def cancel(_):
            self.editing = None
            self.ui.input.clear()
        self.ui.ask.ask(tr("Edytujesz wiadomość. Wysłanie zastąpi ją i wszystko po niej. Zmiany w plikach zostają."),
                     [(tr("Anuluj edycję"), cancel)])
    def regenerate(self):
        if self.app.switches.busy or not self.session or self.app.agent.awaiting:
            return
        users = [i for i, m in enumerate(self.session.messages) if m["role"] == "user"]
        if not users or users[-1] == len(self.session.messages) - 1:
            return
        self.editing = None
        self.session.truncate(users[-1] + 1)
        compact_first = self.app.answers._needs_compaction()
        self._new_answer()
        self.ui.lbl_stats.setText(tr("Odpowiadam jeszcze raz. Zmiany w plikach z poprzedniej próby zostały."))
        self.app.answers.compact(then="chat") if compact_first else self.app.answers._begin("chat")

    # ---------- plan mode
    def _offer_plan(self):
        sid = self.session.id

        def run(_):
            if self.app.switches.busy or not self.session or self.session.id != sid:
                return
            self.ui.btn_plan.setChecked(False)
            self.session.add_user("The plan is accepted. Carry it out now, step by step.")
            self.session.messages[-1]["auto"] = tr("Plan zatwierdzony")
            self._new_answer()
            self.app.answers._begin("chat")

        def change(_):
            self.ui.input.setFocus()
            self.ui.lbl_stats.setText(tr("Napisz, co zmienić w planie, i wyślij. Tryb planu jest nadal włączony."))
        self.ui.ask.ask(tr("Wykonać ten plan?"), [(tr("Wykonaj"), run), (tr("Popraw"), change)])

    # ---------- names of chats
    def rename_session(self, item=None):
        item = item or self.ui.list.currentItem()
        if item is None:
            return
        self.ui.list.blockSignals(True)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
        if item.text().startswith("↻ "):
            item.setText(item.text()[2:])
        self.ui.list.blockSignals(False)
        self.ui.list.editItem(item)
    def _renamed(self, item):
        sid, title = item.data(Qt.ItemDataRole.UserRole), item.text().strip()
        current = self.session and self.session.id == sid
        viewed = self.viewing if self.viewing is not None and self.viewing.id == sid else None
        try:
            session = self.session if current else viewed or self.app.store.load(sid)
        except (OSError, ValueError, KeyError):
            return
        if title and title != session.title:
            session.rename(title)
            self.app.store.save(session)
        QTimer.singleShot(0, lambda: self._refresh_sessions(self.session.id if self.session else None))
