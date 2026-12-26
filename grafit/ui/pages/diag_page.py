"""Diagnostics: programs on the graphics card, automatic hibernation, speed test and usage."""
import html
from datetime import date, timedelta

from PyQt6.QtCore import QProcess, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)

from ...system import diagnostics
from .. import theme
from .charts import ACCENT, Bar, _card, _label
from ..rows import SettingRow, Switch
from ...core.i18n import tr

TILES = (("answers", tr("Odpowiedzi"), 1), ("tokens", tr("Tokeny wygenerowane"), 1), ("seconds", tr("Minuty generowania"), 60),
         ("edits_ok", tr("Zmiany zatwierdzone"), 1), ("edits_no", tr("Zmiany odrzucone"), 1),
         ("checks_ok", tr("Testy udane"), 1), ("checks_fail", tr("Testy nieudane"), 1), ("hibernations", tr("Hibernacje"), 1))
CHART_DAYS = 14


class Days(QWidget):
    """One column per day, the newest on the right, with the day of month under it."""

    def __init__(self, values):
        super().__init__()
        self.values = [float(v) for v in values]
        self.setMinimumHeight(110)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n, top = len(self.values), max(self.values + [1.0])
        step, floor = self.width() / n, self.height() - 18
        today = date.today()
        for i, v in enumerate(self.values):
            x = i * step + step * 0.2
            h = max(2.0, (floor - 4) * v / top)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.c(ACCENT if v else "#303030")))
            p.drawRoundedRect(QRectF(x, floor - h, step * 0.6, h), 3, 3)
            p.setPen(QColor(theme.c("#8f8f8f")))
            p.drawText(QRectF(i * step, floor + 2, step, 16), Qt.AlignmentFlag.AlignCenter,
                       str((today - timedelta(days=n - 1 - i)).day))


