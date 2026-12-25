"""Building-wide analysis and algorithm experiments."""
from __future__ import annotations

import statistics
import time

from .algorithms import NO_HAZARD, astar, bfs, dijkstra, nearest_exit_map, path_metrics
from .building import build_office_building, floor_name, rooms
from .hazards import Hazard


def evacuation_table(G, hz: Hazard = NO_HAZARD, weight: str = "length") -> list[dict]:
    """Status and best route for every room, computed with ONE multi-source Dijkstra."""
    dist, prev, origin = nearest_exit_map(G, hz, weight)
    rows = []
    for n in rooms(G):
        d = G.nodes[n]
        row = {"Room": d["label"], "Floor": floor_name(d["floor"])}
        if hz.node_blocked(n):
            row.update(Status="In hazard zone", Exit="-", **{"Distance (m)": None, "Time (s)": None, "Steps": None})
        elif n not in dist:
            row.update(Status="TRAPPED - no route", Exit="-", **{"Distance (m)": None, "Time (s)": None, "Steps": None})
        else:
            path = [n]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            length, secs = path_metrics(G, path)
            row.update(Status="Route available", Exit=G.nodes[origin[n]]["label"],
                       **{"Distance (m)": round(length, 1), "Time (s)": round(secs, 1), "Steps": len(path) - 1})
        rows.append(row)
    return rows


def compare_all_rooms(G, hz: Hazard = NO_HAZARD, weight: str = "length", max_starts: int | None = None):
    """Run Dijkstra and A* from every (or a sample of) usable room; compare effort."""
    starts = [n for n in rooms(G) if not hz.node_blocked(n)]
    if max_starts and len(starts) > max_starts:
        step = len(starts) / max_starts
        starts = [starts[int(i * step)] for i in range(max_starts)]
    rows, mismatches = [], 0
    for s in starts:
        a, b = dijkstra(G, s, None, hz, weight), astar(G, s, None, hz, weight)
        if a.found != b.found or (a.found and abs(a.cost - b.cost) > 1e-9):
            mismatches += 1
        rows.append({"start": s, "dijkstra_expanded": a.expanded, "astar_expanded": b.expanded,
                     "dijkstra_ms": a.runtime_ms, "astar_ms": b.runtime_ms, "found": a.found})
    if not rows:
        return {"rooms": 0, "rows": [], "mismatches": 0}
    mean = lambda k: statistics.fmean(r[k] for r in rows)
    return {"rooms": len(rows), "rows": rows, "mismatches": mismatches,
            "dijkstra_expanded_avg": mean("dijkstra_expanded"), "astar_expanded_avg": mean("astar_expanded"),
            "dijkstra_ms_avg": mean("dijkstra_ms"), "astar_ms_avg": mean("astar_ms")}


def benchmark(sizes=((2, 4), (3, 4), (4, 6), (6, 8), (8, 12), (10, 16)), weight="length", repeats=3, max_starts=30):
    """Scalability experiment on synthetic buildings of growing size."""
    out = []
    for floors, bays in sizes:
        G = build_office_building(floors, bays)
        starts = [n for n in rooms(G)]
        step = max(1, len(starts) // max_starts)
        starts = starts[::step]
        row = {"floors": floors, "bays": bays, "V": G.number_of_nodes(), "E": G.number_of_edges()}
        for name, fn in (("BFS", bfs), ("Dijkstra", dijkstra), ("A*", astar)):
            best_t, exp = float("inf"), 0
            for _ in range(repeats):
                t0 = time.perf_counter()
                results = [fn(G, s, None, NO_HAZARD, weight) for s in starts]
                best_t = min(best_t, (time.perf_counter() - t0) * 1000 / len(starts))
            exp = statistics.fmean(r.expanded for r in results)
            row[f"{name} ms"] = best_t
            row[f"{name} expanded"] = exp
        out.append(row)
    return out
