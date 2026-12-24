"""Diagnostics view: live system charts, GPU programs, speed test and usage statistics."""
from PyQt6.QtCore import QPointF, QTimer, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QCheckBox, QDialog, QFormLayout, QGridLayout, QLabel, QLineEdit,
                             QPushButton, QVBoxLayout, QWidget)

from . import diagnostics
from .sysinfo import ram_gb
from .widgets import Sections


class Spark(QWidget):
    """Tiny line chart of the last values."""

    def __init__(self, maximum=100.0, keep=120):
        super().__init__()
        self.maximum, self.keep, self.values = maximum, keep, []
        self.setMinimumHeight(64)

    def push(self, v):
        self.values = (self.values + [float(v)])[-self.keep:]
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#222222"))
        if len(self.values) < 2 or self.maximum <= 0:
            return
        w, h = self.width(), self.height() - 4
        path = QPainterPath()
        for i, v in enumerate(self.values):
            pt = QPointF(w * (self.keep - len(self.values) + i) / (self.keep - 1),
                         2 + h * (1 - min(v / self.maximum, 1.0)))
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
        p.setPen(QPen(QColor("#6f8fb0"), 2))
        p.drawPath(path)


class DiagnosticsPage(QDialog):
    """A QDialog only so it behaves like the other in-window pages (finished / Esc)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.cpu = diagnostics.CpuMeter()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.sections = Sections()
        lay.addWidget(self.sections)
        self._system()
        self._gpu()
        self._bench()
        self._stats()
        self.timer = QTimer(self, interval=1500)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.ticks = 0
        self.finished.connect(lambda _: self.timer.stop())
        self.refresh()

    # ---------- system
    def _system(self):
        page = QWidget()
        g = QGridLayout(page)
        g.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.charts = {}
        ram = ram_gb()
        gpu = diagnostics.gpu_status()
        for i, (key, name, top) in enumerate((("gpu", "GPU", 100), ("vram", "VRAM", gpu["total"] if gpu else 8),
                                              ("ram", "RAM", ram[1] if ram else 32), ("cpu", "CPU", 100))):
            label, chart = QLabel(name), Spark(top)
            g.addWidget(label, (i // 2) * 2, i % 2)
            g.addWidget(chart, (i // 2) * 2 + 1, i % 2)
            self.charts[key] = (label, chart)
        self.extra = QLabel("")
        self.extra.setWordWrap(True)
        g.addWidget(self.extra, 4, 0, 1, 2)
        self.sections.addTab(page, "System")

    def _set(self, key, value, text):
        label, chart = self.charts[key]
        label.setText(text)
        chart.push(value)

    def refresh(self):
        cpu = self.cpu.percent()
        ram = ram_gb()
        gpu = diagnostics.gpu_status()
        self._set("cpu", cpu, "CPU  %.0f%%" % cpu)
        if ram:
            self._set("ram", ram[0], "RAM  %.1f / %.1f GB" % ram)
        if gpu:
            self._set("gpu", gpu["util"], "GPU  %.0f%%" % gpu["util"])
            self._set("vram", gpu["used"], "VRAM  %.1f / %.1f GB" % (gpu["used"], gpu["total"]))
        else:
            self.charts["gpu"][0].setText("GPU  brak odczytu (nvidia-smi)")
        free = diagnostics.disk_free_gb(self.win.cfg.data["models_dir"])
        bits = ["swap %.1f GB" % diagnostics.swap_used_gb()]
        if gpu:
            bits += ["temperatura GPU %.0f °C" % gpu["temp"], "pobór %.0f W" % gpu["power"]]
            if gpu["temp"] >= 80:
                bits.append("UWAGA: karta się grzeje")
        if free is not None:
            bits.append("wolne na dysku z modelami %.0f GB" % free)
        self.extra.setText("  ·  ".join(bits))
        if self.ticks % 4 == 0:
            self._refresh_processes()
        self.ticks += 1

    # ---------- GPU programs and automatic hibernation
    def _gpu(self):
        page = QWidget()
        form = QVBoxLayout(page)
        form.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.procs = QLabel("")
        self.procs.setTextFormat(Qt.TextFormat.PlainText)
        form.addWidget(QLabel("PROGRAMY KORZYSTAJĄCE Z KARTY"))
        form.addWidget(self.procs)
        cfg = self.win.cfg.data
        form.addWidget(QLabel("OBSERWOWANE PROGRAMY (nazwy plików, po przecinku), np. Unity, blender"))
        self.watch = QLineEdit(cfg.get("watch_programs", ""))
        self.auto_sleep = QCheckBox("Hibernuj model, gdy któryś z nich wystartuje")
        self.auto_sleep.setChecked(bool(cfg.get("auto_hibernate")))
        self.auto_wake = QCheckBox("Wybudź, gdy wszystkie się zamkną")
        self.auto_wake.setChecked(bool(cfg.get("auto_wake")))
        for w in (self.watch, self.auto_sleep, self.auto_wake):
            form.addWidget(w)
        self.watch.editingFinished.connect(self._save_watch)
        self.auto_sleep.toggled.connect(self._save_watch)
        self.auto_wake.toggled.connect(self._save_watch)
        self.sections.addTab(page, "Karta i hibernacja")

    def _save_watch(self, *_):
        d = self.win.cfg.data
        d["watch_programs"] = self.watch.text().strip()
        d["auto_hibernate"] = self.auto_sleep.isChecked()
        d["auto_wake"] = self.auto_wake.isChecked()
        self.win.cfg.save()
        self.win.apply_watch_settings()

    def _refresh_processes(self):
        procs = diagnostics.gpu_processes()
        self.procs.setText("\n".join("%6d MiB   %s" % (p["mib"], p["name"]) for p in procs[:15])
                           or "Brak danych (nvidia-smi).")

    # ---------- speed test
    def _bench(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setAlignment(Qt.AlignmentFlag.AlignTop)
        info = QLabel("Krótki test na załadowanym modelu: ok. 500 tokenów promptu i 128 tokenów odpowiedzi.")
        info.setWordWrap(True)
        self.bench_btn = QPushButton("Zmierz profil", objectName="primary")
        self.bench_btn.clicked.connect(self.win.run_benchmark)
        self.bench_status = QLabel("")
        self.bench_status.setWordWrap(True)
        self.bench_table = QLabel("")
        self.bench_table.setTextFormat(Qt.TextFormat.PlainText)
        self.bench_table.setStyleSheet("font-family: monospace")
        for w in (info, self.bench_btn, self.bench_status, self.bench_table):
            v.addWidget(w)
        self.show_benchmarks()
        self.sections.addTab(page, "Pomiar profilu")

    def show_benchmarks(self):
        rows = self.win.cfg.data.get("benchmarks", [])
        head = "%-18s %-8s %10s %10s %10s %8s" % ("profil", "kontekst", "prompt t/s", "odp. t/s", "1. token", "VRAM GB")
        body = ["%-18s %-8s %10.1f %10.1f %9.2fs %8s" % (r["profile"][:18], r["ctx"] or "auto", r["prompt_tps"],
                                                       r["gen_tps"], r["first_token_s"], r.get("vram") or "—")
                for r in reversed(rows)]
        self.bench_table.setText("\n".join([head] + body) if body else "Brak pomiarów.")

    # ---------- usage
    def _stats(self):
        page = QWidget()
        form = QFormLayout(page)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        st = self.win.stats
        week, month = st.total(7), st.total(30)
        for label, key, fmt in (("Odpowiedzi", "answers", "%d"), ("Tokeny wygenerowane", "tokens", "%d"),
                                ("Czas generowania (min)", "seconds", "%.0f"), ("Zmiany zatwierdzone", "edits_ok", "%d"),
                                ("Zmiany odrzucone", "edits_no", "%d"), ("Testy udane", "checks_ok", "%d"),
                                ("Testy nieudane", "checks_fail", "%d"), ("Hibernacje", "hibernations", "%d")):
            scale = 60 if key == "seconds" else 1
            form.addRow(label, QLabel("%s w 7 dni   ·   %s w 30 dni" % (fmt % (week[key] / scale), fmt % (month[key] / scale))))
        chart = Spark(max(st.series("tokens", 14) + [1]), keep=14)
        chart.values = [float(v) for v in st.series("tokens", 14)]
        form.addRow("Tokeny, ostatnie 14 dni", chart)
        self.sections.addTab(page, "Statystyki")
