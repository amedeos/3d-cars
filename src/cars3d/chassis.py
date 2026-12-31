"""The chassis: a flat floor that carries the axles, and the fit gauge.

Everything goes in from below. The axles go through the bearings of the chassis, the wheels are
pushed onto their ends, and then the body comes down over it. The legs of the body beside the
front wheels have a slot for the axle (`tunnels()`), open downwards. Two keys of the chassis
fill the lower part of these slots, so the body can only sit in one place.

The chassis prints flat, its underside on the bed. The bearings stand upright, and their holes
have a pointed roof, so they need no support.
"""

from functools import cache

import numpy as np
from build123d import Box, Part, Pos, Rot
from shapely.geometry import Point, Polygon, box

from . import params as P
from .car import Car
from .wheels import AXLE_D, _section, back, make_axle, prism

BEARING_CLR = 0.15  # between an axle and its bearing, per side: loose. From the fit gauge
BEARING_T = 4.0  # thickness of a bearing along the axle (mm)
FLOOR_T = P.layers(12)  # 2.4 mm
TUNNEL_SLOPE = 1.35  # of the roof of a slot: 53 degrees
AIR = 0.8  # between the axle and the slot in the body (mm)
KEY_CLR = 0.2  # between a key and its slot, per side
EDGE = 1.6  # the floor stays this far inside the sills (mm)
# The wheels move sideways by this much (mm). The keys of the chassis stop them: the back of a rim
# must never rub on the body
PLAY = 0.4
WALL_GAP = 0.9  # between the floor and the back of a rim (mm)
KEY_L = 5.0  # along y (mm)

GAUGE_HUB = (0.05, 0.10, 0.15, 0.20)  # clearances of the fit gauge, for 1 to 4 dots
GAUGE_BEARING = (0.10, 0.15, 0.20, 0.30)
PITCH = 13.0


def underside(car: Car) -> float:
    """z of the lower edge of the body, where the floor touches it (printed mm)."""
    return car.mm(min(row[-1] for row in car.lines))


def axle_height(car: Car) -> float:
    return car.mm(car.tyre_diameter / 2)


def _drop(r: float) -> Polygon:
    """A hole for a round axle, across it: a circle with a pointed 45° roof. (A roof cut flat,
    0.3 mm wide, wanted support when it fell between two layers.)"""
    k = r / 2**0.5
    return Point(0, 0).buffer(r, 48) | Polygon([(-k, k), (0, 2 * k), (k, k)])


def _along_y(shape: Polygon, x: float, z: float, y0: float, y1: float) -> Part:
    """A shape in the x-z plane around (x, z), from y0 to y1."""
    # prism() rises along z; turned about x, that is along -y, and its y is z
    return Pos(x, y1, z) * Rot(90, 0, 0) * prism(shape, y1 - y0)


@cache
def tunnels(car: Car) -> Part:
    """The slots for the axles: across the body, open downwards, with a roof as steep as that
    of the vault, or steeper."""
    half = AXLE_D / 2 + AIR
    wide = back(car) + 1  # into the rooms of the wheels
    eaves = 0.45 * half  # the roof clears the axle by AIR
    slot = Polygon([(-half, -60), (half, -60), (half, eaves), (0, eaves + half * TUNNEL_SLOPE),
                    (-half, eaves)])
    return Part() + [_along_y(slot, car.mm(x), axle_height(car), -wide, wide) for x in car.axles]


