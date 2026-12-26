"""Questions from the model, PDF files, the file editor and the folded sidebar."""
import shutil

import pytest
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import QApplication

from grafit.agent import ask
from grafit.ui import filelinks, news
from grafit.ui.pages.editor_page import EditorPage
from grafit.workspace import attach, editfile, pdftext
from grafit.workspace.project import ToolError

from .test_agent import app, ask as say, env, roles, wait  # noqa: F401

QUESTION = {"tool_calls": [{"name": "ask_user", "arguments": {"question": "Który pin?", "options": ["GPIO4", "GPIO5"]}}]}


def results(win):
    return [m["content"] for m in win.chats.session.messages if m["role"] == "tool"]


def done(win):
    return not win.switches.busy and roles(win)[-1] == "assistant" and win.chats.session.messages[-1].get("content")


def test_a_question_needs_options():
    assert ask.parse({"question": "a?", "options": ["x", "x", "y", "z", "q", "w"]})[1] == ["x", "y", "z", "q"]
    assert ask.parse({"question": "a?", "options": "x"}) is None and ask.parse({"options": ["x"]}) is None


def test_the_answer_is_clicked(env):
    win, proj, H = env
    H.script = [QUESTION, {"text": ["Dobrze."]}]
    say(win, "dodaj diodę")
    assert wait(lambda: win.agent.question is not None)
    assert win.switches.busy and [b.text() for b in win.ui.ask.buttons] == ["GPIO4", "GPIO5", "Zdecyduj sam"]
    win.ui.ask.buttons[1].click()
    assert wait(lambda: done(win))
    assert results(win) == ["The user chose: GPIO5"]


def test_the_answer_is_typed_or_the_request_stopped(env):
    win, proj, H = env
    H.script = [QUESTION, {"text": ["Dobrze."]}]
    say(win, "dodaj diodę")
    assert wait(lambda: win.agent.question is not None)
    say(win, "weź GPIO7")
    assert wait(lambda: done(win))
    assert results(win) == ["The user answered: weź GPIO7"]
    H.script = [QUESTION]
    say(win, "jeszcze jedną")
    assert wait(lambda: win.agent.question is not None)
    win.answers.stop_generation()
    assert win.agent.question is None and not win.switches.busy and win.ui.ask.isHidden()
    assert results(win)[-1] == "Cancelled by the user."


def test_nobody_at_the_computer_answers_decide_yourself(env):
    win, proj, H = env
    H.script = [QUESTION, {"text": ["Wybrałem sam."]}]
    say(win, "dodaj diodę")
    assert wait(lambda: win.agent.question is not None)
    win.driver.answer_questions()
    assert wait(lambda: done(win))
    assert results(win) == ["The user leaves the choice to you."]


def make_pdf(path, text):
    stream = b"BT /F1 24 Tf 40 700 Td (%s) Tj ET" % text.encode()
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = b"%PDF-1.4\n", []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj%s endobj\n" % (n, body)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    path.write_bytes(out + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % xref)


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="no pdftotext")
def test_a_pdf_is_read_like_a_text_file(env):
    win, proj, H = env
    make_pdf(proj.root / "nota.pdf", "Supply 3V3 max 500 mA")
    result = win.projects.toolbox.execute("read_file", {"path": "nota.pdf"})
    assert "page 1" in result.text and "Supply 3V3 max 500 mA" in result.text
    full, files = attach.expand("co z @nota.pdf", win.projects.project)
    assert files == ["nota.pdf"] and "500 mA" in full
    (proj.root / "zly.pdf").write_bytes(b"not a pdf")
    with pytest.raises(ToolError):
        pdftext.extract(proj.root / "zly.pdf")


def test_editing_a_file_keeps_line_ends_and_a_copy(env):
    win, proj, H = env
    f = proj.root / "a.txt"
    f.write_bytes(editfile.BOM + b"one\r\ntwo\r\n")
    project = win.projects.project
    doc = editfile.read(project, "a.txt")
    assert doc.text == "one\ntwo\n"
    editfile.save(project, "a.txt", doc, "one\nTWO\n")
    assert f.read_bytes() == editfile.BOM + b"one\r\nTWO\r\n"
    copies = list((proj.root / ".grafit/backups/editor").iterdir())
    assert len(copies) == 1 and copies[0].read_bytes().endswith(b"two\r\n")
    with pytest.raises(editfile.Changed):                    # it changed since it was opened
        editfile.save(project, "a.txt", doc, "x")
    with pytest.raises(ToolError):
        editfile.read(project, "../poza.txt")


def test_editor_page_saves_and_never_loses_typing(env):
    win, proj, H = env
    rel = "Assets/Scripts/Player.cs"
    page = EditorPage(win, rel)
    assert page.edit.toPlainText().startswith("class Player") and not page.btn_save.isEnabled()
    page.edit.setPlainText("class Player { int x; }\n")
    assert page.btn_save.isEnabled() and page.list.item(0).text() == "● " + rel
    page.stop()                                              # the page is closed without saving
    again = EditorPage(win, rel)
    assert again.edit.toPlainText() == "class Player { int x; }\n" and again.dirty
    again.save()
    assert (proj.root / rel).read_text() == "class Player { int x; }\n"
    assert not editfile.drafts(win.projects.project)
    win.pages.open_editor(rel)
    assert win.pages.page_widget.rel == rel
    win.pages.close_page()


