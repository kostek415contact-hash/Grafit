"""Profiles as files and the copy link of code blocks."""
import json

from grafit.core import profile_files
from grafit.core.config import DEFAULT_PROFILE
from grafit.ui import textfmt


def test_export_and_read_back(tmp_path, monkeypatch):
    monkeypatch.setattr(profile_files, "folder", lambda: tmp_path)
    profile = dict(DEFAULT_PROFILE, name="Długi / kontekst", ctx=65536, extra_args="--api-key x", host="0.0.0.0")
    path = profile_files.export(profile, "model")
    assert path.parent == tmp_path and profile_files.files() == [path]
    name, settings = profile_files.read(path)
    assert name == "Długi / kontekst" and settings["ctx"] == 65536
    assert not set(settings) & set(profile_files.LOCAL)


def test_a_foreign_file_cannot_set_local_things(tmp_path):
    path = tmp_path / "x.json"
    path.write_text(json.dumps({"grafit_profile": 1, "settings": {
        "extra_args": "--host 0.0.0.0", "lora": "/etc/passwd", "ctx": "dużo", "jinja": 1, "top_k": 20}}))
    assert profile_files.read(path) == ("x", {"top_k": 20})
    path.write_text("[]")
    try:
        profile_files.read(path)
    except ValueError:
        return
    raise AssertionError("not a profile")


def test_only_finished_code_blocks_get_a_copy_link():
    out = textfmt.md_to_html("a\n```py\nx = 1\n```\nb")
    key = out.split('href="copy:')[1].split('"')[0]
    assert textfmt.SNIPPETS[key] == "x = 1"
    assert "copy:" not in textfmt.md_to_html("```py\nx = ")
