# Grafit – budowa (dla programisty)

Python + PyQt6, bez innych zależności. Jedno okno; strony pokazuje `show_page`, bez okienek.
`main_window.py` tylko uruchamia i zamyka okno. Reszta okna jest w `window/`, po jednym pliku na temat. Każdy plik to
klasa (mixin) z metodami; `MainWindow` składa je razem, więc wszystkie widzą te same `self.…`.
Nowa funkcja okna trafia do pliku ze swoim tematem. Nowy podfolder w `grafit/` trzeba dodać w `packaging/grafit.spec`.

## Przebieg polecenia
`_new_answer` → `client.StreamWorker` (strumień z llama-server lub modelu sieciowego) → wywołania narzędzi
(`_next_tool`) → `tools.ToolBox` (tylko folder projektu) → propozycja zmiany → `_decide` → zapis,
`restore.record`, historia czatu.

## Moduły
| Obszar | Pliki |
|---|---|
| model i serwer | `server`, `client`, `engine`, `budget`, `estimate`, `gguf`, `discovery`, `remote` |
| czat i sesje | `window/`, `chatview`, `chatpane`, `textfmt`, `highlight`, `sessions`, `attach` |
| narzędzia i ochrona | `tools`, `project`, `codeindex`, `apisummary`, `docs`, `tasks`, `restore` |
| Unity, Git, testy | `unitycheck`, `playlog`, `gitrepo`, `git_page`, `runner` |
| pluginy i sieć | `plugins`, `ext`, `agents`, `market`, `store`, `web`, `keyring` |
| tryby | `props`, `pcb`, `kicad`, `uimode`, `ui_shot`, `comfy`, `images_page` |
| reszta | `terminal`, `voice`, `news`, `updater`, `backup`, `theme`, `i18n`, `en` |

## Gdzie co zmienić

| Chcę zmienić | Plik |
|---|---|
| układ okna, pasek boczny, pole czatu | `window/build.py` |
| przełączniki pod polem czatu | `window/modes.py` |
| uruchamianie llama-server, uśpienie | `window/server.py` |
| wybór i ładowanie modeli | `window/models.py` |
| zapytanie do modelu i odbiór odpowiedzi | `window/generation.py` |
| narzędzia modelu, MCP, sieć, podagenci | `window/agent.py` (same narzędzia: `tools.py`) |
| zatwierdzanie zmian, lista zadań | `window/changes.py` |
| testy, propy 3D, PCB, podgląd UI | `window/actions.py` |
| projekty i lista czatów | `window/chats.py` |
| załączniki, obrazy, @, dyktowanie, skróty | `window/composer.py` |
| strony ustawień, pobierania, pomocy | `window/pages.py` |
| obrazy z ComfyUI | `window/images.py` |
| rysowanie czatu, pasek stanu, motyw | `window/view.py` |
| limity i teksty dla modelu | `window/common.py` |
| wygląd rozmowy (HTML) | `chatview.py`, `chatpane.py` |
| kolory i style | `theme.py` |
| tłumaczenie angielskie | `en.py` |

## Zasady, których nie wolno złamać
1. Narzędzia modelu nie wychodzą poza folder projektu (`Project.resolve`).
2. Pliki chronione odrzuca `Project.check_write`; ta sama kontrola działa przy przywracaniu.
3. Testy, build, programy z pluginów i internet tylko za zgodą użytkownika.
4. Żadnych wyskakujących okien.

## Napisy i języki
W kodzie jest polski tekst w `tr("…")`, a `en.py` ma tłumaczenie pod tym samym tekstem. Test `test_i18n.py`
pilnuje, żeby żadnego nie brakowało i żeby `%s`/`%d` się zgadzały. Napisów używanych jako dane (np. w plikach)
nie owija się w `tr`.

## Testy i wydania
`python3 -m pytest` (fałszywe serwery llama, MCP i ComfyUI; aktualizacje zablokowane w `conftest.py`).
`git push` na `main` uruchamia testy i buduje RPM. Nowy numer w `grafit/__init__.py` tworzy wydanie;
dopisz wtedy sekcję w `CHANGELOG.md` – z niej jest karta „Co nowego”.
