import os, struct
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from grafit.llm import budget, gguf
from grafit.core.config import Config, DEFAULT_PROFILE
from grafit.llm.server import build_args
from grafit.chat.sessions import Session, trim_tool_results, TRIMMED


def s(x):
    b = x.encode()
    return struct.pack("<Q", len(b)) + b


def write_gguf(path):
    kv = [("general.architecture", 8, s("qwen3moe")), ("qwen3moe.block_count", 4, struct.pack("<I", 48)),
          ("qwen3moe.context_length", 4, struct.pack("<I", 262144)), ("qwen3moe.expert_count", 4, struct.pack("<I", 128)),
          ("tokenizer.ggml.tokens", 9, struct.pack("<IQ", 8, 2) + s("a") + s("b")),
          ("tokenizer.ggml.scores", 9, struct.pack("<IQ", 6, 2) + struct.pack("<ff", 1, 2)),
          ("tokenizer.chat_template", 8, s("{% if tools %}x{% endif %}"))]
    data = b"GGUF" + struct.pack("<IQQ", 3, 0, len(kv))
    for k, t, v in kv:
        data += s(k) + struct.pack("<I", t) + v
    path.write_bytes(data)


def test_gguf_info(tmp_path):
    write_gguf(tmp_path / "m.gguf")
    i = gguf.read_info(tmp_path / "m.gguf")
    assert i["arch"] == "qwen3moe" and i["layers"] == 48 and i["ctx_max"] == 262144
    assert i["experts"] == 128 and i["tools"] is True
    (tmp_path / "bad.gguf").write_bytes(b"nope")
    assert gguf.read_info(tmp_path / "bad.gguf") == {}
    (tmp_path / "cut.gguf").write_bytes((tmp_path / "m.gguf").read_bytes()[:30])
    assert gguf.read_info(tmp_path / "cut.gguf") == {}


def test_budget_maps_to_fit_margin():
    p = dict(DEFAULT_PROFILE, model_path="/m.gguf", memory_mode="budget", vram_budget_gb=5.0, ram_budget_gb=20, n_cpu_moe=99)
    eff, notes = budget.effective_profile(p, (8192, 6600), 18 * 1024 ** 3)
    assert eff["ngl"] == -1 and eff["n_cpu_moe"] == 0 and eff["fit"] == "on" and eff["fit_target"] == str(6600 - 5120)
    assert not notes and p["n_cpu_moe"] == 99
    a = build_args(eff, "ls")
    assert "-ngl" not in a and "--n-cpu-moe" not in a and a[a.index("-fitt") + 1] == "1480"
    eff, notes = budget.effective_profile(p, (8192, 3000), 40 * 1024 ** 3)
    assert eff["fit_target"] == "256" and len(notes) == 2
    assert budget.effective_profile(p, None)[1]
    manual, n = budget.effective_profile(dict(p, memory_mode="manual"), (8192, 6000))
    assert manual["n_cpu_moe"] == 99 and not n
    assert "-c" not in build_args(dict(eff, ctx=0), "ls")


def test_model_size_counts_all_parts(tmp_path):
    for i, n in ((1, 10), (2, 5)):
        (tmp_path / ("m-%05d-of-00002.gguf" % i)).write_bytes(b"x" * n)
    assert budget.model_size(tmp_path / "m-00001-of-00002.gguf") == 15


def test_remember_model(tmp_path):
    c = Config(tmp_path / "c.json")
    p = dict(c.active_profile(), model_path="/m/a.gguf", ctx=32768)
    c.remember_model(p, 33.33, "2026-12-22")
    c.save()
    m = Config(tmp_path / "c.json").recall_model("/m/a.gguf")
    assert m["tps"] == 33.3 and m["settings"]["ctx"] == 32768 and "model_path" not in m["settings"]


def test_trim_keeps_recent_results_and_stored_session():
    se = Session.new()
    se.add_user("x")
    for i in range(4):
        se.start_assistant()
        se.set_tool_calls([{"id": "a", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}])
        se.add_tool_result(se.messages[-1]["tool_calls"][0]["id"], "read_file", str(i) * 1000, "ok")
    msgs = se.api_messages(2500)
    contents = [m["content"] for m in msgs if m["role"] == "tool"]
    assert contents[0] == TRIMMED and contents[1] == TRIMMED and contents[-1] == "3" * 1000 and contents[-2] == "2" * 1000
    assert all(m["content"] != TRIMMED for m in se.messages)
    assert [m["content"] for m in se.api_messages() if m["role"] == "tool"][0] == "0" * 1000


def test_dialog_budget_tab_and_window_memory(tmp_path):
    pytest.importorskip("PyQt6")
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from grafit.ui.pages.model_settings import ModelSettingsDialog
    from grafit.ui.pages.model_picker import ModelPickerDialog
    from grafit.ui.pages.settings_fields import model_rows
    cfg = Config(tmp_path / "c.json")
    cfg.active_profile()["model_path"] = "/m/a.gguf"
    d = ModelSettingsDialog(cfg)
    assert d.widgets["ngl"].isEnabled()
    d.widgets["memory_mode"].setCurrentIndex(1)
    d.widgets["vram_budget_gb"].setValue(5.5)
    d.widgets["ctx"].setValue(0)
    p = d.collect_profile()
    assert p["memory_mode"] == "budget" and p["vram_budget_gb"] == 5.5 and p["ctx"] == 0
    assert not d.widgets["ngl"].isEnabled()
    prev = d.preview.toPlainText()
    assert "-fit on" in prev and "-ngl" not in prev and " -c " not in prev
    (tmp_path / "models").mkdir()
    write_gguf(tmp_path / "models/q.gguf")
    with open(tmp_path / "models/q.gguf", "ab") as f:
        f.truncate(60 * 1024 * 1024)
    cfg.data["models_dir"] = str(tmp_path / "models")
    cfg.remember_model(dict(cfg.active_profile(), model_path=str(tmp_path / "models/q.gguf")), 30, "2026-12-22")
    rows = [m for m in model_rows(cfg) if m["path"].startswith(str(tmp_path))]
    text = ModelPickerDialog(rows).list.item(0).text()
    assert "48 warstw" in text and "30.0 tok/s" in text
