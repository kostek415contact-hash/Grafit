# Grafit – code layout (for developers)

[Wersja polska](architektura.md) · [manual](manual.en.md)

Python + PyQt6, no other dependencies. One window; pages are shown by `show_page`, no pop-ups.

## Layers
```
core  →  llm, workspace, chat  →  modes  →  extensions  →  agent  →  system  →  ui
```
Read from the left: a package may use only the packages to its left. Widgets live only in `ui/`
(one exception: `modes/ui_shot.py`, its own process). `tests/test_architecture.py` keeps it that way.

Everything below `ui/` works without the window and can be tested on its own.

## Parts of the window
`MainWindow` holds only the shared services (settings, chats, server, downloads, statistics) and the parts in `ui/window/`.
Each part is an object of its own (`Component`) with its own state, declared in `__init__`. Another part is reached
through the window (`self.app.serving.load_model()`), widgets through `self.ui`. `tests/test_components.py` checks that
every name used exists on its owner and that the window collects no state of its own. No file is longer than 400 lines
(`tests/test_architecture.py`).

## The path of a request
1. `send` → `_new_answer` → `_start_worker`: `agent/request.py` builds the system prompt and the tool list.
2. `llm/client.StreamWorker` reads the stream from llama-server or a network model.
3. `on_done` → `agent/loop.ToolLoop.start`: the loop refuses broken and repeated calls.
4. The loop's host (`run` in `ui/window/agent.py`) carries a call out: files through `agent/builtin.py` and `workspace/tools.py`.
5. A file change is a proposal → `_decide` → write, restore point, chat history.

`render` draws the chat: `ChatView.parts()` splits it into older turns and the last one, and `ChatPane` replaces only the last one.

## Rules that must not be broken
1. Model tools never leave the project folder (`Project.resolve`).
2. Protected files are refused by `Project.check_write`; restoring uses the same check.
3. Tests, builds, plugin programs and the internet need the user's consent (`agent/policy.py`, `ui/window/`).
4. No pop-up windows.

## How to change things
- **A new model tool:** schema in `workspace/tool_schemas.py`, behaviour in `ToolBox` (if it cannot answer at once: in `run` in `ui/window/agent.py`), label in `tool_schemas.describe_call`. If it only reads, add it to `PLAN_TOOLS` in `agent/prompts.py`.
- **A new model setting:** default in `core/config.DEFAULT_PROFILE`, field and help in `ui/pages/settings_fields.py`, argument in `llm/server.py`.
- **A new PCB block:** an entry in `modes/pcb/blocks.json` (ports, parts, nets). The tests check pads and power.
- **A new page:** a widget in `ui/pages/`, an entry in `ui/window/pages.py`.
- **A new text:** `tr("in Polish")` plus the translation in `core/en.py`.

## Tests and releases
`python3 -m pytest` (fake llama, MCP and ComfyUI servers; updates are blocked in `conftest.py`). Board tests are skipped without the KiCad libraries.

A `git push` to `main` runs the tests and builds the RPM. A new number in `grafit/__init__.py` (and `pyproject.toml`) makes a release; add a section to `CHANGELOG.md` and `CHANGELOG.en.md`.

## Modules

### `core/` – settings and language (needs nothing else from Grafit)
- `config.py` – settings and model profiles
- `paths.py` – data folders
- `holidays.py` – the holiday calendar (dates only)
- `profile_files.py` – profile export and import
- `i18n.py` – language choice
- `en.py` – English texts

### `llm/` – the model and its server
- `server.py` – llama-server process: arguments, start, health, stop
- `client.py` – streaming client
- `remote.py` – network model (OpenAI API)
- `engine.py` – prompt cache and speed test
- `budget.py` – VRAM/RAM limits for `--fit`
- `estimate.py` – memory estimate
- `gguf.py` – GGUF header reader
- `discovery.py` – finds llama-server and models
- `loopguard.py` – notices a model repeating itself

