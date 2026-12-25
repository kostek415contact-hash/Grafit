# Grafit – budowa (dla programisty)

Python + PyQt6, bez innych zależności. Jedno okno (`main_window.py`); strony pokazuje `show_page`, bez okienek.

## Przebieg polecenia
`_new_answer` → `client.StreamWorker` (strumień z llama-server lub modelu sieciowego) → wywołania narzędzi
(`_next_tool`) → `tools.ToolBox` (tylko folder projektu) → propozycja zmiany → `_decide` → zapis,
`restore.record`, historia czatu.

## Moduły
| Obszar | Pliki |
|---|---|
| model i serwer | `server`, `client`, `engine`, `budget`, `estimate`, `gguf`, `discovery`, `remote` |
| czat i sesje | `main_window`, `chatview`, `textfmt`, `highlight`, `sessions`, `attach` |
| narzędzia i ochrona | `tools`, `project`, `codeindex`, `apisummary`, `docs`, `tasks`, `restore` |
| Unity, Git, testy | `unitycheck`, `playlog`, `gitrepo`, `git_page`, `runner` |
| pluginy i sieć | `plugins`, `ext`, `agents`, `market`, `store`, `web`, `keyring` |
| tryby | `props`, `pcb`, `kicad`, `uimode`, `ui_shot`, `comfy`, `images_page` |
| reszta | `terminal`, `voice`, `news`, `updater`, `backup`, `theme`, `i18n`, `en` |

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
