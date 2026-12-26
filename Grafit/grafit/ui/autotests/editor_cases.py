"""Tests of the file editor, the file names in the chat and the folded sidebar; no model needed."""
from . import APP, case
from .. import filelinks
from ...core.i18n import tr

PLAYER = "Assets/Scripts/Player.cs"


def wrong(*checks) -> str:
    return "; ".join(text for ok, text in checks if not ok)


@case("T63", APP)
def file_editor(t):
    t.win.pages.open_editor(PLAYER)
    page = t.win.pages.page_widget
    before = page.edit.toPlainText()
    page.edit.setPlainText(before + "// test\n")
    page.save()
    saved = t.read(PLAYER).endswith("// test\n")
    copies = list((t.project / ".grafit" / "backups" / "editor").glob("*Player.cs"))
    t.win.pages.close_page()
    return wrong((saved, tr("edytor nie zapisał pliku")), (copies, tr("brak kopii sprzed zapisu")))


@case("T64", APP)
def fix_this(t):
    t.win.ui.input.clear()
    t.win.pages.open_editor(PLAYER)
    page = t.win.pages.page_widget
    page.edit.selectAll()
    page.fix_selection()
    text = t.win.ui.input.toPlainText()
    t.win.ui.input.clear()
    return wrong((PLAYER in text, tr("zaznaczenie nie trafiło do pola czatu")))


@case("T65", APP)
def file_names(t):
    linked = filelinks.linkify(t.win.projects.project, "<p>Player.cs:3</p>")
    return wrong(('href="file:' in linked, tr("nazwa pliku nie jest odnośnikiem")))


@case("T68", APP)
def sidebar(t):
    ui = t.win.ui
    was = not ui.more.isHidden()
    ui.show_more(True, save=False)
    opened = not ui.more.isHidden()
    ui.show_more(False, save=False)
    closed = ui.more.isHidden()
    ui.show_more(was, save=False)
    return wrong((opened and closed, tr("„Więcej” nie rozwija się")))
