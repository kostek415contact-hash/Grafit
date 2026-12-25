# Grafit – code layout (for developers)

[Wersja polska](architektura.md) · [manual](manual.en.md)

Python + PyQt6, no other dependencies. One window; pages are shown by `show_page`, no pop-ups.

## Layout
`main_window.py` only starts and closes the window. The rest is in `window/`, one file per subject. Each file is a mixin class and `MainWindow` combines them, so they all share the same `self.…`.
This is a split into files, not into independent components: state changed in one part can affect another.

`store.py` and `dialogs.py` are thin entry points: the classes live in their own files and old imports still work.

Code comments are in English; the interface text in the code is Polish, translated in `en.py`.

## The path of a request
`send` → `_new_answer` → `_start_worker` → `client.StreamWorker` (stream from llama-server or a network model) → `on_done` → `_next_tool` → `tools.ToolBox` (project folder only) → proposed edit → `_decide` → write, `restore`, chat history.

`render` draws the chat: `ChatView.parts()` splits it into older turns and the last one, and `ChatPane` replaces only the last one on screen.

## Rules that must not be broken
1. Model tools never leave the project folder (`Project.resolve`).
2. Protected files are refused by `Project.check_write`; restoring uses the same check.
3. Tests, builds, plugin programs and the internet need the user's consent.
4. No pop-up windows.

## How to change things
- **A new model tool:** schema in `tools.SCHEMAS`, behaviour in `ToolBox` (or `_next_tool` in `window/agent.py`), label in `tools.describe_call`. If it only reads, add it to `PLAN_TOOLS`.
- **A new model setting:** default in `config.DEFAULT_PROFILE`, field and help in `settings_fields.py`, argument in `server.py`.
- **A new page:** a widget in its own file, an entry in `window/pages.py`.
- **A new text:** `tr("in Polish")` plus the translation in `en.py`.
- **A new subfolder in `grafit/`:** add it to `packaging/grafit.spec`, or it will be missing from the RPM.

## Tests and releases
`python3 -m pytest` (fake llama, MCP and ComfyUI servers; updates are blocked in `conftest.py`). Board tests are skipped without KiCad. `test_i18n.py` guards the translations, `test_chatpane.py` checks that partial drawing matches a full redraw.

A `git push` to `main` runs the tests and builds the RPM. A new number in `grafit/__init__.py` (and `pyproject.toml`) makes a release; add a section to `CHANGELOG.md` and `CHANGELOG.en.md`.

## Modules

### Start and window
- `__main__.py` – program start
- `main_window.py` – start and close of the window, combines `window/`
- `window/build.py` – widgets: sidebar, pages, chat
- `window/modes.py` – switches and which chat is shown
- `window/server.py` – llama-server start/stop, sleep, benchmark
- `window/models.py` – choosing, loading and deleting models
- `window/generation.py` – one answer: request, stream, end
- `window/agent.py` – tool loop, hooks, MCP, subagents, web
- `window/changes.py` – approving and undoing changes, tasks
- `window/actions.py` – tests, props, PCB, UI preview
- `window/chats.py` – projects and chat list
- `window/composer.py` – attachments, pictures, @, dictation, shortcuts
- `window/pages.py` – settings, downloads and help pages
- `window/images.py` – picture generation
- `window/view.py` – drawing the chat, status line, theme
- `window/common.py` – limits and prompts
- `window/inputbox.py` – the message box

### Model and server
- `server.py` – llama-server process: arguments, start, health, stop
- `client.py` – streaming client
- `remote.py` – network model (OpenAI API)
- `engine.py` – prompt cache and speed test
- `budget.py` – VRAM/RAM limits for `--fit`
- `estimate.py` – memory estimate
- `gguf.py` – GGUF header reader
- `discovery.py` – finds llama-server and models
- `loopguard.py` – notices a model repeating itself
- `config.py` – settings and profiles
- `paths.py` – data folders

### Chat and sessions
- `chatview.py` – the chat as HTML
- `chatpane.py` – replaces only the changed end on screen
- `textfmt.py` – minimal markdown
- `highlight.py` – code colouring
- `sessions.py` – chat storage
- `attach.py` – `@file` mentions
- `pictures.py` – thumbnails and preview
- `statspop.py` – statistics card
- `voice.py` – recording and speech to text
- `voice_page.py` – dictation page

### Tools, project, protection
- `tools.py` – model tools; edits are proposals
- `project.py` – project folder, rules, blocks
- `restore.py` – restore points
- `restore_page.py` – restore point list
- `codeindex.py` – code search index
- `apisummary.py` – builds `API_SUMMARY.md`
- `docs.py` – project documents
- `tasks.py` – tasks from `ROADMAP.md`
- `runner.py` – tests and build
- `gitrepo.py` – Git commands
- `git_page.py` – Git page
- `terminal.py` – your terminal
- `unitycheck.py` – Unity compile errors
- `playlog.py` – Play mode errors

### Plugins and internet
- `plugins.py` – commands, skills, plugin folders
- `ext.py` – MCP servers and hooks
- `agents.py` – plugin agents (read only)
- `runpanel.py` – switching plugin programs on
- `market.py` – where plugins and models come from
- `web.py` – search and pages
- `keyring.py` – tokens in the system keyring

### Kinds of work
- `workkind.py` – detects code / prop / UI / PCB
- `props.py` – 3D prop with Blender
- `blender_prop.py` – runs inside Blender
- `uimode.py` – UI mockups
- `ui_shot.py` – renders a mockup in its own process
- `pcb.py` – design check, netlist, BOM
- `pcb_board.py` – placement and routing (KiCad's Python)
- `kicad.py` – ERC and DRC
- `kicad_symbols.py` – pinouts from KiCad and wiring check
- `comfy.py` – ComfyUI connection
- `images_page.py` – Images page
- `imagehub.py` – image model hub

### Pages and widgets
- `store.py` – entry to model and plugin pages
- `model_list.py` – model search and description
- `modelhub.py` – downloaded models as cards
- `modelpage.py` – sliders and memory summary
- `modelpanel.py` – model picker under the chat box
- `downloads.py` – download queue
- `downloads_page.py` – Downloads page
- `plugin_page.py` – plugins page
- `hubparts.py` – shared card parts
- `dialogs.py` – entry to settings pages
- `settings_fields.py` – model setting fields and help
- `model_settings.py` – one model's settings
- `app_settings.py` – app settings and logs
- `appearance.py` – theme and chat look
- `project_dialog.py` – projects page
- `sidepanel.py` – right-hand panel
- `monitor.py` – graphs
- `diag_page.py` – diagnostics
- `help_page.py` – in-app manual
- `widgets.py` – inline widgets instead of pop-ups
- `rows.py` – switches and setting rows
- `overlay.py` – settings overlay
- `icons.py` – icons drawn in code
- `theme.py` – colours and styles

### The rest
- `i18n.py` – language choice
- `en.py` – English texts
- `news.py` – “What's new”
- `updater.py` – updates from GitHub
- `backup.py` – settings and chats backup
- `backup_page.py` – backup page
- `remove.py` – model deletion
- `notify.py` – tray and notifications
- `sysinfo.py` – RAM and VRAM
- `sysstats.py` – monitor readouts
- `diagnostics.py` – GPU processes and usage
- `health.py` – what is missing on the system
- `report.py` – fault report
- `testing_page.py` – test page
- `testplan.py` – test list from `docs/testy.md`
- `testproject.py` – throw-away test project
