"""Office geometry and weighted evacuation graph."""
from __future__ import annotations

import math

import networkx as nx

from .layout import DEPTH, OUTLINE, floor_spaces

SPEEDS = {"corridor": 1.4, "door": 1.2, "stairs": 0.7, "exit": 1.2}
MAX_SPEED = max(SPEEDS.values())
STAIR_LENGTH = 9.0


def floor_prefix(f):
    return "G" if f == 0 else f"L{f}"


def floor_name(f):
    return "Ground floor" if f == 0 else f"Floor {f}"


def build_office_building(n_floors=4, n_bays=6, bay=10.0):
    if n_floors < 1 or n_bays < 2 or bay <= 0:
        raise ValueError("need at least 1 floor, 2 sections and a positive scale")
    scale = bay / 10
    spaces = floor_spaces(n_bays, scale)
    G = nx.Graph(n_floors=n_floors, n_bays=n_bays, width=60 * scale,
                 depth=DEPTH * scale, spaces=spaces, scale=scale,
                 outline=[(x * scale, y * scale) for x, y in OUTLINE],
                 elevators=[{"floor": f, "x": 45.5 * scale, "y": 12 * scale}
                            for f in range(n_floors)])
    by_key = {s["key"]: s for s in spaces}
    names = ("Reception", "Meeting room", "Design studio", "Records", "Training room",
             "Operations", "Office", "Workshop", "Meeting suite", "Archive")
    south_names = ("Library", "Conference room", "Lab", "Break room", "Store",
                   "Project room", "Office", "Workshop", "Archive", "Studio")
    labels = {"STA": "Stair A", "STB": "Stair B", "STC": "Stair C",
              "WEST": "West office", "WS": "West store", "EAST": "East office",
              "WJ": "West passage", "J": "Entrance passage", "E": "East hall",
              "EU": "Upper east passage", "ED": "East stair passage",
              "ES": "South exit passage", "VEST": "East vestibule"}

    def node_id(f, key):
        return f"{floor_prefix(f)}_{key}"

    def edge(u, v, kind="corridor", via=(), portal=None, length=None):
        points = [(G.nodes[u]["x"], G.nodes[u]["y"])]
        points += [(x * scale, y * scale) for x, y in via]
        points.append((G.nodes[v]["x"], G.nodes[v]["y"]))
        if length is None:
            length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        G.add_edge(u, v, kind=kind, length=length, time=length / SPEEDS[kind],
                   from_node=u, points=points, portal=(
                       (portal[0] * scale, portal[1] * scale, portal[2]) if portal else None))

    for f in range(n_floors):
        p = floor_prefix(f)
        for s in spaces:
            key = s["key"]
            x, y = s["point"]
            if key.startswith("N") and key[1:].isdigit():
                label = names[int(key[1:]) % len(names)]
            elif key.startswith("S") and key[1:].isdigit():
                label = south_names[int(key[1:]) % len(south_names)]
            elif key.startswith("H") and key[1:].isdigit():
                label = f"Main hall {int(key[1:]) + 1}"
            else:
                label = labels[key]
            G.add_node(node_id(f, key), floor=f, x=x, y=y, kind=s["kind"],
                       label=f"{p} {label}")
        n = lambda key: node_id(f, key)
        for i in range(1, n_bays):
            edge(n(f"H{i-1}"), n(f"H{i}"))
        front = (n_bays + 1) // 2 if n_bays >= 4 else n_bays
        rear = n_bays - front
        for side, doorway, interior in (("N", 24.7, 32.5), ("S", 17.3, 8.5)):
            for i in range(front):
                room = n(f"{side}{i}")
                x = G.nodes[room]["x"] / scale
                nearest = min(range(n_bays), key=lambda j: abs(G.nodes[n(f"H{j}")]["x"] / scale - x))
                edge(room, n(f"H{nearest}"), "door", via=((x, 21),), portal=(x, doorway, "h"))
                if i < rear:
                    edge(n(f"{side}{front+i}"), room, "door", portal=(x, interior, "h"))
            # Connecting doors between the front offices provide alternate routes.
            for i in range(0, front - 1, 2):
                u, v = n(f"{side}{i}"), n(f"{side}{i+1}")
                ux, vx = G.nodes[u]["x"] / scale, G.nodes[v]["x"] / scale
                boundary = by_key[f"{side}{i}"]["box"][2] / scale
                door_y = 29 if side == "N" else 13
                edge(u, v, "door", via=((ux, door_y), (vx, door_y)),
                     portal=(boundary, door_y, "v"))
        edge(n("WEST"), n("N0"), "door", via=((13.5, 28.85),),
             portal=(13.5, 28.85, "v"))
        edge(n("WEST"), n("WJ"), "door", via=((5, 28.85),), portal=(5, 28.85, "v"))
        edge(n("WS"), n("J"), "door", via=((6, 11.4), (9.5, 11.4)), portal=(6, 11.4, "v"))
        edge(n("STA"), n("WJ"), "door", via=((2.5, 36.5),), portal=(2.5, 33, "h"))
        edge(n("WJ"), n("H0"), via=((2.5, 21),))
        edge(n("J"), n("H0"), via=((9.5, 21),))
        edge(n(f"H{n_bays-1}"), n("E"))
        edge(n("E"), n("EU"))
        edge(n("E"), n("ED"), via=((51, 12.5),))
        edge(n("ED"), n("ES"), via=((51, 8), (48.5, 8)))
        edge(n("EAST"), n("EU"), "door", via=((53, 25),), portal=(53, 25, "v"))
        edge(n("STC"), n("EU"), "door", via=((51.5, 29),), portal=(51.5, 29, "h"))
        edge(n("STB"), n("ED"), "door", via=((53, 12.5),), portal=(53, 12.5, "v"))
        edge(n("STB"), n("VEST"), via=((56.5, 4),), portal=(56.5, 4, "h"))
        if f:
            for stair in ("STA", "STB", "STC"):
                edge(n(stair), node_id(f-1, stair), "stairs", length=STAIR_LENGTH)

    def exit_node(key, x, y, label):
        G.add_node(key, floor=0, x=x * scale, y=y * scale, kind="exit", label=label)

    exit_node("EXIT_MAIN", 9.5, 4.7, "Main entrance")
    exit_node("EXIT_W", 2.5, 40.7, "West emergency exit")
    exit_node("EXIT_REAR", 54.7, 34, "East upper emergency exit")
    exit_node("EXIT_E", 56.5, -0.7, "East emergency exit")
    exit_node("EXIT_S", 48.5, -0.7, "South emergency exit")
    edge("G_J", "EXIT_MAIN", "exit", via=((9.5, 5.5),), portal=(9.5, 5.5, "h"))
    edge("G_STA", "EXIT_W", "exit", via=((2.5, 36.5),), portal=(2.5, 40, "h"))
    edge("G_STC", "EXIT_REAR", "exit", portal=(54, 34, "v"))
    edge("G_VEST", "EXIT_E", "exit", via=((56.5, 0),), portal=(56.5, 0, "h"))
    edge("G_ES", "EXIT_S", "exit", via=((48.5, 0),), portal=(48.5, 0, "h"))
    return G


def exits(G):
    return [n for n, d in G.nodes(data=True) if d["kind"] == "exit"]


def rooms(G):
    return [n for n, d in G.nodes(data=True) if d["kind"] == "room"]
