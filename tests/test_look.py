import re
import json

from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QApplication

from grafit.ui import theme
from grafit.ui.chatview import ChatView
from grafit.core.config import Config
from grafit.ui.main_window import MainWindow
from grafit.chat.sessions import Session, SessionStore

app = QApplication.instance() or QApplication([])


def call(i, tool, **args):
    return {"id": "c%d" % i, "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}


def answer(session, calls=(), text="", thinking=""):
    session.start_assistant()
    if thinking:
        session.append_assistant("reasoning", thinking)
    if text:
        session.append_assistant("content", text)
    if calls:
        session.messages[-1]["tool_calls"] = list(calls)
        session.finish()
        for c in calls:
            session.add_tool_result(c["id"], c["function"]["name"], "TRESC-WYNIKU", "ok")
    else:
        session.finish()


def shown(session, opened=None, **kw):
    args = dict(live=False, awaiting="")
    args.update(kw)
    return ChatView(session, opened or {}, **args).html()


def test_answer_shows_thinking_tools_plugins_and_changes():
    s = Session.new("")
    s.add_user("/popraw skok", "x", ["komenda /popraw"])
    answer(s, [call(1, "use_skill", name="netcode"), call(2, "read_file", path="A.cs"),
               call(3, "edit_file", path="A.cs", old_str="a = 1", new_str="a = 2\nb = 3")], thinking="SEKRETNA MYSL")
    answer(s, text="Gotowe.")
    out = shown(s)
    assert "Praca: 3 kroki" in out and "czytał 1 plik" in out and "plugin: netcode" in out
    assert "◆ komenda /popraw" in out and "plugin (skill) netcode" in out
    assert "Zmiany: 1 plik" in out and "+2</span>" in out and "−1</span>" in out
    assert "SEKRETNA MYSL" not in out and "TRESC-WYNIKU" not in out and "b = 3" not in out
    out = shown(s, {"t1": True, "sc2": True, "dc3": True})
    assert "SEKRETNA MYSL" in out and "TRESC-WYNIKU" in out and "b = 3" in re.sub(r"</?span[^>]*>", "", out)
    assert "czytam A.cs" not in shown(s, {"g1": False})


def test_long_work_folds_when_finished_and_stays_open_while_running():
    s = Session.new("")
    s.add_user("x")
    answer(s, [call(i, "read_file", path="f%d.cs" % i) for i in range(9)])
    assert "Praca: 9 kroków" in shown(s) and "czytam f3.cs" not in shown(s)
    assert "czytam f3.cs" in shown(s, mode="open")
    s.messages.pop()                                          # the last result has not arrived yet
    assert "czytam f3.cs" in shown(s, live=True)
    s.start_assistant()
    s.append_assistant("reasoning", "teraz myslę")
    out = shown(s, live=True)
    assert "teraz myslę" in out and "● Myśli…" in out


def test_themes_recolour_the_application(tmp_path):
    theme.use({})
    assert theme.stylesheet() == theme.QSS and theme.c("#6f8fb0") == "#6f8fb0"
    theme.use({"name": "Święta"})
    assert theme.c("#1a1a1a") == "#0c1a12" and theme.c("#6f8fb0") == "#e0313f" and "#0c1a12" in theme.stylesheet()
    theme.use({"name": "Własny", "bg": "zle", "accent": "#112233", "font": 17})
    assert theme.c("#1a1a1a") == "#1a1a1a" and theme.c("#6f8fb0") == "#112233" and "17px" in theme.stylesheet()
    theme.use({})


def test_appearance_settings_preview_cancel_and_save(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.data["check_updates"] = False
    win = MainWindow(cfg, SessionStore(tmp_path / "s"))
    win.pages.open_settings("Wygląd")
    win.pages.page_widget.appearance.name.setCurrentText("Ocean")
    assert "#0e141d" in app.styleSheet()
    win.pages.page_widget.reject()
    assert cfg.data["theme"] == {} and "#0e141d" not in app.styleSheet()
    win.pages.open_settings("Wygląd")
    look = win.pages.page_widget.appearance
    look.colors["accent"].pick("#ff8800")
    look.thinking.setChecked(True)
    win.pages.page_widget._finish("save")
    saved = Config(tmp_path / "c.json").data
    assert saved["theme"]["name"] == "Własny" and saved["theme"]["accent"] == "#ff8800" and saved["chat"]["thinking"]
    win.view._link(QUrl("open:t1:1"))
    assert win.view.chat_open == {"t1": True}
    win.close()
    theme.use({})
    app.setStyleSheet("")
    app.processEvents()
