from grafit.llm import client, loopguard

LINE = "ICSP: 1 = MOSI (PB3? no PB2... wait ICSP1 = MOSI = PB3? no). "


def test_the_loop_from_the_screenshot_is_noticed():
    guard = loopguard.LoopGuard()
    assert not guard.add("reasoning", "Let me list the pins of the ISP header one by one. " * 2)
    assert any(guard.add("reasoning", LINE[i:i + 7]) for _ in range(40) for i in range(0, len(LINE), 7))


def test_ordinary_text_is_left_alone():
    parts = "".join('{"ref": "R%d", "value": "10k", "footprint": "Resistor_SMD:R_0805_2012Metric"},\n' % i
                    for i in range(80))
    assert not loopguard.repeating(parts)
    assert not loopguard.repeating("Wynik:\n" + "-" * 5000)
    assert not loopguard.repeating("ok. " * 100)          # short, not yet a problem


def test_second_try_is_penalised():
    profile = {"temperature": 0.2, "top_p": 0.9, "top_k": 40}
    profile.update(loopguard.penalties(profile))
    params = client.sampling_params(profile)
    assert params["dry_multiplier"] == 0.8 and params["temperature"] == 0.6
