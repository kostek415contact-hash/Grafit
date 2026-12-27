from unittest.mock import patch

import pytest

from grafit.modes import comfy, workkind
from grafit.modes.pcb import symbols

from grafit.core.i18n import tr
from grafit.ui.chatview import ChatView
from .test_agent import app, ask, env, wait  # noqa: F401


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


def test_a_wrong_footprint_gets_real_names_to_choose_from(tmp_path):
    from grafit.modes.pcb import design
    for rel in ("Connector_BarrelJack.pretty/BarrelJack_Horizontal", "Connector_USB.pretty/USB_A"):
        f = tmp_path / (rel + ".kicad_mod")
        f.parent.mkdir(exist_ok=True)
        f.write_text('(pad "1" thru_hole)(pad "2" thru_hole)')
    errors = design.check({"components": [{"ref": "J1", "footprint": "Connector:Barrel_Jack"}], "nets": {}},
                          [tmp_path], [])[0]
    assert "Ones that do: Connector_BarrelJack:BarrelJack_Horizontal." in errors[0]


def test_both_pads_in_one_net_say_which_to_remove():
    from grafit.modes.pcb import design
    parts = {"components": [{"ref": "C1", "footprint": "Capacitor_SMD:C"}, {"ref": "U1", "footprint": "A:B"}],
             "nets": {"GND": ["C1.2", "U1.8"], "XTAL1": ["U1.9", "C1.1", "C1.2"]}}
    real = design.pads
    design.pads = lambda fp, dirs: {"1", "2"} if fp.startswith("Capacitor") else {"8", "9"}
    try:
        for order in (("GND", "XTAL1"), ("XTAL1", "GND")):
            parts["nets"] = {n: parts["nets"][n] for n in order}
            said = " ".join(design.check(parts, ["x"], [])[0])
            assert "remove C1.2 from XTAL1 and keep it in GND" in said, said
    finally:
        design.pads = real


def test_the_loop_protection_is_not_reported_as_your_stop():
    from grafit.agent.loop import ToolLoop

    class Host:
        def answer(self, *_): pass
        def halt(self, *_): pass

    loop = ToolLoop(Host())
    loop._stop({"id": "1"}, "Error: repeated call.", "loop found")
    assert loop.cancelled and loop.halted == "loop found"
    loop.reset()
    assert not loop.halted


def test_a_retried_check_is_one_answer_with_one_ending(env, monkeypatch):
    from grafit.ui.chatview import ChatView
    win, proj, H = env
    win.chats.new_session()
    chat = win.chats.session
    edit = {"id": "a", "type": "function", "function": {"name": "create_file", "arguments": '{"path": "b.json", "content": "1"}'}}
    run = {"tokens": 100, "tps": 30.0, "seconds": 3}
    chat.add_user("Zaprojektuj płytkę")
    chat.messages.append({"role": "assistant", "content": "Pierwsze podsumowanie", "tool_calls": [edit], "runs": [run]})
    chat.messages.append({"role": "tool", "tool_call_id": "a", "content": "ok", "ui": "zapisano"})
    chat.messages.append({"role": "note", "content": "Płytka nie powstała"})
    monkeypatch.setattr(win.answers, "_begin", lambda *_: None)
    win.offers._send_errors("PCB", "PCB check", 1, "two nets")
    chat.messages[-1] = {"role": "assistant", "content": "Końcowe podsumowanie", "runs": [run],
                         "tool_calls": [dict(edit, id="b")]}
    shown = "".join(ChatView(chat, {}, False, "", project=None).parts())
    assert shown.count('class="who"') == 1 and shown.count('href="stats:') == 1
    assert shown.count("Zmiany:") == 1 and "Płytka nie powstała" in shown
    # what was done is described before the check: it stays readable, above what was said after it
    assert shown.index("Pierwsze podsumowanie") < shown.index("Końcowe podsumowanie")


def test_erc_errors_of_ready_made_blocks_are_not_sent_to_the_model():
    from grafit.modes.pcb import blocks
    design = {"components": [{"ref": "R9", "footprint": "A:B"}], "nets": {},
              "blocks": [{"type": "usb_c"}, {"type": "ldo_3v3"}]}
    inside = "Pin not connected: Symbol J1 Pin A2 [TX1+] @(1, 2)"
    mine = "Pin not connected: Symbol R9 Pin 1 @(1, 2)"
    mixed = "Outputs joined: Symbol U1 Pin 2; Symbol R9 Pin 2"
    assert blocks.fixable([inside, mine, mixed], design) == [mine, mixed]


