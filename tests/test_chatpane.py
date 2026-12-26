"""Replacing only the end of the chat must look exactly like drawing the whole chat again."""
import pytest
from PyQt6.QtWidgets import QApplication, QTextBrowser

from grafit.ui import theme
from grafit.ui.chatpane import ChatPane
from grafit.ui.chatview import ChatView
from grafit.chat.sessions import Session


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def browser():
    b = QTextBrowser()
    b.resize(800, 3000)
    b.document().setDefaultStyleSheet(theme.chat_css())
    b.show()
    return b


def layout(b):
    QApplication.processEvents()
    doc, out = b.document(), []
    block = doc.begin()
    while block.isValid():
        rect = doc.documentLayout().blockBoundingRect(block)
        fmt = block.blockFormat()
        out.append((block.text(), fmt.topMargin(), fmt.bottomMargin(), round(rect.y()), round(rect.height())))
        block = block.next()
    return out


ANSWER = "Gotowe. **Zmieniłem** plik.\n\n```python\ndef f(a):\n    return a\n```\n\n- punkt\n- drugi"
CALL = {"id": "c1", "type": "function", "function": {"name": "read_file", "arguments": '{"path": "a.py"}'}}
HISTORY = [{"role": "user", "content": "popraw"}, {"role": "assistant", "content": ANSWER},
           {"role": "note", "content": "Testy przeszły."}, {"role": "user", "content": "jeszcze raz"}]
STEPS = [[],
         [{"role": "assistant", "content": "", "reasoning_content": "myślę " * 60}],
         [{"role": "assistant", "content": "", "tool_calls": [CALL]},
          {"role": "tool", "tool_call_id": "c1", "name": "read_file", "content": "x = 1"}],
         [{"role": "assistant", "content": ANSWER}]]


@pytest.mark.parametrize("history", [HISTORY[:1], HISTORY])
def test_tail_updates_match_a_full_redraw(app, history):
    live = browser()
    pane = ChatPane(live)
    done = []
    for n, step in enumerate(STEPS):
        messages = history + [m for s in STEPS[:n + 1] for m in s]
        view = ChatView(Session({"id": "x", "messages": messages}), {}, True, "", "auto", False, None, 80)
        head, tail = view.parts()
        done.append(pane.show(head, tail))
        full = browser()
        full.setHtml(head + tail)
        assert layout(live) == layout(full)
        assert pane.show(head, tail) == "same"
    if history:
        assert "tail" in done


def test_it_starts_over_when_the_browser_was_cleared(app):
    live = browser()
    pane = ChatPane(live)
    pane.show("<p>a</p>", "<p>b</p>")
    live.clear()
    assert pane.show("<p>a</p>", "<p>b</p>") == "all" and "a" in live.toPlainText()
