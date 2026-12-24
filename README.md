# Grafit

Lekka, natywna aplikacja (PyQt6) do kodowania z lokalnym modelem AI. Sama uruchamia i zatrzymuje `llama-server` z llama.cpp.
Działa z dowolnymi projektami; ma dodatkowe zabezpieczenia dla Unity.

## Instalacja (Fedora)

```
sudo dnf install python3-pyqt6
sh install.sh
```

Instaluje do `~/.local/share/grafit/app` (bez roota) i dodaje „Grafit” do menu. Ustawienia i czaty z wersji „kod-lokalny” są przejmowane przy pierwszym uruchomieniu.
Starą paczkę RPM można usunąć: `sudo dnf remove kod-lokalny`.

## Co potrafi

- Profile modelu, budżet VRAM (`--fit`), biblioteka GGUF, wykrywanie `llama-server`.
- Czat ze strumieniem bez limitu czasu, zapis na bieżąco, „Kontynuuj”.
- Narzędzia tylko w folderze projektu. Każda edycja to diff do zatwierdzenia, z cofaniem i kopią w `.grafit/backups/`.
- Sceny, prefaby, `.meta`, `.asset` Unity i `ProjectSettings` są zablokowane na stałe.
- `CLAUDE.md`, `ROADMAP.md`, `GAME_DESIGN.md` trafiają do promptu; `API_SUMMARY.md` aktualizuje się sam.
- Lista zadań z `ROADMAP.md` (sekcja „Teraz”) nad polem czatu.
- Po zmianie w kodzie aplikacja pyta, czy uruchomić testy lub build; błędy wracają do modelu (do 3 prób).
- Aktualizacje: Ustawienia → Aktualizacje (gałąź `main` tego repozytorium). Instalacja tylko po kliknięciu.

## Uwaga o poleceniach testów

Polecenia zapisują się w Twojej konfiguracji (nie w projekcie) i są uruchamiane dopiero po kliknięciu. Testy wykonują kod projektu, także ten zmieniony przez model, więc czytaj diffy przed zatwierdzeniem.
W trybie „akceptuj w sesji” aplikacja pyta przed każdym uruchomieniem.

## Testy aplikacji

```
pip install pytest
python3 -m pytest
```
