"""Full-window pages: settings, tools, downloads, updates, help."""
import sys
import time

from pathlib import Path
from PyQt6 import sip
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ... import __version__
from ...system import single, updater
from ..pages.compare_page import ComparePage
from ..pages.editor_page import EditorPage
from ..pages.update_panel import UpdatePanel
from ...llm import server as srv
from ..pages.monitor import MonitorPage
from ..pages.diag_page import DiagnosticsPage
from ..icons import icon
from ..pages.model_settings import ModelSettingsDialog
from ..pages.app_settings import LogsDialog, SettingsDialog
from ..overlay import Overlay
from ..pages.plugin_page import PluginPage
from ..pages.downloads_page import DownloadsPage
from .. import news
from ..pages.restore_page import RestorePage
from ..pages.terminal import TerminalPage
from ..pages.voice_page import VoicePage
from ..pages.backup_page import BackupPage
from ..pages.help_page import HelpPage
from ..pages.testing_page import TestingPage
from ..pages.preview_page import PreviewPage
from ..pages.queue_page import QueuePage
from ...core.i18n import tr
from PyQt6.QtCore import QProcess
from ..pages.terminal import Shell
from .component import Component


class Pages(Component):
    def __init__(self, app):
        super().__init__(app)
        self.announced = ""                  # the version the card was already shown for
        self.test_case = ""                  # the test last looked at on the testing page
        self.spawn = QProcess.startDetached
        self.under = None            # the page the settings lie on
        self.page = None             # settings / models / project / logs shown instead of the chat
        self.page_widget = None
        self.quitting = False
        self.news_text = ""
        self.news_card = None
        self.shell = Shell(self.app)

    # ---------- pages inside the main window
    def show_page(self, title, widget, on_done=None, bare=False):
        over = isinstance(widget, SettingsDialog)          # settings keep what is under them
        if over:
            if isinstance(self.page_widget, SettingsDialog):
                self.leave_page()
        else:
            self.close_page()
        self.ui.model_panel.close_panel()
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(24, 14, 24, 14)
        head = QHBoxLayout()
        back = QPushButton("", objectName="iconbtn")
        back.setIcon(icon("back"))
        back.setToolTip(tr("Wróć do czatu (Esc)"))
        back.clicked.connect(self.leave_page)
        head.addWidget(back)
        head.addWidget(QLabel(title, objectName="title"))
        head.addStretch(1)
        if bare:                                  # the page brings its own header and close button
            v.setContentsMargins(24, 24, 24, 24)
            back.setParent(None)
        else:
            v.addLayout(head)
        widget.setWindowFlags(Qt.WindowType.Widget)
        for b in widget.findChildren(QPushButton):
            b.setAutoDefault(False)              # Enter in a field must not press a random button
        v.addWidget(widget, 1)

        def finished(result):
            if on_done:
                on_done(result)
            if self.page_widget is widget:
                self.leave_page()
        widget.finished.connect(finished)
        if over:
            self.under = (self.page, self.page_widget) if self.page is not None else None
            v.setContentsMargins(0, 0, 0, 0)
            page.setObjectName("overlaypage")                 # only the card itself is painted
            widget.setObjectName("overlaydialog")
            host = self.app.centralWidget()
            page = Overlay(host, self.ui.pages, page, self.leave_page)
            self.page, self.page_widget = page, widget
        else:
            self.page, self.page_widget = page, widget
            self.ui.pages.addWidget(page)
            self.ui.pages.setCurrentWidget(page)
            self.ui.changes.setVisible(False)
        widget.show()
        widget.setFocus()
    def leave_page(self, *_):
        """Close the top page: settings give way to what was under them, any other page to the chat."""
        if self.page is None:
            return
        if hasattr(self.page_widget, "stop"):
            self.page_widget.stop()
        page = self.page
        if isinstance(page, Overlay):
            self.page, self.page_widget = self.under or (None, None)
            self.under = None
            page.hide()
            page.parentWidget().removeEventFilter(page)
            self.ui.pages.removeEventFilter(page)
            if hasattr(self.page_widget, "sync"):
                self.page_widget.sync()
        else:
            self.page, self.page_widget = None, None
            self.ui.pages.setCurrentIndex(0)
            self.ui.pages.removeWidget(page)
        self.app.models._update_option_chips()
        page.deleteLater()
        self.app.projects._sync_panel()
    def close_page(self, *_):
        """Back to the chat, however many pages are open."""
        while self.page is not None:
            self.leave_page()
    def open_preview(self, path: str = ""):
        self.show_page(tr("Podgląd"), PreviewPage(self.app, path if isinstance(path, str) else ""))
    def open_editor(self, rel: str = "", line: int = 0):
        if isinstance(self.page_widget, EditorPage):
            self.page_widget.stop()              # its last typing must be on disk before the new one reads it
        page = EditorPage(self.app, rel if isinstance(rel, str) else "")
        self.show_page(tr("Pliki"), page)
        page.go_to(line)
    def open_queue(self):
        self.show_page(tr("Kolejka zadań"), QueuePage(self.app))
    def open_compare(self):
        self.show_page(tr("Porównanie modeli"), ComparePage(self.app))
    def open_monitor(self):
        self.show_page("Monitor", MonitorPage(self.app))
    def open_diagnostics(self):
        self._open_tool(tr("Diagnostyka"))
    def open_settings(self, section: str = ""):
        d = SettingsDialog(self.app.cfg, self.app)
        if not isinstance(section, str):
            section = ""

        def done(result):
            if not (result and d.mode):
                d.appearance.revert()                  # the preview was only a preview
                return
            self.app.cfg.data["server_binary"] = d.binary_path()
            self.app.cfg.save()
            self.ui.lbl_stats.setText(tr("Zapisano ustawienia."))
        self.show_page(tr("Ustawienia"), d, done, bare=True)
        d.sections.open(section)
    def open_model_settings(self, path=None):
        """Settings and profiles of one model (the selected one when none is given), in the model panel."""
        if not isinstance(path, str):
            path = self.app.switches.profile().get("model_path", "")
        self.close_page()
        loaded = bool(self.app.serving.launched) and self.app.serving.launched.get("model_path") == path
        self.ui.model_panel.show_settings(path, self.ui.composer, self.app.serving.measured if loaded else None)
    def settings_in_hub(self, hub, path: str):
        """A model's settings inside the model hub, without leaving it."""
        loaded = bool(self.app.serving.launched) and self.app.serving.launched.get("model_path") == path
        d = ModelSettingsDialog(self.app.cfg, hub, self.app.serving.measured if loaded else None, path)
        d.setWindowFlags(Qt.WindowType.Widget)
        for b in d.findChildren(QPushButton):
            b.setAutoDefault(False)

        def applied(mode):
            self.apply_model_settings(d, mode)
            if mode == "load":
                d.status.setText(tr("Wczytuję model…"))
        d.applied.connect(applied)
        hub.show_settings(d)
    def apply_model_settings(self, d, mode: str):
        """Store what the settings view holds; with "load" also load the model with the shown profile."""
        drafts, chosen = d.profiles_to_save()
        path = d.path
        self.app.cfg.store_model_profiles(path, drafts, chosen)
        self.app.cfg.remember_model(drafts[chosen], None, time.strftime("%Y-%m-%d"))
        self.app.cfg.save()
        self.app.models._refresh_profiles()
        d._refresh_profile_list()
        running = self.app.server.state in (srv.LOADING, srv.READY) and self.app.serving.launched \
            and self.app.serving.launched.get("model_path") == path
        self.ui.lbl_stats.setText(tr("Zapisano ustawienia modelu.")
                               + (tr(" Zadziałają po ponownym wczytaniu.") if running and mode == "save" else ""))
        if mode == "load":
            self.ui.model_panel.close_panel()
            self.use_profile(path, drafts[chosen]["name"])
    def use_profile(self, path: str, name: str):
        """Load the model with this profile of it (again, when it runs with other settings)."""
        if self.app.switches.busy:
            self.ui.lbl_stats.setText(tr("Poczekaj, aż model skończy pracę, albo kliknij Stop."))
            return
        self.app.cfg.data["model_profile"][path] = name
        if self.app.switches.profile().get("model_path") == path:
            self.app.cfg.active_index = self.app.cfg.profile_index(path)
        else:
            self.app.cfg.select_model(path)
        self.app.cfg.save()
        self.app.models._refresh_profiles()
        running = self.app.server.state in (srv.LOADING, srv.READY) and self.app.serving.launched \
            and self.app.serving.launched.get("model_path") == path
        same = running and all(self.app.serving.launched.get(k) == v for k, v in self.app.switches.profile().items() if k != "remember")
        self.app.models.load_model(path, reload=bool(running and not same))
    def open_logs(self):
        self._open_tool(tr("Logi"))

    # ---------- pages that live inside the settings
    def tool_pages(self) -> list:
        return [(tr("Co nowego"), "logs", lambda: self._embed(news.NewsPage(self.news_text or news.local(), self.app))),
                (tr("Instrukcja"), "logs", lambda: self._embed(HelpPage(self.app))),
                (tr("Dyktowanie"), "mic", lambda: self._embed(VoicePage(self.app))),
                (tr("Punkty przywracania"), "folder", lambda: self._embed(RestorePage(self.app))),
                (tr("Kopia zapasowa"), "folder", lambda: self._embed(BackupPage(self.app))),
                (tr("Diagnostyka"), "chart", lambda: self._embed(DiagnosticsPage(self.app))),
                (tr("Logi"), "terminal", lambda: self._embed(LogsDialog(self.app.server, self.app))),
                (tr("Testy"), "chart", lambda: self._embed(TestingPage(self.app)))]
    def _tool_page(self, kind):
        """The page of this kind, if it is open inside the settings."""
        if isinstance(self.page_widget, SettingsDialog):
            return self.page_widget.findChild(kind)
        return None
    def _embed(self, widget):
        widget.setWindowFlags(Qt.WindowType.Widget)
        for b in widget.findChildren(QPushButton):
            b.setAutoDefault(False)
        widget.finished.connect(lambda _=0: self.leave_page())
        return widget
    def _open_tool(self, name: str):
        if isinstance(self.page_widget, SettingsDialog):
            self.page_widget.sections.open(name)
        else:
            self.open_settings(name)
    def open_downloads(self):
        self.show_page(tr("Pobieranie"), DownloadsPage(self.app))
    def _downloads_badge(self):
        d = self.app.downloads
        text = tr("Pobieranie")
        if d.running:
            text += " · %d%%" % (100 * d.done_bytes / d.total if d.total else 0)
            if d.queue:
                text += " (+%d)" % len(d.queue)
        self.ui.nav_downloads.setText("  " + text)
        self.ui.nav_more_label(bool(d.running))
    def open_plugins(self):
        self.show_page(tr("Pluginy"), PluginPage(self.app))

    # ---------- restart after an update
    def request_restart(self, version: str):
        self.close_page()
        later = tr("Zainstalowano %s. Nowa wersja ruszy przy następnym uruchomieniu.") % version
        if self.app.switches.busy or self.app.imaging.image_job or self.ui.input.toPlainText().strip():
            self.ui.ask.ask(tr("Zainstalowano %s. Uruchomić Grafit ponownie? Trwająca praca zostanie przerwana, "
                         "a niewysłany tekst zniknie.") % version,
                         [(tr("Uruchom ponownie"), lambda _: self.restart()),
                          (tr("Później"), lambda _: self.ui.lbl_stats.setText(later))])
            return
        self.ui.lbl_stats.setText(tr("Zainstalowano %s. Uruchamiam ponownie…") % version)
        QTimer.singleShot(1500, self.restart)
    def restart(self):
        """Close (which frees the model) and start the freshly installed code."""
        self.quitting = True             # do not just hide to the tray
        if not self.app.close():
            return
        single.release_current()         # the new process must not take itself for a second window
        code = ("import sys; sys.path.insert(0, %r); from grafit.__main__ import main; sys.exit(main())"
                % str(updater.APP_ROOT))
        self.spawn(sys.executable, ["-c", code], str(Path.home()))
        QApplication.quit()
    def check_updates_quietly(self):
        w = updater.UpdateWorker()
        w.checked.connect(self._update_found)
        updater.start_worker(w)
    def _update_found(self, latest, error, changelog=""):
        if not error and updater.newer(latest, __version__):
            self.ui.lbl_version.setText("%s\n%s" % (self.ui.user_name, tr("⬆ dostępna wersja %s") % latest))
            if latest == self.announced:            # shown once; "Później" means later
                return
            self.announced = latest
            self.ui.lbl_stats.setText(tr("Dostępna aktualizacja %s: Ustawienia → Aktualizacje.") % latest)
            self.show_new_version(latest, changelog)

    # ---------- manual, backup, shortcuts
    def open_restore(self):
        self._open_tool(tr("Punkty przywracania"))
    def open_news(self, text: str = ""):
        self.news_text = text if isinstance(text, str) else ""
        if isinstance(self.page_widget, SettingsDialog):
            self.leave_page()                               # built again, with this list
        self._open_tool(tr("Co nowego"))
    def _show_card(self, *args):
        if self.news_card is not None and not sip.isdeleted(self.news_card):
            self.news_card.dismiss()
        self.news_card = news.NewsCard(self.app.centralWidget(), *args)
    def show_whats_new(self):
        """After an update, once: what is new since the version used last time."""
        seen = self.app.cfg.data.get("seen_version", "")
        if seen == __version__:
            return
        used = bool(seen) or bool(self.app.store.list_meta())     # nothing to announce on the very first run
        self.app.cfg.data["seen_version"] = __version__
        self.app.cfg.save()
        changes = news.between(news.local(), seen, __version__) if used else []
        if not seen:
            changes = news.parse(news.local())[0][1] if changes else []
        if changes:
            def more(card):
                card.dismiss()
                self.open_news()
            self._show_card(tr("Co nowego w Grafit"), tr("wersja %s") % __version__, changes,
                            [(tr("Pokaż wszystko"), more), (tr("Rozumiem"), lambda card: card.dismiss())])
    def show_new_version(self, latest: str, changelog: str):
        changes = news.between(changelog, __version__, latest) or [tr("Lista zmian nie jest dostępna.")]

        def info(card):
            card.dismiss()
            self.open_news(changelog)

        def later(card):
            card.dismiss()
            self.ui.lbl_stats.setText(tr("Aktualizacja %s czeka w Ustawienia → Aktualizacje.") % latest)

        def update(card):
            card.dismiss()
            self.open_settings(tr("Aktualizacje"))
            panel = self.page_widget.findChild(UpdatePanel) if self.page_widget else None
            if panel:
                panel._checked(latest, "")
                panel.run_install()                        # your click on "Aktualizuj"
        self._show_card(tr("Nowa wersja Grafit"), "%s → %s" % (__version__, latest), changes,
                        [(tr("Informacje o wersji"), info), (tr("Później"), later), (tr("Aktualizuj"), update)])
    def open_terminal(self):
        self.show_page("Terminal", TerminalPage(self.app))
    def open_voice(self):
        self._open_tool(tr("Dyktowanie"))
    def open_testing(self):
        self._open_tool(tr("Testy"))
    def open_help(self):
        self._open_tool(tr("Instrukcja"))
    def open_backup(self):
        self._open_tool(tr("Kopia zapasowa"))
