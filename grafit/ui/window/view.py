"""Drawing the chat, its links, status line, buttons and theme."""
import time

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication

from ...workspace import attach
from ...llm import server as srv
from ..notify import Tray
from .. import sidepanel
from .. import theme
from ..chatview import stats_rows, ChatView
from ...modes import workkind
from ...core.i18n import tr
from .. import textfmt


class ViewMixin:
    def start_tray(self):
        self.tray = Tray(self)

    # ---------- view
    def _link(self, url):
        s = url.toString()
        shown = self.shown_session
        if self.viewing is not None and not s.startswith(("open:", "img:", "stats:", "copy:")):
            return                                      # looking only: nothing here acts on a chat
        if s.startswith("copy:"):
            if s[5:] in textfmt.SNIPPETS:
                QApplication.clipboard().setText(textfmt.SNIPPETS[s[5:]])
                self.lbl_stats.setText(tr("Skopiowano do schowka."))
        elif s.startswith("stats:"):
            self._show_stats(int(s[6:]))
        elif s.startswith("msg:"):
            self.edit_message(int(s[4:]))
        elif s == "regen:":
            self.regenerate()
        elif s == "uncompact" and self.session and not self.busy:
            self.session.drop_summary()
            self._save_now()
            self.render()
            self._update_buttons()
        elif s.startswith("open:"):                      # an arrow: fold or unfold a block
            _, key, state = s.split(":")
            self.chat_open[key] = state == "1"
            bar = self.chat.verticalScrollBar()
            keep = bar.value()
            self.follow = False
            self.render()
            bar.setValue(keep)                           # stay where the user clicked
        elif s.startswith("img:") and shown and self.project:
            _, i, n = s.split(":")
            if int(i) < len(shown.messages):
                found = attach.pictures_of(shown.messages[int(i)], self.project)
                if int(n) < len(found):
                    self.preview_picture(self.project.rel(found[int(n)]))
        elif s.startswith("edit:"):
            self.changes.show_tab(sidepanel.CHANGES)
            self.changes.setVisible(True)
            e = next((e for e in self.edits if e.call_id == s[5:]), None)
            if e:
                self._refresh_edit_list(select=e)
            else:
                self.lbl_stats.setText(tr("Ta zmiana jest z wcześniejszego uruchomienia; różnicę widać w czacie."))

    def _tick(self):
        if self.worker:
            if self.viewing is None:
                self.render()
            now = time.monotonic()
            speed = self.chunks / max(now - self.t_first, .5) if self.t_first and self.chunks > 5 else 0
            self.lbl_stats.setText(self._progress_text() + "  %.0f s" % (now - self.t_start)
                                   if self._progress_text() else
                                   tr("Generowanie… %d tokenów, %.0f s") % (self.chunks, now - self.t_start)
                                   + ("  ·  %.1f tok/s" % speed if speed else ""))
        if time.monotonic() - self.mem_shown >= 1:          # memory does not move 12 times a second
            self.mem_shown = time.monotonic()
            self._update_mem()

    def _update_buttons(self):
        self._show_kind()
        self._update_viewbar()
        self.mode_box.refresh()
        self._size_toggles()
        self.btn_sleep.setEnabled(not self.busy)
        self.btn_compact.setVisible(bool(not self.busy and self.session and self.session.messages))
        ready = self.server.state == srv.READY and bool(self.session and self.session.compact_point())
        self.btn_compact.setEnabled(ready)
        self.btn_compact.setToolTip(
            tr("Zastąp starszą część czatu streszczeniem (dla modelu)") if ready else
            tr("Dostępne, gdy model jest wczytany i wysłałeś co najmniej dwie wiadomości"))
        self._update_vision()
        self.btn_kicad.setVisible(bool(not self.busy and self.project and self.work_kind() == workkind.PCB))
        self.btn_export.setVisible(bool(not self.busy and self.session and self.session.messages))
        self.btn_play.setVisible(bool(not self.busy and self.project and self.unity_project))
        self.btn_send.setEnabled(not self.busy)
        self.btn_send.setVisible(not self.busy)
        self.btn_stop.setEnabled(self.busy)
        self.btn_stop.setVisible(self.busy)          # shown only when there is something to stop
        self.btn_cont.setEnabled(not self.busy and not self.use_remote
                                 and bool(self.session and self.session.has_partial))
        self.btn_cont.setVisible(self.btn_cont.isEnabled())
        if self.viewing is not None:
            for b in (self.btn_compact, self.btn_export, self.btn_cont):
                b.hide()
            if not self.busy and self.ask.isHidden():
                QTimer.singleShot(0, self._adopt_view)
        self._update_edit_buttons()

    def _chat_scrolled(self, value):
        """Only your own scrolling decides whether the chat follows the answer."""
        if not self.rendering:
            self.follow = value >= self.chat.verticalScrollBar().maximum() - 4

    def _chat_grew(self, _low, high):
        if self.follow and not self.chat.verticalScrollBar().isSliderDown():   # long blocks are measured later
            self.chat.verticalScrollBar().setValue(high)

    def _show_stats(self, start: int):
        """The card with the numbers of the answer that begins at message "start"."""
        shown = self.shown_session
        runs = []
        for m in (shown.messages[start:] if shown else []):
            if m["role"] == "user":
                break
            runs += m.get("runs") or []
        if runs:
            self.stats_card.toggle("%s:%d" % (shown.id, start), stats_rows(runs),
                                   self.mapFromGlobal(QCursor.pos()))

    def _chat_released(self):
        self._chat_scrolled(self.chat.verticalScrollBar().value())
        self.render()

    def render(self):
        bar = self.chat.verticalScrollBar()
        old = bar.value()
        shown = self.shown_session
        if bar.isSliderDown() and shown is self.rendered:
            return                                      # redrawing would tear the slider out of your hand
        if shown is not self.rendered:
            self.stats_card.close_card()
            self.rendered, self.follow = shown, True
        if not shown or not shown.messages:
            self.chat.clear()
            self.pane.clear()
            self._set_empty(True)
            hour = time.localtime().tm_hour
            hello = (tr("Późno, a Ty z pomysłem?") if hour >= 22 or hour < 5 else
                     tr("Dzień dobry, od czego zaczynamy?") if hour < 11 else tr("Miło Cię widzieć"))
            self.greeting.setText(hello if not self.project else tr("Co robimy w projekcie %s?") % self.project.name)
            return
        self._set_empty(False)
        opts = self.cfg.data.get("chat") or {}
        other = self.viewing is not None
        width = self.chat.viewport().width() - 90            # room inside the thinking box
        sample = "Sample words of an average thought, pads 2 and 5 are the coil. "
        cols = max(32, int(width * len(sample) / max(1, self.chat.fontMetrics().horizontalAdvance(sample)) * .96))
        view = ChatView(shown, self.chat_open, bool(self.worker) and not other,
                        self.awaiting[0]["id"] if self.awaiting and not other else "",
                        opts.get("steps", "auto"), bool(opts.get("thinking", False)), self.project,
                        cols, other, self._progress_text() if self.worker else "")
        self.rendering = True
        try:
            if self.pane.show(*view.parts()) == "same":
                return
            doc = self.chat.document()
            doc.documentLayout().blockBoundingRect(doc.lastBlock())     # lay everything out now
            bar.setValue(bar.maximum() if self.follow else old)
        finally:
            self.rendering = False

    def apply_theme(self, settings: dict):
        """Repaint the whole window in the given theme."""
        theme.use(settings)
        app = QApplication.instance()
        app.setStyleSheet(theme.stylesheet())
        self.chat.document().setDefaultStyleSheet(theme.chat_css())
        self.render()
        self._refresh_edit_list()
        self.update()
