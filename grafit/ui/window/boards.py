"""PCB designs: the netlist and schematic, the draft board in the background, its pictures and KiCad's checks."""
import json
import shutil
import time

from PyQt6.QtCore import QProcess, QTimer

from ...core.i18n import tr
from ...modes.pcb import blocks
from ...modes.pcb import design as pcb
from ...modes.pcb import drawings
from ...workspace.project import ToolError
from ..hubparts import background
from .common import MAX_FIX_ROUNDS
from .component import Component

SHOWN = 15          # lines of a KiCad report put into the chat


class Boards(Component):
    def __init__(self, app):
        super().__init__(app)
        self.pending = 0                 # boards and pictures being made in the background

    def build(self, rel, source):
        """Only parses data, so it runs without asking."""
        out = self.app.projects.project.root / "pcb" / source.stem
        try:
            self.app.projects.project.resolve(str(out))
            errors, warnings, files = pcb.build(source, out)
        except (ToolError, OSError) as e:
            self.ui.lbl_stats.setText("PCB: %s" % e)
            return
        if errors:
            self.ui.lbl_stats.setText(tr("✗ PCB: %d błędów w projekcie") % len(errors))
            if self.app.offers.fix_rounds < MAX_FIX_ROUNDS:
                self.app.offers._send_errors("PCB", "PCB check of " + rel, 1, "\n".join(errors[:30]))
            else:
                self.app.offers._add_note(tr("**Projekt PCB nadal ma błędy:**\n")
                                          + "\n".join("- " + e for e in errors[:15]))
            return
        note = tr("⚠ **PCB to wersja niedopracowana: mogą być błędy.** Przed zamówieniem sprawdź płytkę w KiCad.\n\n")
        note += tr("**Netlista gotowa:** `%s`") % files[0]
        note += "\n" + ", ".join(f.name for f in files)
        if warnings:
            note += tr("\n**Ostrzeżenia:**\n") + "\n".join("- " + w for w in warnings[:15])
        self.app.offers._add_note(note)
        self.ui.lbl_stats.setText(tr("Układam płytkę i prowadzę ścieżki…"))
        self.make_board(rel, source, out)

    def make_board(self, rel, source, out):
        """The draft board is made in the background with KiCad's own Python."""
        target = out / (source.stem + ".kicad_pcb")
        try:
            self.app.projects.project.resolve(str(target))
            if target.is_file():                          # you may have moved things in KiCad: keep a copy
                folder = self.app.projects.project.ensure_kod() / "backups" / "pcb"
                folder.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, folder / ("%d-%s" % (int(time.time() * 1000), target.name)))
        except (ToolError, OSError) as e:
            self.ui.lbl_stats.setText("PCB: %s" % e)
            return
        jar = self.app.cfg.data.get("freerouting", "")
        self._when_back(lambda: pcb.board(source, target, freerouting=jar),
                        lambda found, error: self.board_ready(rel, target, found or {"error": error}))

    def _when_back(self, work, then):
        """Run work in the background; hand the result over when its chat is still open and nothing is answering."""
        sid = self.app.chats.session.id

        def done(result, error):
            if not self.app.chats.session or self.app.chats.session.id != sid:
                self.pending -= 1
                return
            if self.app.switches.busy:                                 # not into the middle of an answer
                QTimer.singleShot(1000, lambda: done(result, error))
                return
            try:
                then(result, error)
            finally:
                self.pending -= 1
        self.pending += 1
        background(self.app, done, work)

    def board_ready(self, rel, target, found: dict):
        if found.get("error"):
            why = (tr("nie znalazłem KiCad z modułem pcbnew (sudo dnf install kicad)")
                   if found["error"] == "no pcbnew" else found["error"])
            self.app.offers._add_note(tr("**Płytki nie zrobiłem:** %s\n\nNetlistę wczytasz w **edytorze PCB**: "
                                         "Plik → Importuj → Netlista…") % why)
            self.ui.lbl_stats.setText(tr("✗ PCB: bez płytki"))
        else:
            self.app.offers._add_note(self._board_note(target, found))
            self.ui.lbl_stats.setText(tr("✓ Płytka gotowa"))
        previews = self.app.projects.project.root / ".grafit" / "previews"
        try:
            self.app.projects.project.ensure_kod()
            self.app.projects.project.resolve(str(previews))
        except (ToolError, OSError) as e:
            self.ui.lbl_stats.setText("PCB: %s" % e)
            return
        self._when_back(lambda: drawings.after_board(target.parent, previews, target.stem),
                        lambda checked, error: self.checked(rel, target, checked))

    def _board_note(self, target, found: dict) -> str:
        note = tr("**Płytka (szkic):** `%s`\n%.1f × %.1f mm") % ((target,) + tuple(found["size"]))
        if found.get("mains"):
            note += tr("\nSą sieci 230 V, więc części tylko rozłożyłem. Ścieżki poprowadź sam.")
        elif found["unrouted"]:
            note += tr("\nTych połączeń nie udało się poprowadzić, dokończ w KiCad (klawisz X): %s") % \
                ", ".join(found["unrouted"][:20])
        else:
            note += tr("\nWszystkie połączenia poprowadzone (dwie warstwy).")
        if found.get("router") == "freerouting":
            note += tr("\nŚcieżki poprowadził Freerouting.")
        elif found.get("freerouting_error"):
            note += tr("\nFreerouting się nie udał (%s), zostały ścieżki Grafita.") % found["freerouting_error"]
        if found.get("thin"):
            note += tr("\nTe ścieżki do złączy śrubowych są miejscami wąskie, sprawdź, czy wytrzymają prąd: %s") % \
                ", ".join(found["thin"][:20])
        if found.get("relays") and not found.get("mains"):
            note += tr("\nTa płytka nie jest do 230 V: nie ma odstępów wymaganych dla napięcia sieciowego.")
        note += tr("\nRozmieszczenie jest proste: sprawdź je przed zamówieniem.")
        return note

    def checked(self, rel, target, result: dict | None):
        """Show the pictures, report ERC and DRC, give schematic errors back to the model."""
        if not result:
            return
        if result["pictures"]:
            self.app.projects.show_preview(result["pictures"][0])
        parts = []
        for kind, name in (("erc", "ERC"), ("drc", "DRC")):
            rows = result[kind]
            if rows is None:
                continue
            errors = [m for s, m in rows if s == "error"]
            parts.append(tr("**%s:** błędy: %d, ostrzeżenia: %d") % (name, len(errors), len(rows) - len(errors)))
            parts += ["- " + m for m in errors[:SHOWN]]
        if result["why"]:
            parts.append(tr("Nie sprawdziłem w KiCad: %s") % result["why"])
        if parts:
            self.app.offers._add_note("\n".join(parts))
        # only the schematic follows from the design; the layout behind DRC is Grafit's, the model cannot fix it
        wrong = self._fixable(rel, [m for s, m in result["erc"] or [] if s == "error"])
        if wrong and self.app.offers.fix_rounds < MAX_FIX_ROUNDS:
            self.app.offers._send_errors("ERC", "KiCad ERC of the schematic generated from " + rel, 1,
                                         "\n".join(wrong[:30]))
            return
        self._offer_editor(target)

    def _fixable(self, rel, errors: list) -> list:
        try:
            design = json.loads((self.app.projects.project.root / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return errors
        return blocks.fixable(errors, design)

    def _offer_editor(self, target):
        editor = shutil.which("pcbnew")
        if editor and target.is_file():
            self.ui.ask.ask(tr("Otworzyć płytkę w KiCad?"),
                            [(tr("Otwórz"), lambda _: QProcess.startDetached(editor, [str(target)])),
                             (tr("Nie"), lambda _: None)])
