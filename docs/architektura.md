# Grafit – budowa (dla programisty)

[English version](architecture.en.md) · [instrukcja](instrukcja.md)

Python + PyQt6, bez innych zależności. Jedno okno; strony pokazuje `show_page`, bez okienek.

## Warstwy
```
core  →  llm, workspace, chat  →  modes  →  extensions  →  agent  →  system  →  ui
```
Strzałka czytana od lewej: pakiet może korzystać tylko z pakietów po swojej lewej stronie. Widżety są tylko w `ui/`
(wyjątek: `modes/ui_shot.py`, osobny proces). Pilnuje tego `tests/test_architecture.py`.

Wszystko poniżej `ui/` działa bez okna i można to testować osobno.

## Części okna
`MainWindow` trzyma tylko wspólne usługi (ustawienia, czaty, serwer, pobieranie, statystyki) i części z `ui/window/`.
Każda część to osobny obiekt (`Component`) z własnym stanem, zadeklarowanym w `__init__`. Po innej części sięga się
przez okno (`self.app.serving.load_model()`), po widżety przez `self.ui`. `tests/test_components.py` sprawdza, że każda
używana nazwa istnieje u właściciela, a okno nie zbiera własnego stanu. Żaden plik nie ma więcej niż 400 linii
(`tests/test_architecture.py`).

## Przebieg polecenia
1. `send` → `_new_answer` → `_start_worker`: `agent/request.py` buduje instrukcję i listę narzędzi.
2. `llm/client.StreamWorker` czyta strumień z llama-server lub modelu sieciowego.
3. `on_done` → `agent/loop.ToolLoop.start`: pętla odrzuca błędne i powtórzone wywołania.
4. Gospodarz pętli (`ui/window/agent.py`, `run`) wykonuje wywołanie: pliki przez `agent/builtin.py` i `workspace/tools.py`.
5. Zmiana w pliku to propozycja → `_decide` → zapis, punkt przywracania, historia czatu.

Czat rysuje `render`: `ChatView.parts()` dzieli rozmowę na starsze wymiany i ostatnią, a `ChatPane` podmienia tylko tę ostatnią.

## Zasady, których nie wolno złamać
1. Narzędzia modelu nie wychodzą poza folder projektu (`Project.resolve`).
2. Pliki chronione odrzuca `Project.check_write`; ta sama kontrola działa przy przywracaniu.
3. Testy, build, programy z pluginów i internet tylko za zgodą użytkownika (`agent/policy.py`, `ui/window/`).
4. Żadnych wyskakujących okien.

## Jak coś zmienić
- **Nowe narzędzie modelu:** schemat w `workspace/tool_schemas.py`, działanie w `ToolBox` (bez odpowiedzi od ręki: w `run` w `ui/window/agent.py`), opis w `tool_schemas.describe_call`. Jeśli tylko czyta, dopisz do `PLAN_TOOLS` w `agent/prompts.py`.
- **Nowe pole modelu:** domyślna wartość w `core/config.DEFAULT_PROFILE`, pole i opis w `ui/pages/settings_fields.py`, argument w `llm/server.py`.
- **Nowy blok PCB:** wpis w `modes/pcb/blocks.json` (porty, części, sieci). Testy sprawdzą pady i zasilanie.
- **Nowa strona:** widżet w `ui/pages/`, wpis w `ui/window/pages.py`.
- **Nowy napis:** `tr("po polsku")` i tłumaczenie w `core/en.py`.

## Testy i wydania
`python3 -m pytest` (fałszywe serwery llama, MCP i ComfyUI; aktualizacje zablokowane w `conftest.py`). Testy płytek pomijają się bez bibliotek KiCad.

`git push` na `main` uruchamia testy i buduje RPM. Nowy numer w `grafit/__init__.py` (i `pyproject.toml`) tworzy wydanie; dopisz sekcję w `CHANGELOG.md` i `CHANGELOG.en.md`.

## Moduły

### `core/` – ustawienia i język (nic z Grafita nie potrzebuje)
- `config.py` – ustawienia i profile modeli
- `paths.py` – foldery z danymi
- `holidays.py` – kalendarz świąt (same daty)
- `profile_files.py` – eksport i import profili
- `i18n.py` – wybór języka
- `en.py` – teksty angielskie

### `llm/` – model i serwer
- `server.py` – proces llama-server: argumenty, start, stan, stop
- `client.py` – strumień odpowiedzi
- `remote.py` – model sieciowy (API OpenAI)
- `engine.py` – cache promptu i pomiar szybkości
- `budget.py` – limity VRAM/RAM dla `--fit`
- `estimate.py` – szacunek zużycia pamięci
- `gguf.py` – nagłówek pliku GGUF
- `discovery.py` – wykrywanie llama-server i modeli
- `loopguard.py` – wykrywa powtarzanie się modelu

