"""Pinouts are read from KiCad's libraries, for any part, instead of being written into the prompt."""
from grafit import kicad_symbols as k
from grafit import pcb

LIB = '''(kicad_symbol_lib (version 20220914)
  (symbol "ABC1234" (in_bom yes)
    (property "Footprint" "Package_SO:SOIC-8" (at 0 0 0))
    (property "ki_description" "A test chip" (at 0 0 0))
    (symbol "ABC1234_1_1"
      (pin power_in line (at 0 0 0) (length 2.54)
        (name "GND" (effects (font (size 1.27 1.27))))
        (number "1" (effects (font (size 1.27 1.27)))))
      (pin input line (at 0 0 0) (length 2.54)
        (name "~" (effects (font (size 1.27 1.27))))
        (number "2" (effects (font (size 1.27 1.27)))))
      (pin power_in line (at 0 0 0) (length 2.54)
        (name "VCC" (effects (font (size 1.27 1.27))))
        (number "8" (effects (font (size 1.27 1.27)))))
    )
  )
  (symbol "ABC1234B" (extends "ABC1234")
    (property "Footprint" "" (at 0 0 0))
  )
)
'''


def folder(tmp_path):
    (tmp_path / "Test.kicad_sym").write_text(LIB)
    return [tmp_path]


def test_describe(tmp_path):
    dirs = folder(tmp_path)
    text = k.describe("abc1234", dirs)
    assert "ABC1234 (library Test)" in text and "1 GND power_in" in text and "8 VCC power_in" in text
    assert "A test chip" in text and "ABC1234B" in text
    assert "8 VCC" in k.describe("ABC1234B", dirs)             # pins come from the parent
    assert "No part" in k.describe("ZZZ999", dirs)


def test_unwired_power_and_wrong_package(tmp_path):
    lib = k.library(folder(tmp_path))
    comp = {"ref": "U1", "value": "ABC1234-PU", "footprint": "Package_SO:SOIC-8", "pads": None}
    assert "pin 8 (VCC)" in k.check_pins(comp, {"U1.1": "GND"}, lib)[0]
    assert not k.check_pins(comp, {"U1.1": "GND", "U1.8": "V"}, lib)
    assert "has 8 pins" in k.check_pins(dict(comp, footprint="Package_DIP:DIP-6"), {}, lib)[0]
    assert not k.check_pins(dict(comp, value="10k"), {}, lib)


def test_the_prompt_names_no_particular_part():
    for name in ("ATmega", "CH340", "ESP32", "SANYOU", "555"):
        assert name not in pcb.PCB_PROMPT
    assert "kicad_pins" in pcb.PCB_PROMPT
