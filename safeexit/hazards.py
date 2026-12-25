"""Emergency hazards: blocked areas (vertices) and blocked passages (edges)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field


def ekey(u: str, v: str) -> str:
    """Canonical string key for an undirected edge (used by the UI)."""
    return "|".join(sorted((u, v)))


@dataclass
class Hazard:
    nodes: set = field(default_factory=set)   # unavailable areas
    edges: set = field(default_factory=set)   # unavailable passages (frozenset pairs)

    def node_blocked(self, n) -> bool:
        return n in self.nodes

    def edge_blocked(self, u, v) -> bool:
        return frozenset((u, v)) in self.edges

    def block_edge(self, u, v) -> None:
        self.edges.add(frozenset((u, v)))

    def merged(self, other: "Hazard") -> "Hazard":
        return Hazard(self.nodes | other.nodes, self.edges | other.edges)

    def is_empty(self) -> bool:
        return not self.nodes and not self.edges


def fire_zone(G, origin: str, radius: float) -> Hazard:
    """Localised fire: every area on the *same floor* within ``radius`` metres of
    ``origin`` becomes unavailable."""
    o = G.nodes[origin]
    nodes = {
        n for n, d in G.nodes(data=True)
        if d["floor"] == o["floor"] and math.hypot(d["x"] - o["x"], d["y"] - o["y"]) <= radius
    }
    def distance_to_segment(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length2 = dx * dx + dy * dy
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length2)) if length2 else 0
        return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))

    edges = set()
    for u, v, d in G.edges(data=True):
        if G.nodes[u]["floor"] != o["floor"] or G.nodes[v]["floor"] != o["floor"]:
            continue
        points = d["points"]
        if any(distance_to_segment((o["x"], o["y"]), a, b) <= radius
               for a, b in zip(points, points[1:])):
            edges.add(frozenset((u, v)))
    return Hazard(nodes=nodes, edges=edges)
