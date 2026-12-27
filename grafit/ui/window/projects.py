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
from ...workspace import playlog, unitycheck, unityrun
from ...core.i18n import tr
from PyQt6.QtCore import QTimer
from .component import Component


class Projects(Component):
    def __init__(self, app):
        super().__init__(app)
        self.project = None
        self.toolbox = None
        self.helper_asked = False        # the Unity refresh script was offered
        self.play_seen = 0                   # how far Editor.log was read for Play mode errors
        self.unity_project = False
        self.unity_mark = None               # size of Editor.log before the model's first script change
        self.unity_since = 0.0
        self.unity_timer = QTimer(self.app, interval=3000)
        self.unity_timer.timeout.connect(self._unity_poll)

    # ---------- right panel
    def toggle_panel(self):
        self.app.cfg.data["right_panel"] = self.ui.changes.isHidden()
        self.app.cfg.save()
        self._sync_panel()
    def _sync_panel(self):
        """Shown when the user asked for it, by default whenever there is a project or a change."""
        wanted = self.app.cfg.data.get("right_panel")
        if wanted is None:
            wanted = bool(self.project or self.app.changes.edits)
        covered = self.app.pages.page is not None and not (isinstance(self.app.pages.page, Overlay) and self.app.pages.under is None)
        self.ui.changes.setVisible(not covered and bool(wanted or self.app.agent.awaiting))

    def show_preview(self, path):
        """Open the right panel on a picture the app has just made."""
        self.app.cfg.data["right_panel"] = True
        self._sync_panel()
        self.ui.changes.refresh_files()
        self.ui.changes.show_picture(path)

    # ---------- project
    def open_project_dialog(self):
        if self.app.switches.busy:
            return
        d = ProjectDialog(self.app.cfg, self.project, self.app)

        def done(result):
            if result and d.root:
                self.app.cfg.save()
                self.open_project(d.root, d.rules)
        self.app.pages.show_page(tr("Projekt"), d, done)
    def open_project(self, root, rules=None):
        if self.app.switches.busy:
            return
        try:
            proj = Project(root, rules)
        except (OSError, ValueError) as e:
            self.ui.lbl_stats.setText(tr("Projekt: %s") % e)
            return
        if rules is not None:
            proj.save_rules()
        self.app.chats._save_now()
        self.project = proj
        self.app.composer._clear_pictures()
        self.unity_project = is_unity(proj.root)
        self.play_seen = 0
        self.toolbox = ToolBox(proj)
        self.unity_timer.stop()
        self.unity_mark = None
        recent = [r for r in self.app.cfg.data.get("recent_projects", []) if r != str(proj.root)]
        self.app.cfg.data["recent_projects"] = ([str(proj.root)] + recent)[:8]
        self.app.cfg.data["last_project"] = str(proj.root)
        self.app.cfg.save()
        self.ui.btn_project.setText("  %s · %s" % (proj.name, proj.kind))
        self.app.pages.close_page()
        self.ui.ask.close_bar()
        self.app.offers.forget_answer()
        self.ui.btn_project.setToolTip("%s\n%s" % (proj.root, proj.kind))
        self.app.chats.session = self.app.chats.viewing = None
        self.app.chats._clear_edits()
        self.app.chats._refresh_sessions()
        self.app.chats._select_first_session()
        if proj.rules.get("docs"):
            made = docs.ensure(proj)
            existed = (proj.root / "API_SUMMARY.md").exists()
            if self._update_summary() and not existed:
                made.append("API_SUMMARY.md")
            if made:
                self.ui.lbl_stats.setText(tr("Utworzono w projekcie: ") + ", ".join(made))
        self.app.changes._refresh_tasks()
        self.ui.changes.show_tab(sidepanel.ROADMAP)
        self.app.chats._refresh_projects()
        self._sync_panel()
    def close_project(self):
        """Back to working without a project (after a run that started that way)."""
        if self.app.switches.busy or not self.project:
            return
        self.app.chats._save_now()
        self.project = self.toolbox = None
        self.unity_project, self.unity_mark = False, None
        self.unity_timer.stop()
        self.ui.btn_project.setText(tr("  Wybierz projekt"))
        self.ui.btn_project.setToolTip("")
        self.app.composer._clear_pictures()
        self.app.offers.forget_answer()
        self.app.chats.session = self.app.chats.viewing = None
        self.app.chats._clear_edits()
        self.app.chats._refresh_sessions()
        self.app.changes._refresh_tasks()
        self.app.chats._refresh_projects()
        self._sync_panel()
    def _update_summary(self) -> bool:
        if not (self.project and self.project.rules.get("docs")):
            return False
        try:
            self.toolbox.summary.write_file()
            return True
        except (OSError, UnicodeError, ToolError) as e:
            self.ui.lbl_stats.setText(tr("Nie zaktualizowano API_SUMMARY.md: %s") % e)
            return False

    # ---------- git
    def open_git(self):
        self.app.pages.show_page("Git", GitPage(self.app))

    # ---------- Unity compile errors after the model changed scripts
    def _unity_log(self) -> Path:
        return unitycheck.log_path(self.project.rules.get("log_path", ""), self.project.root)
    def _unity_changed(self, rel: str):
        if self.project and rel.endswith(".cs") and is_unity(self.project.root) and self.unity_mark is None:
            self.unity_mark = unitycheck.mark(self._unity_log())
    def _unity_wait(self):
        """Start watching once the model has finished its answer."""
        if self.unity_mark is None or not self.project:
            return
        unity = unitycheck.unity_folder(self.project.root)
        opened = bool(unity) and unityrun.editor_open(unity)
        if unity and not opened and unityrun.find_editor(unity) and not self.app.offers._commands():
            self.unity_mark = None                  # your own test or build command comes first, if set
            self.app.offers._offer_compile(unity)
            return
        self.unity_since = time.monotonic()
        self.unity_timer.start()
        self.ui.lbl_stats.setText(tr("Przełącz się na Unity, żeby skompilował. Grafit czyta Editor.log."))
        if opened:
            self._unity_refresh(unity)
    def _unity_refresh(self, unity):
        """Ask the open editor to compile; offer the script that listens, once."""
        helper = unity / unityrun.HELPER
        if helper.is_file():
            try:
                (unity / unityrun.FLAG).write_text("", encoding="utf-8")
                self.ui.lbl_stats.setText(tr("Unity kompiluje, Grafit czyta Editor.log."))
            except OSError:
                pass
        elif not self.helper_asked and unity.is_relative_to(self.project.root):
            self.helper_asked = True
            rel = self.project.rel(helper)

            def add(_):
                try:
                    edit = self.toolbox.execute("create_file", {"path": rel, "content": unityrun.HELPER_CODE})
                    self.toolbox.apply_edit(edit)
                except (ToolError, OSError) as e:
                    self.ui.lbl_stats.setText(tr("Nie dodano skryptu: %s") % e)
                    return
                self.app.changes._add_edit(edit)
                self.ui.lbl_stats.setText(tr("Dodano. Przełącz się na Unity ten jeden raz; potem skompiluje sam."))
            self.ui.ask.ask(tr("Dodać skrypt, dzięki któremu Unity kompiluje bez przełączania okna?\n") + rel,
                            [(tr("Dodaj skrypt"), add), (tr("Nie"), lambda _: None)])
    def _unity_poll(self):
        if self.unity_mark is None or not self.project or time.monotonic() - self.unity_since > 900:
            self.unity_timer.stop()
            self.unity_mark = None
            return
        if self.app.switches.busy or not self.ui.ask.isHidden():
            return                                     # another question is open: ask afterwards
        state, errors = unitycheck.since(self._unity_log(), self.unity_mark, self.project.root)
        if not state:
            return
        self.unity_timer.stop()
        self.unity_mark = None
        if state == "success":
            self.ui.lbl_stats.setText(tr("✓ Unity skompilował bez błędów"))
            return
        if not errors:
            self.ui.lbl_stats.setText(tr("✗ Unity nie skompilował projektu. Zajrzyj do konsoli Unity."))
            return
        text = "\n".join(errors)
        self.ui.lbl_stats.setText(tr("✗ Unity: błędy kompilacji: %d") % len(errors))

        def send(_):
            self.app.offers._send_errors(tr("kompilacja Unity"), "Unity script compilation", 1, text)
        self.ui.ask.ask(tr("Unity zgłosił błędy kompilacji (%d):\n%s") % (len(errors), text[:500]),
                     [(tr("Przekaż modelowi"), send), (tr("Zostaw"), lambda _: None)])
        self.app.offers._notify(tr("Unity zgłosił błędy kompilacji."))

    # ---------- errors of the last compilation and of the running game
    def play_errors(self):
        if self.app.switches.busy or not self.project:
            return
        log = self._unity_log()
        broken = unitycheck.current(log, self.project.root)     # while it does not compile, the game cannot run
        found, size = ([], self.play_seen) if broken else playlog.errors(log, self.play_seen)
        if broken:
            text, count = "\n".join(broken), len(broken)
            title, told = tr("Błędy kompilacji (%d):\n%s"), tr("Błędy kompilacji (%d) przekazane modelowi")
            prompt = "Unity does not compile the scripts. Its errors:\n```\n%s\n```\nFind the cause and fix it."
        elif found:
            text, count = playlog.text(found), len(found)
            title, told = tr("Błędy z gry (%d):\n%s"), tr("Błędy z gry (%d) przekazane modelowi")
            prompt = "The running game (Unity Play mode) logged these errors:\n```\n%s\n```\nFind the cause and fix it."
        else:
            self.ui.lbl_stats.setText(tr("Brak nowych błędów w %s") % log)
            return

        def send(_):
            if self.app.switches.busy:
                return
            if self.app.chats.session is None:
                self.app.chats.session = Session.new(self.app.switches._proj_key())
                self.app.chats._bind_session()
            self.play_seen = size
            self.app.chats.session.repair()
            self.app.chats.session.add_user(prompt % text)
            self.app.chats.session.messages[-1]["auto"] = told % count
            self.app.chats._new_answer()
            self.app.answers._begin("chat")
        self.ui.ask.ask(title % (count, text[:700]),
                        [(tr("Przekaż modelowi"), send), (tr("Zostaw"), lambda _: None)])
