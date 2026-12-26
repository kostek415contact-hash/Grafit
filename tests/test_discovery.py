import os, stat
from grafit.llm import discovery
from grafit.core.config import DEFAULT_PROFILE
from grafit.llm.server import build_args

MB = 1024 * 1024


def make(path, size_mb):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.truncate(size_mb * MB)
    return path


def test_find_models_split_mmproj_draft_and_vocab(tmp_path):
    snap = tmp_path / "hub/models--unsloth--Qwen4-A3B-GGUF/snapshots/abc"
    make(snap / "UD-IQ4_XS/Qwen4-A3B-UD-IQ4_XS-00001-of-00002.gguf", 60)
    make(snap / "UD-IQ4_XS/Qwen4-A3B-UD-IQ4_XS-00002-of-00002.gguf", 40)
    make(snap / "mmproj-F16.gguf", 70)
    make(snap / "MTP/dflash-Qwen4-A3B-Q8_0.gguf", 55)
    make(tmp_path / "hub/other/ggml-vocab-llama.gguf", 80)
    make(tmp_path / "hub/other/tiny.gguf", 1)
    make(tmp_path / "single/model-Q4.gguf", 90)
    ms = discovery.find_models([tmp_path / "hub", tmp_path / "single"])
    by = {m["name"]: m for m in ms}
    assert set(by) == {"Qwen4-A3B-UD-IQ4_XS", "mmproj-F16", "dflash-Qwen4-A3B-Q8_0", "model-Q4"}
    q = by["Qwen4-A3B-UD-IQ4_XS"]
    assert q["kind"] == "model" and q["parts"] == 2 and q["size"] == 100 * MB
    assert q["path"].endswith("00001-of-00002.gguf") and q["repo"] == "unsloth/Qwen4-A3B-GGUF"
    assert by["mmproj-F16"]["kind"] == "mmproj" and by["dflash-Qwen4-A3B-Q8_0"]["kind"] == "draft"
    assert [m["kind"] for m in ms][0] == "model"


def fake_binary(path, gpu=True):
    dev = " CUDA0: NVIDIA GeForce RTX 3050 (7858 MiB, 1137 MiB free)" if gpu else " (none)"
    path.write_text('#!/bin/sh\ncase "$1" in\n--version) echo "version: 1.1 (build 9)";;\n'
                    '--list-devices) echo "Available devices:"; echo "%s";;\n'
                    '--help) echo "--n-cpu-moe N"; echo "-fit, --fit [on|off]"; echo "--flash-attn";;\nesac\n' % dev)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def test_probe_binary(tmp_path):
    a = discovery.probe_binary(fake_binary(tmp_path / "a"))
    assert a["gpu"] and a["version"].startswith("1.1") and a["n_cpu_moe"] and a["fit"] and a["flash_attn"]
    assert "RTX 3050" in a["devices"][0]
    b = discovery.probe_binary(fake_binary(tmp_path / "b", gpu=False))
    assert b["ok"] and not b["gpu"] and b["devices"] == []
    assert not discovery.probe_binary(str(tmp_path / "missing"))["ok"]


def test_find_binaries_skips_ollama(tmp_path, monkeypatch):
    good = fake_binary(tmp_path / "llama-server")
    (tmp_path / "ollama").mkdir()
    bad = fake_binary(tmp_path / "ollama" / "llama-server")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PATH", "/nonexistent")
    found = discovery.find_binaries([good, bad])
    assert found == [good]


def test_build_args_auto_and_fit():
    p = dict(DEFAULT_PROFILE, model_path="/m.gguf", ngl=-1, n_cpu_moe=0, fit="on", fit_target="800", fit_ctx=8192)
    a = build_args(p, "ls")
    assert "-ngl" not in a and "--n-cpu-moe" not in a
    assert a[a.index("-fit") + 1] == "on" and a[a.index("-fitt") + 1] == "800" and a[a.index("-fitc") + 1] == "8192"
    q = build_args(dict(p, fit="default", fit_target="", fit_ctx=0, ngl=99), "ls")
    assert "-fit" not in q and "-fitt" not in q and q[q.index("-ngl") + 1] == "99"
