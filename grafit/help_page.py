"""The manual, inside the app."""
from PyQt6.QtWidgets import QDialog, QFrame, QTextBrowser, QVBoxLayout

SECTIONS = (
    ("Pierwsze kroki", (
        "Kliknij <b>Wybierz model</b> przy polu czatu i wybierz model z listy. Wczyta się sam.",
        "Modele pobierzesz w <b>Centrum modeli</b>. Koło zębate przy modelu otwiera jego ustawienia i profile.",
        "Żeby model mógł czytać i zmieniać pliki, kliknij <b>Wybierz projekt</b>. Poza ten folder nie wyjdzie.",
    )),
    ("Czat", (
        "<b>@</b> dodaje plik z projektu, <b>/</b> pokazuje komendy z pluginów.",
        "Pliki i obrazy możesz przeciągnąć albo wkleić (Ctrl+V).",
        "Pod swoją wiadomością: <b>edytuj</b>. Pod odpowiedzią: <b>odpowiedz jeszcze raz</b>. "
        "Zmiany w plikach z poprzedniej próby zostają; cofniesz je w panelu z prawej.",
        "Ołówek nad listą czatów (lub dwuklik) zmienia nazwę. <b>Zapisz czat</b> tworzy plik w Dokumentach.",
    )),
    ("Zmiany w plikach", (
        "Przy „Pytaj o zmiany” każda zmiana czeka na Twoją zgodę. Obejrzyj ją w panelu z prawej.",
        "Plików chronionych (sceny, prefaby i ustawienia Unity, folder .git) model nie zmieni.",
    )),
    ("Unity", (
        "Po zmianie skryptu przełącz się na Unity. Grafit odczyta błędy kompilacji i zapyta, czy je przekazać.",
        "Błąd w grze (tryb Play)? Kliknij <b>Błędy z gry</b> pod polem czatu.",
    )),
    ("Git", (
        "Zaznacz pliki, wpisz opis i kliknij <b>Zapisz commit</b>. <b>Pobierz</b> i <b>Wyślij</b> łączą z serwerem.",
        "<b>Cofnij zmiany w pliku</b> zostawia kopię w <code>.grafit/backups/git</code>.",
    )),
    ("Pluginy", (
        "Programy z pluginu (serwery MCP, hooki) działają dopiero, gdy włączysz je na jego stronie. "
        "To obcy kod, więc włączaj tylko od zaufanych autorów.",
    )),
    ("Skróty", (
        "Ctrl+Enter wyślij · Ctrl+N nowy czat · Ctrl+F szukaj w czatach · Ctrl+. stop",
        "Ctrl+R odpowiedz jeszcze raz · Ctrl+Shift+A zatwierdź zmianę · Ctrl+Shift+R odrzuć zmianę · F1 instrukcja",
    )),
    ("Kopia zapasowa", (
        "Więcej → Kopia zapasowa. Zapisuje ustawienia, profile i czaty. Tokenów i kluczy w niej nie ma.",
    )),
)


class HelpPage(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.view = QTextBrowser(objectName="about")
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setHtml("".join("<h3>%s</h3><ul>%s</ul>" % (title, "".join("<li>%s</li>" % x for x in rows))
                                  for title, rows in SECTIONS))
        v.addWidget(self.view)
