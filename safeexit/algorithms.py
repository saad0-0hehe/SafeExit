"""Graph algorithms for evacuation planning (all implemented from scratch).

All route finders share the signature  f(G, start, goals=None, hz=NO_HAZARD, weight="length")
and return a :class:`SearchResult`.  ``goals=None`` means "any available exit".

    BFS       O(V + E)             fewest hops (ignores weights)
    DFS       O(V + E)             reachability / connected regions
    Dijkstra  O((V + E) log V)     min total length or time, binary min-heap
    A*        O((V + E) log V)     same optimum, guided by an admissible heuristic
"""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, field

from .building import MAX_SPEED, STAIR_LENGTH, floor_name
from .hazards import Hazard
from .heap import MinHeap

INF = math.inf
NO_HAZARD = Hazard()


@dataclass
class SearchResult:
    algorithm: str
    found: bool
    path: list = field(default_factory=list)
    cost: float = INF            # objective value (metres, seconds or hops)
    exit: str | None = None
    expanded: int = 0            # vertices removed from the frontier
    order: list = field(default_factory=list)   # expansion order (for visualisation)
    runtime_ms: float = 0.0
    length: float = INF          # metres along the path
    time: float = INF            # seconds along the path
    hops: int = 0
    reason: str = ""


# ----------------------------------------------------------------- helpers
def neighbors(G, u, hz: Hazard = NO_HAZARD):
    """Adjacent (vertex, edge-attrs) pairs that are not blocked by the hazard."""
    for v, d in G.adj[u].items():
        if hz.node_blocked(v) or hz.edge_blocked(u, v):
            continue
        yield v, d


def _w(attrs, weight: str) -> float:
    return 1.0 if weight == "hops" else attrs[weight]


def available_exits(G, hz: Hazard = NO_HAZARD) -> list[str]:
    return [n for n, d in G.nodes(data=True) if d["kind"] == "exit" and not hz.node_blocked(n)]


def path_metrics(G, path) -> tuple[float, float]:
    length = secs = 0.0
    for u, v in zip(path, path[1:]):
        d = G[u][v]
        length += d["length"]
        secs += d["time"]
    return length, secs


def reconstruct(prev: dict, start, end) -> list:
    path = [end]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()
    return path


def _prepare(G, start, goals, hz):
    goal_set = {g for g in (available_exits(G, hz) if goals is None else goals) if not hz.node_blocked(g)}
    reason = ""
    if start not in G:
        reason = "Unknown start location."
    elif hz.node_blocked(start):
        reason = "The starting location is inside the hazard zone."
    elif not goal_set:
        reason = "No emergency exit is available."
    return goal_set, reason


def _fail(name, reason, t0, order=()):
    return SearchResult(name, False, reason=reason, expanded=len(order), order=list(order),
                        runtime_ms=(time.perf_counter() - t0) * 1000)


def _success(name, G, prev, start, end, cost, order, t0):
    path = reconstruct(prev, start, end)
    length, secs = path_metrics(G, path)
    return SearchResult(name, True, path, cost, end, len(order), list(order),
                        (time.perf_counter() - t0) * 1000, length, secs, len(path) - 1)


def _no_route(name, t0, order):
    return _fail(name, "No available exit is reachable from here - area is cut off.", t0, order)


# ----------------------------------------------------------------- BFS
def bfs(G, start, goals=None, hz: Hazard = NO_HAZARD, weight: str = "hops") -> SearchResult:
    """Breadth-first search: route with the fewest edges to the nearest exit."""
    t0 = time.perf_counter()
    goal_set, reason = _prepare(G, start, goals, hz)
    if reason:
        return _fail("BFS", reason, t0)
    prev, seen, order = {}, {start}, []
    q = deque([start])
    while q:
        u = q.popleft()
        order.append(u)
        if u in goal_set:
            return _success("BFS", G, prev, start, u, len(reconstruct(prev, start, u)) - 1, order, t0)
        for v, _ in neighbors(G, u, hz):
            if v not in seen:
                seen.add(v)
                prev[v] = u
                q.append(v)
    return _no_route("BFS", t0, order)


