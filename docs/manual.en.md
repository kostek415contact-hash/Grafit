# Grafit – manual

**F1** opens a short manual inside the app. [Wersja polska](instrukcja.md)
The language is chosen in **Settings → Appearance** and applies after a restart.

## Requirements
- Fedora, Python 3.10+, `python3-pyqt6`.
- `llama-server` (llama.cpp) and a GGUF model. Grafit looks for both.
- Optional: `git`, `bubblewrap` (sandbox), `libsecret` (tokens), KiCad 8+ (ERC/DRC), ComfyUI (images),
  Blender (props), `python3-pywhispercpp` and `pipewire-utils` (dictation).

## First steps
1. Click **Choose model** by the chat box. The model loads by itself.
2. Choose a project. The model sees only that folder.
3. Say what to do. Ctrl+Enter sends.

Models are downloaded in the **Model hub**. The gear next to a model opens its settings and profiles.

## Chat
- **@** adds a project file, **/** lists plugin commands. Drop or paste files and pictures; pictures show as thumbnails
  above the text and need a model with vision (an mmproj file).
- **edit** under your message, **answer again** under a reply. Earlier file changes stay.

## File changes
- Each change waits for your approval unless you switch that off for the session.
- **Plan**: the model only reads and writes a plan; it starts work after you confirm.
- **Settings → Restore points**: the files as they were before each request. Kept in `.grafit/restore` (last 30).
- The model can never change Unity scenes, prefabs, `.meta`, `.asset`, `ProjectSettings`, `.git`
  or files protected by the project rules.

## Unity, Git, Terminal
- Compile errors are read from `Editor.log` after a script change; **Game errors** sends Play mode errors.
- The Git page stages, commits, merges, pulls and pushes, only when you click.
- The Terminal page is yours; the model has no access to it. Programs that ask questions do not work there.

## Dictation
`sudo dnf install python3-pywhispercpp pipewire-utils`, then **Settings → Dictation** and download the speech model.
Recordings stay on your computer and are deleted after transcription.

## Shortcuts
Ctrl+Enter send · Ctrl+N new chat · Ctrl+F search chats · Ctrl+. stop · Ctrl+R answer again ·
Ctrl+Shift+A approve · Ctrl+Shift+R reject · F1 manual

## Data
Settings `~/.config/grafit`, chats `~/.local/share/grafit`, project copies `.grafit/` inside the project.

## PCB
In **PCB** mode describe the circuit. Grafit writes a netlist, a parts list and a draft board
(`pcb/name/name.kicad_pcb`) with placed parts and routed tracks. Check the placement and run DRC.
With 230 V nets only the parts are placed.

## Images
**Create**: describe the picture in English and click **Generate**. **Models**: the image model centre (Hugging Face);
these are not the chat models. **Use** selects a model and sets a fitting size, steps and CFG.

## Deleting models
**On this computer** → the bin icon on a model → **Delete**. The file is removed from disk for good.

## Downloads
The **Downloads** page shows what is being fetched, the queue and the history. **Resume** finishes an interrupted one.

## Kind of work
**Auto** reads code, 3D prop, UI or PCB from your message and shows it on the button. You can also pick it yourself.
