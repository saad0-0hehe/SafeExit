"""Floor-plan evacuation map with architectural openings, hazards and route guidance."""
from __future__ import annotations

import math
import textwrap

import plotly.graph_objects as go

from .building import floor_name
from .floorplan import door_gaps, rects_for_floor, stair_stripes, tap_points, windows
from .hazards import Hazard
from .viz import _add_play

WALL, ROOM, CORR, STAIR, LOBBY, UTIL = "#162B36", "#E7ECE9", "#FFFFFF", "#D9E2E2", "#E7EDF0", "#DADDE1"
ROOM_WALL, CORR_LINE, STAIR_WALL = "#1E293B", "#CCD5DE", "#33475A"
RED, GREEN, AMBER, BLUE, CYAN = "#C8102E", "#00843D", "#FFCD00", "#0B5CAB", "#A6BAC8"
FILL = {"room": ROOM, "corridor": CORR, "stair": STAIR, "lobby": LOBBY, "utility": UTIL}
MUSTER_OFFSET = {"EXIT_W": (0, 3), "EXIT_E": (0, -4), "EXIT_MAIN": (0, -4),
                 "EXIT_REAR": (5, 0), "EXIT_S": (0, -4)}
SIGN = {"EXIT_W": ("WEST EXIT", 0, 1.8), "EXIT_E": ("EAST EXIT", 0, -2),
        "EXIT_MAIN": ("MAIN EXIT", 0, -2), "EXIT_REAR": ("UPPER EAST EXIT", 3, 0),
        "EXIT_S": ("SOUTH EXIT", 0, -2)}


def edge_path(G, u, v):
    """Follow the same passage bends and door openings used to measure the edge."""
    edge = G[u][v]
    points = edge["points"]
    return list(points if edge["from_node"] == u else reversed(points))


def muster_point(G, exit_node):
    d = G.nodes[exit_node]
    dx, dy = MUSTER_OFFSET.get(exit_node, (0, -5))
    scale = G.graph["scale"]
    return d["x"] + dx * scale, d["y"] + dy * scale


def route_segments(G, path, floor):
    """Drawn polylines of the route on one floor (plus the walk to the muster point after the exit)."""
    segs, cur = [], []
    for a, b in zip(path or [], (path or [])[1:]):
        if G.nodes[a]["floor"] == floor == G.nodes[b]["floor"]:
            pts = edge_path(G, a, b)
            cur = cur + pts[1:] if cur else list(pts)
        elif cur:
            segs.append(cur)
            cur = []
    if cur:
        segs.append(cur)
    if path and G.nodes[path[-1]]["kind"] == "exit" and G.nodes[path[-1]]["floor"] == floor and segs:
        segs[-1].append(muster_point(G, path[-1]))
    return segs


def _sample(points, step=0.7):
    out = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        out += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
    return out + [points[-1]]


def _line(x0, y0, x1, y1, color, width, dash=None):
    return dict(type="line", x0=x0, y0=y0, x1=x1, y1=y1, layer="below", line=dict(color=color, width=width, dash=dash))


def _rect(r, fill, line, width, dash=None):
    return dict(type="rect", x0=r.x0, y0=r.y0, x1=r.x1, y1=r.y1, layer="below", fillcolor=fill,
                line=dict(color=line, width=width, dash=dash))


def _blocked_stripes(rect, scale):
    """Clip diagonal hatching to the blocked area."""
    width, height = rect.x1 - rect.x0, rect.y1 - rect.y0
    offset = -height + scale
    while offset < width:
        low, high = max(0, -offset), min(height, width - offset)
        yield _line(rect.x0 + offset + low, rect.y0 + low,
                    rect.x0 + offset + high, rect.y0 + high, "rgba(177,24,45,.55)", 1.5)
        offset += scale


