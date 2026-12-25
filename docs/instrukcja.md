# Grafit – instrukcja

W aplikacji skróconą instrukcję otwiera **F1**. [English version](manual.en.md)

## Co trzeba mieć
- Fedora, Python 3.10+, `python3-pyqt6`.
- `llama-server` (llama.cpp) i model w formacie GGUF. Grafit sam szuka obu.
- Dodatkowo, według potrzeb: `git`, `bubblewrap` (piaskownica), `libsecret` (tokeny), KiCad 8+ (ERC/DRC),
  ComfyUI (obrazy), Blender (propy), `python3-pywhispercpp` i `pipewire-utils` (dyktowanie).

## Pierwsze kroki
1. Kliknij **Wybierz model** przy polu czatu i wskaż model. Wczyta się sam.
2. Kliknij **Wybierz projekt**. Model widzi tylko ten folder.
3. Napisz, co ma zrobić. Ctrl+Enter wysyła.

Modele pobierzesz w **Centrum modeli**. Koło zębate przy modelu otwiera jego ustawienia i profile.
Przy 8 GB VRAM zacznij od kontekstu 16 tys.

## Czat
- **@** dodaje plik z projektu, **/** pokazuje komendy z pluginów.
- Pliki i obrazy można przeciągnąć albo wkleić (Ctrl+V). Obraz pojawia się jako miniatura nad tekstem.
  Model musi mieć wizję (plik mmproj) — obok nazwy projektu widać **Widzi obrazy** albo **Bez wizji**.
- **edytuj** pod Twoją wiadomością i **odpowiedz jeszcze raz** pod odpowiedzią. Zmiany w plikach z poprzedniej
  próby zostają.
- Ołówek nad listą czatów (lub dwuklik) zmienia nazwę. **Zapisz czat** tworzy plik w Dokumentach.

## Zmiany w plikach
- **Pytaj o zmiany**: każda zmiana czeka na Twoją zgodę. Obejrzyj ją w panelu z prawej.
- **Plan**: najpierw model czyta i pisze plan, niczego nie zmienia. Pracę zaczyna dopiero po Twoim kliknięciu.
- **Ustawienia → Punkty przywracania**: stan plików sprzed każdego polecenia, także po ponownym uruchomieniu.
  Przywrócenie też można cofnąć. Kopie leżą w `.grafit/restore` (30 ostatnich).
- Zablokowane dla modelu: sceny, prefaby, `.meta`, `.asset` Unity, `ProjectSettings`, folder `.git`
  oraz pliki z reguł projektu.

Przy polu czatu włączony przełącznik (Plan, Szukaj, Narzędzia) jest wypełniony i ma ✓. „Automatycznie” dotyczy zmian w plikach; o wejście do internetu Grafit pyta osobno. Treści z sieci mogą próbować sterować modelem, więc przy zadaniach z internetem warto zajrzeć w zmiany (każdą można cofnąć).

Pod odpowiedzią jest przycisk z tok/s. Kliknij go, a nad czatem pojawi się karta z czasami, tokenami, promptem, kontekstem i powodem zatrzymania. Klik obok lub Esc ją zamyka.

Gdy model pracuje, możesz oglądać inne czaty. Baner „Wróć do niego” przenosi z powrotem.

## Unity
- Po zmianie skryptu przełącz się na Unity. Grafit odczyta błędy kompilacji i zapyta, czy je przekazać.
- Błąd w grze (tryb Play)? Kliknij **Błędy z gry** pod polem czatu.

## Git
Zaznacz pliki i kliknij **Zapisz zmiany** (commit). Pusty opis Grafit wypełni sam (można wyłączyć w Ustawienia → Ogólne).
Pod **Gałęzie i opcje** są gałęzie: wpisz nazwę i Enter; **Scal tutaj** i **Usuń** działają na „innej gałęzi”.
**Wyślij** i **Pobierz** widać, gdy projekt ma serwer.
**Cofnij zmiany w pliku** zostawia kopię w `.grafit/backups/git`.

## Terminal
Zwykłe polecenia w folderze projektu. Model nie ma do niego dostępu. **Przekaż wynik modelowi** wstawia wynik
do pola czatu. Programy, które o coś pytają (np. `sudo`), tu nie zadziałają.

## Dyktowanie
1. `sudo dnf install python3-pywhispercpp pipewire-utils`
2. **Ustawienia → Dyktowanie → Pobierz model mowy** (ok. 500 MB).
3. Kliknij mikrofon, mów, kliknij ponownie. Sprawdź tekst i wyślij.

Nagranie nie wychodzi z komputera i jest kasowane po zamianie na tekst. Liczy je procesor.

## Pluginy i internet
Serwery MCP i hooki z pluginu działają dopiero po włączeniu na jego stronie. To obcy kod.
Internet jest domyślnie wyłączony. Po włączeniu wyszukiwanie i strony wymagają zgody lub listy domen.

## Wygląd, język, aktualizacje
- **Ustawienia → Wygląd**: motyw, kolory, rozmiar tekstu, język (po ponownym uruchomieniu).
- O nowej wersji mówi karta w rogu okna. **Ustawienia → Co nowego** pokazuje listę zmian.
- Przy instalacji z RPM aplikacja pobiera paczkę i pokazuje komendę do instalacji.

## Skróty
| Klawisze | Działanie |
|---|---|
| Ctrl+Enter | wyślij |
| Ctrl+N | nowy czat |
| Ctrl+F | szukaj w czatach |
| Ctrl+. | stop |
| Ctrl+R | odpowiedz jeszcze raz |
| Ctrl+Shift+A / R | zatwierdź / odrzuć zmianę |
| F1 | instrukcja |

## Gdzie są dane
| Co | Gdzie |
|---|---|
| ustawienia i profile | `~/.config/grafit` |
| czaty, model mowy | `~/.local/share/grafit` |
| kopie zapasowe | `Dokumenty/Grafit/Kopie` |
| kopie i punkty przywracania | `.grafit/` w projekcie |

## Gdy coś nie działa
- **Model się nie wczytuje:** **Ustawienia → Logi**. Najczęściej brakuje pamięci: zmniejsz kontekst.
- **Model źle używa narzędzi:** spróbuj większego modelu albo trybu **Plan**.
- **Dyktowanie:** strona **Dyktowanie** mówi, czego brakuje.

## PCB
Tryb **PCB**: opisz układ. Grafit zapisze netlistę, listę części i szkic płytki (`pcb/nazwa/nazwa.kicad_pcb`)

Zanim powstanie płytka, Grafit porównuje schemat z nazwami pinów w bibliotekach KiCad. Oczywiste błędy (np. sieć `IO5` na pinie `IO16`) wracają do modelu. To nie jest pełna weryfikacja: nie sprawdza, czy układ działa. Przed zamówieniem płytki sprawdź schemat sam.
z częściami i ścieżkami. Sprawdź rozmieszczenie i DRC. Przy 230 V ścieżki prowadzisz sam.

## Obrazy
**Tworzenie**: opis po angielsku i **Generuj**. **Modele**: centrum modeli obrazów (Hugging Face) — to osobne modele,
nie ten od czatu. **Użyj** wybiera model i ustawia pasujący rozmiar, kroki i CFG.

## Usuwanie modeli
**Na tym komputerze** → ikona kosza przy modelu → **Usuń**. Plik znika z dysku na stałe.

## Pobieranie
Strona **Pobieranie** w menu: co się pobiera, kolejka i historia. Przerwane pobieranie dokończysz przyciskiem **Wznów**.

## Tryb pracy
**Praca: Auto** (przy polu czatu) rozpoznaje z Twojej wiadomości kod, prop 3D, UI albo PCB i pokazuje to na przycisku. Możesz też wybrać ręcznie.
