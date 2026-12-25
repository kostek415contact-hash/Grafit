"""Main window: server controls, project, chat with tool loop, change review panel."""
import copy
from collections import deque
import getpass
import html
import json
import os
import re
import shutil
import socket
import sys
import time
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QProcess, QSize, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QCursor, QFont, QFontMetrics, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QLineEdit, QListWidgetItem,
                             QMainWindow, QPlainTextEdit, QPushButton, QSplitter,
                             QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)

from . import pictures
from .pictures import PicturePage, PictureStrip
from . import (__version__, agents, attach, budget, comfy, diagnostics, discovery, docs, engine, ext, keyring, kicad, kicad_symbols, loopguard, market, pcb, plugins, props, remote, remove,
               tasks, uimode, updater, web)
from . import server as srv
from .client import StreamWorker
from .modelpanel import ModelPanel
from .monitor import MonitorPage
from .diag_page import DiagnosticsPage
from .images_page import ImagesPage
from .notify import Tray
from .icons import icon
from .paths import data_dir
from . import estimate
from .runner import CommandRunner
from .widgets import ActionBar, MentionList, TaskCard
from .dialogs import ModelSettingsDialog, LogsDialog, SettingsDialog, model_rows
from .modelhub import ModelHub
from . import sidepanel
from .sidepanel import SidePanel
from .project import Project, ToolError, is_unity
from .project_dialog import ProjectDialog
from .overlay import Overlay
from .rows import PillCombo
from .statspop import StatsPopup
from .store import DownloadPanel, Downloads, PluginPage
from .downloads_page import DownloadsPage
from .sessions import Session, SessionStore, markdown
from .sysinfo import GpuPoller, ram_gb
from . import theme
from .chatview import stats_rows, thousands, ChatView
from .tools import PendingEdit, ToolBox
from .git_page import GitPage
from . import news, playlog, restore, unitycheck, workkind
from .restore_page import RestorePage
from .hubparts import background
from .terminal import Shell, TerminalPage
from . import voice
from .voice_page import VoicePage
from .backup_page import BackupPage
from .help_page import HelpPage
from .testing_page import TestingPage
from .highlight import diff_line, lang_of
from .i18n import tr

STATE_TEXT = {srv.STOPPED: tr("Zatrzymany"), srv.LOADING: tr("Ładowanie modelu…"), srv.READY: tr("Gotowy"),
              srv.STOPPING: tr("Zatrzymywanie…"), srv.ERROR: tr("Błąd")}
MAX_STEPS = 25
MAX_FIX_ROUNDS = 3
TOOLS_PROMPT = (
    "You work inside the user's project through tools; paths are relative to the project root. "
    "Use api_summary and search to find code, and read_file (only the needed lines) before you edit a file. "
    "Make small, targeted edits with edit_file (old_str must match the file exactly and be unique). "
    "For multi-step work, plan and tick off steps with update_tasks. "
    "Every edit needs the user's approval. Do not guess file contents. When finished, summarize briefly. "
    "If a tool says a file is BLOCKED, do not work around it; tell the user."
)
EDIT_STATUS = {"pending": tr("⏳ oczekuje"), "applied": tr("✓ zastosowano"), "rejected": tr("✗ odrzucono"),
               "undone": tr("↶ cofnięto"), "failed": tr("! błąd")}


PLAN_TOOLS = ("kicad_pins", "list_dir", "api_summary", "read_file", "search", "find_code", "read_log", "use_skill")
THINK_LIMIT = 6000           # tokens of thinking for one step before it is asked again without
PLAN_PROMPT = ("PLAN MODE. Do not change any file. Read what you need, then answer with a short numbered plan: "
               "which files change and how, and what could go wrong. Then stop and wait.")


class InputBox(QPlainTextEdit):
    submitted = pyqtSignal()
    attached = pyqtSignal(list)          # dropped or pasted files (paths)
    pasted = pyqtSignal(object)          # a picture from the clipboard (QImage)
    mentions = None

    def canInsertFromMimeData(self, source):
        return source.hasImage() or source.hasUrls() or super().canInsertFromMimeData(source)

    def insertFromMimeData(self, source):
        files = [u.toLocalFile() for u in source.urls() if u.isLocalFile()] if source.hasUrls() else []
        if files:
            self.attached.emit(files)
        elif source.hasImage():
            self.pasted.emit(source.imageData())
        else:
            super().insertFromMimeData(source)

    def keyPressEvent(self, e):
        if self.mentions is not None and not (e.modifiers() & Qt.KeyboardModifier.ControlModifier) \
                and self.mentions.key(e.key()):
            return
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and \
                e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.submitted.emit()
            return
        super().keyPressEvent(e)


