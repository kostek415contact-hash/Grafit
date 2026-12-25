# Grafit

[Polski](README.md)

A light, native (PyQt6) app for working on code with a local AI model. It starts and stops `llama-server` from llama.cpp itself.
It works with any project and has extra protection for Unity.

## Documentation
- [Manual](docs/manual.en.md) · [instrukcja po polsku](docs/instrukcja.md)
- [Code layout](docs/architecture.en.md) · [po polsku](docs/architektura.md)
- [Change list](CHANGELOG.en.md) · [po polsku](CHANGELOG.md)
- [Test plan](docs/testy.md) (Polish)

## Install

From the RPM (built by GitHub Actions, see Releases):

```
sudo dnf install ./grafit-<version>-1.noarch.rpm
```

From source (Fedora, no root):

```
sudo dnf install python3-pyqt6
sh install.sh
```

## What it does
- Model hub with Hugging Face search, per-model settings and profiles, VRAM budget, hibernation.
- Chat with the model's thinking, tool use and changes visible; statistics for every answer.
- File tools limited to the project folder; every change can be reviewed and undone; restore points.
- Unity scenes, prefabs, `.meta`, `.asset` and `ProjectSettings` can never be changed by the model.
- Git page, terminal, dictation, pictures through ComfyUI.
- Modes for 3D props (Blender), UI mockups and PCB (KiCad).
- Claude Code style plugins, optional internet access and network model.
- Interface in Polish or English.

## Tests

```
pip install pytest
python3 -m pytest
```