class DiagnosticsPage(QDialog):
    """A QDialog only so it behaves like the other in-window pages (finished / Esc)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._smi = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(area)
        page = QWidget()
        area.setWidget(page)
        row = QHBoxLayout(page)
        row.setContentsMargins(0, 0, 0, 0)
        column = QWidget()
        column.setMaximumWidth(1120)
        row.addStretch(1)
        row.addWidget(column, 100)
        row.addStretch(1)
        v = QVBoxLayout(column)
        v.setContentsMargins(0, 0, 0, 12)
        v.setSpacing(10)

        head = QHBoxLayout()
        head.addWidget(_label(tr("Karta graficzna, hibernacja, pomiar profilu i statystyki.")))
        head.addStretch(1)
        self.btn_monitor = QPushButton("Monitor")
        self.btn_monitor.setToolTip(tr("Wykresy na żywo: model, procesor, pamięć, karta, dysk i sieć"))
        self.btn_monitor.clicked.connect(lambda _=False: win.pages.open_monitor())
        head.addWidget(self.btn_monitor)
        v.addLayout(head)

        top = QGridLayout()
        top.setSpacing(10)
        top.setColumnStretch(0, 1)
        top.setColumnStretch(1, 1)
        top.addWidget(self._programs(), 0, 0)
        top.addWidget(self._hibernation(), 0, 1)
        v.addLayout(top)
        v.addWidget(self._bench())
        v.addWidget(self._stats())
        v.addStretch(1)

        self.timer = QTimer(self, interval=5000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.finished.connect(lambda _: self.stop())
        self.refresh()

    def stop(self):
        self.timer.stop()
        p, self._smi = self._smi, None
        if p is not None:
            try:
                p.disconnect()
                p.kill()
                p.waitForFinished(500)
            except (RuntimeError, TypeError):
                pass

    # ---------- programs on the card
    def _programs(self):
        box, b, self.procs_head = _card(tr("Programy na karcie"))
        self.procs = QLabel(tr("Odczytuję…"))
        self.procs.setTextFormat(Qt.TextFormat.RichText)
        self.procs.setWordWrap(True)
        b.addWidget(self.procs)
        b.addStretch(1)
        self.vram = _label()
        self.vram_bar = Bar()
        b.addWidget(self.vram)
        b.addWidget(self.vram_bar)
        return box

    def refresh(self):
        if self._smi is not None:
            return
        p = QProcess(self)
        p.finished.connect(lambda *_: self._done(p))
        p.errorOccurred.connect(lambda err: self._failed(p, err))
        self._smi = p
        p.start("nvidia-smi", ["-q", "-x"])

    def _failed(self, p, err):
        if p is self._smi and err == QProcess.ProcessError.FailedToStart:
            self._smi = None
            p.deleteLater()
            self.show_processes("")

    def _done(self, p):
        if p is not self._smi:
            return
        self._smi = None
        out = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
        p.deleteLater()
        self.show_processes(out)

    def show_processes(self, xml: str):
        procs = diagnostics.parse_gpu_processes(xml)
        rows = "".join("<tr><td>%s</td><td align=right>%d MiB</td></tr>" % (html.escape(p["name"]), p["mib"])
                       for p in procs[:10])
        self.procs.setText('<table width="100%%" cellpadding="3">%s</table>' % rows if rows
                           else tr("Brak programów albo brak odczytu (nvidia-smi)."))
        self.procs_head.setText("%d" % len(procs) if procs else "")
        used, total = sum(p["mib"] for p in procs) / 1024, _card_memory(xml) / 1024
        self.vram.setText(tr("Zajęte przez programy: %.2f z %.2f GiB") % (used, total) if total else "")
        self.vram.setVisible(bool(total))
        self.vram_bar.setVisible(bool(total))
        self.vram_bar.set((used / total if total else 0, ACCENT))

    # ---------- automatic hibernation
    def _hibernation(self):
        box, b, _ = _card(tr("Automatyczna hibernacja"))
        cfg = self.win.cfg.data
        self.watch = QLineEdit(cfg.get("watch_programs", ""))
        self.watch.setPlaceholderText("Unity, blender")
        self.auto_sleep = Switch()
        self.auto_sleep.setChecked(bool(cfg.get("auto_hibernate")))
        self.auto_wake = Switch()
        self.auto_wake.setChecked(bool(cfg.get("auto_wake")))
        b.addWidget(SettingRow(tr("Obserwowane programy"), self.watch_box(),
                               tr("Nazwy plików po przecinku, jak na liście obok.")))
        b.addWidget(SettingRow(tr("Hibernuj przy ich starcie"), self.auto_sleep, tr("Model zwalnia VRAM dla programu.")))
        b.addWidget(SettingRow(tr("Wybudź po zamknięciu"), self.auto_wake, tr("Gdy wszystkie się zamkną.")))
        b.addStretch(1)
        self.watch.editingFinished.connect(self._save_watch)
        self.auto_sleep.toggled.connect(self._save_watch)
        self.auto_wake.toggled.connect(self._save_watch)
        return box

    def watch_box(self):
        """The field spans the card, so it goes under its title rather than beside it."""
        holder = QWidget()
        h = QHBoxLayout(holder)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.watch)
        return holder

    def _save_watch(self, *_):
        d = self.win.cfg.data
        d["watch_programs"] = self.watch.text().strip()
        d["auto_hibernate"] = self.auto_sleep.isChecked()
        d["auto_wake"] = self.auto_wake.isChecked()
        self.win.cfg.save()
        self.win.serving.apply_watch_settings()

    # ---------- speed test
    def _bench(self):
        box, b, _ = _card(tr("Pomiar profilu"))
        line = QHBoxLayout()
        line.addWidget(_label(tr("Krótki test na załadowanym modelu: ok. 500 tokenów promptu i 128 tokenów odpowiedzi."),
                              wrap=True), 1)
        self.bench_btn = QPushButton(tr("Zmierz profil"), objectName="primary")
        self.bench_btn.clicked.connect(self.win.serving.run_benchmark)
        line.addWidget(self.bench_btn)
        b.addLayout(line)
        self.bench_status = _label(wrap=True)
        b.addWidget(self.bench_status)
        self.bench_table = QLabel("")
        self.bench_table.setTextFormat(Qt.TextFormat.RichText)
        self.bench_table.setWordWrap(True)
        b.addWidget(self.bench_table)
        self.show_benchmarks()
        return box

    def show_benchmarks(self):
        rows = self.win.cfg.data.get("benchmarks", [])
        if not rows:
            self.bench_table.setText(tr("Brak pomiarów."))
            return
        heads = (tr("Profil"), tr("Kontekst"), "Prompt tok/s", tr("Odpowiedź tok/s"), tr("Pierwszy token"), "VRAM GB", tr("Data"))
        head = "".join("<td style='color:%s'>%s</td>" % (theme.c("#8f8f8f"), h) for h in heads)
        body = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in (
            html.escape(str(r["profile"])[:30]), r["ctx"] or "auto", "%.1f" % r["prompt_tps"], "%.1f" % r["gen_tps"],
            "%.2f s" % r["first_token_s"], r.get("vram") or "—", html.escape(str(r.get("date", "")))))
            for r in reversed(rows))
        self.bench_table.setText('<table width="100%%" cellpadding="4"><tr>%s</tr>%s</table>' % (head, body))

    # ---------- usage
    def _stats(self):
        box, b, _ = _card()
        line = QHBoxLayout()
        line.addWidget(_label(tr("Statystyki"), "rowtitle"))
        line.addStretch(1)
        self.periods = []
        for days in (7, 30):
            btn = QPushButton(tr("%d dni") % days, objectName="view", checkable=True)
            btn.clicked.connect(lambda _=False, d=days: self.set_period(d))
            line.addWidget(btn)
            self.periods.append((days, btn))
        b.addLayout(line)
        grid = QGridLayout()
        self.tiles = {}
        for i, (key, title, _scale) in enumerate(TILES):
            col = QVBoxLayout()
            col.addWidget(_label(title))
            value = _label("0", "bignum")
            col.addWidget(value)
            grid.addLayout(col, i // 4, i % 4)
            self.tiles[key] = value
        for i in range(4):
            grid.setColumnStretch(i, 1)
        b.addLayout(grid)
        b.addSpacing(8)
        b.addWidget(_label(tr("Tokeny, ostatnie %d dni") % CHART_DAYS))
        b.addWidget(Days(self.win.stats.series("tokens", CHART_DAYS)))
        self.set_period(7)
        return box

    def set_period(self, days: int):
        total = self.win.stats.total(days)
        for d, btn in self.periods:
            btn.setChecked(d == days)
        for key, _title, scale in TILES:
            self.tiles[key].setText("%.0f" % (total[key] / scale))


def _card_memory(xml: str) -> int:
    """Total memory of the first card in MiB, 0 when unknown."""
    try:
        text = xml.split("<fb_memory_usage>", 1)[1].split("<total>", 1)[1].split("</total>", 1)[0]
        return int(float(text.split()[0]))
    except (IndexError, ValueError):
        return 0
