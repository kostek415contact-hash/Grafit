"""Sizes of the draft board: grid, tracks, clearances; finer ones for 0.5 mm pads."""
import math
import re

PITCH = 0.2                      # routing grid, mm
TRACK, CLEARANCE = 0.25, 0.2
VIA, DRILL = 0.6, 0.3
EDGE = 0.6                       # copper to board edge
VIA_COST, TURN_COST = 12.0, 0.2
SLACK = 0.05                     # a diagonal cuts a little closer than its cells
BUDGET = 150                     # seconds of routing; what is left then is for KiCad
MAX_CELLS = 400_000
POWER_WIDTH, LOAD_WIDTH = 1.0, 2.0          # supply nets; nets that reach a screw terminal
POWER = re.compile(r"(?i)^([+-]?\d+(v\d*|\.\d+v)|[ad]?gnd|v(cc|dd|in|bus|bat|out|ss|pp)\w*)$")
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def fine_pitch(footprints: list) -> bool:
    """A chip with pads 0.5 mm apart? footprints: a list of [(number, x, y)] per part."""
    return any(na != nb and math.hypot(ax - bx, ay - by) < 0.6
               for pads in footprints for k, (na, ax, ay) in enumerate(pads) for nb, bx, by in pads[k + 1:])


def use_fine_rules():
    """Thinner tracks on a grid that 0.5 mm pads sit on; the clearance stays KiCad's 0.2 mm."""
    global PITCH, TRACK, SLACK
    PITCH, TRACK, SLACK = 0.25, 0.2, 0.02
