"""Screw terminals on the edges, wide tracks only where there is room, a search engine that says no."""
from grafit.modes.pcb.boardlib import geometry, placing, rules
from grafit.extensions import web


def test_terminals_go_to_the_edges_with_their_relays_behind():
    nets = {"A": [("J2", "1"), ("K1", "1")], "B": [("J3", "1"), ("K2", "1")], "C": [("U1", "1"), ("K1", "5")]}
    top, near_top, middle, near_bottom, bottom = placing.screw_bands(["J3", "J2"], {}, nets, ["U1", "K2", "J2", "K1", "J3"])
    assert (top, near_top, middle, near_bottom, bottom) == (["J2"], ["K1"], ["U1"], ["K2"], ["J3"])
    sizes = {"J2": (15, 11), "K1": (16, 20), "U1": (10, 20), "K2": (16, 20), "J3": (15, 11)}
    centres, width, height = placing.place_bands(sizes, [top, near_top, middle, near_bottom, bottom], 2.0)
    assert centres["J2"][1] - 11 / 2 == 2.0 and abs(centres["J3"][1] + 11 / 2 - (height - 2.0)) < 1e-6
    assert centres["J2"][1] < centres["K1"][1] < centres["U1"][1] < centres["K2"][1] < centres["J3"][1]


def test_tracks_widen_only_where_there_is_room():
    tracks = [("LOAD", (5, 5), (25, 5), 0), ("SIG", (15, 5.6), (25, 5.6), 0)]
    drawn = geometry.widen(tracks, [], [], [], 40, 20, {"LOAD": 2.0})
    wide = [p for p in drawn if p[0] == "LOAD"]
    assert wide[0][4] == 2.0 and wide[-1][4] < 0.6             # free on the left, a neighbour on the right
    for p in wide:
        for q in drawn:
            if q[0] != "LOAD":
                assert geometry.segment_distance(p[1], p[2], q[1], q[2]) >= p[4] / 2 + q[4] / 2 + rules.CLEARANCE - 1e-9
    assert all(p[4] == rules.TRACK for p in drawn if p[0] == "SIG")


def test_power_names():
    assert all(rules.POWER.match(n) for n in ("GND", "+5V", "+3V3", "3.3V", "12V", "VCC", "VIN", "VBUS", "AGND"))
    assert not any(rules.POWER.match(n) for n in ("SER", "OUT0", "IO5", "V3_EN_X", "VB1", "D13"))


def test_a_refusing_search_engine_is_left_alone(monkeypatch):
    asked = []

    def refuse(url, private=False):
        asked.append(url)
        raise web.Refused("HTTP 202 from html.duckduckgo.com")
    monkeypatch.setattr(web, "get", refuse)
    monkeypatch.setattr(web, "_paused_until", 0.0)
    first = web.run("web_search", {"query": "a"})
    second = web.run("web_search", {"query": "b"})
    assert first[0] == second[0] == web.NO_SEARCH and len(asked) == 1 and web.search_paused()
