"""Selectable rooms, passages and architectural openings from the graph geometry."""
from __future__ import annotations

from dataclasses import dataclass

from .building import floor_prefix


@dataclass
class Rect:
    suffix: str
    x0: float
    y0: float
    x1: float
    y1: float
    kind: str
    node: str | None = None
    label: str = ""

    @property
    def cx(self):
        return (self.x0 + self.x1) / 2

    @property
    def cy(self):
        return (self.y0 + self.y1) / 2

    def contains(self, x, y):
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1


def rects_for_floor(G, floor):
    prefix = floor_prefix(floor)
    result = []
    for s in G.graph["spaces"]:
        node = f"{prefix}_{s['key']}"
        label = G.nodes[node]["label"].split(" ", 1)[1] if s["kind"] != "corridor" else ""
        result.append(Rect(s["key"], *s["box"], s["kind"], node, label))
    return result


def locate(G, floor, x, y):
    """Resolve a map click to a real room or passage, leaving exterior space empty."""
    return next((r.node for r in rects_for_floor(G, floor) if r.contains(x, y)), None)


def tap_points(G, floor, step=1.5, labels=False):
    xs, ys, names = [], [], []
    for r in rects_for_floor(G, floor):
        x = r.x0 + min(step / 2, (r.x1 - r.x0) / 2)
        while x < r.x1:
            y = r.y0 + min(step / 2, (r.y1 - r.y0) / 2)
            while y < r.y1:
                xs.append(x)
                ys.append(y)
                if labels:
                    names.append(G.nodes[r.node]["label"])
                y += step
            x += step
    return (xs, ys, names) if labels else (xs, ys)


def door_gaps(G, floor, rects):
    half = 1.05 * G.graph["scale"]
    gaps = []
    for u, v, d in G.edges(data=True):
        portal = d.get("portal")
        if not portal or G.nodes[u]["floor"] != floor or G.nodes[v]["floor"] != floor:
            continue
        x, y, orientation = portal
        gaps.append((x-half, y, x+half, y) if orientation == "h" else (x, y-half, x, y+half))
    return gaps


def windows(G, rects):
    scale = G.graph["scale"]
    result = []
    for r in rects:
        if r.kind != "room":
            continue
        if r.suffix.startswith("N") and abs(r.y1 - G.graph["depth"]) < 1e-6:
            y = G.graph["depth"]
        elif r.suffix.startswith("S") and r.suffix[1:].isdigit() and (
                abs(r.y0) < 1e-6 or abs(r.y0 - 3 * scale) < 1e-6):
            y = r.y0
        else:
            continue
        result.append((r.cx - scale, y, r.cx + scale, y))
    return result


def stair_stripes(rects):
    result = []
    for r in rects:
        if r.kind == "stair":
            y = r.y0 + .6
            while y < r.y1 - .4:
                result.append((r.x0 + .35, y, r.x1 - .35, y))
                y += .8
    return result
