import base64
import os
import struct

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from grafit.workspace import attach
from grafit.llm import estimate
from grafit.llm.client import sampling_params
from grafit.core.config import Config, DEFAULT_PROFILE
from grafit.llm.discovery import find_mmproj
from grafit.workspace.project import Project
from grafit.llm.server import build_args


def gguf(path, meta, tensors):
    """A minimal GGUF: uint32/string metadata and tensors of the given byte sizes."""
    def s(t):
        return struct.pack("<Q", len(t)) + t.encode()
    out = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), len(meta))
    for k, v in meta.items():
        out += s(k) + (struct.pack("<I", 8) + s(v) if isinstance(v, str) else struct.pack("<II", 4, v))
    off = 0
    for name, size in tensors:
        out += s(name) + struct.pack("<IQIQ", 1, size, 0, off)
        off += size
    out += b"\0" * (-len(out) % 32) + b"\0" * off
    path.write_bytes(out)


def test_estimate_splits_layers_and_moe_experts(tmp_path):
    f = tmp_path / "m.gguf"
    meta = {"general.architecture": "x", "x.block_count": 2, "x.embedding_length": 64,
            "x.attention.head_count": 2, "x.context_length": 4096}
    gguf(f, meta, [("token_embd.weight", 320), ("blk.0.attn.weight", 64), ("blk.0.ffn_exps.weight", 640),
                   ("blk.1.attn.weight", 96), ("blk.1.ffn_exps.weight", 960), ("output.weight", 32)])
    r = estimate.estimate(str(f), 1000, 3, 1, "f16", "f16")
    assert (r["gpu"], r["cpu"]) == (64 + 96 + 960 + 32, 320 + 640)
    assert r["kv_gpu"] == 2 * 1000 * 2 * (32 * 2 + 32 * 2) and r["kv_cpu"] == 0
    r = estimate.estimate(str(f), 1000, 1, 0, "f16", "f16")          # only the output layer on the GPU
    assert r["gpu"] == 32 and r["kv_gpu"] == 0 and r["layers_total"] == 3
    assert estimate.estimate(str(tmp_path / "missing.gguf"), 1, 1, 0, "f16", "f16") is None


def test_new_options_become_server_flags(tmp_path):
    base = dict(DEFAULT_PROFILE, model_path="m.gguf")
    plain = build_args(base, "s")
    for flag in ("--mmproj", "--reasoning-budget", "-lm", "-ctxcp", "-cram", "--lora", "-sm", "--spec-default", "-kvu"):
        assert flag not in plain
    a = build_args(dict(base, vision=True, mmproj_path="p.gguf", reasoning_budget=2048, reasoning_message="end",
                        load_mode="mlock", ctx_checkpoints=8, cache_ram=0, lora="l.gguf", tensor_split=True,
                        spec="ngram", parallel=4), "s")
    text = " ".join(a)
    for part in ("-np 4 -kvu", "--mmproj p.gguf", "--reasoning-budget 2048 --reasoning-budget-message end",
                 "-lm mlock", "-ctxcp 8", "-cram 0", "--lora l.gguf", "-sm tensor", "--spec-default"):
        assert part in text
    (tmp_path / "m.gguf").write_bytes(b"x")
    assert find_mmproj(str(tmp_path / "m.gguf")) == ""
    (tmp_path / "mmproj-F16.gguf").write_bytes(b"x")
    assert find_mmproj(str(tmp_path / "m.gguf")).endswith("mmproj-F16.gguf")


def test_sampling_off_values_are_not_sent():
    off = sampling_params(dict(DEFAULT_PROFILE, min_p=0))
    assert set(off) == {"temperature", "top_p", "top_k"}
    on = sampling_params(dict(DEFAULT_PROFILE, repeat_penalty=1.1, presence_penalty=0.5, seed=0))
    assert on["repeat_penalty"] == 1.1 and on["presence_penalty"] == 0.5 and on["seed"] == 0 and on["min_p"] == 0.05


def test_settings_saved_per_model_keep_speed(tmp_path):
    cfg = Config(tmp_path / "c.json")
    p = dict(DEFAULT_PROFILE, model_path="/m.gguf")
    cfg.remember_model(p, 30.0, "2026-01-01")
    cfg.remember_model(dict(p, ctx=100000), None, "2026-02-02")
    mem = cfg.recall_model("/m.gguf")
    assert mem["tps"] == 30.0 and mem["settings"]["ctx"] == 100000
    cfg.remember_model(dict(p, ctx=1, remember=False), None, "x")
    assert cfg.recall_model("/m.gguf")["settings"]["ctx"] == 100000


def test_pictures_go_with_the_last_message_only_from_the_project(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    (root / "a b.png").write_bytes(b"\x89PNG1")
    (tmp_path / "secret.png").write_bytes(b"x")
    project = Project(root)
    history = [{"role": "user", "content": 'see @"a b.png" and @../secret.png'}]
    api = [{"role": "system", "content": "s"}, dict(history[0])]
    out = attach.with_images(api, history, project)
    kinds = [c["type"] for c in out[1]["content"]]
    assert kinds == ["text", "image_url"]
    assert out[1]["content"][1]["image_url"]["url"] == "data:image/png;base64," + base64.b64encode(b"\x89PNG1").decode()
    assert isinstance(api[1]["content"], str)
