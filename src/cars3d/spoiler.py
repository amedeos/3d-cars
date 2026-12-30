"""The two spoilers at the tail of a car.

- The ducktail is a lip of the body, in its colour. The surface of the body cannot hang over
  (body.py builds it from sections across the car), so the lip is a solid of its own, joined to
  the body. Its lower side rises at UNDER, so it prints without support.
- The wing is a thin black plate, like the panes (panels.py): it prints flat, its upper face on
  top and ironed, and bends a little. It lies on a seat, a flat step that the body carries
  behind the rear window. The seat stays back under the trailing edge, in its shadow.
"""

from functools import cache

import numpy as np
import shapely.affinity
from build123d import Part, Polyline, Pos, Solid, Wire, extrude, make_face
from scipy.interpolate import CubicSpline, PchipInterpolator
from shapely.geometry import Polygon

from . import body
from . import params as P
from .car import Car, Lip, Wing
from .skin import skin, unroll

UNDER = 43.0  # degrees above the horizontal: PrusaSlicer wants support below 40
ROOT = 60.0  # how far the lip goes into the body (real mm)
SECTIONS = 21  # of the lip, across the car; smooth surfaces join them
# the lip starts this far under the deck (real mm). Exactly on the deck, the two surfaces ran
# into each other almost without an angle, and the joined solid was not valid
DIVE = 10.0
WING_T = P.layers(4)  # 0.8 mm
SEAT_GLUE = 0.1  # between the seat and the plate (mm)
INTO = 60.0  # how far the seat goes into the body (real mm)
# the seat stays this far inside the edge of the wing, and further under the trailing edge (mm),
# but on a small model never more than a share of the wing's length along the car
INSIDE, SHADOW, SHADOW_SHARE = P.LINE_W, 4.5, 0.4
STEP = 0.8  # between the points of the plate's outline (mm)


@cache
def make_lip(car: Car) -> Solid:
    """The ducktail with its root inside the body, in the frame of the car."""
    lip: Lip = car.lip
    surface, slope = skin(car), np.tan(np.radians(UNDER))
    half = np.array(lip.edge, float)
    both = np.vstack([half[:0:-1] * [-1, 1, 1], half])  # smooth across the centre line
    edge = PchipInterpolator(both[:, 0], both[:, 1:])
    wires = []
    for y in np.linspace(*both[[0, -1], 0], SECTIONS):
        x, tip = (float(v) for v in edge(y))
        start = x - lip.length
        z = surface.from_top(car.mm(start), car.mm(y))[2] * car.scale - DIVE
        under = tip - lip.thickness
        # from the deck to the tip, down the edge, back under it into the body
        corners = ((start, z), (x, tip), (x, under), (x - ROOT - 40, under - slope * (ROOT + 40)),
                   (start, z - ROOT))
        wires.append(Wire.make_polygon([(car.mm(a), car.mm(y), car.mm(b)) for a, b in corners],
                                       close=True))
    return Solid.loft(wires)


def _plan(points, car: Car) -> Polygon:
    """A smooth outline in the top view through the points of its right half (printed mm)."""
    half = [tuple(car.mm(v) for v in p) for p in points]
    ring = np.array([*half, *((x, -y) for x, y in half[::-1] if y > 0), half[0]])
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(ring, axis=0).T))]
    smooth = CubicSpline(along, ring, bc_type="periodic")
    return Polygon(smooth(np.linspace(0, along[-1], 161)[:-1]))


def _drawn(car: Car, x, y):
    """z of the wing's upper face at x and y as it is on the real car (printed mm): straight
    along the car, curved across it. So it is part of a cylinder, and a flat plate bends to it
    exactly."""
    wing: Wing = car.wing
    (x0, z0), (x1, z1), (wide, drop) = wing.front, wing.rear, wing.crown
    s = car.scale
    return (z0 + (z1 - z0) * (x * s - x0) / (x1 - x0) - drop * (y * s / wide) ** 2) / s


