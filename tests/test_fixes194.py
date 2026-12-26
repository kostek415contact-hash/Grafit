"""Scrolling, @ list, pictures and branches."""
import subprocess

from PyQt6.QtGui import QColor, QImage

from grafit.workspace import attach, gitrepo
from grafit.chat.sessions import Session

from .test_agent import app, env  # noqa: F401  (fixture)


def long_chat(win, lines):
    s = Session.new(win.switches._proj_key())
    s.add_user("kod")
    s.start_assistant()
    s.messages[-1]["content"] = "```csharp\n" + "\n".join("int a%d = %d;" % (i, i) for i in range(lines)) + "\n```"
    return s


def test_chat_follows_until_you_scroll_up(env):
    win, _proj, _H = env
    win.show()
    win.chats.session = long_chat(win, 200)
    win.view.render()
    app.processEvents()
    bar = win.ui.chat.verticalScrollBar()
    assert bar.maximum() > 0 and bar.value() == bar.maximum()
    win.chats.session.messages[-1]["content"] = win.chats.session.messages[-1]["content"][:-3] + "int x;\n" * 100 + "```"
    win.view.render()
    app.processEvents()
    assert bar.value() == bar.maximum()
    bar.setValue(100)                         # you scrolled up: the answer may grow, the view stays
    win.view.render()
    app.processEvents()
    assert bar.value() == 100
    bar.setValue(bar.maximum())
    win.view.render()
    assert bar.value() == bar.maximum()


def test_at_list_has_every_file_and_opens_after_punctuation(env):
    win, proj, _H = env
    for i in range(20):
        (proj.root / ("plik%02d.txt" % i)).write_text("x")
    (proj.root / "gleboko" / "w" / "folderze").mkdir(parents=True)
    (proj.root / "gleboko" / "w" / "folderze" / "Inventory.cs").write_text("class Inventory {}")
    win.ui.input.insertPlainText("Czego brakuje?@")
    win.ui.input.moveCursor(win.ui.input.textCursor().MoveOperation.End)
    shown = [win.ui.mentions.item(i).text() for i in range(win.ui.mentions.count())]
    assert "gleboko/w/folderze/Inventory.cs" in shown
    win.composer._insert_mention("gleboko/w/folderze/Inventory.cs")
    assert win.ui.input.toPlainText() == "Czego brakuje? @gleboko/w/folderze/Inventory.cs "
    assert attach.expand(win.ui.input.toPlainText(), proj)[1] == ["gleboko/w/folderze/Inventory.cs"]
    win.ui.input.setPlainText("jan@example")
    win.ui.input.moveCursor(win.ui.input.textCursor().MoveOperation.End)
    assert win.composer._mention_prefix() is None


def test_picture_is_sent_and_shown_above_the_text(env):
    win, proj, _H = env
    image = QImage(640, 480, QImage.Format.Format_RGB32)
    image.fill(QColor("red"))
    image.save(str(proj.root / "zrzut.png"))
    win.ui.input.insertPlainText("zobacz @zr")
    win.ui.input.moveCursor(win.ui.input.textCursor().MoveOperation.End)
    win.composer._insert_mention("zrzut.png")
    assert win.composer.pictures == ["zrzut.png"] and "@" not in win.ui.input.toPlainText()
    s = Session.new(win.switches._proj_key())
    s.add_user("co to?", images=win.composer.pictures)
    assert attach.pictures_of(s.messages[0], proj) == [proj.root / "zrzut.png"]
    sent = attach.with_images([{"role": "user", "content": "co to?"}], s.messages, proj)
    assert sent[0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    win.chats.session = s
    win.view.render()
    assert "<img" in win.ui.chat.toHtml()
    win.view._link(__import__("PyQt6.QtCore").QtCore.QUrl("img:0:0"))
    assert win.pages.page is not None
    win.pages.close_page()


def test_branches_and_commit_without_description(env):
    win, proj, _H = env
    git = ["git", "-C", str(proj.root)]
    subprocess.run(git + ["init", "-q"], check=True)
    for key, value in (("user.name", "a"), ("user.email", "a@a")):
        subprocess.run(git + ["config", key, value], check=True)
    win.projects.open_git()
    page = win.pages.page_widget
    page.commit()                                        # empty description is filled in
    assert page.status.text().startswith("Zapisano commit") and "Zmiany: " in page.status.text()
    main = gitrepo.branch(proj.root)
    page.switch("nowa praca", True)
    assert gitrepo.branch(proj.root) == "nowa-praca"
    (proj.root / "nowy.txt").write_text("1")
    page.refresh()
    page.commit()
    page.switch(main)
    assert not (proj.root / "nowy.txt").exists()
    page.other_box.setCurrentText("nowa-praca")
    page.merge()
    assert (proj.root / "nowy.txt").exists()
    page.delete_branch()
    page.delete_branch()
    assert gitrepo.branches(proj.root) == [main]
    win.pages.close_page()
