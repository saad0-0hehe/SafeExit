"""Shared Streamlit state for the guide (home page) and the staff page."""
from __future__ import annotations

import uuid

import streamlit as st

from .building import build_office_building
from .floorplan import locate
from .hazards import Hazard, ekey, fire_zone
from .scenarios import SCENARIO_BY_KEY, applicable

S = st.session_state
PLAN, VIEW3D = "Floor plan", "3D view"
FIRE_SIZES = {"Small (5 m)": 5.0, "Medium (8 m)": 8.0, "Large (12 m)": 12.0}
DEFAULTS = dict(n_floors=4, n_bays=6, floor=0, start=None, blocked_nodes=[], blocked_edges=[], fire_on=False,
                fire_origin=None, fire_token=None, fire_size="Medium (8 m)", mode="place", route_on=False, view=PLAN,
                xray=True, large_text=False, step_free=False, details=False, nonce=0)


@st.cache_resource
def get_building(n_floors, n_bays):
    return build_office_building(n_floors, n_bays)


def init_state():
    if "initialized" in S and "floor" in S:
        for k, v in DEFAULTS.items():
            if k not in S:
                S[k] = list(v) if isinstance(v, list) else v
        return
    S.update({k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()})
    S.initialized = True
    q = st.query_params.get("loc")           # e.g. ?loc=L1_N2 from a QR code on a room door
    G = get_building(S.n_floors, S.n_bays)
    if q in G and G.nodes[q]["kind"] != "exit":
        S.start, S.floor, S.route_on = q, G.nodes[q]["floor"], True


def put(name, value):
    """Set a persistent setting and drop its widget copy so the widget re-reads it (widgets use 'w_<name>' keys)."""
    S[name] = value
    S.pop("w_" + name, None)


def sync(name):
    """on_change callback: copy a widget's value into the persistent setting (survives hidden widgets / other pages)."""
    S[name] = S["w_" + name]


def select_floor():
    if S.w_floor is None:
        S.w_floor = S.floor
    else:
        S.floor = S.w_floor


def reset_building():
    for k, v in DEFAULTS.items():
        if k not in ("n_floors", "n_bays", "large_text", "step_free", "xray"):
            put(k, list(v) if isinstance(v, list) else v)


def clear_hazards():
    S.blocked_nodes, S.blocked_edges, S.fire_on, S.fire_token, S.mode = [], [], False, None, "place"


def set_mode(mode):
    S.mode = mode
    if mode in ("block", "fire"):
        put("view", PLAN)


def find_route():
    if S.start:
        S.route_on, S.mode = True, "place"
        G = get_building(S.n_floors, S.n_bays)
        put("floor", G.nodes[S.start]["floor"])


def change_location():
    S.route_on, S.mode = False, "place"
    put("view", PLAN)


def apply_scenario(key):
    G = get_building(S.n_floors, S.n_bays)
    sc = SCENARIO_BY_KEY[key]
    if not applicable(G, sc):
        return False
    reset_building()
    S.start, S.route_on = sc.start, True
    put("floor", G.nodes[sc.start]["floor"])
    S.blocked_nodes = list(sc.blocked_nodes)
    S.blocked_edges = [ekey(u, v) for u, v in sc.blocked_edges]
    if sc.fire:
        S.fire_on, S.fire_origin = True, sc.fire[0]
        S.fire_token = uuid.uuid4().hex
        put("fire_size", min(FIRE_SIZES, key=lambda k: abs(FIRE_SIZES[k] - sc.fire[1])))
    return True


def current_hazard(G):
    """-> (Hazard from reports, fire tuple or None)."""
    hz = Hazard(nodes=set(S.blocked_nodes))
    for k in S.blocked_edges:
        hz.block_edge(*k.split("|"))
    fire = None
    if S.fire_on and S.fire_origin in G:
        fire = (S.fire_origin, FIRE_SIZES[S.fire_size])
        hz = hz.merged(fire_zone(G, *fire))
    return hz, fire


def no_stairs(G) -> Hazard:
    if not S.step_free:
        return Hazard()
    return Hazard(edges={frozenset(e) for e in G.edges if G[e[0]][e[1]]["kind"] == "stairs"})


def apply_tap(state, G, floor, x, y, path=None):
    """Handle a tap on the map. ``state`` is st.session_state (or any dict). Returns the tapped vertex or None."""
    node = locate(G, floor, x, y)
    if node is None:
        return None
    mode = state["mode"]
    if mode == "place":
        if state["route_on"] and path:
            for a, b in zip(path, path[1:]):
                if a == node and G.nodes[b]["floor"] != floor:
                    state["floor"] = G.nodes[b]["floor"]
                    break
            return node
        state["start"], state["route_on"] = node, False
    elif mode == "block":
        if node != state["start"]:
            lst = list(state["blocked_nodes"])
            lst.remove(node) if node in lst else lst.append(node)
            state["blocked_nodes"] = lst
    elif mode == "fire":
        state["fire_on"], state["fire_origin"], state["mode"] = True, node, "place"
        state["fire_token"] = uuid.uuid4().hex
    return node
