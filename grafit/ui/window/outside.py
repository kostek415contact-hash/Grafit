"""Tools that leave the app: the internet (permission first) and KiCad checks."""


from ...extensions import web
from ...modes.pcb import check as kicad
from ...chat.sessions import Session
from ...core.i18n import tr
from ...agent import policy


class OutsideMixin:
    # ---------- KiCad ERC / DRC (only reads the project, so it runs without asking)
    def _kicad_tool(self, call):
        root = self.project.root

        def done(result, error):
            self._tool_result(call, "Error: %s" % error if error else result["text"],
                              tr("błąd: %s") % error[:60] if error else
                              tr("błędy: %d, ostrzeżenia: %d") % (result["errors"], result["warnings"]))
            self._save_now()
            self._next_tool()
        self.kicad_call = call
        self._ext_run(tr("KiCad sprawdza projekt…"), lambda: kicad.check(root), done)

    def check_kicad(self):
        """The button: run the checks and offer to hand the errors to the model."""
        if self.busy or not self.project:
            return
        if self.session is None:
            self.session = Session.new(self._proj_key())
            self._bind_session()
        root, self.loop.cancelled = self.project.root, False

        def done(result, error):
            if error:
                self.lbl_stats.setText("KiCad: %s" % error)
                return
            summary = tr("błędy: %d, ostrzeżenia: %d") % (result["errors"], result["warnings"])
            self.lbl_stats.setText("%s KiCad: %s" % ("✗" if result["errors"] else "✓", summary))
            self._add_note("**KiCad (%s):** %s\n```\n%s\n```" % (", ".join(result["files"]), summary,
                                                                 result["text"]))
            if result["errors"] or result["warnings"]:
                def fix(_):
                    self.input.setPlainText(tr("Popraw problemy z KiCada:\n") + result["text"][:6000])
                    self.send()
                self.ask.ask(tr("KiCad znalazł problemy (%s). Przekazać je modelowi?") % summary,
                             [(tr("Popraw"), fix), (tr("Zostaw"), lambda _: None)])
        self._ext_run(tr("KiCad sprawdza projekt…"), lambda: kicad.check(root), done)

    # ---------- internet (permission first)
    def _web_start(self, call, name, args) -> bool:
        """True if the loop has to wait; False if the call was already answered."""
        cfg = self.cfg.data["web"]
        self.web_count += 1
        verdict = policy.web_request(name, args, cfg, self.web_count)
        if verdict[0] == "answer":
            self._tool_result(call, verdict[1], verdict[2])
            return False
        self.web_call = (call, args)
        if verdict[0] == "run":
            self._web_run()
            return True
        url, host = verdict[1:]

        def always(_):
            if host not in cfg.setdefault("allowed", []):
                cfg["allowed"].append(host)
                self.cfg.save()
            self._web_run()
        what = tr("Wyszukać: „%s”") % args.get("query") if name == "web_search" else tr("Otworzyć stronę:\n%s") % url
        self.ask.ask(tr("Model prosi o dostęp do internetu (%s).\n%s") % (host, what),
                     [(tr("Zezwól raz"), lambda _: self._web_run()), (tr("Zawsze dla tej domeny"), always),
                      (tr("Odmów"), lambda _: self._web_finish("Error: the user refused this request.", tr("odmówiono")))])
        self._notify(tr("Model czeka na zgodę na dostęp do internetu."))
        self.render()
        self._update_buttons()
        return True

    def _web_run(self):
        if not self.web_call:
            return
        call, args = self.web_call
        w = web.WebWorker(call["function"]["name"], args, self.cfg.data["web"].get("searx", ""), self)
        w.done.connect(self._web_done)
        self.web_worker = w
        w.start()
        self.lbl_stats.setText(tr("Internet: pobieram…"))
        self._update_buttons()

    def _web_done(self, text, status, ok):
        w, self.web_worker = self.web_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        if ok and self.web_call:
            self.session.data["web"] = True
        self._web_finish(text, status)

    def _web_finish(self, text, status):
        if not self.web_call:
            return
        call, _ = self.web_call
        self.web_call = None
        self._tool_result(call, text, status)
        self._save_now()
        self._next_tool()
        self._update_buttons()
