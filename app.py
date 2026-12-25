"""SafeExit - emergency exit guide (home screen).   Run:  streamlit run app.py
Tip: http://localhost:8501/?loc=L1_N2  (e.g. a QR code on a room door) opens with you already placed and the route shown."""
import json

import streamlit as st
import streamlit.components.v1 as components

from safeexit import guidance, ui
from safeexit.algorithms import astar
from safeexit.building import floor_name
from safeexit.plan import plan_figure
from safeexit.state import (FIRE_SIZES, PLAN, S, VIEW3D, apply_tap, change_location, clear_hazards, current_hazard, find_route, get_building,
                            init_state, no_stairs, put, select_floor, set_mode, sync)
from safeexit.playback import show_building

st.set_page_config(page_title="SafeExit · Emergency Exit Guide", layout="wide",
                   initial_sidebar_state="collapsed")
init_state()
# A map selection arrives after the floor widget has been rendered.
if S.get("w_floor") != S.floor:
    S.w_floor = S.floor
G = get_building(S.n_floors, S.n_bays)
st.markdown(ui.css(S.large_text), unsafe_allow_html=True)
ui.sidebar()

# ------------------------------------------------------------------ top row: title · view · call buttons (nothing else)
t1, t2, t3 = st.columns([3, 4, 5], vertical_alignment="center")
t1.markdown(ui.WORDMARK, unsafe_allow_html=True)
t2.radio("View", [PLAN, VIEW3D], index=[PLAN, VIEW3D].index(S.view), horizontal=True,
         key="w_view", on_change=sync, args=("view",), label_visibility="collapsed")
