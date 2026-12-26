"""The open project: opening it, the right panel, Git, Unity errors, play log."""
import time

from pathlib import Path

from ...workspace import docs
from .. import sidepanel
from ...workspace.project import Project, ToolError, is_unity
from ..pages.project_dialog import ProjectDialog
from ..overlay import Overlay
from ...chat.sessions import Session
from ...workspace.tools import ToolBox
from ..pages.git_page import GitPage
from ...workspace import playlog, unitycheck
from ...core.i18n import tr


class ProjectsMixin:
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
