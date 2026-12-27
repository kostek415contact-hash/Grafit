"""Things offered after an answer: tests, 3D props, UI preview (PCB designs go to boards.py)."""
import shutil
import time

from pathlib import Path

from ...modes import props, uimode
from ...workspace import isolate, unitycheck, unityrun
from ...workspace.project import ToolError, is_unity
from ...core.i18n import tr
from .common import MAX_FIX_ROUNDS
from ...workspace.runner import CommandRunner
from .component import Component


class Offers(Component):
    def __init__(self, app):
        super().__init__(app)
        self.run_changed = False     # code changed since the last test/build offer
        self.fix_rounds = 0
        self.auto_check = ""         # "test"/"build" if the user said not to ask again in this chat
        self.checking = None
        self.runner = CommandRunner(self.app)
        self.runner.finished.connect(self._check_done)
        self.design = ""             # PCB or UI file changed in this run
        self.prop_script = ""
        self.prop_allowed = set()    # prop scripts you agreed to run, in this chat
        self.prop_tries = {}         # failed runs of each one, for this request

    # ---------- tests and build (only with the user's consent)
    def forget_answer(self):
        """Another chat or project: nothing from the last answer is waiting to be offered."""
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self.prop_allowed, self.prop_tries = set(), {}

    def _commands(self) -> dict:
        saved = self.app.cfg.data["commands"].get(self.app.switches._proj_key(), {}) if self.app.projects.project else {}
        return {k: v for k, v in saved.items() if v}
    def _offer_check(self):
        cmds = self._commands()
        if not (self.run_changed and cmds):
            return
        if self.app.switches.runs_code and self.app.switches.isolated and isolate.sandbox_works():
            self._run_check("test" if "test" in cmds else "build")
            return
        if self.auto_check in cmds and self.app.switches.may_run_unasked:
            self._run_check(self.auto_check)
            return
        names = {"test": tr("Uruchom testy"), "build": tr("Uruchom build")}
        actions = [(names[k], lambda always, kind=k: self._run_check(kind, always)) for k in ("test", "build") if k in cmds]
        actions.append((tr("Pomiń"), lambda _: setattr(self, "run_changed", False)))
        text = tr("Kod się zmienił. Sprawdzić?\n") + "\n".join("%s: %s" % (k, v) for k, v in cmds.items())
        self.ui.ask.ask(text, actions, tr("Nie pytaj ponownie w tym czacie") if self.app.switches.may_run_unasked else "")
    def _run_check(self, kind, always=False):
        cmd = self._commands().get(kind)
        if not cmd or self.app.switches.busy:
            return
        if always and self.app.switches.may_run_unasked:
            self.auto_check = kind
        run = cmd
        if self.app.switches.isolated:
            run = isolate.wrap(cmd, self.app.switches._proj_key())
            if not run:
                self.ui.lbl_stats.setText(tr("Nie uruchomiono: poziom „Wysoki” wymaga działającego bwrap."))
                return
        self.run_changed, self.app.agent.loop.cancelled = False, False
        self.checking = (kind, cmd)
        self.ui.lbl_stats.setText(tr("Uruchamiam: %s") % cmd)
        self.runner.start(run, self.app.switches._proj_key())
        self.app.view._update_buttons()

    # ---------- compiling in a Unity that is closed (it runs the project's editor scripts, so you are asked)
    def _offer_compile(self, unity):
        if self.auto_check == "unity" and self.app.switches.may_run_unasked:
            self._compile_unity(unity)
            return
        text = tr("Skompilować projekt w Unity (w tle, bez okna)?\nUnity uruchomi przy tym skrypty edytora z projektu.")
        self.ui.ask.ask(text, [(tr("Skompiluj"), lambda always: self._compile_unity(unity, always)),
                               (tr("Pomiń"), lambda _: None)],
                        tr("Nie pytaj ponownie w tym czacie") if self.app.switches.may_run_unasked else "")
    def _compile_unity(self, unity, always=False):
        editor = unityrun.find_editor(unity)
        if not editor or self.app.switches.busy:
            return
        if self.app.switches.isolated:
            self.ui.lbl_stats.setText(tr("Unity nie działa w piaskownicy: wybierz poziom „Niski”."))
            return
        if always and self.app.switches.may_run_unasked:
            self.auto_check = "unity"
        log = unity / "Logs" / "grafit-compile.log"
        try:
            log.parent.mkdir(exist_ok=True)
            log.unlink(missing_ok=True)
        except OSError as e:
            self.ui.lbl_stats.setText(str(e))
            return
        self.run_changed, self.app.agent.loop.cancelled = False, False
        self.checking = ("unity", str(log))
        self.ui.lbl_stats.setText(tr("Unity kompiluje w tle…"))
        self.runner.start(unityrun.compile_command(editor, unity, log), self.app.switches._proj_key())
        self.app.view._update_buttons()

    # ---------- 3D props (model-written Blender script: one consent per prop, only in the sandbox)
    def rerun_prop(self, name: str):
        script = "%s/%s.py" % (props.SCRIPT_DIR, name)
        project = self.app.projects.project
        if not project or self.app.switches.busy or self.app.agent.awaiting:
            return
        if Path(name).name != name or not (project.root / script).is_file():
            self.ui.lbl_stats.setText(tr("Nie ma już skryptu tego propa: %s") % script)
            return
        self.prop_tries.pop(script, None)
        self.prop_script = script
        self._offer_prop()
    def _offer_prop(self):
        script = self.prop_script
        if not (self.app.projects.project and script):
            return
        blender = props.find_blender(self.app.cfg.data.get("blender", ""))
        if not blender:
            self.ui.lbl_stats.setText(tr("Skrypt zapisany, ale nie znaleziono Blendera: Ustawienia → Narzędzia."))
            return
        if blender == props.FLATPAK or not props.sandbox_works():
            self.ui.lbl_stats.setText(tr("Skryptu nie uruchomiono: potrzebny Blender spoza Flatpaka i bwrap "
                                         "(sudo dnf install blender bubblewrap)."))
            return
        agreed = script in self.prop_allowed and not self.app.switches.web_tainted
        if agreed or self.app.switches.runs_code:
            self._run_prop(script, blender, True)
            return
        fbx, _png = props.outputs(self.app.projects.project.root, script)
        safety = tr("W piaskownicy: bez sieci i bez dostępu do katalogu domowego. Do projektu trafią tylko FBX i podgląd.")
        safety += "\n" + tr("Jedna zgoda na ten prop: poprawki ruszą same, po %d nieudanych próbach zapytam.") % MAX_FIX_ROUNDS
        text = tr("Wygenerować prop w Blenderze?\nskrypt: %s\nwynik: %s%s\n%s") % (
            script, self.app.projects.project.rel(fbx), tr(" (nadpisze istniejący, kopia w .grafit)") if fbx.exists() else "", safety)

        def agree(_):
            self.prop_allowed.add(script)
            self._run_prop(script, blender, True)
        self.ui.ask.ask(text, [(tr("Generuj"), agree), (tr("Pomiń"), lambda _: setattr(self, "prop_script", ""))])
    def _run_prop(self, script, blender, sandbox):
        if self.app.switches.busy or not self.app.projects.project \
                or blender == props.FLATPAK or not (sandbox and props.sandbox_works()):
            return                                      # a model's script never runs without the sandbox
        self.prop_script = ""
        try:
            source = self.app.projects.project.resolve(script)
            fbx, png = props.outputs(self.app.projects.project.root, script)
            self.app.projects.project.ensure_kod()
            for out in (fbx, png):
                self.app.projects.project.resolve(str(out))        # refuses a link that leads out of the project
                out.parent.mkdir(parents=True, exist_ok=True)
            if fbx.exists():
                keep = self.app.projects.project.root / ".grafit" / "backups" / ("%d-%s" % (int(time.time() * 1000), fbx.name))
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(fbx, keep)
            png.unlink(missing_ok=True)
            staged = props.stage(self.app.projects.project.root, script)
        except (ToolError, OSError) as e:
            self.ui.lbl_stats.setText(tr("Nie można wygenerować propa: %s") % e)
            return
        self.app.agent.loop.cancelled = False
        self.checking = ("prop", script)
        self.ui.lbl_stats.setText(tr("Blender generuje %s…") % fbx.name)
        self.runner.start(props.command(blender, source, staged / fbx.name, staged / png.name, sandbox), self.app.switches._proj_key())
        self.app.view._update_buttons()
    def _prop_done(self, script, code, output):
        fbx, png = props.outputs(self.app.projects.project.root, script)
        report = props.report(output)
        staged = self.app.projects.project.root / ".grafit" / "stage" / Path(script).stem
        made = (staged / fbx.name).is_file() and not (staged / fbx.name).is_symlink()
        if self.app.agent.loop.cancelled:
            self.ui.lbl_stats.setText(tr("Przerwano generowanie propa."))
            return
        if code == 0 and report and made:
            try:
                props.publish(staged, fbx, png)
            except OSError as e:
                self.ui.lbl_stats.setText(tr("Nie można wygenerować propa: %s") % e)
                return
        shutil.rmtree(staged, ignore_errors=True)
        if code != 0 or not report or not made:
            self.ui.lbl_stats.setText(tr("✗ Blender: błąd (kod %d)") % code)
            self._prop_failed(script, code, output)
            return
        wrong = props.defects(output)
        if not wrong:
            self.prop_tries.pop(script, None)
        done = tr("Prop zapisany z błędami: %s\n%s") if wrong else tr("Prop gotowy: %s\n%s")
        self.app.chats.session.messages.append({"role": "note", "content": done % (self.app.projects.project.rel(fbx), report),
                                      "image": str(png) if png.exists() else ""})
        self.app.chats._save_now()
        self.ui.lbl_stats.setText(tr("✓ Prop zapisany: %s") % self.app.projects.project.rel(fbx))
        self.app.view.render()
        if wrong:                                       # the file is there to look at; the model fixes it
            self._prop_failed(script, 1, "The model was exported, but its check found:\n" + wrong)
            return
        if is_unity(self.app.projects.project.root) and fbx.parent.parent.name == "Assets":
            builder = self.app.projects.project.root / props.UNITY_SCRIPT
            old = builder.read_text(encoding="utf-8", errors="replace") if builder.is_file() else ""
            if old.startswith("// Created by Grafit") and old.replace("\r\n", "\n") != props.UNITY_BUILDER:
                self.ui.ask.ask(tr("Skrypt Unity od Grafita ma nowszą wersję (kolidery). Zaktualizować?\n") + props.UNITY_SCRIPT,
                                [(tr("Zaktualizuj"), lambda _: self._add_unity_builder(old)), (tr("Nie"), lambda _: None)])
            elif old:
                self.ui.lbl_stats.setText(self.ui.lbl_stats.text() + "  ·  Unity: Tools → Grafit → Build prefabs")
            else:
                self.ui.ask.ask(tr("Dodać do projektu skrypt edytora Unity, który z FBX robi prefaby?\n") + props.UNITY_SCRIPT,
                             [(tr("Dodaj skrypt"), lambda _: self._add_unity_builder()), (tr("Nie"), lambda _: None)])
    def _prop_failed(self, script, code, output):
        tries = self.prop_tries[script] = self.prop_tries.get(script, 0) + 1
        if tries < MAX_FIX_ROUNDS:
            self._send_errors("Blender", "blender " + script, code, output)
            return

        def again(_):
            self.prop_tries.pop(script, None)
            self._send_errors("Blender", "blender " + script, code, output)
        self.ui.ask.ask(tr("Po %d próbach skrypt nadal nie działa.\n") % tries + output[-600:],
                        [(tr("Próbuj dalej"), again), (tr("Zostaw"), lambda _: None)])
    def _add_unity_builder(self, old: str = ""):
        if self.app.switches.busy or not self.app.projects.project:
            return
        try:
            call = ("edit_file", {"path": props.UNITY_SCRIPT, "old_str": old, "new_str": props.UNITY_BUILDER}) if old \
                else ("create_file", {"path": props.UNITY_SCRIPT, "content": props.UNITY_BUILDER})
            edit = self.app.projects.toolbox.execute(*call)
            self.app.projects.toolbox.apply_edit(edit)
        except (ToolError, OSError) as e:
            self.ui.lbl_stats.setText(tr("Nie dodano skryptu: %s") % e)
            return
        self.app.changes._add_edit(edit)
        self.app.projects._update_summary()
        self.ui.lbl_stats.setText("Dodano. W Unity: Tools → Grafit → Build prefabs from Assets/Props.")

    # ---------- PCB and UI designs
    def _add_note(self, text: str, image: str = ""):
        self.app.chats.session.messages.append({"role": "note", "content": text, "image": image})
        self.app.chats._save_now()
        self.app.view.render()
    def _offer_design(self):
        rel, self.design = self.design, ""
        if not (self.app.projects.project and rel):
            return
        try:
            source = self.app.projects.project.resolve(rel)
            self.app.projects.project.ensure_kod()
        except (ToolError, OSError) as e:
            self.ui.lbl_stats.setText(str(e))
            return
        if rel.endswith(".json"):
            self.app.boards.build(rel, source)
            return
        if not uimode.engine_available():
            self.ui.lbl_stats.setText(tr("Makieta zapisana. Podgląd wymaga: ") + uimode.INSTALL_HINT)
            return
        png = self.app.projects.project.root / ".grafit" / "previews" / (source.stem + ".png")
        sandbox = props.sandbox_works()
        if sandbox:                     # no scripts, no network, read-only disk: safe to show at once
            self._run_ui(rel, source, png, True)
        else:
            self.ui.ask.ask(tr("Wyrenderować podgląd makiety %s?\nBrak piaskownicy (bwrap); JavaScript i treści z sieci "
                         "są wyłączone.") % rel,
                         [(tr("Pokaż"), lambda _: self._run_ui(rel, source, png, False)), (tr("Nie"), lambda _: None)])
    def _run_ui(self, rel, source, png, sandbox):
        if self.app.switches.busy:
            return
        try:
            self.app.projects.project.resolve(str(png))
            png.parent.mkdir(parents=True, exist_ok=True)
            png.unlink(missing_ok=True)
        except (ToolError, OSError) as e:
            self.ui.lbl_stats.setText(tr("Podgląd: %s") % e)
            return
        self.app.agent.loop.cancelled = False
        self.checking = ("ui", rel)
        self.ui.lbl_stats.setText(tr("Renderuję podgląd…"))
        self.runner.start(uimode.command(source, png, sandbox), self.app.switches._proj_key())
        self.app.view._update_buttons()
    def _ui_done(self, rel, code, output):
        png = self.app.projects.project.root / ".grafit" / "previews" / (Path(rel).stem + ".png")
        if self.app.agent.loop.cancelled:
            return
        if code == 0 and png.is_file():
            self._add_note(tr("Podgląd: %s") % rel, str(png))
            self.ui.lbl_stats.setText(tr("✓ Podgląd makiety gotowy"))
        else:
            self.ui.lbl_stats.setText(tr("Nie udało się wyrenderować podglądu: %s") % output.strip()[-200:])
    def _check_done(self, code, output):
        if not self.checking:
            return
        kind, cmd = self.checking
        self.checking = None
        if kind == "ui":
            self.app.view._update_buttons()
            self._ui_done(cmd, code, output)
            return
        if kind == "prop":
            self.app.view._update_buttons()
            self._prop_done(cmd, code, output)
            return
        label = tr("testy") if kind == "test" else "build"
        if kind == "unity":
            errors = unitycheck.all_errors(Path(cmd), self.app.projects.project.root) if code else []
            if code and not errors and not self.app.agent.loop.cancelled:
                self.app.view._update_buttons()
                self.ui.lbl_stats.setText(tr("Unity nie dokończył kompilacji. Szczegóły: %s") % cmd)
                return
            label, cmd, output = tr("kompilacja Unity"), "Unity script compilation", "\n".join(errors)
        self.app.view._update_buttons()
        self.app.changes._refresh_tasks()
        if self.app.agent.loop.cancelled:
            self.ui.lbl_stats.setText(tr("Przerwano: %s") % cmd)
            return
        self.app.stats.add(**{"checks_ok" if code == 0 else "checks_fail": 1})
        if code == 0:
            self.ui.lbl_stats.setText(tr("✓ %s: OK (%s)") % (label.capitalize(), cmd))
            return
        self.ui.lbl_stats.setText(tr("✗ %s: błąd (kod %d)") % (label.capitalize(), code))
        if self.fix_rounds >= MAX_FIX_ROUNDS:
            self.ui.ask.ask(tr("Po %d próbach %s nadal nie przechodzą.\n%s") % (MAX_FIX_ROUNDS, label, output[-600:]),
                         [(tr("Próbuj dalej"), lambda _: self._send_errors(label, cmd, code, output)),
                          (tr("Zostaw"), lambda _: None)])
            return
        self._send_errors(label, cmd, code, output)
    def _send_errors(self, label, cmd, code, output):
        if self.app.switches.busy or not self.app.chats.session:
            return
        self.fix_rounds += 1
        asked = next((m.get("display") or m["content"] for m in reversed(self.app.chats.session.messages)
                      if m["role"] == "user" and not m.get("auto")), "")
        self.app.chats.session.add_user(
            "This is not a new request. It is an automatic check of the work you just did, so continue that same task."
            "\nThe request was:\n%s\n\nThe command `%s` failed with exit code %d. End of its output:\n```\n%s\n```\n"
            "Find the cause and fix it. Change only what this report requires, keep everything that was right, and "
            "check that the result still does what was asked." % (asked[:1500], cmd, code, output.strip() or "(no output)"))
        self.app.chats.session.messages[-1]["auto"] = tr("%s nieudane (kod %d), wyjście przekazane modelowi") % (label, code)
        self.app.chats.session.messages[-1]["retry"] = True          # shown as part of the same answer
        self.app.chats.session.start_assistant()
        self.app.agent.loop.reset()
        self.app.chats._save_now()
        self.app.answers._begin("chat")

    # ---------- notifications
    def _notify(self, text):
        if self.app.view.tray and self.app.cfg.data.get("notify", True) and not self.app.isActiveWindow():
            self.app.view.tray.message(text)
