"""Strips of trim that print standing on their lower edge, already curved: a wall of one line.

A flat strip has to bend round the corners of the nose and of the tail, and springs back while the
glue dries. The owner could not get the flat ones to lie in their pockets (2 January 2027). Here
the strip comes off the bed in its real shape: it is made of upright sections, and each of them
follows the skin. The face that shows is the side of the wall, so the textured sheet does not
touch it.

The pocket is the one of a flat strip (panels.py), so an older body still fits. The wall stands
out of the skin by PROUD, like the flat strips, and leaves a little room for the glue behind it.
Under the upper edge the pocket gets shallower, as steeply as `Band.draft` says: there the wall
leans outwards, and is a little thinner (RIM).

The bed needs a flat edge. Where the lower edge of the strip shows (the grille, the side vents),
it lies just inside the pocket. Where the strip covers the lower edge of the body, which is not
level, it hangs a little under it: 1.1 mm in the middle of the nose, 2.8 mm in the middle of the
tail. This also hides the edge that printed on support.

On a small model a strip can be too low to stand. Then it prints flat, like the other trim.
"""

from functools import cache

import numpy as np
from build123d import Cylinder, Part, Plane, Pos, Rot, Solid, Wire
from shapely.geometry import LineString

from . import panels
from . import params as P
from .body import WIDE
from .car import Band, Car, Panel
from .panels import CLEAR, LOWER_DRAFT, PROUD, edges, visible
from .skin import skin

WALL = P.LINE_W
RIM = 0.39  # the wall where it leans out of the pocket: still one line, over P.MIN_STROKE (mm)
BACK = WALL - PROUD  # how deep the back face lies under the skin (mm)
UNDER = CLEAR + BACK * np.tan(np.radians(LOWER_DRAFT))  # from the lower edge of the pocket (mm)
CHORD = 0.02  # how far the straight faces between two sections may leave the skin (mm)
PIECE = 2.0  # the height of the straight pieces of a section, at most (mm)
LEAST = 0.6  # the wall under its rim: a strip that is lower somewhere prints flat (mm)
# The slopes of the bed that bed() tries, along the car and across it. A steeper bed comes closer
# to the lower edge, but the wall leans as much from upright
SLOPES = np.linspace(-0.15, 0.15, 121)


def _spread(car: Car, band: Band) -> tuple[float, float, bool]:
    """From where to where the sections of the right half go round the corner, and whether a
    wheel arch ends the strip."""
    table, seen = edges(car, band), visible(car, band).bounds[2]
    start, end = table[0, 0] + UNDER if band.pair else 0.0, table[-1, 0]
    if seen < end - CLEAR:  # a little into the arch, whose clearance then cuts the strip
        return start, min(end, seen + 1.0), True
    return start, end - UNDER, False


@cache
def bed(car: Car, band: Band) -> tuple[float, float, float]:
    """The plane of the lower edge: z = p * x + q * y + z0 (printed mm)."""
    lift, table, shape = getattr(skin(car), band.view), edges(car, band), visible(car, band)
    start, end, arch = _spread(car, band)
    at = np.linspace(start, shape.bounds[2] - 0.4 if arch else end, 80)
    shown = np.array([(LineString([(a, -50), (a, 200)]) & shape).bounds[1] for a in at])
    low, high = (np.interp(at, table[:, 0], table[:, k]) for k in (1, 2))
    foot = np.array([lift(a, z) for a, z in zip(at, shown)])
    inside = (shown < low + CLEAR).all()  # the whole edge shows
    if not inside:
        foot = foot[high - shown > 1.0]  # not the tips, where a wheel arch cuts the strip
    across = SLOPES if band.pair else np.zeros(1)  # the same on both sides, if it is one strip
    p, q = (grid.ravel() for grid in np.meshgrid(SLOPES, across))
    over = foot[:, 2] - p[:, None] * foot[:, 0] - q[:, None] * foot[:, 1]
    # as close to the edge as it can be: wholly over it in the pocket, wholly under the body
    z0 = over.max(axis=1) + UNDER if inside else over.min(axis=1)
    best = np.abs(over - z0[:, None]).mean(axis=1).argmin()
    return float(p[best]), float(q[best]), float(z0[best])


def _place(car: Car, band: Band):
    """From the bed back to the car."""
    p, q, z0 = bed(car, band)
    return Plane(origin=(0, 0, z0), x_dir=(1, 0, p), z_dir=(-p, -q, 1)).location


