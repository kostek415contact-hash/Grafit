"""The plugins page: what can be installed and what each plugin does."""
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QSizePolicy, QDialog, QHBoxLayout, QLineEdit, QProgressBar, QStackedWidget, QVBoxLayout, QWidget)

from ...extensions import plugins, plugins_hub
from ..hubparts import Avatar, Grid, Readme, background, button, hub_card, label, scroller, strip
from ..modelcards import NameLabel, Segmented
from ...extensions import keyring
from .runpanel import RunPanel
from ..rows import Combo, Switch
from ...core.i18n import tr


PICKS = ("unity", "code-review", "commit-commands", "frontend-design", "pr-review-toolkit", "skill-creator",
         "feature-dev")


class PluginPage(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.entries, self.note = [], {}
        self.asked_market = ""
        self.cards, self.store_buttons, self.switches = {}, {}, {}
        v = QVBoxLayout(self)
        v.setSpacing(8)
        v.addWidget(label(tr("Komendy „/nazwa” i umiejętności dla modelu. Instaluj tylko od autorów, którym ufasz; "
                          "serwery MCP i hooki działają dopiero po włączeniu na stronie pluginu."), "muted", True))
        bar = QHBoxLayout()
        self.seg = Segmented([tr("Odkrywaj"), tr("Zainstalowane")], lambda i: self.show_tab(1 - i))
        bar.addWidget(self.seg)
        self.search = QLineEdit(placeholderText=tr("Szukaj pluginu, np. unity, review, commit"), objectName="pill")
        self.search.textChanged.connect(lambda _: self.render_store())
        bar.addWidget(self.search, 1)
        self.market_box = Combo()
        self.market_box.addItems(self.markets())
        self.market_box.setMinimumWidth(290)
        self.market_box.activated.connect(lambda _: self.load())
        bar.addWidget(self.market_box)
        self.btn_add = button("+", self._toggle_add, "iconbtn", tr("Dodaj inny katalog z GitHuba"))
        self.btn_refresh = button("↻", lambda: self.load(True), "iconbtn", tr("Wczytaj katalog od nowa"))
        bar.addWidget(self.btn_add)
        bar.addWidget(self.btn_refresh)
        self.seg.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        bar.addStretch(0)                    # the switch keeps its size when the search is hidden
        v.addLayout(bar)
        self.add_row = QWidget()
        add = QHBoxLayout(self.add_row)
        add.setContentsMargins(0, 0, 0, 0)
        self.new_market = QLineEdit(placeholderText=tr("Inny katalog: właściciel/repozytorium"))
        self.new_market.returnPressed.connect(self.add_market)
        add.addWidget(self.new_market, 1)
        add.addWidget(button(tr("Dodaj katalog"), self.add_market))
        self.add_row.hide()
        v.addWidget(self.add_row)
        self.status = label("", "muted", True)
        v.addWidget(self.status)
        self.loading = QProgressBar()
        self.loading.setRange(0, 0)                  # it moves while we wait
        self.loading.setTextVisible(False)
        self.loading.setFixedHeight(4)
        self.loading.hide()
        v.addWidget(self.loading)
        self.stack = QStackedWidget()                # 0 installed, 1 catalog, 2 one plugin
        self.mine, self.store_area = scroller(), scroller()
        self.stack.addWidget(self.mine)
        self.stack.addWidget(self.store_area)
        self.stack.addWidget(self._build_detail())
        self.shown = None                    # (id, catalog entry or None) of the open plugin
        self.details = {}
        self.before_detail = 1
        v.addWidget(self.stack, 1)
        self.render_installed()
        self.show_tab(0 if plugins_hub.installed() else 1)

    def markets(self) -> list:
        extra = [m for m in self.win.cfg.data.get("markets", []) if plugins_hub.REPO.match(str(m))]
        return list(plugins_hub.MARKETS) + [m for m in extra if m not in plugins_hub.MARKETS]

    def show_tab(self, index: int):
        self.shown = None
        self.stack.setCurrentIndex(index)
        self.seg.set_current(1 - index)
        for w in (self.search, self.market_box, self.btn_add, self.btn_refresh):
            w.setVisible(index == 1)
        if index == 0:
            self.add_row.hide()
        elif not self.asked_market:
            QTimer.singleShot(0, self.load)

    def _toggle_add(self):
        self.add_row.setVisible(self.add_row.isHidden())

    def add_market(self):
        name = self.new_market.text().strip().removeprefix("https://github.com/").strip("/").removesuffix(".git")
        if not plugins_hub.REPO.match(name):
            self.status.setText(tr("Podaj katalog jako właściciel/repozytorium."))
            return
        if name not in self.markets():
            self.win.cfg.data.setdefault("markets", []).append(name)
            self.win.cfg.save()
            self.market_box.addItem(name)
        self.new_market.clear()
        self.add_row.hide()
        self.market_box.setCurrentText(name)
        self.load()

    def load(self, refresh: bool = False):
        name = self.asked_market = self.market_box.currentText()
        self.status.setText(tr("Czytam katalog %s…") % name)
        self.loading.show()
        background(self, lambda entries, error: self._loaded(name, entries, error), plugins_hub.catalog, name, refresh)

    def _loaded(self, name, entries, error):
        if name != self.asked_market:
            return
        self.loading.hide()
        if error:
            self.entries = []
            self.status.setText(tr("Nie udało się wczytać katalogu: %s. Spróbuj przyciskiem ↻.") % error)
        else:
            self.entries = entries
            self.status.setText("")
        self.render_store()

    def install(self, entry: dict):
        pid = plugins_hub.plugin_id(entry)
        self.note[pid] = tr("Instaluję…")
        self.render_store()
        background(self, lambda meta, error: self._installed(pid, meta, error), plugins_hub.install_plugin, entry)

    def _installed(self, pid, meta, error):
        self.note[pid] = tr("Nie zainstalowano: ") + error if error else tr("Zainstalowano: %s.") % _parts(meta)
        self.render_installed()
        self.render_store()
        if self.shown and self.shown[0] == pid:
            self._fill_detail()

    # ---------- one plugin
    def _build_detail(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        line.addWidget(button(tr("‹  Wróć do listy"), self.close_detail))
        line.addStretch(1)
        v.addLayout(line)
        head = QHBoxLayout()
        head.setSpacing(12)
        self.d_avatar = QHBoxLayout()
        head.addLayout(self.d_avatar)
        names = QVBoxLayout()
        self.d_name = label("", "bigname")
        self.d_from = label("", "muted")
        names.addWidget(self.d_name)
        names.addWidget(self.d_from)
        head.addLayout(names, 1)
        self.d_link = button("↗", lambda: QDesktopServices.openUrl(QUrl(self.d_url)), "iconbtn",
                             tr("Otwórz źródło w przeglądarce"))
        head.addWidget(self.d_link)
        self.d_remove = button(tr("Usuń"), lambda: self.remove(self.shown[0]))
        head.addWidget(self.d_remove)
        self.d_install = button(tr("Zainstaluj"), lambda: self.install(self.shown[1]), "primary")
        head.addWidget(self.d_install)
        v.addLayout(head)
        self.d_note = label("", "", True)
        v.addWidget(self.d_note)
        self.d_run = RunPanel(self.win)
        v.addWidget(self.d_run)
        self.d_text = Readme()
        v.addWidget(self.d_text, 1)
        self.d_url = ""
        return page

    def open_plugin(self, pid: str, entry: dict = None, meta: dict = None):
        """What the plugin does: its commands, skills and README."""
        info = entry or meta
        if self.shown is None:
            self.before_detail = self.stack.currentIndex()
        self.shown = (pid, entry)
        while self.d_avatar.count():
            self.d_avatar.takeAt(0).widget().deleteLater()
        self.d_avatar.addWidget(Avatar(info["name"], "", 56))
        self.d_name.setText(info["name"])
        self.d_from.setText("  ·  ".join(x for x in (info.get("category", ""), info.get("market", "")) if x))
        self.stack.setCurrentIndex(2)
        for w in (self.search, self.market_box, self.btn_add, self.btn_refresh, self.add_row):
            w.hide()
        self._fill_detail()
        if pid not in self.details or meta:
            if meta:
                background(self, lambda d, error: self._described(pid, d, error), plugins_hub.describe_installed, pid)
            else:
                background(self, lambda d, error: self._described(pid, d, error), plugins_hub.describe_plugin, entry)

    def close_detail(self):
        self.show_tab(self.before_detail)

    def _described(self, pid, found, error):
        self.details[pid] = found if not error else {"error": error}
        if self.shown and self.shown[0] == pid:
            self._fill_detail()

    def _fill_detail(self):
        pid, entry = self.shown
        have = {p["id"]: p for p in plugins_hub.installed()}
        info = entry or have.get(pid) or {}
        found = self.details.get(pid)
        usable = bool(found and any(found.get(k) for k in ("commands", "skills", "agents", "mcp", "hooks")))
        self.d_run.show_for(pid if pid in have else "")
        parts = [info.get("description", "")]
        self.d_url = (found or {}).get("url", "")
        if found is None:
            parts.append(tr("*Czytam, co zawiera plugin…*"))
        elif found.get("error"):
            parts.append(tr("**Nie udało się pobrać zawartości:** %s") % found["error"])
        else:
            for title, key, mark in ((tr("Komendy (wpisujesz w czacie)"), "commands", "/"),
                                     (tr("Umiejętności (model sięga po nie sam)"), "skills", ""),
                                     (tr("Agenci (pomocnicy, którzy tylko czytają projekt)"), "agents", "")):
                if found.get(key):
                    parts.append("### %s: %d" % (title, len(found[key])))
                    parts.append("\n".join("- **%s%s** – %s" % (mark, n, " ".join(d.split()))
                                           for n, d in found[key]))
            if found.get("mcp"):
                parts.append(tr("### Serwery MCP (narzędzia dla modelu): %d") % len(found["mcp"]))
                parts.append("\n".join("- **%s**: `%s`" % (n, c.replace("`", "'")) for n, c in found["mcp"].items()))
            if found.get("hooks"):
                parts.append("### Hooki: %d" % len(found["hooks"]))
                parts.append("\n".join("- **%s**: `%s`" % (e, c.replace("`", "'")) for e, c in found["hooks"][:10]))
            if (found.get("mcp") or found.get("hooks")) and pid not in have:
                parts.append(tr("*Po instalacji są wyłączone. Włączasz je na tej stronie.*"))
            if found.get("skipped"):
                parts.append(tr("*Grafit pomija: %s.*") % ", ".join(found["skipped"]))
            if not usable:
                parts.append(tr("**W Grafit ten plugin nic nie doda.**"))
            if found.get("readme"):
                parts.append("---\n\n" + found["readme"])
        self.d_text.show_markdown("\n\n".join(x for x in parts if x))
        self.d_link.setVisible(bool(self.d_url))
        self.d_remove.setVisible(pid in have)
        busy = self.note.get(pid) == tr("Instaluję…")
        self.d_install.setVisible(entry is not None)
        self.d_install.setText(tr("Instaluję…") if busy else tr("Zainstaluj ponownie") if pid in have else tr("Zainstaluj"))
        self.d_install.setEnabled(not busy and usable)
        self.d_note.setText("" if busy else self.note.get(pid, ""))

    def _entry(self, e: dict, have: set, small: bool = False):
        pid = plugins_hub.plugin_id(e)
        card, box = hub_card(lambda: self.open_plugin(pid, e))
        self.cards[e["name"]] = card
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(Avatar(e["name"], "", 36), 0, Qt.AlignmentFlag.AlignTop)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(NameLabel(e["name"]))
        names.addWidget(label(e["category"] or e["market"].partition("/")[0], "muted"))
        head.addLayout(names, 1)
        busy = self.note.get(pid) == tr("Instaluję…")
        b = button(tr("Instaluję…") if busy else tr("✓ Jest") if pid in have else tr("Zainstaluj"), lambda: self.install(e),
                   "chip" if pid in have else "primary", tr("Zainstaluj (ponownie)"))
        b.setEnabled(not busy)
        self.store_buttons[e["name"]] = b
        head.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(head)
        text = e["description"]
        limit = 70 if small else 170
        about = label(text if len(text) <= limit else text[:limit - 1] + "…", "muted", True)
        about.setToolTip("<qt>%s</qt>" % text.replace("<", "&lt;"))
        box.addWidget(about, 1)
        if self.note.get(pid) and not busy:
            box.addWidget(label(self.note[pid], "", True))
        if small:
            card.setFixedSize(304, 122)
        return card

    def render_store(self):
        keep = self.store_area.verticalScrollBar().value()
        needle = self.search.text().strip().casefold()
        hits = [e for e in self.entries
                if needle in (e["name"] + " " + e["description"] + " " + e["category"]).casefold()]
        if needle:                               # a name match before a word buried in a description
            hits.sort(key=lambda e: (e["name"].casefold() != needle, needle not in e["name"].casefold()))
        have = {p["id"] for p in plugins_hub.installed()}
        self.store_buttons = {}
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 8, 0)
        v.setSpacing(8)
        picks = [e for name in PICKS for e in self.entries if e["name"] == name]
        if picks and not needle:
            v.addWidget(label(tr("Polecane"), "section"))
            v.addWidget(strip([self._entry(e, have, True) for e in picks], 138))
        if self.entries:
            v.addWidget(label(tr("Wyniki (%d)") % len(hits) if needle else tr("Wszystkie (%d)") % len(hits), "section"))
        v.addWidget(Grid([self._entry(e, have) for e in hits[:60]]))
        if len(hits) > 60:
            v.addWidget(label(tr("Pokazuję 60 z %d. Zawęź wyszukiwanie.") % len(hits), "muted"))
        v.addStretch(1)
        self.store_area.setWidget(page)
        self.store_area.verticalScrollBar().setValue(keep)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.shown is not None:
            self.close_detail()                  # Esc leaves the plugin's page first
            return
        super().keyPressEvent(e)

    def toggle(self, pid: str, on: bool):
        plugins_hub.set_enabled(pid, on)
        self.win.plugins.mcp_reset()
        self.render_installed()

    def remove(self, pid: str):
        plugins_hub.remove_plugin(pid)
        self.win.cfg.data.get("plugin_run", {}).pop(pid, None)
        keyring.forget(self.win.cfg, pid)
        self.win.cfg.data.get("mcp_tools", {}).pop(pid, None)
        self.win.cfg.data.get("mcp_off", {}).pop(pid, None)
        self.win.cfg.save()
        self.win.plugins.mcp_reset()
        self.note.pop(pid, None)
        self.render_installed()
        self.render_store()
        if self.shown and self.shown[0] == pid:
            self.details.pop(pid, None) if self.shown[1] is None else None
            if self.shown[1] is None:
                self.close_detail()
            else:
                self._fill_detail()

    def render_installed(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 4, 8, 0)
        self.switches = {}
        cards = []
        for p in plugins_hub.installed():
            card, box = hub_card(lambda p=p: self.open_plugin(p["id"], None, p))
            self.cards[p["id"]] = card
            head = QHBoxLayout()
            head.setSpacing(10)
            head.addWidget(Avatar(p["name"], "", 36))
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addWidget(NameLabel(p["name"]))
            names.addWidget(label(_parts(p), "muted"))
            head.addLayout(names, 1)
            on = self.switches[p["id"]] = Switch()
            on.setChecked(p["enabled"])
            on.setToolTip(tr("Włączony: model widzi jego komendy i umiejętności"))
            on.toggled.connect(lambda state, i=p["id"]: QTimer.singleShot(0, lambda: self.toggle(i, state)))
            head.addWidget(on)
            head.addWidget(button(tr("Usuń"), lambda i=p["id"]: self.remove(i)))
            box.addLayout(head)
            box.addWidget(label(p["description"][:200], "muted", True), 1)
            if p.get("skipped"):
                box.addWidget(label(tr("Pominięte: ") + ", ".join(p["skipped"]), "muted"))
            cards.append(card)
        if cards:
            v.addWidget(Grid(cards))
        else:
            v.addWidget(label(tr("Nie masz jeszcze pluginów z centrum. Zajrzyj do „Odkrywaj”."), "muted", True))
        root = self.win.switches._proj_key() or None
        skills, commands = plugins.skills(root), plugins.commands(root)
        v.addWidget(label(tr("Działają teraz"), "section"))
        v.addWidget(label(tr("Komendy: %s") % (", ".join("/" + n for n in sorted(commands)) or tr("brak")), "", True))
        v.addWidget(label(tr("Umiejętności: %s") % (", ".join(sorted(skills)) or tr("brak")), "", True))
        if len(skills) > 8:
            v.addWidget(label(tr("Dużo umiejętności wydłuża prompt. Mały model może się w nich gubić, wyłącz "
                              "nieużywane."), "note", True))
        v.addStretch(1)
        self.mine.setWidget(page)


def _parts(meta: dict) -> str:
    text = tr("komendy: %d, umiejętności: %d") % (meta.get("commands", 0), meta.get("skills", 0))
    if meta.get("agents"):
        text += tr(", agenci: %d") % meta["agents"]
    if meta.get("mcp"):
        text += tr(", serwery MCP: %d") % len(meta["mcp"])
    if meta.get("hooks"):
        text += tr(", hooki")
    return text
