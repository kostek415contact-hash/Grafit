# Grafit – budowa (dla programisty)

[English version](architecture.en.md) · [instrukcja](instrukcja.md)

Python + PyQt6, bez innych zależności. Jedno okno; strony pokazuje `show_page`, bez okienek.

## Układ
`main_window.py` tylko uruchamia i zamyka okno. Reszta okna jest w `window/`, po jednym pliku na temat. Każdy plik to klasa (mixin) z metodami, a `MainWindow` składa je razem, więc wszystkie widzą te same `self.…`.
To podział na pliki, a nie na niezależne komponenty: zmiana stanu w jednej części może wpływać na inną.

`store.py` i `dialogs.py` to cienkie wejścia: klasy są w osobnych plikach, a stare importy nadal działają.

## Przebieg polecenia
`send` → `_new_answer` → `_start_worker` → `client.StreamWorker` (strumień z llama-server lub modelu sieciowego) → `on_done` → `_next_tool` → `tools.ToolBox` (tylko folder projektu) → propozycja zmiany → `_decide` → zapis, `restore`, historia czatu.

Czat rysuje `render`: `ChatView.parts()` dzieli rozmowę na starsze wymiany i ostatnią, a `ChatPane` podmienia na ekranie tylko tę ostatnią.

## Zasady, których nie wolno złamać
1. Narzędzia modelu nie wychodzą poza folder projektu (`Project.resolve`).
2. Pliki chronione odrzuca `Project.check_write`; ta sama kontrola działa przy przywracaniu.
3. Testy, build, programy z pluginów i internet tylko za zgodą użytkownika.
4. Żadnych wyskakujących okien.

## Jak coś zmienić
- **Nowe narzędzie modelu:** schemat w `tools.SCHEMAS`, działanie w `ToolBox` (albo w `window/agent.py`, `_next_tool`), opis w `tools.describe_call`. Jeśli tylko czyta, dopisz do `PLAN_TOOLS`.
- **Nowe pole modelu:** domyślna wartość w `config.DEFAULT_PROFILE`, pole i opis w `settings_fields.py`, argument w `server.py`.
- **Nowa strona:** widżet w osobnym pliku, wpis w `window/pages.py`.
- **Nowy napis:** `tr("po polsku")` i tłumaczenie w `en.py`.
- **Nowy podfolder w `grafit/`:** dopisz go w `packaging/grafit.spec`, inaczej nie trafi do RPM.

## Testy i wydania
`python3 -m pytest` (fałszywe serwery llama, MCP i ComfyUI; aktualizacje zablokowane w `conftest.py`). Testy płytek pomijają się bez KiCad. `test_i18n.py` pilnuje tłumaczeń, `test_chatpane.py` zgodności częściowego rysowania z pełnym.

`git push` na `main` uruchamia testy i buduje RPM. Nowy numer w `grafit/__init__.py` (i `pyproject.toml`) tworzy wydanie; dopisz sekcję w `CHANGELOG.md` i `CHANGELOG.en.md`.

## Moduły

### Start i okno
- `__main__.py` – uruchomienie programu
- `main_window.py` – start i zamknięcie okna, składa części z `window/`
- `window/build.py` – budowa widżetów: pasek boczny, strony, czat
- `window/modes.py` – przełączniki i wybór oglądanego czatu
- `window/server.py` – start i stop llama-server, uśpienie, pomiar
- `window/models.py` – wybór, ładowanie i usuwanie modeli
- `window/generation.py` – jedna odpowiedź: zapytanie, strumień, koniec
- `window/agent.py` – pętla narzędzi, hooki, MCP, podagenci, sieć
- `window/changes.py` – zatwierdzanie i cofanie zmian, zadania
- `window/actions.py` – testy, propy, PCB, podgląd UI
- `window/chats.py` – projekty i lista czatów
- `window/composer.py` – załączniki, obrazy, @, dyktowanie, skróty
- `window/pages.py` – strony ustawień, pobierania, pomocy
- `window/images.py` – tworzenie obrazów
- `window/view.py` – rysowanie czatu, pasek stanu, motyw
- `window/common.py` – limity i teksty dla modelu
- `window/inputbox.py` – pole wpisywania

### Model i serwer
- `server.py` – proces llama-server: argumenty, start, stan, stop
- `client.py` – strumień odpowiedzi
- `remote.py` – model sieciowy (API OpenAI)
- `engine.py` – cache promptu i pomiar szybkości
- `budget.py` – limity VRAM/RAM dla `--fit`
- `estimate.py` – szacunek zużycia pamięci
- `gguf.py` – nagłówek pliku GGUF
- `discovery.py` – wykrywanie llama-server i modeli
- `loopguard.py` – wykrywa powtarzanie się modelu
- `config.py` – ustawienia i profile
- `paths.py` – foldery z danymi