def _inner_wall(car: Car, x: float, z: float) -> float:
    """|y| of the inner wall of the body at x and z (printed mm), under the vault."""
    from .body import grid
    from .shell import ROOF, SLOPE, WALL
    from .skin import skin

    table = grid(car)
    middle = table[:, table.shape[1] // 2]
    ridge = float(np.interp(x, middle[:, 0], middle[:, 2])) - ROOF
    vault = (ridge - z) / np.tan(np.radians(SLOPE))
    return min(vault, float(skin(car).from_side(x, z)[1]) - WALL)


@cache
def floor_plan(car: Car) -> Polygon:
    """The floor in the top view: between the wheels, and out to the sills between the axles."""
    front, rear = (car.mm(x) for x in car.axles)
    r = car.mm(car.arches[0][2])
    room = back(car) - WALL_GAP
    sill = car.mm(min(row[-2] for row in car.lines if car.axles[0] < row[0] < car.axles[1]))
    narrow = box(front - 0.8 * r, -room, rear + 0.8 * r, room)
    wide = box(front + r + 1.5, -(sill - EDGE), rear - r - 1.5, sill - EDGE)
    plan = narrow | wide
    return plan.buffer(-1.5).buffer(3).buffer(-1.5)  # round corners


@cache
def make_chassis(car: Car) -> Part:
    """The chassis as it prints: z = 0 is its underside; x and y are those of the car."""
    top, low = FLOOR_T, underside(car) - FLOOR_T
    axle = axle_height(car) - low  # above the bed
    part = prism(floor_plan(car), top)
    r = AXLE_D / 2 + BEARING_CLR
    height = P.snap_up(axle + 1.42 * r + 1.2)
    length = AXLE_D + 6.0
    for x in (car.mm(x) for x in car.axles):
        inside = min(_inner_wall(car, x + dx, low + height) for dx in (-length / 2, length / 2))
        outer = min(inside - 0.6, back(car) - PLAY)  # |y| of the outer side of the bearing
        for side in (1, -1):
            y = side * (outer - BEARING_T / 2)
            part += Pos(x, y, (top + height) / 2 - 0.1) * Box(length, BEARING_T,
                                                             height - top + 0.2)
        # a key beside each wheel. In front it fills the lower part of the slot in the leg of the
        # body; at both ends it stops the wheel
        y1 = back(car) - PLAY
        y0 = min(_inner_wall(car, x, low + top), y1 - KEY_L) + 0.3
        half = AXLE_D / 2 + AIR - KEY_CLR
        high = P.snap_up(axle - AXLE_D / 2 - AIR - P.LAYER)
        for side in (1, -1):
            part += Pos(x, side * (y0 + y1) / 2, high / 2) * Box(2 * half, y1 - y0, high)
    # at the rear, two blocks against the inner side of the sills
    x = car.mm(car.axles[1] - car.arches[1][2]) - 6
    wall = min(_inner_wall(car, x + dx, low + top + dz) for dx in (-4, 4) for dz in (0, 2))
    wall -= KEY_CLR
    for side in (1, -1):
        part += Pos(x, side * (wall - 1.5), top / 2 + 1) * Box(8, 3, top + 2)
    for x in car.axles:
        part -= _along_y(_drop(r), car.mm(x), axle, -60, 60)
    return part.clean()


@cache
def make_gauge() -> Part:
    """The fit gauge: four holes for a wheel hub in its base, and four bearings in its wall. A
    column has 1 to 4 dots, for the clearances in GAUGE_HUB and GAUGE_BEARING."""
    n, base, wall_h = len(GAUGE_HUB), P.layers(35), P.layers(75)
    length = PITCH * n
    part = Pos(length / 2, 0, base / 2) * Box(length, 13, base)
    part += Pos(length / 2, 6.5 - BEARING_T / 2, wall_h / 2) * Box(length, BEARING_T, wall_h)
    for k, (hub, bearing) in enumerate(zip(GAUGE_HUB, GAUGE_BEARING)):
        x = PITCH * (k + 0.5)
        part -= Pos(x, -1.9, P.layers(5)) * prism(_section(hub), base)
        part -= _along_y(_drop(AXLE_D / 2 + bearing), x, base + 4.0, 0, 10)
        for d in range(k + 1):  # dots in the front of the base, beside the hole
            part -= Pos(x + (d - k / 2) * 2.0, -5.4, base - P.layers(3)) * prism(
                Point(0, 0).buffer(0.6, 16), 2)
    return Part() + part


@cache
def gauge_axle(car: Car) -> Part:
    """A short piece of axle to try in the gauge."""
    return make_axle(car, 30.0)


@cache
def on_car(car: Car) -> Part:
    """The chassis in the frame of the car."""
    return Pos(0, 0, underside(car) - FLOOR_T) * make_chassis(car)