### `workspace/` – your project folder and its protection
- `project.py` – project folder, rules, blocks
- `tools.py` – file tools; edits are proposals
- `tool_schemas.py` – how tools are described to the model and in the chat
- `tool_types.py` – a tool's result and a change waiting for consent
- `restore.py` – restore points
- `codeindex.py` – code search index
- `apisummary.py` – builds `API_SUMMARY.md`
- `docs.py` – project documents
- `tasks.py` – tasks from `ROADMAP.md`
- `attach.py` – `@file` mentions
- `pdftext.py` – the text of PDF files
- `editfile.py` – reading and saving for the file editor
- `runner.py` – tests and build
- `isolate.py` – the `bwrap` sandbox for the model's code
- `gitrepo.py` – Git commands
- `unitycheck.py` – Unity compile errors
- `unityrun.py` – compiling in Unity after changes (in the background or through a script in the editor)
- `playlog.py` – Play mode errors

### `chat/` – saved conversations
- `sessions.py` – chat storage

### `modes/` – kinds of work
- `workkind.py` – detects code / prop / UI / PCB
- `props.py` – 3D prop with Blender
- `blender_prop.py` – runs inside Blender
- `blender_obj.py` – FBX to OBJ inside Blender
- `model3d.py` – reads OBJ and STL
- `bsp.py` – the painting order of faces in the 3D view
- `catalog.py` – what the project has to show
- `results.py` – files kept from the automatic tests
- `uimode.py` – UI mockups
- `ui_shot.py` – renders a mockup in its own process
- `comfy.py` – ComfyUI connection
- `pcb/design.py` – design check, netlist, BOM
- `pcb/blocks.py` – ready-made blocks (data in `blocks.json`)
- `pcb/schematic.py` – draws `.kicad_sch`
- `pcb/wires.py` – wires on the schematic (grid, around the parts)
- `pcb/boardmesh.py` – the board as a 3D model (KiCad Python)
- `pcb/freeroute.py` – routing again with Freerouting (KiCad Python)
- `pcb/board.py` – builds the board with KiCad's Python
- `pcb/boardlib/` – placement (`placing`), tracks (`router`), geometry (`geometry`), sizes (`rules`)
- `pcb/drawings.py` – SVG pictures of board and schematic, ERC and DRC after a board
- `pcb/check.py` – ERC and DRC
- `pcb/symbols.py` – pinouts from KiCad and wiring check
- `pcb/production.py` – Gerbers, part positions, shopping list

### `extensions/` – what is added from outside
- `plugins.py` – commands, skills, plugin folders
- `ext_config.py` – what a plugin declares and what you allowed
- `mcp.py` – MCP servers
- `hook_runs.py` – hooks
- `sandbox.py` – the sandbox
- `agents.py` – plugin agents (read only)
- `hubnet.py` – talking to Hugging Face and GitHub
- `model_search.py` – finding models
- `model_pages.py` – model descriptions and pictures
- `model_download.py` – a model's files and fetching them
- `plugins_hub.py` – plugin catalog and installing
- `downloads.py` – download queue
- `keyring.py` – tokens in the system keyring
- `web.py` – search and pages

### `agent/` – the agent loop (no widgets)
- `loop.py` – tool loop, guard against repeats, plan mode
- `builtin.py` – tools answered at once
- `ask.py` – the model asking the user
- `policy.py` – what needs your consent
- `request.py` – system prompt and tool list
- `prompts.py` – limits and prompts

### `system/` – the computer and the app itself
- `sysinfo.py` – RAM and VRAM
- `sysstats.py` – monitor readouts
- `diagnostics.py` – GPU processes and usage
- `health.py` – what is missing on the system
- `report.py` – fault report
- `updater.py` – updates from GitHub
- `single.py` – one window only
- `backup.py` – settings and chats backup
- `remove.py` – model deletion
- `voice.py` – recording and speech to text
- `testplan.py` – test list from `docs/testy.md`
- `testproject.py` – throw-away test project
- `autotest.py` – tasks of the automatic tests, their checks and the report
- `taskqueue.py` – the task queue on disk and its report
- `screenshot.py` – a screenshot with the desktop's tool
- `compare.py` – project copies and the report of a model comparison

