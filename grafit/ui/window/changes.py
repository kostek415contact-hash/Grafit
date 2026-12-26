"""Reviewing the file changes: apply, reject, undo, the task list."""
import html

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QListWidgetItem

from ...modes.pcb import design as pcb
from ...modes import props, uimode
from ...workspace import tasks
from .. import sidepanel
from ...workspace.project import ToolError
from .. import theme
from ...workspace.tools import PendingEdit
from ...workspace import restore
from ..highlight import diff_line, lang_of
from ...core.i18n import tr
from .common import EDIT_STATUS


class ChangesMixin:
    def _decide(self, approve: bool, note: str = "", ui: str = ""):
        call, edit = self.awaiting
        if approve:
            try:
                self.toolbox.apply_edit(edit)
                try:
                    restore.record(self.project, self.restore_id, self.session.title, edit.rel,
                                   edit.old_raw, edit.new_raw)
                except OSError as e:
                    self.lbl_stats.setText(tr("Nie zapisano punktu przywracania: %s") % e)
                self._update_summary()
                if not edit.auto:
                    self.stats.add(edits_ok=1)
                if edit.rel.startswith(props.SCRIPT_DIR + "/") and edit.rel.endswith(".py"):
                    self.prop_script = edit.rel
                elif (edit.rel.startswith(pcb.DESIGN_DIR + "/") and edit.rel.endswith(".json")) or \
                        (edit.rel.startswith(uimode.DESIGN_DIR + "/") and edit.rel.endswith(".html")):
                    self.design = edit.rel
                elif not edit.rel.lower().endswith(".md") and edit.rel != props.UNITY_SCRIPT:
                    self.run_changed = True
                    self._unity_changed(edit.rel)
                self._tool_result(call, "Edit applied to %s." % edit.rel, tr("zapisano") if edit.auto else tr("zatwierdzono"))
                self._refresh_tasks()
            except (ToolError, OSError) as e:
                edit.status = "failed"
                edit.note = str(e)
                self._tool_result(call, "Error: %s" % e, tr("błąd: %s") % str(e)[:60])
        else:
            edit.status = "rejected"
            if not self.loop.cancelled:
                self.stats.add(edits_no=1)
            self._tool_result(call, "The user rejected this edit. %s" % note, ui or tr("odrzucono"))
        self.awaiting = None
        self._refresh_edit_list()
        self._save_now()
        self._next_tool()
        self._update_buttons()

    # ---------- changes panel
    def _add_edit(self, e: PendingEdit):
        e.task = self.task_no
        self.edits.append(e)
        self.changes.show_tab(sidepanel.CHANGES)
        self.changes.setVisible(True)
        self._refresh_edit_list(select=e)

    def _refresh_edit_list(self, select=None):
        cur = select or self._selected_edit()
        self.edit_list.blockSignals(True)
        self.edit_list.clear()
        for e in reversed(self.edits):
            it = QListWidgetItem("%s  %s" % (EDIT_STATUS[e.status], e.rel))
            self.edit_list.addItem(it)
            if e is cur:
                self.edit_list.setCurrentItem(it)
        self.edit_list.blockSignals(False)
        self._show_edit(self.edit_list.currentRow())

    def _selected_edit(self):
        i = self.edit_list.currentRow()
        if i < 0 or i >= len(self.edits):
            return None
        return self.edits[len(self.edits) - 1 - i]

    def _show_edit(self, _row):
        e = self._selected_edit()
        if not e:
            self.diff.clear()
        else:
            lang = lang_of(e.rel)
            out = [diff_line(line, lang) for line in e.diff.splitlines()]
            note = '<p style="color:%s">%s</p>' % (theme.c("#e3c58a"), html.escape(e.note)) if e.note else ""
            self.diff.setHtml(note + '<pre style="font-family:monospace;font-size:12px">%s</pre>' % "\n".join(out))
        self._update_edit_buttons()

    def _update_edit_buttons(self):
        e = self._selected_edit()
        waiting = bool(self.awaiting and e is self.awaiting[1])
        self.btn_ok.setEnabled(waiting)
        self.btn_no.setEnabled(waiting)
        self.btn_undo.setEnabled(bool(e and e.status == "applied" and not self.busy))
        self.btn_undo_task.setEnabled(bool(self._last_task_edits() and not self.busy))

    def approve_edit(self):
        if self.awaiting and self._selected_edit() is self.awaiting[1]:
            self._decide(True)

    def reject_edit(self):
        if self.awaiting and self._selected_edit() is self.awaiting[1]:
            self._decide(False)

    def _last_task_edits(self) -> list:
        applied = [e for e in self.edits if e.status == "applied"]
        return [e for e in applied if e.task == applied[-1].task] if applied else []

    def undo_task(self):
        edits = self._last_task_edits()
        if not edits or self.busy:
            return
        failed = []
        for e in reversed(edits):             # newest first, so each file matches what the edit left
            try:
                self.toolbox.undo_edit(e)
            except (ToolError, OSError) as ex:
                e.note = str(ex)
                failed.append(e.rel)
        self._update_summary()
        self._refresh_tasks()
        self.run_changed = False
        self.ask.close_bar()
        self.lbl_stats.setText(tr("Cofnięto zadanie (%d zmian).") % len(edits) if not failed else
                               tr("Cofnięto częściowo, pominięte (zmienione później): %s") % ", ".join(sorted(set(failed))))
        self._refresh_edit_list()

    def undo_edit(self):
        e = self._selected_edit()
        if not e or e.status != "applied" or self.busy:
            return
        try:
            self.toolbox.undo_edit(e)
            self._update_summary()
            self._refresh_tasks()
            self.lbl_stats.setText(tr("Cofnięto zmianę w %s.") % e.rel)
        except (ToolError, OSError) as ex:
            e.note = str(ex)
            self.lbl_stats.setText(str(ex))
        self._refresh_edit_list()

    # ---------- task list
    def _refresh_tasks(self):
        found = []
        if self.project:
            try:
                p = self.project.resolve("ROADMAP.md")
                if p.is_file():
                    found = tasks.parse(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, ToolError):
                pass
        self.tasks.set_tasks(found)
        self.changes.set_project(self.project.root if self.project else None)

    def _task_toggled(self, line, done):
        if not self.busy:
            try:
                self.toolbox.apply_edit(self.toolbox.roadmap_edit(lambda t: tasks.set_done(t, line, done)))
            except (ToolError, OSError, UnicodeError) as e:
                self.lbl_stats.setText(tr("Nie zapisano zadania: %s") % e)
        QTimer.singleShot(0, self._refresh_tasks)     # not while the list is emitting
