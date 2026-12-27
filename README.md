<div align="center">

<img src="packaging/grafit.svg" width="96" alt="">

# Grafit

**Coding with a local AI model, in one calm window.**

Native Linux app (PyQt6) that starts and stops `llama-server` from [llama.cpp](https://github.com/ggml-org/llama.cpp) for you,
made for modest VRAM and RAM.

**English** · [Polski](README.pl.md)

![Release](https://img.shields.io/github/v/release/kostek415contact-hash/Grafit)
![Platform](https://img.shields.io/badge/platform-Fedora%20Linux-294172)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-GPL--3.0--or--later-green)

<img src="docs/img/chat.png" alt="Grafit: a chat in which the model reads a file, edits it and explains the change" width="900">

<sub>The answer in the picture comes from a scripted test server, not from a real model.</sub>

</div>

## Why Grafit

- **Everything stays on your computer.** The model runs locally. Internet access is off by default.
- **You see what happens.** Thinking, every tool call, every changed line and the speed of each answer are in the chat.
- **The model stays in your project.** File tools cannot leave the folder you opened.
- **One window.** Settings, downloads, Git and the rest are pages of the app, not pop-up dialogs.

## Features

| | |
|---|---|
| **Models** | Hugging Face search and downloads, per-model settings and named profiles (export and import), VRAM/RAM budget, memory estimate, hibernation |
| **Chat** | Streaming with no time limit, plan mode, continue, edit and re-ask, context summary, copy button on code blocks, dictation, questions from the model with answers to click, PDF datasheets |
| **Project** | Read, search and edit tools; review and undo every change; restore points; tests and builds after your consent; a built-in file editor with **Fix this**, clickable file names |
| **Safety** | Unity scenes, prefabs, `.meta`, `.asset` and `ProjectSettings` are never writable by the model |
| **Docs of your project** | `CLAUDE.md`, `ROADMAP.md`, `GAME_DESIGN.md` go into the prompt; `API_SUMMARY.md` updates itself |
| **PCB** *(unfinished, may contain errors)* | KiCad netlist, **schematic**, BOM and a draft routed board; ready-made blocks (USB-C, USB to serial, auto reset, 3.3 V supply, LED, button) |
| **Preview** | boards, schematics, pictures and rotatable 3D models in the same window; Gerbers and a parts order list |
| **Unattended** | a task queue the model works through while you are away; automatic self-tests |
| **3D, UI, pictures** | Blender props exported to FBX, HTML mockups with preview, pictures through ComfyUI |
| **Extensions** | Claude Code style plugins, MCP servers and hooks, sandboxed with `bwrap` |
| **Tools** | Git page, terminal, GPU/RAM monitor, diagnostics, backup, updates, one window only, holiday decorations behind the content |

## Install

**From the RPM** (recommended). Download the latest package from
[Releases](https://github.com/kostek415contact-hash/Grafit/releases), then:

```sh
sudo dnf install ./grafit-*.noarch.rpm
```

**From source**, without root:

```sh
sudo dnf install python3-pyqt6
git clone https://github.com/kostek415contact-hash/Grafit.git
sh Grafit/install.sh
```

You also need `llama-server` from llama.cpp (Grafit looks for it on its own) and a GGUF model
(download one in the *Model hub*).

Optional:

| Package | Gives you |
|---|---|
| `bubblewrap` | sandbox for plugins, previews and Blender |
| `git` | the Git page |
| `python3-pyqt6-webengine` | UI mockup previews |
| `kicad` (8 or newer for ERC/DRC) | PCB mode: symbols, footprints, board draft, checks |
| `blender` | 3D prop mode |

## Quick start

1. Open a project folder (**Projects → +**).
2. Pick a model under the message field. Loading starts at once.
3. Ask. Review the proposed changes in the right panel, or set **Permissions: approve**.

## Documentation

| | English | Polski |
|---|---|---|
| Manual | [manual](docs/manual.en.md) | [instrukcja](docs/instrukcja.md) |
| Code layout | [architecture](docs/architecture.en.md) | [architektura](docs/architektura.md) |
| Changes | [changelog](CHANGELOG.en.md) | [lista zmian](CHANGELOG.md) |
| Manual test plan | — | [testy](docs/testy.md) |

## Good to know

- **PCB is unfinished and may contain errors.** Its output is a draft. Checks catch many wiring mistakes, not all of them. Verify every pin against the datasheet and run ERC and DRC before ordering. Nothing here checks electrical safety.
- **Tests run your code**, including code the model changed. Read the diffs first.
- **Small models make mistakes.** Restore points and *Undo the whole task* are there for that.

## Development

```sh
pip install pytest
python3 -m pytest
```

The code is layered (`core → llm/workspace/chat → modes → extensions → agent → system → ui`), and a test
keeps it that way. See the [code layout](docs/architecture.en.md). Every push to `main` runs the tests and builds
the RPM; a new version number publishes a release.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).
