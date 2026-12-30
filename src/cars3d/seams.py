"""The lines between the doors, the hood and the body: narrow grooves with a V section.

A V whose sides stand at 45 degrees prints without support in every direction, also where a
line runs level along the flank. The tool follows the skin from station to station, like the
pockets of the strips.
"""

from functools import cache
from itertools import pairwise

import numpy as np
from build123d import Part, Plane, Solid, Wire
from scipy.interpolate import CubicSpline
from shapely.geometry import LineString, Polygon

from . import params as P
from .car import Car, Seam
from .skin import skin

WIDE = P.LINE_W + 0.1  # at the skin (mm); the groove is half as deep
OVER = 0.2  # the tool goes on above the skin (mm)
STEP = 1.5  # the longest straight piece (mm)
NEAR = 0.05  # the skin is measured this far round a point, for its normal (mm)
CHORD = 0.02  # how far a straight piece may leave the line on the skin (mm)


def _smooth(points: np.ndarray) -> list[np.ndarray]:
    """A smooth line through the points of a view, as short straight pieces. A ring comes in two
    halves: a tool that runs over its own start is not a sound solid, and a body from which it
    was taken lost everything but the ring."""
    along = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
    ring = np.allclose(points[0], points[-1])
    curve = CubicSpline(along, points, bc_type="periodic" if ring else "not-a-knot")
    end, more = along[-1], WIDE / 4
    spans = [(-more, end / 2 + more), (end / 2 - more, end + more)] if ring else [(0, end)]
    return [np.array(LineString(curve(np.linspace(p, q, 200))).simplify(CHORD)
                     .segmentize(STEP).coords) for p, q in spans]


def _straight(points: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """Every side on its own, and its width. The level ones are longer by half a groove at both
    ends, and make the corners sharp. The upright ones end in them, and are narrower: the flat
    end of an upright groove would be a little ceiling over a level one, and with equal widths
    OCCT made bodies with holes in them."""
    out = []
    for p, q in pairwise(points):
        level = abs(q - p)[0] > abs(q - p)[1]
        more = (q - p) / np.linalg.norm(q - p) * WIDE * (0.5 if level else 0.1)
        line = LineString([p - more, q + more]).segmentize(STEP)
        out.append((np.array(line.coords), WIDE * (1 if level else 0.8)))
    return out


def _from_rear(car: Car):
    """The function that puts a point (y, z) seen from behind on the tail."""
    side = skin(car).from_side

    def lift(y: float, z: float) -> np.ndarray:
        front, rear = car.mm(car.axles[1]), car.mm(car.length)
        for _ in range(40):  # the car gets narrower towards the tail
            x = (front + rear) / 2
            front, rear = (x, rear) if side(x, z)[1] > abs(y) else (front, x)
        return np.array([front, y, z])
    return lift


def on_skin(car: Car, seam: Seam, a: float, b: float) -> tuple[np.ndarray, np.ndarray]:
    """A point of a seam's view on the skin, and the normal that points out of the car."""
    lift = _from_rear(car) if seam.view == "from_rear" else getattr(skin(car), seam.view)
    at = lift(a, b)
    out = np.cross(lift(a + NEAR, b) - lift(a - NEAR, b), lift(a, b + NEAR) - lift(a, b - NEAR))
    middle = np.array([car.mm(car.length) / 2, 0, car.mm(car.height) / 2])
    return at, out / (np.linalg.norm(out) * np.sign(out @ (at - middle)))


def _tool(car: Car, seam: Seam, path: np.ndarray, wide: float = WIDE) -> Solid:
    """The V along one open line."""
    at, outwards = (np.array(v) for v in zip(*(on_skin(car, seam, *p) for p in path)))
    wires = []
    for point, out, way in zip(at, outwards, np.gradient(at, axis=0)):
        if out[2] < 0:  # the lower flank leans in: a level V, or its upper side gets too flat
            out = np.array([out[0], out[1], 0]) / np.hypot(*out[:2])
        side = np.cross(out, way)
        side /= np.linalg.norm(side)
        half = wide / 2 + OVER
        wires.append(Wire.make_polygon([tuple(point + s * side + n * out) for s, n in (
            (0, -wide / 2), (half, OVER), (-half, OVER))], close=True))
    solid = Solid.loft(wires, ruled=True)
    return solid if solid.volume > 0 else Solid.loft(wires[::-1], ruled=True)


def _across(seam: Seam) -> np.ndarray | None:
    """What turns a point of the view into the one on the other side, if the seam starts on the
    centre line."""
    turn = {"from_top": (1, -1), "from_rear": (-1, 1)}.get(seam.view)
    if turn is None or seam.points[0][turn.index(-1)] != 0:
        return None
    return np.array(turn)


@cache
def groove(car: Car, seam: Seam) -> Part:
    """What a seam takes from the right side of the body, or from both if it goes across."""
    points = np.array(seam.points, float) / car.scale
    if (turn := _across(seam)) is not None:  # one tool: two halves that met did not join
        points = np.vstack([points[:0:-1] * turn, points])
    runs = [(run, WIDE) for run in _smooth(points)] if seam.smooth else _straight(points)
    return Part() + [_tool(car, seam, run, wide) for run, wide in runs]


def used(car: Car) -> tuple[Seam, ...]:
    """The seams that can be printed at this scale: a ring must leave something inside it."""
    out = []
    for seam in car.seams:
        ring = Polygon(np.array(seam.points) / car.scale) if seam.points[0] == seam.points[-1] \
            else None
        if ring is None or not ring.buffer(-(WIDE + P.MIN_STROKE) / 2).is_empty:
            out.append(seam)
    return tuple(out)


@cache
def grooves(car: Car) -> tuple[Part, ...]:
    """What the seams take from the body, one by one: joined to each other first, they lost
    one of them."""
    out = []
    for seam in used(car):
        cut = groove(car, seam)
        out.append(cut)
        if seam.side == "both" and _across(seam) is None:
            out.append(cut.mirror(Plane.XZ))
    return tuple(out)