class MainWindow(QMainWindow):
    def __init__(self, cfg, store: SessionStore):
        super().__init__()
        self.setWindowTitle("Grafit")
        self.resize(1360, 780)
        self.cfg, self.store = cfg, store
        self.session = None
        self.worker = None
        self.pending = None          # generation waiting for the model to become ready
        self.project = None
        self.toolbox = None
        self.mcp_servers = {}                # (plugin, name) -> connected ext.Server
        self.mcp_failed = {}                 # (plugin, name) -> what went wrong this time
        self.mcp_connecting = []
        self.kicad_call = None
        self.agent = None                    # (tool call, AgentWorker)
        self.mcp_table = {}                  # tool name the model sees -> (server, tool)
        self.mcp_call = None                 # waiting for consent or for the server
        self.mcp_always = set()              # (chat, tool) the user let run without asking again
        self.ext_job = 0                     # number of the background plugin job we wait for
        self.ext_seq = 0
        self.stop_hooked = False
        self.post_hooks = []                 # tool calls whose PostToolUse hooks still have to run
        self.pre_passed = set()
        self.edits = []              # PendingEdit objects of this project/session
        self.tool_queue = []
        self.awaiting = None         # (call, PendingEdit) waiting for the user's decision
        self.cancel_run = False
        self.steps = 0
        self.recent_calls = []
        self.measured = None         # (VRAM, RAM) bytes of the last started server
        self.launched_vision = False
        self.spawn = QProcess.startDetached
        self.load_after_stop = False  # another model was picked while one was loaded
        self.chat_open = {}          # blocks of the chat the user folded or unfolded
        self.loop_guard, self.looped, self.loop_retried = loopguard.LoopGuard(), False, False
        self.under = None            # the page the settings lie on
        self.page = None             # settings / models / project / logs shown instead of the chat
        self.page_widget = None
        self.run_changed = False     # code changed since the last test/build offer
        self.fix_rounds = 0
        self.auto_check = ""         # "test"/"build" if the user said not to ask again in this chat
        self.checking = None
        self.runner = CommandRunner(self)
        self.runner.finished.connect(self._check_done)
        self.hibernated = None       # {"model": path, "saved": bool, "auto": bool}
        self.slot_worker = None      # saving or restoring the prompt cache
        self.bench_worker = None
        self.comfy_url = comfy.URL
        self.comfy = comfy.ComfyServer(self)
        self.image_job = None        # parameters of the picture being made
        self.image_worker = None
        self.image_status = ""
        self.last_image = ""
        self.image_waited = 0.0
        self.wake_after_image = False
        self.image_timer = QTimer(self, interval=1000)
        self.image_timer.timeout.connect(self._image_wait_comfy)
        self.web_call = None         # (call, args) waiting for permission or for the answer
        self.web_worker = None
        self.web_count = 0
        self.remote_ok = False       # the user confirmed sending data to the network model
        self.quitting = False
        self.tray = None
        self.design = ""             # PCB or UI file changed in this run
        self.prop_script = ""        # prop script changed in this run, waiting to be built
        self.summary_worker = None
        self.after_summary = None    # generation to start once the history is summarized
        self.task_no = 0
        self.file_cache = None       # project files for @ completion
        self.watch_seen = set()      # watched programs already running when the model started
        self.stats = diagnostics.Stats(self.store.dir.parent / "stats.json")
        self.chunks = 0
        self.requests = deque(maxlen=200)     # finished model calls, for the monitor page
        self.ctx_used = 0
        self.launched = None         # profile actually running (for remembering)
        self.t_start = 0.0
        self.dirty = False
        self.logs = None
        self.downloads = Downloads(self)
        self.news_text = ""
        self.downloads.watchers.append(self._downloads_badge)
        self.gpu_total = 0.0         # GiB of video memory, 0 until it is known
        self.server = srv.LlamaServer(self)
        self.server.state_changed.connect(self.on_state)
        theme.use(cfg.data.get("theme"))         # the style sheet itself is applied at start, in __main__
        self._build_ui()
        self._shortcuts()

        self.watch_timer = QTimer(self, interval=8000)
        self.watch_timer.timeout.connect(self._watch)
        self.apply_watch_settings()
        self.render_timer = QTimer(self, interval=80)
        self.render_timer.timeout.connect(self._tick)
        self.render_timer.start()
        self.save_timer = QTimer(self, interval=1000)
        self.save_timer.timeout.connect(self._autosave)
        self.save_timer.start()
        self.news_card = None
        self.shell = Shell(self)
        self.recording, self.transcribing = None, False
        self.record_timer = QTimer(self, singleShot=True)
        self.record_timer.timeout.connect(self.toggle_dictation)
        self.planning = False                # the current request may only read and answer with a plan
        self.restore_id = restore.new_id()
        self.editing = None                  # (session id, index) of a message being rewritten
        self.play_seen = 0                   # how far Editor.log was read for Play mode errors
        self.unity_project = False
        self.unity_mark = None               # size of Editor.log before the model's first script change
        self.unity_since = 0.0
        self.unity_timer = QTimer(self, interval=3000)
        self.unity_timer.timeout.connect(self._unity_poll)

        self.gpu = GpuPoller(self)
        self.gpu.updated.connect(self._on_gpu)
        self.gpu.start()
        self._gpu_text = "VRAM: —"
        self._refresh_profiles()
        self.on_state(srv.STOPPED, "")
        self._update_option_chips()
        self._refresh_projects()
        self.changes.set_project(None)
        self._sync_panel()
        lp = cfg.data.get("last_project", "")
        if lp and Path(lp).is_dir():
            self.open_project(lp)
        else:
            self._refresh_sessions()
            self._select_first_session()
        self._startup_hints()

    # ---------- startup
    def _startup_hints(self):
        hints = []
        if not shutil.which(self.cfg.data["server_binary"]):
            found = discovery.find_binaries()
            if found:
                self.cfg.data["server_binary"] = found[0]
                self.cfg.save()
                hints.append(tr("Wykryto llama-server: %s (w Ustawieniach sprawdź, czy widzi GPU).") % found[0])
            else:
                hints.append(tr("Nie znaleziono llama-server. Ustawienia → Aplikacja → Wykryj automatycznie."))
        if not self.profile().get("model_path"):
            hints.append(tr("Wybierz model na dole pola wpisywania."))
        if hints:
            self.lbl_stats.setText("  ".join(hints))

    # ---------- UI
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        self.model_panel = ModelPanel(self)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.pill = QLabel("", objectName="pill")
        self.lbl_mem = QLabel("", objectName="muted")

        body = QSplitter()
        body.setChildrenCollapsible(False)
        side = self._build_sidebar()

        center = QWidget()
        c = QVBoxLayout(center)
        c.setContentsMargins(24, 8, 24, 16)
        top = QHBoxLayout()
        top.addWidget(self.pill)
        top.addWidget(self.lbl_mem)
        top.addStretch(1)
        self.btn_sleep = QPushButton(tr("Hibernuj"), objectName="chip")
        self.btn_sleep.setToolTip(tr("Zapisz cache, zwolnij VRAM i RAM; wróć bez liczenia kontekstu od nowa"))
        self.btn_sleep.clicked.connect(self.toggle_hibernation)
        self.btn_sleep.hide()
        top.addWidget(self.btn_sleep)
        for name, tip, slot in (("panel", tr("Roadmapa, zmiany i podglądy"), self.toggle_panel),
                                ("settings", tr("Ustawienia"), self.open_settings)):
            btn = QPushButton("", objectName="iconbtn")
            btn.setIcon(icon(name))
            btn.setToolTip(tip)
            btn.clicked.connect(lambda _=False, f=slot: f())
            top.addWidget(btn)
        c.addLayout(top)
        self.top_space = QWidget()
        c.addWidget(self.top_space, 4)
        self.greeting = QLabel("", objectName="greeting")
        self.greeting.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.greeting.setWordWrap(True)
        c.addWidget(self.greeting)
        self.chat = QTextBrowser(objectName="chat")
        self.chat.setFrameShape(QFrame.Shape.NoFrame)
        self.chat.setOpenLinks(False)
        self.chat.anchorClicked.connect(self._link)
        self.stats_card = StatsPopup(self)
        self.chat.document().setDefaultStyleSheet(theme.chat_css())
        c.addWidget(self.chat, 100)
        self.follow, self.rendering, self.rendered = True, False, None
        self.viewing, self.view_note = None, ""
        self.think_note, self.thinking_off, self.overthought, self.think_tokens = "", False, False, 0
        self.prompt_progress, self.t_first = {}, 0.0
        bar = self.chat.verticalScrollBar()
        bar.valueChanged.connect(self._chat_scrolled)
        bar.rangeChanged.connect(self._chat_grew)
        bar.sliderReleased.connect(self._chat_released)

        column = QWidget()
        column.setMaximumWidth(860)
        col = QVBoxLayout(column)
        col.setContentsMargins(0, 0, 0, 0)
        self.viewbar = ActionBar()                  # shown while looking at a chat that is not being worked on
        col.addWidget(self.viewbar)
        self.ask = ActionBar()
        col.addWidget(self.ask)
        self.mentions = MentionList()
        self.mentions.chosen.connect(self._insert_mention)
        col.addWidget(self.mentions)
        card = self.composer = QFrame(objectName="card")
        b = QVBoxLayout(card)
        b.setContentsMargins(14, 10, 14, 10)
        self.input = InputBox(objectName="prompt")
        self.input.setPlaceholderText(tr("Zapytaj o cokolwiek  (@ dodaje plik)"))
        self.input.setFixedHeight(56)
        self.input.submitted.connect(self.send)
        self.input.attached.connect(self.attach_files)
        self.input.pasted.connect(self.attach_image)
        self.input.mentions = self.mentions
        self.input.textChanged.connect(self._mention_update)
        self.pictures = []
        self.strip = PictureStrip()
        self.strip.opened.connect(self.preview_picture)
        self.strip.removed.connect(self._drop_picture)
        b.addWidget(self.strip)
        b.addWidget(self.input)
        row = QHBoxLayout()
        row.setSpacing(2)
        self.btn_add = QPushButton("+", objectName="chip")
        self.btn_add.setToolTip(tr("Dodaj plik z projektu (@)"))
        self.btn_add.clicked.connect(self.add_file)
        row.addWidget(self.btn_add)
        row.setSpacing(5)
        self.mode_box = PillCombo(tr("Zmiany: "), self._mode_short)
        self.mode_box.addItems([tr("Pytaj o zmiany"), tr("Automatycznie")])
        self.mode_box.setToolTip(tr("Czy zmiany w plikach czekają na Twoją zgodę (w tej sesji)"))
        self.mode_box.activated.connect(self._mode_picked)
        row.addWidget(self.mode_box)
        self.kind_box = PillCombo(tr("Praca: "))
        self.kind_box.setToolTip(tr("Rodzaj pracy. „Auto” rozpoznaje z Twojej wiadomości: kod, prop 3D, interfejs (UI) albo płytka PCB."))
        for text, value in ((tr("Auto"), -1), (tr("Kod"), workkind.CODE), (tr("Prop 3D"), workkind.PROP),
                            ("UI", workkind.UI), ("PCB", workkind.PCB)):
            self.kind_box.addItem(text, value)
        row.addWidget(self.kind_box)
        self.kind_box.currentIndexChanged.connect(lambda _: self._update_buttons())
        row.addSpacing(8)
        self.btn_plan = self._toggle("Plan", tr("Tryb planu: model najpierw opisuje, co zrobi, i nie zmienia plików"))
        row.addWidget(self.btn_plan)
        self.btn_search = self._toggle(tr("Szukaj"), tr("Internet dla modelu (o każde wejście pyta, chyba że ustawisz inaczej)"))
        self.btn_search.clicked.connect(self.toggle_search)
        row.addWidget(self.btn_search)
        self.btn_tools = self._toggle(tr("Narzędzia"), tr("Narzędzia: czytanie, szukanie i zmiany plików w projekcie"))
        self.btn_tools.setChecked(bool(self.cfg.data.get("tools_on", True)))
        self.btn_tools.clicked.connect(self.toggle_tools)
        row.addWidget(self.btn_tools)
        row.addStretch(1)
        self.where_box = PillCombo()
        self.where_box.addItems([tr("Lokalny"), tr("Sieciowy")])
        self.where_box.activated.connect(self._where_picked)
        self.profile_box = PillCombo()
        self.profile_box.currentIndexChanged.connect(self._profile_changed)
        self.btn_model = QPushButton(tr("Wybierz model  ▾"), objectName="chip")
        self.btn_model.clicked.connect(self.show_model_menu)
        self.lbl_vision = QLabel("", objectName="muted")
        self.lbl_vision.hide()
        self.where_box.currentIndexChanged.connect(lambda _: self._update_vision())
        self.btn_mic = QPushButton("", objectName="chip")
        self.btn_mic.setIcon(icon("mic"))
        self.btn_mic.setToolTip(tr("Dyktuj (kliknij, mów, kliknij jeszcze raz)"))
        self.btn_mic.clicked.connect(self.toggle_dictation)
        self.btn_send = QPushButton("↑", objectName="send")
        self.btn_send.setToolTip(tr("Wyślij (Ctrl+Enter)"))
        self.btn_send.clicked.connect(self.send)
        self.btn_stop = QPushButton("■", objectName="send")          # takes the place of "send" while working
        self.btn_stop.setToolTip(tr("Stop (Ctrl+.)"))
        self.btn_stop.clicked.connect(self.stop_generation)
        self.btn_cont = QPushButton(tr("Kontynuuj"), objectName="chip")
        self.btn_cont.clicked.connect(self.continue_generation)
        for w in (self.btn_cont, self.btn_mic, self.btn_stop, self.btn_send):
            row.addWidget(w)
        b.addLayout(row)
        col.addWidget(card)
        chips = QHBoxLayout()
        host = QLabel("  %s" % socket.gethostname().split(".")[0], objectName="muted")
        host.setToolTip(tr("Model i pliki są na tym komputerze"))
        chips.addWidget(host)
        self.btn_project = QPushButton(tr("  Wybierz projekt"), objectName="chip")
        self.btn_project.setIcon(icon("folder", "#9a9a9a"))
        self.btn_project.clicked.connect(self.open_project_dialog)
        chips.addWidget(self.btn_project)
        chips.addWidget(self.lbl_vision)
        chips.addStretch(1)
        for w in (self.where_box, self.profile_box, self.btn_model):     # which model answers
            chips.addWidget(w)
        col.addLayout(chips)
        wrap = QHBoxLayout()
        wrap.addStretch(1)
        wrap.addWidget(column, 200)
        wrap.addStretch(1)
        c.addLayout(wrap)
        foot = QHBoxLayout()
        self.lbl_stats = QLabel("", objectName="muted")
        self.lbl_stats.setWordWrap(True)
        self.lbl_ctx = QLabel("", objectName="muted")
        foot.addWidget(self.lbl_stats, 1)
        foot.addWidget(self.lbl_ctx)
        self.btn_compact = QPushButton(tr("Streść"), objectName="chip")
        self.btn_compact.setToolTip(tr("Zastąp starszą część czatu streszczeniem (dla modelu)"))
        self.btn_compact.clicked.connect(lambda: self.compact())
        self.btn_compact.hide()
        foot.addWidget(self.btn_compact)
        self.btn_export = QPushButton(tr("Zapisz czat"), objectName="chip")
        self.btn_export.setToolTip(tr("Zapisz ten czat jako plik tekstowy (.md) w Dokumentach"))
        self.btn_export.clicked.connect(lambda: self.export_chat())
        self.btn_export.hide()
        foot.addWidget(self.btn_export)
        self.btn_play = QPushButton(tr("Błędy z gry"), objectName="chip")
        self.btn_play.setToolTip(tr("Pokaż błędy z trybu Play (Editor.log) i przekaż je modelowi"))
        self.btn_play.clicked.connect(lambda: self.play_errors())
        self.btn_play.hide()
        foot.addWidget(self.btn_play)
        self.btn_kicad = QPushButton(tr("Sprawdź w KiCad"), objectName="chip")
        self.btn_kicad.setToolTip(tr("ERC schematów i DRC płytek z projektu (KiCad 8 lub nowszy)"))
        self.btn_kicad.clicked.connect(lambda: self.check_kicad())
        self.btn_kicad.hide()
        foot.addWidget(self.btn_kicad)
        c.addLayout(foot)
        self.bottom_space = QWidget()
        c.addWidget(self.bottom_space, 5)

        self.tasks = TaskCard()
        self.tasks.toggled.connect(self._task_toggled)
        edits_page = QWidget()
        ch = QVBoxLayout(edits_page)
        ch.setContentsMargins(0, 4, 0, 0)
        self.edit_list = QListWidget()
        self.edit_list.setMaximumHeight(150)
        self.edit_list.currentRowChanged.connect(self._show_edit)
        ch.addWidget(self.edit_list)
        self.diff = QTextBrowser()
        ch.addWidget(self.diff, 1)
        erow = QHBoxLayout()
        self.btn_ok = QPushButton(tr("Zatwierdź"), objectName="primary")
        self.btn_ok.clicked.connect(self.approve_edit)
        self.btn_no = QPushButton(tr("Odrzuć"))
        self.btn_no.clicked.connect(self.reject_edit)
        self.btn_undo = QPushButton(tr("Cofnij"))
        self.btn_undo.clicked.connect(self.undo_edit)
        for w in (self.btn_ok, self.btn_no, self.btn_undo):
            erow.addWidget(w)
        ch.addLayout(erow)
        self.btn_undo_task = QPushButton(tr("Cofnij całe zadanie"))
        self.btn_undo_task.clicked.connect(self.undo_task)
        ch.addWidget(self.btn_undo_task)
        self.changes = SidePanel(self.tasks, edits_page)
        self.changes.setMinimumWidth(280)
        self.changes.setVisible(False)

        body.addWidget(side)
        self.pages = QStackedWidget()
        self.pages.addWidget(center)
        body.addWidget(self.pages)
        body.addWidget(self.changes)
        body.setStretchFactor(1, 1)
        body.setSizes([240, 760, 360])
        outer.addWidget(body, 1)
        self._update_buttons()
        self._update_edit_buttons()

    def _nav(self, text, name, slot):
        btn = QPushButton("  " + text, objectName="nav")
        if name:
            btn.setIcon(icon(name))
            btn.setIconSize(QSize(18, 18))
        btn.clicked.connect(lambda _=False: slot())
        return btn

    def _build_sidebar(self):
        side = QFrame(objectName="side")
        s = QVBoxLayout(side)
        s.setContentsMargins(10, 12, 10, 10)
        s.setSpacing(2)
        brand = QHBoxLayout()
        brand.addWidget(QLabel("Grafit", objectName="brand"))
        brand.addStretch(1)
        find = QPushButton("", objectName="iconbtn")
        find.setIcon(icon("search"))
        find.setToolTip(tr("Szukaj w czatach"))
        find.clicked.connect(self.toggle_chat_search)
        brand.addWidget(find)
        s.addLayout(brand)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Szukaj w czatach…"))
        self.search.textChanged.connect(self._filter_sessions)
        self.search.hide()
        s.addWidget(self.search)
        s.addWidget(self._nav(tr("Nowy czat"), "new", self.new_session))
        s.addWidget(self._nav(tr("Centrum modeli"), "model", self.open_library))
        s.addWidget(self._nav(tr("Pluginy"), "plugin", self.open_plugins))
        s.addWidget(self._nav(tr("Obrazy"), "image", self.open_images))
        s.addWidget(self._nav("Git", "git", self.open_git))
        s.addWidget(self._nav("Terminal", "terminal", self.open_terminal))
        s.addWidget(self._nav("Monitor", "chart", self.open_monitor))
        self.nav_downloads = self._nav(tr("Pobieranie"), "download", self.open_downloads)
        s.addWidget(self.nav_downloads)
        s.addSpacing(14)
        head = QHBoxLayout()
        head.addWidget(QLabel(tr("Projekty"), objectName="muted"))
        head.addStretch(1)
        add = QPushButton("+", objectName="iconbtn")
        add.setToolTip(tr("Otwórz folder projektu"))
        add.clicked.connect(lambda _=False: self.open_project_dialog())
        head.addWidget(add)
        s.addLayout(head)
        self.no_projects = QLabel(tr("  Brak projektów"), objectName="muted")
        s.addWidget(self.no_projects)
        self.projects = QListWidget()
        self.projects.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.projects.itemClicked.connect(
            lambda it: QTimer.singleShot(0, lambda p=it.data(Qt.ItemDataRole.UserRole): self._pick_project(p)))
        s.addWidget(self.projects)
        s.addSpacing(10)
        head = QHBoxLayout()
        head.addWidget(QLabel(tr("Ostatnie"), objectName="muted"))
        head.addStretch(1)
        trash = QPushButton("", objectName="iconbtn")
        trash.setIcon(icon("trash", "#9a9a9a", 14))
        trash.setToolTip(tr("Usuń ten czat"))
        trash.clicked.connect(lambda _=False: self.delete_session())
        pencil = QPushButton("✎", objectName="iconbtn")
        pencil.setToolTip(tr("Zmień nazwę czatu (dwuklik)"))
        pencil.clicked.connect(lambda _=False: self.rename_session())
        head.addWidget(pencil)
        head.addWidget(trash)
        s.addLayout(head)
        self.list = QListWidget()
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self._session_picked)
        self.list.itemClicked.connect(lambda _: self.close_page())
        self.list.setEditTriggers(QListWidget.EditTrigger.NoEditTriggers)
        self.list.itemDoubleClicked.connect(self.rename_session)
        self.list.itemChanged.connect(self._renamed)
        s.addWidget(self.list, 1)
        foot = QHBoxLayout()
        try:
            user = getpass.getuser()
        except (OSError, KeyError):
            user = "Grafit"
        avatar = QLabel(user[:1].upper(), objectName="user")
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setFixedSize(30, 30)
        foot.addWidget(avatar)
        self.user_name, self.announced = user, ""
        self.lbl_version = QLabel("%s\nGrafit %s" % (user, __version__), objectName="muted")
        foot.addWidget(self.lbl_version, 1)
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(
            lambda: self.cfg.data.get("check_updates", True) and self.check_updates_quietly())
        self.update_timer.start(30 * 60 * 1000)
        gear = QPushButton("", objectName="iconbtn")
        gear.setIcon(icon("settings"))
        gear.setToolTip(tr("Ustawienia"))
        gear.clicked.connect(lambda _=False: self.open_settings())
        foot.addWidget(gear)
        s.addLayout(foot)
        side.setMinimumWidth(230)
        side.setMaximumWidth(300)
        return side

    def _set_empty(self, empty: bool):
        """Empty chat: greeting with the input in the middle, like a fresh page."""
        self.greeting.setVisible(empty)
        self.top_space.setVisible(empty)
        self.bottom_space.setVisible(empty)
        self.chat.setVisible(not empty)

    # ---------- helpers
    @property
    def busy(self) -> bool:
        return bool(self.worker or self.pending or self.tool_queue or self.awaiting or self.runner.running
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

    # ---------- server
    def toggle_server(self):
        self.load_after_stop = False
        if self.server.state in (srv.LOADING, srv.READY):
            self.pending = None
            self.hibernated = None
            self.server.stop()
        elif self.server.state != srv.STOPPING:
            self._start_server()

    def _start_server(self):
        p = self.profile()
        gpu = budget.gpu_memory() if p.get("memory_mode") == "budget" else None
        size = budget.model_size(p["model_path"]) if p.get("model_path") else 0
        eff, notes = budget.effective_profile(p, gpu, size)
        self.launched = copy.deepcopy(p)
        slots = data_dir() / "slots"
        slots.mkdir(parents=True, exist_ok=True)
        eff["slot_dir"] = str(slots)
        if eff.get("vision"):
            eff["mmproj_path"] = eff.get("mmproj") or discovery.find_mmproj(eff.get("model_path") or "")
            if not eff["mmproj_path"]:
                notes.append(tr("Wizja włączona, ale nie ma pliku mmproj obok modelu."))
        if eff.get("chat_template"):
            template = data_dir() / "chat_template.jinja"
            template.write_text(eff["chat_template"], encoding="utf-8")
            eff["chat_template_file"] = str(template)
        self.launched_vision = bool(eff.get("mmproj_path"))
        if notes:
            self.lbl_stats.setText("  ".join(notes))
        self.server.start(eff, self.cfg.data["server_binary"])

    def on_state(self, state, detail):
        self.pill.setText(STATE_TEXT[state])
        self.pill.setProperty("state", state)
        self.pill.style().unpolish(self.pill)
        self.pill.style().polish(self.pill)
        if state == srv.STOPPED and self.load_after_stop:
            self.load_after_stop = False
            QTimer.singleShot(0, self._start_server)
        QTimer.singleShot(0, self._update_model_chip)
        self._update_sleep_button()
        if state == srv.STOPPED and self.image_job and not self.image_worker and self.hibernated is not None \
                and not self.image_timer.isActive():
            QTimer.singleShot(0, self._image_start_comfy)
        if state == srv.READY and self.server.proc is not None:
            self.measured = estimate.process_memory(int(self.server.proc.processId()))
        if state == srv.ERROR:
            self.pending = None
            tail = "\n".join(list(self.server.lines)[-60:]).lower()
            if "out of memory" in tail or "failed to allocate" in tail or "fit" in tail and "failed" in tail:
                detail += tr(" Wygląda na brak pamięci: zmniejsz kontekst lub limit VRAM albo zamknij inne programy na GPU.")
            self.lbl_stats.setText(detail)
        if state == srv.STOPPED and self.worker:
            self.worker.stop()
        if state == srv.READY:
            self.watch_seen = self._watched_now() if self.cfg.data.get("auto_hibernate") else set()
            if self._restore_cache():
                self._update_buttons()
                return
        if state == srv.READY and self.pending and not self.worker:
            mode, self.pending = self.pending, None
            self._start_worker(mode)
        self._update_sleep_button()
        self._update_buttons()

    # ---------- pages inside the main window
    def show_page(self, title, widget, on_done=None, bare=False):
        over = isinstance(widget, SettingsDialog)          # settings keep what is under them
        if over:
            if isinstance(self.page_widget, SettingsDialog):
                self.leave_page()
        else:
            self.close_page()
        self.model_panel.close_panel()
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
            host = self.centralWidget()
            page = Overlay(host, self.pages, page, self.leave_page)
            self.page, self.page_widget = page, widget
        else:
            self.page, self.page_widget = page, widget
            self.pages.addWidget(page)
            self.pages.setCurrentWidget(page)
            self.changes.setVisible(False)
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
            self.pages.removeEventFilter(page)
            if hasattr(self.page_widget, "sync"):
                self.page_widget.sync()
        else:
            self.page, self.page_widget = None, None
            self.pages.setCurrentIndex(0)
            self.pages.removeWidget(page)
        self._update_option_chips()
        page.deleteLater()
        self._sync_panel()

    def close_page(self, *_):
        """Back to the chat, however many pages are open."""
        while self.page is not None:
            self.leave_page()

    # ---------- images (ComfyUI); the language model sleeps meanwhile to free VRAM
    def open_images(self):
        self.show_page(tr("Obrazy"), ImagesPage(self))

    def _image_note(self, text):
        self.image_status = text
        self.lbl_stats.setText(text)
        if isinstance(self.page_widget, ImagesPage):
            self.page_widget.sync()

    def generate_image(self, params: dict):
        if self.busy or self.server.state in (srv.LOADING, srv.STOPPING):
            self._image_note(tr("Poczekaj, aż model skończy pracę."))
            return
        if params["seed"] < 0:
            params["seed"] = comfy.random_seed()
        self.image_job = params
        self.wake_after_image = False
        if self.server.state == srv.READY:
            self.image_job = None            # hibernate() refuses while something is running
            self.hibernate()
            self.image_job = params
            if self.hibernated is None:
                self.image_job = None
                self._image_note(tr("Nie udało się uśpić modelu, przerwano."))
                return
            self.wake_after_image = True
            self._image_note(tr("Usypiam model, żeby zwolnić VRAM…"))
        else:
            self._image_start_comfy()
        self._update_buttons()

    def _image_start_comfy(self):
        if self.image_job is None:
            return
        if comfy.alive(self.comfy_url):
            self._image_run()
            return
        folder = comfy.find_comfy(self.cfg.data.get("comfy_dir", ""))
        if not folder:
            self._image_finish([], tr("nie znaleziono ComfyUI (Ustawienia → Narzędzia)"))
            return
        self.comfy.start(folder)
        self.image_waited = time.monotonic()
        self.image_timer.start()
        self._image_note(tr("Uruchamiam ComfyUI…"))

    def _image_wait_comfy(self):
        if comfy.alive(self.comfy_url):
            self.image_timer.stop()
            self._image_run()
        elif self.comfy.proc is None or time.monotonic() - self.image_waited > 240:
            self.image_timer.stop()
            self._image_finish([], tr("ComfyUI się nie uruchomiło: ") + " | ".join(self.comfy.lines[-4:]))

    def _image_run(self):
        p = self.image_job
        try:
            if p["workflow"]:
                flow = comfy.custom_workflow(p["workflow"], p)
            else:
                if not p["checkpoint"]:
                    names = comfy.checkpoints(self.comfy_url)
                    if isinstance(self.page_widget, ImagesPage):
                        self.page_widget.load_checkpoints()
                    if not names:
                        raise ValueError(tr("brak modelu obrazów. Pobierz SD 1.5:\n") + comfy.CHECKPOINT_COMMAND)
                    p["checkpoint"] = names[0]
                flow = comfy.build_workflow(p)
            target = comfy.output_dir(self.project.root if self.project else None)
            if self.project:
                self.project.resolve(str(target))       # no link leading out of the project
        except (OSError, ValueError, KeyError, ToolError) as e:
            self._image_finish([], str(e))
            return
        w = comfy.GenerateWorker(flow, target, self.comfy_url, self)
        w.done.connect(self._image_finish)
        self.image_worker = w
        w.start()
        self._image_note(tr("Generuję obraz (ziarno %d)…") % p["seed"])

    def _image_finish(self, paths, error):
        w, self.image_worker = self.image_worker, None
        if w:
            w.wait(5000)
            w.deleteLater()
        self.image_timer.stop()
        self.image_job = None
        if paths:
            self.last_image = paths[0]
            self._image_note(tr("Zapisano: %s") % paths[0])
            self._notify(tr("Obraz gotowy."))
        else:
            self._image_note(tr("Nie wygenerowano: %s") % error)
        if self.wake_after_image and self.hibernated is not None and self.server.state in (srv.STOPPED, srv.ERROR):
            self.wake_after_image = False
            self._start_server()
        self._update_buttons()

    def stop_image(self):
        if self.image_worker:
            self.image_worker.cancel()
        elif self.image_job:
            self._image_finish([], tr("przerwano"))

    def open_monitor(self):
        self.show_page("Monitor", MonitorPage(self))

    def open_diagnostics(self):
        self._open_tool(tr("Diagnostyka"))

    def _update_sleep_button(self):
        st = self.server.state
        asleep = self.hibernated is not None and st in (srv.STOPPED, srv.ERROR)
        self.btn_sleep.setText(tr("Wybudź") if asleep else tr("Hibernuj"))
        self.btn_sleep.setVisible(asleep or st == srv.READY)
        self.btn_sleep.setEnabled(not self.busy)
        if asleep:
            self.pill.setText(tr("Uśpiony"))

    def toggle_hibernation(self):
        if self.hibernated is not None and self.server.state in (srv.STOPPED, srv.ERROR):
            self._start_server()
        elif self.server.state == srv.READY:
            self.hibernate()

    def hibernate(self, auto=False):
        if self.busy or self.server.state != srv.READY or not self.launched:
            return
        p = self.launched
        self.hibernated = {"model": p.get("model_path"), "saved": False, "auto": auto}
        self.lbl_stats.setText(tr("Hibernacja: zapisuję cache…"))
        self._slot(p, "save", self._saved)

    def _slot(self, p, action, done):
        w = engine.SlotWorker(p["host"], p["port"], action, self)
        w.done.connect(done)
        self.slot_worker = w
        w.start()
        self._update_sleep_button()
        self._update_buttons()

    def _end_slot(self):
        w, self.slot_worker = self.slot_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()

    def _saved(self, ok, detail):
        self._end_slot()
        if self.hibernated is None:
            return
        self.hibernated["saved"] = ok
        self.stats.add(hibernations=1)
        self.lbl_stats.setText(tr("Model uśpiony, pamięć zwolniona. ") +
                               (tr("Cache zapisany (%s).") % detail if ok else
                                tr("Cache się nie zapisał (%s), po wybudzeniu kontekst policzy się od nowa.") % detail[:80]))
        self.server.stop()

    def _restore_cache(self) -> bool:
        """After a start: load the saved cache if it belongs to this model. True while restoring."""
        h = self.hibernated
        if h is None:
            return False
        self.hibernated = None
        if not h["saved"] or not self.launched or self.launched.get("model_path") != h["model"]:
            return False
        self.lbl_stats.setText(tr("Wybudzanie: wczytuję cache…"))
        self._slot(self.launched, "restore", self._restored)
        return True

    def _restored(self, ok, detail):
        self._end_slot()
        self.lbl_stats.setText(tr("Wybudzono, cache wczytany (%s).") % detail if ok else
                               tr("Wybudzono bez cache: %s") % detail[:100])
        try:
            (data_dir() / "slots" / engine.SLOT_FILE).unlink()
        except OSError:
            pass
        self._update_sleep_button()
        if self.pending and not self.worker and self.server.state == srv.READY:
            mode, self.pending = self.pending, None
            self._start_worker(mode)
        self._update_buttons()

    # ---------- watched GPU programs
    def apply_watch_settings(self):
        if self.cfg.data.get("auto_hibernate"):
            if not self.watch_timer.isActive():
                self.watch_seen = self._watched_now()
                self.watch_timer.start()
        else:
            self.watch_timer.stop()

    def _watched_now(self) -> set:
        names = self.cfg.data.get("watch_programs", "").split(",")
        return diagnostics.watched_running(diagnostics.gpu_processes(), names)

    def _watch(self):
        now = self._watched_now()
        started = now - self.watch_seen
        asleep_auto = bool(self.hibernated and self.hibernated["auto"])
        if started and self.server.state == srv.READY and not self.busy:
            self.lbl_stats.setText(tr("Uruchomiono %s, usypiam model.") % ", ".join(sorted(started)))
            self.hibernate(auto=True)
        elif started and self.server.state == srv.READY:
            return                               # busy: look again on the next tick
        elif not now and asleep_auto and not self.image_job and self.cfg.data.get("auto_wake") and self.server.state == srv.STOPPED:
            self._start_server()
        self.watch_seen = now

    # ---------- speed test
    def run_benchmark(self):
        page = self._tool_page(DiagnosticsPage)
        if self.busy or self.server.state != srv.READY or not self.launched:
            if page:
                page.bench_status.setText(tr("Najpierw uruchom model i poczekaj, aż skończy pracę."))
            return
        p = self.launched
        w = engine.BenchWorker(p["host"], p["port"], self)
        w.done.connect(self._bench_done)
        self.bench_worker = w
        w.start()
        if page:
            page.bench_status.setText(tr("Mierzę…"))
        self._update_buttons()

    def _bench_done(self, result, error):
        w, self.bench_worker = self.bench_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        if result:
            gpu = diagnostics.gpu_status()
            result.update(profile=self.launched["name"], ctx=self.server.n_ctx or self.launched.get("ctx", 0),
                          vram=round(gpu["used"], 1) if gpu else None, date=time.strftime("%Y-%m-%d"))
            self.cfg.data["benchmarks"] = (self.cfg.data.get("benchmarks", []) + [result])[-12:]
            self.cfg.save()
        page = self._tool_page(DiagnosticsPage)
        if page:
            page.bench_status.setText(tr("Błąd pomiaru: %s") % error if error else tr("Gotowe."))
            page.show_benchmarks()
        self._update_buttons()

    def open_settings(self, section: str = ""):
        d = SettingsDialog(self.cfg, self)
        if not isinstance(section, str):
            section = ""

        def done(result):
            if not (result and d.mode):
                d.appearance.revert()                  # the preview was only a preview
                return
            self.cfg.data["server_binary"] = d.binary_path()
            self.cfg.save()
            self.lbl_stats.setText(tr("Zapisano ustawienia."))
        self.show_page(tr("Ustawienia"), d, done, bare=True)
        d.sections.open(section)

    def open_model_settings(self, path=None):
        """Settings and profiles of one model (the selected one when none is given), in the model panel."""
        if not isinstance(path, str):
            path = self.profile().get("model_path", "")
        self.close_page()
        loaded = bool(self.launched) and self.launched.get("model_path") == path
        self.model_panel.show_settings(path, self.composer, self.measured if loaded else None)

    def settings_in_hub(self, hub, path: str):
        """A model's settings inside the model hub, without leaving it."""
        loaded = bool(self.launched) and self.launched.get("model_path") == path
        d = ModelSettingsDialog(self.cfg, hub, self.measured if loaded else None, path)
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
        self.cfg.store_model_profiles(path, drafts, chosen)
        self.cfg.remember_model(drafts[chosen], None, time.strftime("%Y-%m-%d"))
        self.cfg.save()
        self._refresh_profiles()
        d._refresh_profile_list()
        running = self.server.state in (srv.LOADING, srv.READY) and self.launched \
            and self.launched.get("model_path") == path
        self.lbl_stats.setText(tr("Zapisano ustawienia modelu.")
                               + (tr(" Zadziałają po ponownym wczytaniu.") if running and mode == "save" else ""))
        if mode == "load":
            self.model_panel.close_panel()
            self.use_profile(path, drafts[chosen]["name"])

    def use_profile(self, path: str, name: str):
        """Load the model with this profile of it (again, when it runs with other settings)."""
        if self.busy:
            self.lbl_stats.setText(tr("Poczekaj, aż model skończy pracę, albo kliknij Stop."))
            return
        self.cfg.data["model_profile"][path] = name
        if self.profile().get("model_path") == path:
            self.cfg.active_index = self.cfg.profile_index(path)
        else:
            self.cfg.select_model(path)
        self.cfg.save()
        self._refresh_profiles()
        running = self.server.state in (srv.LOADING, srv.READY) and self.launched \
            and self.launched.get("model_path") == path
        same = running and all(self.launched.get(k) == v for k, v in self.profile().items() if k != "remember")
        self.load_model(path, reload=bool(running and not same))

    def open_logs(self):
        self._open_tool(tr("Logi"))

    # ---------- pages that live inside the settings
    def tool_pages(self) -> list:
        return [(tr("Co nowego"), "logs", lambda: self._embed(news.NewsPage(self.news_text or news.local(), self))),
                (tr("Instrukcja"), "logs", lambda: self._embed(HelpPage(self))),
                (tr("Dyktowanie"), "mic", lambda: self._embed(VoicePage(self))),
                (tr("Punkty przywracania"), "folder", lambda: self._embed(RestorePage(self))),
                (tr("Kopia zapasowa"), "folder", lambda: self._embed(BackupPage(self))),
                (tr("Diagnostyka"), "chart", lambda: self._embed(DiagnosticsPage(self))),
                (tr("Logi"), "terminal", lambda: self._embed(LogsDialog(self.server, self))),
                (tr("Testy"), "chart", lambda: self._embed(TestingPage(self)))]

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
        self.show_page(tr("Pobieranie"), DownloadsPage(self))

    def _downloads_badge(self):
        d = self.downloads
        text = tr("Pobieranie")
        if d.running:
            text += " · %d%%" % (100 * d.done_bytes / d.total if d.total else 0)
            if d.queue:
                text += " (+%d)" % len(d.queue)
        self.nav_downloads.setText("  " + text)

    def _refresh_profiles(self):
        self.profile_box.blockSignals(True)
        self.profile_box.clear()
        for i in self.cfg.profiles_of(self.profile().get("model_path", "")):
            self.profile_box.addItem(self.cfg.profiles[i]["name"], i)
        self.profile_box.setCurrentIndex(self.profile_box.findData(self.cfg.active_index))
        self.profile_box.blockSignals(False)
        self._update_model_chip()
        self._update_option_chips()

    def _update_option_chips(self):
        mode = self.cfg.data["web"].get("mode", "off")
        self.btn_search.setChecked(mode != "off")
        r = self.cfg.data["remote"]
        configured = bool(r.get("url") and r.get("model"))
        self.where_box.setVisible(configured)
        self.profile_box.setVisible(self.profile_box.count() > 1)
        if not configured:
            self.where_box.setCurrentIndex(0)

    def _where_picked(self, index):
        if index != 1:
            self.lbl_stats.setText(tr("Model lokalny."))
            return
        self.where_box.setCurrentIndex(0)

        def yes(_):
            self.remote_ok = True
            self.where_box.setCurrentIndex(1)
            self.lbl_stats.setText(tr("Model sieciowy: czat i czytane pliki idą na zewnętrzny serwer."))
        try:
            e = remote.endpoint(self.cfg.data["remote"])
        except ValueError as ex:
            self.lbl_stats.setText(str(ex))
            return
        if self.remote_ok:
            yes(False)
        else:
            self.ask.ask(tr("Wysyłać czat i treść czytanych plików na %s (model %s)?") % (e["host"], e["model"]),
                         [(tr("Tak, użyj sieciowego"), yes), (tr("Zostań przy lokalnym"), lambda _: None)])

    def _update_model_chip(self):
        path = self.profile().get("model_path", "")
        path = path if path and Path(path).is_file() else ""      # a deleted model is not offered
        st = self.server.state
        asleep = self.hibernated is not None and st in (srv.STOPPED, srv.ERROR)
        name = Path(path).stem.split("-00001-of-")[0] if path else ""
        name = name if len(name) <= 34 else name[:33] + "…"
        if st == srv.LOADING:
            text = tr("Ładowanie: ") + name
        elif st == srv.READY:
            text = name
        elif asleep:
            text = tr("Uśpiony: ") + name
        else:
            text = tr("Wybierz model")
        short = text if len(text) <= 22 else text[:21] + "…"
        self.btn_model.setText(short + "  ▾")
        self.btn_model.setToolTip((tr("Ostatnio wybrany: ") if text == tr("Wybierz model") and path else "") + path)

    def model_files(self) -> list:
        """Models on this computer, plus the selected file when it lives somewhere else."""
        rows = discovery.find_models(discovery.default_model_roots(self.cfg.data["models_dir"]))
        rows = [m for m in rows if m["kind"] == "model"]
        current = self.profile().get("model_path", "")
        if current and all(m["path"] != current for m in rows) and Path(current).is_file():
            rows.append({"path": current, "name": Path(current).stem, "repo": "", "size": 0, "parts": 1,
                         "kind": "model"})
        return rows

    def show_model_menu(self):
        """Picking a model in the panel loads it; there is no separate start button."""
        if self.model_panel.isVisible():
            self.model_panel.close_panel()
        else:
            self.model_panel.open_list(self.model_files(), self.composer)

    def set_vision(self, path: str, on: bool):
        """Turn vision on or off in this model's profile; a running model is loaded again if it changed."""
        self.cfg.select_model(path)
        self.profile()["vision"] = on
        self.cfg.save()
        self._refresh_profiles()
        if self.launched and self.launched.get("model_path") == path and bool(self.launched.get("vision")) != on:
            self.launched = None

    def vision_ready(self, path: str):
        """The projector arrived: switch vision on and reload the model when it is the one running."""
        loaded = self.launched and self.launched.get("model_path") == path \
            and self.server.state in (srv.LOADING, srv.READY) and not self.busy
        if self.profile().get("model_path") == path or loaded:
            self.set_vision(path, True)
            if loaded:
                self.load_model(path, reload=True)
        self.lbl_stats.setText(tr("Wizja pobrana. Możesz wysyłać obrazy."))

    def load_model(self, path: str, reload: bool = False):
        if self.busy:
            self.lbl_stats.setText(tr("Poczekaj, aż model skończy pracę, albo kliknij Stop."))
            return
        msg = ""
        if self.profile().get("model_path") != path:
            msg = self.cfg.select_model(path)
            self.cfg.save()
            self._refresh_profiles()
        self.where_box.setCurrentIndex(0)
        st = self.server.state
        if st in (srv.LOADING, srv.READY) and not reload and self.launched \
                and self.launched.get("model_path") == path:
            self._update_model_chip()
            return
        self.lbl_stats.setText(msg)
        if self.hibernated is not None and (self.hibernated["model"] != path or reload):
            self.hibernated = None
        if st in (srv.LOADING, srv.READY, srv.STOPPING):
            self.hibernated = None
            self.load_after_stop = True
            if st != srv.STOPPING:
                self.server.stop()
        else:
            self._start_server()
        self._update_model_chip()

    def _profile_changed(self, i):
        if i >= 0:
            self.cfg.active_index = self.profile_box.itemData(i)
            self.cfg.data["model_profile"][self.profile().get("model_path", "")] = self.profile()["name"]
            self.cfg.save()
            self._update_model_chip()
            if self.server.state in (srv.LOADING, srv.READY) and self.launched \
                    and self.launched.get("model_path") == self.profile().get("model_path"):
                self.load_model(self.profile()["model_path"], reload=True)

    def _update_ctx(self):
        n_ctx = self.server.n_ctx or self.profile().get("ctx", 0)
        if not self.ctx_used or not n_ctx:
            self.lbl_ctx.setText("")
            return
        pct = 100 * self.ctx_used / n_ctx
        self.lbl_ctx.setText(tr("kontekst %.1fk / %.1fk (%d%%)") % (self.ctx_used / 1000, n_ctx / 1000, pct))
        self.lbl_ctx.setStyleSheet("color:" + theme.c("#e3c58a") if pct >= 80 else "")

    def delete_model(self, path: str) -> str:
        """Remove a downloaded model from the disk; returns why not, or ""."""
        if self.busy:
            return tr("Poczekaj, aż model skończy pracę, albo kliknij Stop.")
        if self.launched and self.launched.get("model_path") == path \
                and self.server.state in (srv.LOADING, srv.READY):
            self.hibernated = None
            self.server.stop()
        try:
            remove.delete_gguf(path, discovery.default_model_roots(self.cfg.data["models_dir"]))
        except OSError as e:
            return str(e)
        self._update_model_chip()
        return ""

    def open_library(self):
        if self.busy:
            return
        cores = os.cpu_count() or 0
        ram = ram_gb()
        dlg = ModelHub(model_rows(self.cfg), self.cfg, self.profile().get("model_path", ""), self,
                       download=DownloadPanel(self), on_delete=self.delete_model,
                       resources=["%.0f GB VRAM" % self.gpu_total if self.gpu_total else "VRAM —",
                                  "%.0f GB RAM" % ram[1] if ram else "RAM —", tr("%d wątków CPU") % cores])

        dlg.on_settings = self.settings_in_hub

        def done(result):
            if not (result and dlg.selected):
                return
            if not dlg.configure:
                self.load_model(dlg.selected)
                return
            self.open_model_settings(dlg.selected)
        self.show_page(tr("Centrum modeli"), dlg, done)

    def open_plugins(self):
        self.show_page(tr("Pluginy"), PluginPage(self))

    # ---------- restart after an update
    def request_restart(self, version: str):
        self.close_page()
        later = tr("Zainstalowano %s. Nowa wersja ruszy przy następnym uruchomieniu.") % version
        if self.busy or self.image_job or self.input.toPlainText().strip():
            self.ask.ask(tr("Zainstalowano %s. Uruchomić Grafit ponownie? Trwająca praca zostanie przerwana, "
                         "a niewysłany tekst zniknie.") % version,
                         [(tr("Uruchom ponownie"), lambda _: self.restart()),
                          (tr("Później"), lambda _: self.lbl_stats.setText(later))])
            return
        self.lbl_stats.setText(tr("Zainstalowano %s. Uruchamiam ponownie…") % version)
        QTimer.singleShot(1500, self.restart)

    def restart(self):
        """Close (which frees the model) and start the freshly installed code."""
        self.quitting = True             # do not just hide to the tray
        if not self.close():
            return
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
            self.lbl_version.setText("%s\n%s" % (self.user_name, tr("⬆ dostępna wersja %s") % latest))
            if latest == self.announced:            # shown once; "Później" means later
                return
            self.announced = latest
            self.lbl_stats.setText(tr("Dostępna aktualizacja %s: Ustawienia → Aktualizacje.") % latest)
            self.show_new_version(latest, changelog)

    def _on_gpu(self, val):
        if val:
            self.gpu_total = val[1]
        self._gpu_text = "VRAM: %.1f / %.1f GB" % val if val else "VRAM: —"
        self._update_mem()

    def _update_mem(self):
        r = ram_gb()
        ram = "RAM: %.1f / %.1f GB" % r if r else "RAM: —"
        self.lbl_mem.setText(self._gpu_text + "   " + ram)

    # ---------- composer and sidebar buttons
    def toggle_search(self):
        web_cfg = self.cfg.data["web"]
        if web_cfg.get("mode", "off") == "off":
            web_cfg["mode"] = web_cfg.get("last_mode") or "ask"
        else:
            web_cfg["last_mode"], web_cfg["mode"] = web_cfg["mode"], "off"
        self.cfg.save()
        self._update_option_chips()

    def toggle_tools(self):
        self.cfg.data["tools_on"] = self.btn_tools.isChecked()
        self.cfg.save()

    def add_file(self):
        if not self.project:
            self.open_project_dialog()
            return
        typed = self.input.toPlainText()
        cursor = self.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input.setTextCursor(cursor)
        self.input.insertPlainText(("" if not typed or typed[-1].isspace() else " ") + "@")
        self.input.setFocus()

    def toggle_chat_search(self):
        self.search.setVisible(self.search.isHidden())
        if self.search.isHidden():
            self.search.clear()
        else:
            self.search.setFocus()

    def _filter_sessions(self, *_):
        needle = self.search.text().strip()
        found = self.store.search(needle) if needle else set()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(needle) and item.data(Qt.ItemDataRole.UserRole) not in found)

    def _refresh_projects(self):
        self.projects.clear()
        found = [r for r in self.cfg.data.get("recent_projects", []) if Path(r).is_dir()][:5]
        for root in found:
            item = QListWidgetItem(Path(root).name)
            item.setData(Qt.ItemDataRole.UserRole, root)
            item.setToolTip(root)
            self.projects.addItem(item)
            if self.project and root == str(self.project.root):
                self.projects.setCurrentItem(item)
        self.projects.setVisible(bool(found))
        self.no_projects.setVisible(not found)
        self.projects.setFixedHeight(sum(max(34, self.projects.sizeHintForRow(i)) for i in range(len(found))) + 4)

    def _pick_project(self, root: str):
        if not self.busy and not (self.project and str(self.project.root) == root):
            self.open_project(root)
        self.close_page()

    # ---------- right panel
    def toggle_panel(self):
        self.cfg.data["right_panel"] = self.changes.isHidden()
        self.cfg.save()
        self._sync_panel()

    def _sync_panel(self):
        """Shown when the user asked for it, by default whenever there is a project or a change."""
        wanted = self.cfg.data.get("right_panel")
        if wanted is None:
            wanted = bool(self.project or self.edits)
        covered = self.page is not None and not (isinstance(self.page, Overlay) and self.under is None)
        self.changes.setVisible(not covered and bool(wanted or self.awaiting))

    # ---------- project
    def open_project_dialog(self):
        if self.busy:
            return
        d = ProjectDialog(self.cfg, self.project, self)

        def done(result):
            if result and d.root:
                self.cfg.save()
                self.open_project(d.root, d.rules)
        self.show_page(tr("Projekt"), d, done)

    def open_project(self, root, rules=None):
        if self.busy:
            return
        try:
            proj = Project(root, rules)
        except (OSError, ValueError) as e:
            self.lbl_stats.setText(tr("Projekt: %s") % e)
            return
        if rules is not None:
            proj.save_rules()
        self._save_now()
        self.project = proj
        self._clear_pictures()
        self.unity_project = is_unity(proj.root)
        self.play_seen = 0
        self.toolbox = ToolBox(proj)
        self.unity_timer.stop()
        self.unity_mark = None
        recent = [r for r in self.cfg.data.get("recent_projects", []) if r != str(proj.root)]
        self.cfg.data["recent_projects"] = ([str(proj.root)] + recent)[:8]
        self.cfg.data["last_project"] = str(proj.root)
        self.cfg.save()
        self.btn_project.setText("  %s · %s" % (proj.name, proj.kind))
        self.close_page()
        self.ask.close_bar()
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self.btn_project.setToolTip("%s\n%s" % (proj.root, proj.kind))
        self.session = self.viewing = None
        self._clear_edits()
        self._refresh_sessions()
        self._select_first_session()
        if proj.rules.get("docs"):
            made = docs.ensure(proj)
            existed = (proj.root / "API_SUMMARY.md").exists()
            if self._update_summary() and not existed:
                made.append("API_SUMMARY.md")
            if made:
                self.lbl_stats.setText(tr("Utworzono w projekcie: ") + ", ".join(made))
        self._refresh_tasks()
        self.changes.show_tab(sidepanel.ROADMAP)
        self._refresh_projects()
        self._sync_panel()

    def _update_summary(self) -> bool:
        if not (self.project and self.project.rules.get("docs")):
            return False
        try:
            self.toolbox.summary.write_file()
            return True
        except (OSError, UnicodeError, ToolError) as e:
            self.lbl_stats.setText(tr("Nie zaktualizowano API_SUMMARY.md: %s") % e)
            return False

    def _clear_edits(self):
        self.edits.clear()
        self.edit_list.clear()
        self.diff.clear()
        self._sync_panel()
        self._update_edit_buttons()

    # ---------- sessions
    def _refresh_sessions(self, select_id=None):
        if self.viewing is not None:
            select_id = self.viewing.id             # the selection stays on what is on screen
        self.list.blockSignals(True)
        self.list.clear()
        for m in self.store.list_meta():
            if m.get("project", "") != self._proj_key():
                continue
            it = QListWidgetItem(("↻ " if m["partial"] else "") + (m["title"] or tr("Sesja")))
            it.setData(Qt.ItemDataRole.UserRole, m["id"])
            self.list.addItem(it)
            if m["id"] == select_id:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)

    def export_chat(self):
        if not self.session or not self.session.messages:
            return
        folder = next((Path.home() / n for n in ("Dokumenty", "Documents") if (Path.home() / n).is_dir()),
                      Path.home() / "Documents") / "Grafit"
        name = re.sub(r"[^\w ._-]", "", self.session.title or tr("czat")).strip(" .")[:60] or tr("czat")
        try:
            folder.mkdir(parents=True, exist_ok=True)
            target, i = folder / (name + ".md"), 1
            while target.exists():
                i += 1
                target = folder / ("%s %d.md" % (name, i))
            target.write_text(markdown(self.session), encoding="utf-8")
        except OSError as e:
            self.lbl_stats.setText(tr("Nie zapisano czatu: %s") % e)
            return
        self.lbl_stats.setText(tr("Czat zapisany: %s") % target)

    # ---------- files dropped or pasted into the message
    def _attach_dir(self) -> Path:
        folder = self.project.ensure_kod() / "attachments"
        folder.mkdir(exist_ok=True)
        ignore = folder / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n", encoding="utf-8")
        self.project.resolve(str(folder))          # not a link leading outside
        return folder

    def _mention(self, rel: str):
        cur = self.input.textCursor()
        lead = "" if not cur.block().text()[:cur.positionInBlock()].strip() else " "
        cur.insertText(lead + attach.quote(rel) + " ")
        self.input.setFocus()

    def attach_files(self, paths: list):
        if not self.project:
            self.lbl_stats.setText(tr("Żeby dodać plik do czatu, najpierw otwórz projekt."))
            return
        for path in paths[:10]:
            source = Path(path)
            try:
                if not source.is_file():
                    raise OSError(tr("to nie jest plik"))
                real = source.resolve()
                if real.is_relative_to(self.project.root):
                    target = real                     # already in the project
                else:                                 # you dropped it, so a copy goes in
                    if source.stat().st_size > attach.MAX_IMAGE:
                        raise OSError(tr("plik większy niż 8 MB"))
                    target = self._attach_dir() / re.sub(r'[^\w ._-]', "_", source.name)
                    shutil.copyfile(source, target)
                if target.suffix.lower() in attach.IMAGE_TYPES:
                    self._add_picture(self.project.rel(target))
                else:
                    self._mention(self.project.rel(target))
            except (OSError, ToolError) as e:
                self.lbl_stats.setText(tr("Nie dodano %s: %s") % (source.name, e))

    def attach_image(self, image):
        if not self.project:
            self.lbl_stats.setText(tr("Żeby wkleić obraz, najpierw otwórz projekt."))
            return
        try:
            target = self._attach_dir() / ("wklejone-%d.png" % int(time.time() * 1000))
            if not image.save(str(target), "PNG"):
                raise OSError(tr("nie udało się zapisać"))
        except (OSError, ToolError, AttributeError) as e:
            self.lbl_stats.setText(tr("Nie dodano obrazu: %s") % e)
            return
        self._add_picture(self.project.rel(target))

    def _add_picture(self, rel: str):
        try:
            path = self.project.resolve(rel)
            if path.stat().st_size > attach.MAX_IMAGE:
                raise OSError(tr("plik większy niż 8 MB"))
            if not pictures.thumb(path):
                raise OSError(tr("to nie jest obraz"))
        except (OSError, ToolError) as e:
            self.lbl_stats.setText(tr("Nie dodano obrazu: %s") % e)
            return
        if rel not in self.pictures:
            self.pictures.append(rel)
        self._show_pictures()
        self.input.setFocus()

    def _drop_picture(self, rel: str):
        self.pictures = [r for r in self.pictures if r != rel]
        self._show_pictures()

    def _clear_pictures(self):
        self.pictures = []
        self._show_pictures()

    def _show_pictures(self):
        items = []
        for rel in self.pictures if self.project else []:
            try:
                items.append((rel, self.project.resolve(rel)))
            except ToolError:
                pass
        note = ""
        if self.use_remote:
            note = tr("Model sieciowy nie dostaje obrazów.")
        elif self.server.state == srv.READY and not self.launched_vision:
            note = tr("Ten model nie widzi obrazów. %s") % self._vision_help()
        self.strip.show_pictures(items, note)

    def _vision_help(self) -> str:
        if self.launched and self.launched.get("vision"):
            return tr("Brakuje pliku wizji: otwórz ten model w Centrum modeli i kliknij „Pobierz wizję”.")
        return tr("Włącz „Wizja” w ustawieniach modelu.")

    def preview_picture(self, rel: str):
        try:
            path = self.project.resolve(rel)
        except (ToolError, AttributeError):
            return
        self.show_page(path.name, PicturePage(path))

    def _update_vision(self):
        known = not self.use_remote and self.server.state == srv.READY
        self.lbl_vision.setVisible(known)
        if known:
            self.lbl_vision.setText("   " + tr("◉ Widzi obrazy") if self.launched_vision else "   " + tr("○ Bez wizji"))
            self.lbl_vision.setToolTip(tr("Możesz przeciągnąć lub wkleić obraz.") if self.launched_vision
                                       else self._vision_help())

    # ---------- git
    def open_git(self):
        self.show_page("Git", GitPage(self))

    # ---------- Unity compile errors after the model changed scripts
    def _unity_log(self) -> Path:
        return unitycheck.log_path(self.project.rules.get("log_path", ""))

    def _unity_changed(self, rel: str):
        if self.project and rel.endswith(".cs") and is_unity(self.project.root) and self.unity_mark is None:
            self.unity_mark = unitycheck.mark(self._unity_log())

    def _unity_wait(self):
        """Start watching once the model has finished its answer."""
        if self.unity_mark is None or not self.project:
            return
        self.unity_since = time.monotonic()
        self.unity_timer.start()
        self.lbl_stats.setText(tr("Przełącz się na Unity, żeby skompilował. Grafit czyta Editor.log."))

    def _unity_poll(self):
        if self.unity_mark is None or not self.project or time.monotonic() - self.unity_since > 900:
            self.unity_timer.stop()
            self.unity_mark = None
            return
        if self.busy or not self.ask.isHidden():
            return                                     # another question is open: ask afterwards
        state, errors = unitycheck.since(self._unity_log(), self.unity_mark, self.project.root)
        if not state:
            return
        self.unity_timer.stop()
        self.unity_mark = None
        if state == "success":
            self.lbl_stats.setText(tr("✓ Unity skompilował bez błędów"))
            return
        if not errors:
            self.lbl_stats.setText(tr("✗ Unity nie skompilował projektu. Zajrzyj do konsoli Unity."))
            return
        text = "\n".join(errors)
        self.lbl_stats.setText(tr("✗ Unity: błędy kompilacji: %d") % len(errors))

        def send(_):
            self._send_errors(tr("kompilacja Unity"), "Unity script compilation", 1, text)
        self.ask.ask(tr("Unity zgłosił błędy kompilacji (%d):\n%s") % (len(errors), text[:500]),
                     [(tr("Przekaż modelowi"), send), (tr("Zostaw"), lambda _: None)])
        self._notify(tr("Unity zgłosił błędy kompilacji."))

    def _select_first_session(self):
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.render()
        self._update_buttons()

    def _session_picked(self, item, _prev):
        if item is None:
            return
        sid = item.data(Qt.ItemDataRole.UserRole)
        if self.session and sid == self.session.id:
            if self.viewing is not None:
                self._view(self.session)
            else:
                self.close_page()
            return
        if self.busy:
            self._view(self.store.load(sid))
            return
        self.viewing = None
        self.close_page()
        self.ask.close_bar()
        self._drop_edit()
        self._clear_pictures()
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self._save_now()
        self.session = self.store.load(item.data(Qt.ItemDataRole.UserRole))
        self.ctx_used = 0
        self._update_ctx()
        self._bind_session()
        if self.session.has_partial:
            self.lbl_stats.setText(tr("Ta sesja ma przerwaną odpowiedź. Kliknij „Kontynuuj”."))
        self.render()
        self._update_buttons()

    def _bind_session(self):
        if self.toolbox and self.session:
            self.toolbox.session_id = self.session.id

    def _drop_edit(self):
        if self.editing:
            self.editing = None
            self.input.clear()
            self._clear_pictures()

    def new_session(self):
        self.close_page()
        if self.busy:
            self.list.blockSignals(True)
            self.list.setCurrentItem(None)
            self.list.blockSignals(False)
            self._view(Session.new(self._proj_key()))
            self.input.setFocus()
            return
        self.viewing = None
        self.ask.close_bar()
        self._drop_edit()
        self._clear_pictures()
        self.run_changed, self.auto_check, self.prop_script, self.design = False, "", "", ""
        self._save_now()
        self.session = Session.new(self._proj_key())
        self._bind_session()
        self.ctx_used = 0
        self._update_ctx()
        self.list.blockSignals(True)
        self.list.setCurrentItem(None)
        self.list.blockSignals(False)
        self.render()
        self._update_buttons()
        self.input.setFocus()

    def delete_session(self):
        target = self.viewing or self.session
        if not target:
            return
        if self.busy and target is self.session:
            self.lbl_stats.setText(tr("Model pracuje w tym czacie — najpierw go zatrzymaj."))
            return
        self.close_page()
        sid = target.id

        def yes(_checked):
            if self.viewing is not None and self.viewing.id == sid:
                self.store.delete(sid)
                self._view(self.session)
                if not self.busy:
                    self._refresh_sessions(self.session.id if self.session else None)
                return
            if self.busy or not self.session or self.session.id != sid:
                return
            self.store.delete(sid)
            self.session = None
            self._clear_pictures()
            self._refresh_sessions()
            self._select_first_session()
        self.ask.ask(tr("Usunąć czat „%s” bezpowrotnie?") % target.title, [(tr("Usuń"), yes), (tr("Anuluj"), lambda _: None)])

    def _save_now(self):
        if self.session and self.session.messages:
            self.store.save(self.session)

    def _autosave(self):
        if self.dirty and self.session:
            self._save_now()
            self.dirty = False

    # ---------- generation
    def send(self):
        text = self.input.toPlainText().strip()
        if self.pictures and not text:
            text = tr("Co widać na obrazie?")
        if not text:
            return
        if self.busy:
            if self.viewing is not None:
                self.lbl_stats.setText(tr("Model pracuje w innym czacie. Poczekaj, aż skończy, albo go zatrzymaj."))
            return
        self._adopt_view()
        if self.session is None:
            self.session = Session.new(self._proj_key())
            self._bind_session()
        if self.editing and self.editing[0] == self.session.id:
            self.session.truncate(self.editing[1])
        self.editing = None
        if self.session.has_partial:
            self.session.finish()
        self.session.repair()
        prompt, command = plugins.expand(text, plugins.commands(self._proj_key() or None))
        full, files = attach.expand(prompt, self.project)
        if command:
            files = [tr("komenda /%s") % command] + files
        self.session.add_user(text, full, files, self.pictures)
        self._detect_kind(text)
        self._clear_pictures()
        self._update_buttons()
        compact_first = self._needs_compaction()
        self.input.clear()
        self._new_answer()
        self._prompt_hooks(text, lambda: self.compact(then="chat") if compact_first else self._begin("chat"))

    def _new_answer(self):
        """Reset what belongs to one request and open an empty answer."""
        self.follow = True
        self.task_no += 1
        self.restore_id = restore.new_id()
        self.planning = self.btn_plan.isChecked()
        self.session.start_assistant()
        self.ask.close_bar()
        self.steps, self.recent_calls, self.cancel_run = 0, [], False
        self.loop_retried = False
        self.pre_passed = set()
        self.fix_rounds = 0
        self.prop_script = self.design = ""
        self.web_count = 0
        self._save_now()
        self._refresh_sessions(self.session.id)
        self.post_hooks, self.stop_hooked, self.mcp_failed = [], False, {}
        self.unity_timer.stop()                  # watching restarts after this answer

    def edit_message(self, index: int):
        """Put an earlier message back into the input; nothing is removed until it is sent again."""
        if self.busy or not self.session or not 0 <= index < len(self.session.messages):
            return
        m = self.session.messages[index]
        if m["role"] != "user":
            return
        self.editing = (self.session.id, index)
        self.input.setPlainText(m.get("display") or m["content"])
        self.pictures = list(m.get("images", []))
        self._show_pictures()
        self.input.moveCursor(self.input.textCursor().MoveOperation.End)
        self.input.setFocus()

        def cancel(_):
            self.editing = None
            self.input.clear()
        self.ask.ask(tr("Edytujesz wiadomość. Wysłanie zastąpi ją i wszystko po niej. Zmiany w plikach zostają."),
                     [(tr("Anuluj edycję"), cancel)])

    def regenerate(self):
        if self.busy or not self.session or self.awaiting:
            return
        users = [i for i, m in enumerate(self.session.messages) if m["role"] == "user"]
        if not users or users[-1] == len(self.session.messages) - 1:
            return
        self.editing = None
        self.session.truncate(users[-1] + 1)
        compact_first = self._needs_compaction()
        self._new_answer()
        self.lbl_stats.setText(tr("Odpowiadam jeszcze raz. Zmiany w plikach z poprzedniej próby zostały."))
        self.compact(then="chat") if compact_first else self._begin("chat")

    # ---------- plan mode
    def _offer_plan(self):
        sid = self.session.id

        def run(_):
            if self.busy or not self.session or self.session.id != sid:
                return
            self.btn_plan.setChecked(False)
            self.session.add_user("The plan is accepted. Carry it out now, step by step.")
            self.session.messages[-1]["auto"] = tr("Plan zatwierdzony")
            self._new_answer()
            self._begin("chat")

        def change(_):
            self.input.setFocus()
            self.lbl_stats.setText(tr("Napisz, co zmienić w planie, i wyślij. Tryb planu jest nadal włączony."))
        self.ask.ask(tr("Wykonać ten plan?"), [(tr("Wykonaj"), run), (tr("Popraw"), change)])

    # ---------- names of chats
    def rename_session(self, item=None):
        item = item or self.list.currentItem()
        if item is None:
            return
        self.list.blockSignals(True)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
        if item.text().startswith("↻ "):
            item.setText(item.text()[2:])
        self.list.blockSignals(False)
        self.list.editItem(item)

    def _renamed(self, item):
        sid, title = item.data(Qt.ItemDataRole.UserRole), item.text().strip()
        current = self.session and self.session.id == sid
        viewed = self.viewing if self.viewing is not None and self.viewing.id == sid else None
        try:
            session = self.session if current else viewed or self.store.load(sid)
        except (OSError, ValueError, KeyError):
            return
        if title and title != session.title:
            session.rename(title)
            self.store.save(session)
        QTimer.singleShot(0, lambda: self._refresh_sessions(self.session.id if self.session else None))

    # ---------- errors of the running game
    def play_errors(self):
        if self.busy or not self.project:
            return
        found, size = playlog.errors(self._unity_log(), self.play_seen)
        if not found:
            self.lbl_stats.setText(tr("W Editor.log nie ma nowych błędów z gry."))
            return
        text = playlog.text(found)

        def send(_):
            if self.busy:
                return
            if self.session is None:
                self.session = Session.new(self._proj_key())
                self._bind_session()
            self.play_seen = size
            self.session.repair()
            self.session.add_user("The running game (Unity Play mode) logged these errors:\n```\n%s\n```\n"
                                  "Find the cause and fix it." % text)
            self.session.messages[-1]["auto"] = tr("Błędy z gry (%d) przekazane modelowi") % len(found)
            self._new_answer()
            self._begin("chat")
        self.ask.ask(tr("Błędy z gry (%d):\n%s") % (len(found), text[:700]),
                     [(tr("Przekaż modelowi"), send), (tr("Zostaw"), lambda _: None)])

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
        self.news_card = news.NewsCard(self.centralWidget(), *args)

    def show_whats_new(self):
        """After an update, once: what is new since the version used last time."""
        seen = self.cfg.data.get("seen_version", "")
        if seen == __version__:
            return
        used = bool(seen) or bool(self.store.list_meta())     # nothing to announce on the very first run
        self.cfg.data["seen_version"] = __version__
        self.cfg.save()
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
            self.lbl_stats.setText(tr("Aktualizacja %s czeka w Ustawienia → Aktualizacje.") % latest)

        def update(card):
            card.dismiss()
            self.open_settings(tr("Aktualizacje"))
            panel = self.page_widget.findChild(updater.UpdatePanel) if self.page_widget else None
            if panel:
                panel._checked(latest, "")
                panel.run_install()                        # your click on "Aktualizuj"
        self._show_card(tr("Nowa wersja Grafit"), "%s → %s" % (__version__, latest), changes,
                        [(tr("Informacje o wersji"), info), (tr("Później"), later), (tr("Aktualizuj"), update)])

    def resizeEvent(self, e):
        super().resizeEvent(e)
        card = getattr(self, "news_card", None)
        if card is not None and not sip.isdeleted(card):
            card.place()

    def open_terminal(self):
        self.show_page("Terminal", TerminalPage(self))

    def open_voice(self):
        self._open_tool(tr("Dyktowanie"))

    def toggle_dictation(self):
        if self.transcribing:
            return
        if self.recording is None:
            if voice.missing(self.cfg.data["voice"].get("model", "")):
                self.open_voice()
                return
            try:
                self.recording = voice.Recording()
            except OSError as e:
                self.lbl_stats.setText(tr("Nie można nagrywać: %s") % e)
                return
            self.btn_mic.setText(tr("■ nagrywam"))
            self.record_timer.start(voice.MAX_SECONDS * 1000)
            return
        self.record_timer.stop()
        path, self.recording = self.recording.stop(), None
        self.transcribing = True
        self.btn_mic.setText("…")
        conf = self.cfg.data["voice"]

        def done(text, error):
            self.transcribing = False
            self.btn_mic.setText("")
            if error:
                self.lbl_stats.setText(tr("Dyktowanie: %s") % error)
            elif text:
                before = self.input.toPlainText()
                self.input.setPlainText((before.rstrip() + " " if before.strip() else "") + text)
                self.input.moveCursor(self.input.textCursor().MoveOperation.End)
                self.input.setFocus()
                self.lbl_stats.setText(tr("Sprawdź tekst i wyślij."))
        background(self, done, voice.transcribe, path, voice.model(conf.get("model", "")), conf.get("language", "pl"))

    def open_testing(self):
        self._open_tool(tr("Testy"))

    def open_help(self):
        self._open_tool(tr("Instrukcja"))

    def open_backup(self):
        self._open_tool(tr("Kopia zapasowa"))

    def _shortcuts(self):
        for keys, slot in (("Ctrl+N", self.new_session), ("Ctrl+F", self.toggle_chat_search),
                           ("Ctrl+.", lambda: self.busy and self.stop_generation()), ("Ctrl+R", self.regenerate),
                           ("Ctrl+Shift+A", lambda: self._key_decide(self.approve_edit)),
                           ("Ctrl+Shift+R", lambda: self._key_decide(self.reject_edit)), ("F1", self.open_help)):
            QShortcut(QKeySequence(keys), self, activated=slot)

    def _key_decide(self, act):
        if not self.awaiting:
            return
        if self.page is not None or not self.changes.isVisible():
            self.close_page()                 # never decide on a change that is not on screen
            self.changes.show_tab(sidepanel.CHANGES)
            self.changes.setVisible(True)
            self._refresh_edit_list(select=self.awaiting[1])
            return
        act()

    # ---------- @ files
    def _mention_prefix(self):
        """Text typed after the @ the cursor is in (may contain spaces); None outside a mention."""
        cur = self.input.textCursor()
        before = cur.block().text()[:cur.positionInBlock()]
        at = before.rfind("@")
        if at < 0 or (at and (before[at - 1].isalnum() or before[at - 1] in "_@")):
            return None
        q = before[at + 1:]
        if q.startswith('"'):
            q = q[1:]
            if '"' in q:
                return None
        return q if len(q) <= 80 else None

    def _mention_update(self):
        typed = self.input.toPlainText()
        if typed.startswith("/") and not any(c.isspace() for c in typed):
            names = sorted(plugins.commands(self._proj_key() or None))
            self.mentions.show_matches(["/" + n for n in names if n.lower().startswith(typed[1:].lower())][:8])
            return
        q = self._mention_prefix()
        if q is None or not self.project:
            self.file_cache = None
            self.mentions.show_matches([])
            return
        if self.file_cache is None:          # listed once per mention, so new files show up
            self.file_cache = attach.list_files(self.project)
        self.mentions.show_matches(attach.match(self.file_cache, q))

    def _insert_mention(self, rel):
        if rel.startswith("/") and self.input.toPlainText().startswith("/"):
            self.input.setPlainText(rel + " ")
            self.input.moveCursor(self.input.textCursor().MoveOperation.End)
            self.mentions.hide()
            self.input.setFocus()
            return
        q = self._mention_prefix()
        if q is None:
            return
        cur = self.input.textCursor()
        before = cur.block().text()[:cur.positionInBlock()]
        at = before.rfind("@")
        cur.movePosition(cur.MoveOperation.Left, cur.MoveMode.KeepAnchor, len(before) - at)
        if Path(rel).suffix.lower() in attach.IMAGE_TYPES:    # a picture: a thumbnail, not a path in the text
            cur.removeSelectedText()
            self.input.setTextCursor(cur)
            self.mentions.hide()
            self._add_picture(rel)
            return
        gap = " " if at and not before[at - 1].isspace() else ""
        cur.insertText(gap + attach.quote(rel) + " ")
        self.input.setTextCursor(cur)
        self.mentions.hide()
        self.input.setFocus()

    # ---------- compaction
    def _ctx_size(self) -> int:
        return self.server.n_ctx or self.profile().get("ctx", 0)

    def _needs_compaction(self) -> bool:
        n = self._ctx_size()
        return bool(not self.use_remote and self.cfg.data["compact_mode"] == "auto" and self.server.state == srv.READY and n
                    and self.ctx_used * 100 >= n * self.cfg.data["compact_at"] and self.session.compact_point())

    def compact(self, then=None):
        if self.worker or self.summary_worker or not self.session:
            return
        upto = self.session.compact_point()
        if upto is None or self.server.state != srv.READY or not self.launched and then is None:
            if then:
                self._begin(then)
            else:
                self.lbl_stats.setText(tr("Nie ma jeszcze czego streszczać albo model nie jest uruchomiony."))
            return
        p = self.profile()
        chars = int((self._ctx_size() or 8192) * 0.5 * 3)
        w = engine.SummaryWorker(p["host"], p["port"], self.session.transcript(upto, chars), self)
        sid = self.session.id
        w.done.connect(lambda text, error: self._summarized(text, error, sid, upto))
        self.summary_worker, self.after_summary, self.cancel_run = w, then, False
        self.lbl_stats.setText(tr("Streszczam starszą część czatu…"))
        w.start()
        self._update_buttons()

    def _summarized(self, text, error, sid, upto):
        w, self.summary_worker = self.summary_worker, None
        if w:
            w.wait(3000)
            w.deleteLater()
        then, self.after_summary = self.after_summary, None
        same = self.session and self.session.id == sid
        if same and text and not self.cancel_run:
            self.session.set_summary(text, upto)
            self.ctx_used = 0
            self._update_ctx()
            self._save_now()
            self.lbl_stats.setText(tr("Starsza część czatu streszczona."))
        elif error:
            self.lbl_stats.setText(tr("Nie udało się streścić: %s") % error[:120])
        if same and then:
            if self.cancel_run:
                self.session.drop_empty_partial()
                self._save_now()
            else:
                self._begin(then)
        self.render()
        self._update_buttons()

    def continue_generation(self):
        if self.busy or not self.session or not self.session.has_partial:
            return
        self.cancel_run = False
        self._begin("continue")

    def _begin(self, mode):
        if self._connect_mcp(lambda: self._begin(mode)):
            return
        if self.use_remote:
            self._start_worker("chat")
            return
        st = self.server.state
        if st == srv.READY:
            self._start_worker(mode)
            return
        self.pending = mode
        if st in (srv.STOPPED, srv.ERROR):
            self._start_server()
            if self.server.state == srv.ERROR:
                self.pending = None
                self.session.drop_empty_partial()
        self.lbl_stats.setText(tr("Czekam na załadowanie modelu…"))
        self.render()
        self._update_buttons()

    def _system_prompt(self) -> str:
        p = self.profile()
        parts = [p.get("system_prompt", "")]
        if self.project:
            if self.cfg.data.get("tools_on", True):
                parts.append(TOOLS_PROMPT)
            if is_unity(self.project.root):
                parts.append("This is a Unity project: scenes, prefabs, .meta and .asset files and "
                             "ProjectSettings are blocked; ask the user to change them in the Unity Editor.")
            parts.append("Project: %s (%s)." % (self.project.name, self.project.kind))
            text = docs.context(self.project)
            if text:
                parts.append(text)
            extra = {1: props.PROP_PROMPT, 2: uimode.UI_PROMPT, 3: pcb.PCB_PROMPT}.get(self.work_kind())
            if extra:
                parts.append(extra)
            if self.project.rules.get("docs"):
                parts.append("After finishing a task, update ROADMAP.md with edit_file. "
                             "API_SUMMARY.md is updated automatically; never edit it.")
        found = plugins.skills(self._proj_key() or None)
        if found:
            parts.append("Skills you can load with use_skill(name):\n" +
                         "\n".join("- %s: %s" % (n, s["description"]) for n, s in sorted(found.items())))
        return "\n\n".join(x for x in parts if x)

    def _start_worker(self, mode):
        p = self.profile()
        far = None
        if self.use_remote:
            try:
                far = remote.endpoint(self.cfg.data["remote"])
            except ValueError as e:
                self.session.drop_empty_partial()
                self._save_now()
                self.lbl_stats.setText(str(e))
                self._update_buttons()
                return
        n_ctx = int(self.cfg.data["remote"].get("context", 32768)) if far else (self.server.n_ctx or p.get("ctx", 0))
        # about 3 characters per token; leave room for the prompt, tool schemas and the answer
        sp = self._system_prompt()
        msgs = self.session.api_messages(max(2000, int(n_ctx * 0.7 * 3) - len(sp)) if n_ctx else 0)
        if self.launched_vision and not far and self.project:
            msgs = attach.with_images(msgs, self.session.messages, self.project)
        if sp:
            msgs = [{"role": "system", "content": sp}] + msgs
        partial = self.session.partial_answer() if mode == "continue" else None
        tools_on = self.cfg.data.get("tools_on", True)
        tools = list(self.toolbox.schemas()) if self.toolbox and tools_on else []
        if self.cfg.data["web"].get("mode", "off") != "off":
            tools += web.SCHEMAS
        if tools_on and plugins.skills(self._proj_key() or None):
            tools.append(plugins.SKILL_SCHEMA)
        self.mcp_table = {}
        if tools_on:
            extra, self.mcp_table = ext.schemas(list(self.mcp_servers.values()), self.cfg.data.get("mcp_off"))
            tools += extra
            found = agents.agents(self._proj_key() or None)
            if found and self.toolbox:
                tools.append(agents.schema(found))
            if self.toolbox and self.work_kind() == workkind.PCB and kicad_symbols.symbol_dirs():
                tools.append(kicad_symbols.SCHEMA)
            if self.toolbox and self.work_kind() == workkind.PCB and kicad.find_cli():
                tools.append(kicad.SCHEMA)
        if self.planning:
            tools = [t for t in tools if t["function"]["name"] in PLAN_TOOLS]
            if msgs and msgs[0]["role"] == "system":
                msgs[0] = dict(msgs[0], content=msgs[0]["content"] + "\n\n" + PLAN_PROMPT)
            else:
                msgs = [{"role": "system", "content": PLAN_PROMPT}] + msgs
        tools = tools or None
        self.chunks, self.t_start = 0, time.monotonic()
        self.loop_guard, self.looped = loopguard.LoopGuard(), False
        sampling = copy.deepcopy(p)
        if self.loop_retried:
            sampling.update(loopguard.penalties(sampling))
        note, self.think_note = self.think_note, ""
        self.thinking_off, self.overthought, self.think_tokens = bool(note), False, 0
        self.prompt_progress, self.t_first = {}, 0.0
        if note and msgs:                               # the retry after too much thinking
            sampling["no_think"] = True
            msgs[-1] = dict(msgs[-1], content="%s\n\n%s" % (msgs[-1].get("content") or "", note))
        w = StreamWorker(p["host"], p["port"], mode, msgs, partial, sampling, self, tools, far)
        w.chunk.connect(self.on_chunk)
        w.progress.connect(self.on_progress)
        w.done.connect(self.on_done)
        self.request_ctx = n_ctx
        w.failed.connect(self.on_failed)
        self.worker = w
        w.start()
        self.render()
        self._update_buttons()

    def on_chunk(self, kind, text):
        if self.loop_guard.add(kind, text) and self.worker and not self.looped:
            self.looped = True
            self.worker.stop()
        if not self.t_first:
            self.t_first = time.monotonic()
        if kind == "reasoning":
            self.think_tokens += 1
            limit = self.think_limit
            if (limit and self.think_tokens > limit and self.worker and not (self.thinking_off or self.overthought
                    or self.looped or self.session.messages[-1].get("content"))):
                self.overthought = True
                self.worker.stop()
        if kind != "tool":
            self.session.append_assistant(kind, text)
        self.chunks += 1
        self.dirty = True

    def on_progress(self, data: dict):
        self.prompt_progress = data

    @property
    def think_limit(self) -> int:
        """Tokens of thinking allowed for one step; 0 = no limit."""
        return int((self.cfg.data.get("chat") or {}).get("think_limit", THINK_LIMIT))

    def _progress_text(self) -> str:
        """How far the model is with reading the prompt ("" when unknown or done)."""
        d = self.prompt_progress
        if not d or self.chunks:
            return ""
        total, done, cached = (int(d.get(k) or 0) for k in ("total", "processed", "cache"))
        if total <= cached:
            return ""
        share = min(100, max(0, 100 * (done - cached) // (total - cached)))
        return tr("Przetwarzam prompt… %d%% (%s tokenów, %s z pamięci)") % (share, thousands(total), thousands(cached))

    def _cut_thinking(self):
        """Thinking went on and on: the same step once more, without it."""
        tail = (self.session.messages[-1].get("reasoning") or "")[-1500:]
        self.think_note = ("[Grafit: you have thought about this step for too long. The end of your notes:\n%s\n"
                           "Do not deliberate any further. Act now with your best choice and say what is "
                           "unverified.]" % tail)
        self.lbl_stats.setText(tr("Myślenie przekroczyło limit. Pytam jeszcze raz bez myślenia."))
        self._save_now()
        self._begin("chat")

    def _keep_run(self, info: dict):
        """Numbers of one request, kept with the answer and shown under it."""
        msg = self.session.messages[-1] if self.session.messages else None
        if not msg or msg["role"] != "assistant":
            return
        tm = info.get("timings") or {}
        run = {"tokens": int(tm.get("predicted_n") or info.get("tokens") or 0),
               "seconds": round(max(0.0, time.monotonic() - self.t_start), 1),
               "tps": round(float(tm.get("predicted_per_second") or info.get("tps") or 0), 1),
               "prompt_n": int(tm.get("prompt_n") or 0), "cache_n": int(tm.get("cache_n") or 0),
               "prompt_s": round(float(tm.get("prompt_ms") or 0) / 1000, 1),
               "ctx": int(info.get("ctx_used") or 0),
               "gen_s": round(float(tm.get("predicted_ms") or 0) / 1000, 2),
               "first_s": round(float(info.get("first_token_s") or 0), 2),
               "chunks": int(info.get("tokens") or 0),
               "draft_n": int(tm.get("draft_n") or 0), "draft_ok": int(tm.get("draft_n_accepted") or 0),
               "finish": "stopped" if info.get("stopped") else str(info.get("finish") or "")}
        if run["tokens"] or run["prompt_n"]:
            msg.setdefault("runs", []).append(run)

    def _end_worker(self):
        w, self.worker = self.worker, None
        if w:
            w.wait(2000)
            w.deleteLater()

    def _log_request(self, info):
        tm = info.get("timings") or {}
        first = next((m.get("content", "") for m in self.session.messages if m["role"] == "user"), "")
        self.requests.append({
            "t": time.time(), "title": " ".join(str(first).split()) or tr("Czat"), "ctx": getattr(self, "request_ctx", 0),
            "prompt_n": int(tm.get("prompt_n") or 0), "cache_n": int(tm.get("cache_n") or 0),
            "predicted_n": int(tm.get("predicted_n") or info.get("tokens") or 0),
            "prompt_tps": float(tm.get("prompt_per_second") or 0),
            "gen_tps": float(tm.get("predicted_per_second") or info.get("tps") or 0),
            "first_s": float(info.get("first_token_s") or 0)})

    def _break_loop(self):
        """The model said the same thing over and over: once more with a penalty, then give up."""
        self.looped = False
        if self.session.has_partial:
            self.session.messages.pop()                 # the endless text is of no use
        self.session.start_assistant()
        if not self.loop_retried and not self.cancel_run:
            self.loop_retried = True
            self.lbl_stats.setText(tr("Model się zapętlił. Przerwałem i pytam jeszcze raz, z karą za powtórzenia."))
            self._save_now()
            self.render()
            self._begin("chat")
            return
        self.session.drop_empty_partial()
        self._save_now()
        self._add_note(tr("**Model znów się zapętlił.** Napisz polecenie prościej, podziel je na części "
                          "albo wybierz inny model."))
        self.lbl_stats.setText(tr("Przerwano: model się zapętlił."))
        self._update_buttons()

    def on_done(self, info):
        self._end_worker()
        self._log_request(info)
        self._keep_run(info)
        if self.looped and not self.cancel_run:
            self._break_loop()
            return
        if self.overthought and not self.cancel_run:
            self._cut_thinking()
            return
        calls = info.get("tool_calls") or []
        if info.get("tokens"):
            self.stats.add(answers=0 if calls else 1, tokens=info["tokens"],
                           seconds=max(0.0, time.monotonic() - self.t_start))
        self.ctx_used = info.get("ctx_used") or self.ctx_used
        if info.get("tps") and not info["stopped"] and self.launched and not self.use_remote:
            self.cfg.remember_model(self.launched, info["tps"], time.strftime("%Y-%m-%d"))
            self.cfg.save()
        self._update_ctx()
        if calls and not info["stopped"]:
            self.session.set_tool_calls(calls)
            calls = self.session.messages[-1]["tool_calls"]
            self._save_now()
            self.lbl_stats.setText("")
            self.render()
            self.tool_queue = list(calls)
            self.steps += 1
            self._next_tool()
            self._update_buttons()
            return
        if not info["stopped"] and info["finish"] != "length":
            self.session.finish()
        self.session.drop_empty_partial()
        self._save_now()
        self._refresh_sessions(self.session.id)
        if info["stopped"]:
            msg = tr("Przerwano. Możesz kliknąć „Kontynuuj”.")
        elif info["finish"] == "length":
            msg = tr("Odpowiedź ucięta limitem. Możesz kliknąć „Kontynuuj”.")
        else:
            msg = ""
        tps = "  ·  %.1f tok/s" % info["tps"] if info["tps"] else ""
        self.lbl_stats.setText(tr("%s%d tokenów%s") % (msg + "  ·  " if msg else "", info["tokens"], tps))
        self.render()
        self._update_buttons()
        self._refresh_tasks()
        if not info["stopped"] and time.monotonic() - self.t_start > 20:
            self._notify(tr("Odpowiedź gotowa."))
        if not info["stopped"]:
            self._unity_wait()
        if not info["stopped"] and info["finish"] != "length" and not self._stop_hooks():
            if self.planning:
                self._offer_plan()
            elif self.design:
                self._offer_design()
            elif self.prop_script:
                self._offer_prop()
            else:
                self._offer_check()

    def on_failed(self, err):
        self._end_worker()
        self.tool_queue.clear()
        self.session.drop_empty_partial()
        self._save_now()
        if "context" in err.lower() and ("exceed" in err.lower() or "larger" in err.lower()):
            err = tr("Kontekst jest pełny. Zacznij nową sesję albo zwiększ kontekst w Ustawieniach. (%s)") % err[:120]
        self.lbl_stats.setText(tr("Błąd: ") + err)
        self.render()
        self._update_buttons()

    def stop_generation(self):
        self.pending = None
        self.cancel_run = True
        if self.ext_job or self.mcp_call:
            self._stop_ext()
        if self.agent:
            self._stop_agent()
        if self.image_job:
            self.stop_image()
        self.ask.close_bar()
        if self.runner.running:
            self.runner.kill()
        for call in self.tool_queue:
            self._tool_result(call, "Cancelled by the user.", tr("anulowano"))
        self.tool_queue.clear()
        if self.awaiting:
            self._decide(False, "Interrupted by the user.", tr("przerwano"))
        if self.web_call:
            self._web_finish("Error: cancelled by the user.", tr("anulowano"))
        if self.worker:
            self.worker.stop()
        elif self.session:
            self.session.drop_empty_partial()
            self._save_now()
        self._update_buttons()
        self.render()

    # ---------- tool loop
    def _tool_result(self, call, text, ui):
        self.session.add_tool_result(call["id"], call["function"]["name"], text, ui)
        if not text.startswith("Error:") and not text.startswith("The user rejected") and not self.cancel_run:
            self.post_hooks.append((call, text))
        self.dirty = True

    def _next_tool(self):
        while self.tool_queue and not self.awaiting and not self.cancel_run:
            call = self.tool_queue.pop(0)
            name = call["function"]["name"]
            raw = call["function"]["arguments"] or ""
            try:
                args = json.loads(raw) if raw.strip() else {}
                if not isinstance(args, dict):
                    raise ValueError
            except ValueError:
                self.recent_calls.append((name, "broken arguments"))
                if self.recent_calls[-6:].count((name, "broken arguments")) >= 5:
                    self._tool_result(call, "Error: repeated broken call.", tr("pętla"))
                    self.cancel_run = True
                    self.lbl_stats.setText(tr("Model 5 razy podał błędne argumenty narzędzia. Zatrzymano."))
                    continue
                self._tool_result(call, "Error: the arguments were not a valid JSON object. "
                                        "Call the tool again with valid JSON.", tr("błąd argumentów"))
                continue
            key = (name, json.dumps(args, sort_keys=True))
            self.recent_calls.append(key)
            repeats = self.recent_calls[-6:].count(key)
            if repeats >= 5:
                self._tool_result(call, "Error: repeated call.", tr("pętla"))
                self.cancel_run = True
                self.lbl_stats.setText(tr("Wykryto pętlę (to samo wywołanie 5 razy). Zatrzymano."))
                continue
            if self.recent_calls[-3:].count(key) == 3:
                self._tool_result(call, "Error: you already made this exact call. Change your approach "
                                        "or answer with what you know.", tr("powtórzone wywołanie"))
                continue
            if self.planning and name not in PLAN_TOOLS:
                self._tool_result(call, "Error: plan mode is on, nothing may be changed yet. Answer with the plan.",
                                  tr("odmówiono: tryb planu"))
                continue
            if call["id"] not in self.pre_passed and self._pre_hooks(call, name, args):
                return
            if name == "run_agent" and self.project:
                if self._agent_start(call, args):
                    return
                continue
            if name.startswith("mcp__"):
                if self._mcp_start(call, name, args):
                    return
                continue
            if name == "kicad_check" and self.project:
                self._kicad_tool(call)
                return
            if name in web.NAMES:
                if self._web_start(call, name, args):
                    return
                continue
            if name == "kicad_pins":
                part = str(args.get("part", ""))[:80]
                try:
                    text = kicad_symbols.describe(part)
                    self._tool_result(call, text, tr("znalezione") if "Pins (" in text else tr("brak w bibliotece"))
                except OSError as e:
                    self._tool_result(call, "Error: %s" % e, tr("błąd"))
                continue
            if name == "use_skill":
                found = plugins.skills(self._proj_key() or None).get(str(args.get("name", "")))
                self._tool_result(call, found["body"][:8000] if found else "Error: no such skill.",
                                  tr("wczytano") if found else tr("błąd"))
                continue
            try:
                if self.toolbox is None:
                    raise ToolError("No project is open.")
                res = self.toolbox.execute(name, args)
            except ToolError as e:
                blocked = str(e).startswith("BLOCKED") or "protected file" in str(e) or "read-only" in str(e)
                self._tool_result(call, "Error: %s" % e,
                                  tr("ZABLOKOWANE (plik chroniony)") if blocked else tr("błąd: %s") % str(e)[:60])
                continue
            except Exception as e:  # noqa: BLE001 - never let a tool crash the app
                self._tool_result(call, "Error: tool failed (%s)." % e, tr("błąd narzędzia"))
                continue
            if isinstance(res, PendingEdit):
                res.call_id = call["id"]
                self._add_edit(res)
                if self.auto_edits or res.auto:
                    self.awaiting = (call, res)
                    self._decide(True)
                    return
                else:
                    self.awaiting = (call, res)
                    self.lbl_stats.setText(tr("Czeka na Twoją decyzję: zmiana w prawym panelu."))
                    self._notify(tr("Zmiana w pliku czeka na Twoją decyzję."))
                    self._update_edit_buttons()
                    self.render()
                    return
            else:
                self._tool_result(call, res.text, res.ui)
        if not self.tool_queue and not self.awaiting:
            self._finish_tools()

    # ---------- plugins: MCP servers and hooks (other people's programs, see ext.py)
    def _ext_run(self, label, fn, then):
        """Run fn in a thread; then(result, error) unless the user pressed Stop in the meantime."""
        self.ext_seq += 1
        number = self.ext_job = self.ext_seq

        def done(result, error):
            if sip.isdeleted(self) or self.ext_job != number:
                return
            self.ext_job = 0
            then(result, error)
            self._update_buttons()
        task = market.Task(fn)
        task.done.connect(done)
        task.start()
        self.lbl_stats.setText(label)
        self._update_buttons()

    def _stop_ext(self):
        self.ext_job = 0
        if self.kicad_call:
            if not self.session.tool_result_for(self.kicad_call["id"]):
                self._tool_result(self.kicad_call, "Cancelled by the user.", tr("anulowano"))
            self.kicad_call = None
        if self.mcp_call:
            call = self.mcp_call[0]
            self.mcp_call = None
            self.ask.close_bar()
            self._tool_result(call, "Cancelled by the user.", tr("anulowano"))
        self.mcp_reset()                               # one may be stuck: start afresh later

    def _project_dir(self) -> str:
        return str(self.project.root) if self.project else ""

    def _connect_mcp(self, then) -> bool:
        """Start the switched-on servers that are not running yet. True while the caller has to wait."""
        if not self.cfg.data.get("tools_on", True):
            return False
        project = self._project_dir()
        wanted = {(pid, name): spec for pid, name, spec in ext.active(self.cfg)[0]}
        for key in list(self.mcp_servers):
            s = self.mcp_servers[key]
            if key not in wanted or not s.alive or s.project != project:
                self.mcp_servers.pop(key).close()
        missing = [k for k in wanted if k not in self.mcp_servers and k not in self.mcp_failed]
        if not missing:
            return False
        known = copy.deepcopy(self.cfg.data.get("plugin_env", {}))
        servers = [ext.Server(pid, name, wanted[pid, name], {}, project) for pid, name in missing]

        self.mcp_connecting = servers

        def connect():
            out = []
            for server in servers:
                try:
                    # tokens come from the wallet here: it may wait for you to unlock it
                    server.fill(keyring.values(known.get(server.pid, {}), server.pid))
                    server.start()
                    out.append((server, ""))
                except Exception as e:  # noqa: BLE001 - one broken server must not stop the chat
                    server.close()
                    out.append((server, str(e)))
            return out

        def connected(result, error):
            self.mcp_connecting = []
            for server, problem in result or []:
                key = (server.pid, server.name)
                if problem:
                    self.mcp_failed[key] = problem
                    self._add_note(tr("Serwer MCP „%s” nie działa: %s") % (server.name, problem))
                else:
                    self.mcp_servers[key] = server
                    self.cfg.data["mcp_tools"].setdefault(server.pid, {})[server.name] = ext.tool_list(server)
                    self.cfg.save()
            if error:
                self.mcp_failed.update({k: error for k in missing})
            then()
        self._ext_run(tr("Łączę z serwerem MCP (pierwszy raz może potrwać)…"), connect, connected)
        return True

    def mcp_reset(self):
        """A plugin's permissions or tokens changed: connect again with the new ones."""
        for server in list(self.mcp_servers.values()) + self.mcp_connecting:
            server.close()
        self.mcp_servers, self.mcp_failed, self.mcp_connecting = {}, {}, []

    def _mcp_start(self, call, name, args) -> bool:
        """True if the loop has to wait; False if the call was already answered."""
        found = self.mcp_table.get(name)
        if not found or not self.cfg.data.get("tools_on", True):
            self._tool_result(call, "Error: unknown tool.", tr("błąd"))
            return False
        server, tool = found
        self.mcp_call = (call, server, tool, args)
        key = (self.session.id, name)
        if key in self.mcp_always and not self.web_tainted:
            self._mcp_go()
            return True
        shown = json.dumps(args, ensure_ascii=False)
        actions = [(tr("Zezwól raz"), lambda _: self._mcp_go())]
        if not self.web_tainted:
            def always(_):
                self.mcp_always.add(key)
                self._mcp_go()
            actions.append((tr("Zawsze w tym czacie"), always))
        actions.append((tr("Odmów"), lambda _: self._mcp_finish("Error: the user refused this call.", tr("odmówiono"))))
        self.ask.ask(tr("Plugin chce użyć narzędzia „%s” (serwer %s).\n%s") % (
            tool, server.name, shown[:600] + ("…" if len(shown) > 600 else "")), actions)
        self._notify(tr("Model czeka na zgodę na użycie narzędzia pluginu."))
        self.render()
        self._update_buttons()
        return True

    def _mcp_go(self):
        if not self.mcp_call:
            return
        call, server, tool, args = self.mcp_call

        def done(result, error):
            if not error:
                self.session.data["web"] = True        # outside text is in the chat: nothing auto-approved
            self._mcp_finish("Error: %s" % error if error else result,
                             tr("błąd: %s") % error[:60] if error else tr("serwer %s") % server.name)
        self._ext_run(tr("Narzędzie pluginu: %s…") % tool, lambda: server.call(tool, args), done)

    def _mcp_finish(self, text, status):
        if not self.mcp_call:
            return
        call = self.mcp_call[0]
        self.mcp_call = None
        self._tool_result(call, text, status)
        self._save_now()
        self._next_tool()
        self._update_buttons()

    def _payload(self, **more) -> dict:
        return dict(more, session_id=self.session.id)

    def _hook_notes(self, problems):
        if problems:
            self.lbl_stats.setText("; ".join(problems)[:300])

    def _prompt_hooks(self, text, then):
        hooks = ext.active(self.cfg)[1]
        first = sum(m["role"] == "user" for m in self.session.messages) == 1
        events = [e for e in ("SessionStart", "UserPromptSubmit")
                  if ext.has_hooks(hooks, e) and (first or e != "SessionStart")]
        if not events:
            then()
            return
        payload, project = self._payload(prompt=text), self._project_dir()

        def run():
            return [ext.run_hooks(hooks, e, payload, project) for e in events]

        def done(result, error):
            block = next((b for b, _c, _p in result or [] if b), "")
            context = "\n".join(c for _b, c, _p in result or [] if c)
            if block:
                self.session.drop_empty_partial()
                self._add_note(tr("Plugin zatrzymał to polecenie: %s") % block)
                return
            user = next((m for m in reversed(self.session.messages) if m["role"] == "user"), None)
            if context and user is not None:
                user.setdefault("display", user["content"])
                user.setdefault("files", [])
                user["files"] = user["files"] + [tr("hooki pluginów")]
                user["content"] += "\n\n[Added by a plugin hook]\n" + context[:6000]
            then()
            self._hook_notes([x for _b, _c, p in result or [] for x in p] + ([error] if error else []))
        self._ext_run(tr("Hooki pluginów…"), run, done)

    def _pre_hooks(self, call, name, args) -> bool:
        hooks = ext.active(self.cfg)[1]
        shown, data = ext.hook_input(name, args, self._project_dir())
        if not ext.has_hooks(hooks, "PreToolUse", shown):
            return False
        payload, project = self._payload(tool_name=shown, tool_input=data), self._project_dir()

        def done(result, error):
            block, context, problems = result or ("", "", [error])
            if block:
                self._tool_result(call, "Error: blocked by a plugin hook: %s" % block, tr("zablokował plugin"))
            else:
                self.pre_passed.add(call["id"])
                self.tool_queue.insert(0, call)
                self.recent_calls = self.recent_calls[:-1]      # it is counted again
            self._hook_notes([p for p in problems if p])
            self._next_tool()
        self._ext_run(tr("Hooki pluginów…"), lambda: ext.run_hooks(hooks, "PreToolUse", payload, project), done)
        return True

    def _post_hooks(self) -> bool:
        hooks = ext.active(self.cfg)[1]
        root, todo = self._project_dir(), []
        for call, text in self.post_hooks:
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
                shown, data = ext.hook_input(call["function"]["name"], args, root)
            except (ValueError, TypeError, AttributeError):
                continue
            if ext.has_hooks(hooks, "PostToolUse", shown):
                todo.append((call["id"], self._payload(tool_name=shown, tool_input=data,
                                                       tool_response=text[:4000])))
        self.post_hooks = []
        if not todo:
            return False

        def run():
            return [(cid, ext.run_hooks(hooks, "PostToolUse", payload, root)) for cid, payload in todo]

        def done(result, error):
            problems = [error] if error else []
            for cid, (block, context, trouble) in result or []:
                message = self.session.tool_result_for(cid)
                extra = "\n".join(x for x in (block, context) if x)
                if message and extra:
                    message["content"] += "\n\n[Plugin hook]\n" + extra[:4000]
                    message["ui"] += " · hook"
                problems += trouble
            self._finish_tools()
            self._hook_notes(problems)
        self._ext_run(tr("Hooki pluginów…"), run, done)
        return True

    def _stop_hooks(self) -> bool:
        """True when Stop hooks run first; what the answer offers next then follows them."""
        hooks = ext.active(self.cfg)[1]
        if self.stop_hooked or not ext.has_hooks(hooks, "Stop"):
            return False
        self.stop_hooked = True                       # once per request: a hook cannot loop the model
        payload, project = self._payload(stop_hook_active=False), self._project_dir()

        def done(result, error):
            block, _context, problems = result or ("", "", [error])
            self._hook_notes([p for p in problems if p])
            if block:
                self.session.add_user("A plugin hook asks you to continue: %s" % block[:4000])
                self.session.messages[-1]["auto"] = tr("hook pluginu prosi o dokończenie")
                self.session.start_assistant()
                self.steps, self.recent_calls, self.cancel_run = 0, [], False
                self._save_now()
                self._begin("chat")
            elif self.design:
                self._offer_design()
            elif self.prop_script:
                self._offer_prop()
            else:
                self._offer_check()
        self._ext_run(tr("Hooki pluginów…"), lambda: ext.run_hooks(hooks, "Stop", payload, project), done)
        return True

    # ---------- plugin agents: a read-only helper with its own context
    def _agent_start(self, call, args) -> bool:
        found = agents.agents(self._proj_key() or None).get(str(args.get("name", "")))
        task = str(args.get("task", "")).strip()
        if not found or not task or not self.toolbox:
            self._tool_result(call, "Error: no such helper, or the task is empty.", tr("błąd"))
            return False
        profile = copy.deepcopy(self.profile())
        far = None
        if self.use_remote:
            try:
                far = remote.endpoint(self.cfg.data["remote"])
            except ValueError as e:
                self._tool_result(call, "Error: %s" % e, tr("błąd"))
                return False
        w = agents.AgentWorker(profile["host"], profile["port"], far, profile, found["body"], task, self.toolbox,
                               ext.active(self.cfg)[1], self)
        name = str(args.get("name", ""))
        w.step.connect(lambda what: self.lbl_stats.setText(tr("Pomocnik %s: %s") % (name, what)))

        def done(report, error):
            if sip.isdeleted(self) or self.agent is None or self.agent[1] is not w:
                return
            self.agent = None
            w.wait(3000)
            w.deleteLater()
            self._tool_result(call, "Error: %s" % error if error else report,
                              tr("błąd: %s") % error[:60] if error else tr("pomocnik %s, użył narzędzi: %d") % (name, w.used))
            self._save_now()
            self._next_tool()
            self._update_buttons()
        w.done.connect(done)
        self.agent = (call, w)
        w.start()
        self.lbl_stats.setText(tr("Pomocnik %s pracuje…") % name)
        self.render()
        self._update_buttons()
        return True

    def _stop_agent(self):
        call, w = self.agent
        self.agent = None
        w.stop()
        w.wait(3000)
        self._tool_result(call, "Cancelled by the user.", tr("anulowano"))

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
        root, self.cancel_run = self.project.root, False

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
        mode = cfg.get("mode", "off")
        try:
            if mode == "off":
                raise ToolError("Internet access is turned off by the user.")
            self.web_count += 1
            if self.web_count > web.MAX_PER_REQUEST:
                raise ToolError("Too many web requests for one task; answer with what you have.")
            url, host = web.target(name, args, cfg.get("searx", ""))
            if name == "web_search" and not cfg.get("searx") and web.search_paused():
                self._tool_result(call, web.NO_SEARCH, tr("wyszukiwarka odmawia: za dużo pytań"))
                return False                        # no point in asking you to allow it
        except ToolError as e:
            self._tool_result(call, "Error: %s" % e, tr("odmowa"))
            return False
        self.web_call = (call, args)
        listed = web.host_allowed(host, cfg.get("allowed", []))
        if mode == "allowed":
            if listed or name == "web_search":
                self._web_run()
                return True
            self.web_call = None
            self._tool_result(call, "Error: %s is not on the user's list of allowed domains." % host, tr("domena zabroniona"))
            return False
        if listed:
            self._web_run()
            return True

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

    def _finish_tools(self):
        if self.post_hooks and not self.cancel_run and self._post_hooks():
            return
        self.post_hooks = []
        self.render()
        if self.cancel_run:
            self._save_now()
            self._update_buttons()
            return
        if self.steps >= MAX_STEPS:
            self.lbl_stats.setText(tr("Limit %d kroków agenta. Napisz „kontynuuj”, żeby pracować dalej.") % MAX_STEPS)
            self._save_now()
            self._update_buttons()
            return
        self.session.start_assistant()
        self._save_now()
        self._begin("chat")

    def _decide(self, approve: bool, note: str = "", ui: str = ""):
        call, edit = self.awaiting
        if approve:
            try:
                self.toolbox.apply_edit(edit)
                try:
                    restore.record(self.project, self.restore_id, self.session.title, edit.rel,
                                   edit.old_raw, edit.new_raw)
                except OSError as e:
                    self.lbl_stats.setText(tr("Nie zapisano punktu przywracania: %s") % e)
                self._update_summary()
                if not edit.auto:
                    self.stats.add(edits_ok=1)
                if edit.rel.startswith(props.SCRIPT_DIR + "/") and edit.rel.endswith(".py"):
                    self.prop_script = edit.rel
                elif (edit.rel.startswith(pcb.DESIGN_DIR + "/") and edit.rel.endswith(".json")) or \
                        (edit.rel.startswith(uimode.DESIGN_DIR + "/") and edit.rel.endswith(".html")):
                    self.design = edit.rel
                elif not edit.rel.lower().endswith(".md") and edit.rel != props.UNITY_SCRIPT:
                    self.run_changed = True
                    self._unity_changed(edit.rel)
                self._tool_result(call, "Edit applied to %s." % edit.rel, tr("zapisano") if edit.auto else tr("zatwierdzono"))
                self._refresh_tasks()
            except (ToolError, OSError) as e:
                edit.status = "failed"
                edit.note = str(e)
                self._tool_result(call, "Error: %s" % e, tr("błąd: %s") % str(e)[:60])
        else:
            edit.status = "rejected"
            if not self.cancel_run:
                self.stats.add(edits_no=1)
            self._tool_result(call, "The user rejected this edit. %s" % note, ui or tr("odrzucono"))
        self.awaiting = None
        self._refresh_edit_list()
        self._save_now()
        self._next_tool()
        self._update_buttons()

    # ---------- changes panel
    def _add_edit(self, e: PendingEdit):
        e.task = self.task_no
        self.edits.append(e)
        self.changes.show_tab(sidepanel.CHANGES)
        self.changes.setVisible(True)
        self._refresh_edit_list(select=e)

    def _refresh_edit_list(self, select=None):
        cur = select or self._selected_edit()
        self.edit_list.blockSignals(True)
        self.edit_list.clear()
        for e in reversed(self.edits):
            it = QListWidgetItem("%s  %s" % (EDIT_STATUS[e.status], e.rel))
            self.edit_list.addItem(it)
            if e is cur:
                self.edit_list.setCurrentItem(it)
        self.edit_list.blockSignals(False)
        self._show_edit(self.edit_list.currentRow())

    def _selected_edit(self):
        i = self.edit_list.currentRow()
        if i < 0 or i >= len(self.edits):
            return None
        return self.edits[len(self.edits) - 1 - i]

    def _show_edit(self, _row):
        e = self._selected_edit()
        if not e:
            self.diff.clear()
        else:
            lang = lang_of(e.rel)
            out = [diff_line(line, lang) for line in e.diff.splitlines()]
            note = '<p style="color:%s">%s</p>' % (theme.c("#e3c58a"), html.escape(e.note)) if e.note else ""
            self.diff.setHtml(note + '<pre style="font-family:monospace;font-size:12px">%s</pre>' % "\n".join(out))
        self._update_edit_buttons()

    def _update_edit_buttons(self):
        e = self._selected_edit()
        waiting = bool(self.awaiting and e is self.awaiting[1])
        self.btn_ok.setEnabled(waiting)
        self.btn_no.setEnabled(waiting)
        self.btn_undo.setEnabled(bool(e and e.status == "applied" and not self.busy))
        self.btn_undo_task.setEnabled(bool(self._last_task_edits() and not self.busy))

    def approve_edit(self):
        if self.awaiting and self._selected_edit() is self.awaiting[1]:
            self._decide(True)

    def reject_edit(self):
        if self.awaiting and self._selected_edit() is self.awaiting[1]:
            self._decide(False)

    def _last_task_edits(self) -> list:
        applied = [e for e in self.edits if e.status == "applied"]
        return [e for e in applied if e.task == applied[-1].task] if applied else []

    def undo_task(self):
        edits = self._last_task_edits()
        if not edits or self.busy:
            return
        failed = []
        for e in reversed(edits):             # newest first, so each file matches what the edit left
            try:
                self.toolbox.undo_edit(e)
            except (ToolError, OSError) as ex:
                e.note = str(ex)
                failed.append(e.rel)
        self._update_summary()
        self._refresh_tasks()
        self.run_changed = False
        self.ask.close_bar()
        self.lbl_stats.setText(tr("Cofnięto zadanie (%d zmian).") % len(edits) if not failed else
                               tr("Cofnięto częściowo, pominięte (zmienione później): %s") % ", ".join(sorted(set(failed))))
        self._refresh_edit_list()

    def undo_edit(self):
        e = self._selected_edit()
        if not e or e.status != "applied" or self.busy:
            return
        try:
            self.toolbox.undo_edit(e)
            self._update_summary()
            self._refresh_tasks()
            self.lbl_stats.setText(tr("Cofnięto zmianę w %s.") % e.rel)
        except (ToolError, OSError) as ex:
            e.note = str(ex)
            self.lbl_stats.setText(str(ex))
        self._refresh_edit_list()

    # ---------- task list
    def _refresh_tasks(self):
        found = []
        if self.project:
            try:
                p = self.project.resolve("ROADMAP.md")
                if p.is_file():
                    found = tasks.parse(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, ToolError):
                pass
        self.tasks.set_tasks(found)
        self.changes.set_project(self.project.root if self.project else None)

    def _task_toggled(self, line, done):
        if not self.busy:
            try:
                self.toolbox.apply_edit(self.toolbox.roadmap_edit(lambda t: tasks.set_done(t, line, done)))
            except (ToolError, OSError, UnicodeError) as e:
                self.lbl_stats.setText(tr("Nie zapisano zadania: %s") % e)
        QTimer.singleShot(0, self._refresh_tasks)     # not while the list is emitting

    # ---------- tests and build (only with the user's consent)
    def _commands(self) -> dict:
        saved = self.cfg.data["commands"].get(self._proj_key(), {}) if self.project else {}
        return {k: v for k, v in saved.items() if v}

    def _offer_check(self):
        cmds = self._commands()
        if not (self.run_changed and cmds):
            return
        if self.auto_check in cmds and self.may_run_unasked:
            self._run_check(self.auto_check)
            return
        names = {"test": tr("Uruchom testy"), "build": tr("Uruchom build")}
        actions = [(names[k], lambda always, kind=k: self._run_check(kind, always)) for k in ("test", "build") if k in cmds]
        actions.append((tr("Pomiń"), lambda _: setattr(self, "run_changed", False)))
        text = tr("Kod się zmienił. Sprawdzić?\n") + "\n".join("%s: %s" % (k, v) for k, v in cmds.items())
        self.ask.ask(text, actions, tr("Nie pytaj ponownie w tym czacie") if self.may_run_unasked else "")

    def _run_check(self, kind, always=False):
        cmd = self._commands().get(kind)
        if not cmd or self.busy:
            return
        if always and self.may_run_unasked:
            self.auto_check = kind
        self.run_changed, self.cancel_run = False, False
        self.checking = (kind, cmd)
        self.lbl_stats.setText(tr("Uruchamiam: %s") % cmd)
        self.runner.start(cmd, self._proj_key())
        self._update_buttons()

    # ---------- 3D props (model-written Blender script: always ask)
    def _offer_prop(self):
        script = self.prop_script
        if not (self.project and script):
            return
        blender = props.find_blender(self.cfg.data.get("blender", ""))
        if not blender:
            self.lbl_stats.setText(tr("Skrypt zapisany, ale nie znaleziono Blendera: Ustawienia → Narzędzia."))
            return
        sandbox = props.sandbox_works()
        fbx, _png = props.outputs(self.project.root, script)
        if blender == props.FLATPAK:
            safety = tr("Blender z Flatpaka: bez sieci, ale ma dostęp do Twoich plików. Przeczytaj skrypt.")
        elif sandbox:
            safety = tr("W piaskownicy: bez sieci, zapis tylko do folderu propów i podglądu.")
        else:
            safety = tr("UWAGA: brak piaskownicy (bwrap). Skrypt ma pełny dostęp do plików, przeczytaj go przed uruchomieniem.")
        text = tr("Wygenerować prop w Blenderze?\nskrypt: %s\nwynik: %s%s\n%s") % (
            script, self.project.rel(fbx), tr(" (nadpisze istniejący, kopia w .grafit)") if fbx.exists() else "", safety)
        self.ask.ask(text, [(tr("Generuj"), lambda _: self._run_prop(script, blender, sandbox)),
                            (tr("Pomiń"), lambda _: setattr(self, "prop_script", ""))])

    def _run_prop(self, script, blender, sandbox):
        if self.busy or not self.project:
            return
        self.prop_script = ""
        try:
            source = self.project.resolve(script)
            fbx, png = props.outputs(self.project.root, script)
            self.project.ensure_kod()
            for out in (fbx, png):
                self.project.resolve(str(out))        # refuses a link that leads out of the project
                out.parent.mkdir(parents=True, exist_ok=True)
            if fbx.exists():
                keep = self.project.root / ".grafit" / "backups" / ("%d-%s" % (int(time.time() * 1000), fbx.name))
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(fbx, keep)
            png.unlink(missing_ok=True)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(tr("Nie można wygenerować propa: %s") % e)
            return
        self.cancel_run = False
        self.checking = ("prop", script)
        self.lbl_stats.setText(tr("Blender generuje %s…") % fbx.name)
        self.runner.start(props.command(blender, source, fbx, png, sandbox), self._proj_key())
        self._update_buttons()

    def _prop_done(self, script, code, output):
        fbx, png = props.outputs(self.project.root, script)
        report = props.report(output)
        if self.cancel_run:
            self.lbl_stats.setText(tr("Przerwano generowanie propa."))
            return
        if code != 0 or not report or not fbx.exists():
            self.lbl_stats.setText(tr("✗ Blender: błąd (kod %d)") % code)
            if self.fix_rounds < MAX_FIX_ROUNDS:
                self._send_errors("Blender", "blender " + script, code, output)
            else:
                self.ask.ask(tr("Skrypt nadal nie działa.\n") + output[-600:], [(tr("Zamknij"), lambda _: None)])
            return
        self.session.messages.append({"role": "note", "content": tr("Prop gotowy: %s\n%s") % (self.project.rel(fbx), report),
                                      "image": str(png) if png.exists() else ""})
        self._save_now()
        self.lbl_stats.setText(tr("✓ Prop zapisany: %s") % self.project.rel(fbx))
        self.render()
        if is_unity(self.project.root) and fbx.parent.parent.name == "Assets":
            if (self.project.root / props.UNITY_SCRIPT).exists():
                self.lbl_stats.setText(self.lbl_stats.text() + "  ·  Unity: Tools → Grafit → Build prefabs")
            else:
                self.ask.ask(tr("Dodać do projektu skrypt edytora Unity, który z FBX robi prefaby?\n") + props.UNITY_SCRIPT,
                             [(tr("Dodaj skrypt"), lambda _: self._add_unity_builder()), (tr("Nie"), lambda _: None)])

    def _add_unity_builder(self):
        if self.busy or not self.project:
            return
        try:
            edit = self.toolbox.execute("create_file", {"path": props.UNITY_SCRIPT, "content": props.UNITY_BUILDER})
            self.toolbox.apply_edit(edit)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(tr("Nie dodano skryptu: %s") % e)
            return
        self._add_edit(edit)
        self._update_summary()
        self.lbl_stats.setText("Dodano. W Unity: Tools → Grafit → Build prefabs from Assets/Props.")

    # ---------- PCB and UI designs
    def _add_note(self, text: str, image: str = ""):
        self.session.messages.append({"role": "note", "content": text, "image": image})
        self._save_now()
        self.render()

    def _offer_design(self):
        rel, self.design = self.design, ""
        if not (self.project and rel):
            return
        try:
            source = self.project.resolve(rel)
            self.project.ensure_kod()
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(str(e))
            return
        if rel.endswith(".json"):
            self._build_pcb(rel, source)
            return
        if not uimode.engine_available():
            self.lbl_stats.setText(tr("Makieta zapisana. Podgląd wymaga: ") + uimode.INSTALL_HINT)
            return
        png = self.project.root / ".grafit" / "previews" / (source.stem + ".png")
        sandbox = props.sandbox_works()
        if sandbox:                     # no scripts, no network, read-only disk: safe to show at once
            self._run_ui(rel, source, png, True)
        else:
            self.ask.ask(tr("Wyrenderować podgląd makiety %s?\nBrak piaskownicy (bwrap); JavaScript i treści z sieci "
                         "są wyłączone.") % rel,
                         [(tr("Pokaż"), lambda _: self._run_ui(rel, source, png, False)), (tr("Nie"), lambda _: None)])

    def _build_pcb(self, rel, source):
        """Only parses data, so it runs without asking."""
        out = self.project.root / "pcb" / source.stem
        try:
            self.project.resolve(str(out))
            errors, warnings, files = pcb.build(source, out)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText("PCB: %s" % e)
            return
        if errors:
            self.lbl_stats.setText(tr("✗ PCB: %d błędów w projekcie") % len(errors))
            if self.fix_rounds < MAX_FIX_ROUNDS:
                self._send_errors("PCB", "PCB check of " + rel, 1, "\n".join(errors[:30]))
            else:
                self._add_note(tr("**Projekt PCB nadal ma błędy:**\n") + "\n".join("- " + e for e in errors[:15]))
            return
        note = tr("**Netlista gotowa:** `%s`") % files[0]
        note += "\n" + ", ".join(f.name for f in files)
        if warnings:
            note += tr("\n**Ostrzeżenia:**\n") + "\n".join("- " + w for w in warnings[:15])
        self._add_note(note)
        self.lbl_stats.setText(tr("Układam płytkę i prowadzę ścieżki…"))
        self._make_board(source, out)

    def _make_board(self, source, out):
        """The draft board is made in the background with KiCad's own Python."""
        sid, target = self.session.id, out / (source.stem + ".kicad_pcb")
        try:
            self.project.resolve(str(target))
            if target.is_file():                          # you may have moved things in KiCad: keep a copy
                folder = self.project.ensure_kod() / "backups" / "pcb"
                folder.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, folder / ("%d-%s" % (int(time.time() * 1000), target.name)))
        except (ToolError, OSError) as e:
            self.lbl_stats.setText("PCB: %s" % e)
            return

        def done(result, error):
            if not self.session or self.session.id != sid:
                return
            if self.busy:                                 # not into the middle of an answer
                QTimer.singleShot(1000, lambda: done(result, error))
                return
            self._board_ready(target, result or {"error": error})
        background(self, done, pcb.board, source, target)

    def _board_ready(self, target, found: dict):
        if found.get("error"):
            why = (tr("nie znalazłem KiCad z modułem pcbnew (sudo dnf install kicad)")
                   if found["error"] == "no pcbnew" else found["error"])
            self._add_note(tr("**Płytki nie zrobiłem:** %s\n\nNetlistę wczytasz w **edytorze PCB**: "
                              "Plik → Importuj → Netlista…") % why)
            self.lbl_stats.setText(tr("✗ PCB: bez płytki"))
            return
        note = tr("**Płytka (szkic):** `%s`\n%.1f × %.1f mm") % ((target,) + tuple(found["size"]))
        if found.get("mains"):
            note += tr("\nSą sieci 230 V, więc części tylko rozłożyłem. Ścieżki poprowadź sam.")
        elif found["unrouted"]:
            note += tr("\nTych połączeń nie udało się poprowadzić, dokończ w KiCad (klawisz X): %s") % \
                ", ".join(found["unrouted"][:20])
        else:
            note += tr("\nWszystkie połączenia poprowadzone (dwie warstwy).")
        if found.get("thin"):
            note += tr("\nTe ścieżki do złączy śrubowych są miejscami wąskie, sprawdź, czy wytrzymają prąd: %s") % \
                ", ".join(found["thin"][:20])
        if found.get("relays") and not found.get("mains"):
            note += tr("\nTa płytka nie jest do 230 V: nie ma odstępów wymaganych dla napięcia sieciowego.")
        note += tr("\nRozmieszczenie jest proste: sprawdź je i uruchom kontrolę DRC przed zamówieniem.")
        self._add_note(note)
        self.lbl_stats.setText(tr("✓ Płytka gotowa"))
        editor = shutil.which("pcbnew")
        if editor:
            self.ask.ask(tr("Otworzyć płytkę w KiCad?"),
                         [(tr("Otwórz"), lambda _: QProcess.startDetached(editor, [str(target)])),
                          (tr("Nie"), lambda _: None)])

    def _run_ui(self, rel, source, png, sandbox):
        if self.busy:
            return
        try:
            self.project.resolve(str(png))
            png.parent.mkdir(parents=True, exist_ok=True)
            png.unlink(missing_ok=True)
        except (ToolError, OSError) as e:
            self.lbl_stats.setText(tr("Podgląd: %s") % e)
            return
        self.cancel_run = False
        self.checking = ("ui", rel)
        self.lbl_stats.setText(tr("Renderuję podgląd…"))
        self.runner.start(uimode.command(source, png, sandbox), self._proj_key())
        self._update_buttons()

    def _ui_done(self, rel, code, output):
        png = self.project.root / ".grafit" / "previews" / (Path(rel).stem + ".png")
        if self.cancel_run:
            return
        if code == 0 and png.is_file():
            self._add_note(tr("Podgląd: %s") % rel, str(png))
            self.lbl_stats.setText(tr("✓ Podgląd makiety gotowy"))
        else:
            self.lbl_stats.setText(tr("Nie udało się wyrenderować podglądu: %s") % output.strip()[-200:])

    def _check_done(self, code, output):
        if not self.checking:
            return
        kind, cmd = self.checking
        self.checking = None
        if kind == "ui":
            self._update_buttons()
            self._ui_done(cmd, code, output)
            return
        if kind == "prop":
            self._update_buttons()
            self._prop_done(cmd, code, output)
            return
        label = tr("testy") if kind == "test" else "build"
        self._update_buttons()
        self._refresh_tasks()
        if self.cancel_run:
            self.lbl_stats.setText(tr("Przerwano: %s") % cmd)
            return
        self.stats.add(**{"checks_ok" if code == 0 else "checks_fail": 1})
        if code == 0:
            self.lbl_stats.setText(tr("✓ %s: OK (%s)") % (label.capitalize(), cmd))
            return
        self.lbl_stats.setText(tr("✗ %s: błąd (kod %d)") % (label.capitalize(), code))
        if self.fix_rounds >= MAX_FIX_ROUNDS:
            self.ask.ask(tr("Po %d próbach %s nadal nie przechodzą.\n%s") % (MAX_FIX_ROUNDS, label, output[-600:]),
                         [(tr("Próbuj dalej"), lambda _: self._send_errors(label, cmd, code, output)),
                          (tr("Zostaw"), lambda _: None)])
            return
        self._send_errors(label, cmd, code, output)

    def _send_errors(self, label, cmd, code, output):
        if self.busy or not self.session:
            return
        self.fix_rounds += 1
        self.session.add_user("The command `%s` failed with exit code %d. End of its output:\n```\n%s\n```\n"
                              "Find the cause and fix it." % (cmd, code, output.strip() or "(no output)"))
        self.session.messages[-1]["auto"] = tr("%s nieudane (kod %d), wyjście przekazane modelowi") % (label, code)
        self.session.start_assistant()
        self.steps, self.recent_calls, self.cancel_run = 0, [], False
        self._save_now()
        self._begin("chat")

    # ---------- notifications
    def _notify(self, text):
        if self.tray and self.cfg.data.get("notify", True) and not self.isActiveWindow():
            self.tray.message(text)

    def start_tray(self):
        self.tray = Tray(self)

    # ---------- view
    def _link(self, url):
        s = url.toString()
        shown = self.shown_session
        if self.viewing is not None and not s.startswith(("open:", "img:", "stats:")):
            return                                      # looking only: nothing here acts on a chat
        if s.startswith("stats:"):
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
            self.chat.setHtml(view.html())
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

    # ---------- lifecycle
    def closeEvent(self, e):
        if self.cfg.data.get("close_to_tray") and self.tray and self.tray.icon and not self.quitting:
            self.hide()
            e.ignore()
            return
        if self.web_worker:
            self.web_worker.wait(3000)
        self.cancel_run = True
        self.shell.stop()
        download = getattr(self, "voice_download", None)
        if download and download.isRunning():
            download.requestInterruption()
            download.wait(5000)
        if self.recording:
            self.record_timer.stop()
            self.recording.discard()
            self.recording = None
        self.runner.kill()
        if self.worker:
            self.worker.stop()
            self.worker.wait(2000)
        if hasattr(self.page_widget, "stop"):
            self.page_widget.stop()
        self._save_now()
        self.cfg.save()
        self.downloads.shutdown()
        self.gpu.stop()
        self.watch_timer.stop()
        self.image_timer.stop()
        if self.image_worker:
            self.image_worker.cancel()
            self.image_worker.wait(3000)
        self.comfy.stop()
        self.ext_job = 0
        self.unity_timer.stop()
        if self.agent:
            self.agent[1].stop()
            self.agent[1].wait(3000)
        self.mcp_reset()
        for w in (self.slot_worker, self.bench_worker, self.summary_worker):
            if w:
                w.wait(3000)
        self.render_timer.stop()
        self.save_timer.stop()
        self.server.shutdown_blocking(8000)
        super().closeEvent(e)