@cache
def _lift(car: Car) -> float:
    """How much higher the wing has to be than on the real car (printed mm). The plate and its
    glue do not get thinner on a smaller model, but the wing gets closer to the deck: from
    about 1:36 on, the plate would lie in the deck. At 1:24 this is 0."""
    plan, surface = _plan(car.wing.outline, car), skin(car)
    points = [*plan.exterior.coords, *(p for ring in (0.25, 0.5, 0.75) for p in
              shapely.affinity.scale(plan, ring, ring).exterior.coords)]
    lowest = min(_drawn(car, x, y) - surface.from_top(x, y)[2] for x, y in points)
    return max(0.0, WING_T + SEAT_GLUE - lowest)


def _top(car: Car, x, y):
    """z of the wing's upper face on the model (printed mm)."""
    return _drawn(car, x, y) + _lift(car)


def _slab(car: Car, plan: Polygon, above: float, below: float) -> Part:
    """The space over a plan, between two copies of the wing's upper face: `above` and `below`
    it (printed mm, along z)."""
    x0, _, x1, y1 = plan.bounds
    x0, x1, ys = x0 - 1, x1 + 1, np.linspace(-y1 - 1, y1 + 1, 60)
    side = [(x0, y, _top(car, x0, y) + above) for y in ys]
    side += [(x0, y, _top(car, x0, y) - below) for y in ys[::-1]]
    along = np.array([x1 - x0, 0, _top(car, x1, 0) - _top(car, x0, 0)])
    block = extrude(make_face(Polyline(*side, close=True)), amount=float(np.linalg.norm(along)),
                    dir=tuple(along))
    face = make_face(Polyline(*[(*p, 0) for p in plan.exterior.coords[:-1]], close=True))
    return Part() + block & extrude(face, amount=body.WIDE, dir=(0, 0, 1))


def seat_plan(car: Car) -> Polygon:
    """The seat in the top view: the wing, smaller, and cut back at the trailing edge."""
    outline = _plan(car.wing.outline, car)
    x0, _, x1, _ = outline.bounds
    back = min(SHADOW, SHADOW_SHARE * (x1 - x0))
    wing = outline.buffer(-INSIDE)
    seat = wing & shapely.affinity.translate(wing, INSIDE - back)
    if seat.geom_type != "Polygon" or seat.is_empty or seat.area < 0.25 * outline.area:
        raise ValueError(f"at 1:{car.scale:g} the wing is too small for its seat")
    return seat


@cache
def make_seat(car: Car) -> Part:
    """The step under the wing, with its root inside the body."""
    plate = WING_T + SEAT_GLUE
    return _slab(car, seat_plan(car), -plate, plate + car.mm(INTO) + 3)


@cache
def fitted(car: Car) -> Part:
    """The wing in its place, for the renders."""
    return _slab(car, _plan(car.wing.outline, car), 0, WING_T)


@cache
def flat(car: Car):
    """The outline of the plate laid flat (a polygon), and the strain that bending it needs."""
    ring = shapely.geometry.polygon.orient(_plan(car.wing.outline, car)).exterior
    count = round(ring.length / STEP)
    points = np.array([ring.interpolate(k / count, normalized=True).coords[0]
                       for k in range(count)])
    to_flat, strain = unroll(
        points, lambda a, b: np.array([a, b, _top(car, a, b) - WING_T / 2]), 3 * STEP)
    return Polygon(to_flat(points)), strain


@cache
def make_wing(car: Car) -> Part:
    """The plate as it prints: the upper face on top."""
    shape = flat(car)[0].simplify(0.01)
    face = make_face(Polyline(*[(*p, 0) for p in shape.exterior.coords[:-1]], close=True))
    part = Part() + extrude(face, amount=WING_T, dir=(0, 0, 1))
    centre = part.bounding_box().center()
    return Pos(-centre.X, -centre.Y, 0) * part
