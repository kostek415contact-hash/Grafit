"""Where the parts go: connected ones next to each other, screw terminals on the edges."""
import math
import re


# ---------- placement
def order(refs: list, nets: dict) -> list:
    """Connectors first, then whatever is most connected to what is already placed."""
    links = {r: {} for r in refs}
    for nodes in nets.values():
        members = {r for r, _ in nodes}
        weight = 1.0 / max(1, len(members) - 1)          # a ground net says little about who sits next to whom
        for a in members:
            for b in members - {a}:
                links[a][b] = links[a].get(b, 0) + weight
    left, done = list(refs), []
    while left:
        best = max(left, key=lambda r: (sum(links[r].get(d, 0) for d in done),
                                        r[0] in "JP" and not done, sum(links[r].values())))
        left.remove(best)
        done.append(best)
    return done


def place(sizes: dict, sequence: list, gap: float) -> tuple:
    """Rows of parts, roughly 3:2. sizes: ref -> (width, height). Returns (centres, board width, height)."""
    area = sum((w + gap) * (h + gap) for w, h in sizes.values())
    limit = max(math.sqrt(area * 1.6), max(w for w, _ in sizes.values()) + gap)
    rows, row, used = [], [], 0.0
    for ref in sequence:
        w = sizes[ref][0]
        if row and used + gap + w > limit:
            rows.append(row)
            row, used = [], 0.0
        used += (gap if row else 0) + w
        row.append(ref)
    rows.append(row)
    margin = 2.0
    widths = [sum(sizes[r][0] for r in row) + gap * (len(row) - 1) for row in rows]
    board_w = max(widths) + 2 * margin
    centres, y = {}, margin
    for i, row in enumerate(rows):
        height = max(sizes[r][1] for r in row)
        x = (board_w - widths[i]) / 2
        for ref in row if i % 2 == 0 else reversed(row):          # snake: neighbours stay neighbours
            centres[ref] = (x + sizes[ref][0] / 2, y + height / 2)
            x += sizes[ref][0] + gap
        y += height + gap
    return centres, board_w, y - gap + margin


def screw_bands(terminals: list, sizes: dict, nets: dict, sequence: list) -> list:
    """Screw terminals go to the top and bottom edge, where a wire can be put in; what switches them
    (relays) sits right behind its terminal and the rest in between. Returns (top, behind_top, middle,
    behind_bottom, bottom)."""
    number = lambda ref: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", ref)]
    terminals = sorted(terminals, key=number)
    half = (len(terminals) + 1) // 2
    top, bottom = terminals[:half], terminals[half:]
    taken = set(terminals)

    def behind(row):
        found = []
        for t in row:
            for nodes in nets.values():
                members = {r for r, _ in nodes}
                if t in members:
                    for r in sorted(members - taken, key=number):
                        if r.startswith(("K", "RL")):
                            found.append(r)
                            taken.add(r)
        return found
    near_top, near_bottom = behind(top), behind(bottom)
    return [top, near_top, [r for r in sequence if r not in taken], near_bottom, bottom]


def place_bands(sizes: dict, bands: list, gap: float) -> tuple:
    """Like place(), but every band starts its own row and keeps its order."""
    widest = max(sum(sizes[r][0] + gap for r in band) - gap for k, band in enumerate(bands) if band and k != 2)
    limit = max(widest, max(w for w, _ in sizes.values()) + gap)
    rows = []
    for band in bands:
        row, used = [], 0.0
        for ref in band:
            w = sizes[ref][0]
            if row and used + gap + w > limit + 0.01:
                rows.append(row)
                row, used = [], 0.0
            used += (gap if row else 0) + w
            row.append(ref)
        if row:
            rows.append(row)
    margin = 2.0
    widths = [sum(sizes[r][0] for r in row) + gap * (len(row) - 1) for row in rows]
    board_w = max(widths) + 2 * margin
    centres, y = {}, margin
    for i, row in enumerate(rows):
        height = max(sizes[r][1] for r in row)
        spare = board_w - 2 * margin - widths[i]
        step = gap + spare / len(row)                     # spread evenly: terminals line up with their relays
        x = margin + spare / len(row) / 2
        for ref in row:
            top = ref in bands[0]
            centres[ref] = (x + sizes[ref][0] / 2, y + (sizes[ref][1] / 2 if top else height - sizes[ref][1] / 2
                                                        if ref in bands[4] else height / 2))
            x += sizes[ref][0] + step
        y += height + gap
    return centres, board_w, y - gap + margin
