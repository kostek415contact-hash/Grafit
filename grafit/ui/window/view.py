"""Drawing the chat, its links, status line, buttons and theme."""
import time

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication

from .. import filelinks
from ...workspace import attach
from ...llm import server as srv
from ..notify import Tray
from .. import sidepanel
from .. import theme
from ..chatview import stats_rows, ChatView
from ...modes import workkind
from ...core.i18n import tr
from .. import textfmt
from .component import Component


class View(Component):
    def __init__(self, app):
        super().__init__(app)
        self.chat_open = {}          # blocks of the chat the user folded or unfolded
        self.tray = None
        self.mem_shown = 0.0
        self.draw_at = 0.0           # the chat is not redrawn before this moment: see _tick
        self.render_timer = QTimer(self.app, interval=80)
        self.render_timer.timeout.connect(self._tick)
        self.render_timer.start()
        self.follow = True
        self.by_user = False         # you are scrolling the chat right now
        self.rendering = False
        self.rendered = None
        self.view_note = ''
        self.hinting = False         # this answer's progress line says that animations can be stopped

    def start_tray(self):
        self.tray = Tray(self.app)

    # ---------- view
    def _link(self, url):
        s = url.toString()
        shown = self.app.switches.shown_session
        if self.app.chats.viewing is not None and not s.startswith(("open:", "img:", "stats:", "copy:", "file:")):
            return                                      # looking only: nothing here acts on a chat
        if s.startswith("file:"):
            self.app.pages.open_editor(*filelinks.target(url.toString(url.ComponentFormattingOption.FullyEncoded)))
        elif s.startswith("copy:"):
            if s[5:] in textfmt.SNIPPETS:
                QApplication.clipboard().setText(textfmt.SNIPPETS[s[5:]])
                self.ui.lbl_stats.setText(tr("Skopiowano do schowka."))
        elif s.startswith("stats:"):
            self._show_stats(int(s[6:]))
        elif s.startswith("msg:"):
            self.app.chats.edit_message(int(s[4:]))
        elif s.startswith("prop:"):
            self.app.offers.rerun_prop(s[5:])
        elif s == "regen:":
            self.app.chats.regenerate()
        elif s == "uncompact" and self.app.chats.session and not self.app.switches.busy:
            self.app.chats.session.drop_summary()
            self.app.chats._save_now()
            self.render()
            self._update_buttons()
        elif s.startswith("open:"):                      # an arrow: fold or unfold a block
            _, key, state = s.split(":")
            self.chat_open[key] = state == "1"
            bar = self.ui.chat.verticalScrollBar()
            keep = bar.value()
            self.follow = False
            self.render()
            bar.setValue(keep)                           # stay where the user clicked
        elif s.startswith("img:") and shown and self.app.projects.project:
            _, i, n = s.split(":")
            if int(i) < len(shown.messages):
                found = attach.pictures_of(shown.messages[int(i)], self.app.projects.project)
                if int(n) < len(found):
                    self.app.composer.preview_picture(self.app.projects.project.rel(found[int(n)]))
        elif s.startswith("edit:"):
            self.ui.changes.show_tab(sidepanel.CHANGES)
            self.ui.changes.setVisible(True)
            e = next((e for e in self.app.changes.edits if e.call_id == s[5:]), None)
            if e:
                self.app.changes._refresh_edit_list(select=e)
            else:
                self.ui.lbl_stats.setText(tr("Ta zmiana jest z wcześniejszego uruchomienia; różnicę widać w czacie."))
    def _tick(self):
        self.app.answers.tell_when_ready()
        self.ui.festive.hold(self.app.switches.busy and self.app.cfg.data.get("festive_pause", False))
        cfg = self.app.cfg.data
        if self.hinting and not self.app.switches.busy:
            self.hinting = False
            cfg["festive_hint"] = cfg.get("festive_hint", 0) + 1
            self.app.cfg.save()
        if self.app.answers.worker:
            now = time.monotonic()
            if self.app.chats.viewing is None and now >= self.draw_at:
                self.render()
                took = time.monotonic() - now       # a very long answer is redrawn less often, or the window stalls
                self.draw_at = now + min(1.0, 6 * took)
            now = time.monotonic()
            speed = self.app.answers.chunks / max(now - self.app.answers.t_first, .5) if self.app.answers.t_first and self.app.answers.chunks > 5 else 0
            self.ui.lbl_stats.setText(self.app.answers._progress_text() + "  %.0f s" % (now - self.app.answers.t_start)
                                   if self.app.answers._progress_text() else
                                   tr("Generowanie… %d tokenów, %.0f s") % (self.app.answers.chunks, now - self.app.answers.t_start)
                                   + ("  ·  %.1f tok/s" % speed if speed else ""))
            self._festive_hint()
        if time.monotonic() - self.mem_shown >= 1:          # memory does not move 12 times a second
            self.mem_shown = time.monotonic()
            self.app.models._update_mem()
            if self.app.answers.worker and self.app.answers.prompt_progress.get("total"):
                self.app.models._update_ctx(self.app.answers.chunks)        # plus what has been written so far
    def _festive_hint(self):
        """During the first few answers with decorations on: say that they can stand still meanwhile."""
        cfg = self.app.cfg.data
        if self.ui.festive.enabled and not cfg.get("festive_pause", False) and cfg.get("festive_hint", 0) < 3:
            self.hinting = True
            self.ui.lbl_stats.setText(self.ui.lbl_stats.text() + "  ·  " + tr("animacje zatrzymasz w + → Motyw"))

    def _update_buttons(self):
        self.app.switches._show_kind()
        self.app.switches._update_viewbar()
        self.ui.mode_box.refresh()
        self.app.switches._size_toggles()
        self.ui.btn_sleep.setEnabled(not self.app.switches.busy)
        self.ui.btn_compact.setVisible(bool(not self.app.switches.busy and self.app.chats.session and self.app.chats.session.messages))
        ready = self.app.server.state == srv.READY and bool(self.app.chats.session and self.app.chats.session.compact_point())
        self.ui.btn_compact.setEnabled(ready)
        self.ui.btn_compact.setToolTip(
            tr("Zastąp starszą część czatu streszczeniem (dla modelu)") if ready else
            tr("Dostępne, gdy model jest wczytany i wysłałeś co najmniej dwie wiadomości"))
        self.app.composer._update_vision()
        self.ui.btn_kicad.setVisible(bool(not self.app.switches.busy and self.app.projects.project and self.app.switches.work_kind() == workkind.PCB))
        self.ui.btn_export.setVisible(bool(not self.app.switches.busy and self.app.chats.session and self.app.chats.session.messages))
        self.ui.btn_play.setVisible(bool(not self.app.switches.busy and self.app.projects.project and self.app.projects.unity_project))
        self.ui.btn_send.setEnabled(not self.app.switches.busy)
        self.ui.btn_send.setVisible(not self.app.switches.busy)
        working = self.app.switches.busy or self.app.driver.running
        self.ui.btn_stop.setEnabled(working)
        self.ui.btn_stop.setVisible(working)                         # shown only when there is something to stop
        self.ui.btn_cont.setEnabled(not self.app.switches.busy and not self.app.switches.use_remote
                                 and bool(self.app.chats.session and self.app.chats.session.has_partial))
        self.ui.btn_cont.setVisible(self.ui.btn_cont.isEnabled())
        if self.app.chats.viewing is not None:
            for b in (self.ui.btn_compact, self.ui.btn_export, self.ui.btn_cont):
                b.hide()
            if not self.app.switches.busy and self.ui.ask.isHidden():
                QTimer.singleShot(0, self.app.switches._adopt_view)
        self.app.changes._update_edit_buttons()
    def _chat_action(self, _action):
        """The wheel, the keys or the slider: the next move of the chat is yours."""
        self.by_user = True
        QTimer.singleShot(0, lambda: setattr(self, "by_user", False))

    def _chat_scrolled(self, value):
        """Your scrolling decides whether the chat follows the answer. Qt also throws it to the very top
        by itself while a window that has just opened is being laid out: that is not you."""
        if self.rendering:
            return
        bar = self.ui.chat.verticalScrollBar()
        at_end = value >= bar.maximum() - 4
        thrown = self.follow and not at_end and value <= self.ui.chat.document().documentMargin() \
            and not self.by_user and QApplication.mouseButtons() == Qt.MouseButton.NoButton
        if thrown:
            QTimer.singleShot(0, self._back_to_end)
        else:
            self.follow = at_end

    def _back_to_end(self):
        if self.follow:
            bar = self.ui.chat.verticalScrollBar()
            bar.setValue(bar.maximum())

    def _chat_grew(self, _low, high):
        if self.follow and not self.ui.chat.verticalScrollBar().isSliderDown():   # long blocks are measured later
            self.ui.chat.verticalScrollBar().setValue(high)
    def _show_stats(self, start: int):
        """The card with the numbers of the answer that begins at message "start"."""
        shown = self.app.switches.shown_session
        runs = []
        for m in (shown.messages[start:] if shown else []):
            if m["role"] == "user":
                break
            runs += m.get("runs") or []
        if runs:
            self.ui.stats_card.toggle("%s:%d" % (shown.id, start), stats_rows(runs),
                                   self.app.mapFromGlobal(QCursor.pos()))
    def _chat_released(self):
        self._chat_scrolled(self.ui.chat.verticalScrollBar().value())
        self.render()
    def render(self):
        bar = self.ui.chat.verticalScrollBar()
        old = bar.value()
        shown = self.app.switches.shown_session
        if bar.isSliderDown() and shown is self.rendered:
            return                                      # redrawing would tear the slider out of your hand
        if shown is not self.rendered:
            self.ui.stats_card.close_card()
            self.rendered, self.follow = shown, True
        if not shown or not shown.messages:
            self.ui.chat.clear()
            self.ui.pane.clear()
            self.ui._set_empty(True)
            hour = time.localtime().tm_hour
            hello = (tr("Późno, a Ty z pomysłem?") if hour >= 22 or hour < 5 else
                     tr("Dzień dobry, od czego zaczynamy?") if hour < 11 else tr("Miło Cię widzieć"))
            if self.ui.festive.holiday:
                hello = self.ui.festive.holiday.greeting
            self.ui.greeting.setText(hello if not self.app.projects.project else tr("Co robimy w projekcie %s?") % self.app.projects.project.name)
            return
        self.ui._set_empty(False)
        opts = self.app.cfg.data.get("chat") or {}
        other = self.app.chats.viewing is not None
        width = self.ui.chat.viewport().width() - 90            # room inside the thinking box
        sample = "Sample words of an average thought, pads 2 and 5 are the coil. "
        cols = max(32, int(width * len(sample) / max(1, self.ui.chat.fontMetrics().horizontalAdvance(sample)) * .96))
        view = ChatView(shown, self.chat_open, bool(self.app.answers.worker) and not other,
                        self.app.agent.awaiting[0]["id"] if self.app.agent.awaiting and not other else "",
                        opts.get("steps", "auto"), bool(opts.get("thinking", False)), self.app.projects.project,
                        cols, other, self.app.answers._progress_text() if self.app.answers.worker else "")
        self.rendering = True
        try:
            if self.ui.pane.show(*view.parts()) == "same":
                return
            doc = self.ui.chat.document()
            doc.documentLayout().blockBoundingRect(doc.lastBlock())     # lay everything out now
            bar.setValue(bar.maximum() if self.follow else old)
        finally:
            self.rendering = False
    def apply_theme(self, settings: dict):
        """Repaint the whole window in the given theme."""
        theme.use(settings)
        app = QApplication.instance()
        app.setStyleSheet(theme.stylesheet())
        self.ui.chat.document().setDefaultStyleSheet(theme.chat_css())
        self.render()
        self.app.changes._refresh_edit_list()
        self._update_buttons()                  # switches are sized to their text: the letters may have grown
        self.app.update()
