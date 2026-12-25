# Grafit

[English](README.en.md)

Lekka, natywna aplikacja (PyQt6) do kodowania z lokalnym modelem AI. Sama uruchamia i zatrzymuje `llama-server` z llama.cpp.
Działa z dowolnymi projektami; ma dodatkowe zabezpieczenia dla Unity.

## Dokumentacja

- [Instrukcja po polsku](docs/instrukcja.md)
- [English manual](docs/manual.en.md)
- [Budowa kodu](docs/architektura.md) · [code layout](docs/architecture.en.md)
- [Duży test z promptami](docs/testy.md)
- [Lista zmian](CHANGELOG.md) · [in English](CHANGELOG.en.md)

## Instalacja z paczki RPM

GitHub Actions (`.github/workflows/rpm.yml`) po każdym `git push` na `main` uruchamia testy i buduje RPM.
Gdy numer w `grafit/__init__.py` jest nowy, paczka trafia do **Releases** jako `v<wersja>`.

```
sudo dnf install ./grafit-<wersja>-1.noarch.rpm
```

Jeśli wcześniej używałeś `install.sh`, usuń lokalną kopię, żeby nie przesłaniała paczki:
`rm -rf ~/.local/share/grafit/app ~/.local/bin/grafit ~/.local/share/applications/grafit.desktop`

## Instalacja ze źródeł (Fedora)

```
sudo dnf install python3-pyqt6
sh install.sh
```

Instaluje do `~/.local/share/grafit/app` (bez roota) i dodaje „Grafit” do menu. Ustawienia i czaty z wersji „kod-lokalny” są przejmowane przy pierwszym uruchomieniu.
Starą paczkę RPM można usunąć: `sudo dnf remove kod-lokalny`.

## Co potrafi