@cache
def _section(car: Car, band: Band, a: float) -> tuple[np.ndarray, float]:
    """The outline of the wall in the upright plane at `a`, as points of the car: up the back
    face and down the outer one. And how high the back face is under its rim."""
    surface, table, (p, q, z0) = skin(car), edges(car, band), bed(car, band)
    lift = getattr(surface, band.view)
    low, high = (float(np.interp(a, table[:, 0], table[:, k])) for k in (1, 2))
    axis = np.array([surface.axis[band.view], 0, 0])
    away = (lift(a, high) - axis) * [1, 1, 0]
    away /= np.linalg.norm(away)
    # the skin in this plane, and the way out of the car in it: a step there moves the face by less
    z = np.linspace(low - 8, high, 120)
    r = np.array([(lift(a, b) - axis) @ away for b in z])
    rise = np.gradient(r, z)
    normal = np.array([surface.normal(band.view, a, b) for b in z[::7]])
    normal = [np.interp(z, z[::7], normal @ way) for way in (away, [0, 0, 1])]
    out = np.column_stack([np.ones_like(z), -rise]) / np.hypot(1, rise)[:, None]
    out /= (out * np.transpose(normal)).sum(axis=1)[:, None]

    def face(d: float) -> np.ndarray:
        """The skin moved outwards by d: along the plane, and up (n, 2)."""
        return np.column_stack([r, z]) + d * out

    # the upper edge may climb: how much closer to it a step up brings the wall
    ends = np.clip([a - 0.2, a + 0.2], table[0, 0], table[-1, 0])
    step = np.subtract(*(lift(b, np.interp(b, table[:, 0], table[:, 2])) for b in ends))
    near = np.hypot(*step[:2]) / np.linalg.norm(step)
    draft = np.tan(np.radians(band.draft))
    bends = high - (CLEAR + np.array([BACK, BACK - 0.1, 0]) * draft) / near  # heights on the skin
    # as many straight pieces in every section: the loft joins them one by one
    count, sides, tall = max(1, round(np.ptp(table[:, 1:]) / PIECE)), [], 0.0
    for foot, rim in ((-BACK, (-BACK, 0.1 - BACK, 0)), (PROUD, (PROUD, RIM + 0.1 - BACK, RIM))):
        line = face(foot)
        x, y = axis[0] + line[:, 0] * away[0], line[:, 0] * away[1]
        start = np.interp(0, line[:, 1] - p * x - q * y - z0, z)  # where it meets the bed
        tall = tall or bends[0] - start
        heights = [*np.linspace(start, bends[0], count, endpoint=False), *bends]
        lines = [line] * count + [face(d) for d in rim]
        sides.append([[np.interp(h, z, one[:, k]) for k in (0, 1)]
                      for h, one in zip(heights, lines)])
    ring = np.array([*sides[0], *sides[1][::-1]])
    return axis + ring[:, :1] * away + ring[:, 1:] * [0, 0, 1], float(tall)


@cache
def stands(car: Car, panel: Panel | Band) -> bool:
    """Whether the part prints standing at this scale."""
    if not (isinstance(panel, Band) and panel.standing):
        return False
    start, end, arch = _spread(car, panel)
    end = visible(car, panel).bounds[2] - 0.4 if arch else end
    return min(_section(car, panel, float(a))[1] for a in np.linspace(start, end, 30)) >= LEAST


@cache
def _stations(car: Car, band: Band) -> tuple[float, ...]:
    """Where the sections stand: where the pocket has its own, and closer together round the
    corners. Only the right half, if the strip crosses the car."""
    start, end, _ = _spread(car, band)
    at = [start, *(a for a in edges(car, band)[:, 0] if start + 0.3 < a < end - 0.3), end]
    k = 0
    while k < len(at) - 1:
        middle = (at[k] + at[k + 1]) / 2
        here, half, there = (_section(car, band, a)[0] for a in (at[k], middle, at[k + 1]))
        if np.linalg.norm(half - (here + there) / 2, axis=1).max() > CHORD:
            at.insert(k + 1, middle)
        else:
            k += 1
    return tuple(float(a) for a in at)


@cache
def on_car(car: Car, band: Band) -> Part:
    """The strip in its place; of a pair, the right one."""
    wires = [Wire.make_polygon([tuple(point) for point in _section(car, band, a)[0]], close=True)
             for a in _stations(car, band)]
    solid = Solid.loft(wires, ruled=True)
    part = Part() + (solid if solid.volume > 0 else Solid.loft(wires[::-1], ruled=True))
    if not band.pair:  # not in one loft: that one turned a section of the grille inside out
        part += part.mirror(Plane.XZ)
    if _spread(car, band)[2]:
        for x, z, r in car.arches:
            part -= (Pos(car.mm(x), 0, car.mm(z)) * Rot(90, 0, 0)
                     * Cylinder(car.mm(r) + CLEAR, WIDE))
    return part


@cache
def make_strip(car: Car, band: Band, left: bool = False) -> Part:
    """The strip as it prints, standing on its lower edge. `left`: the left one of a pair."""
    part = _place(car, band).inverse() * on_car(car, band)
    if left:
        part = part.mirror(Plane.XZ)
    box = part.bounding_box()
    return Pos(-box.center().X, -box.center().Y, 0) * part


def fitted(car: Car, panel: Panel | Band) -> Part:
    """A part of the trim, a lamp or a window in its place, for the renders."""
    return on_car(car, panel) if stands(car, panel) else panels.fitted(car, panel)
