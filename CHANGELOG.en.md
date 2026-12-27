# Grafit changes

## 1.0.21

- **The context counter** changes live (while the prompt is read and the answer written), not only after the answer

## 1.0.20

- **Summarising a long chat is much faster:** the request goes at the end of the chat the model already holds in memory, instead of a new long text to read from the start

## 1.0.19

- **Automatic work kind:** what a request forbids (“don't run Blender”, “without generating FBX”) no longer picks the kind, and a task about source files (e.g. `.cs`) stays in code mode

## 1.0.18

- **Chat:** after a check (tests, build, Unity) the description of the work is no longer folded, and “copy the answer” copies it together with the description of the fixes

## 1.0.17

- The manual now covers the changes of 1.0.13–1.0.16 (props, colliders, Unity compiling)

## 1.0.16

- **Unity after script changes:** with the editor closed Grafit can compile the project in the background (with your consent) and hand the errors to the model; with it open, a small script in `Assets/Editor` (added with your consent) makes it compile without switching windows

## 1.0.15

- **Unity:** Grafit also reads `Logs/Editor.log` in the project folder (it takes the newer log) – before, it said there were no errors while the project did not compile
- **“Game errors”** now shows compile errors too

## 1.0.14

- **Props:** a finished prop has “↻ generate this prop again” – it runs the script again without asking the model (before, Blender ran only when the script changed); after a successful run the old files of the prop are removed (a copy of the FBX stays in `.grafit/backups`)
- **Colliders:** an object with “Collider” in its name becomes a real collider in Unity (the script in `Assets/Editor` – Grafit asks before updating it) and no longer hides the preview

## 1.0.13

- **3D preview:** parts lying on a surface no longer look like a pattern of triangles
- **Props:** after the export Grafit looks for faces in the same plane (they would flicker in Unity) and sends them back to the model

## 1.0.12

- “Work: auto” no longer picks PCB for a 3D model only because the description mentions a plate (“płytka”)

## 1.0.11

- **Faster prompt in a long chat:** a new message should no longer make the model read the last task again. Earlier thinking is kept, and the project notes (ROADMAP.md, CLAUDE.md) are taken from the start of the chat. Switch in Settings → Application

## 1.0.10

- **Props:** one consent per prop (fixes run by themselves; after 3 failed tries you are asked)
- A Blender script does not run without the sandbox: it needs `bwrap` and a Blender other than Flatpak

## 1.0.9

- **Permissions:** a new card replaces “Changes: ask / auto”: ask, approve for me, run automatically, plus a Low / High sandbox for tests and builds
- **Security fix:** a Blender script could change files (such as a `.prefab`) in the prop folder and read your files. Now it writes only into a temporary folder and your home folder is hidden from it

## 1.0.8

- After ROADMAP.md and CLAUDE.md are updated, the description of the task no longer folds away: it stays last and "copy answer" copies it. The notes step is folded above it.

## 1.0.7
- **GAME_DESIGN.md** is updated when a task changes a game mechanic, and always waits for your approval, also with “Changes: auto”

## 1.0.6
- **Reading the same thing over and over:** in a long conversation the model lost what it had just read and read it again (a bug since 1.0.4). Fresh results now stay, and repeated reading is stopped
- **ROADMAP.md and CLAUDE.md** are updated after a task that changed files (CLAUDE.md only when the rules or structure of the project changed); with “Changes: ask” they still wait for approval
- **Grafit's backups no longer get into `API_SUMMARY.md`, search and the file list** (in projects with rules saved by an older version they filled up the context)

## 1.0.5
- **Settings stay after an update or a restart:** amount and smoothness of the animations, their pause, the download history and “Changes: auto”

## 1.0.4
- **Long tasks:** the model reads the whole conversation again far less often once the context is full (long “Processing prompt”); older tool results are removed in bigger batches

## 1.0.3
- **The message box** has the right height with other fonts too (it was a line short, which failed the build on GitHub)

## 1.0.2
- **A chat opens at its end.** After a start the view sometimes stayed at the top

## 1.0.1
- **The message box** grows with the text (up to about 40% of the window height), so a long request is visible as a whole

## 1.0.0
The first full release of Grafit.

- **Coding with a local model:** chat, file tools, approving changes, restore points, tests after a change
- **Models:** downloads, settings and profiles for each model, hibernation, monitor
- **3D props, UI, images**, plugins, internet with your consent, automatic tests of the app
- **PCB is unfinished: there may be errors** in the connections, placement and tracks. Check the board in KiCad before ordering

## 0.32.10
- **Settings:** "Thinking limit" is next to the context in the model settings (per profile)
- **Notification:** "The answer is ready" comes only after the board, the checks and their fixes are done too
- **PCB:** a part listed again beside a ready-made block, or a part with no connection at all, is an error the model has to fix

## 0.32.9
- **Chat:** a long answer is redrawn less often so the window does not stall. The list of changes no longer folds during the work, and the text to copy does not fill the memory


## 0.32.8
- **Chat:** a button that copies the answer, and copying of reports. When work ends without a word (e.g. the step limit) the model is asked once for a summary. A long list of changes is folded
- **PCB:** ERC errors inside ready-made blocks are not sent back to the model. Symbol pins the footprint does not have are marked unused

## 0.32.7
- **Chat:** a failed check and the fix stay inside one answer, with one list of changes and one tok/s counter at the end. The description from before the check folds behind an arrow

## 0.32.6
- **PCB:** for a footprint that does not exist the model is given similar KiCad names; for a shorted two-pin part it is told which net to take it out of
- **Tests and task queue:** a stop by the loop protection is a failed item with the reason, not "stopped by you", and the next items still run

## 0.32.5
- Fixed: after a failed check (a board, say) the model goes on with the same task. It is reminded what you asked for, and the chat does not start a new answer

## 0.32.4
- Fixed: **Preview → Test results** did nothing when clicked, and so did **Mesh** in the 3D view
- Fixed: the built-in USB-C block gave an error with newer KiCad libraries
- **PCB:** a swapped SRD relay coil and contact is now an error; the model is told the pinout
- **Images:** with no model chosen, a .safetensors file is taken first
- **3D prop and PCB:** clearer hints for the model (cube sizes, screw terminals)

## 0.32.3
- Fixed: a new run of the automatic tests starts clean. Chats and kept files of the previous one are removed

## 0.32.2
- **Test results:** each test's files are kept (the next test used to erase them). See **Preview → Test results**; a zip to send is made next to them
- Fixed: asking for furniture or an object (a small table, a shelf, a stool) switches to 3D prop mode
- **PCB:** pin headers described in words are found in the KiCad library
- **Automatic tests:** the report says why no board was made
- **Images:** a ComfyUI error shows the cause and the model's name

## 0.32.1
- Fixed: animations froze while the model was working. **Rest while the model works** is now off by default
- The switch is also in **+ → Theme**, and the bottom line names it during the first three answers

## 0.32.0
- **Less processor use:** decorations rest while the model works (can be switched off), and snow and fireworks are drawn more cheaply
- **Animation smoothness:** pick 30 or 60 frames a second in Settings (appearance), 30 by default. 60 is smoother, but the decorations take about twice as much processor

## 0.31.0
- **Smoother animations:** 30 frames a second instead of 15, the sleigh and flakes no longer jump
- **Amount of particles**: the slider goes up to 300%. What 0.29.0 had at 300% is now at 80%, so the far end has far more

## 0.30.0
- Fixed: right after the computer started, the text of chat messages could be empty
- **Amount of particles** has a new scale: 5–100%. The former 300% is now 80%, and 100% gives even more; 25% at first (as much as before)

## 0.29.0
- **Amount of particles** in Settings → Appearance: 25% to 300%
- Editor: a draft is kept when the file was deleted or changed; saving over a changed file asks first
- Fixed: switches clipped after a change of letter size, `**` stars on the “What's new” page, editor messages not translated
- File names in the text of an answer look like links
- Test plan: new points T61–T68; new screenshot and description in the README

## 0.28.0
- Holiday decorations run **behind** the text; much less snow (fixed a bug that left old flakes on screen)
- The setting has only **Automatic** and **Off**
- Select a fragment in the editor and click **Fix this**
- A **file name in the chat** opens it in the editor, at the line if given
- More holidays, among them Backup, Book, Bee, Dog and SysAdmin days and the Warsaw Uprising anniversary

## 0.27.0
- The model can **ask a question** with answers to click
- **PDF** files (datasheets) in the chat and in file reading
- **File editor** inside the window (**Files** in the sidebar), with a copy before saving
- Shorter sidebar: less used places under **More**
- Only **one window** of the program can be open
- New holidays, among them Electrician's Day, St Barbara's Day, Cat Day and Grandparents' Days

## 0.26.0
- **Every holiday:** 24 occasions of the year have their own animation and greeting (Easter with a bunny, New Year fireworks, Halloween with a ghost, grave candles on 1 November and more). Movable feasts are computed
- **Settings → Appearance → Holiday decorations** can preview any holiday at once

## 0.25.0
- **Christmas:** falling snow, lights and a sleigh flying by. On by itself in December; switch off with **+ → Theme → Snow and lights** or in Settings → Appearance

## 0.24.0
- PCB: tracks can be laid by **Freerouting** (Settings → Tools); **Board in 3D** in the Preview view
- PCB: the schematic has drawn wires, with labels where that reads better
- Files for a **COPR** repository (`.copr/Makefile`), to update with `dnf`
- **+** menu: **Screenshot** and **Compare two models**
- The **task queue** can start at a chosen hour
- The model may add a finding to `CLAUDE.md`, always with your approval
- Git page: **Review by the model** before a commit

## 0.23.1
- New menu under **+**: a file from the computer (Ctrl+U), a project file, made files, theme, plugins and internet
- Choosing files from the computer is a page inside the window, no system dialog

## 0.23.0
- New **Preview** view inside the window: boards, schematics, 3D models and pictures
- Own rotatable 3D model view (OBJ, STL; FBX through Blender)
- PCB: **Production files** – Gerbers in a zip, part positions and a shopping list
- **Task queue**: the model works on tasks while you are away and leaves a report
- Automatic tests cover nearly the whole list (by hand: dictation, tray, network model, queue)

## 0.22.0
- Automatic tests with the real model: **Settings → Tests → Test automatically** (six tasks, checked results, a report)
- PCB: preview of board and schematic on the **Previews** tab, with zoom and drag
- PCB: ERC and DRC run by themselves after a board is made (KiCad 8+); schematic errors go back to the model
- Fully modular: the window is separate parts with their own state, large files split (none over 400 lines), tests keep it so
- Added the `LICENSE` file (GPL-3.0)

## 0.21.0
- “Copy” button on code blocks in the chat
- Export and import of model profiles (the ⋯ button next to the profile)
- PCB: a KiCad schematic (`.kicad_sch`) is written
- PCB: ready-made blocks (USB-C, USB to serial, auto reset, 3.3 V supply, LED, button)
- The code is rebuilt into layered packages; the agent loop works without the window (see `docs/architecture.en.md`)
- Fixed: when the tool loop was stopped with several calls waiting, the chat could stay busy
- New README, English first (`README.pl.md` in Polish)

## 0.20.1
- Full documentation in Polish and English: manual, code layout and README
- The other large files are split too (models, plugins, settings)
- Fixed outdated texts in the internet settings and in the help (Git)

## 0.20.0
- Smoother chat: while the model answers only the last part is redrawn, not the whole conversation
- The chat list no longer reads every saved conversation on each refresh
- The main window's code is split into files by subject (`grafit/window/`, described in `docs/architektura.md`); behaviour is unchanged

## 0.19.14
- PCB: the design is compared with the pin names in the KiCad libraries and clear mistakes are refused: wrong pin number, NC pin, swapped D+/D-, ground on the wrong pin, backwards LED, a part wired at one end only
- PCB: fixed unrouted ground at connectors that draw two pads on the same spot (e.g. USB-C)

## 0.19.13
- “Automatic” approves file changes also after the internet was used; the internet is still asked about
- The model reads the pins of any part from the KiCad libraries on this computer (instead of remembering or searching); power pins and package are checked the same way
- Removed the pins of particular parts that had been written into the instructions
- Thinking limit: when exceeded, the model is asked again without thinking (Settings → Appearance → Chat)
- Prompt reading progress in percent; under each answer a tok/s button that opens a card with the full statistics over the chat
- The chat scrollbar can be dragged while an answer is being written
- PCB: when one pin cannot be reached, the rest of the net still gets tracks

## 0.19.12
- PCB: screw terminals on the top and bottom edge of the board, relays right behind them
- PCB: wider supply tracks (up to 1 mm) and tracks to screw terminals (up to 2 mm), where there is room
- PCB: the model is given the CH340C, ESP32-WROOM-32, USB-C pins and the auto reset circuit
- When the search engine refuses (too many requests), Grafit stops asking it for 10 minutes and tells the model

## 0.19.11
- New bar under the chat box: switches that are on are filled and ticked, the choices read “Changes: …” and “Work: …”
- The model picker moved under the chat box, on the right
- You can read other chats and open a new one while the model works; a banner leads back
- When “Automatic” is held back because of text from the internet, it shows, and you can allow it for that chat
- The chat no longer jumps: the live thinking box has a fixed height and the step list stays open while working
- PCB: the model is given the SANYOU SRD relay pins

## 0.19.10
- A looping model (the same text again and again) is stopped and asked once more with a repetition penalty
- PCB: the model is given the ATmega328P and ISP header pins so it does not go round in circles over them
- A clearer bar under the chat box: groups, highlighted options that are on, “Stop” where “Send” was

## 0.19.9
- Settings open on top of the current page, with the background visible; closing returns you there
- “Auto” mode: Grafit recognises code, 3D prop, UI or PCB (manual choice stays)
- Three harder PCB tests (T54–T56); tracks keep further from holes

## 0.19.8
- New “Downloads” page: progress, speed and time left, a queue, history and resume
- A card in the bottom right corner announces a new version, also while Grafit is already running
- The “More” menu is gone: those pages are in Settings
- PCB: well-known chips (e.g. NE555, CD4017) are checked; a wrong package or missing power goes back to the model as an error

## 0.19.7
- Delete models from disk: a bin button in “On this computer” (chat and image models)
- PCB: much better routing (many times faster, moves earlier tracks when something does not fit)
- PCB: keeps out of antenna areas (e.g. ESP32) and handles fine-pitch chips (0.5 mm pins)

## 0.19.6
- Images → Models: an image model centre like the chat one (“Discover” and “On this computer”, search, description, download)
- Picking a model sets a fitting size, steps and CFG
- A warning when the picture description is in Polish (the models understand English)

## 0.19.5
- PCB: Grafit places the parts and routes tracks on two layers (a draft .kicad_pcb); with 230 V nets it only places
- Vision: for a model you already have, the model centre offers “Download vision”
- Images: download an image model (SD 1.5, SDXL) on the page itself; the list shows what is on disk
- Git: a simpler page with an explanation; branches and hooks are under “Branches and options”
- Testing: an old complaint disappears when you mark “Works” in a newer version

## 0.19.4
- The chat stays at the end of the answer, long code included; scrolling up holds the view
- The @ list shows every file (scrollable) and also opens right after “?” or “.”
- Pictures: thumbnails above the text, click to preview, “✕” removes; “Sees images” / “No vision” next to the project
- Git: merge and delete branches, spaces in a name become “-”, an empty commit description is filled in
- “Summarize” is always visible (greyed out while there is nothing to summarize)
- The Images page explains that ComfyUI has its own model; PCB shows where to import the netlist in KiCad

## 0.19.3
- Dictation works with the python3-pywhispercpp package (Fedora's whisper-cpp has no program)

## 0.19.2
- Dictation: download progress bar, Stop, no more double downloads

## 0.19.1
- More → Testing: a test list with ready prompts and a separate test project
- "Check everything": what is missing and how to install it
- "Save error report": one file without passwords or chats
- An unexpected error no longer closes the app, it is written to a log
- The list of changes is also in English

## 0.19.0
- "New version" and "What's new" card with the list of changes
- Plan mode: the model writes a plan first and you approve it
- File restore points that survive a restart
- Code index: the model finds the right place in the project faster
- Terminal inside the window
- Voice dictation with local whisper.cpp
- Interface in Polish or English
- Documentation in the docs folder

## 0.18.0
- Edit a message and "answer again"
- Own chat names, keyboard shortcuts, code colouring
- Git: pull and branches
- Errors from Unity Play mode
- Manual inside the app and backup

## 0.17.0
- Git in the app
- Unity compile errors go back to the model
- Drag and paste files, search and save chats
- Tokens in the system wallet, MCP tool selection, plugin agents

## 0.16.0
- MCP servers and hooks from plugins
- Schematic and board checks in KiCad
- New Images screen with a gallery
