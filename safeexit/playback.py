"""Browser-side playback for the interactive 3D views."""
from pathlib import Path

import streamlit as st

from .viz import FRAME_MS, building_3d, guide_points


_overlay = st.components.v2.component(
    "safeexit_walk",
    html="""
        <div class="sx-playback" role="group" aria-label="Route playback">
          <button data-speed="1" aria-label="Play at normal speed">1×</button>
          <button data-speed="2" aria-label="Play at double speed">2×</button>
          <button data-speed="5" aria-label="Play at five times speed">5×</button>
          <button data-speed="0">Pause</button>
        </div>
        <span class="sx-walker" aria-hidden="true" hidden></span>
    """,
    css="""
        .sx-playback {
          position: absolute; right: 8px; top: 42px; display: flex; gap: 2px;
          z-index: 3; pointer-events: auto;
        }
        .sx-playback button {
          padding: 0 10px; height: 34px; font: 600 13px "Segoe UI", sans-serif;
          color: #101E27; background: #B5F464; border: 1px solid #101E27;
          border-radius: 2px; cursor: pointer;
        }
        .sx-playback button:hover, .sx-playback button[aria-pressed="true"] { background: white; }
        .sx-playback button:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }
        .sx-walker {
          position: absolute; top: 0; left: 0; width: 17px; height: 17px;
          background: #38BDF8; border: 2px solid white; border-radius: 50%;
          box-shadow: 0 0 0 2px #14344988; pointer-events: none; z-index: 2;
          will-change: transform;
        }
    """,
    js=Path(__file__).with_name("playback.js").read_text(encoding="utf-8"),
)


def show_building(G, hz, path, start, *, key, height, xray, fire=None, selected_floor=None):
    """Draw the model once. Only the small guide overlay changes while walking."""
    fig = building_3d(G, hz, path, start, animate=False, xray=xray, fire=fire, selected_floor=selected_floor)
    fig.update_layout(height=height)
    with st.container(key=key, gap=None):
        st.plotly_chart(fig, key=f"{key}_chart", theme=None)
        if path and len(path) > 1:
            _overlay(key=f"{key}_walker", height=0,
                     data={"container": key, "points": guide_points(G, path), "frameMs": FRAME_MS})
