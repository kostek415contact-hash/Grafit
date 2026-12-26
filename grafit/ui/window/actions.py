"""Things offered after an answer: tests, 3D props, PCB, UI preview."""
import shutil
import time

from pathlib import Path
from PyQt6.QtCore import QProcess, QTimer

from ...modes.pcb import design as pcb
from ...modes import props, uimode
from ...workspace.project import ToolError, is_unity
from ..hubparts import background
from ...core.i18n import tr
from .common import MAX_FIX_ROUNDS


class ActionsMixin:
    # ---------- tests and build (only with the user's consent)
    def _commands(self) -> dict:
        saved = self.cfg.data["commands"].get(self._proj_key(), {}) if self.project else {}
        return {k: v for k, v in saved.items() if v}

    def _offer_check(self):
        cmds = self._commands()
        if not (self.run_changed and cmds):
            return
        if self.auto_check in cmds and self.may_run_unasked:
            self._run_check(self.auto_check)
            return
        names = {"test": tr("Uruchom testy"), "build": tr("Uruchom build")}
        actions = [(names[k], lambda always, kind=k: self._run_check(kind, always)) for k in ("test", "build") if k in cmds]
        actions.append((tr("Pomiń"), lambda _: setattr(self, "run_changed", False)))
        text = tr("Kod się zmienił. Sprawdzić?\n") + "\n".join("%s: %s" % (k, v) for k, v in cmds.items())
        self.ask.ask(text, actions, tr("Nie pytaj ponownie w tym czacie") if self.may_run_unasked else "")

    def _run_check(self, kind, always=False):
        cmd = self._commands().get(kind)
        if not cmd or self.busy:
            return
        if always and self.may_run_unasked:
            self.auto_check = kind
        self.run_changed, self.loop.cancelled = False, False
        self.checking = (kind, cmd)
        self.lbl_stats.setText(tr("Uruchamiam: %s") % cmd)
        self.runner.start(cmd, self._proj_key())
        self._update_buttons()

    # ---------- 3D props (model-written Blender script: always ask)
    def _offer_prop(self):
        script = self.prop_script
        if not (self.project and script):
            return
        blender = props.find_blender(self.cfg.data.get("blender", ""))
        if not blender:
            self.lbl_stats.setText(tr("Skrypt zapisany, ale nie znaleziono Blendera: Ustawienia → Narzędzia."))
            return
        sandbox = props.sandbox_works()
        fbx, _png = props.outputs(self.project.root, script)
        if blender == props.FLATPAK:
            safety = tr("Blender z Flatpaka: bez sieci, ale ma dostęp do Twoich plików. Przeczytaj skrypt.")
        elif sandbox:
            safety = tr("W piaskownicy: bez sieci, zapis tylko do folderu propów i podglądu.")
        else:
            safety = tr("UWAGA: brak piaskownicy (bwrap). Skrypt ma pełny dostęp do plików, przeczytaj go przed uruchomieniem.")
        text = tr("Wygenerować prop w Blenderze?\nskrypt: %s\nwynik: %s%s\n%s") % (
            script, self.project.rel(fbx), tr(" (nadpisze istniejący, kopia w .grafit)") if fbx.exists() else "", safety)
        self.ask.ask(text, [(tr("Generuj"), lambda _: self._run_prop(script, blender, sandbox)),
                            (tr("Pomiń"), lambda _: setattr(self, "prop_script", ""))])

    def _run_prop(self, script, blender, sandbox):
        if self.busy or not self.project:
            return
        self.prop_script = ""
        try:
            source = self.project.resolve(script)
            fbx, png = props.outputs(self.project.root, script)
            self.project.ensure_kod()
            for out in (fbx, png):
                self.project.resolve(str(out))        # refuses a link that leads out of the project
                out.parent.mkdir(parents=True, exist_ok=True)
            if fbx.exists():
                keep = self.project.root / ".grafit" / "backups" / ("%d-%s" % (int(time.time() * 1000), fbx.name))
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(fbx, keep)
            png.unlink(missing_ok=True)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(tr("Nie można wygenerować propa: %s") % e)
            return
        self.loop.cancelled = False
        self.checking = ("prop", script)
        self.lbl_stats.setText(tr("Blender generuje %s…") % fbx.name)
        self.runner.start(props.command(blender, source, fbx, png, sandbox), self._proj_key())
        self._update_buttons()

    def _prop_done(self, script, code, output):
        fbx, png = props.outputs(self.project.root, script)
        report = props.report(output)
        if self.loop.cancelled:
            self.lbl_stats.setText(tr("Przerwano generowanie propa."))
            return
        if code != 0 or not report or not fbx.exists():
            self.lbl_stats.setText(tr("✗ Blender: błąd (kod %d)") % code)
            if self.fix_rounds < MAX_FIX_ROUNDS:
                self._send_errors("Blender", "blender " + script, code, output)
            else:
                self.ask.ask(tr("Skrypt nadal nie działa.\n") + output[-600:], [(tr("Zamknij"), lambda _: None)])
            return
        self.session.messages.append({"role": "note", "content": tr("Prop gotowy: %s\n%s") % (self.project.rel(fbx), report),
                                      "image": str(png) if png.exists() else ""})
        self._save_now()
        self.lbl_stats.setText(tr("✓ Prop zapisany: %s") % self.project.rel(fbx))
        self.render()
        if is_unity(self.project.root) and fbx.parent.parent.name == "Assets":
            if (self.project.root / props.UNITY_SCRIPT).exists():
                self.lbl_stats.setText(self.lbl_stats.text() + "  ·  Unity: Tools → Grafit → Build prefabs")
            else:
                self.ask.ask(tr("Dodać do projektu skrypt edytora Unity, który z FBX robi prefaby?\n") + props.UNITY_SCRIPT,
                             [(tr("Dodaj skrypt"), lambda _: self._add_unity_builder()), (tr("Nie"), lambda _: None)])

    def _add_unity_builder(self):
        if self.busy or not self.project:
            return
        try:
            edit = self.toolbox.execute("create_file", {"path": props.UNITY_SCRIPT, "content": props.UNITY_BUILDER})
            self.toolbox.apply_edit(edit)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(tr("Nie dodano skryptu: %s") % e)
            return
        self._add_edit(edit)
        self._update_summary()
        self.lbl_stats.setText("Dodano. W Unity: Tools → Grafit → Build prefabs from Assets/Props.")

    # ---------- PCB and UI designs
    def _add_note(self, text: str, image: str = ""):
        self.session.messages.append({"role": "note", "content": text, "image": image})
        self._save_now()
        self.render()

    def _offer_design(self):
        rel, self.design = self.design, ""
        if not (self.project and rel):
            return
        try:
            source = self.project.resolve(rel)
            self.project.ensure_kod()
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(str(e))
            return
        if rel.endswith(".json"):
            self._build_pcb(rel, source)
            return
        if not uimode.engine_available():
            self.lbl_stats.setText(tr("Makieta zapisana. Podgląd wymaga: ") + uimode.INSTALL_HINT)
            return
        png = self.project.root / ".grafit" / "previews" / (source.stem + ".png")
        sandbox = props.sandbox_works()
        if sandbox:                     # no scripts, no network, read-only disk: safe to show at once
            self._run_ui(rel, source, png, True)
        else:
            self.ask.ask(tr("Wyrenderować podgląd makiety %s?\nBrak piaskownicy (bwrap); JavaScript i treści z sieci "
                         "są wyłączone.") % rel,
                         [(tr("Pokaż"), lambda _: self._run_ui(rel, source, png, False)), (tr("Nie"), lambda _: None)])

    def _build_pcb(self, rel, source):
        """Only parses data, so it runs without asking."""
        out = self.project.root / "pcb" / source.stem
        try:
            self.project.resolve(str(out))
            errors, warnings, files = pcb.build(source, out)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText("PCB: %s" % e)
            return
        if errors:
            self.lbl_stats.setText(tr("✗ PCB: %d błędów w projekcie") % len(errors))
            if self.fix_rounds < MAX_FIX_ROUNDS:
                self._send_errors("PCB", "PCB check of " + rel, 1, "\n".join(errors[:30]))
            else:
                self._add_note(tr("**Projekt PCB nadal ma błędy:**\n") + "\n".join("- " + e for e in errors[:15]))
            return
        note = tr("**Netlista gotowa:** `%s`") % files[0]
        note += "\n" + ", ".join(f.name for f in files)
        if warnings:
            note += tr("\n**Ostrzeżenia:**\n") + "\n".join("- " + w for w in warnings[:15])
        self._add_note(note)
        self.lbl_stats.setText(tr("Układam płytkę i prowadzę ścieżki…"))
        self._make_board(source, out)

    def _make_board(self, source, out):
        """The draft board is made in the background with KiCad's own Python."""
        sid, target = self.session.id, out / (source.stem + ".kicad_pcb")
        try:
            self.project.resolve(str(target))
            if target.is_file():                          # you may have moved things in KiCad: keep a copy
                folder = self.project.ensure_kod() / "backups" / "pcb"
                folder.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, folder / ("%d-%s" % (int(time.time() * 1000), target.name)))
        except (ToolError, OSError) as e:
            self.lbl_stats.setText("PCB: %s" % e)
            return

        def done(result, error):
            if not self.session or self.session.id != sid:
                return
            if self.busy:                                 # not into the middle of an answer
                QTimer.singleShot(1000, lambda: done(result, error))
                return
            self._board_ready(target, result or {"error": error})
        background(self, done, pcb.board, source, target)

    def _board_ready(self, target, found: dict):
        if found.get("error"):
            why = (tr("nie znalazłem KiCad z modułem pcbnew (sudo dnf install kicad)")
                   if found["error"] == "no pcbnew" else found["error"])
            self._add_note(tr("**Płytki nie zrobiłem:** %s\n\nNetlistę wczytasz w **edytorze PCB**: "
                              "Plik → Importuj → Netlista…") % why)
            self.lbl_stats.setText(tr("✗ PCB: bez płytki"))
            return
        note = tr("**Płytka (szkic):** `%s`\n%.1f × %.1f mm") % ((target,) + tuple(found["size"]))
        if found.get("mains"):
            note += tr("\nSą sieci 230 V, więc części tylko rozłożyłem. Ścieżki poprowadź sam.")
        elif found["unrouted"]:
            note += tr("\nTych połączeń nie udało się poprowadzić, dokończ w KiCad (klawisz X): %s") % \
                ", ".join(found["unrouted"][:20])
        else:
            note += tr("\nWszystkie połączenia poprowadzone (dwie warstwy).")
        if found.get("thin"):
            note += tr("\nTe ścieżki do złączy śrubowych są miejscami wąskie, sprawdź, czy wytrzymają prąd: %s") % \
                ", ".join(found["thin"][:20])
        if found.get("relays") and not found.get("mains"):
            note += tr("\nTa płytka nie jest do 230 V: nie ma odstępów wymaganych dla napięcia sieciowego.")
        note += tr("\nRozmieszczenie jest proste: sprawdź je i uruchom kontrolę DRC przed zamówieniem.")
        self._add_note(note)
        self.lbl_stats.setText(tr("✓ Płytka gotowa"))
        editor = shutil.which("pcbnew")
        if editor:
            self.ask.ask(tr("Otworzyć płytkę w KiCad?"),
                         [(tr("Otwórz"), lambda _: QProcess.startDetached(editor, [str(target)])),
                          (tr("Nie"), lambda _: None)])

    def _run_ui(self, rel, source, png, sandbox):
        if self.busy:
            return
        try:
            self.project.resolve(str(png))
            png.parent.mkdir(parents=True, exist_ok=True)
            png.unlink(missing_ok=True)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(tr("Podgląd: %s") % e)
            return
        self.loop.cancelled = False
        self.checking = ("ui", rel)
        self.lbl_stats.setText(tr("Renderuję podgląd…"))
        self.runner.start(uimode.command(source, png, sandbox), self._proj_key())
        self._update_buttons()

    def _ui_done(self, rel, code, output):
        png = self.project.root / ".grafit" / "previews" / (Path(rel).stem + ".png")
        if self.loop.cancelled:
            return
        if code == 0 and png.is_file():
            self._add_note(tr("Podgląd: %s") % rel, str(png))
            self.lbl_stats.setText(tr("✓ Podgląd makiety gotowy"))
        else:
            self.lbl_stats.setText(tr("Nie udało się wyrenderować podglądu: %s") % output.strip()[-200:])

    def _check_done(self, code, output):
        if not self.checking:
            return
        kind, cmd = self.checking
        self.checking = None
        if kind == "ui":
            self._update_buttons()
            self._ui_done(cmd, code, output)
            return
        if kind == "prop":
            self._update_buttons()
            self._prop_done(cmd, code, output)
            return
        label = tr("testy") if kind == "test" else "build"
        self._update_buttons()
        self._refresh_tasks()
        if self.loop.cancelled:
            self.lbl_stats.setText(tr("Przerwano: %s") % cmd)
            return
        self.stats.add(**{"checks_ok" if code == 0 else "checks_fail": 1})
        if code == 0:
            self.lbl_stats.setText(tr("✓ %s: OK (%s)") % (label.capitalize(), cmd))
            return
        self.lbl_stats.setText(tr("✗ %s: błąd (kod %d)") % (label.capitalize(), code))
        if self.fix_rounds >= MAX_FIX_ROUNDS:
            self.ask.ask(tr("Po %d próbach %s nadal nie przechodzą.\n%s") % (MAX_FIX_ROUNDS, label, output[-600:]),
                         [(tr("Próbuj dalej"), lambda _: self._send_errors(label, cmd, code, output)),
                          (tr("Zostaw"), lambda _: None)])
            return
        self._send_errors(label, cmd, code, output)

    def _send_errors(self, label, cmd, code, output):
        if self.busy or not self.session:
            return
        self.fix_rounds += 1
        self.session.add_user("The command `%s` failed with exit code %d. End of its output:\n```\n%s\n```\n"
                              "Find the cause and fix it." % (cmd, code, output.strip() or "(no output)"))
        self.session.messages[-1]["auto"] = tr("%s nieudane (kod %d), wyjście przekazane modelowi") % (label, code)
        self.session.start_assistant()
        self.loop.reset()
        self._save_now()
        self._begin("chat")

    # ---------- notifications
    def _notify(self, text):
        if self.tray and self.cfg.data.get("notify", True) and not self.isActiveWindow():
            self.tray.message(text)