def test_a_pin_the_footprint_lacks_is_marked_unused(monkeypatch):
    from grafit.modes.pcb import schematic
    monkeypatch.setattr(schematic, "_choose", lambda comp, wired, lib: schematic._box("J1", ["1", "A2"]))
    comp = {"ref": "J1", "value": "USB", "footprint": "A:B", "description": "", "pads": {"1"}}
    made = schematic.schematic({"components": {"J1": comp}, "nets": {"A": [("J1", "1")]}}, "x", dirs=[])
    assert made.count("(no_connect") == 1


def test_work_that_ends_without_words_asks_once_for_a_summary(env, monkeypatch):
    from grafit.ui.chatview import ChatView
    win, proj, H = env
    win.chats.new_session()
    chat = win.chats.session
    chat.add_user("Zrób płytkę")
    chat.messages.append({"role": "assistant", "content": "Zaczynam od listy części"})
    begun = []
    monkeypatch.setattr(win.answers, "_begin", begun.append)
    assert win.agent.wrap_up("limit") and not win.agent.wrap_up("limit")
    assert begun == ["chat"] and win.agent.loop.wrapped
    shown = "".join(ChatView(chat, {}, False, "", project=None).parts())
    assert "Zaczynam od listy" in shown and shown.count('class="who"') == 1     # nothing came after: it stays
    assert "kopiuj odpowiedź" in shown
    win.agent.loop.reset()
    assert not win.agent.loop.wrapped


def test_a_part_that_a_block_already_has_is_an_error():
    from grafit.modes.pcb import blocks, design
    twice = {"components": [{"ref": "U9", "value": "CH340C", "footprint": "A:B"}], "nets": {},
             "blocks": [{"type": "usb_uart"}]}
    assert any("U9 is the part that block usb_uart" in e for e in blocks.expand(twice)[1])
    assert not blocks.expand(dict(twice, components=[{"ref": "R9", "value": "100nF", "footprint": "A:B"}]))[1]
    comps = {"J1": {"footprint": "Connector_USB:X", "pads": {"1"}},
             "H1": {"footprint": "MountingHole:M3", "pads": {"1"}}}
    said = design.check_unwired(comps, {})
    assert len(said) == 1 and said[0].startswith("J1:")


def test_ready_is_said_only_when_nothing_else_is_running(env, monkeypatch):
    win, proj, H = env
    said = []
    monkeypatch.setattr(win.offers, "_notify", said.append)
    win.answers.ready_due = True
    win.boards.pending = 1                                   # the board is still being made
    for _ in range(20):
        win.answers.tell_when_ready()
    assert not said
    win.boards.pending = 0
    for _ in range(20):
        win.answers.tell_when_ready()
    assert len(said) == 1


@pytest.mark.parametrize("font", ["", "font-size: 17px;", "font-family: serif; font-size: 15px;"])
def test_the_message_box_grows_with_the_text(env, font):
    from PyQt6.QtWidgets import QApplication
    win, proj, H = env
    win.resize(1200, 800)
    win.show()
    box = win.ui.input
    box.setStyleSheet("QPlainTextEdit {%s}" % font)
    QApplication.processEvents()
    assert box.height() == box.LOW
    box.setPlainText("Przeprowadź przegląd i naprawę warstwy sieciowej projektu. " * 12)
    QApplication.processEvents()
    assert box.height() > 100 and box.verticalScrollBar().maximum() == 0
    box.setPlainText("wiersz\n" * 200)
    QApplication.processEvents()
    assert box.height() <= int(win.height() * .4)
    box.clear()
    QApplication.processEvents()
    assert box.height() == box.LOW
    box.setPlainText("Przeprowadź przegląd i naprawę warstwy sieciowej (Assets/Scripts/Core/LobbyManager.cs). " * 8)
    for _ in range(20):
        QApplication.processEvents()
    assert win.ui.btn_add.mapTo(win, win.ui.btn_add.rect().topLeft()).y() >= box.mapTo(win, box.rect().bottomLeft()).y()


