from grafit.modes import comfy, workkind
from grafit.modes.pcb import symbols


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
