"""The windows: thin black panes that print flat and bend into pockets in the body.

A window is nearly a piece of a cylinder: unrolled, no distance on it changes by more than
about 1 % (skin.unroll). So a pane prints flat, without the steps that layers draw on a sloping
surface. Three layers of PETG bend to the shape of the car, and glue holds them in a pocket.

The outer face is on top. The owner has only the textured sheet: on the bed, the glass would
come out rough. The rough side is the one with the glue.

The edges are cut at DRAFT: the outer face is the larger one. The pane and the upper edge of a
pocket in the flank of the body are both steep enough to print without support.
"""

from functools import cache

import numpy as np
import shapely
from build123d import Face, Part, Plane, Polyline, Pos, Rot, Shell, Solid, Wire, extrude, make_face
from shapely.geometry import LineString, Polygon

from . import body
from . import params as P
from .car import Car, Window
from .skin import skin, unroll
from .surface import closed, inside

THICK = P.layers(3)  # 0.6 mm: it bends, and it is not transparent
GLUE = 0.1  # under the pane
DEPTH = THICK + GLUE  # of a pocket
CLEAR = 0.15  # between the pane and the edge of its pocket, all round
DRAFT = 25.0  # degrees between an edge and the normal of the surface
CORNER = 0.6  # radius of the sharpest corner (mm)
STEP = 0.8  # between the points of an outline that is laid flat (mm)
FINE = 0.02  # how far the straight edges of a cutting tool may leave the outline (mm)
LONG = 6.0  # the longest of these edges (mm): the skin curves under them
# A cutting tool has edges at DRAFT from BELOW under the floor to OVER above the skin (mm).
# Then it goes straight on by ENDS, up and down: its ends are flat from edge to edge, but a
# window is up to 3.5 mm higher in the middle, and the windscreen is hollow near its base
BELOW, OVER, ENDS = 0.2, 0.3, 6.0
# at the lowest ring a corner still has a radius: CORNER > (DEPTH + BELOW) * tan(DRAFT), or the
# ring folds over itself
GROOVE = (P.MIN_GAP, P.LAYER)  # width and depth of the lines in the outer face


def _rounded(shape: Polygon) -> Polygon:
    """No corner sharper than CORNER, neither outwards nor inwards."""
    r = CORNER
    return shape.buffer(-r).buffer(2 * r).buffer(-r)


@cache
def outline(car: Car, window: Window) -> Polygon:
    """The edge of the pocket in the view of the window (printed mm), counter-clockwise."""
    points = [tuple(car.mm(v) for v in p) for p in window.outline]
    if not window.pair:  # the other half
        points += [(x, -y) for x, y in points[::-1] if y > 0]
    return shapely.geometry.polygon.orient(_rounded(Polygon(points)))


def _corners(shape: Polygon) -> np.ndarray:
    return np.array(shape.exterior.coords[:-1])


def _even(shape: Polygon) -> np.ndarray:
    """Points about STEP apart: unroll() compares distances, and very short ones say little."""
    ring = shape.exterior
    count = round(ring.length / STEP)
    return np.array([ring.interpolate(k / count, normalized=True).coords[0]
                     for k in range(count)])


