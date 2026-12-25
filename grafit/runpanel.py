"""On a plugin's page: the programs it brings, what they would run, and the switches that allow them."""
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QFrame, QLineEdit, QVBoxLayout, QWidget

from . import ext
from .hubparts import label, scroller
from .rows import Switch


class RunPanel(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win, self.pid = win, ""
        self.switches, self.fields = {}, {}
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.area = scroller()
        v.addWidget(self.area)
        self.hide()

    def show_for(self, pid: str):
        """Empty ("") or a plugin without programs hides the panel."""
        self.pid, self.switches, self.fields = pid, {}, {}
        info = ext.declared(pid) if pid else {"servers": {}, "hooks": {}}
        if not info["servers"] and not info["hooks"]:
            self.hide()
            return
        cfg = self.win.cfg
        may = ext.allowed(cfg, pid)
        safe = ext.can_sandbox()
        card = QFrame(objectName="setcard")
        v = QVBoxLayout(card)
        v.setContentsMargins(14, 11, 14, 12)
        v.setSpacing(5)
        v.addWidget(label("Programy tego pluginu", "modelname"))
        v.addWidget(label("To obcy kod. Włączaj tylko, gdy ufasz autorowi. Programy na komputerze działają w "
                          "piaskownicy: nie widzą Twojego folderu domowego, projekt mogą tylko czytać.", "muted", True))
        if not safe:
            v.addWidget(label("Brak piaskownicy, więc programy lokalne są wyłączone. Zainstaluj: "
                              "sudo dnf install bubblewrap", "muted", True))
        for name, spec in info["servers"].items():
            local = not spec.get("url")
            s = self.switches[name] = Switch("Serwer MCP „%s”" % name)
            s.setChecked(name in may["mcp"])
            s.setEnabled(safe or not local)
            s.toggled.connect(lambda on, n=name: self._allow(server=n, on=on))
            v.addWidget(s)
            v.addWidget(label(("Uruchamia: %s (ma internet)" if local else "Wysyła dane na %s") % (
                ext.command_line(spec) if local else spec.get("url")), "muted", True))
        known = cfg.data.get("plugin_env", {}).get(pid, {})
        for var in ext.variables(info["servers"]):
            v.addWidget(label(var + " (zapisywane na Twoim komputerze)", "muted"))
            field = self.fields[var] = QLineEdit(known.get(var, ""))
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.editingFinished.connect(lambda k=var, f=field: self._set(k, f.text().strip()))
            v.addWidget(field)
        if info["hooks"]:
            rows = [(event, command) for event, found in info["hooks"].items() for _m, command, _t in found]
            s = self.switches[""] = Switch("Hooki (%d): uruchamiają się same podczas pracy modelu" % len(rows))
            s.setChecked(may["hooks"])
            s.setEnabled(safe)
            s.toggled.connect(lambda on: self._allow(hooks=on))
            v.addWidget(s)
            v.addWidget(label("\n".join("%s: %s" % row for row in rows[:8])
                              + ("\n… i %d więcej" % (len(rows) - 8) if len(rows) > 8 else "")
                              + "\nBez internetu. Nie mogą zmieniać plików projektu.", "muted", True))
        self.area.setWidget(card)
        self.setFixedHeight(min(260, card.sizeHint().height() + 4))
        self.show()

    def _allow(self, server: str = "", hooks=None, on: bool = True):
        ext.allow(self.win.cfg, self.pid, server, hooks, on)
        self.win.mcp_reset()

    def _set(self, var: str, value: str):
        store = self.win.cfg.data.setdefault("plugin_env", {}).setdefault(self.pid, {})
        if store.get(var, "") != value:
            store[var] = value
            QTimer.singleShot(0, self.win.cfg.save)
            self.win.mcp_reset()
