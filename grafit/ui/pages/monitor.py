"""Monitor page: what the model and the computer are doing right now. Samples only while it is open."""
import html
import os
import time
from PyQt6.QtCore import QProcess, Qt, QTimer
from PyQt6.QtWidgets import QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ...llm import server as srv
from ...system import sysstats
from .. import theme
from ...core.i18n import tr
from . import charts

RANGES = (("1 min", 60), ("5 min", 300), ("15 min", 900))


class MonitorPage(QDialog):
    """A QDialog only so it behaves like the other in-window pages (finished / Esc)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.paused = False
        self._times = None
        self._io = None
        self._chunks = 0
        self._last = time.monotonic()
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
        self.live = charts._label(tr("● Na żywo"), "pill")
        head.addWidget(self.live)
        head.addWidget(charts._label(tr("Sprzęt i model na tym komputerze.")))
        head.addStretch(1)
        self.ranges = []
        for name, seconds in RANGES:
            b = QPushButton(name, objectName="view", checkable=True)
            b.clicked.connect(lambda _=False, s=seconds: self.set_range(s))
            head.addWidget(b)
            self.ranges.append(b)
        self.btn_pause = QPushButton(tr("Pauza"), checkable=True)
        self.btn_pause.clicked.connect(self.toggle_pause)
        head.addWidget(self.btn_pause)
        self.btn_diag = QPushButton(tr("Diagnostyka"))
        self.btn_diag.setToolTip(tr("Programy na karcie, hibernacja, pomiar profilu i statystyki"))
        self.btn_diag.clicked.connect(lambda _=False: win.pages.open_diagnostics())
        head.addWidget(self.btn_diag)
        v.addLayout(head)

        box, b, _ = charts._card()
        top = QHBoxLayout()
        names = QVBoxLayout()
        names.addWidget(charts._label("Model"))
        self.model = charts._label("", "rowtitle")
        names.addWidget(self.model)
        top.addLayout(names)
        top.addStretch(1)
        self.scale = charts._label()
        top.addWidget(self.scale, 0, Qt.AlignmentFlag.AlignBottom)
        b.addLayout(top)
        self.speed = charts.Chart(height=130)
        b.addWidget(self.speed)
        tiles = QHBoxLayout()
        self.tiles = {}
        for key, title in (("gen", tr("Generowanie")), ("prompt", tr("Czytanie promptu")),
                           ("first", tr("Pierwszy token")), ("requests", tr("Zapytania"))):
            col = QVBoxLayout()
            col.addWidget(charts._label(title))
            value = charts._label("—", "bignum")
            note = charts._label()
            col.addWidget(value)
            col.addWidget(note)
            tiles.addLayout(col, 1)
            self.tiles[key] = (value, note)
        b.addLayout(tiles)
        v.addWidget(box)

        grid = QGridLayout()
        grid.setSpacing(10)
        box, b, self.cpu_head = charts._card(tr("Procesor"))
        self.cpu_value = charts._label("—", "bignum")
        self.cpu_name = charts._label(sysstats.cpu_name() or tr("%d rdzeni") % (os.cpu_count() or 1), wrap=True)
        self.cores = charts.Cores()
        self.cpu_chart = charts.Chart(maximum=100, height=40)
        for w in (self.cpu_value, self.cpu_name, self.cores, self.cpu_chart):
            b.addWidget(w)
        b.addStretch(1)
        grid.addWidget(box, 0, 0)

        box, b, self.mem_head = charts._card(tr("Pamięć"))
        self.mem_value = charts._label("—", "bignum")
        self.mem_free = charts._label()
        self.mem_bar = charts.Bar()
        self.mem_parts = charts._label(wrap=True)
        self.swap = charts._label()
        self.swap_bar = charts.Bar()
        self.mem_chart = charts.Chart(charts.WARM, 100, 40)
        for w in (self.mem_value, self.mem_free, self.mem_bar, self.mem_parts, self.swap, self.swap_bar, self.mem_chart):
            b.addWidget(w)
        b.addStretch(1)
        grid.addWidget(box, 0, 1)

        box, b, self.gpu_head = charts._card(tr("Karta graficzna"))
        self.gpu_value = charts._label("—", "bignum")
        self.gpu_info = charts._label(tr("Odczytuję…"), wrap=True)
        self.vram = charts._label()
        self.vram_bar = charts.Bar()
        self.gpu_chart = charts.Chart(maximum=100, height=40)
        for w in (self.gpu_value, self.gpu_info, self.vram, self.vram_bar, self.gpu_chart):
            b.addWidget(w)
        b.addStretch(1)
        grid.addWidget(box, 0, 2)

        box, b, _ = charts._card(tr("Dysk i sieć"))
        self.drive = charts._label(wrap=True)
        self.drive_bar = charts.Bar()
        self.disk = charts._label()
        self.disk_chart = charts.Chart(charts.WARM, height=36)
        self.net = charts._label()
        self.net_chart = charts.Chart(charts.GREEN, height=36)
        for w in (self.drive, self.drive_bar, self.disk, self.disk_chart, self.net, self.net_chart):
            b.addWidget(w)
        b.addStretch(1)
        grid.addWidget(box, 0, 3)
        for i in range(4):
            grid.setColumnStretch(i, 1)
        v.addLayout(grid)

        low = QHBoxLayout()
        low.setSpacing(10)
        box, b, _ = charts._card(tr("Okno kontekstu"))
        self.donut = charts.Donut()
        b.addWidget(self.donut, 0, Qt.AlignmentFlag.AlignHCenter)
        self.ctx_rows = {}
        for key, title, color in (("cache_n", tr("Z pamięci podręcznej"), charts.ACCENT), ("prompt_n", tr("Nowy prompt"), charts.WARM),
                                  ("predicted_n", tr("Odpowiedź"), charts.GREEN), ("free", tr("Wolne"), "#8f8f8f")):
            line = QHBoxLayout()
            dot = QLabel("●")
            dot.setStyleSheet("color: %s; font-size: 10px" % theme.c(color))
            line.addWidget(dot)
            line.addWidget(charts._label(title))
            line.addStretch(1)
            self.ctx_rows[key] = charts._label("—")
            line.addWidget(self.ctx_rows[key])
            b.addLayout(line)
        b.addStretch(1)
        box.setFixedWidth(270)
        low.addWidget(box)
        box, b, _ = charts._card(tr("Ostatnie zapytania"))
        self.recent = QLabel("")
        self.recent.setTextFormat(Qt.TextFormat.RichText)
        self.recent.setWordWrap(True)
        b.addWidget(self.recent)
        b.addStretch(1)
        low.addWidget(box, 1)
        v.addLayout(low)
        v.addStretch(1)

        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self.refresh)
        self.finished.connect(lambda _: self.stop())
        self.set_range(RANGES[0][1])
        self._chunks = win.answers.chunks
        self.refresh()
        self.timer.start()

    # ---------- controls
    def charts(self):
        return (self.speed, self.cpu_chart, self.mem_chart, self.gpu_chart, self.disk_chart, self.net_chart)

    def set_range(self, seconds: int):
        for b, (_name, s) in zip(self.ranges, RANGES):
            b.setChecked(s == seconds)
        for c in self.charts():
            c.span = seconds
            c.update()
        self.show_requests()

    def toggle_pause(self):
        self.paused = self.btn_pause.isChecked()
        self.live.setText(tr("● Wstrzymany") if self.paused else tr("● Na żywo"))
        self._times = self._io = None             # no averaging over the pause
        self._chunks = self.win.answers.chunks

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

    # ---------- sampling
    def refresh(self):
        if self.paused:
            return
        now = time.monotonic()
        dt, self._last = max(now - self._last, 1e-3), now
        self._model(dt)
        self._cpu()
        self._memory()
        self._disk_net(dt)
        self._poll_gpu()
        self.show_requests()

    def _model(self, dt):
        win = self.win
        if win.switches.use_remote:
            name = tr("Model sieciowy")
        elif win.server.state in (srv.LOADING, srv.READY) and win.serving.launched:
            name = os.path.basename(win.serving.launched.get("model_path") or "model")
        else:
            name = tr("Żaden model nie jest wczytany")
        self.model.setText(name)
        # chunks restart from zero with every answer
        new = win.answers.chunks - self._chunks if win.answers.chunks >= self._chunks else win.answers.chunks
        self._chunks = win.answers.chunks
        now_tps = new / dt if win.answers.worker is not None else 0.0
        self.speed.push(now_tps)
        self.scale.setText(tr("skala do %.0f tok/s") % self.speed.top())
        last = win.answers.requests[-1] if win.answers.requests else None
        value, note = self.tiles["gen"]
        if win.answers.worker is not None:
            value.setText("%.1f" % now_tps)
            note.setText(tr("tok/s teraz"))
        else:
            value.setText("%.1f" % last["gen_tps"] if last and last["gen_tps"] else "—")
            note.setText(tr("tok/s, ostatnia odpowiedź") if last else "")
        for key, field, fmt, unit in (("prompt", "prompt_tps", "%.0f", "tok/s"), ("first", "first_s", "%.2f", tr("sekundy"))):
            value, note = self.tiles[key]
            value.setText(fmt % last[field] if last and last[field] else "—")
            note.setText(unit if last and last[field] else "")

    def _cpu(self):
        times = sysstats.cpu_times()
        use = sysstats.cpu_percent(self._times, times)
        self._times = times
        temp = sysstats.cpu_temp()
        try:
            load = tr("obciążenie %.2f") % os.getloadavg()[0]
        except OSError:
            load = ""
        self.cpu_head.setText(("%.0f °C · " % temp if temp else "") + load)
        if use:
            self.cpu_value.setText("%.0f %%" % use[0])
            self.cores.set(use[1:])
            self.cpu_chart.push(use[0])

    def _memory(self):
        m = sysstats.memory()
        if not m["total"]:
            return
        ours = sysstats.process_rss(os.getpid())
        proc = self.win.server.proc
        model = sysstats.process_rss(int(proc.processId())) if proc is not None and proc.processId() else 0.0
        other = max(0.0, m["used"] - ours - model)
        self.mem_head.setText(tr("zajęte %.0f%%") % (100 * m["used"] / m["total"]))
        self.mem_value.setText("%.1f / %.1f GiB" % (m["used"], m["total"]))
        self.mem_free.setText(tr("Dostępne %.1f GiB") % m["available"])
        t = m["total"]
        self.mem_bar.set((ours / t, charts.ACCENT), (model / t, charts.GREEN), (other / t, charts.WARM))
        self.mem_parts.setText(tr("Grafit %.2f · model %.2f · inne %.2f GiB") % (ours, model, other))
        self.swap.setText("Swap %.2f / %.2f GiB" % (m["swap_used"], m["swap_total"]))
        self.swap_bar.set((m["swap_used"] / m["swap_total"] if m["swap_total"] else 0, "#a9737a"))
        self.mem_chart.push(100 * m["used"] / m["total"])

    def _disk_net(self, dt):
        io = sysstats.disk_bytes() + sysstats.net_bytes()
        rates = [max(0, b - a) / dt for a, b in zip(self._io, io)] if self._io else [0, 0, 0, 0]
        self._io = io
        d = sysstats.drive(self.win.cfg.data["models_dir"])
        if d:
            self.drive.setText(tr("Dysk z modelami: %.0f z %.0f GB wolne") % d)
            self.drive_bar.set(((d[1] - d[0]) / d[1] if d[1] else 0, charts.ACCENT))
        self.disk.setText(tr("Odczyt %s · zapis %s") % (sysstats.rate(rates[0]), sysstats.rate(rates[1])))
        self.net.setText(tr("Pobieranie %s\nWysyłanie %s") % (sysstats.rate(rates[2]), sysstats.rate(rates[3])))
        self.disk_chart.push(rates[0] + rates[1])
        self.net_chart.push(rates[2] + rates[3])

    def _poll_gpu(self):
        if self._smi is not None:
            return
        p = QProcess(self)
        p.finished.connect(lambda *_: self._gpu_done(p))
        p.errorOccurred.connect(lambda err: self._gpu_failed(p, err))
        self._smi = p
        p.start("nvidia-smi", ["--query-gpu=name,utilization.gpu,temperature.gpu,power.draw,memory.used,memory.total",
                               "--format=csv,noheader,nounits"])

    def _gpu_failed(self, p, err):
        if p is self._smi and err == QProcess.ProcessError.FailedToStart:
            self._smi = None
            p.deleteLater()
            self.show_gpu("")

    def _gpu_done(self, p):
        if p is not self._smi:
            return
        self._smi = None
        out = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
        p.deleteLater()
        self.show_gpu(out)

    def show_gpu(self, text: str):
        parts = [x.strip() for x in (text.strip().splitlines() or [""])[0].split(",")]

        def num(x):
            try:
                return float(x)
            except ValueError:
                return 0.0
        if len(parts) != 6:
            self.gpu_value.setText("—")
            self.gpu_info.setText(tr("Brak odczytu (nvidia-smi)."))
            return
        name, util, temp, power = parts[0], num(parts[1]), num(parts[2]), num(parts[3])
        used, total = num(parts[4]) / 1024, num(parts[5]) / 1024
        self.gpu_head.setText(name.replace("NVIDIA ", "").replace("GeForce ", ""))
        self.gpu_value.setText("%.0f %%" % util)
        self.gpu_info.setText("%.0f °C · %.0f W%s" % (temp, power, tr(" · karta się grzeje") if temp >= 80 else ""))
        self.vram.setText("VRAM %.2f / %.2f GiB" % (used, total))
        self.vram_bar.set((used / total if total else 0, charts.ACCENT))
        self.gpu_chart.push(util)

    # ---------- requests and context
    def show_requests(self):
        win = self.win
        if not hasattr(self, "recent"):
            return
        since = time.time() - self.speed.span
        inside = [r for r in win.answers.requests if r["t"] >= since]
        value, note = self.tiles["requests"]
        value.setText(str(len(inside)))
        note.setText(tr("%d tokenów odpowiedzi") % sum(r["predicted_n"] for r in inside))
        rows = ["<tr><td>%s</td><td>%s</td><td align=right>%d → %d</td><td align=right>%s</td></tr>"
                % (time.strftime("%H:%M:%S", time.localtime(r["t"])), html.escape(r["title"][:48]),
                   r["prompt_n"] + r["cache_n"], r["predicted_n"],
                   "%.1f tok/s" % r["gen_tps"] if r["gen_tps"] else "—") for r in list(win.answers.requests)[::-1][:8]]
        self.recent.setText('<table width="100%%" cellpadding="4">%s</table>' % "".join(rows) if rows
                            else tr("Czaty pojawią się tutaj, gdy będą działać."))
        last = win.answers.requests[-1] if win.answers.requests else None
        total = last["ctx"] if last else 0
        parts = [(last[k] if last else 0, c) for k, c in (("cache_n", charts.ACCENT), ("prompt_n", charts.WARM),
                                                          ("predicted_n", charts.GREEN))]
        self.donut.set(parts, total)
        for key in ("cache_n", "prompt_n", "predicted_n"):
            self.ctx_rows[key].setText(str(last[key]) if last else "—")
        self.ctx_rows["free"].setText(str(max(0, total - sum(v for v, _c in parts))) if total else "—")
