"""The thin black parts: the panels and the trim. They print flat and bend into pockets.

A panel is nearly a piece of a cylinder: unrolled, no distance on it changes by more than
about 1 % (skin.unroll). The strips round the nose and the tail change by up to 2 %. So a panel
prints flat, without the steps that layers draw on a sloping surface. A few layers of PETG bend
to the shape of the car, and glue holds them in a pocket.

The outer face is on top. The owner has only the textured sheet: on the bed, the glass would
come out rough. The rough side is the one with the glue.

The edges are cut at `Panel.draft`: the outer face is the larger one. The panel and the upper
edge of its pocket in the standing body are both steep enough to print without support. A panel
leans inwards, and 25 degrees are enough; the lower flank leans outwards and needs 50.
"""

from functools import cache
from itertools import pairwise

import numpy as np
import shapely.affinity
from build123d import Face, Part, Plane, Polyline, Pos, Rot, Shell, Solid, Wire, extrude, make_face
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry

from . import body
from . import params as P
from .car import Band, Car, Panel
from .skin import skin, unroll
from .surface import closed, inside

GLUE = 0.1  # under a panel (mm)
SECTION = 2.5  # between the sections of a strip's cutting tool (mm)
LOWER_DRAFT = 25.0  # of the lower edge of a strip, which faces up in its pocket (degrees)
CLEAR = 0.15  # between the panel and the edge of its pocket, all round
STEP = 0.8  # between the points of an outline that is laid flat (mm)
FINE = 0.02  # how far the straight edges of a cutting tool may leave the outline (mm)
LONG = 6.0  # the longest of these edges (mm): the skin curves under them
# A cutting tool has edges at the draft from BELOW under the floor to OVER above the skin (mm).
# Then it goes straight on by ENDS, up and down: its ends are flat from edge to edge, but a
# panel is up to 3.5 mm higher in the middle, and the windscreen is hollow near its base
BELOW, OVER, ENDS = 0.2, 0.3, 6.0
CRUMB = 0.05  # smaller pieces of a layer are left out (mm2)
GROOVE = (P.MIN_GAP, P.LAYER)  # width and depth of the lines in the outer face


def thick(panel: Panel | Band) -> float:
    return P.layers(panel.layers)


def depth(panel: Panel | Band) -> float:
    """Of the pocket."""
    return thick(panel) + GLUE


def _shrink(panel: Panel | Band, h: float) -> float:
    """How much smaller the panel is all round, h under its outer face."""
    return h * np.tan(np.radians(panel.draft))


def polygons(shape: BaseGeometry) -> list[Polygon]:
    return [g for g in getattr(shape, "geoms", [shape]) if isinstance(g, Polygon)
            and not g.is_empty]


def _rounded(shape: Polygon, r: float) -> Polygon:
    """No corner sharper than the radius r, neither outwards nor inwards."""
    return shape.buffer(-r).buffer(2 * r).buffer(-r)


def _in_view(car: Car, view: str, points) -> list[tuple[float, float]]:
    """Real x, z (or x, y) -> the coordinates of the view (printed mm)."""
    points = [(car.mm(a), car.mm(b)) for a, b in points]
    if view.startswith("around"):
        return [(skin(car).turned(view, x, z), z) for x, z in points]
    return points


def edges(car: Car, band: Band):
    """The lower and the upper edge of a strip as functions of the first coordinate of its
    view, and the range of that coordinate (printed mm)."""
    curves, low, high = [], -np.inf, np.inf
    for points in (band.lower, band.upper):
        a, z = np.array(_in_view(car, band.view, points)).T
        if not band.pair:  # the other half: smooth across the centre line
            a, z = np.r_[-a[:0:-1], a], np.r_[z[:0:-1], z]
        curves.append(PchipInterpolator(a, z))
        low, high = max(low, a[0]), min(high, a[-1])
    return *curves, low, high


@cache
def outline(car: Car, panel: Panel | Band) -> Polygon:
    """The edge of the pocket in the view of the panel (printed mm), counter-clockwise."""
    if isinstance(panel, Band):
        lower, upper, low, high = edges(car, panel)
        a = np.linspace(low, high, round((high - low) / STEP) + 1)
        return Polygon([*zip(a, lower(a)), *zip(a[::-1], upper(a[::-1]))])
    points = _in_view(car, panel.view, panel.outline)
    if not panel.pair:  # the other half
        points += [(x, -y) for x, y in points[::-1] if y > 0]
    # the lowest ring of the cutting tool is smaller than the outline by _shrink(): a corner
    # must be rounder than that, or the ring folds over itself
    corner = max(0.6, _shrink(panel, depth(panel) + BELOW) + 0.1)
    shape = _rounded(Polygon(points), corner)
    if shape.geom_type != "Polygon" or shape.is_empty:
        raise ValueError(f"{panel.name} is too narrow to print at 1:{car.scale:g}")
    return shapely.geometry.polygon.orient(shape)


