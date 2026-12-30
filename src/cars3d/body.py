"""The skin of the car: from the lines of the car (`Car.lines`) to a solid.

1. Every line runs from the nose to the tail as a smoothing spline. Its parameter u is 0 at
   the nose and 1 at the tail, with x = length * (1 - cos(pi u)) / 2: the stations lie close
   together at the round ends.
2. At every station the lines give the points of half a section. A curve that never
   overshoots joins them, and every line keeps its own place across the grid.
3. surface.py puts one smooth surface through the grid. The sections go on below the car,
   where the real lower edge cuts them off: a surface is least exact at its open edges.
"""

from functools import cache

import numpy as np
from build123d import Cylinder, Part, Polyline, Pos, Rot, Solid, extrude, make_face
from scipy.interpolate import PchipInterpolator, make_smoothing_spline

from .car import Car
from .surface import closed

# The grid is as coarse as the shape allows: a boolean with a surface of 70 x 123 points took
# five to ten times as long. The stations stand closer at the edge of the tail.
STATIONS = 48
EDGE = (0.885, 0.045, 4.0)  # u of the edge, how wide the dense part is, how much denser
SAMPLES = (6, 4, 5, 5, 6, 4, 3)  # points between two lines, from the centre line down
# of the lines, on u. It moves them by 0.2 mm (real) on average, and by 8 mm (0.3 printed) at
# the edge of the tail, which it rounds
SMOOTHING = 3e-8
BELOW = (14.0, 60.0)  # the sections go on to here (real mm): y further in, z
WIDE = 200.0  # wider than any model (printed mm)


def _u(x: np.ndarray, length: float) -> np.ndarray:
    return np.arccos(np.clip(1 - 2 * x / length, -1, 1)) / np.pi


@cache
def lines(car: Car):
    """The smoothing splines of the lines, functions of u: z of the centre line, then y and z
    of each of the others."""
    table = np.array(car.lines, float)
    u = _u(table[:, 0], car.length)
    return [make_smoothing_spline(u, column, lam=SMOOTHING) for column in table[:, 1:].T]


def section(values: np.ndarray) -> np.ndarray:
    """Points (y, z) of half a section, from the centre line down, for one station."""
    points = np.vstack([[0, values[0]], values[1:].reshape(-1, 2)])
    points = np.vstack([points, [points[-1, 0] - BELOW[0], BELOW[1]]])
    both = np.vstack([points[:0:-1] * [-1, 1], points])  # mirrored: smooth across y = 0
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(both, axis=0).T) ** 0.5)]
    knots = s[len(points) - 1:]
    at = [np.linspace(a, b, n, endpoint=False) for a, b, n in zip(knots, knots[1:], SAMPLES)]
    return PchipInterpolator(s, both)(np.r_[np.concatenate(at), knots[-1]])


def stations() -> np.ndarray:
    """u of every station, from 0 to 1."""
    where, wide, denser = EDGE
    u = np.linspace(0, 1, 2001)
    count = np.cumsum(1 + denser * np.exp(-(((u - where) / wide) ** 2)))
    return np.interp(np.linspace(count[0], count[-1], STATIONS), count, u)


@cache
def grid(car: Car) -> np.ndarray:
    """The skin as points (printed mm), from the left side over the roof to the right side."""
    rows = []
    for u in stations():
        half = section(np.array([line(u) for line in lines(car)]))
        both = np.vstack([half[::-1] * [-1, 1], half[1:]])
        x = car.length * (1 - np.cos(np.pi * u)) / 2
        rows.append(np.column_stack([np.full(len(both), x), both]))
    return np.array(rows) / car.scale


@cache
def underneath(car: Car) -> Part:
    """Everything below the lower edge of the body, as wide as WIDE."""
    table = np.array(car.lines, float)
    x, z = table[:, 0], table[:, -1]
    edge = [(-50, z[0]), *zip(x, z), (car.length + 50, z[-1])]
    corners = [(-50, -50), *edge, (car.length + 50, -50)]
    face = make_face(Polyline(*[(car.mm(a), 0, car.mm(b)) for a, b in corners], close=True))
    return extrude(face, amount=WIDE / 2, both=True)


@cache
def arches(car: Car) -> Part:
    """The round openings for the wheels, through the whole car."""
    return Part() + [Pos(car.mm(x), 0, car.mm(z)) * Rot(90, 0, 0) * Cylinder(car.mm(r), WIDE)
                     for x, z, r in car.arches]


@cache
def full(car: Car) -> Solid:
    """The body without wheel arches, solid, in the frame of the car: the smooth surface, the
    ducktail and the seat of the wing."""
    from .spoiler import make_lip, make_seat  # they need the surface of this module

    part = Part() + closed(grid(car)) - underneath(car)
    added = [make(car) for make, wanted in ((make_lip, car.lip), (make_seat, car.wing)) if wanted]
    return (part + added).solid() if added else part.solid()


@cache
def shape(car: Car) -> Part:
    """The body with open wheel arches, solid: what the car looks like from outside."""
    return Part() + full(car) - arches(car)
