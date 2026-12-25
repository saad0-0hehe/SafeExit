"""Shared geometry for the irregular office plan. Coordinates are in metres."""
from __future__ import annotations

DEPTH = 40.0
OUTLINE = [(0, 40), (54, 40), (54, 29), (60, 29), (60, 0), (44, 0),
           (26, 0), (26, 3), (13, 3), (13, 5.5), (0, 5.5)]


def _cuts(lo, hi, count):
    weights = (1.15, .85, 1.3, .9, 1.1, .9, 1.2, .8)
    widths = [weights[i % len(weights)] for i in range(count)]
    out = [lo]
    for w in widths:
        out.append(out[-1] + (hi - lo) * w / sum(widths))
    out[-1] = hi
    return out


def floor_spaces(sections, scale=1.0):
    """Return nonoverlapping selectable spaces and the main hall junctions.

    The west entrance passage, east service wing and stepped south frontage
    follow the same footprint on every floor.
    """
    spaces = []

    def add(key, box, kind, point=None):
        x0, y0, x1, y1 = box
        x, y = point or ((x0 + x1) / 2, (y0 + y1) / 2)
        spaces.append(dict(key=key, box=tuple(v * scale for v in box), kind=kind,
                           point=(x * scale, y * scale)))

    # West stair, office and entrance passage.
    add("STA", (0, 33, 13.5, 40), "stair", (6.75, 36.5))
    add("WEST", (5, 24.7, 13.5, 33), "room")
    add("WJ", (0, 17.3, 5, 33), "corridor", (2.5, 28.85))
    add("WS", (0, 5.5, 6, 17.3), "room")
    add("J", (6, 5.5, 13, 17.3), "corridor", (9.5, 12))

    # The larger suites contain rooms behind the hall-facing offices.
    # Keep the smaller configurations simple enough to remain legible.
    count = (sections + 1) // 2 if sections >= 4 else sections
    rear_count = sections - count
    north = _cuts(13.5, 49, count)
    for i in range(count):
        top = 32.5 if i < rear_count else 40
        add(f"N{i}", (north[i], 24.7, north[i + 1], top), "room")
        if i < rear_count:
            add(f"N{count+i}", (north[i], 32.5, north[i + 1], 40), "room")

    hall_cuts = _cuts(5, 49, sections)
    hall_x = [(a + b) / 2 for a, b in zip(hall_cuts, hall_cuts[1:])]
    hall_bounds = [5] + [(a + b) / 2 for a, b in zip(hall_x, hall_x[1:])] + [49]
    for i, x in enumerate(hall_x):
        add(f"H{i}", (hall_bounds[i], 17.3, hall_bounds[i + 1], 24.7), "corridor", (x, 21))

    # Split at the step in the south wall so no room crosses the footprint.
    left_count = max(1, count // 2)
    south = _cuts(13, 26, left_count)[:-1] + _cuts(26, 44, count - left_count)
    for i in range(count):
        bottom = 3 if i < left_count else 0
        low = 8.5 if i < rear_count else bottom
        add(f"S{i}", (south[i], low, south[i + 1], 17.3), "room")
        if i < rear_count:
            add(f"S{count+i}", (south[i], bottom, south[i + 1], 8.5), "room")

    # East passage wraps around the rooms and links two separate stair cores.
    add("E", (49, 17.3, 53, 24.7), "corridor", (51, 21))
    add("EU", (49, 24.7, 53, 29), "corridor", (51, 26.5))
    add("ED", (44, 8, 53, 17.3), "corridor", (51, 12.5))
    add("ES", (44, 0, 53, 8), "corridor", (48.5, 4))
    add("EAST", (53, 21, 60, 29), "room")
    add("STB", (53, 4, 60, 21), "stair", (56.5, 12.5))
    add("STC", (49, 29, 54, 40), "stair", (51.5, 34.5))
    add("VEST", (53, 0, 60, 4), "corridor", (56.5, 2))
    return spaces
