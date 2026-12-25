"""The parts of the main window, one file per subject. MainWindow (grafit/main_window.py) puts them together.

build.py       Builds the widgets of the window: sidebar, pages, chat and composer.
modes.py       The switches under the composer and which chat is on screen.
server.py      llama-server: start and stop, sleep, saved context, benchmark.
pages.py       Full-window pages: settings, tools, downloads, updates, help.
images.py      Pictures made with ComfyUI.
models.py      Choosing, loading, profiling and deleting models.
composer.py    What goes into a message: files, pictures, @mentions, dictation, shortcuts.
chats.py       Projects and the list of chats.
generation.py  One answer of the model: the request, the stream, its end.
agent.py       The tool loop: which calls run, hooks, MCP, subagents, web.
changes.py     Reviewing the file changes: apply, reject, undo, the task list.
actions.py     Things offered after an answer: tests, 3D props, PCB, UI preview.
view.py        Drawing the chat, its links, status line, buttons and theme.
common.py      Limits, prompts and labels shared by the parts.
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