### `workspace/` – folder projektu i ochrona
- `project.py` – folder projektu, reguły, blokady
- `tools.py` – narzędzia plików; zmiany są propozycjami
- `tool_schemas.py` – opisy narzędzi dla modelu i dla czatu
- `tool_types.py` – wynik narzędzia i zmiana czekająca na zgodę
- `restore.py` – punkty przywracania
- `codeindex.py` – indeks do szukania w kodzie
- `apisummary.py` – tworzy `API_SUMMARY.md`
- `docs.py` – dokumenty projektu
- `tasks.py` – zadania z `ROADMAP.md`
- `attach.py` – `@plik`
- `pdftext.py` – tekst z plików PDF
- `editfile.py` – odczyt i zapis w edytorze plików
- `runner.py` – testy i build
- `isolate.py` – piaskownica `bwrap` dla kodu modelu
- `gitrepo.py` – polecenia Git
- `unitycheck.py` – błędy kompilacji Unity
- `unityrun.py` – kompilacja w Unity po zmianach (w tle lub przez skrypt w edytorze)
- `playlog.py` – błędy z trybu Play

### `chat/` – zapisane rozmowy
- `sessions.py` – zapis czatów

### `modes/` – rodzaje pracy
- `workkind.py` – rozpoznaje kod / prop / UI / PCB
- `props.py` – prop 3D w Blenderze
- `blender_prop.py` – skrypt działający w Blenderze
- `blender_obj.py` – FBX na OBJ w Blenderze
- `model3d.py` – czyta OBJ i STL
- `bsp.py` – kolejność rysowania ścian w podglądzie 3D
- `catalog.py` – co projekt ma do pokazania
- `results.py` – pliki zachowane po testach automatycznych
- `uimode.py` – makiety UI
- `ui_shot.py` – zrzut makiety w osobnym procesie
- `comfy.py` – połączenie z ComfyUI
- `pcb/design.py` – sprawdzanie projektu, netlista, BOM
- `pcb/blocks.py` – gotowe bloki (dane w `blocks.json`)
- `pcb/schematic.py` – rysuje `.kicad_sch`
- `pcb/wires.py` – przewody na schemacie (siatka, omijanie części)
- `pcb/boardmesh.py` – płytka jako model 3D (Python KiCad)
- `pcb/freeroute.py` – ponowne prowadzenie ścieżek przez Freerouting (Python KiCad)
- `pcb/board.py` – buduje płytkę w Pythonie KiCad
- `pcb/boardlib/` – rozmieszczenie (`placing`), ścieżki (`router`), geometria (`geometry`), wymiary (`rules`)
- `pcb/drawings.py` – obrazy SVG płytki i schematu, ERC i DRC po zrobieniu płytki
- `pcb/check.py` – ERC i DRC
- `pcb/symbols.py` – piny z bibliotek KiCad i kontrola połączeń
- `pcb/production.py` – gerbery, pozycje części, lista zakupów

### `extensions/` – to, co z zewnątrz
- `plugins.py` – komendy, umiejętności, miejsca pluginów
- `ext_config.py` – co deklaruje plugin i na co się zgodziłeś
- `mcp.py` – serwery MCP
- `hook_runs.py` – hooki
- `sandbox.py` – piaskownica
- `agents.py` – agenci z pluginów (tylko czytają)
- `hubnet.py` – połączenie z Hugging Face i GitHubem
- `model_search.py` – szukanie modeli
- `model_pages.py` – opisy modeli i obrazy
- `model_download.py` – pliki modelu i pobieranie
- `plugins_hub.py` – katalog i instalacja pluginów
- `downloads.py` – kolejka pobierania
- `keyring.py` – tokeny w portfelu systemowym
- `web.py` – wyszukiwanie i strony

### `agent/` – pętla agenta (bez widżetów)
- `loop.py` – pętla narzędzi, ochrona przed zapętleniem, tryb planu
- `builtin.py` – narzędzia z gotową odpowiedzią
- `ask.py` – pytanie modelu do użytkownika
- `policy.py` – co wymaga Twojej zgody
- `request.py` – instrukcja systemowa i lista narzędzi
- `prompts.py` – limity i teksty dla modelu

### `system/` – komputer i sam program
- `sysinfo.py` – RAM i VRAM
- `sysstats.py` – odczyty dla monitora
- `diagnostics.py` – programy na GPU i statystyki
- `health.py` – czego brakuje w systemie
- `report.py` – raport błędu
- `updater.py` – aktualizacje z GitHuba
- `single.py` – tylko jedno okno programu
- `backup.py` – kopia ustawień i czatów
- `remove.py` – usuwanie modelu
- `voice.py` – nagrywanie i zamiana na tekst
- `testplan.py` – lista testów z `docs/testy.md`
- `testproject.py` – projekt testowy
- `autotest.py` – zadania testów automatycznych, sprawdzenia i raport
- `taskqueue.py` – kolejka zadań na dysku i jej raport
- `screenshot.py` – zrzut ekranu programem pulpitu
- `compare.py` – kopie projektu i raport porównania modeli

