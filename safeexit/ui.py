"""Interactive wayfinding UI and safety-sign components for the Streamlit app."""
from __future__ import annotations

import html

import streamlit as st

from .building import floor_name

RED, GREEN, YELLOW, INK, BLUE = "#C8102E", "#00843D", "#FFCD00", "#16191D", "#0B5CAB"

CSS = """
<style>
:root {
  --type: "Inter", "Segoe UI", Arial, sans-serif;
  --navy: #101E27;
  --light: #F6F8F6;
  --quiet: #A9BCC3;
  --rule: #364751;
  --signal: #B5F464;
}
.sx-title { display: flex; align-items: center; gap: 11px; color: var(--light); font-size: 1.7rem;
  font-weight: 800; letter-spacing: -.05em; line-height: 1; }
.sx-mark { display: grid; place-items: center; width: 35px; height: 35px; background: var(--signal);
  color: var(--navy); font-size: 1.7rem; font-weight: 800; line-height: 1; }
[data-testid="stSidebar"] { background: var(--navy); border-right: 1px solid var(--rule); }
[data-testid="stSidebar"] button { color: var(--quiet); }
[data-testid="stSidebar"] button * { color: inherit; }
[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] { opacity: 1; }
[data-testid="stSidebar"] button:hover { color: var(--signal); }
[data-testid="stSidebar"] .sx-title { padding-bottom: 1.25rem; border-bottom: 1px solid var(--rule); }
[data-testid="stSidebar"] [data-testid="stPageLink"] a {
  color: var(--quiet); border-radius: 0; padding: .8rem 1rem; border-left: 3px solid transparent;
  background: transparent; min-height: 2.9rem;
}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover { color: var(--light); background: #20313C; }
[data-testid="stSidebar"] .st-key-current-page [data-testid="stPageLink"] a {
  color: var(--signal); background: #20313C; border-left-color: var(--signal); font-weight: 650;
}
[data-testid="stSidebar"] [data-testid="stPageLink"] a * {
  color: inherit; font-weight: inherit;
}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:focus-visible { outline: 2px solid var(--signal); }
.block-container { max-width: 1470px; padding: 2.65rem 3.5rem 1.25rem; }
html, body, [data-testid="stAppViewContainer"] { font-family: var(--type); }
[data-testid="stAppViewContainer"] { background: var(--navy); }
header[data-testid="stHeader"] { background: transparent; }
[data-testid="stVerticalBlock"] { gap: .8rem; }
[data-testid="stPopover"] { z-index: 10; }
[data-testid="stButton"] button, [data-testid="stPopover"] button {
  min-height: 2.8rem; border-radius: 2px; font-weight: 650; border: 1px solid var(--rule);
  box-shadow: none;
}
[data-testid="stButton"] button:hover, [data-testid="stPopover"] button:hover { border-color: var(--light); color: var(--light); }
[data-testid="stSelectbox"] [data-baseweb="select"] > div { min-height: 2.8rem; border-radius: 2px; font-weight: 650; }
.sx-stat { border-top: 3px solid; padding: 12px 0; color: var(--light); }
.sx-stat b { font-size: 1.9rem; display: block; }
.sx-s-green { border-color: var(--signal); } .sx-s-yellow { border-color: #FFD366; } .sx-s-red { border-color: #FF8C87; }
.sx-exit { display: flex; gap: 14px; align-items: center; padding: 14px 0; border-bottom: 1px solid var(--rule); }
.sx-exit .t { font-weight: 700; font-size: 1.1rem; } .sx-exit .r { margin-left: auto; font-weight: 700; }
.sx-e-green .t { color: var(--signal); } .sx-e-red .t { color: #FF8C87; }
.sx-exit .t + div { color: var(--quiet); font-size: .9rem; }
.sx-safety { border-left: 3px solid #DC8B29; padding: 10px 16px; margin: 12px 0; }
.sx-safety h3 { margin: 0 0 9px; font-size: 1.05rem; }
.sx-safety ul { margin: 5px 0 0 19px; padding: 0; } .sx-safety li { margin: 5px 0; }
@media (max-width: 900px) { .block-container { padding: 2.8rem 1rem 1rem; } }
</style>
"""

