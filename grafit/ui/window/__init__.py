"""The parts of the main window, one file per subject. MainWindow (grafit/ui/main_window.py) creates them.

Each file holds one class, a Component, with its own state, declared in its __init__. A part reaches another one
by name (self.app.serving.load_model()), widgets through self.ui. tests/test_components.py keeps it that way.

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
autotest.py    Running the automatic tests with the model.
driver.py      Working with nobody at the computer: runs a script, answers what would wait for a click.
tasks.py       The task queue: one new chat per task.
compare.py     One task on two models, each on a copy of the project.
boards.py      PCB designs: files, draft board, pictures, ERC and DRC.
actions.py     Things offered after an answer: tests, 3D props, PCB, UI preview.
view.py        Drawing the chat, its links, status line, buttons and theme.
component.py   The base class of the parts.
common.py      Labels and limits shared by the parts.
inputbox.py    The box you type the message in.
"""
from .build import Layout
from .modes import Switches
from .server import Serving
from .pages import Pages
from .images import Imaging
from .models import Models
from .composer import Composer
from .chats import Chats
from .projects import Projects
from .generation import Answers
from .agent import Agent
from .plugin_runs import Plugins
from .outside import Outside
from .changes import Changes
from .actions import Offers
from .boards import Boards
from .view import View
from .autotest import AutoTest
from .driver import Driver
from .tasks import TaskRunner
from .compare import Compare