@cache
def _no_skin(car: Car, view: str) -> BaseGeometry:
    """Where the body has no skin, in the view: under its lower edge and in the arches."""
    if view == "from_top":
        return Polygon()
    edge = [(row[0], row[-1]) for row in car.lines]
    if view == "around_front":
        edge, arches = [p for p in edge if p[0] <= car.axles[0]], car.arches[:1]
    elif view == "around_rear":
        edge, arches = [p for p in edge[::-1] if p[0] >= car.axles[1]], car.arches[1:]
    else:
        arches = car.arches
    line = _in_view(car, view, edge)
    out = [Polygon([*line, (line[-1][0], -5), (line[0][0], -5)])]
    for x, z, r in arches:
        ring = Point(x, z).buffer(r, 32).exterior.coords[:-1]
        out.append(Polygon(_in_view(car, view, ring)).buffer(0))
    if view != "from_side":
        out += [shapely.affinity.scale(shape, -1, 1, origin=(0, 0)) for shape in out]
    return shapely.union_all(out)


def visible(car: Car, panel: Panel | Band) -> Polygon:
    """The part of the outline where the body has a skin: the shape of the panel itself."""
    rest = outline(car, panel).difference(_no_skin(car, panel.view))
    return shapely.geometry.polygon.orient(max(polygons(rest), key=lambda part: part.area))


def _corners(shape: Polygon) -> np.ndarray:
    return np.array(shape.exterior.coords[:-1])


def _even(shape: Polygon) -> np.ndarray:
    """Points about STEP apart: unroll() compares distances, and very short ones say little."""
    ring = shape.exterior
    count = round(ring.length / STEP)
    return np.array([ring.interpolate(k / count, normalized=True).coords[0]
                     for k in range(count)])


def _window_tool(car: Car, panel: Panel) -> Solid:
    """A solid that crosses the skin along the outline, with edges at the draft."""
    surface = skin(car)
    points = _corners(outline(car, panel).simplify(FINE).segmentize(LONG))
    lift = getattr(surface, panel.view)
    on = np.array([lift(a, b) for a, b in points])
    normal = np.array([surface.normal(panel.view, a, b) for a, b in points])
    ahead = np.roll(on, -1, axis=0) - on
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    across = np.cross(ahead + np.roll(ahead, 1, axis=0), normal)  # halves the angle
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    if np.sum(across * (on - on.mean(axis=0))) < 0:  # it points out of the panel
        across = -across
    slope = _shrink(panel, 1)
    floor, above = (on + h * (normal + slope * across) for h in (-depth(panel) - BELOW, OVER))
    straight = normal.mean(axis=0)
    straight *= ENDS / np.linalg.norm(straight)
    rings = [above + straight, above, floor, floor - straight]
    n, triangles = len(points), []
    for high, low in pairwise(rings):
        for k in range(n):
            m = (k + 1) % n
            triangles += [(high[k], high[m], low[k]), (high[m], low[m], low[k])]
    top, bottom = rings[0], rings[-1]
    index = {tuple(p): k for k, p in enumerate(points)}
    for t in shapely.constrained_delaunay_triangles(Polygon(points)).geoms:
        a, b, c = (index[p] for p in t.exterior.coords[:3])
        triangles += [(top[a], top[b], top[c]), (bottom[a], bottom[b], bottom[c])]
    return Solid(Shell([Face(Wire.make_polygon([tuple(p) for p in t], close=True))
                        for t in triangles]))


def _band_tool(car: Car, band: Band) -> Solid:
    """A solid that crosses the skin along a strip: upright sections, joined by smooth
    surfaces. In a section, both edges lean from the normal of the skin towards the middle of
    the strip, the upper one by the draft."""
    surface = skin(car)
    lift = getattr(surface, band.view)
    lower, upper, low, high = edges(car, band)
    up, down = (np.tan(np.radians(d)) for d in (band.draft, LOWER_DRAFT))
    wires = []
    for a in np.linspace(low, high, max(5, round((high - low) / SECTION) + 1)):
        points = np.array([lift(a, z) for z in np.linspace(float(lower(a)), float(upper(a)), 9)])
        first, last = points[0], points[-1]
        axis = np.array([first[0], 0, 0]) if band.view == "from_side" else np.array(
            [surface.axis[band.view], 0, 0])
        away = (points[4] - axis) * [1, 1, 0]
        away /= np.linalg.norm(away)
        # in the upright plane of the section: along the skin, upwards, and out of the car
        height = np.linalg.norm([(last - first) @ away, last[2] - first[2]])
        along = (away * ((last - first) @ away) + [0, 0, last[2] - first[2]]) / height
        out = away * along[2] - [0, 0, along @ away]
        # inwards past the floor, but not so far that the two edges meet
        deep = min(4 * depth(band), (height - 0.1) / (up + down))
        if deep < 1.2 * depth(band):
            raise ValueError(f"{band.name} is too narrow to print at 1:{car.scale:g}")
        over = ((points - first) @ out).max() + OVER
        corners = ((deep * down, -deep), (height - deep * up, -deep),
                   (height + over * up, over), (-over * down, over))
        wires.append(Wire.make_polygon([tuple(first + s * along + n * out) for s, n in corners],
                                       close=True))
    solid = Solid.loft(wires)
    return solid if solid.volume > 0 else Solid.loft(wires[::-1])