### Czat i sesje
- `chatview.py` – rozmowa jako HTML
- `chatpane.py` – podmienia na ekranie tylko zmieniony koniec czatu
- `textfmt.py` – prosty markdown
- `highlight.py` – kolorowanie kodu
- `sessions.py` – zapis czatów
- `attach.py` – `@plik`
- `pictures.py` – miniatury i podgląd obrazów
- `statspop.py` – karta statystyk
- `voice.py` – nagrywanie i zamiana na tekst
- `voice_page.py` – strona dyktowania

### Narzędzia, projekt, ochrona
- `tools.py` – narzędzia modelu; zmiany są propozycjami
- `project.py` – folder projektu, reguły, blokady
- `restore.py` – punkty przywracania
- `restore_page.py` – lista punktów
- `codeindex.py` – indeks do szukania w kodzie
- `apisummary.py` – tworzy `API_SUMMARY.md`
- `docs.py` – dokumenty projektu
- `tasks.py` – zadania z `ROADMAP.md`
- `runner.py` – testy i build
- `gitrepo.py` – polecenia Git
- `git_page.py` – strona Git
- `terminal.py` – Twój terminal
- `unitycheck.py` – błędy kompilacji Unity
- `playlog.py` – błędy z trybu Play

### Pluginy i internet
- `plugins.py` – komendy, umiejętności, miejsca pluginów
- `ext.py` – serwery MCP i hooki
- `agents.py` – agenci z pluginów (tylko czytają)
- `runpanel.py` – włączanie programów pluginu
- `market.py` – pobieranie pluginów i modeli
- `web.py` – wyszukiwanie i strony
- `keyring.py` – tokeny w portfelu systemowym

### Rodzaje pracy
- `workkind.py` – rozpoznaje kod / prop / UI / PCB
- `props.py` – prop 3D w Blenderze
- `blender_prop.py` – skrypt działający w Blenderze
- `uimode.py` – makiety UI
- `ui_shot.py` – zrzut makiety w osobnym procesie
- `pcb.py` – sprawdzanie projektu, netlista, BOM
- `pcb_board.py` – rozmieszczenie i ścieżki (w Pythonie KiCad)
- `kicad.py` – ERC i DRC
- `kicad_symbols.py` – piny z bibliotek KiCad i kontrola schematu
- `comfy.py` – połączenie z ComfyUI
- `images_page.py` – strona Obrazy
- `imagehub.py` – centrum modeli obrazów

### Strony i widżety
- `store.py` – wejście do centrum modeli i pluginów
- `model_list.py` – wyszukiwanie i opis modeli
- `modelhub.py` – pobrane modele jako karty
- `modelpage.py` – suwaki i podsumowanie pamięci
- `modelpanel.py` – wybór modelu pod polem czatu
- `downloads.py` – kolejka pobierania
- `downloads_page.py` – strona Pobieranie
- `plugin_page.py` – strona pluginów
- `hubparts.py` – wspólne elementy kart
- `dialogs.py` – wejście do stron ustawień
- `settings_fields.py` – pola ustawień modelu i ich opisy
- `model_settings.py` – ustawienia jednego modelu
- `app_settings.py` – ustawienia programu i logi
- `appearance.py` – motyw i wygląd czatu
- `project_dialog.py` – strona projektów
- `sidepanel.py` – panel z prawej
- `monitor.py` – wykresy
- `diag_page.py` – diagnostyka
- `help_page.py` – instrukcja w programie
- `widgets.py` – elementy zamiast okienek
- `rows.py` – przełączniki i wiersze ustawień
- `overlay.py` – nakładka ustawień
- `icons.py` – ikony rysowane w kodzie
- `theme.py` – kolory i style

### Reszta
- `i18n.py` – wybór języka
- `en.py` – teksty angielskie
- `news.py` – „Co nowego”
- `updater.py` – aktualizacje z GitHuba
- `backup.py` – kopia ustawień i czatów
- `backup_page.py` – strona kopii
- `remove.py` – usuwanie modelu
- `notify.py` – zasobnik i powiadomienia
- `sysinfo.py` – RAM i VRAM
- `sysstats.py` – odczyty dla monitora
- `diagnostics.py` – programy na GPU i statystyki
- `health.py` – czego brakuje w systemie
- `report.py` – raport błędu
- `testing_page.py` – strona testów
- `testplan.py` – lista testów z `docs/testy.md`
- `testproject.py` – projekt testowy