def test_the_sidebar_folds_the_rarely_used(env):
    win, proj, H = env
    ui = win.ui
    assert ui.more.isHidden() and "▸" in ui.btn_more.text()
    ui.btn_more.click()
    assert not ui.more.isHidden() and win.cfg.data["nav_more"] is True
    ui.btn_more.click()
    ui.nav_more_label(True)
    assert "pobieranie" in ui.btn_more.text()


def test_file_names_in_the_chat_open_the_editor(env):
    win, proj, H = env
    project = win.projects.project
    rel = "Assets/Scripts/Player.cs"
    out = filelinks.linkify(project, "<p>Zmień <code>Player.cs:3</code> i %s, nie ma.cs</p><pre>Player.cs</pre>" % rel)
    assert out.count('href="file:') == 2 and 'Player.cs:3">' in out and "<pre>Player.cs</pre>" in out
    assert filelinks.target("file:a%20b.txt:") == ("a b.txt", 0)
    H.script = [{"tool_calls": [{"name": "read_file", "arguments": {"path": rel}}]}, {"text": ["Jest w Player.cs:3."]}]
    say(win, "przeczytaj")
    assert wait(lambda: done(win))
    win.view.render()
    assert 'href="file:%s:3"' % rel in win.ui.chat.toHtml()
    win.view._link(QUrl("file:%s:3" % rel))
    page = win.pages.page_widget
    assert page.rel == rel and page.edit.textCursor().blockNumber() == 2
    win.pages.close_page()


def test_fix_this_puts_the_marked_lines_into_the_chat_box(env):
    win, proj, H = env
    win.pages.open_editor("Assets/Scripts/Player.cs")
    page = win.pages.page_widget
    assert not page.btn_fix.isEnabled()
    page.go_to(2)
    cur = page.edit.textCursor()
    cur.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
    page.edit.setTextCursor(cur)
    assert page.btn_fix.isEnabled()
    page.btn_fix.click()
    typed = win.ui.input.toPlainText()
    assert "Player.cs, linie 2–2:" in typed and "void Jump" in typed and win.pages.page_widget is not page


def test_a_draft_survives_a_deleted_or_changed_file(env):
    win, proj, H = env
    (proj.root / "a.txt").write_text("one\n")
    win.pages.open_editor("a.txt")
    win.pages.page_widget.edit.setPlainText("mine\n")
    win.pages.open_editor()                                  # "Pliki" clicked again keeps the typing
    assert editfile.drafts(win.projects.project)["a.txt"] == "mine\n"
    (proj.root / "a.txt").write_text("the model's\n")
    page = EditorPage(win, "a.txt")
    assert page.edit.toPlainText() == "mine\n"
    page.save()                                              # it changed since the draft: ask first
    assert (proj.root / "a.txt").read_text() == "the model's\n" and not page.btn_force.isHidden()
    page.save(True)
    assert (proj.root / "a.txt").read_text() == "mine\n"
    page.edit.setPlainText("again\n")
    page.stop()
    (proj.root / "a.txt").unlink()
    page = EditorPage(win, "a.txt")
    assert page.edit.toPlainText() == "again\n"
    page.save()
    assert (proj.root / "a.txt").read_text() == "again\n"
    page.edit.setPlainText("x")
    page.stop()
    (proj.root / "a.txt").unlink()
    page = EditorPage(win, "a.txt")
    page.revert()
    assert not page.edit.isEnabled() and page.edit.toPlainText() == "" and not editfile.drafts(win.projects.project)
    win.pages.close_page()


def test_a_question_left_open_at_exit_does_not_break_the_chat(env):
    win, proj, H = env
    H.script = [QUESTION]
    say(win, "dodaj diodę")
    assert wait(lambda: win.agent.question is not None)
    sid = win.chats.session.id
    win.chats.new_session()                                  # looking elsewhere keeps the question
    assert win.agent.question and not win.ui.ask.isHidden()
    win.chats._save_now()
    loaded = win.store.load(sid)
    assert [m["role"] for m in loaded.messages][-1] == "tool" and "interrupted" in loaded.messages[-1]["content"]
    win.answers.stop_generation()


def test_switches_grow_with_the_letters(env):
    win, proj, H = env
    win.show()
    small = win.ui.btn_tools.width()
    app_style = QApplication.instance().styleSheet()
    try:
        win.view.apply_theme({"name": "Grafit", "contrast": 50, "font": 19})
        assert win.ui.btn_tools.width() > small
    finally:
        win.view.apply_theme({})
        QApplication.instance().setStyleSheet(app_style)


def test_the_list_of_changes_shows_bold_not_stars():
    assert news.marked("**Pliki** `a<b`") == "<b>Pliki</b> <code>a&lt;b</code>"
    assert news.plain("**Pliki** i `x`") == "Pliki i x"


def test_the_chat_keeps_its_text_right_after_the_computer_starts(env, monkeypatch):
    win, proj, H = env
    filelinks._made.clear()
    filelinks._names.clear()
    monkeypatch.setattr(filelinks.time, "monotonic", lambda: 3.0)
    assert filelinks.linkify(win.projects.project, "<p>zwykły tekst</p>") == "<p>zwykły tekst</p>"
    assert 'href="file:' in filelinks.linkify(win.projects.project, "<p>Player.cs</p>")
