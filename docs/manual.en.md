# Grafit – manual

[Wersja polska](instrukcja.md) · short version inside the app: **F1** · for developers: [code layout](architecture.en.md)

Grafit is an app for working on code with a local AI model. It runs `llama-server` for you, and the model sees only the folder you choose.
The interface language is set in **Settings → Appearance** and applies after a restart.

## Contents
1. [Installing](#installing)
2. [First steps](#first-steps)
3. [The window](#the-window)
4. [Models and profiles](#models-and-profiles)
5. [Chat](#chat)
6. [File changes and protection](#file-changes-and-protection)
7. [Project](#project)
8. [Kinds of work: code, 3D prop, UI, PCB](#kinds-of-work)
9. [Preview](#preview)
10. [Task queue](#task-queue)
11. [Automatic tests](#automatic-tests)
12. [Images](#images)
13. [Git, Terminal, Unity](#git-terminal-unity)
14. [Plugins, internet, network model](#plugins-internet-network-model)
15. [GPU memory, hibernation, diagnostics](#gpu-memory-hibernation-diagnostics)
16. [Settings](#settings)
17. [Shortcuts, data, backup](#shortcuts-data-backup)
18. [When something does not work](#when-something-does-not-work)

## Installing
**Required:** Fedora, Python 3.10+, `python3-pyqt6`, `llama-server` from llama.cpp and a GGUF model.

**Optional:**

| Package or program | Used for |
|---|---|
| `git` | the Git page |
| `bubblewrap` | sandbox for plugins, props and UI preview |
| `libsecret` | tokens in the system keyring |
| `python3-pyqt6-webengine` | preview of UI mockups |
| KiCad | PCB mode (libraries), ERC and DRC (KiCad 8+) |
| Blender | 3D props |
| ComfyUI | pictures |
| `python3-pywhispercpp`, `pipewire-utils` | dictation |

**From the RPM** (GitHub Releases): `sudo dnf install ./grafit-<version>-1.noarch.rpm`

**From a COPR repository** (updates come with the system): `sudo dnf copr enable <your-login>/grafit && sudo dnf install grafit`, later `sudo dnf upgrade`. The COPR project has to be made once first (below).

### Making the COPR project (once, for the author)
1. Log in at copr.fedorainfracloud.org with a Fedora account and create the project `grafit`, ticking the Fedora versions you use.
2. **Packages → New package → SCM**: Clone URL `https://github.com/kostek415contact-hash/Grafit.git`, build method **make srpm**, tick auto-rebuild.
3. **Settings → Integrations**: copy the webhook URL. On GitHub: **Settings → Webhooks → Add webhook**, paste it, content type `application/json`.
4. Start the first build with **Rebuild**.

`dnf` sees a new version only when the version number changes.

**From source** (no root): run `sh install.sh` in the project folder.

## First steps
1. Click **Choose model** under the chat box. It loads by itself. Models are downloaded in the **Model hub**.
2. Click **Choose project** and pick a folder. The model cannot leave it.
3. Say what to do. **Ctrl+Enter** sends, **Ctrl+.** stops.

If `llama-server` is not found: **Settings → General → Detect automatically**, or point to the file.

With 8 GB of VRAM start with a 16k context.

## The window

Only one Grafit window can be open: starting it again shows the running program. Less used places in the sidebar (Plugins, Images, Queue, Terminal, Monitor, Downloads) are under **More**.
- **Left:** new chat, Model hub, Plugins, Images, Git, Terminal, Monitor, Downloads, projects and recent chats.
- **Top:** model state, VRAM and RAM use.
- **Chat box:** `+` adds a file or picture, the microphone records, the arrow sends.
- **Switches:**
  - **Permissions** – what the model may do without asking and how code is isolated (a card above the button),
  - **Work** – Auto, code, 3D prop, UI or PCB,
  - **Plan** – a plan first, no changes,
  - **Search** – internet access for the model,
  - **Tools** – whether the model may read and change files.
  A switch that is on is filled and has ✓.
- **Right:** a panel with **Roadmap**, **Changes** and **Previews** tabs.

Settings and other pages open inside the same window. **Esc** closes them.

## Models and profiles
The **Model hub** lists models on this computer and searches Hugging Face. It shows whether a model fits in memory. Downloads can be paused and resumed, and files are verified by checksum.

The **gear** next to a model opens its settings. Each model has its own **profiles** (for example “Coding”, “Long context”) which can be added, copied, renamed and deleted. ⓘ explains every field.

**Export and import:** the **⋯** button next to the profile writes it to `Documents/Grafit/Profile/` or adds one from there as a new profile (click **Save** to keep it). A file never carries extra `llama-server` arguments, the address, the port or paths on your computer.

| Field | Meaning |
|---|---|
| Context | how much text the model sees at once; more = more memory |
| GPU layers | how many layers run on the graphics card |
| GPU memory | manual, or with a VRAM limit (`--fit`) |
| MoE layers on CPU | for MoE models larger than the card |
| KV cache type | `q8_0` saves memory |
| Temperature | 0.1–0.4 for predictable code |
| Reasoning budget | server-side limit on thinking |
| Thinking limit (tokens) | next to the context: after this much thinking on one step Grafit asks again, without it |
| Vision, mmproj file | reading pictures |
| Extra arguments | any `llama-server` option |

**Deleting:** Model hub → On this computer → bin icon → **Delete**. The file is removed from disk for good.

## Chat
- **+** opens a menu: a file from the computer (**Ctrl+U**), a project file, made files, a screenshot (region or whole screen), comparing two models, theme, plugins and internet.
- **Screenshot** uses Spectacle: Grafit steps aside, you select, the picture goes into the message (the model needs vision).
- **@** adds a project file, **/** lists commands.
- **⧉ copy** above a code block puts the code on the clipboard.
- Drop or paste (Ctrl+V) files and pictures. Pictures need a model with vision.
- The chat shows what the model thinks, what it uses and what it changes. Arrows fold the blocks.
- **edit** under your message, **answer again** under a reply. Earlier file changes stay.
- The **tok/s** button under a reply opens statistics: times, tokens, prompt, context, stop reason.
- While the model works you can read other chats; a banner takes you back.
- **Long thinking:** past the limit (6000 tokens per step by default) Grafit asks again without thinking.
- **Long chats:** the older part is replaced by a summary for the model (automatically or with **Summarize**). The screen and the disk keep everything. The **context** counter at the bottom right shows the use live.
- The pencil above the chat list (or a double click) renames, the magnifier searches the text. **Save chat** writes a `.md` file to Documents.

**Questions from the model.** When something is unclear, the model may ask a question with 2–4 answers to click. You can also type your own answer and press Enter. “Decide yourself” leaves the choice to the model.

**PDF.** Add datasheets and manuals in PDF like any other file (`@sheet.pdf` or **+**); the model reads their text page by page. Needs `poppler-utils`. Attach a scan without text as a screenshot.
- **⧉ copy the answer** copies the whole answer: the description of the work and, when a check led to fixes, their description too.

## File editor

**Files** in the sidebar: the project's files with a filter, and an editor in the same window. **Ctrl+S** saves, the previous version goes to `.grafit/backups/editor/`. Unsaved text is kept when you leave the page (the file gets a ● mark). If the file changed on disk meanwhile, you are asked before it is overwritten. You can edit files that are protected from the model.

**Fix this:** select a fragment, click, add in the chat what is wrong and press Enter. File names in the chat are clickable and open the editor (`Player.cs:12` goes straight to line 12).

## File changes and protection
- **Permissions: ask** – every change waits for your approval in the right panel.
- **Permissions: approve** – changes are saved at once, also after the internet was used. A web page may try to steer the model, so review the changes after web work.
- **Permissions: run automatically** – as above, and Blender scripts start without asking when `bwrap` works. Tests and builds too, but only with the **High** sandbox. It does not apply in a chat that holds text from the internet.
- **Sandbox: Low** – tests and builds run without isolation, after your consent. **High** – they run in `bwrap`: no network, home folder hidden, `.git`, `.grafit` and in Unity `Assets`, `ProjectSettings` and `Packages` read-only. A command that downloads packages or writes into those folders fails then.
- A Blender script writes only into a temporary folder and cannot see your home folder; the FBX and the preview are copied into the project. Without `bwrap`, or with only a Flatpak Blender, the script does not run at all. You agree to a prop once per chat: fixes run by themselves, and after 3 failed tries Grafit asks.
- **Undo:** a single change or the whole task in the Changes panel. **Settings → Restore points** brings files back to the state before a chosen request, also after a restart (last 30).

**The model can never change** (not even with your approval):
- the `.git`, `.grafit` and `.kod` folders,
- in Unity: scenes, prefabs, `.meta`, `.asset`, materials, animations, controllers and `ProjectSettings`.

Add your own blocks in `.grafit/rules.json` inside the project:

```json
{
  "protected": ["config/secret.json", "vendor/**"],
  "readonly": ["docs/**"],
  "ignore_dirs": ["dist", "build"]
}
```

A list in the file **replaces** the default one, so keep the earlier entries you need. The hard blocks above cannot be turned off.

**Project memory:** when the model finds out something lasting (a command, a rule, a pitfall), it may add it to `CLAUDE.md` under "Ustalenia". This always waits for your approval, also in auto mode. The task queue and the comparison refuse such entries.

## Project
- The model reads and changes files only in the chosen folder.
- `CLAUDE.md` (or `PROJECT.md`, `AGENTS.md`), `ROADMAP.md` and `GAME_DESIGN.md` are added to the model's instructions. `API_SUMMARY.md` updates itself.
- After a task that changed files the model takes one more step and updates `ROADMAP.md`, and `CLAUDE.md` only when the rules or structure of the project changed (unless it has done so already). With “Permissions: ask” this waits for your approval. `GAME_DESIGN.md` changes only when a game mechanic changes and always waits for your approval, in every mode. It is switched off together with the project notes in the project settings.
- **Faster prompt in a long chat** (Settings → Application, on by default): the server remembers what it has read only while the start of the conversation stays the same. So earlier thinking is kept and `ROADMAP.md` and `CLAUDE.md` are sent as they were when the chat began. After editing the rules by hand, start a new chat. When room runs out, old thinking is dropped first.
- Tasks from `ROADMAP.md` (the current section, headed “Teraz”) are shown above the chat box.
- **Tests and build:** set the commands in the project settings. After a change Grafit asks whether to run them; errors go back to the model (up to 3 tries). Tests run project code, so read the changes first.
- One request takes at most 25 tool steps.

## Kinds of work
**Work: Auto** reads the kind from your message. You can also pick it. What you forbid (“don't run Blender”) does not count, and a task about source files (e.g. `.cs`) stays in code mode.

- **Code** – ordinary work with files.
- **3D prop** – the model writes a Blender script (`Tools/Props/`). With your consent it produces an FBX and a preview; for Unity also a script that builds prefabs.
  - A finished prop has **↻ generate this prop again**: it runs the saved script again, without the model. After a successful run the old files of the prop are replaced (a copy of the FBX stays in `.grafit/backups`, Unity `.meta` files stay).
  - After the export Grafit looks for faces in the same plane (they would flicker in the game) and sends them back to the model.
  - An object with “Collider” in its name is in the FBX but not in the preview. The prefab script in `Assets/Editor` turns it into a Box Collider in Unity; if you have an older version of the script, Grafit asks to update it. Existing prefabs are not overwritten – delete the old one and build again.
- **UI** – an HTML mockup in `Tools/UI/` previewed in the chat (no JavaScript, no network).
- **PCB** – the model describes the circuit in `Tools/PCB/*.json`. Grafit checks footprints, pads and pin names against the KiCad libraries, then writes a netlist, a schematic (`.kicad_sch`), parts list, connection table and a routed `.kicad_pcb` to `pcb/`.

**Production files:** in the **Preview** view pick the board and press **Production files**. A `produkcja/` folder appears next to the board:
- `…-gerber.zip` – Gerbers and drills to send to the factory,
- `…-pozycje.csv` – part positions (assembly),
- `…-zakupy.csv` – the parts to order, with a spare count.

With KiCad 8+ Grafit runs DRC first and warns about errors. The shopping list has no shop order numbers: you pick the parts.

**ERC and DRC** (KiCad 8+) run by themselves after a board is made. Schematic errors (ERC) go back to the model, at most 3 times. Board errors (DRC) are shown in the chat: Grafit lays the tracks, so the model cannot fix them.

**Schematic:** small signal nets (up to 6 pins) are drawn as wires. Supplies, big nets and anything that cannot be drawn cleanly are joined by labels with the net names. Once you save it in KiCad, Grafit no longer overwrites it.

**Ready-made blocks**, which the model adds instead of designing them again:

| Block | What it is | Ports |
|---|---|---|
| `usb_c` | USB-C socket (USB 2.0) with CC resistors | VBUS, GND, DP, DM |
| `usb_uart` | CH340C USB to serial at 3.3 V | 3V3, GND, DP, DM, TXD, RXD, DTR, RTS |
| `auto_reset` | automatic reset into the bootloader (ESP) | DTR, RTS, EN, IO0 |
| `ldo_3v3` | 3.3 V supply (AMS1117-3.3) | VIN, 3V3, GND |
| `led` | LED with its resistor | IN, GND |
| `button_reset` | button with pull-up and capacitor | SIG, 3V3, GND |

**Important for PCB:** this part is unfinished and may contain errors. the check catches only clear mistakes (a net `IO5` on pin `IO16`, swapped D+ and D−, a backwards LED). It does not say the circuit works. Before ordering, compare the schematic with the datasheets and run DRC. With 230 V you route the tracks yourself.

**Check in KiCad** runs ERC and DRC (KiCad 8+) when the project has KiCad files, the generated ones included.

**Better tracks (Freerouting):** get `freerouting.jar` from github.com/freerouting/freerouting, install Java and pick the file in **Settings → Tools**. Grafit then routes the board again with it and keeps the result only when everything is connected. Tried with 1.9.0 and 2.0.1 and KiCad 7. Version 1.9 shows its window for a moment.

## Preview
**Preview** in the left bar is a large view inside the same window: boards, schematics, 3D models and pictures of the project.

- **Boards and pictures:** wheel zooms, drag moves, double click shows everything.
- **3D models** (OBJ, STL): drag rotates, right button moves, wheel zooms. **Wireframe** shows triangles. A simple view without textures or scene lights.
- **FBX:** new props get a rotatable mesh at once. For older ones press **Prepare 3D model** (needs Blender).
- **Board in 3D** (with a board selected): laminate, copper, holes and the parts as blocks. Heights are approximate.
- At the bottom you can type what to fix; **To chat** puts it with the file name into the message box.

## Task queue
**Task queue** in the left bar: add tasks and press **Run the queue**. The model does them one by one, each in its own chat, in the project that was open when you added it.

- File changes are applied without asking. Undo them in **Settings → Restore points**.
- Protected files stay blocked. The internet is off. Every other question is answered "no".
- The project's tests and Blender run only if you tick the box, because they run code the model wrote.
- The computer does not go to sleep meanwhile. The model can be put to sleep at the end. A task gets at most 30 minutes.
- At the end there is a report. "Done" means the model finished, not that the result is good.

**At a chosen hour:** set the time and press **Run at this time**. Grafit has to stay open and the computer on (Grafit keeps it from sleeping). The selected model loads by itself.

## Comparing models
**+ → Compare two models…**: pick two models and describe a task. Each model works, one after the other, on its own copy of the project, so your files do not change. The chat then shows time, tokens, tok/s, changed files, the answers and the copy folders. You judge the quality.

The copy leaves out `.git`, `Library`, `build`, `node_modules` and the like; the limit is 500 MB. The last 5 comparisons are kept. The internet and running code are off.

## Automatic tests
**Settings → Tests → Test automatically**, then **All**, **Without the model** or **PCB only**. Internet tests are switched on separately. With a model it may take several hours.

Nearly the whole list in `docs/testy.md` runs by itself. Left for you: dictation, tray and notifications, network model, task queue. Tests that miss a program (Blender, ComfyUI, KiCad) are skipped with the reason.

They work in a separate folder, `~/Grafit-test-auto`, made anew each time. Changes are applied automatically and some tests run code the model wrote. The stop button ends everything.

Files made by the automatic tests with a model stay in `Grafit-test-auto-wyniki` in your home folder: see them in **Preview → Test results**; the zip next to them can be sent to someone. The next run removes these files and the previous run's chats, so send or copy the zip before it.

## Images
- **Create:** describe the picture in English and click **Generate**. The language model is put to sleep meanwhile.
- **Models:** a separate hub for image models. **Use** selects one and sets size, steps and CFG.

ComfyUI is required (`~/ComfyUI` by default, change in **Settings → Tools**).

## Git, Terminal, Unity
**Git:** select files and click **Save changes** (commit). **Push** and **Pull** appear when the project has a remote. Branches can be created, merged and deleted. **Review by the model** before a commit: the model reads the checked changes in a new chat and points out mistakes, changing nothing. **Discard file changes** keeps a copy in `.grafit/backups/git`. Nothing happens without your click.

**Terminal:** your commands in the project folder. The model has no access to it. **Give the output to the model** puts it in the chat box. Programs that ask questions (such as `sudo`) do not work there.

**Unity after script changes:**

- **Editor open:** Grafit can add (with your consent, once) the script `Assets/Editor/GrafitRefresh.cs`, which makes Unity compile without switching windows. After adding it, switch to Unity that one time. Without the script, switch to Unity yourself.
- **Editor closed:** Grafit asks whether to compile the project in the background. Unity runs the project's editor scripts while doing it, hence the question. It does not work with the “High” sandbox. Your own test or build command comes first.

Grafit reads compile errors from the newer log: `Logs/Editor.log` in the project or `~/.config/unity3d/Editor.log`, and asks whether to send them to the model. **Game errors** shows compile errors, and when there are none, Play mode errors.

## Plugins, internet, network model
**Plugins:** Claude Code format (commands, skills, agents, MCP servers, hooks). MCP servers and hooks run only after you switch them on in the plugin's page. They are other people's code. Local programs run sandboxed: the home folder is hidden, the project is read-only, hooks have no internet. `.claude/commands` and `.claude/skills` from the project and your home folder are read too.

**Internet** (off by default, **Settings → Internet**): ask for every query, or a list of allowed domains. DuckDuckGo by default, or your own SearXNG. Local addresses are blocked. When the search engine refuses, Grafit pauses for 10 minutes.

**Network model** (optional): an OpenAI-compatible API. Chat text and file fragments then leave your computer.

## GPU memory, hibernation, diagnostics
- **Monitor:** GPU, VRAM, RAM and CPU graphs.
- **Hibernation:** the model frees memory and saves its cache to disk. It can do so by itself when a watched program starts (a game, Unity).
- **Settings → Diagnostics:** programs on the card, profile benchmark (tok/s) and statistics.
- **Settings → Logs:** `llama-server` messages.

## Settings
| Page | Contents |
|---|---|
| General | `llama-server`, notifications, tray, commit descriptions |
| Context | summarizing long chats |
| Appearance | theme, colours, font, language, how steps and thinking are shown |
| Tools | paths to Blender and ComfyUI |
| Internet, Network model | network access |
| Updates, What's new | new versions and the change list |
| Dictation | what is missing, speech model download |
| Restore points, Backup | undo and copies |
| Diagnostics, Logs, Tests | checking the app |

**Updates** install only when you click. With an RPM install Grafit downloads the package and shows the command.

**Dictation:** `sudo dnf install python3-pywhispercpp pipewire-utils`, then **Settings → Dictation → download the speech model** (about 500 MB). Recordings stay on your computer and are deleted after transcription.

**Holiday decorations** in "Automatic" mode appear by themselves on holidays of the Polish calendar, from New Year, Easter and Mother's Day to Halloween, All Saints and Christmas (1 December – 5 January). They are drawn behind the text; the **Amount of particles** slider sets how many there are (5–300%, 25% at first), and **Animation smoothness** is 30 or 60 frames a second (30 at first; 60 takes about twice as much processor). **Rest while the model works** (off at first) stops them during an answer. **Settings → Appearance** offers Automatic or Off; a quick switch is in **+ → Theme**. They stop when the window is minimized or you work in another program, and clicks go through them.

## Shortcuts, data, backup
| Keys | Action |
|---|---|
| Ctrl+Enter | send |
| Ctrl+N | new chat |
| Ctrl+U | file from the computer |
| Ctrl+F | search chats |
| Ctrl+. | stop |
| Ctrl+R | answer again |
| Ctrl+Shift+A / Ctrl+Shift+R | approve / reject a change |
| F1 | manual |

| Data | Where |
|---|---|
| settings and profiles | `~/.config/grafit` |
| chats, speech model | `~/.local/share/grafit` |
| backups | `Documents/Grafit/Kopie` |
| file copies, restore points, rules | `.grafit/` in the project |

A **backup** holds settings, profiles and chats, without tokens or keys.

## When something does not work
- **The model does not load:** look at the **Logs**. Usually memory is short: lower the context.
- **The answer takes long to start:** the status line shows how much of the prompt has been read. Long chats take longer.
- **The model uses tools badly:** try **Plan** mode or a larger model.
- **Pictures do not work in chat:** the model must show that it sees images.
- **Dictation:** the Dictation page says what is missing.
- **Reporting a bug:** **Settings → Tests** has a test list and saves a report (the written test plan, `testy.md`, is in Polish).
