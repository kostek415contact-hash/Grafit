"""Tools that leave the app: the internet (permission first) and KiCad checks."""


from ...extensions import web
from ...modes.pcb import check as kicad
from ...chat.sessions import Session
from ...core.i18n import tr
from ...agent import policy
from .component import Component


class Outside(Component):
    def __init__(self, app):
        super().__init__(app)
        self.kicad_call = None
        self.web_call = None         # (call, args) waiting for permission or for the answer
        self.web_worker = None
        self.web_count = 0

    # ---------- KiCad ERC / DRC (only reads the project, so it runs without asking)
    def _kicad_tool(self, call):
        root = self.app.projects.project.root

        def done(result, error):
            self.app.answers._tool_result(call, "Error: %s" % error if error else result["text"],
                              tr("błąd: %s") % error[:60] if error else
                              tr("błędy: %d, ostrzeżenia: %d") % (result["errors"], result["warnings"]))
            self.app.chats._save_now()
            self.app.agent._next_tool()
        self.kicad_call = call
        self.app.plugins._ext_run(tr("KiCad sprawdza projekt…"), lambda: kicad.check(root), done)
    def check_kicad(self):
        """The button: run the checks and offer to hand the errors to the model."""
        if self.app.switches.busy or not self.app.projects.project:
            return
        if self.app.chats.session is None:
            self.app.chats.session = Session.new(self.app.switches._proj_key())
            self.app.chats._bind_session()
        root, self.app.agent.loop.cancelled = self.app.projects.project.root, False

        def done(result, error):
            if error:
                self.ui.lbl_stats.setText("KiCad: %s" % error)
                return
            summary = tr("błędy: %d, ostrzeżenia: %d") % (result["errors"], result["warnings"])
            self.ui.lbl_stats.setText("%s KiCad: %s" % ("✗" if result["errors"] else "✓", summary))
            self.app.offers._add_note("**KiCad (%s):** %s\n```\n%s\n```" % (", ".join(result["files"]), summary,
                                                                 result["text"]))
            if result["errors"] or result["warnings"]:
                def fix(_):
                    self.ui.input.setPlainText(tr("Popraw problemy z KiCada:\n") + result["text"][:6000])
                    self.app.chats.send()
                self.ui.ask.ask(tr("KiCad znalazł problemy (%s). Przekazać je modelowi?") % summary,
                             [(tr("Popraw"), fix), (tr("Zostaw"), lambda _: None)])
        self.app.plugins._ext_run(tr("KiCad sprawdza projekt…"), lambda: kicad.check(root), done)

    # ---------- internet (permission first)
    def _web_start(self, call, name, args) -> bool:
        """True if the loop has to wait; False if the call was already answered."""
        cfg = self.app.cfg.data["web"]
        self.web_count += 1
        verdict = policy.web_request(name, args, cfg, self.web_count)
        if verdict[0] == "answer":
            self.app.answers._tool_result(call, verdict[1], verdict[2])
            return False
        self.web_call = (call, args)
        if verdict[0] == "run":
            self._web_run()
            return True
        url, host = verdict[1:]

        def always(_):
            if host not in cfg.setdefault("allowed", []):
                cfg["allowed"].append(host)
                self.app.cfg.save()
            self._web_run()
        what = tr("Wyszukać: „%s”") % args.get("query") if name == "web_search" else tr("Otworzyć stronę:\n%s") % url
        self.ui.ask.ask(tr("Model prosi o dostęp do internetu (%s).\n%s") % (host, what),
                     [(tr("Zezwól raz"), lambda _: self._web_run()), (tr("Zawsze dla tej domeny"), always),
                      (tr("Odmów"), lambda _: self._web_finish("Error: the user refused this request.", tr("odmówiono")))])
        self.app.offers._notify(tr("Model czeka na zgodę na dostęp do internetu."))
        self.app.view.render()
        self.app.view._update_buttons()
        return True
    def _web_run(self):
        if not self.web_call:
            return
        call, args = self.web_call
        w = web.WebWorker(call["function"]["name"], args, self.app.cfg.data["web"].get("searx", ""), self.app)
        w.done.connect(self._web_done)
        self.web_worker = w
        w.start()
        self.ui.lbl_stats.setText(tr("Internet: pobieram…"))
        self.app.view._update_buttons()
    def _web_done(self, text, status, ok):
        w, self.web_worker = self.web_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        if ok and self.web_call:
            self.app.chats.session.data["web"] = True
        self._web_finish(text, status)
    def _web_finish(self, text, status):
        if not self.web_call:
            return
        call, _ = self.web_call
        self.web_call = None
        self.app.answers._tool_result(call, text, status)
        self.app.chats._save_now()
        self.app.agent._next_tool()
        self.app.view._update_buttons()
