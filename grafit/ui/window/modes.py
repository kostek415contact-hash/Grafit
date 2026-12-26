"""The switches under the composer and which chat is on screen."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QFontMetrics
from PyQt6.QtWidgets import QPushButton

from ...workspace.tools import PendingEdit
from ...modes import workkind
from ...core.i18n import tr


class ModesMixin:
    # ---------- helpers
    @property
    def busy(self) -> bool:
        return bool(self.worker or self.pending or self.loop.queue or self.awaiting or self.runner.running
                    or self.slot_worker or self.bench_worker or self.summary_worker or self.image_job
                    or self.web_call or self.mcp_call or self.ext_job or self.agent)

    @property
    def auto_edits(self) -> bool:
        """"Automatically" covers file changes. Going to the internet is asked about on its own."""
        return self.mode_box.currentIndex() == 1

    def _mode_short(self) -> str:
        return tr("auto") if self.mode_box.currentIndex() == 1 else tr("pytaj")

    def _toggle(self, name: str, tip: str) -> QPushButton:
        """An on/off pill: filled and ticked when on, only an outline when off."""
        b = QPushButton(name, objectName="toggle", checkable=True)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.toggled.connect(lambda on: b.setText(("✓ " if on else "") + name))
        return b

    def _size_toggles(self):
        """Each switch is as wide as its ticked, bold text, so nothing moves when it is switched."""
        for b, name in ((self.btn_plan, "Plan"), (self.btn_search, tr("Szukaj")), (self.btn_tools, tr("Narzędzia"))):
            b.ensurePolished()
            font = b.font()
            font.setWeight(QFont.Weight.DemiBold)
            b.setFixedWidth(QFontMetrics(font).horizontalAdvance("✓ " + name) + 30)

    def _mode_picked(self, _index):
        if self.auto_edits and self.awaiting and isinstance(self.awaiting[1], PendingEdit):
            self._decide(True)                          # "auto" chosen while a change waits: apply it too
        self.mode_box.refresh()

    # ---------- looking at another chat while the model works
    @property
    def shown_session(self):
        return self.viewing or self.session

    def _view(self, session):
        """Only show a chat; the work goes on in self.session."""
        self.close_page()
        self.viewing = None if self.session and session and session.id == self.session.id else session
        if self.viewing is None:
            self._refresh_sessions(self.session.id if self.session else None)
        self.render()
        self._update_buttons()

    def _adopt_view(self):
        """The work is over: the chat on screen becomes the current one."""
        if self.viewing is None or self.busy:
            return
        chat, self.viewing = self.viewing, None
        self.ask.close_bar()
        self.editing = None
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self._save_now()
        self.session = chat
        self._bind_session()
        self.ctx_used = 0
        self._update_ctx()
        self.render()
        self._update_buttons()

    def _update_viewbar(self):
        note = ""
        if self.viewing is not None:
            title = (self.session.title if self.session else "") or tr("Sesja")
            if self.awaiting or not self.ask.isHidden():
                note = tr("Czat „%s” czeka na Twoją decyzję.") % title
            elif self.busy:
                note = tr("Model pracuje w czacie „%s”. Ten możesz tylko przeglądać, dopóki nie skończy.") % title
        if note == self.view_note:
            return
        self.view_note = note
        if not note:
            self.viewbar.close_bar()
            return

        def back(_):
            self.view_note = ""
            if self.session:
                self._view(self.session)
        self.viewbar.ask(note, [(tr("Wróć do niego"), back)])

    @property
    def may_run_unasked(self) -> bool:
        """Tests may start by themselves only if the user reviews every edit and no web text is involved."""
        return self.mode_box.currentIndex() == 0 and not self.web_tainted

    @property
    def web_tainted(self) -> bool:
        """Web text is in this chat: it may try to steer the model, so nothing is auto-approved."""
        return bool(self.session and self.session.data.get("web"))

    @property
    def use_remote(self) -> bool:
        return self.where_box.currentIndex() == 1

    def profile(self) -> dict:
        return self.cfg.active_profile()

    def work_kind(self) -> int:
        """What you chose, or in "Auto" what the chat turned out to be about."""
        chosen = self.kind_box.currentData()
        if chosen >= 0:
            return chosen
        return self.session.data.get("kind", workkind.CODE) if self.session else workkind.CODE

    def _detect_kind(self, text: str):
        """Look at a message you send; the chip says what was recognised."""
        if self.session and self.kind_box.currentData() < 0:
            self.session.data["kind"] = workkind.detect(text, self.session.data.get("kind", workkind.CODE))
            self._show_kind()

    def _show_kind(self):
        found = self.session.data.get("kind") if self.session else None
        names = {workkind.CODE: tr("Kod"), workkind.PROP: tr("Prop 3D"), workkind.UI: "UI", workkind.PCB: "PCB"}
        self.kind_box.setItemText(0, tr("Auto") if found is None else tr("%s · auto") % names[found])
        self.kind_box.refresh()                        # the pill follows its text

    def _proj_key(self) -> str:
        return str(self.project.root) if self.project else ""