def _tool(car: Car, window: Window) -> Solid:
    """A solid that crosses the skin along the outline, with edges at DRAFT."""
    surface = skin(car)
    points = _corners(outline(car, window).simplify(FINE).segmentize(LONG))
    lift = getattr(surface, window.view)
    on = np.array([lift(a, b) for a, b in points])
    normal = np.array([surface.normal(window.view, a, b) for a, b in points])
    ahead = np.roll(on, -1, axis=0) - on
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    across = np.cross(ahead + np.roll(ahead, 1, axis=0), normal)  # halves the angle
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    if np.sum(across * (on - on.mean(axis=0))) < 0:  # it points out of the window
        across = -across
    slope = np.tan(np.radians(DRAFT))
    floor, above = (on + h * (normal + slope * across) for h in (-DEPTH - BELOW, OVER))
    straight = normal.mean(axis=0)
    straight *= ENDS / np.linalg.norm(straight)
    top, bottom = above + straight, floor - straight
    n = len(points)
    triangles = []
    for high, low in ((top, above), (above, floor), (floor, bottom)):
        for k in range(n):
            m = (k + 1) % n
            triangles += [(high[k], high[m], low[k]), (high[m], low[m], low[k])]
    index = {tuple(p): k for k, p in enumerate(points)}
    for t in shapely.constrained_delaunay_triangles(Polygon(points)).geoms:
        a, b, c = (index[p] for p in t.exterior.coords[:3])
        triangles += [(top[a], top[b], top[c]), (bottom[a], bottom[b], bottom[c])]
    return Solid(Shell([Face(Wire.make_polygon([tuple(p) for p in t], close=True))
                        for t in triangles]))


@cache
def _floor(car: Car) -> Solid:
    """The body up to the floor of the pockets."""
    return closed(inside(body.grid(car), DEPTH))


@cache
def pocket(car: Car, window: Window) -> Part:
    """What the pocket takes from the body (on the left side, for a pair), a little higher
    than the skin."""
    return Part() + _tool(car, window) - _floor(car)


@cache
def pockets(car: Car) -> Part:
    out = Part()
    for window in car.windows:
        cut = pocket(car, window)
        out += [cut, cut.mirror(Plane.XZ)] if window.pair else cut
    return out


def half_way(car: Car, window: Window):
    """The function that puts a point of the view on the middle of the pane in its pocket."""
    surface = skin(car)
    lift = getattr(surface, window.view)
    return lambda a, b: lift(a, b) - DEPTH / 2 * surface.normal(window.view, a, b)


@cache
def flat(car: Car, window: Window):
    """The function that lays the window flat, and the strain that bending it back needs.

    A pane bends about the middle of its thickness: its outer face stretches, its inner face
    shrinks. So the surface to unroll is the one half-way down the pocket. Unrolled from the
    skin, the windscreen, which turns by up to 84 degrees, was 0.4 mm too wide."""
    return unroll(_even(outline(car, window)), half_way(car, window), 3 * STEP)


@cache
def pane(car: Car, window: Window, right: bool = False) -> Part:
    """A pane as it prints: the outer face on top. `right`: the right one of a pair."""
    to_flat, _ = flat(car, window)
    shape = Polygon(to_flat(_even(outline(car, window))))
    shape = shape.buffer(-CLEAR, join_style="mitre").simplify(FINE / 2)
    face = make_face(Polyline(*[(*p, 0) for p in shape.exterior.coords[:-1]], close=True))
    part = Part() + extrude(face, amount=THICK, dir=(0, 0, 1), taper=DRAFT)
    wide, deep = GROOVE
    for line in window.lines:
        dense = LineString([[car.mm(v) for v in p] for p in line]).segmentize(STEP)
        path = LineString(to_flat(np.array(dense.coords))).buffer(wide / 2, cap_style="flat")
        cut = make_face(Polyline(*[(*p, 0) for p in path.exterior.coords[:-1]], close=True))
        part -= extrude(cut, amount=deep, dir=(0, 0, 1))
    # Now the outer face is at z = 0. From outside, the left flank has the front of the car on
    # its right; seen from the inside, as here from above, on its left, as x runs.
    if right:
        part = part.mirror(Plane.YZ)
    part = Pos(0, 0, THICK) * Rot(180, 0, 0) * part  # turned over: the outer face on top
    centre = part.bounding_box().center()
    return Pos(-centre.X, -centre.Y, 0) * part


@cache
def fitted(car: Car, window: Window) -> Part:
    """The pane in its pocket, for the renders: exactly the space of the pocket."""
    return pocket(car, window) & body.full(car)
