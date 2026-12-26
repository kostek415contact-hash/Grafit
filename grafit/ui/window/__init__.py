"""The parts of the main window, one file per subject. MainWindow (grafit/ui/main_window.py) puts them together.

build.py       Builds the widgets of the window: sidebar, pages, chat and composer.
modes.py       The switches under the composer and which chat is on screen.
server.py      llama-server: start and stop, sleep, saved context, benchmark.
pages.py       Full-window pages: settings, tools, downloads, updates, help.
images.py      Pictures made with ComfyUI.
models.py      Choosing, loading, profiling and deleting models.
composer.py    What goes into a message: files, pictures, @mentions, dictation, shortcuts.
chats.py       The list of chats and sending a message.
projects.py    The open project, the right panel, Git, Unity errors.
generation.py  One answer of the model: the request, the stream, its end.
agent.py       The window's side of the tool loop (grafit/agent/): runs a call, asks you.
plugin_runs.py MCP servers, hooks and plugin agents while the model works.
outside.py     The internet and KiCad checks.
changes.py     Reviewing the file changes: apply, reject, undo, the task list.
actions.py     Things offered after an answer: tests, 3D props, PCB, UI preview.
view.py        Drawing the chat, its links, status line, buttons and theme.
common.py      Labels and limits shared by the parts.
inputbox.py    The box you type the message in.
"""
from .build import BuildMixin
from .modes import ModesMixin
from .server import ServerMixin
from .pages import PagesMixin
from .images import ImagesMixin
from .models import ModelsMixin
from .composer import ComposerMixin
from .chats import ChatsMixin
from .generation import GenerationMixin
from .agent import AgentMixin
from .changes import ChangesMixin
from .actions import ActionsMixin
from .view import ViewMixin
from .projects import ProjectsMixin
from .plugin_runs import PluginRunsMixin
from .outside import OutsideMixin