def test_a_chat_opens_at_its_end_and_your_own_scrolling_stays(env):
    from PyQt6.QtWidgets import QAbstractSlider, QApplication
    from grafit.chat.sessions import Session

    def pump():
        for _ in range(40):
            QApplication.processEvents()
    win, proj, H = env
    chat = Session.new(str(proj))
    chat.add_user("pytanie")
    for i in range(60):
        chat.messages.append({"role": "assistant", "content": "Akapit %d. " % i + "tekst " * 60})
    win.store.save(chat)
    win.resize(1400, 900)
    win.switches._view(win.store.load(chat.id))          # opened before the window is on screen
    win.show()
    pump()
    bar = win.ui.chat.verticalScrollBar()
    assert bar.maximum() > 0 and bar.value() == bar.maximum() and win.view.follow
    bar.triggerAction(QAbstractSlider.SliderAction.SliderPageStepSub)         # you scroll up
    pump()
    assert bar.value() < bar.maximum() and not win.view.follow
    win.view.render()
    pump()
    assert bar.value() < bar.maximum()


def test_trimming_keeps_the_start_of_a_long_history_the_same():
    """Every change near the start makes the model read the rest of the history again."""
    from grafit.chat.sessions import trim_tool_results
    history, sent, changed = [{"role": "user", "content": "task"}], [], 0
    for step in range(60):
        history.append({"role": "assistant", "content": "", "tool_calls": [{"id": str(step)}]})
        history.append({"role": "tool", "content": "x" * 3000, "tool_call_id": str(step)})
        out = list(history)
        trim_tool_results(out, 90_000)
        assert sum(len(m["content"]) for m in out) <= 90_000
        changed += out[:len(sent)] != sent
        sent = out
    assert 0 < changed <= 6         # it was 30: once at every step after the history got full


def test_settings_survive_a_restart(tmp_path):
    """An update restarts the program: whatever was saved must still be there."""
    from grafit.core.config import Config
    cfg = Config(tmp_path / "c.json")
    kept = {"festive_level": 80, "festive_fps": 60, "festive_pause": True, "festive_hint": 3,
            "download_history": [{"name": "a"}], "auto_changes": True}
    cfg.data.update(kept)
    cfg.data["web"]["last_mode"] = "auto"
    cfg.save()
    Config(tmp_path / "c.json").save()             # a second start must not lose them either
    again = Config(tmp_path / "c.json").data
    assert {k: again.get(k) for k in kept} == kept and again["web"]["last_mode"] == "auto"


def test_the_way_of_accepting_changes_is_remembered(env):
    from grafit.core.config import Config
    win, proj, H = env
    win.ui.mode_box.setCurrentIndex(1)
    win.ui.mode_box.activated.emit(1)
    assert Config(win.cfg.path).data["auto_changes"] is True


def test_rules_saved_by_an_old_version_do_not_show_the_backups(tmp_path):
    from grafit.workspace.apisummary import Summarizer
    from grafit.workspace.attach import list_files
    from grafit.workspace.project import Project
    for folder, name in ((".grafit/backups/1", "Old"), ("Assets", "Real")):
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / (name + ".cs")).write_text("public class %s {}\n" % name)
    (tmp_path / ".grafit" / "rules.json").write_text('{"ignore_dirs": [".git", ".kod"]}')
    project = Project(tmp_path)
    text = Summarizer(project).write_file().read_text()
    assert "Real" in text and "Old" not in text
    assert list_files(project) == ["API_SUMMARY.md", "Assets/Real.cs"]


def test_reading_in_a_cycle_is_stopped_but_reading_after_a_change_is_not():
    import json
    from grafit.agent.loop import ToolLoop

    class Host:
        waiting = planning = False
        ran, refused, halted = 0, 0, ""

        def answer(self, call, text, status):
            self.refused += 1

        def halt(self, why):
            self.halted = why

        def run(self, call, name, args):
            self.ran += 1
            return False

        def tools_done(self):
            pass

    def call(name, **args):
        return {"id": "x", "function": {"name": name, "arguments": json.dumps(args)}}

    host = Host()
    loop = ToolLoop(host)
    for round_ in range(2):
        for start in (1, 213, 448):
            loop.start([call("read_file", path="a.cs", start_line=start)])
    loop.start([call("edit_file", path="a.cs", old_str="a", new_str="b")])
    loop.start([call("read_file", path="a.cs", start_line=1)])
    assert host.ran == 8 and not host.refused              # reading again after a change is fine
    for i in range(20):
        if not loop.cancelled:
            loop.start([call("read_file", path="a.cs", start_line=(1, 213, 448)[i % 3])])
    assert host.halted and host.ran < 16