# ----------------------------------------------------------------- Dijkstra
def dijkstra(G, start, goals=None, hz: Hazard = NO_HAZARD, weight: str = "length") -> SearchResult:
    """Dijkstra with a binary min-heap; stops when the first (nearest) exit is settled."""
    t0 = time.perf_counter()
    goal_set, reason = _prepare(G, start, goals, hz)
    if reason:
        return _fail("Dijkstra", reason, t0)
    dist, prev, done, order = {start: 0.0}, {}, set(), []
    pq = MinHeap()
    pq.push(0.0, start)
    while pq:
        d, u = pq.pop()
        if u in done:                      # stale heap entry (lazy deletion)
            continue
        done.add(u)
        order.append(u)
        if u in goal_set:
            return _success("Dijkstra", G, prev, start, u, d, order, t0)
        for v, attrs in neighbors(G, u, hz):
            nd = d + _w(attrs, weight)
            if nd < dist.get(v, INF):
                dist[v] = nd
                prev[v] = u
                pq.push(nd, v)
    return _no_route("Dijkstra", t0, order)


def dijkstra_all(G, start, hz: Hazard = NO_HAZARD, weight: str = "length"):
    """Single-source shortest paths to every reachable vertex -> (dist, prev)."""
    if start not in G or hz.node_blocked(start):
        return {}, {}
    dist, prev, done = {start: 0.0}, {}, set()
    pq = MinHeap()
    pq.push(0.0, start)
    while pq:
        d, u = pq.pop()
        if u in done:
            continue
        done.add(u)
        for v, attrs in neighbors(G, u, hz):
            nd = d + _w(attrs, weight)
            if nd < dist.get(v, INF):
                dist[v] = nd
                prev[v] = u
                pq.push(nd, v)
    return dist, prev


def nearest_exit_map(G, hz: Hazard = NO_HAZARD, weight: str = "length"):
    """Multi-source Dijkstra started from all available exits at once.

    One run gives every vertex its distance to the nearest exit, so the whole
    building can be analysed in O((V+E) log V) instead of V separate searches.
    Returns (dist, prev, origin); following ``prev`` from a vertex leads to its exit.
    """
    dist, prev, origin, done = {}, {}, {}, set()
    pq = MinHeap()
    for e in available_exits(G, hz):
        dist[e], origin[e] = 0.0, e
        pq.push(0.0, e)
    while pq:
        d, u = pq.pop()
        if u in done:
            continue
        done.add(u)
        for v, attrs in neighbors(G, u, hz):
            nd = d + _w(attrs, weight)
            if nd < dist.get(v, INF):
                dist[v], prev[v], origin[v] = nd, u, origin[u]
                pq.push(nd, v)
    return dist, prev, origin


# ----------------------------------------------------------------- A*
def make_heuristic(G, goal_set, weight: str):
    """Admissible and consistent heuristic.

    Straight-line distance in the floor plan plus one stair flight per floor still to
    descend/ascend.  Every edge is at least as long as the straight-line gap between its
    ends, and every stair edge is exactly STAIR_LENGTH, so h never overestimates.  For
    time we divide by the fastest walking speed.
    """
    if weight == "hops":
        return lambda n: 0.0
    scale = 1.0 if weight == "length" else 1.0 / MAX_SPEED
    targets = [(G.nodes[g]["x"], G.nodes[g]["y"], G.nodes[g]["floor"]) for g in goal_set]

    def h(n):
        d = G.nodes[n]
        return scale * min(math.hypot(d["x"] - x, d["y"] - y) + STAIR_LENGTH * abs(d["floor"] - f)
                           for x, y, f in targets)
    return h