@cache
def _floor(car: Car, deep: float) -> Solid:
    """The body up to the floor of the pockets of this depth."""
    return closed(inside(body.grid(car), deep))


@cache
def pocket(car: Car, panel: Panel | Band) -> Part:
    """What the pocket takes from the body (on the left side, for a pair), a little higher
    than the skin."""
    tool = _band_tool if isinstance(panel, Band) else _window_tool
    return Part() + tool(car, panel) - _floor(car, depth(panel))


@cache
def pockets(car: Car) -> Part:
    out = Part()
    for panel in car.panels:
        cut = pocket(car, panel)
        out += [cut, cut.mirror(Plane.XZ)] if panel.pair else cut
    return out


def half_way(car: Car, panel: Panel | Band):
    """The function that puts a point of the view on the middle of the pane in its pocket."""
    surface = skin(car)
    lift = getattr(surface, panel.view)
    return lambda a, b: lift(a, b) - depth(panel) / 2 * surface.normal(panel.view, a, b)


@cache
def flat(car: Car, panel: Panel | Band):
    """The function that lays the panel flat, and the strain that bending it back needs.

    A pane bends about the middle of its thickness: its outer face stretches, its inner face
    shrinks. So the surface to unroll is the one half-way down the pocket. Unrolled from the
    skin, the windscreen, which turns by up to 84 degrees, was 0.4 mm too wide."""
    return unroll(_even(visible(car, panel)), half_way(car, panel), 3 * STEP)


@cache
def pane(car: Car, panel: Panel | Band, right: bool = False) -> Part:
    """A pane as it prints: the outer face on top. `right`: the right one of a pair."""
    to_flat, _ = flat(car, panel)
    # just inside the points that were laid flat: the function knows nothing outside them
    known = Polygon(_even(visible(car, panel))).buffer(-FINE, join_style="mitre")
    shape = Polygon(to_flat(_corners(known.segmentize(STEP))))
    shape = shape.buffer(FINE - CLEAR, join_style="mitre").simplify(FINE / 2)
    # one step for each layer, as it prints: a tapered extrusion fails where a strip is thin
    layers = []
    for k in range(panel.layers):
        step = shape.buffer(-_shrink(panel, (k + 0.5) * P.LAYER) if k else 0, join_style="mitre")
        for piece in polygons(step):
            if piece.area > CRUMB:
                face = make_face(Polyline(*[(*p, 0) for p in piece.exterior.coords[:-1]],
                                          close=True))
                layers.append(Pos(0, 0, k * P.LAYER)
                              * extrude(face, amount=P.LAYER, dir=(0, 0, 1)))
    part = Part() + layers
    wide, deep = GROOVE
    for line in panel.lines:
        dense = LineString([[car.mm(v) for v in p] for p in line]).segmentize(STEP)
        path = LineString(to_flat(np.array(dense.coords))).buffer(wide / 2, cap_style="flat")
        cut = make_face(Polyline(*[(*p, 0) for p in path.exterior.coords[:-1]], close=True))
        part -= extrude(cut, amount=deep, dir=(0, 0, 1))
    # Now the outer face is at z = 0. From outside, the left flank has the front of the car on
    # its right; seen from the inside, as here from above, on its left, as x runs.
    if right:
        part = part.mirror(Plane.YZ)
    part = Pos(0, 0, thick(panel)) * Rot(180, 0, 0) * part  # turned over: the outer face on top
    centre = part.bounding_box().center()
    return Pos(-centre.X, -centre.Y, 0) * part


@cache
def fitted(car: Car, panel: Panel | Band) -> Part:
    """The pane in its pocket, for the renders: exactly the space of the pocket."""
    part = pocket(car, panel) & body.full(car)
    return part if panel.view == "from_top" else part - body.arches(car)
