"""Fixed furniture layouts for the 3D cutaway, in the floor plan's coordinates."""
from .architecture import box_mesh


def _clearance_boxes(G, room):
    """Reserve a strip around every possible passage, including the door swing."""
    scale = G.graph["scale"]
    for edge in G[room.node].values():
        points = edge["points"]
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            margin = .85 * scale
            yield (min(x0, x1) - margin, min(y0, y1) - margin,
                   max(x0, x1) + margin, max(y0, y1) + margin)
        if edge["portal"]:
            x, y, orientation = edge["portal"]
            # Door leaves open perpendicular to the wall. Reserve the opening's
            # full width and the swing depth on both sides of the threshold.
            dx, dy = (1.2, 1.95) if orientation == "h" else (1.95, 1.2)
            yield x - dx * scale, y - dy * scale, x + dx * scale, y + dy * scale


def _overlaps(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def furniture_layout(G, room):
    """Fit a table or up to two workstations against the room's outer walls."""
    if room.kind != "room" or room.label in ("Store", "West store", "Archive"):
        return
    scale = G.graph["scale"]
    occupied = list(_clearance_boxes(G, room))
    communal = room.label in ("Meeting room", "Conference room", "Training room", "Break room",
                              "Meeting suite", "Library", "Lab", "Workshop")
    choices = [("table", 2.8, 2.6, 1)] if communal else []
    choices.append(("desk", 2.05, 1.85, 2))
    for kind, width, depth, limit in choices:
        half_w, half_d = width * scale / 2, depth * scale / 2
        inset = .45 * scale
        left, right = room.x0 + inset + half_w, room.x1 - inset - half_w
        bottom, top = room.y0 + inset + half_d, room.y1 - inset - half_d
        if left > right or bottom > top:
            continue
        count = 0
        for x, y, facing in ((left, top, 1), (right, top, 1), (right, bottom, -1), (left, bottom, -1)):
            bounds = (x - half_w, y - half_d, x + half_w, y + half_d)
            if any(_overlaps(bounds, other) for other in occupied):
                continue
            yield kind, x, y, facing
            occupied.append(bounds)
            count += 1
            if count == limit:
                return
        if count:
            return


def _chair(meshes, x, y, z, scale, height, facing):
    """A padded chair with a pedestal, a seat and a backrest."""
    def part(mesh, width, depth, offset, bottom, top):
        half_w, half_d = width * scale / 2, depth * scale / 2
        cy = y + offset * scale * facing
        box_mesh(*meshes[mesh], x - half_w, cy - half_d, x + half_w, cy + half_d,
                 z + bottom * height, z + top * height)

    part("metal", .55, .55, 0, 0, .012)
    part("metal", .14, .14, 0, .012, .06)
    part("chair", .66, .64, 0, .06, .078)
    part("chair", .66, .13, -.27, .078, .15)


def add_furniture(G, room, meshes, floor, height):
    """Batch the pieces by material to keep the number of Plotly traces small."""
    scale = G.graph["scale"]
    z = floor * height
    for kind, x, y, facing in furniture_layout(G, room):
        desk = kind == "desk"
        half_w, half_d = (1.0, .47) if desk else (1.4, .56)
        cy = y + .44 * scale * facing if desk else y
        box_mesh(*meshes[kind], x - half_w * scale, cy - half_d * scale,
                 x + half_w * scale, cy + half_d * scale, z + .1 * height, z + .117 * height)
        for side in (-1, 1):
            leg_x = x + side * (half_w - .16) * scale
            box_mesh(*meshes["metal"], leg_x - .07 * scale, cy - (half_d - .1) * scale,
                     leg_x + .07 * scale, cy + (half_d - .1) * scale, z, z + .1 * height)
        if desk:
            _chair(meshes, x, y - .54 * scale * facing, z, scale, height, facing)
            # A small monitor and stand make the workstations distinct from meeting tables.
            screen_y = cy + .22 * scale * facing
            box_mesh(*meshes["metal"], x - .09 * scale, screen_y - .09 * scale,
                     x + .09 * scale, screen_y + .09 * scale, z + .117 * height, z + .14 * height)
            box_mesh(*meshes["metal"], x - .42 * scale, screen_y - .06 * scale,
                     x + .42 * scale, screen_y + .06 * scale, z + .14 * height, z + .20 * height)
        else:
            for side in (-1, 1):
                for row in (-1, 1):
                    _chair(meshes, x + side * .72 * scale, y + row * .94 * scale, z, scale, height, -row)
