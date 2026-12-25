"""Projects and the list of chats."""
import re
import time

from pathlib import Path
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QListWidgetItem

from .. import attach, docs, plugins
from .. import sidepanel
from ..project import Project, ToolError, is_unity
from ..project_dialog import ProjectDialog
from ..overlay import Overlay
from ..sessions import Session, markdown
from ..tools import ToolBox
from ..git_page import GitPage
from .. import playlog, restore, unitycheck
from ..i18n import tr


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

    # ---------- right panel
    def toggle_panel(self):
        self.cfg.data["right_panel"] = self.changes.isHidden()
        self.cfg.save()
        self._sync_panel()

    def _sync_panel(self):
        """Shown when the user asked for it, by default whenever there is a project or a change."""
        wanted = self.cfg.data.get("right_panel")
        if wanted is None:
            wanted = bool(self.project or self.edits)
        covered = self.page is not None and not (isinstance(self.page, Overlay) and self.under is None)
        self.changes.setVisible(not covered and bool(wanted or self.awaiting))

    # ---------- project
    def open_project_dialog(self):
        if self.busy:
            return
        d = ProjectDialog(self.cfg, self.project, self)

        def done(result):
            if result and d.root:
                self.cfg.save()
                self.open_project(d.root, d.rules)
        self.show_page(tr("Projekt"), d, done)

    def open_project(self, root, rules=None):
        if self.busy:
            return
        try:
            proj = Project(root, rules)
        except (OSError, ValueError) as e:
            self.lbl_stats.setText(tr("Projekt: %s") % e)
            return
        if rules is not None:
            proj.save_rules()
        self._save_now()
        self.project = proj
        self._clear_pictures()
        self.unity_project = is_unity(proj.root)
        self.play_seen = 0
        self.toolbox = ToolBox(proj)
        self.unity_timer.stop()
        self.unity_mark = None
        recent = [r for r in self.cfg.data.get("recent_projects", []) if r != str(proj.root)]
        self.cfg.data["recent_projects"] = ([str(proj.root)] + recent)[:8]
        self.cfg.data["last_project"] = str(proj.root)
        self.cfg.save()
        self.btn_project.setText("  %s · %s" % (proj.name, proj.kind))
        self.close_page()
        self.ask.close_bar()
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self.btn_project.setToolTip("%s\n%s" % (proj.root, proj.kind))
        self.session = self.viewing = None
        self._clear_edits()
        self._refresh_sessions()
        self._select_first_session()
        if proj.rules.get("docs"):
            made = docs.ensure(proj)
            existed = (proj.root / "API_SUMMARY.md").exists()
            if self._update_summary() and not existed:
                made.append("API_SUMMARY.md")
            if made:
                self.lbl_stats.setText(tr("Utworzono w projekcie: ") + ", ".join(made))
        self._refresh_tasks()
        self.changes.show_tab(sidepanel.ROADMAP)
        self._refresh_projects()
        self._sync_panel()

    def _update_summary(self) -> bool:
        if not (self.project and self.project.rules.get("docs")):
            return False
        try:
            self.toolbox.summary.write_file()
            return True
        except (OSError, UnicodeError, ToolError) as e:
            self.lbl_stats.setText(tr("Nie zaktualizowano API_SUMMARY.md: %s") % e)
            return False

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

    # ---------- git
    def open_git(self):
        self.show_page("Git", GitPage(self))

    # ---------- Unity compile errors after the model changed scripts
    def _unity_log(self) -> Path:
        return unitycheck.log_path(self.project.rules.get("log_path", ""))

    def _unity_changed(self, rel: str):
        if self.project and rel.endswith(".cs") and is_unity(self.project.root) and self.unity_mark is None:
            self.unity_mark = unitycheck.mark(self._unity_log())

    def _unity_wait(self):
        """Start watching once the model has finished its answer."""
        if self.unity_mark is None or not self.project:
            return
        self.unity_since = time.monotonic()
        self.unity_timer.start()
        self.lbl_stats.setText(tr("Przełącz się na Unity, żeby skompilował. Grafit czyta Editor.log."))

    def _unity_poll(self):
        if self.unity_mark is None or not self.project or time.monotonic() - self.unity_since > 900:
            self.unity_timer.stop()
            self.unity_mark = None
            return
        if self.busy or not self.ask.isHidden():
            return                                     # another question is open: ask afterwards
        state, errors = unitycheck.since(self._unity_log(), self.unity_mark, self.project.root)
        if not state:
            return
        self.unity_timer.stop()
        self.unity_mark = None
        if state == "success":
            self.lbl_stats.setText(tr("✓ Unity skompilował bez błędów"))
            return
        if not errors:
            self.lbl_stats.setText(tr("✗ Unity nie skompilował projektu. Zajrzyj do konsoli Unity."))
            return
        text = "\n".join(errors)
        self.lbl_stats.setText(tr("✗ Unity: błędy kompilacji: %d") % len(errors))

        def send(_):
            self._send_errors(tr("kompilacja Unity"), "Unity script compilation", 1, text)
        self.ask.ask(tr("Unity zgłosił błędy kompilacji (%d):\n%s") % (len(errors), text[:500]),
                     [(tr("Przekaż modelowi"), send), (tr("Zostaw"), lambda _: None)])
        self._notify(tr("Unity zgłosił błędy kompilacji."))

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
        self.steps, self.recent_calls, self.cancel_run = 0, [], False
        self.loop_retried = False
        self.pre_passed = set()
        self.fix_rounds = 0
        self.prop_script = self.design = ""
        self.web_count = 0
        self._save_now()
        self._refresh_sessions(self.session.id)
        self.post_hooks, self.stop_hooked, self.mcp_failed = [], False, {}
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

    # ---------- errors of the running game
    def play_errors(self):
        if self.busy or not self.project:
            return
        found, size = playlog.errors(self._unity_log(), self.play_seen)
        if not found:
            self.lbl_stats.setText(tr("W Editor.log nie ma nowych błędów z gry."))
            return
        text = playlog.text(found)

        def send(_):
            if self.busy:
                return
            if self.session is None:
                self.session = Session.new(self._proj_key())
                self._bind_session()
            self.play_seen = size
            self.session.repair()
            self.session.add_user("The running game (Unity Play mode) logged these errors:\n```\n%s\n```\n"
                                  "Find the cause and fix it." % text)
            self.session.messages[-1]["auto"] = tr("Błędy z gry (%d) przekazane modelowi") % len(found)
            self._new_answer()
            self._begin("chat")
        self.ask.ask(tr("Błędy z gry (%d):\n%s") % (len(found), text[:700]),
                     [(tr("Przekaż modelowi"), send), (tr("Zostaw"), lambda _: None)])
