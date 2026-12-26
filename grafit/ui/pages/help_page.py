"""The manual, inside the app."""
from PyQt6.QtWidgets import QDialog, QFrame, QTextBrowser, QVBoxLayout
from ...core.i18n import tr

SECTIONS = (
    (tr("Pierwsze kroki"), (
        tr("Kliknij <b>Wybierz model</b> przy polu czatu i wybierz model z listy. Wczyta się sam."),
        tr("Modele pobierzesz w <b>Centrum modeli</b>. Koło zębate przy modelu otwiera jego ustawienia i profile."),
        tr("Żeby model mógł czytać i zmieniać pliki, kliknij <b>Wybierz projekt</b>. Poza ten folder nie wyjdzie."),
    )),
    (tr("Czat"), (
        tr("<b>@</b> dodaje plik z projektu, <b>/</b> pokazuje komendy z pluginów."),
        tr("Pliki i obrazy możesz przeciągnąć albo wkleić (Ctrl+V)."),
        tr("Pod swoją wiadomością: <b>edytuj</b>. Pod odpowiedzią: <b>odpowiedz jeszcze raz</b>. "
        "Zmiany w plikach z poprzedniej próby zostają; cofniesz je w panelu z prawej."),
        tr("Ołówek nad listą czatów (lub dwuklik) zmienia nazwę. <b>Zapisz czat</b> tworzy plik w Dokumentach."),
    )),
    (tr("Zmiany w plikach"), (
        tr("Przy „Pytaj o zmiany” każda zmiana czeka na Twoją zgodę. Obejrzyj ją w panelu z prawej."),
        tr("Plików chronionych (sceny, prefaby i ustawienia Unity, folder .git) model nie zmieni."),
        tr('Przycisk <b>Plan</b>: model najpierw pisze plan i niczego nie zmienia. Pracę zaczyna po Twoim kliknięciu.'),
        tr('<b>Ustawienia → Punkty przywracania</b> cofa pliki do stanu sprzed wybranego polecenia.'),
    )),
    ("Unity", (
        tr("Po zmianie skryptu przełącz się na Unity. Grafit odczyta błędy kompilacji i zapyta, czy je przekazać."),
        tr("Błąd w grze (tryb Play)? Kliknij <b>Błędy z gry</b> pod polem czatu."),
    )),
    ("Git", (
        tr("Zaznacz pliki, wpisz opis i kliknij <b>Zapisz zmiany</b>. <b>Pobierz</b> i <b>Wyślij</b> łączą z serwerem."),
        tr("<b>Cofnij zmiany w pliku</b> zostawia kopię w <code>.grafit/backups/git</code>."),
    )),
    (tr('Terminal i dyktowanie'), (
        tr('<b>Terminal</b> działa w folderze projektu. Model nie ma do niego dostępu.'),
        tr('Dyktowanie: otwórz <b>Ustawienia → Dyktowanie</b>, doinstaluj to, czego brakuje, potem klikaj mikrofon przy polu czatu.'),
    )),
    (tr("Pluginy"), (
        tr("Programy z pluginu (serwery MCP, hooki) działają dopiero, gdy włączysz je na jego stronie. "
        "To obcy kod, więc włączaj tylko od zaufanych autorów."),
    )),
    (tr("Skróty"), (
        tr("Ctrl+Enter wyślij · Ctrl+N nowy czat · Ctrl+F szukaj w czatach · Ctrl+. stop"),
        tr("Ctrl+R odpowiedz jeszcze raz · Ctrl+Shift+A zatwierdź zmianę · Ctrl+Shift+R odrzuć zmianę · F1 instrukcja"),
    )),
    (tr('Język i nowości'), (
        tr('Język zmienisz w <b>Ustawienia → Wygląd</b> (po ponownym uruchomieniu). <b>Ustawienia → Co nowego</b> pokazuje zmiany.'),
    )),
    (tr("Kopia zapasowa"), (
        tr("Ustawienia → Kopia zapasowa. Zapisuje ustawienia, profile i czaty. Tokenów i kluczy w niej nie ma."),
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
