"""Plotly figures: animated per-floor plan and animated 3D view."""
from __future__ import annotations

import plotly.graph_objects as go

from .architecture import Stairwell, add_quad, add_walls, box_mesh
from .building import DEPTH, floor_name
from .floorplan import rects_for_floor
from .furniture import add_furniture
from .hazards import Hazard

KIND_STYLE = {   # kind: (symbol, colour, size, legend name)
    "room": ("circle", "#4C78A8", 12, "Room"),
    "corridor": ("square", "#8C8C8C", 8, "Corridor"),
    "stair": ("diamond", "#E6A100", 15, "Stairs"),
    "lobby": ("hexagon", "#72B7B2", 13, "Lobby"),
    "exit": ("triangle-up", "#1E8E3E", 18, "Emergency exit"),
}
RED, GREEN, GOLD, ORANGE, BLUE = "#D62728", "#17A34A", "#F5B301", "#FF9F1C", "#1E88E5"
FLOOR_HEIGHT = 7.0
FRAME_MS = 60


def _short(G, n):
    d = G.nodes[n]
    if d["kind"] == "exit":
        return d["label"]
    if d["kind"] == "corridor":
        return ""
    return d["label"].split(" ", 1)[1] if " " in d["label"] else d["label"]


def _stair_box(G, node):
    key = node.split("_", 1)[1]
    return next(sp["box"] for sp in G.graph["spaces"] if sp["key"] == key)


def edge_xyz(G, u, v, fh):
    """Use the same landing and flight positions for the route and the building."""
    edge = G[u][v]
    a, b = G.nodes[u], G.nodes[v]
    if edge["kind"] != "stairs":
        pts = edge["points"] if edge["from_node"] == u else reversed(edge["points"])
        return [(x, y, a["floor"] * fh) for x, y in pts]
    low, high = sorted((a, b), key=lambda node: node["floor"])
    z = low["floor"] * fh
    stair = Stairwell(_stair_box(G, u), fh)
    points = [(low["x"], low["y"], z), *stair.path(z), (high["x"], high["y"], z + fh)]
    return points if a is low else points[::-1]


def _segments(G, pairs, fh=None):
    xs, ys, zs = [], [], []
    for u, v in pairs:
        if fh is not None:
            pts = edge_xyz(G, u, v, fh)
            xs += [p[0] for p in pts] + [None]
            ys += [p[1] for p in pts] + [None]
            zs += [p[2] for p in pts] + [None]
        else:
            edge = G[u][v]
            points = edge["points"] if edge["from_node"] == u else list(reversed(edge["points"]))
            xs += [p[0] for p in points] + [None]
            ys += [p[1] for p in points] + [None]
    return xs, ys, zs


def _classify(G, edges, hz: Hazard, path):
    route = {frozenset(p) for p in zip(path or [], (path or [])[1:])}
    normal, blocked, routed = [], [], []
    for u, v in edges:
        if frozenset((u, v)) in route:
            routed.append((u, v))
        elif hz.edge_blocked(u, v) or hz.node_blocked(u) or hz.node_blocked(v):
            blocked.append((u, v))
        else:
            normal.append((u, v))
    return normal, blocked, routed


# ------------------------------------------------------------------ animation helpers
def walk_points(G, path, floor=None, fh=None, steps=8):
    """Points along the route (interpolated) for the 'walking' marker. With fh the points are 3D (stairs follow the flights)."""
    pts = []
    for a, b in zip(path or [], (path or [])[1:]):
        A, B = G.nodes[a], G.nodes[b]
        if floor is not None and not (A["floor"] == floor and B["floor"] == floor):
            continue
        if fh is not None:
            pl = edge_xyz(G, a, b, fh)
            n = steps * (2 if G[a][b]["kind"] == "stairs" else 1)
            for p, q in zip(pl, pl[1:]):
                for i in range(n + 1):
                    t = i / n
                    pts.append(tuple(p[k] + (q[k] - p[k]) * t for k in range(3)))
            continue
        edge = G[a][b]
        points = edge["points"] if edge["from_node"] == a else list(reversed(edge["points"]))
        for p, q in zip(points, points[1:]):
            for i in range(steps + 1):
                t = i / steps
                pts.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, None))
    return pts