DASHBOARD = """
<style>
[data-testid="stMainBlockContainer"] { padding: 2.45rem 3.25rem 1rem; }
[data-testid="stHeader"] button { color: var(--quiet); }
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] { gap: .75rem; }
[data-testid="stHorizontalBlock"]:has(.sx-title) { border-bottom: 1px solid var(--rule); padding-bottom: .95rem; }
.sx-top { display: flex; gap: 0; justify-content: flex-end; align-items: center; }
.sx-call { color: var(--quiet) !important; text-decoration: none !important; padding: 5px 14px;
  font-size: .88rem; font-weight: 500; line-height: 1.3; white-space: nowrap; }
.sx-call + .sx-call { border-left: 1px solid var(--rule); }
.sx-call:last-child { padding-right: 0; }
.sx-call b { font-size: 1rem; letter-spacing: .02em; margin-left: 7px; color: var(--light); }
.sx-call:hover b { color: var(--signal); }
[data-testid="stRadio"] [role="radiogroup"] { gap: 1.25rem; }
[data-testid="stRadio"] label { padding: 7px 0; border-bottom: 2px solid transparent; margin: 0; }
[data-testid="stRadio"] label > div:first-child { position: absolute; opacity: 0; }
[data-testid="stTabs"] [role="tablist"] { gap: 1.6rem; border-bottom: 1px solid var(--rule); }
[data-testid="stTabs"] [role="tab"] { padding: .6rem 0 .85rem; }
[data-testid="stTabs"] [role="tab"] p { color: var(--quiet); font-weight: 600; font-size: 1rem; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] p { color: var(--signal); }
[data-testid="stTabs"] [role="tabpanel"] { padding-top: 1rem; }
[data-testid="stMetric"] { border-top: 1px solid var(--rule); padding: .75rem 0; }
[data-testid="stMetricLabel"] p { color: var(--quiet); }
[data-testid="stMetricValue"] { font-size: 1.48rem; font-weight: 650; }
[data-testid="stMetricValue"] > div { white-space: normal; overflow-wrap: anywhere; }
[data-testid="stDataFrame"] { border: 1px solid var(--rule); }
.sx-staff-title { font-size: 1.2rem; color: var(--light); font-weight: 600; }
.sx-staff-header { display: flex; gap: 1rem; flex-wrap: wrap; align-items: center; justify-content: space-between;
  border-bottom: 1px solid var(--rule); padding-bottom: 1rem; }

.sx-staff-header .sx-staff-title { border-left: 1px solid var(--rule); padding-left: 1rem; margin-right: auto; }
.sx-staff-header .sx-status { font-size: .9rem; color: var(--quiet); }

.sx-route-summary { padding-top: .85rem; }
.sx-route-summary .sx-hero { border-top: 0; padding-top: 0; }
.sx-route-summary .sx-note { color: var(--quiet); }
.sx-route-summary .sx-headline { font-size: 1.65rem; }
.sx-route-summary .sx-floors { margin-top: 1rem; }

@media (max-width: 720px) {
  .sx-staff-header { gap: .75rem; }
  .sx-staff-header .sx-staff-title { padding-left: .75rem; font-size: 1rem; }
  [data-testid="stTabs"] [role="tablist"] { gap: 1rem; }
  [data-testid="stTabs"] [role="tab"] p { font-size: .88rem; }
}
[data-testid="stRadio"] label p { color: var(--quiet); font-weight: 600; font-size: 1rem; }
[data-testid="stRadio"] label:has(input:checked) { color: var(--light); }
[data-testid="stRadio"] [role="radio"] { accent-color: var(--signal); }
[data-testid="stRadio"] label:has(input:checked) { border-bottom-color: var(--signal); }
[data-testid="stRadio"] label:has(input:checked) p { color: var(--light); }
[data-testid="stRadio"] label:has(input:focus-visible), .sx-call:focus-visible { outline: 2px dashed var(--signal); }
[data-testid="stMainBlockContainer"] [data-testid="stButton"] button,
[data-testid="stMainBlockContainer"] [data-testid="stPopover"] button {
  border: 1px solid #52636D; background: transparent; color: var(--light); min-height: 2.8rem;
}
[data-testid="stMainBlockContainer"] [data-testid="stButton"] button:hover,
[data-testid="stMainBlockContainer"] [data-testid="stPopover"] button:hover { border-color: var(--signal); color: var(--signal); }
[data-testid="stMainBlockContainer"] button[kind="primary"]:not(:disabled) {
  background: var(--signal) !important; border-color: var(--signal) !important; color: var(--navy) !important;
}
[data-testid="stMainBlockContainer"] [data-testid="stButton"] button:disabled { color: var(--quiet); opacity: .65; }
[data-testid="stMainBlockContainer"] [data-testid="stSelectbox"] [data-baseweb="select"] > div {
  background: #20313C; color: var(--light); border: 1px solid #52636D; padding-left: 6px;
}
[data-testid="stMainBlockContainer"] [data-testid="stSelectbox"] svg { color: var(--light); }
[data-testid="stSelectbox"] [aria-label="Clear value"] { display: none; }
[data-testid="stMainBlockContainer"] [data-testid="stCheckbox"] p,
[data-testid="stMainBlockContainer"] [data-testid="stCaptionContainer"] p { color: var(--quiet); }
[data-testid="stMainBlockContainer"] [data-testid="stCaptionContainer"] { color: var(--quiet); }
[data-testid="stMainBlockContainer"] [data-testid="stSelectbox"] button { border-radius: 2px; }
.sx-staff-header { margin-bottom: .85rem; }
[data-testid="stMetricValue"] [data-testid="stMarkdownContainer"] p { white-space: normal; }
[data-testid="stMainBlockContainer"] [data-testid="stCheckbox"] label:has(input:checked) > div:first-child { background: #328255; }
[data-testid="stMainBlockContainer"] .sx-safety, [data-testid="stMainBlockContainer"] .sx-safety h3,
[data-testid="stMainBlockContainer"] .sx-safety li { color: var(--light); }
.sx-safety { border: none; border-top: 1px solid var(--rule); padding: 18px 0 0; margin: 0; }
.sx-safety h3 { padding: 0; font-size: 1.1rem; font-weight: 650; }
[data-testid="stMainBlockContainer"] .sx-safety li { color: var(--quiet); line-height: 1.55; margin: 10px 0; }
.sx-safety li::marker { color: var(--signal); }
[data-testid="stMainBlockContainer"] [data-testid="stButton"] button p,
[data-testid="stMainBlockContainer"] [data-testid="stPopover"] button p { font-weight: 600; }
[data-testid="stPlotlyChart"] { overflow: hidden; }
.st-key-guide_model, .st-key-staff_model { position: relative; }
.st-key-guide_model_walker, .st-key-staff_model_walker {
  position: absolute !important; inset: 0; overflow: visible !important;
  pointer-events: none; z-index: 2;
}
[data-testid="stPlotlyChart"]:has(.annotation) {
  background-color: #F7F8F4;
  background-image: radial-gradient(#CED7D7 .75px, transparent .85px);
  background-size: 16px 16px;
}
.sx-banner { display: flex; gap: 16px; align-items: flex-start; padding: 6px 0 17px; color: var(--light); }
.sx-glyph { font-size: 2.1rem; line-height: 1; font-weight: 650; color: var(--signal); }
.sx-btxt { display: grid; gap: 5px; }
.sx-btitle, .sx-kicker { font-size: .78rem; color: var(--quiet); letter-spacing: .09em; font-weight: 700; text-transform: uppercase; }
.sx-bsub { font-size: clamp(1.3rem, 1.8vw, 1.72rem); letter-spacing: -.028em; line-height: 1.24; font-weight: 650; }
.sx-yellow .sx-glyph, .sx-yellow .sx-btitle { color: #FFD366; }
.sx-red .sx-glyph, .sx-red .sx-btitle { color: #FF8C87; }
.sx-green .sx-btitle { color: var(--signal); }
.sx-blue .sx-glyph { color: #76C2FF; }
.sx-hero { border-top: 1px solid var(--rule); padding-top: 17px; color: var(--light); }
.sx-headline { font-size: 1.38rem; font-weight: 650; line-height: 1.23; letter-spacing: -.02em; margin: 5px 0 12px; }
.sx-meta { display: flex; align-items: center; gap: 16px; color: var(--signal); font-size: 1.14rem; font-weight: 650; }
.sx-meta span + span { border-left: 1px solid var(--rule); padding-left: 16px; }
.sx-h-red .sx-headline, .sx-h-red .sx-meta { color: #FF8C87; }
.sx-note { margin-top: 6px; font-size: 1rem; }
.sx-floors { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; font-size: .9rem; color: var(--quiet); padding-top: 5px; }
.sx-floors strong { color: var(--light); border-bottom: 2px solid var(--signal); }
.sx-steps { border-top: 1px solid var(--rule); padding-top: 16px; }
.sx-step { position: relative; display: flex; gap: 16px; align-items: flex-start; padding: 0 0 16px 0; }
.sx-step:last-child { padding-bottom: 0; }
.sx-step:not(:last-child)::before { content: ""; position: absolute; width: 1px; left: 7px;
  top: 16px; bottom: -7px; background: #536771; }
.sx-num { flex: 0 0 15px; height: 15px; margin-top: 4px; background: var(--navy); border: 2px solid #8CA2AB; border-radius: 50%; }
.sx-step:first-child .sx-num { border-color: var(--signal); }
.sx-step.stairs .sx-num { border-radius: 1px; border-color: #FFD366; }
.sx-step.exit .sx-num { border-color: var(--signal); }
.sx-st { font-size: 1rem; font-weight: 600; line-height: 1.3; color: var(--light); }
.sx-sd { font-size: .96rem; color: var(--quiet); line-height: 1.4; }
.sx-tip { padding: 10px 0; color: #FFD366; font-weight: 600; }
.sx-legend { display:flex; gap: 7px 16px; align-items:center; flex-wrap:wrap; font-size: .84rem; color: var(--quiet); }
.sx-key { display: inline-flex; align-items: center; gap: 7px; }
.sx-key b { display:inline-grid; place-items:center; min-width: 23px; height: 18px; padding: 0 3px;
  color: white; background: #00843D; font-size: .7rem; }
.sx-key .haz { background: #C8102E; }
.sx-key .here { background: #388CFF; border-radius: 50%; min-width: 12px; height: 12px; }
.sx-fire-alert { display:flex; align-items:center; gap:14px; padding: 12px 16px; color:white;
  background:#A21830; border-left: 5px solid #FF8C87; }
.sx-fire-icon { font-size: 1.5rem; font-weight: 900; }
.sx-fire-title { font-size: 1.15rem; font-weight: 800; }
.sx-fire-sub { font-size:.98rem; }
[data-testid="stExpander"] details { border: 1px solid var(--rule); border-radius: 0; color: var(--light); }
[data-testid="stExpander"] summary, [data-testid="stExpander"] p,
[data-testid="stExpander"] li, [data-testid="stExpander"] h3 { color: var(--light); }
[data-testid="stExpander"] a { color: #9CCEFF; }
.sx-mobile { display: none; }
[data-testid="stElementContainer"]:has(.sx-mobile) { display: none; }
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stPlotlyChart"]) { gap: 2.4rem; }
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stPlotlyChart"]) > [data-testid="stColumn"]:last-child {
  padding-top: 4px;
}
@media (max-width: 1050px) {
  [data-testid="stMainBlockContainer"] { padding: 2.65rem 1.4rem 1rem; }
  .sx-call { padding: 5px 8px; }
  .sx-call b { margin-left: 4px; }
}
@media (max-width: 900px) {
  [data-testid="stMainBlockContainer"] { padding: 2.75rem 1rem 1rem; }
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stPlotlyChart"]) {
    flex-direction:column; gap: .8rem;
  }
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stPlotlyChart"]) > [data-testid="stColumn"] {
    width:100% !important; flex: auto !important;
  }
  .sx-mobile { display: block; }
  [data-testid="stElementContainer"]:has(.sx-mobile) { display: block; }
  .sx-mobile .sx-banner { padding: 0 0 4px; }
  .sx-desktop, [data-testid="stElementContainer"]:has(.sx-desktop) { display: none; }
}
@media (max-width: 740px) {
  [data-testid="stHorizontalBlock"]:has(.sx-title),
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stSelectbox"]):has([data-testid="stPopover"], .st-key-done):not(:has([data-testid="stPlotlyChart"])) {
    display: grid; gap: .5rem; grid-template-columns: 1fr 1.45fr;
  }
  [data-testid="stHorizontalBlock"]:has(.sx-title) > [data-testid="stColumn"],
  [data-testid="stHorizontalBlock"]:has([data-testid="stSelectbox"]):has([data-testid="stPopover"], .st-key-done) > [data-testid="stColumn"] {
    width:100% !important; min-width:0 !important;
  }
  [data-testid="stHorizontalBlock"]:has(.sx-title) > [data-testid="stColumn"]:last-child,
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stSelectbox"]):has([data-testid="stPopover"], .st-key-done):not(:has([data-testid="stPlotlyChart"])) > [data-testid="stColumn"]:last-child {
    grid-column: 1 / -1;
  }
  .sx-title { font-size:1.35rem; gap: 8px; }
  .sx-mark { width: 28px; height: 28px; font-size: 1.45rem; }
  .sx-top { justify-content: space-between; padding: 4px 0 10px; }
  .sx-call { padding: 2px 6px; font-size: .78rem; }
  .sx-call:first-child { padding-left: 0; }
  .sx-call b { font-size: .9rem; }
  .sx-bsub { font-size: 1.17rem; }
  .sx-glyph { font-size: 1.6rem; }
  .sx-banner { gap: 10px; }
  [data-testid="stRadio"] [role="radiogroup"] { gap: .8rem; }
  [data-testid="stRadio"] label p { font-size: .9rem; }
  [data-testid="stPopover"] button p { font-size: .86rem; }
  [data-testid="stMainBlockContainer"] [data-testid="stSelectbox"] [data-baseweb="select"] > div { padding-left: 2px; }
  [data-testid="stElementContainer"]:has([data-testid="stPlotlyChart"] .annotation) {
    flex-basis:clamp(310px, 76vw, 520px) !important;
  }
  [data-testid="stElementContainer"]:has([data-testid="stPlotlyChart"] .annotation),
  [data-testid="stFullScreenFrame"]:has(.annotation),
  [data-testid="stPlotlyChart"]:has(.annotation) { height:clamp(310px, 76vw, 520px) !important; }
  [data-testid="stPlotlyChart"] .annotation-text { font-size: 10px !important; }
  [data-testid="stPlotlyChart"] .annotation-text:has(tspan) { font-size: 9px !important; }
  [data-testid="stPlotlyChart"] .updatemenu-container { transform: translateY(-16px); }
}
</style>
"""
LARGE = "<style>html{font-size:125%}</style>"
GLYPH = {"red": "!", "yellow": "↪", "green": "→", "blue": "⌖"}


