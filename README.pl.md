<div align="center">

<img src="packaging/grafit.svg" width="96" alt="">

# Grafit

**Kodowanie z lokalnym modelem AI, w jednym spokojnym oknie.**

Natywna aplikacja na Linuksa (PyQt6), która sama uruchamia i zatrzymuje `llama-server` z [llama.cpp](https://github.com/ggml-org/llama.cpp).
Zrobiona z myślą o małej ilości VRAM i RAM.

[English](README.md) · **Polski**

![Release](https://img.shields.io/github/v/release/kostek415contact-hash/Grafit)
![Platform](https://img.shields.io/badge/platform-Fedora%20Linux-294172)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-GPL--3.0--or--later-green)

<img src="docs/img/chat.png" alt="Grafit: czat, w którym model czyta plik, zmienia go i tłumaczy zmianę" width="900">

<sub>Odpowiedź na zrzucie pochodzi ze sztucznego serwera testowego, nie z prawdziwego modelu.</sub>

</div>

## Dlaczego Grafit

- **Wszystko zostaje na komputerze.** Model działa lokalnie. Internet jest domyślnie wyłączony.
- **Widać, co się dzieje.** W czacie jest myślenie, każde narzędzie, każda zmieniona linia i szybkość odpowiedzi.
- **Model nie wychodzi z projektu.** Narzędzia plików działają tylko w otwartym folderze.
- **Jedno okno.** Ustawienia, pobieranie, Git i reszta to strony programu, bez wyskakujących okienek.

## Co potrafi

| | |
|---|---|
| **Modele** | wyszukiwanie i pobieranie z Hugging Face, ustawienia i nazwane profile dla każdego modelu (eksport i import), limit VRAM/RAM, szacunek pamięci, hibernacja |
| **Czat** | strumień bez limitu czasu, tryb planu, „Kontynuuj”, edycja i ponowne pytanie, streszczanie kontekstu, przycisk kopiowania przy kodzie, dyktowanie, pytania od modelu z odpowiedziami do kliknięcia, noty katalogowe w PDF |
| **Projekt** | czytanie, szukanie i zmiany w plikach; podgląd i cofanie każdej zmiany; punkty przywracania; testy i build za zgodą; edytor plików z **Popraw to**, klikalne nazwy plików |
| **Ochrona** | sceny, prefaby, `.meta`, `.asset` i `ProjectSettings` z Unity są dla modelu zawsze zablokowane |
| **Dokumenty projektu** | `CLAUDE.md`, `ROADMAP.md`, `GAME_DESIGN.md` trafiają do promptu; `API_SUMMARY.md` aktualizuje się sam |
| **PCB** *(niedopracowane, mogą być błędy)* | netlista KiCad, **schemat**, BOM i szkic płytki ze ścieżkami; gotowe bloki (USB-C, USB–UART, auto-reset, zasilanie 3,3 V, LED, przycisk) |
| **Podgląd** | płytki, schematy, obrazy i obracane modele 3D w tym samym oknie; gerbery i lista części do zamówienia |
| **Bez Ciebie** | kolejka zadań, którą model robi, gdy Cię nie ma; automatyczne testy programu |
| **3D, UI, obrazy** | propy z Blendera w FBX, makiety HTML z podglądem, obrazy przez ComfyUI |
| **Rozszerzenia** | pluginy w formacie Claude Code, serwery MCP i hooki, w piaskownicy `bwrap` |
| **Narzędzia** | strona Git, terminal, monitor GPU/RAM, diagnostyka, kopia zapasowa, aktualizacje, tylko jedno okno, dekoracje świąteczne w tle |

## Instalacja

**Z paczki RPM** (zalecane). Pobierz najnowszą z
[Releases](https://github.com/kostek415contact-hash/Grafit/releases), potem:

```sh
sudo dnf install ./grafit-*.noarch.rpm
```

**Ze źródeł**, bez roota:

```sh
sudo dnf install python3-pyqt6
git clone https://github.com/kostek415contact-hash/Grafit.git
sh Grafit/install.sh
```

Potrzebny jest też `llama-server` z llama.cpp (Grafit sam go szuka) i model GGUF (pobierzesz go w *Centrum modeli*).

Opcjonalnie:

| Pakiet | Co daje |
|---|---|
| `bubblewrap` | piaskownica dla pluginów, podglądów i Blendera |
| `git` | strona Git |
| `python3-pyqt6-webengine` | podgląd makiet UI |
| `kicad` (8 lub nowszy do ERC/DRC) | tryb PCB: symbole, footprinty, szkic płytki, sprawdzanie |
| `blender` | tryb propów 3D |

Jeśli wcześniej używałeś `install.sh`, a teraz instalujesz RPM, usuń lokalną kopię:
`rm -rf ~/.local/share/grafit/app ~/.local/bin/grafit ~/.local/share/applications/grafit.desktop`

## Szybki start

1. Otwórz folder projektu (**Projekty → +**).
2. Wybierz model pod polem czatu. Wczytuje się od razu.
3. Pytaj. Zmiany zatwierdzasz w prawym panelu albo ustawiasz **Uprawnienia: zatwierdzaj**.

## Dokumentacja

| | English | Polski |
|---|---|---|
| Instrukcja | [manual](docs/manual.en.md) | [instrukcja](docs/instrukcja.md) |
| Budowa kodu | [architecture](docs/architecture.en.md) | [architektura](docs/architektura.md) |
| Zmiany | [changelog](CHANGELOG.en.md) | [lista zmian](CHANGELOG.md) |
| Plan testów ręcznych | — | [testy](docs/testy.md) |

## Warto wiedzieć

- **Tryb PCB jest niedopracowany i mogą w nim być błędy.** Jego wynik to szkic. Kontrole wyłapują wiele błędów w połączeniach, ale nie wszystkie. Przed zamówieniem sprawdź każdy pin z notą katalogową i uruchom ERC oraz DRC. Nic tu nie sprawdza bezpieczeństwa elektrycznego.
- **Testy uruchamiają Twój kod**, także zmieniony przez model. Najpierw przeczytaj różnice.
- **Małe modele się mylą.** Po to są punkty przywracania i *Cofnij całe zadanie*.

## Dla programisty

```sh
pip install pytest
python3 -m pytest
```

Kod jest ułożony warstwami (`core → llm/workspace/chat → modes → extensions → agent → system → ui`) i pilnuje tego
test. Opis: [architektura](docs/architektura.md). Każdy `push` na `main` uruchamia testy i buduje RPM; nowy numer
wersji publikuje wydanie.

## Licencja

GPL-3.0-or-later, zobacz [LICENSE](LICENSE).
