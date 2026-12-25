"""Demonstration scenarios for the office wings and passages."""
from __future__ import annotations

from dataclasses import dataclass

from .hazards import Hazard, fire_zone


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    description: str
    start: str
    blocked_nodes: tuple = ()
    blocked_edges: tuple = ()          # tuples (u, v)
    fire: tuple | None = None          # (origin, radius_m)


SCENARIOS = [
    Scenario("normal", "1 · Normal evacuation",
             "An occupant in a ground-floor meeting room uses the closest available exit. No hazards.",
             start="G_N1"),
    Scenario("blocked", "2 · Blocked corridor",
             "The upper east passage is blocked on the ground floor. An occupant in the south offices "
             "must find another way to an exit.",
             start="G_S5", blocked_edges=(("G_E", "G_EU"),)),
    Scenario("fire", "3 · Localised fire",
             "A fire near the west passage blocks the west stair route. An occupant in a meeting room "
             "must use another stair core.",
             start="L1_N0", fire=("L1_WJ", 12.0)),
    Scenario("multifloor", "4 · Multi-floor evacuation",
             "An occupant on Floor 2 must reach the ground floor. The west and upper east stair cores "
             "are blocked on Floor 1, leaving Stair B as the safe route.",
             start="L2_N0", blocked_nodes=("L1_STA", "L1_STC")),
    Scenario("trapped", "5 · Cut-off wing (reachability)",
             "The west store on Floor 2 is cut off when its only entrance passage is blocked. "
             "BFS and DFS show which areas have no safe route.",
             start="L2_WS", blocked_nodes=("L2_J",)),
]
SCENARIO_BY_KEY = {s.key: s for s in SCENARIOS}


def applicable(G, sc: Scenario) -> bool:
    ids = {sc.start, *sc.blocked_nodes, *(n for e in sc.blocked_edges for n in e)}
    if sc.fire:
        ids.add(sc.fire[0])
    return all(i in G for i in ids) and all(G.has_edge(u, v) for u, v in sc.blocked_edges)


def scenario_hazard(G, sc: Scenario) -> Hazard:
    hz = Hazard(nodes=set(sc.blocked_nodes))
    for u, v in sc.blocked_edges:
        hz.block_edge(u, v)
    if sc.fire:
        hz = hz.merged(fire_zone(G, *sc.fire))
    return hz