def _add_play(fig, frames, redraw: bool = True, y: float = 1.13):
    """Switch playback rate in the browser without rebuilding the route or resetting the camera."""
    fig.frames = frames
    buttons = []
    for rate in (1, 2, 5):
        # Full 3D redraws take longer than a 12 ms frame on many laptops.
        # Sample fewer frames there and always include the last position.
        sequence = None
        if redraw and rate > 1:
            sequence = [frame.name for frame in frames[:-1:rate]] + [frames[-1].name]
        duration = FRAME_MS if sequence else FRAME_MS // rate
        play = dict(frame=dict(duration=duration, redraw=redraw), fromcurrent=True,
                    transition=dict(duration=0), mode="immediate")
        buttons.append(dict(label=f"{rate}×", method="animate", args=[sequence, play]))
    pause = dict(frame=dict(duration=0, redraw=False), mode="immediate", transition=dict(duration=0))
    buttons.append(dict(label="Pause", method="animate", args=[[None], pause]))
    fig.update_layout(updatemenus=[dict(
        type="buttons", direction="left", x=1, xanchor="right", y=y, yanchor="top",
        active=-1, showactive=True, bgcolor="#B5F464", bordercolor="#101E27",
        font=dict(color="#101E27", size=13), buttons=buttons)])


# ------------------------------------------------------------------ 2D floor plan
def floor_figure(G, floor: int, hz: Hazard, path=None, explored=None, start=None, fire=None,
                 animate: bool = True, height: int = 520, show_legend: bool = True) -> go.Figure:
    W = G.graph["width"]
    nodes = [n for n, d in G.nodes(data=True) if d["floor"] == floor]
    nset = set(nodes)
    edges = [(u, v) for u, v in G.edges if u in nset and v in nset]
    normal, blocked, routed = _classify(G, edges, hz, path)
    fig = go.Figure()
    outline = "M " + " L ".join(f"{x},{y}" for x, y in G.graph["outline"]) + " Z"
    fig.add_shape(type="path", path=outline, line=dict(color="gray", width=1),
                  fillcolor="rgba(128,128,128,0.06)", layer="below")
    if fire and fire[0] in G and G.nodes[fire[0]]["floor"] == floor:
        o, r = G.nodes[fire[0]], fire[1]
        fig.add_shape(type="circle", x0=o["x"] - r, y0=o["y"] - r, x1=o["x"] + r, y1=o["y"] + r, layer="below",
                      line=dict(color=RED, width=2, dash="dot"), fillcolor="rgba(214,39,40,0.16)")
        fig.add_annotation(x=o["x"], y=o["y"] + 2.5, text="🔥", showarrow=False, font=dict(size=24))
    for pairs, color, width, dash, name in ((normal, "#B0B0B0", 2, None, "Passage"),
                                            (blocked, RED, 4, "dash", "Blocked passage"),
                                            (routed, GREEN, 8, None, "Your route")):
        if pairs:
            xs, ys, _ = _segments(G, pairs)
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name=name, hoverinfo="skip",
                                     line=dict(color=color, width=width, dash=dash)))
    ex = [n for n in (explored or []) if n in nset]
    if ex:
        fig.add_trace(go.Scatter(x=[G.nodes[n]["x"] for n in ex], y=[G.nodes[n]["y"] for n in ex],
                                 mode="markers", name="Explored by search", hoverinfo="skip",
                                 marker=dict(symbol="circle-open", size=24, color=ORANGE, line=dict(width=2))))
    for kind, (symbol, color, size, legend) in KIND_STYLE.items():
        ns = [n for n in nodes if G.nodes[n]["kind"] == kind and not hz.node_blocked(n)]
        if ns:
            fig.add_trace(go.Scatter(
                x=[G.nodes[n]["x"] for n in ns], y=[G.nodes[n]["y"] for n in ns], mode="markers+text",
                name=legend, text=[_short(G, n) for n in ns], textposition="top center", textfont=dict(size=10),
                hovertext=[G.nodes[n]["label"] for n in ns], hoverinfo="text",
                marker=dict(symbol=symbol, size=size, color=color, line=dict(width=1, color="white"))))
    bn = [n for n in nodes if hz.node_blocked(n)]
    if bn:
        fig.add_trace(go.Scatter(
            x=[G.nodes[n]["x"] for n in bn], y=[G.nodes[n]["y"] for n in bn], mode="markers+text",
            name="Blocked / danger", text=[_short(G, n) for n in bn], textposition="top center",
            textfont=dict(size=10, color=RED), hovertext=[G.nodes[n]["label"] + " (BLOCKED)" for n in bn],
            hoverinfo="text", marker=dict(symbol="x", size=17, color=RED, line=dict(width=3, color=RED))))
    if start in nset:
        d = G.nodes[start]
        fig.add_trace(go.Scatter(x=[d["x"]], y=[d["y"]], mode="markers", name="You are here",
                                 hovertext=[d["label"]], hoverinfo="text",
                                 marker=dict(symbol="star", size=26, color=GOLD, line=dict(width=2, color="#333"))))
    for a, b in zip(path or [], (path or [])[1:]):
        fa, fb = G.nodes[a]["floor"], G.nodes[b]["floor"]
        if fa != fb:
            if fa == floor:
                fig.add_annotation(x=G.nodes[a]["x"], y=G.nodes[a]["y"],
                                   text=f"{'⬇' if fb < fa else '⬆'} Take stairs to {floor_name(fb)}",
                                   showarrow=True, arrowhead=2, ax=0, ay=-40, font=dict(size=12, color=GREEN))
            if fb == floor:
                fig.add_annotation(x=G.nodes[b]["x"], y=G.nodes[b]["y"], text=f"You arrive here from {floor_name(fa)}",
                                   showarrow=True, arrowhead=2, ax=0, ay=40, font=dict(size=12, color=GREEN))
    pts = walk_points(G, path, floor=floor) if animate and path else []
    if len(pts) > 1:
        idx = len(fig.data)
        fig.add_trace(go.Scatter(x=[pts[0][0]], y=[pts[0][1]], mode="markers+text", text=["🚶"], name="Walking guide",
                                 textfont=dict(size=20), hoverinfo="skip", showlegend=False,
                                 marker=dict(size=30, color="white", line=dict(width=3, color=BLUE))))
        _add_play(fig, [go.Frame(data=[go.Scatter(x=[x], y=[y])], traces=[idx], name=str(i))
                        for i, (x, y, _) in enumerate(pts)])
    fig.update_layout(height=height, margin=dict(l=5, r=5, t=55, b=5), showlegend=show_legend,
                      title=floor_name(floor) + ("  ·  you are here" if start in nset else ""),
                      xaxis=dict(range=[-8, W + 8], visible=False),
                      yaxis=dict(range=[-6, G.graph["depth"] + 5], visible=False, scaleanchor="x"),
                      legend=dict(orientation="h", y=-0.02, x=0))
    return fig


