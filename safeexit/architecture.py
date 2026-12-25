"""3D geometry for the open building model, derived from the 2D floor plan."""
from collections import defaultdict
from dataclasses import dataclass

from .floorplan import door_gaps, windows


def add_quad(verts, tris, p0, p1, p2, p3):
    base = len(verts)
    verts.extend((p0, p1, p2, p3))
    tris.extend(((base, base + 1, base + 2), (base, base + 2, base + 3)))


def box_mesh(verts, tris, x0, y0, x1, y1, z0, z1):
    """Four sides and a top for a box resting on a slab."""
    add_quad(verts, tris, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
    add_quad(verts, tris, (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
    add_quad(verts, tris, (x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1))
    add_quad(verts, tris, (x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))
    add_quad(verts, tris, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))


def _span(a, b, c, d):
    """Represent an axis-aligned segment by its fixed coordinate and its interval."""
    return ((True, b), a, c) if b == d else ((False, a), b, d)


def wall_segments(G, floor, rects):
    """Merge shared room boundaries and subtract the actual openings on this floor."""
    lines = defaultdict(list)
    for r in rects:
        if r.kind == "corridor":
            continue
        for x in (r.x0, r.x1):
            lines[False, x].append((r.y0, r.y1))
        for y in (r.y0, r.y1):
            lines[True, y].append((r.x0, r.x1))
    ring = G.graph["outline"]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        axis, lo, hi = _span(*a, *b)
        lines[axis].append((min(lo, hi), max(lo, hi)))
    gaps = defaultdict(list)
    for gap in door_gaps(G, floor, rects) + windows(G, rects):
        axis, lo, hi = _span(*gap)
        gaps[axis].append((lo, hi))
    for axis, spans in lines.items():
        merged = []
        for lo, hi in sorted(spans):
            if merged and lo <= merged[-1][1] + 1e-8:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
            else:
                merged.append((lo, hi))
        for lo, hi in merged:
            for left, right in sorted(gaps[axis]):
                if right <= lo or left >= hi:
                    continue
                if lo < left:
                    yield axis, lo, left
                lo = max(lo, right)
            if lo < hi:
                yield axis, lo, hi


def _panel(mesh, axis, lo, hi, thickness, bottom, top):
    horizontal, position = axis
    a, b = position - thickness / 2, position + thickness / 2
    bounds = (lo, a, hi, b) if horizontal else (a, lo, b, hi)
    box_mesh(*mesh, *bounds, bottom, top)


def add_walls(G, floor, rects, meshes, height):
    scale = G.graph["scale"]
    z = floor * height
    top = z + height * 0.19
    for axis, lo, hi in wall_segments(G, floor, rects):
        _panel(meshes["wall"], axis, lo, hi, .24 * scale, z, top)
    for window in windows(G, rects):
        axis, lo, hi = _span(*window)
        sill = z + height * .07
        _panel(meshes["wall"], axis, lo, hi, .24 * scale, z, sill)
        _panel(meshes["glass"], axis, lo, hi, .09 * scale, sill, top)
    for u, v, edge in G.edges(data=True):
        if not edge["portal"] or G.nodes[u]["floor"] != floor or G.nodes[v]["floor"] != floor:
            continue
        x, y, orientation = edge["portal"]
        horizontal = orientation == "h"
        center, fixed = (x, y) if horizontal else (y, x)
        half = 1.05 * scale
        # The jambs sit outside the opening. The leaf is hinged at one jamb
        # and swings clear of the passage centre, into the room or outside.
        for jamb in (center - half, center + half):
            _panel(meshes["frame"], (horizontal, fixed), jamb - .08 * scale, jamb + .08 * scale,
                   .32 * scale, z, top)
        if edge["kind"] == "corridor":
            continue
        destination = next((G.nodes[n] for n in (u, v) if G.nodes[n]["kind"] in ("exit", "room")), G.nodes[u])
        direction = 1 if destination["y" if horizontal else "x"] > fixed else -1
        end = fixed + direction * 1.85 * scale
        leaf = meshes["exit"] if edge["kind"] == "exit" else meshes["door"]
        hinge = (not horizontal, center - half)
        _panel(leaf, hinge, min(fixed, end), max(fixed, end),
               .13 * scale, z, top - .025 * height)
        handle = end - direction * .22 * scale
        _panel(meshes["frame"], hinge, handle - .12 * scale, handle + .12 * scale,
               .34 * scale, z + .075 * height, z + .095 * height)


@dataclass(frozen=True)
class Stairwell:
    """Two parallel flights with a shared half-landing, oriented along the long axis."""
    box: tuple
    height: float

    def point(self, length, across, z):
        x0, y0, x1, y1 = self.box
        if x1 - x0 >= y1 - y0:
            return (x0 + length * (x1 - x0), y0 + across * (y1 - y0), z)
        return (x0 + across * (x1 - x0), y0 + length * (y1 - y0), z)

    def path(self, z):
        """Flight centre lines shared by the route and its walking animation."""
        mid = z + self.height / 2
        return [self.point(.50, .31, z), self.point(.84, .31, mid),
                self.point(.84, .69, mid), self.point(.50, .69, z + self.height)]

    def add(self, meshes, rails, floor, levels):
        z = floor * self.height
        # Leave a well in the slab above the flights, with access at the centre.
        end = 1 if floor == 0 else .50
        box_mesh(*meshes["stair"], *self.point(0, 0, z)[:2], *self.point(end, 1, z)[:2],
                 z - .04 * self.height, z)
        if floor == levels - 1:
            return
        mid = z + self.height / 2
        box_mesh(*meshes["stair"], *self.point(.84, .12, mid)[:2], *self.point(.98, .88, mid)[:2],
                 mid - .04 * self.height, mid)
        count = 9
        for start, finish, left, right, base in ((.50, .84, .12, .49, z), (.84, .50, .51, .88, mid)):
            for i in range(count):
                a = start + (finish - start) * i / count
                b = start + (finish - start) * (i + 1) / count
                lower = base + i * self.height / (2 * count)
                upper = lower + self.height / (2 * count)
                add_quad(*meshes["riser"], self.point(a, left, lower), self.point(a, right, lower),
                         self.point(a, right, upper), self.point(a, left, upper))
                add_quad(*meshes["stair"], self.point(a, left, upper), self.point(b, left, upper),
                         self.point(b, right, upper), self.point(a, right, upper))
            # Close the sides under the steps with a sloping stringer.
            for side in (left, right):
                add_quad(*meshes["riser"], self.point(start, side, base),
                         self.point(finish, side, base + self.height / 2),
                         self.point(finish, side, base + .45 * self.height),
                         self.point(start, side, base - .05 * self.height))
            for side in (left, right):
                posts = []
                for t in (0, .5, 1):
                    length = start + (finish - start) * t
                    level = base + t * self.height / 2
                    foot = self.point(length, side, level)
                    head = self.point(length, side, level + .10 * self.height)
                    rails.append((foot, head))
                    posts.append(head)
                rails.append(posts)
        rails.append((self.point(.84, .12, mid + .10 * self.height),
                      self.point(.84, .88, mid + .10 * self.height)))
