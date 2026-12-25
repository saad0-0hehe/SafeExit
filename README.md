# SafeExit — Smart Indoor Emergency Evacuation Planner
CS-322 Design and Analysis of Algorithms · Group 5

A prototype that models a hypothetical multi-storey office building as a weighted graph and finds
evacuation routes that avoid hazards. Academic demonstration only — not certified life-safety guidance.

## Run locally
```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Structure
| File | Purpose |
|---|---|
| `safeexit/building.py` | Builds the floor plan graph with rooms, passages, stairs and five ground-floor exits |
| `safeexit/layout.py` | Shared stepped footprint, wing geometry, and hall-facing and rear rooms |
| `safeexit/heap.py` | Binary min-heap written from scratch |
| `safeexit/algorithms.py` | BFS, DFS, Dijkstra, A*, multi-source Dijkstra, directions |
| `safeexit/hazards.py` | Blocked areas/passages and localised fire zones |
| `safeexit/scenarios.py` | The demonstration scenarios (4 from the proposal + a cut-off wing) |
| `safeexit/analysis.py` | Per-room evacuation table, Dijkstra-vs-A* comparison, scalability benchmark |
| `safeexit/plan.py`, `floorplan.py` | Floor-plan style map (walls, doors, exit signs, dashed route, muster point) and tap-to-place logic |
| `safeexit/viz.py` | Graph view and animated 3D view |
| `safeexit/state.py` | Shared app state (placement, hazards, demo scenarios) |
| `pages/1_Staff_and_technical.py` | Hidden staff page: demo scenarios, all exits, building status, algorithm comparison, benchmark |
| `safeexit/guidance.py` | Plain-language steps, status (green/yellow/red), emergency numbers |
| `safeexit/ui.py` | CSS (animations) and HTML cards for the dashboard |
| `app.py` | Streamlit interface |

## Design notes
* **Graph**: the default four-floor plan has a stepped south frontage, west and east wings, twelve rooms across the north and south suites plus three wing rooms, and three stair cores. Selected suites have connecting doors. Five exits are available on the ground floor. Vertices are rooms, corridor junctions, stairs and exits. Edges follow the actual doorway and passage geometry.
  Weights: `length` (m) and `time` (s; stairs 0.7 m/s, corridors 1.4 m/s, doors 1.2 m/s).
* **Hazards** never modify the graph; algorithms skip blocked vertices/edges, so scenarios are cheap to switch.
* **A\*** heuristic = straight-line distance + one stair flight (9 m) per floor of difference; divided by the max speed for time.
  It is admissible and consistent so A* returns the same optimum as Dijkstra.
* **Multi-source Dijkstra** from all exits gives every room's status in one O((V+E) log V) pass.
* Only the standard library plus NetworkX is used for the graph; all search algorithms and the heap are our own code.

## Using the dashboard
1. **Choose floor** above the map.
2. **Tap the map** where you are - a pin appears.
3. **Find exit route** - a dashed green route, the steps and the muster point appear.
* Select **1×**, **2×** or **5×** to play the walking guide in either view. Use **Pause** to stop and select a speed to resume. Playback speed only affects the animation.
* **Report a hazard**: tap rooms/corridors to block them (tap again to unblock), or tap where the fire is. The route updates; yellow = rerouted, red = no safe route.
* **Listen to directions** uses the browser’s English voices. Choose a narrator next to the playback button. Available voices depend on the device.
* On a multi-floor route, tap the highlighted stairwell or use **Continue to** to view the next floor. The directions show the current floor's steps.
* **Map details** shows other room names and safety equipment while following a route. The 3D cutaway shows every floor with walls, open doors and two-flight stairs. The blue outline marks the selected floor. The green route follows the stair flights and landings.
* A reported fire opens a persistent animated red alert and attempts to start a play/stop siren immediately. Some browsers block automatic audio; the visible **Play alarm** control lets the user enable it.
* The floor plan marks lift locations for orientation. Lifts are deliberately excluded from every evacuation route.
* The collapsible safety panel includes the no-lift warning and PASS extinguisher steps, with conditions for when to evacuate instead.
* **Change my location** returns to map placement while retaining reported hazards.
* Top bar: Floor plan / 3D view switch and the three emergency call buttons (Rescue 1122, Police 15, Fire 16 - edit in `safeexit/guidance.py`).
* Options inside the report menu: avoid stairs, larger text.
* `http://localhost:8501/?loc=L1_N2` opens with you already placed and the route shown (one QR code per room).
* Open the sidebar at the top left to switch between **Exit guide** and **Staff & technical**.