t3.markdown(f'<div class="sx-top">{ui.calls_html(guidance.EMERGENCY_NUMBERS)}</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ work out what to show
hz, fire = current_hazard(G)
blocked_stairs = no_stairs(G)
route_hz = hz.merged(blocked_stairs)
res = astar(G, S.start, None, route_hz, "time") if (S.route_on and S.start) else None
base = astar(G, S.start, None, blocked_stairs, "time") if res else None
n_haz = len(S.blocked_nodes) + (1 if S.fire_on else 0)
haz_note = f" · {n_haz} warning{'s' if n_haz != 1 else ''} on the map" if n_haz else ""

path = res.path if res and res.found else []
via = guidance.floors_on_route(G, path)
directions = guidance.floor_steps(G, path, S.floor) if S.view == PLAN else guidance.steps(G, path, compact=True)
if res:
    kind, headline, sub = guidance.status_for(res, base, not hz.is_empty(), S.step_free)

if S.mode == "block":
    banner = ui.banner("yellow", "", "Report a blockage", "Select blocked rooms or corridors. Tap again to reopen.")
elif S.mode == "fire":
    banner = ui.banner("red", "", "Report a fire", "Select the fire location on the plan.")
elif res is not None:
    if path and directions:
        first = directions[0]
        instruction = f"{first['title']} {first['detail']}"
        status = "Next step" if kind == "green" else headline
        banner = ui.banner(kind, "", status + haz_note, instruction)
    elif path:
        banner = ui.banner("blue", "", "Route on another floor", f"Select {floor_name(via[0])} to follow the route.")
    else:
        banner = ui.banner(kind, "", headline, sub)
elif S.view == VIEW3D:
    banner = ui.banner("blue", "", "3D view", "Switch to Floor plan to select your location.")
elif S.start:
    banner = ui.banner("blue", "", "Your location" + haz_note, f"{floor_name(G.nodes[S.start]['floor'])} · {guidance.short_label(G, S.start)}")
else:
    banner = ui.banner("blue", "", "Your location" + haz_note, "Select your location on the map.")


if fire:
    fire_location = G.nodes[fire[0]]["label"]
    fire_token = json.dumps(S.fire_token or fire[0])
    st.markdown(ui.fire_alert(fire_location), unsafe_allow_html=True)
    components.html("""<div style="font:600 14px Arial,Helvetica,sans-serif;color:#F6F8F6;display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <button id="alarm" aria-pressed="true" style="border:1px solid #8f0018;border-radius:2px;background:#c8102e;color:white;padding:10px 15px;font-weight:700;font-size:14px;cursor:pointer">■ Stop fire alarm</button>
      <span id="alarm-status" aria-live="polite">Fire alarm started for this reported fire.</span></div>
      <script>
      const button=document.getElementById('alarm'), status=document.getElementById('alarm-status');
      const muteKey='sx-fire-alarm-muted-'+__FIRE_TOKEN__;
      let ctx=null, timer=null, oscillator=null, gain=null, high=false, active=false;
      function muted(){try{return localStorage.getItem(muteKey)==='1'}catch(e){return false}}
      async function start(){const AC=window.AudioContext||window.webkitAudioContext;if(!AC){status.textContent='Audio is not supported in this browser.';return;}try{localStorage.removeItem(muteKey)}catch(e){}try{ctx=ctx||new AC();await ctx.resume();if(ctx.state!=='running'){status.textContent='Browser audio is blocked. Tap Play alarm to allow sound.';button.textContent='▶ Play alarm';button.setAttribute('aria-pressed','false');active=false;return;}oscillator=ctx.createOscillator();gain=ctx.createGain();oscillator.type='sine';oscillator.frequency.value=720;gain.gain.value=0.045;oscillator.connect(gain);gain.connect(ctx.destination);oscillator.start();timer=setInterval(()=>{high=!high;if(oscillator&&ctx)oscillator.frequency.setTargetAtTime(high?1120:720,ctx.currentTime,0.04)},430);button.textContent='■ Stop fire alarm';button.setAttribute('aria-pressed','true');status.textContent='Fire alarm is playing. Press stop to silence it.';active=true;}catch(e){status.textContent='Browser audio is blocked. Tap Play alarm to allow sound.';button.textContent='▶ Play alarm';button.setAttribute('aria-pressed','false');active=false;}}
      function stop(){if(timer){clearInterval(timer);timer=null;}if(oscillator){try{oscillator.stop()}catch(e){}oscillator=null;}if(ctx){ctx.close();ctx=null;}try{localStorage.setItem(muteKey,'1')}catch(e){}button.textContent='▶ Play alarm';button.setAttribute('aria-pressed','false');status.textContent='Alarm paused. Press Play alarm to resume.';active=false;}
      button.onclick=()=>active?stop():start();if(muted()){button.textContent='▶ Play alarm';button.setAttribute('aria-pressed','false');status.textContent='Alarm paused for this fire report. Press Play alarm to resume.';}else{start();}
      </script>""".replace("__FIRE_TOKEN__", fire_token), height=54)


def read_aloud(text):
    """Use the browser's English voices and remember the listener's choice on this device."""
    components.html(r"""
      <style>
        body { margin:0; display:flex; align-items:center; gap:8px; font: 14px "Segoe UI",Arial,sans-serif; }
        button, select { font:inherit; cursor:pointer; border-radius:2px; min-height:36px; }
        button { color:#B5F464; border:0; padding:0; background:transparent; font-weight:600; white-space:nowrap; }
        select { flex:1; min-width:0; background:#20313C; border:1px solid #52636D; color:#F6F8F6; padding:0 5px; }
        button:focus-visible, select:focus-visible { outline:2px solid #B5F464; outline-offset:-2px; }
      </style>
      <button id="speak">▶ Listen to directions</button>
      <select id="voice" aria-label="Narrator voice" title="Narrator voice"></select>
      <script>
        const speech = window.speechSynthesis;
        const button = document.getElementById("speak");
        const selector = document.getElementById("voice");
        const preference = "safeexit.voice";
        let voices = [];
        let current = null;

        function reset() {
          current = null;
          button.textContent = "▶ Listen to directions";
        }
        function stop() {
          if (current) speech.cancel();
          reset();
        }
        function loadVoices() {
          voices = speech.getVoices().filter(v => /^en(?:[-_]|$)/i.test(v.lang));
          let saved;
          try { saved = localStorage.getItem(preference); } catch {}
          const preferred = voices.find(v => v.voiceURI === saved)
            || voices.find(v => /natural|neural|premium|enhanced/i.test(v.name))
            || voices.find(v => /Google UK English|Samantha|Microsoft Zira/i.test(v.name))
            || voices.find(v => !v.default) || voices[0];
          selector.replaceChildren();
          for (const voice of voices) {
            const name = voice.name.replace(/^Microsoft /, "").replace(/ Online.*$/, "")
              .replace(/ - English \(United States\)$/, " (US)").replace(/ - English \(United Kingdom\)$/, " (UK)");
            selector.add(new Option(name, voice.voiceURI, false, voice === preferred));
          }
          if (!voices.length) selector.add(new Option("English", ""));
          selector.disabled = voices.length < 2;
        }
        if (!speech || !window.SpeechSynthesisUtterance) {
          button.disabled = true;
          button.textContent = "Voice unavailable in this browser";
          selector.hidden = true;
        } else {
          loadVoices();
          speech.addEventListener("voiceschanged", loadVoices);
          selector.onchange = () => {
            stop();
            try { localStorage.setItem(preference, selector.value); } catch {}
          };
          button.onclick = () => {
            if (current) { stop(); return; }
            const utterance = new SpeechSynthesisUtterance(__DIRECTIONS__);
            const voice = voices.find(v => v.voiceURI === selector.value);
            if (voice) utterance.voice = voice;
            utterance.lang = voice ? voice.lang : "en-US";
            utterance.rate = 1;
            utterance.onend = utterance.onerror = () => { if (current === utterance) reset(); };
            current = utterance;
            button.textContent = "■ Stop narration";
            speech.speak(utterance);
          };
          window.addEventListener("pagehide", stop);
        }
      </script>
    """.replace("__DIRECTIONS__", json.dumps(text).replace("<", r"\u003c")), height=40)


def map_controls():
    b1, b2, b3 = st.columns([2.6, 3.6, 3.1], vertical_alignment="center", gap="small")
    b1.selectbox("Choose floor", list(range(G.graph["n_floors"])), index=None, key="w_floor",
                 format_func=floor_name, on_change=select_floor, label_visibility="collapsed")
    with b2:
        if S.mode != "place":
            st.button("Done", on_click=set_mode, args=("place",), use_container_width=True, key="done", type="primary")
        else:
            with st.popover("Report a hazard", use_container_width=True):
                st.button("Mark blocked rooms / corridors", on_click=set_mode, args=("block",), use_container_width=True)
                st.button("Mark where the fire is", on_click=set_mode, args=("fire",), use_container_width=True)
                if S.fire_on:
                    st.select_slider("How big is the fire?", list(FIRE_SIZES), value=S.fire_size, key="w_fire_size",
                                     on_change=sync, args=("fire_size",))
                st.button("Clear all warnings", on_click=clear_hazards, use_container_width=True,
                          disabled=not (S.blocked_nodes or S.blocked_edges or S.fire_on))
                st.divider()
                st.toggle("Avoid stairs", value=S.step_free, key="w_step_free", on_change=sync, args=("step_free",))
                st.toggle("Larger text", value=S.large_text, key="w_large_text", on_change=sync, args=("large_text",))
    if res and S.mode == "place":
        b3.button("Change my location", on_click=change_location, use_container_width=True, key="change_location")
    else:
        b3.button("Find exit route", on_click=find_route, type="primary", use_container_width=True,
                  disabled=not S.start or S.mode != "place", key="find")


def route_panel():
    st.markdown(f'<div class="sx-desktop">{banner}</div>', unsafe_allow_html=True)
    if path:
        chips = [("", f"{res.length:.0f} m"), ("", f"About {max(res.time, 1):.0f} sec")]
        origin = f"{floor_name(G.nodes[S.start]['floor'])} · {guidance.short_label(G, S.start)}"
        st.markdown(ui.hero(kind, origin, G.nodes[res.exit]["label"], chips), unsafe_allow_html=True)
        if len(via) > 1 and S.view == PLAN:
            st.markdown(ui.floor_strip(via, S.floor), unsafe_allow_html=True)
        read_aloud(guidance.spoken(G, path))
        if S.view == PLAN and S.floor in via and S.floor != via[-1]:
            target = via[via.index(S.floor) + 1]
            st.button(f"Continue to {floor_name(target)}", on_click=put, args=("floor", target),
                      use_container_width=True)
        remaining = directions[1:] if S.mode == "place" else directions
        if remaining:
            st.markdown(ui.steps_html(remaining), unsafe_allow_html=True)
    elif res:
        st.markdown(ui.tips_html(["Stay away from blocked areas", "Call for help and give your location"]),
                    unsafe_allow_html=True)
    elif S.mode == "place":
        st.markdown(ui.safety_html(), unsafe_allow_html=True)


st.markdown(f'<div class="sx-mobile">{banner}</div>', unsafe_allow_html=True)
map_col, panel_col = st.columns([2.25, 1], gap="large")
with map_col:
    map_controls()
    if S.view == PLAN:
        fig = plan_figure(G, S.floor, hz, S.start, path, fire, height=555, details=S.details)
        event = st.plotly_chart(fig, key=f"plan_{S.floor}_{S.nonce}", on_select="rerun",
                                selection_mode="points", theme=None,
                                config={"displayModeBar": False, "scrollZoom": False, "doubleClick": False})
        points = event.selection.points if event and event.selection else []
        if points:
            apply_tap(S, G, S.floor, points[0]["x"], points[0]["y"], path)
            S.nonce += 1
            st.rerun()
        legend, details = st.columns([2, 1], vertical_alignment="center")
        legend.markdown(ui.legend_html(S.details), unsafe_allow_html=True)
        details.toggle("Map details" if path else "Show safety equipment", value=S.details,
                       key="w_details", on_change=sync, args=("details",))
    else:
        st.toggle("Cutaway view", value=S.xray, key="w_xray", on_change=sync, args=("xray",))
        if S.xray:
            st.caption(f"Blue outline · {floor_name(S.floor)}" + ("   |   Green line · Exit route" if path else ""))
        show_building(G, hz, path, S.start, xray=S.xray, fire=fire, selected_floor=S.floor,
                      key="guide_model", height=575)
        st.caption("Drag to rotate. Select 1×, 2× or 5× to play the route." if path else "Drag to rotate.")
with panel_col:
    route_panel()

with st.expander("Safety guidance and fire extinguisher use", expanded=False):
    if res or S.mode != "place":
        st.markdown(ui.safety_html(), unsafe_allow_html=True)
    st.markdown("""
**Only consider an extinguisher when the fire is small and contained, everyone has been alerted, help is being called, smoke is not putting you at risk, and you have a clear exit behind you. If any condition is not true, leave and close the door behind you.**

**PASS:** **P**ull the pin · **A**im low at the base of the fire · **S**queeze the lever · **S**weep side to side.

If the fire grows or one extinguisher does not put it out, evacuate immediately. Never use the lift during a fire. [US Fire Administration extinguisher guidance](https://www.usfa.fema.gov/prevention/home-fires/prepare-for-fire/fire-extinguishers/).
""")

st.caption("Academic prototype with a hypothetical building — not a certified life-safety system. In a real emergency follow staff "
           "instructions and official signs, and call the emergency services.")
