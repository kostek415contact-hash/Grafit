from grafit.modes import comfy, workkind
from grafit.modes.pcb import symbols

from .test_agent import app, env  # noqa: F401


def test_furniture_is_a_prop_but_code_about_it_is_not():
    for text in ("Zrób prosty stolik: blat 1 x 0.6 m", "stwórz małą drewnianą półkę", "zrób krzesełko", "make a wooden stool"):
        assert workkind.detect(text) == workkind.PROP, text
    for text in ("zrób rezerwację stolików", "napraw błąd: zrób stolik w kodzie", "create a table in the database"):
        assert workkind.detect(text) != workkind.PROP, text


def test_a_header_is_found_by_what_it_is():
    assert symbols._connector("PinHeader_1x20") == "Conn_01x20"
    assert symbols._connector("Header 20 pin") == "Conn_01x20"
    assert symbols._connector("Connector 2x3") == "Conn_02x03"
    assert symbols._connector("Header 6 ISP AVR") == "AVR-ISP-6"
    assert symbols._connector("LM7805") == "" and symbols._connector("pin header") == ""
    lib = symbols.Library([])
    lib.entries = [(n, "f", 0, 0, "") for n in ("Conn_01x20_Pin", "Conn_01x20", "Conn_01x02")]
    assert [e[0] for e in lib.find("PinHeader_1x20")] == ["Conn_01x20", "Conn_01x20_Pin"]


def test_a_comfy_error_names_the_cause_and_the_model():
    messages = [["execution_start", {}], ["execution_error", {
        "node_type": "CheckpointLoaderSimple", "exception_type": "RuntimeError",
        "exception_message": "file is\nnot a checkpoint", "traceback": ["x" * 900]}]]
    said = comfy.reason(messages, {"1": {"inputs": {"ckpt_name": "model.safetensors"}}})
    assert said == "CheckpointLoaderSimple: RuntimeError: file is not a checkpoint [model.safetensors]"


def test_the_shield_pad_works_under_both_names():
    from grafit.modes.pcb import design
    comps = {"components": [{"ref": "J1", "footprint": "Connector_USB:X"}, {"ref": "C1", "footprint": "A:B"}],
             "nets": {"GND": ["J1.S1", "C1.1"]}}
    real = design.pads
    design.pads = lambda fp, dirs: {"A1", "SH"} if fp == "Connector_USB:X" else {"1", "2"}
    try:
        errors, _, d = design.check(comps, ["x"], [])
    finally:
        design.pads = real
    assert not errors and ("J1", "SH") in d["nets"]["GND"]


def test_swapped_relay_coil_and_contact_are_reported():
    from grafit.modes.pcb import design
    part = {"footprint": "Relay_THT:Relay_SPST_SANYOU_SRD_Series_Form_A", "pads": {"1", "2", "3", "5"}}
    comps = {"K1": part, "U2": {"footprint": "Package_DIP:DIP-18"}, "T1": {"footprint": "TerminalBlock:x"}}

    def said(coil_end, contact):
        nets = {"OUT": [("K1", "2"), ("U2", "18")], "5V": [("K1", coil_end), ("U2", "10")],
                "COM": [("K1", "1"), ("T1", "1")], "NO": [("K1", contact), ("T1", "2")]}
        used = {"%s.%s" % node: name for name, nodes in nets.items() for node in nodes}
        return design.check_relay_coils(comps, nets, used)

    assert said("5", "3") == []
    assert "pads 2 and 5" in said("3", "5")[0]


def test_an_image_model_is_picked_with_care():
    assert comfy.pick(["FT_Epoch_latest.pt", "v1-5.safetensors"]) == "v1-5.safetensors"
    assert comfy.pick(["old.ckpt"]) == "old.ckpt"


def test_a_failed_check_continues_the_same_task(env, monkeypatch):
    from grafit.ui.chatview import ChatView
    win, proj, H = env
    win.chats.new_session()
    chat = win.chats.session
    chat.add_user("Zrób biegnące światło na NE555")
    chat.messages.append({"role": "assistant", "content": "Gotowe"})
    monkeypatch.setattr(win.answers, "_begin", lambda *_: None)
    win.offers._send_errors("PCB", "PCB check", 1, "Pin C1.2 is in two nets")
    sent = [m for m in chat.messages if m["role"] == "user"][-1]["content"]
    assert "not a new request" in sent and "biegnące światło na NE555" in sent and "two nets" in sent
    chat.messages[-1] = {"role": "assistant", "content": "Poprawiam"}
    shown = "".join(ChatView(chat, {}, False, "", project=None).parts())
    assert shown.count('class="who"') == 1 and "Poprawiam" in shown
    win.offers._send_errors("PCB", "PCB check", 1, "again")          # the request, not the earlier report
    assert [m for m in chat.messages if m["role"] == "user"][-1]["content"].count("not a new request") == 1
