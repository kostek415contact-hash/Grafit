"""On a plugin's page: the programs it brings, what they would run, and the switches that allow them."""
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QFrame, QLineEdit, QVBoxLayout, QWidget

from ...extensions import keyring, ext_config, mcp, sandbox
from ..hubparts import background, button, label, scroller
from ..rows import Switch
from ...core.i18n import tr


class RunPanel(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win, self.pid = win, ""
        self.switches, self.fields, self.tools = {}, {}, {}
        self.note = ""
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.area = scroller()
        v.addWidget(self.area)
        self.hide()

    def show_for(self, pid: str):
        """Empty ("") or a plugin without programs hides the panel."""
        self.pid, self.switches, self.fields, self.tools = pid, {}, {}, {}
        info = ext_config.declared(pid) if pid else {"servers": {}, "hooks": {}}
        if not info["servers"] and not info["hooks"]:
            self.hide()
            return
        cfg = self.win.cfg
        may = ext_config.allowed(cfg, pid)
        safe = sandbox.can_sandbox()
        card = QFrame(objectName="setcard")
        v = QVBoxLayout(card)
        v.setContentsMargins(14, 11, 14, 12)
        v.setSpacing(5)
        v.addWidget(label(tr("Programy tego pluginu"), "modelname"))
        v.addWidget(label(tr("To obcy kod. Włączaj tylko, gdy ufasz autorowi. Programy na komputerze działają w "
                          "piaskownicy: nie widzą Twojego folderu domowego, projekt mogą tylko czytać."), "muted", True))
        if not safe:
            v.addWidget(label(tr("Brak piaskownicy, więc programy lokalne są wyłączone. Zainstaluj: "
                              "sudo dnf install bubblewrap"), "muted", True))
        for name, spec in info["servers"].items():
            local = not spec.get("url")
            s = self.switches[name] = Switch(tr("Serwer MCP „%s”") % name)
            s.setChecked(name in may["mcp"])
            s.setEnabled(safe or not local)
            s.toggled.connect(lambda on, n=name: self._allow(server=n, on=on))
            v.addWidget(s)
            v.addWidget(label((tr("Uruchamia: %s (ma internet)") if local else tr("Wysyła dane na %s")) % (
                ext_config.command_line(spec) if local else spec.get("url")), "muted", True))
            if name in may["mcp"]:
                self._tool_rows(v, name)
        known = cfg.data.get("plugin_env", {}).get(pid, {})
        for var in ext_config.variables(info["servers"]):
            stored = known.get(var, "")
            if stored and stored != keyring.MARK and keyring.available():
                keyring.save(self.win.cfg, pid, var, stored)          # move an older plain value to the wallet
                self.win.cfg.save()
                stored = self.win.cfg.data["plugin_env"][pid][var]
            where = (tr("zapisany w portfelu systemowym") if stored == keyring.MARK else
                     tr("zapisze się w portfelu systemowym") if keyring.available() else
                     tr("zapisywany w pliku ustawień bez szyfrowania, brak secret-tool"))
            v.addWidget(label("%s (%s)" % (var, where), "muted", True))
            field = self.fields[var] = QLineEdit("" if stored == keyring.MARK else stored)
            if stored == keyring.MARK:
                field.setPlaceholderText(tr("•••••• (wpisz nową wartość, żeby zmienić)"))
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.returnPressed.connect(lambda k=var, f=field: self._set(k, f.text().strip()))
            v.addWidget(field)
            v.addWidget(button(tr("Zapisz"), lambda k=var, f=field: self._set(k, f.text().strip())))
        if info["hooks"]:
            rows = [(event, command) for event, found in info["hooks"].items() for _m, command, _t in found]
            s = self.switches[""] = Switch(tr("Hooki (%d): uruchamiają się same podczas pracy modelu") % len(rows))
            s.setChecked(may["hooks"])
            s.setEnabled(safe)
            s.toggled.connect(lambda on: self._allow(hooks=on))
            v.addWidget(s)
            v.addWidget(label("\n".join("%s: %s" % row for row in rows[:8])
                              + (tr("\n… i %d więcej") % (len(rows) - 8) if len(rows) > 8 else "")
                              + tr("\nBez internetu. Nie mogą zmieniać plików projektu."), "muted", True))
        if self.note:
            v.addWidget(label(self.note, "muted", True))
        self.area.setWidget(card)
        self.setFixedHeight(min(320, card.sizeHint().height() + 4))
        self.show()

    def _total(self, server: str) -> str:
        data = self.win.cfg.data
        listed = data.get("mcp_tools", {}).get(self.pid, {}).get(server, [])
        off = data.get("mcp_off", {}).get(self.pid, {}).get(server, [])
        on = [tokens for name, tokens, _about in listed if name not in off]
        return tr("Narzędzia włączone: %d z %d, zajmują ok. %d tokenów kontekstu") % (len(on), len(listed), sum(on))

    def _tool_rows(self, v, server: str):
        """The server's tools with their size; each can be switched off to save context."""
        data = self.win.cfg.data
        listed = data.get("mcp_tools", {}).get(self.pid, {}).get(server)
        if listed is None:
            v.addWidget(button(tr("Pobierz listę narzędzi"), lambda: self.fetch_tools(server)))
            return
        off = data.get("mcp_off", {}).get(self.pid, {}).get(server, [])
        total = label(self._total(server), "muted")
        self.tools[server] = {"total": total, "rows": {}}
        v.addWidget(total)
        for name, tokens, about in listed:
            s = self.tools[server]["rows"][name] = Switch("%s  (ok. %d tok.)" % (name, tokens))
            s.setChecked(name not in off)
            s.setToolTip(about)
            s.toggled.connect(lambda on, n=name: self.set_tool(server, n, on))
            v.addWidget(s)

    def set_tool(self, server: str, name: str, on: bool):
        off = self.win.cfg.data.setdefault("mcp_off", {}).setdefault(self.pid, {}).setdefault(server, [])
        if on and name in off:
            off.remove(name)
        elif not on and name not in off:
            off.append(name)
        self.win.cfg.save()
        self.tools[server]["total"].setText(self._total(server))

    def fetch_tools(self, server: str):
        pid, win = self.pid, self.win
        known = dict(win.cfg.data.get("plugin_env", {}).get(pid, {}))
        link = mcp.Server(pid, server, ext_config.declared(pid)["servers"][server], {}, win.plugins._project_dir())

        def connect():
            try:
                link.fill(keyring.values(known, pid))
                link.start()
                return mcp.tool_list(link)
            finally:
                link.close()

        def done(result, error):
            self.note = tr("Nie udało się pobrać listy: %s") % error if error else ""
            if not error:
                win.cfg.data["mcp_tools"].setdefault(pid, {})[server] = result
                win.cfg.save()
            if self.pid == pid:
                self.show_for(pid)
        self.note = tr("Łączę z serwerem…")
        self.show_for(pid)
        background(self, done, connect)

    def _allow(self, server: str = "", hooks=None, on: bool = True):
        ext_config.allow(self.win.cfg, self.pid, server, hooks, on)
        self.win.plugins.mcp_reset()
        if server:
            QTimer.singleShot(0, lambda: self.show_for(self.pid))

    def _set(self, var: str, value: str):
        if not value:
            return                               # an empty field keeps what is stored
        keyring.save(self.win.cfg, self.pid, var, value)
        self.win.cfg.save()
        self.win.plugins.mcp_reset()
        QTimer.singleShot(0, lambda: self.show_for(self.pid))
