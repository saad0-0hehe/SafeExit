"""Plain-language guidance for the public (no algorithm jargon)."""
from __future__ import annotations

from .building import floor_name

EMERGENCY_NUMBERS = [("🚑", "Rescue", "1122"), ("👮", "Police", "15"), ("🚒", "Fire", "16")]
SAFETY_REMINDERS = ["Do not use lifts", "Stay low if there is smoke", "Do not go back for belongings",
                    "Help others only if it is safe"]


def short_label(G, n) -> str:
    d = G.nodes[n]
    return d["label"] if d["kind"] == "exit" or " " not in d["label"] else d["label"].split(" ", 1)[1]


def steps(G, path, compact: bool = False) -> list[dict]:
    """Step cards: {'icon','title','detail','kind'} for each leg of the route.
    compact=True drops the first/last 'you are here / you are out' cards and uses short names."""
    if not path:
        return []
    lab = (lambda n: short_label(G, n)) if compact else (lambda n: G.nodes[n]["label"])
    out = [] if compact else [{"icon": "📍", "title": "You are here", "detail": lab(path[0]), "kind": "start"}]
    edges = [(u, v, G[u][v]) for u, v in zip(path, path[1:])]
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
            out.append({"icon": "🚶", "title": f"Walk to {lab(v)}", "detail": f"{total:.0f} m" if compact else f"about {total:.0f} m", "kind": "walk"})
            k = j
            continue
        if kind == "door":
            out.append({"icon": "🚪", "title": "Go through the door", "detail": f"into {lab(v)}", "kind": "door"})
        elif kind == "stairs":
            f0, f1, j = G.nodes[u]["floor"], G.nodes[v]["floor"], k + 1
            while j < len(edges) and edges[j][2]["kind"] == "stairs":
                f1 = G.nodes[edges[j][1]]["floor"]
                j += 1
            n = abs(f1 - f0)
            destination = "the ground floor" if f1 == 0 else floor_name(f1)
            out.append({"icon": "🪜", "title": f"Take the stairs {'down' if f1 < f0 else 'up'}",
                        "detail": f"{n} floor{'s' if n > 1 else ''} to {destination}", "kind": "stairs"})
            k = j
            continue
        else:
            out.append({"icon": "🟢", "title": "Leave the building", "detail": f"through the {lab(v)}", "kind": "exit"})
        k += 1
    if not compact:
        out.append({"icon": "✅", "title": "You are out", "detail": "Move away from the building and wait for instructions",
                    "kind": "done"})
    return out


def floor_steps(G, path, floor):
    """Show the current floor's directions through the first stair transition."""
    leg = []
    for node in path:
        if G.nodes[node]["floor"] == floor:
            leg.append(node)
        elif leg:
            leg.append(node)
            break
    return steps(G, leg, compact=True)


def spoken(G, path) -> str:
    parts = [f"{s['title']}. {s['detail']}." for s in steps(G, path)[1:]]
    return "Emergency exit directions. " + " ".join(parts)


def floors_on_route(G, path) -> list[int]:
    seq = []
    for n in path or []:
        f = G.nodes[n]["floor"]
        if not seq or seq[-1] != f:
            seq.append(f)
    return seq


def status_for(res, base, hazards_present: bool, step_free: bool):
    """-> (kind, headline, sub): kind is 'green' | 'yellow' | 'red'."""
    if not res.found:
        if step_free:
            return "red", "No stair-free route from here", "Ask someone nearby for help and call Rescue 1122."
        return "red", "No safe route from here", "Do not enter blocked areas. Call Rescue 1122 and give your exact location."
    if hazards_present and base.found and (res.path != base.path):
        return "yellow", "Rerouted", "The usual way out is blocked. Use this safer route."
    return "green", "Your route is clear", "Follow the steps below."