### `ui/` – everything you see
- `main_window.py` – start and close of the window, creates the parts in `window/`
- `chatview.py` – the chat as HTML
- `notesfold.py` – the step that updates the project notes, shown folded apart from the answer
- `chatstats.py` – the numbers under an answer
- `chatpane.py` – replaces only the changed end on screen
- `textfmt.py` – minimal markdown, copy button
- `highlight.py` – code colouring
- `pictures.py` – thumbnails and preview
- `statspop.py` – statistics card
- `sidepanel.py` – right-hand panel
- `modelhub.py` – downloaded models as cards
- `modelcards.py` – model name, card, segmented switch, confirm bar
- `plusmenu.py` – the menu under “+” next to the message box
- `permcard.py` – the card of permissions and sandbox level
- `zoomview.py` – zoomable preview of pictures and SVG
- `filelinks.py` – file names in the chat as links
- `festive.py` – holiday animations over the window
- `festive_art.py` – their drawings
- `meshview.py` – the rotatable 3D view
- `autotests/` – the automatic tests: `app_cases`, `editor_cases`, `model_cases`, `pcb_cases`
- `modelpage.py` – sliders and memory summary
- `modelpanel.py` – model picker under the chat box
- `hubparts.py` – shared card parts
- `widgets.py` – inline widgets instead of pop-ups
- `rows.py` – switches and setting rows
- `overlay.py` – settings overlay
- `news.py` – “What's new”
- `notify.py` – tray and notifications
- `icons.py` – icons drawn in code
- `theme.py` – colours and styles

### `ui/pages/` – pages
- `app_settings.py` – app settings and logs
- `appearance.py` – theme and chat look
- `model_settings.py` – one model's settings
- `settings_fields.py` – setting fields and help
- `model_list.py` – model search
- `model_detail.py` – one model's page and files
- `model_text.py` – short texts about a model (size, will it fit)
- `model_picker.py`, `probe.py` – choosing a file, asking llama-server
- `param_widgets.py`, `profile_actions.py` – setting controls and profiles
- `charts.py` – drawn graphs
- `plugin_page.py` – plugins page
- `runpanel.py` – switching plugin programs on
- `imagehub.py` – image model hub
- `images_page.py` – Images page
- `downloads_page.py` – Downloads page
- `git_page.py` – Git page
- `terminal.py` – your terminal
- `monitor.py` – graphs
- `diag_page.py` – diagnostics
- `help_page.py` – in-app manual
- `project_dialog.py` – projects page
- `restore_page.py` – restore point list
- `backup_page.py` – backup page
- `testing_page.py` – test page
- `files_page.py` – choosing files from the computer inside the window
- `preview_page.py` – the Preview view
- `queue_page.py` – the task queue page
- `compare_page.py` – the model comparison page
- `editor_page.py` – the file editor
- `voice_page.py` – dictation page
- `update_panel.py` – updates in the settings

### `ui/window/` – parts of the main window
- `build.py` – widgets: sidebar, pages, chat
- `modes.py` – switches and which chat is shown
- `server.py` – llama-server start/stop, sleep, benchmark
- `models.py` – choosing, loading and deleting models
- `composer.py` – attachments, pictures, @, dictation, shortcuts
- `chats.py` – chat list and sending
- `projects.py` – open project, right panel, Unity
- `generation.py` – one answer: request, stream, end
- `agent.py` – the window's side of the agent loop
- `plugin_runs.py` – MCP, hooks and subagents while working
- `outside.py` – internet and KiCad checks
- `changes.py` – approving and undoing changes, tasks
- `actions.py` – tests, props, UI preview
- `boards.py` – PCB: files, board, previews, ERC and DRC
- `autotest.py` – running the automatic tests
- `driver.py` – runs a script without a person (tests and queue)
- `tasks.py` – running the task queue
- `compare.py` – running a model comparison
- `component.py` – the base of every part
- `pages.py` – settings, downloads and help pages
- `images.py` – picture generation
- `view.py` – drawing the chat, status line, theme
- `common.py` – shared labels and limits
- `inputbox.py` – the message box
