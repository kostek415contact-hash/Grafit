"""The switches under the composer and which chat is on screen."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QFontMetrics
from PyQt6.QtWidgets import QPushButton

from ...workspace.tool_types import PendingEdit
from ...modes import workkind
from ...core.i18n import tr
from .component import Component


class Switches(Component):
    # ---------- helpers
    @property
    def busy(self) -> bool:
        return bool(self.app.answers.worker or self.app.serving.pending or self.app.agent.loop.queue or self.app.agent.awaiting or self.app.agent.question or self.app.offers.runner.running
                    or self.app.serving.slot_worker or self.app.serving.bench_worker or self.app.answers.summary_worker or self.app.imaging.image_job
                    or self.app.outside.web_call or self.app.plugins.mcp_call or self.app.plugins.ext_job or self.app.plugins.subagent)
    @property
    def auto_edits(self) -> bool:
        """File changes go in by themselves. Going to the internet is asked about on its own."""
        return self.ui.mode_box.currentIndex() >= 1
    @property
    def isolated(self) -> bool:
        """Tests and the build run in the sandbox."""
        return self.app.cfg.data.get("sandbox_level") == "high"
    @property
    def runs_code(self) -> bool:
        """"Run automatically" was chosen and no web text is in the chat: isolated code may start unasked."""
        return self.ui.mode_box.currentIndex() == 2 and not self.web_tainted
    def _toggle(self, name: str, tip: str) -> QPushButton:
        """An on/off pill: filled and ticked when on, only an outline when off."""
        b = QPushButton(name, objectName="toggle", checkable=True)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.toggled.connect(lambda on: b.setText(("✓ " if on else "") + name))
        return b
    def _size_toggles(self):
        """Each switch is as wide as its ticked, bold text, so nothing moves when it is switched."""
        for b, name in ((self.ui.btn_plan, "Plan"), (self.ui.btn_search, tr("Szukaj")), (self.ui.btn_tools, tr("Narzędzia"))):
            b.ensurePolished()
            font = b.font()
            font.setWeight(QFont.Weight.DemiBold)
            b.setFixedWidth(QFontMetrics(font).horizontalAdvance("✓ " + name) + 30)
    def _mode_picked(self, _index):
        self.app.cfg.data["auto_changes"] = self.auto_edits
        self.app.cfg.data["auto_run"] = self.ui.mode_box.currentIndex() == 2
        self.app.cfg.save()
        if self.auto_edits and self.app.agent.awaiting and isinstance(self.app.agent.awaiting[1], PendingEdit) \
                and not self.app.agent.awaiting[1].ask:        # some changes wait for you in every mode
            self.app.changes._decide(True)                          # "auto" chosen while a change waits: apply it too
        self.ui.mode_box.refresh()

    # ---------- looking at another chat while the model works
    @property
    def shown_session(self):
        return self.app.chats.viewing or self.app.chats.session
    def _view(self, session):
        """Only show a chat; the work goes on in self.session."""
        self.app.pages.close_page()
        self.app.chats.viewing = None if self.app.chats.session and session and session.id == self.app.chats.session.id else session
        if self.app.chats.viewing is None:
            self.app.chats._refresh_sessions(self.app.chats.session.id if self.app.chats.session else None)
        self.app.view.render()
        self.app.view._update_buttons()
    def _adopt_view(self):
        """The work is over: the chat on screen becomes the current one."""
        if self.app.chats.viewing is None or self.busy:
            return
        chat, self.app.chats.viewing = self.app.chats.viewing, None
        self.ui.ask.close_bar()
        self.app.chats.editing = None
        self.app.offers.forget_answer()
        self.app.chats._save_now()
        self.app.chats.session = chat
        self.app.chats._bind_session()
        self.app.answers.forget_context()
        self.app.models._update_ctx()
        self.app.view.render()
        self.app.view._update_buttons()
    def _update_viewbar(self):
        note = ""
        if self.app.chats.viewing is not None:
            title = (self.app.chats.session.title if self.app.chats.session else "") or tr("Sesja")
            if self.app.agent.awaiting or not self.ui.ask.isHidden():
                note = tr("Czat „%s” czeka na Twoją decyzję.") % title
            elif self.busy:
                note = tr("Model pracuje w czacie „%s”. Ten możesz tylko przeglądać, dopóki nie skończy.") % title
        if note == self.app.view.view_note:
            return
        self.app.view.view_note = note
        if not note:
            self.ui.viewbar.close_bar()
            return

        def back(_):
            self.app.view.view_note = ""
            if self.app.chats.session:
                self._view(self.app.chats.session)
        self.ui.viewbar.ask(note, [(tr("Wróć do niego"), back)])
    @property
    def may_run_unasked(self) -> bool:
        """Tests may start by themselves only if the user reviews every edit and no web text is involved."""
        return self.ui.mode_box.currentIndex() == 0 and not self.web_tainted
    @property
    def web_tainted(self) -> bool:
        """Web text is in this chat: it may try to steer the model, so nothing is auto-approved."""
        return bool(self.app.chats.session and self.app.chats.session.data.get("web"))
    @property
    def use_remote(self) -> bool:
        return self.ui.where_box.currentIndex() == 1
    def profile(self) -> dict:
        return self.app.cfg.active_profile()
    def work_kind(self) -> int:
        """What you chose, or in "Auto" what the chat turned out to be about."""
        chosen = self.ui.kind_box.currentData()
        if chosen >= 0:
            return chosen
        return self.app.chats.session.data.get("kind", workkind.CODE) if self.app.chats.session else workkind.CODE
    def _detect_kind(self, text: str):
        """Look at a message you send; the chip says what was recognised."""
        if self.app.chats.session and self.ui.kind_box.currentData() < 0:
            self.app.chats.session.data["kind"] = workkind.detect(text, self.app.chats.session.data.get("kind", workkind.CODE))
            self._show_kind()
    def _show_kind(self):
        found = self.app.chats.session.data.get("kind") if self.app.chats.session else None
        names = {workkind.CODE: tr("Kod"), workkind.PROP: tr("Prop 3D"), workkind.UI: "UI", workkind.PCB: "PCB"}
        self.ui.kind_box.setItemText(0, tr("Auto") if found is None else tr("%s · auto") % names[found])
        self.ui.kind_box.refresh()
    def _proj_key(self) -> str:
        return str(self.app.projects.project.root) if self.app.projects.project else ""