def astar(G, start, goals=None, hz: Hazard = NO_HAZARD, weight: str = "length") -> SearchResult:
    """A* search toward the nearest exit (heuristic = min over all available exits)."""
    t0 = time.perf_counter()
    goal_set, reason = _prepare(G, start, goals, hz)
    if reason:
        return _fail("A*", reason, t0)
    h = make_heuristic(G, goal_set, weight)
    g, prev, closed, order = {start: 0.0}, {}, set(), []
    pq = MinHeap()
    pq.push(h(start), start)
    while pq:
        _, u = pq.pop()
        if u in closed:
            continue
        closed.add(u)
        order.append(u)
        if u in goal_set:
            return _success("A*", G, prev, start, u, g[u], order, t0)
        for v, attrs in neighbors(G, u, hz):
            ng = g[u] + _w(attrs, weight)
            if ng < g.get(v, INF):
                g[v] = ng
                prev[v] = u
                pq.push(ng + h(v), v)
    return _no_route("A*", t0, order)


ALGORITHMS = {"Dijkstra": dijkstra, "A*": astar, "BFS": bfs}


# ----------------------------------------------------------------- DFS / BFS reachability
def reachable_dfs(G, start, hz: Hazard = NO_HAZARD) -> set:
    """Iterative depth-first search: every area still reachable from ``start``."""
    if start not in G or hz.node_blocked(start):
        return set()
    seen, stack = {start}, [start]
    while stack:
        u = stack.pop()
        for v, _ in neighbors(G, u, hz):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return seen


def reachable_bfs(G, start, hz: Hazard = NO_HAZARD) -> set:
    if start not in G or hz.node_blocked(start):
        return set()
    seen, q = {start}, deque([start])
    while q:
        u = q.popleft()
        for v, _ in neighbors(G, u, hz):
            if v not in seen:
                seen.add(v)
                q.append(v)
    return seen


def regions(G, hz: Hazard = NO_HAZARD) -> list[set]:
    """Connected regions of the still-usable building (DFS from every unvisited area)."""
    seen, out = set(), []
    for n in G.nodes:
        if n in seen or hz.node_blocked(n):
            continue
        comp = reachable_dfs(G, n, hz)
        seen |= comp
        out.append(comp)
    return out


# ----------------------------------------------------------------- user-facing helpers
def ranked_exit_routes(G, start, hz: Hazard = NO_HAZARD, weight: str = "length") -> list[dict]:
    """Route to *every* exit (not only the nearest), best first."""
    dist, prev = dijkstra_all(G, start, hz, weight)
    rows = []
    for e in sorted(n for n, d in G.nodes(data=True) if d["kind"] == "exit"):
        row = {"exit": e, "label": G.nodes[e]["label"]}
        if hz.node_blocked(e):
            row.update(status="Blocked (hazard)")
        elif e not in dist:
            row.update(status="Unreachable")
        else:
            path = reconstruct(prev, start, e)
            length, secs = path_metrics(G, path)
            row.update(status="Reachable", cost=dist[e], length=length, time=secs, path=path,
                       hops=len(path) - 1)
        rows.append(row)
    rows.sort(key=lambda r: (r["status"] != "Reachable", r.get("cost", INF)))
    return rows


def directions(G, path) -> list[str]:
    """Plain-language step-by-step instructions for a route."""
    if len(path) < 2:
        return []
    lab = lambda n: G.nodes[n]["label"]
    edges = [(u, v, G[u][v]) for u, v in zip(path, path[1:])]
    steps = [f"Start at **{lab(path[0])}**."]
    k = 0
    while k < len(edges):
        u, v, d = edges[k]
        kind = d["kind"]
        if kind == "corridor":
            total, j = d["length"], k + 1
            while j < len(edges) and edges[j][2]["kind"] == "corridor":
                total += edges[j][2]["length"]
                v = edges[j][1]
                j += 1
            steps.append(f"Walk about {total:.0f} m from {lab(u)} to **{lab(v)}**.")
            k = j
            continue
        if kind == "door":
            steps.append(f"Go through the door from {lab(u)} into **{lab(v)}**.")
        elif kind == "stairs":
            fu, fv = G.nodes[u]["floor"], G.nodes[v]["floor"]
            steps.append(f"Take the stairs {'down' if fv < fu else 'up'} from {floor_name(fu)} "
                         f"to **{floor_name(fv)}** ({lab(v)}).")
        else:
            steps.append(f"Leave the building through the **{lab(v)}**.")
        k += 1
    return steps