def test_what_was_just_read_stays_in_a_long_conversation():
    from grafit.chat.sessions import Session, TRIMMED
    chat = Session.new("")
    for text, size in (("first", 30_000), ("second", 3_000)):
        chat.add_user(text)
        for i in range(5):
            chat.start_assistant()
            call = {"id": text + str(i), "type": "function",
                    "function": {"name": "edit_file", "arguments": '{"new_str": "%s"}' % ("y" * size)}}
            chat.set_tool_calls([call])
            chat.add_tool_result(call["id"], "read_file", "x" * 3000, "ok")
    sent = chat.api_messages(40_000)                        # the first request alone is far bigger
    split = next(i for i, m in enumerate(sent) if m.get("content") == "second")
    assert all(m["content"] != TRIMMED for m in sent[split:] if m["role"] == "tool")
    assert any(m["content"] == TRIMMED for m in sent[:split] if m["role"] == "tool")


@pytest.mark.parametrize("own", [False, True])
def test_the_notes_are_brought_up_to_date_after_a_change(env, own):
    win, proj, H = env
    win.projects.project.rules["docs"] = True
    (proj.root / "ROADMAP.md").write_text("# Plan\n- [ ] jump\n")
    edit = {"name": "edit_file", "arguments": {"path": "Assets/Scripts/Player.cs", "old_str": "void Move() { }",
                                               "new_str": "void Move() { x++; }"}}
    tick = {"name": "edit_file", "arguments": {"path": "ROADMAP.md", "old_str": "- [ ] jump", "new_str": "- [x] jump"}}
    H.script = [{"tool_calls": [edit]}] + ([{"tool_calls": [tick]}] if own else []) + [{"text": ["Gotowe."]}]
    if not own:
        H.script += [{"tool_calls": [tick]}, {"text": ["Zapisane."]}]
    win.ui.mode_box.setCurrentIndex(1)
    ask(win, "popraw ruch")
    assert wait(lambda: not win.switches.busy and not H.script and win.driver.quiet())
    asked = [m for m in win.chats.session.messages if m.get("auto")]
    assert "- [x] jump" in (proj.root / "ROADMAP.md").read_text()
    assert len(asked) == (0 if own else 1)                  # not asked when the model did it by itself
    if not own:                                             # the answer stays open, last and copyable
        parts = []
        with patch("grafit.ui.chatview.copy_link", lambda text, *a: parts.append(text) or ""):
            page = ChatView(win.chats.session, {}, False, "", "auto", False, win.projects.project, 80).html()
        assert page.index(tr("Aktualizacja ROADMAP.md i CLAUDE.md")) < page.index("Gotowe.")
        assert "Zapisane." not in page
        assert parts == ["Gotowe."]


def test_the_design_document_waits_for_you_also_in_auto_mode(env):
    win, proj, H = env
    design = proj.root / "GAME_DESIGN.md"
    design.write_text("Jump height: 2\n")
    H.script = [{"tool_calls": [{"name": "edit_file", "arguments": {"path": "GAME_DESIGN.md", "old_str": "2",
                                                                    "new_str": "3"}}]},
                {"text": ["ok"]}]
    win.ui.mode_box.setCurrentIndex(1)
    ask(win, "wyższy skok")
    assert wait(lambda: win.agent.awaiting is not None)
    win.switches._mode_picked(1)                        # choosing "auto" again must not accept it
    assert win.agent.awaiting is not None and "2" in design.read_text()
    win.changes.approve_edit()
    assert wait(lambda: not win.switches.busy)
    assert "3" in design.read_text()


def test_the_description_of_the_work_stays_and_is_copied_after_a_check(env):
    win, _proj, _H = env
    ask(win, "zrób pingi")
    session = win.chats.session
    session.messages[:] = [
        {"role": "user", "content": "zrób pingi"},
        {"role": "assistant", "content": "Dodałem pingi klawiszami 1-4."},
        {"role": "user", "content": "errors", "auto": "build nieudane", "retry": True},
        {"role": "assistant", "content": "Oba błędy naprawione."}]
    copied = []
    with patch("grafit.ui.chatview.copy_link", lambda text, *a: copied.append(text) or ""):
        page = ChatView(session, {}, False, "", "auto", False, win.projects.project, 80).html()
    assert page.index("Dodałem pingi") < page.index("Oba błędy")
    assert copied == ["Dodałem pingi klawiszami 1-4.\n\nOba błędy naprawione."]