def plan_figure(G, floor: int, hz: Hazard, start=None, path=None, fire=None, height: int = 470,
                animate: bool = True, tap: bool = True, details: bool = False) -> go.Figure:
    W = G.graph["width"]
    depth = G.graph["depth"]
    scale = G.graph["scale"]
    rects = rects_for_floor(G, floor)
    shapes, notes = [], []
    route = set(path or ())
    active_stairs = {a: G.nodes[b]["floor"] for a, b in zip(path or [], (path or [])[1:])
                     if G.nodes[a]["floor"] == floor and G.nodes[b]["floor"] != floor}
    for r in rects:
        if r.kind == "corridor":
            shapes.append(_rect(r, CORR, CORR_LINE, 1.2, "dot"))
        elif r.kind == "stair":
            fill = "#D4F5E4" if r.node in active_stairs else STAIR
            shapes.append(_rect(r, fill, STAIR_WALL, 2.5))
        else:
            fill = "#DCEBFF" if r.node == start else FILL[r.kind]
            shapes.append(_rect(r, fill, ROOM_WALL, 2.3))
    outline = G.graph["outline"]
    outline_path = "M " + " L ".join(f"{x},{y}" for x, y in outline) + " Z"
    shapes.append(dict(type="path", path=outline_path, layer="below", line=dict(color=WALL, width=4),
                       fillcolor="rgba(0,0,0,0)"))
    # Lifts are landmarks only. They have no edges in the evacuation graph.
    for lift in G.graph.get("elevators", []):
        if lift["floor"] == floor:
            x, y = lift["x"], lift["y"]
            shapes.append(dict(type="rect", x0=x - 1.45, y0=y - 1.4, x1=x + 1.45, y1=y + 1.4,
                               layer="above", fillcolor="#F2F2F2", line=dict(color=WALL, width=2)))
            notes.append(dict(x=x, y=y, text="Lift", showarrow=False, font=dict(size=10, color=WALL)))
    if details:
        for x, y, label in ((4, 22, "EXT"), (17, 23.5, "EXT"), (34, 23.5, "EXT"),
                            (51.5, 15.5, "EXT"), (10, 20, "ALARM"), (40, 23, "SMOKE")):
            notes.append(dict(x=x * scale, y=y * scale, text=label, showarrow=False,
                              font=dict(size=11, color="white"), bgcolor=RED if label != "SMOKE" else "#4B5965",
                              bordercolor="white", borderwidth=1, borderpad=3))
    by_node = {r.node: r for r in rects if r.node}
    for n in hz.nodes:
        r = by_node.get(n)
        if r:
            shapes.append(_rect(r, "#FCE1E4", RED, 2))
            shapes.extend(_blocked_stripes(r, scale))
            if not fire or n != fire[0]:
                notes.append(dict(x=r.cx, y=r.cy, text="<b>Blocked</b>", font=dict(size=11, color="white"),
                                  bgcolor=RED, borderpad=3, showarrow=False))
    for u, v in hz.edges:
        if u not in G or v not in G or G.nodes[u]["floor"] != floor or G.nodes[v]["floor"] != floor:
            continue
        if u in hz.nodes or v in hz.nodes:
            continue
        points = edge_path(G, u, v)
        shapes += [_line(*a, *b, RED, 4, "dash") for a, b in zip(points, points[1:]) if a != b]
        if not fire or fire[0] not in G or G.nodes[fire[0]]["floor"] != floor:
            x, y = points[len(points) // 2]
            notes.append(dict(x=x, y=y + scale, text="Blocked", font=dict(size=11, color="white"),
                              bgcolor=RED, borderpad=2, showarrow=False))
    if fire and fire[0] in G and G.nodes[fire[0]]["floor"] == floor:
        o, rad = G.nodes[fire[0]], fire[1]
        shapes.append(dict(type="circle", x0=o["x"] - rad, y0=o["y"] - rad, x1=o["x"] + rad, y1=o["y"] + rad,
                           layer="below", fillcolor="rgba(255,87,34,0.16)", line=dict(color=RED, width=2, dash="dot")))
        notes.append(dict(x=o["x"], y=o["y"], text="<b>FIRE</b>", font=dict(size=13, color="white"), bgcolor=RED,
                          borderpad=4, showarrow=False))
    shapes += [_line(*g, CORR, 7) for g in door_gaps(G, floor, rects)]
    for u, v, edge in G.edges(data=True):
        if edge["kind"] != "door" or G.nodes[u]["floor"] != floor or G.nodes[v]["floor"] != floor:
            continue
        x, y, orientation = edge["portal"]
        a = 1.05 * scale
        if orientation == "h":
            door_path = f"M {x-a},{y} Q {x-a},{y+a} {x+a},{y}"
        else:
            door_path = f"M {x},{y-a} Q {x+a},{y-a} {x},{y+a}"
        shapes.append(dict(type="path", path=door_path, layer="below", line=dict(color="#64748B", width=1.3)))
    shapes += [_line(*w, CYAN, 6) for w in windows(G, rects)]
    shapes += [_line(*s, "#9BAAB8", 1.2) for s in stair_stripes(rects)]
    for r in rects:
        if not r.label or r.node in hz.nodes or r.node in active_stairs:
            continue
        if path and not details and r.node not in route and r.kind != "stair":
            continue
        width = max(5, int((r.x1 - r.x0) / scale * 1.12))
        label = "<br>".join(textwrap.wrap(r.label, width=width, break_long_words=False))
        if r.node in route:
            label = f"<b>{label}</b>"
        notes.append(dict(x=r.cx, y=r.cy, text=label, font=dict(size=12 if r.node in route else 11, color="#24364A"),
                          showarrow=False, bgcolor="rgba(255,255,255,0.92)" if r.kind == "stair" else None,
                          yshift=20 if r.node in route and r.kind == "room" else 0))
    for n, d in G.nodes(data=True):
        if d["kind"] == "exit" and d["floor"] == floor:
            text, ox, oy = SIGN.get(n, ("EXIT", 0, 0))
            blocked = hz.node_blocked(n)
            selected = n in route
            if path and not selected and not blocked and not details:
                text = "EXIT"
            notes.append(dict(x=d["x"] + ox, y=d["y"] + oy, text="<b>" + ("CLOSED" if blocked else text) + "</b>",
                              font=dict(size=12 if selected else 10, color="white"),
                              bgcolor=RED if blocked else GREEN if selected or not path else "#567565",
                              xanchor="left" if n == "EXIT_REAR" else "center", borderpad=4, showarrow=False))
    segs = route_segments(G, path, floor)
    fig = go.Figure()
    if segs:
        xs, ys = [], []
        for sgm in segs:
            xs += [p[0] for p in sgm] + [None]
            ys += [p[1] for p in sgm] + [None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", hoverinfo="skip", line=dict(color="white", width=12)))
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", hoverinfo="skip", line=dict(color=GREEN, width=6, dash="14px,5px")))
        for sgm in segs:
            for (x0, y0), (x1, y1) in zip(sgm, sgm[1:]):
                if math.hypot(x1 - x0, y1 - y0) < 4:
                    continue
                notes.append(dict(x=x0 + (x1 - x0) * 0.67, y=y0 + (y1 - y0) * 0.67,
                                  ax=x0 + (x1 - x0) * 0.28, ay=y0 + (y1 - y0) * 0.28,
                                  xref="x", yref="y", axref="x", ayref="y", text="", showarrow=True,
                                  arrowhead=2, arrowsize=1.1, arrowwidth=2, arrowcolor=GREEN))
        if G.nodes[path[-1]]["kind"] == "exit" and G.nodes[path[-1]]["floor"] == floor:
            mx, my = muster_point(G, path[-1])
            west = path[-1] == "EXIT_W"
            notes.append(dict(x=mx, y=my, text="<b>Muster point</b>", font=dict(size=11, color="white"),
                              bgcolor=GREEN, borderpad=4, showarrow=west, ax=76 if west else 0, ay=0,
                              arrowhead=2, arrowcolor=GREEN, yanchor="top" if my < 0 else "bottom"))
    for stair, target in active_stairs.items():
        d = G.nodes[stair]
        label = d["label"].split(" ", 1)[1]
        notes.append(dict(x=d["x"], y=d["y"], ax=-78 if d["x"] > W / 2 else 78, ay=-22,
                          showarrow=True, arrowhead=2, arrowwidth=2, arrowcolor=GREEN,
                          text=f"<b>{label} → {floor_name(target)}</b>",
                          font=dict(size=12, color="white"), bgcolor=GREEN, borderpad=5))
    if start in G and G.nodes[start]["floor"] == floor:
        d = G.nodes[start]
        fig.add_trace(go.Scatter(x=[d["x"]], y=[d["y"]], mode="markers", hoverinfo="none", showlegend=False,
                                 marker=dict(size=36, color="rgba(11,92,171,0.22)")))
        fig.add_trace(go.Scatter(x=[d["x"]], y=[d["y"]], mode="markers", hoverinfo="none", showlegend=False,
                                 marker=dict(size=17, color=BLUE, line=dict(width=3, color="white"))))
        notes.append(dict(x=d["x"], y=d["y"], yshift=-13, text="<b>You are here</b>", font=dict(size=11, color="white"),
                          bgcolor=BLUE, borderpad=3, showarrow=False, yanchor="top"))
    if tap:
        tx, ty, names = tap_points(G, floor, labels=True)
        fig.add_trace(go.Scatter(x=tx, y=ty, mode="markers", name="tap", hoverinfo="text", hovertext=names,
                                 showlegend=False, marker=dict(size=18, color="rgba(0,0,0,0)", opacity=0),
                                 selected=dict(marker=dict(opacity=0)), unselected=dict(marker=dict(opacity=0))))
    pts = [p for sgm in segs for p in _sample(sgm)] if animate else []
    if len(pts) > 2:
        idx = len(fig.data)
        fig.add_trace(go.Scatter(x=[pts[0][0]], y=[pts[0][1]], mode="markers", hoverinfo="none", showlegend=False,
                                 marker=dict(size=13, color=WALL, opacity=0, line=dict(width=3, color="white"))))
        _add_play(fig, [go.Frame(data=[go.Scatter(x=[x], y=[y], marker=dict(opacity=1))], traces=[idx], name=str(i)) for i, (x, y) in enumerate(pts)],
                  redraw=False, y=1.08)
    fig.update_layout(
        height=height, margin=dict(l=6, r=6, t=48, b=6, autoexpand=False), shapes=shapes, annotations=notes, showlegend=False,
        xaxis=dict(range=[-5 * scale, W + 10 * scale], visible=False, fixedrange=True, constrain="domain"),
        yaxis=dict(range=[-10 * scale, depth + 5 * scale], visible=False, scaleanchor="x", fixedrange=True, constrain="domain"),
        font=dict(family="Inter, Segoe UI, Arial, sans-serif"),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", clickmode="event+select", dragmode=False, hovermode="closest",
        title=dict(text=f"<b>{floor_name(floor)}</b>", x=0.025, y=0.955, font=dict(size=18, color=WALL)))
    return fig