### `ui/` – wszystko, co widać
- `main_window.py` – start i zamknięcie okna, tworzy części z `window/`
- `chatview.py` – rozmowa jako HTML
- `notesfold.py` – krok aktualizacji notatek projektu, pokazywany zwinięty obok odpowiedzi
- `chatstats.py` – liczby pod odpowiedzią
- `chatpane.py` – podmienia tylko zmieniony koniec czatu
- `textfmt.py` – prosty markdown, przycisk kopiowania
- `highlight.py` – kolorowanie kodu
- `pictures.py` – miniatury i podgląd obrazów
- `statspop.py` – karta statystyk
- `sidepanel.py` – panel z prawej
- `modelhub.py` – pobrane modele jako karty
- `modelcards.py` – nazwa modelu, karta, przełącznik, pasek potwierdzenia
- `plusmenu.py` – menu pod „+” przy polu wiadomości
- `permcard.py` – karta uprawnień i poziomu piaskownicy
- `zoomview.py` – powiększany podgląd obrazów i SVG
- `filelinks.py` – nazwy plików w czacie jako odnośniki
- `festive.py` – animacje świąteczne nad oknem
- `festive_art.py` – rysunki do nich
- `meshview.py` – obracany widok 3D
- `autotests/` – testy automatyczne: `app_cases`, `editor_cases`, `model_cases`, `pcb_cases`
- `modelpage.py` – suwaki i podsumowanie pamięci
- `modelpanel.py` – wybór modelu pod polem czatu
- `hubparts.py` – wspólne elementy kart
- `widgets.py` – elementy zamiast okienek
- `rows.py` – przełączniki i wiersze ustawień
- `overlay.py` – nakładka ustawień
- `news.py` – „Co nowego”
- `notify.py` – zasobnik i powiadomienia
- `icons.py` – ikony rysowane w kodzie
- `theme.py` – kolory i style

### `ui/pages/` – strony
- `app_settings.py` – ustawienia programu i logi
- `appearance.py` – motyw i wygląd czatu
- `model_settings.py` – ustawienia jednego modelu
- `settings_fields.py` – pola ustawień i ich opisy
- `model_list.py` – wyszukiwanie modeli
- `model_detail.py` – strona jednego modelu i jego pliki
- `model_text.py` – krótkie opisy modelu (rozmiar, czy się zmieści)
- `model_picker.py`, `probe.py` – wybór pliku, pytanie llama-server
- `param_widgets.py`, `profile_actions.py` – kontrolki ustawień i profile
- `charts.py` – rysowane wykresy
- `plugin_page.py` – strona pluginów
- `runpanel.py` – włączanie programów pluginu
- `imagehub.py` – centrum modeli obrazów
- `images_page.py` – strona Obrazy
- `downloads_page.py` – strona Pobieranie
- `git_page.py` – strona Git
- `terminal.py` – Twój terminal
- `monitor.py` – wykresy
- `diag_page.py` – diagnostyka
- `help_page.py` – instrukcja w programie
- `project_dialog.py` – strona projektów
- `restore_page.py` – lista punktów przywracania
- `backup_page.py` – strona kopii
- `testing_page.py` – strona testów
- `files_page.py` – wybór plików z komputera w oknie programu
- `preview_page.py` – widok „Podgląd”
- `queue_page.py` – strona kolejki zadań
- `compare_page.py` – strona porównania modeli
- `editor_page.py` – edytor plików
- `voice_page.py` – strona dyktowania
- `update_panel.py` – aktualizacje w ustawieniach

### `ui/window/` – części okna głównego
- `build.py` – budowa widżetów: pasek boczny, strony, czat
- `modes.py` – przełączniki i wybór oglądanego czatu
- `server.py` – start i stop llama-server, uśpienie, pomiar
- `models.py` – wybór, ładowanie i usuwanie modeli
- `composer.py` – załączniki, obrazy, @, dyktowanie, skróty
- `chats.py` – lista czatów i wysyłanie
- `projects.py` – otwarty projekt, prawy panel, Unity
- `generation.py` – jedna odpowiedź: zapytanie, strumień, koniec
- `agent.py` – strona okna dla pętli agenta
- `plugin_runs.py` – MCP, hooki i podagenci w trakcie pracy
- `outside.py` – internet i sprawdzanie KiCad
- `changes.py` – zatwierdzanie i cofanie zmian, zadania
- `actions.py` – testy, propy, podgląd UI
- `boards.py` – PCB: pliki, płytka, podglądy, ERC i DRC
- `autotest.py` – przebieg testów automatycznych
- `driver.py` – wykonuje scenariusz bez człowieka (testy i kolejka)
- `tasks.py` – przebieg kolejki zadań
- `compare.py` – przebieg porównania modeli
- `component.py` – podstawa każdej części
- `pages.py` – strony ustawień, pobierania, pomocy
- `images.py` – tworzenie obrazów
- `view.py` – rysowanie czatu, pasek stanu, motyw
- `common.py` – wspólne napisy i limity
- `inputbox.py` – pole wpisywania