WORDMARK = '<div class="sx-title"><span class="sx-mark" aria-hidden="true">↗</span>SafeExit</div>'


def sidebar(*, staff=False):
    with st.sidebar:
        st.markdown(WORDMARK, unsafe_allow_html=True)
        guide_link = st.sidebar if staff else st.container(key="current-page")
        guide_link.page_link("app.py", label="Exit guide", icon=":material/map:", use_container_width=True)
        staff_link = st.container(key="current-page") if staff else st.sidebar
        staff_link.page_link("pages/1_Staff_and_technical.py", label="Staff & technical",
                             icon=":material/analytics:", use_container_width=True)


def staff_header(hz, fire) -> str:
    status = f"{len(hz.nodes)} blocked areas · {len(hz.edges)} blocked passages"
    if fire:
        status += " · Fire active"
    return (f'<div class="sx-staff-header">{WORDMARK}<span class="sx-staff-title">Staff &amp; technical</span>'
            f'<span class="sx-status">{status}</span></div>')


def esc(s) -> str:
    return html.escape(str(s))


def css(large: bool = False) -> str:
    return CSS + DASHBOARD + (LARGE if large else "")


def banner(kind: str, icon: str, title: str, sub: str = "") -> str:   # icon argument kept for compatibility, unused
    role = ' role="alert"' if kind == "red" else ' role="status"'
    return (f'<div class="sx-banner sx-{kind}"{role}><div aria-hidden="true" class="sx-glyph">{GLYPH[kind]}</div><div class="sx-btxt">'
            f'<span class="sx-btitle">{esc(title)}</span><span class="sx-bsub">{esc(sub)}</span></div></div>')


