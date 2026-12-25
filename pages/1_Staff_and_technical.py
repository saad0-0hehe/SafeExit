"""Staff & technical page - kept off the public home screen (open it from the sidebar arrow)."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from safeexit import guidance, ui
from safeexit.algorithms import (ALGORITHMS, astar, bfs, dijkstra, ranked_exit_routes, reachable_bfs, reachable_dfs,
                                 regions)
from safeexit.analysis import benchmark, compare_all_rooms, evacuation_table
from safeexit.building import floor_name
from safeexit.scenarios import SCENARIO_BY_KEY, SCENARIOS
from safeexit.state import S, apply_scenario, current_hazard, get_building, init_state, no_stairs, reset_building
from safeexit.playback import show_building
from safeexit.viz import floor_figure

st.set_page_config(page_title="SafeExit · Staff & technical", layout="wide")
init_state()
st.markdown(ui.css(), unsafe_allow_html=True)
ui.sidebar(staff=True)
G = get_building(S.n_floors, S.n_bays)
hz, fire = current_hazard(G)
route_hz = hz.merged(no_stairs(G))
st.markdown(ui.staff_header(hz, fire), unsafe_allow_html=True)

scenario, origin, settings = st.columns([1.3, 1.1, 1], gap="medium")
with scenario:
    key = st.selectbox("Demo scenario", [s.key for s in SCENARIOS], format_func=lambda k: SCENARIO_BY_KEY[k].title)
    st.caption(SCENARIO_BY_KEY[key].description)
    if st.button("Load scenario into the guide", type="primary"):
        if apply_scenario(key):
            st.switch_page("app.py")
        else:
            st.warning("Demo scenarios use the default 4-floor, 6-section building.")
with origin:
    full = lambda n: G.nodes[n]["label"]
    nodes = [n for n, d in G.nodes(data=True) if d["kind"] != "exit"]
    default_start = S.start if S.start in nodes else SCENARIO_BY_KEY[key].start
    start = st.selectbox("Analyse from", nodes, index=nodes.index(default_start) if default_start in nodes else 0,
                         format_func=full)
    st.caption("Choose the starting point for the route and algorithm comparison.")
with settings:
    f = st.slider("Floors", 2, 6, S.n_floors)
    b = st.slider("Rooms per side", 2, 10, S.n_bays)
    if (f, b) != (S.n_floors, S.n_bays):
        S.n_floors, S.n_bays = f, b
        reset_building()
        st.rerun()

tabs = st.tabs(["3D view", "All exits", "Building status", "Technical"])
res = astar(G, start, None, route_hz, "time")

with tabs[0]:
    model, summary = st.columns([2.25, 1], gap="large")
    with model:
        S.xray = st.toggle("Cutaway view", value=S.xray, key="staff_xray")
        show_building(G, hz, res.path if res.found else None, start, xray=S.xray, fire=fire,
                      key="staff_model", height=555)
    with summary:
        if res.found:
            chips = [("", f"{res.length:.1f} m"), ("", f"{res.time:.1f} sec")]
            heading = ui.hero("green", full(start), full(res.exit), chips)
            levels = guidance.floors_on_route(G, res.path)
            strip = ui.floor_strip(levels, G.nodes[start]["floor"]) if len(levels) > 1 else ""
            st.markdown(f'<div class="sx-route-summary">{heading}{strip}</div>', unsafe_allow_html=True)
            st.markdown(ui.steps_html(guidance.steps(G, res.path, compact=True)), unsafe_allow_html=True)
        else:
            st.markdown(ui.banner("red", "", full(start), "No available route"), unsafe_allow_html=True)
            st.write(res.reason)

with tabs[1]:
    rows = []
    for r in ranked_exit_routes(G, start, route_hz, "time"):
        if r["status"] == "Reachable":
            best = res.found and r["exit"] == res.exit
            rows.append({"kind": "green" if best else "yellow", "name": r["label"],
                         "status": "Recommended" if best else "Alternative", "right": f"{r['length']:.0f} m · {r['time']:.0f} sec"})
        else:
            rows.append({"kind": "red", "name": r["label"], "status": r["status"], "right": "Do not use"})
    st.markdown(ui.exit_rows(rows), unsafe_allow_html=True)

with tabs[2]:
    df = pd.DataFrame(evacuation_table(G, route_hz, "time"))
    ok, haz = int((df["Status"] == "Route available").sum()), int((df["Status"] == "In hazard zone").sum())
    trap = int(df["Status"].str.startswith("TRAPPED").sum())
    c = st.columns(3)
    c[0].markdown(ui.stat_card(ok, "rooms with a safe route", "green"), unsafe_allow_html=True)
    c[1].markdown(ui.stat_card(haz, "rooms inside the danger zone", "yellow"), unsafe_allow_html=True)
    c[2].markdown(ui.stat_card(trap, "rooms cut off", "red"), unsafe_allow_html=True)
    colour = lambda v: ("background-color:#562E36;color:#FFC0BC" if str(v).startswith("TRAPPED") else
                        "background-color:#514126;color:#FFE39A" if v == "In hazard zone" else
                        "background-color:#253D31;color:#B5F464" if v == "Route available" else "")
    sty = df.style.format({"Distance (m)": "{:.1f}", "Time (s)": "{:.1f}"}, na_rep="–")
    st.dataframe((sty.map if hasattr(sty, "map") else sty.applymap)(colour, subset=["Status"]), hide_index=True)

with tabs[3]:
    search, cost = st.columns([1, 1])
    algo = search.radio("Search algorithm", list(ALGORITHMS), horizontal=True)
    objective = cost.radio("Objective", ["Distance (m)", "Walking time (s)"], horizontal=True)
    weight = "length" if objective.startswith("Dist") else "time"
    rt = ALGORITHMS[algo](G, start, None, route_hz, weight)
    if rt.found:
        m = st.columns([2.2, 1, 1, 1.2, 1.1])
        m[0].metric("Exit", full(rt.exit))
        m[1].metric("Distance", f"{rt.length:.1f} m")
        m[2].metric("Time", f"{rt.time:.1f} s")
        m[3].metric("Nodes expanded", rt.expanded)
        m[4].metric("Runtime", f"{rt.runtime_ms:.3f} ms")
        tf = st.radio("Explored-nodes map", list(range(G.graph["n_floors"])), horizontal=True, format_func=floor_name,
                      index=G.nodes[start]["floor"], key=f"tf_{start}")
        graph = floor_figure(G, tf, hz, rt.path, rt.order, start, fire, animate=False)
        graph.update_layout(paper_bgcolor="#16283B", plot_bgcolor="#16283B", font_color="#F6F8F6")
        st.plotly_chart(graph, key="tech_map", theme=None)
    else:
        st.warning(rt.reason)
    st.markdown("**Same query, three algorithms**")
    rows = []
    for name, fn in (("BFS", bfs), ("Dijkstra", dijkstra), ("A*", astar)):
        r = fn(G, start, None, route_hz, weight)
        rows.append({"Algorithm": name, "Found": r.found, "Distance (m)": round(r.length, 2) if r.found else None,
                     "Time (s)": round(r.time, 2) if r.found else None, "Steps": r.hops if r.found else None,
                     "Nodes expanded": r.expanded, "Runtime (ms)": round(r.runtime_ms, 3)})
    results = pd.DataFrame(rows).style.format({"Distance (m)": "{:.2f}", "Time (s)": "{:.2f}",
                                               "Runtime (ms)": "{:.3f}"}, na_rep="–")
    st.dataframe(results, hide_index=True)
    st.caption("BFS minimises steps. Dijkstra and A* optimise the selected cost. Compare the number of nodes each search explored.")
    reach_b, reach_d = reachable_bfs(G, start, route_hz), reachable_dfs(G, start, route_hz)
    usable = [n for n in G.nodes if not route_hz.node_blocked(n)]
    m = st.columns(4)
    m[0].metric("Reachable areas (DFS)", len(reach_d))
    m[1].metric("Cut off", len(usable) - len(reach_d))
    m[2].metric("Connected regions", len(regions(G, route_hz)))
    m[3].metric("BFS = DFS", "Yes" if reach_b == reach_d else "No")
    stats = compare_all_rooms(G, route_hz, weight)
    if stats["rooms"]:
        st.markdown("**Dijkstra vs A\\* from every room**")
        m = st.columns(4)
        m[0].metric("Rooms tested", stats["rooms"])
        m[1].metric("Avg expanded · Dijkstra", f"{stats['dijkstra_expanded_avg']:.1f}")
        m[2].metric("Avg expanded · A*", f"{stats['astar_expanded_avg']:.1f}")
        m[3].metric("Cost mismatches", stats["mismatches"])
    if st.button("Run scalability benchmark"):
        with st.spinner("Running…"):
            bm = pd.DataFrame(benchmark(weight=weight))
        st.dataframe(bm.round(4), hide_index=True)
        for col, title, k in (("expanded", "Average nodes expanded vs. vertices", "bm1"), ("ms", "Average runtime per query (ms) vs. vertices", "bm2")):
            fig = go.Figure([go.Scatter(x=bm["V"], y=bm[f"{a} {col}"], mode="lines+markers", name=a) for a in ("BFS", "Dijkstra", "A*")])
            fig.update_layout(title=title, xaxis_title="Vertices V", height=360, template="plotly_dark",
                              paper_bgcolor="#16283B", plot_bgcolor="#16283B", font_color="#F6F8F6",
                              colorway=["#70BFFF", "#FFD366", "#B5F464"])
            st.plotly_chart(fig, key=k, theme=None)
    st.markdown("""
| Method | Role | Time |
|---|---|---|
| BFS | fewest steps; reachability cross-check | O(V+E) |
| DFS | reachable areas and connected regions | O(V+E) |
| Dijkstra + binary min-heap | minimum distance/time to the nearest exit | O((V+E) log V) |
| A* | same optimum, guided by a heuristic | O((V+E) log V) worst case |
| Multi-source Dijkstra | status of every room in one pass | O((V+E) log V) |
""")