# ------------------------------------------------------------------ 3D building geometry helpers
def _mesh_trace(verts, tris, name, color, opacity, showlegend=False, hoverinfo="skip"):
    if not verts or not tris:
        return None
    xs, ys, zs = zip(*verts)
    ii, jj, kk = zip(*tris)
    return go.Mesh3d(
        x=xs, y=ys, z=zs, i=ii, j=jj, k=kk,
        name=name, color=color, opacity=opacity, flatshading=True,
        showlegend=showlegend, hoverinfo=hoverinfo,
        lighting=dict(ambient=0.72, diffuse=0.55, specular=0.12, roughness=0.75),
    )


def _add_building_structure(fig, G, hz, floor_height, xray, fire=None, selected_floor=None, route_floors=()):
    """Batch each floor's architectural surfaces into a few meshes."""
    levels = G.graph["n_floors"]
    fh = floor_height
    ring = G.graph["outline"] + [G.graph["outline"][0]]
    layers = {
        "room": ("Rooms", "#C5D2DE", .42),
        "corr": ("Corridors", "#EAF1F7", .5),
        "wall": ("Walls", "#E7EDF3", .85),
        "glass": ("Windows", "#61B5D2", .78),
        "frame": ("Door frames", "#4A627A", 1),
        "door": ("Doors", "#D3985B", 1),
        "exit": ("Exit doors", "#20A578", 1),
        "desk": ("Desks", "#CA9159", 1),
        "table": ("Tables", "#E1B277", 1),
        "chair": ("Chairs", "#326680", 1),
        "metal": ("Furniture supports", "#394F63", 1),
        "stair": ("Stair treads", "#D0DAE6", 1),
        "riser": ("Stair risers", "#758BA0", 1),
        "blocked": ("Blocked area", "#EF4444", .65),
        "facade": ("Exterior", "#D5DFE8", .32 if route_floors else 1),
        "glazing": ("Glazing", "#87A7BC", .45),
        "roof": ("Roof", "#BBCBDB", .35 if route_floors else 1),
    }
    rails = []
    for floor in range(levels):
        z = floor * fh
        rects = rects_for_floor(G, floor)
        meshes = {key: ([], []) for key in layers}
        for r in rects:
            bounds = r.x0, r.y0, r.x1, r.y1
            if xray:
                if r.kind == "stair":
                    Stairwell(bounds, fh).add(meshes, rails, floor, levels)
                else:
                    key = "room" if r.kind == "room" else "corr"
                    box_mesh(*meshes[key], *bounds, z - .035 * fh, z)
                    if r.kind == "room":
                        add_furniture(G, r, meshes, floor, fh)
                if hz.node_blocked(r.node):
                    box_mesh(*meshes["blocked"], *bounds, z + .02, z + .26 * fh)
            elif floor == levels - 1:
                box_mesh(*meshes["roof"], *bounds, z + .97 * fh, z + fh)
        if xray:
            add_walls(G, floor, rects, meshes, fh)
            active = floor == selected_floor
            fig.add_trace(go.Scatter3d(
                x=[x for x, y in ring], y=[y for x, y in ring], z=[z] * len(ring),
                mode="lines", hoverinfo="skip", showlegend=False,
                line=dict(color="#65B8FF" if active else "#B4C7D9", width=5 if active else 2)))
        else:
            for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
                for key, low, high in (("facade", 0, .30), ("glazing", .30, .82), ("facade", .82, 1)):
                    bottom, top = z + low * fh, z + high * fh
                    add_quad(*meshes[key], (x0, y0, bottom), (x1, y1, bottom),
                             (x1, y1, top), (x0, y0, top))
        for key, (name, color, opacity) in layers.items():
            vertices, triangles = meshes[key]
            if not vertices:
                continue
            if key == "room" and floor == selected_floor:
                color = "#86C5FA"
            if floor in route_floors and key in ("wall", "glass", "frame", "door"):
                opacity = .40 if key == "wall" else .65
            if floor in route_floors and key in ("stair", "riser"):
                opacity = .75
            if floor in route_floors and key in ("desk", "table", "chair", "metal"):
                opacity = .78
            show = floor == 0 and key in ("room", "door", "stair", "desk", "table", "chair")
            fig.add_trace(_mesh_trace(vertices, triangles, name, color, opacity, showlegend=show))
    if rails:
        points = [p for rail in rails for p in (*rail, (None, None, None))]
        xs, ys, zs = zip(*points)
        fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, mode="lines", hoverinfo="skip", showlegend=False,
                                   line=dict(color="#96B4CF", width=3)))

    if fire and fire[0] in G:
        import math
        o, rad = G.nodes[fire[0]], fire[1]
        ff = o["floor"]
        fz = ff * fh + 0.12
        pts = [(o["x"] + rad * math.cos(math.radians(d)), o["y"] + rad * math.sin(math.radians(d))) for d in range(0, 361, 15)]
        fig.add_trace(go.Scatter3d(x=[p[0] for p in pts], y=[p[1] for p in pts], z=[fz] * len(pts), mode="lines",
                             name="Fire danger zone", hoverinfo="skip", line=dict(color="#FF3B30", width=6)))
        fig.add_trace(go.Scatter3d(x=[o["x"]], y=[o["y"]], z=[fz + 0.8], mode="markers+text", text=["FIRE"],
                             textposition="top center", textfont=dict(color="#FF5252", size=12), name="Fire origin",
                             hovertext=[f"Fire at {o['label']}"], hoverinfo="text",
                             marker=dict(size=10, color="#FF3B30", symbol="diamond",
                                         line=dict(width=2, color="#FFE082"))))