def fire_alert(location: str) -> str:
    return (f'<div class="sx-fire-alert" role="alert"><div class="sx-fire-icon">!</div><div class="sx-fire-copy">'
            f'<div class="sx-fire-title">FIRE REPORTED · KEEP CLEAR</div><div class="sx-fire-sub">'
            f'{esc(location)} is marked as the fire location. Follow the green route and avoid the red danger zone. '
            'If you see immediate danger, call emergency services.</div></div></div>')


def safety_html() -> str:
    return ("<section class='sx-safety'><h3>For your safety</h3><ul>"
            "<li><b>Do not use the lift.</b> Use a safe stair route.</li>"
            "<li>Do not stop to collect belongings.</li>"
            "<li>Do not re-enter after leaving.</li>"
            "<li>Follow staff directions and posted exit signs.</li>"
            "</ul></section>")


def legend_html(details=False) -> str:
    fixtures = "<span class='sx-key'><b class='haz'>EXT</b> Extinguisher</span>" if details else ""
    return ("<div class='sx-legend'>"
            "<span class='sx-key'><b class='here'></b> Your location</span>"
            "<span class='sx-key'><b>EXIT</b> Exit</span>"
            "<span class='sx-key'><b class='haz'>!</b> Blocked or hazardous</span>"
            "<span class='sx-key'><span style='width:26px;border-top:3px dashed #B5F464'></span> Route</span>"
            + fixtures + "</div>")