- Tryb planu, punkty przywracania, indeks kodu, terminal w oknie, dyktowanie (whisper.cpp).
- Interfejs po polsku albo po angielsku.
- Profile modelu, budżet VRAM (`--fit`), biblioteka GGUF, wykrywanie `llama-server`.
- Czat ze strumieniem bez limitu czasu, zapis na bieżąco, „Kontynuuj”.
- Każdy model ma własne ustawienia i nazwane profile (profil wybierasz obok modelu na liście przy polu czatu, ⚙ otwiera ustawienia w tym samym panelu): suwaki, szacunek pamięci, opis pod ⓘ i przywracanie wartości domyślnych.
- Wizja: przy włączonej opcji i pliku mmproj obraz z projektu wskazany przez @ trafia do modelu.
- Narzędzia tylko w folderze projektu. Każda edycja to diff do zatwierdzenia, z cofaniem i kopią w `.grafit/backups/`.
- Sceny, prefaby, `.meta`, `.asset` Unity i `ProjectSettings` są zablokowane na stałe.
- `CLAUDE.md`, `ROADMAP.md`, `GAME_DESIGN.md` trafiają do promptu; `API_SUMMARY.md` aktualizuje się sam.
- Lista zadań z `ROADMAP.md` (sekcja „Teraz”) nad polem czatu.
- Po zmianie w kodzie aplikacja pyta, czy uruchomić testy lub build; błędy wracają do modelu (do 3 prób).
- Hibernacja modelu (cache na dysk), także automatyczna po starcie wybranego programu.
- Czat pokazuje, co model myśli, czego używa (narzędzia, pluginy, internet), gdzie i co zmienia; bloki zwija się strzałką.
- Centrum modeli pobiera modele GGUF z Hugging Face (wznawianie, sprawdzenie sumy kontrolnej, ocena czy zmieści się w pamięci).
- Pluginy: instalacja komend i umiejętności z katalogów w formacie Claude Code oraz serwery MCP i hooki, które włączasz ręcznie na stronie pluginu. Programy lokalne działają w piaskownicy `bwrap`: folder domowy jest ukryty, projekt tylko do odczytu, hooki bez internetu. Każde użycie narzędzia MCP wymaga zgody.
- Git: zmienione pliki, podgląd różnic, commit, wysyłka i cofanie pliku, tylko po Twoim kliknięciu (cofnięta wersja zostaje w `.grafit/backups/git`).
- Unity: po zmianie skryptów przez model Grafit czyta `Editor.log` i proponuje przekazać mu błędy kompilacji.
- Pliki można przeciągnąć lub wkleić do czatu (także obraz ze schowka); wyszukiwarka przeszukuje treść czatów; „Zapisz czat” tworzy plik `.md` w Dokumentach.
- Narzędzia serwerów MCP można wyłączać pojedynczo, z licznikiem tokenów; tokeny trafiają do portfela systemowego (`secret-tool`, KWallet).
- Agenci z pluginów: pomocnik z osobnym kontekstem, który tylko czyta projekt i oddaje raport.
- Czat: edycja wiadomości, „odpowiedz jeszcze raz”, własne nazwy czatów, kolorowanie kodu, skróty klawiszowe (F1 pokazuje instrukcję).
- Git: także pobieranie zmian (tylko bez scalania) i gałęzie.
- Unity: „Błędy z gry” przekazuje modelowi wyjątki z trybu Play.
- Kopia zapasowa ustawień, profili i czatów (bez tokenów i kluczy).
- Motywy i własne kolory w Ustawieniach → Wygląd.
- Diagnostyka: wykresy GPU/VRAM/RAM/CPU, programy na karcie, pomiar profilu, statystyki.
- `@plik` w polu czatu dołącza plik z projektu.
- Kompakcja kontekstu: automatyczna (próg w Ustawienia → Kontekst) lub przyciskiem „Streść”, z cofnięciem.
- „Cofnij całe zadanie” przywraca pliki sprzed ostatniego polecenia (dopóki aplikacja jest otwarta).
- Tryb „prop 3D”: model pisze skrypt Blendera (`Tools/Props/`), po Twojej zgodzie powstaje FBX i podgląd (w piaskownicy `bwrap`); dla Unity dochodzi skrypt tworzący prefaby.
- Obrazy: generowanie przez lokalne ComfyUI (SD 1.5 / SDXL lub własny workflow API); model językowy jest na ten czas usypiany, potem wraca.
- Tryb „UI”: makieta HTML w `Tools/UI/` z podglądem w czacie (bez JavaScriptu i sieci; wymaga `python3-pyqt6-webengine`).
- Tryb „PCB”: model opisuje układ w `Tools/PCB/*.json`; aplikacja sprawdza footprinty i pady w bibliotekach KiCad i zapisuje netlistę, BOM i tabelę połączeń w `pcb/`. Netlisty nie da się sprawdzić ERC. Jeśli w projekcie są pliki `.kicad_sch` / `.kicad_pcb`, przycisk „Sprawdź w KiCad” uruchamia ERC i DRC (KiCad 8+). To nie jest kontrola bezpieczeństwa.
- Internet (domyślnie wyłączony): wyszukiwanie i strony za zgodą lub z listy domen; adresy lokalne są blokowane. Po użyciu sieci testy nie startują same; zmiany w plikach działają według przełącznika „Zmiany”.
- Model sieciowy (API zgodne z OpenAI) jako opcjonalny przełącznik.
- Powiadomienia i zasobnik systemowy.
- Komendy `/nazwa` z `.claude/commands` i skille z `.claude/skills` (projekt i katalog domowy); hooki i MCP tylko z pluginów zainstalowanych w Grafit.
- Aktualizacje: Ustawienia → Aktualizacje (gałąź `main` tego repozytorium). Instalacja tylko po kliknięciu; przy instalacji z RPM aplikacja pobiera nową paczkę i pokazuje komendę.

## Uwaga o poleceniach testów

Polecenia zapisują się w Twojej konfiguracji (nie w projekcie) i są uruchamiane dopiero po kliknięciu. Testy wykonują kod projektu, także ten zmieniony przez model, więc czytaj diffy przed zatwierdzeniem.
W trybie „akceptuj w sesji” aplikacja pyta przed każdym uruchomieniem.

## Testy aplikacji

```
pip install pytest
python3 -m pytest
```