# ------------------------------------------------------------------ 3D view
def guide_points(G, path, floor_height=FLOOR_HEIGHT):
    """Keep the marker just above the route, including the stair flights."""
    lift = floor_height * .08 + .3
    return [(x, y, z + lift) for x, y, z in walk_points(G, path, fh=floor_height)]


def building_3d(G, hz: Hazard, path=None, start=None, floor_height: float = FLOOR_HEIGHT, animate: bool = True,
                xray: bool = False, fire=None, selected_floor=None) -> go.Figure:
    normal, blocked, routed = _classify(G, list(G.edges), hz, path)
    fig = go.Figure()
    if selected_floor is None and start in G:
        selected_floor = G.nodes[start]["floor"]
    route_floors = {G.nodes[n]["floor"] for n in path or ()}
    _add_building_structure(fig, G, hz, floor_height, xray=xray, fire=fire, selected_floor=selected_floor,
                            route_floors=route_floors)

    path_color = "#18DB79" if xray else "#00843D"
    passage_color = "rgba(226,232,240,0.28)" if xray else "rgba(30,41,59,0.25)"
    z_lift = floor_height * .08
    if routed:
        hx, hy, hz_ = _segments(G, routed, floor_height)
        fig.add_trace(go.Scatter3d(x=hx, y=hy, z=[z + z_lift if z is not None else None for z in hz_], mode="lines",
                                   hoverinfo="skip", showlegend=False,
                                   line=dict(color="rgba(34,197,94,0.28)" if xray else "rgba(15,23,42,0.35)", width=14)))
    for pairs, color, width, name in (
        (normal if not xray else [], passage_color, 1.5, "Passage"),
        (blocked, RED, 7, "Blocked passage"),
        (routed, path_color, 9, "Your route"),
    ):
        if pairs:
            xs, ys, zs = _segments(G, pairs, floor_height)
            zs = [z + z_lift if z is not None else None for z in zs]
            fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, mode="lines", name=name, hoverinfo="skip",
                                       line=dict(color=color, width=width)))
    for kind, (symbol, color, size, legend) in KIND_STYLE.items():
        if kind in ("room", "corridor") or (xray and kind == "stair"):
            continue
        ns = [n for n, d in G.nodes(data=True) if d["kind"] == kind and not hz.node_blocked(n)
              and (not path or n in path)]
        if ns:
            node_size = (11 if kind == "exit" else 5)
            fig.add_trace(go.Scatter3d(
                x=[G.nodes[n]["x"] for n in ns], y=[G.nodes[n]["y"] for n in ns],
                z=[G.nodes[n]["floor"] * floor_height + z_lift for n in ns], mode="markers", name=legend,
                hovertext=[G.nodes[n]["label"] for n in ns], hoverinfo="text",
                marker=dict(size=node_size, color=color,
                            line=dict(width=1.5 if kind == "exit" else 0.5, color="white"))))
    bn = [n for n in G.nodes if hz.node_blocked(n)]
    if bn:
        fig.add_trace(go.Scatter3d(
            x=[G.nodes[n]["x"] for n in bn], y=[G.nodes[n]["y"] for n in bn],
            z=[G.nodes[n]["floor"] * floor_height + z_lift for n in bn], mode="markers", name="Blocked / danger",
            hovertext=[G.nodes[n]["label"] for n in bn], hoverinfo="text",
            marker=dict(size=8, color=RED, symbol="x")))
    if start in G:
        d = G.nodes[start]
        fig.add_trace(go.Scatter3d(x=[d["x"]], y=[d["y"]], z=[d["floor"] * floor_height + z_lift + 0.3],
                                   mode="markers", name="You are here", hovertext=[d["label"]], hoverinfo="text",
                                   marker=dict(size=11, color="#0B5CAB", line=dict(width=2, color="white"))))
    pts = guide_points(G, path, floor_height) if animate and path else []
    if len(pts) > 1:
        idx = len(fig.data)
        fig.add_trace(go.Scatter3d(x=[pts[0][0]], y=[pts[0][1]], z=[pts[0][2]], mode="markers",
                                   name="Walking guide", hoverinfo="skip", showlegend=False,
                                   marker=dict(size=10, color="#38BDF8" if xray else BLUE, opacity=0,
                                               line=dict(width=2, color="white"))))
        frames = [
            go.Frame(data=[go.Scatter3d(x=[x], y=[y], z=[z], marker=dict(opacity=1))],
                     traces=[idx], name=str(i))
            for i, (x, y, z) in enumerate(pts)
        ]
        _add_play(fig, frames, y=1.0)

    bg = "#16283B" if xray else "#EEF2F7"
    fg = "#E2E8F0" if xray else "#1E293B"
    grid = "rgba(148,163,184,0.18)" if xray else "rgba(100,116,139,0.22)"
    scene = dict(aspectmode="data", camera=dict(eye=dict(x=0.88, y=-1.28, z=0.72)))
    if xray:
        # Expand vertical spacing only in the display. Stairs and the walking guide
        # still use the same floor heights as the building geometry.
        levels = G.graph["n_floors"]
        # Face the exit side so the stairwell is near the front of the cutaway.
        west = path and G.nodes[path[-1]]["x"] < G.graph["width"] / 2
        eye = dict(x=-1.65, y=.95, z=.76) if west else dict(x=1.2, y=-1.6, z=.76)
        scene = dict(aspectmode="manual",
                     aspectratio=dict(x=1.7, y=1.7 * G.graph["depth"] / G.graph["width"],
                                      z=min(1.65, 0.48 * max(1, levels - 1))),
                     camera=dict(eye=eye, projection=dict(type="orthographic")))
    fig.update_layout(
        height=690, margin=dict(l=0, r=0, t=42, b=0),
        paper_bgcolor=bg, font=dict(color=fg, family="Inter, Segoe UI, Arial, sans-serif"),
        scene=dict(
            bgcolor=bg, **scene,
            xaxis=dict(visible=False), yaxis=dict(visible=False),
            zaxis=dict(title="", color=fg, gridcolor=grid, showbackground=False,
                       tickvals=[f * floor_height for f in range(G.graph["n_floors"])],
                       ticktext=[floor_name(f) for f in range(G.graph["n_floors"])])),
        legend=dict(orientation="h", y=-0.02, font=dict(color=fg)),
    )
    return fig