def floor_strip(floors, current) -> str:
    labels = [f"<strong>{floor_name(f)}</strong>" if f == current else floor_name(f) for f in floors]
    return '<div class="sx-floors">' + " → ".join(labels) + "</div>"


def hero(kind: str, kicker: str, headline: str, chips=(), note: str = "") -> str:
    meta = "".join(f"<span>{esc(t)}</span>" for _, t in chips)
    return (f'<div class="sx-hero sx-h-{kind}"><div class="sx-kicker">{esc(kicker)}</div>'
            f'<div class="sx-headline">{esc(headline)}</div><div class="sx-meta">{meta}</div>'
            + (f'<div class="sx-note">{esc(note)}</div>' if note else "") + "</div>")


def steps_html(steps) -> str:
    items = "".join(
        f'<div class="sx-step {s["kind"]}"><span class="sx-num" aria-hidden="true"></span>'
        f'<div><div class="sx-st">{esc(s["title"])}</div>'
        f'<div class="sx-sd">{esc(s["detail"])}</div></div></div>' for s in steps)
    return f'<div class="sx-steps">{items}</div>' if items else ""


def calls_html(numbers) -> str:
    return "".join(f'<a class="sx-call" href="tel:{n}">{esc(name)}<b>{n}</b></a>' for _, name, n in numbers)


def tips_html(tips) -> str:
    return '<div class="sx-tip">' + " &nbsp;•&nbsp; ".join(esc(t) for t in tips) + "</div>"


def stat_card(value, label: str, kind: str) -> str:
    return f'<div class="sx-stat sx-s-{kind}"><b>{esc(value)}</b>{esc(label)}</div>'


def exit_rows(rows) -> str:
    return "".join(f'<div class="sx-exit sx-e-{r["kind"]}"><div><div class="t">{esc(r["name"])}</div><div>{esc(r["status"])}</div></div>'
                   f'<div class="r">{esc(r["right"])}</div></div>' for r in rows)
