"""The body as it prints: one hollow part, standing on its lower edge.

- The outside is body.shape(). There is no seam: the owner chose one part, with supports, over
  four parts without (AGENTS.md).
- The inside is a vault: two 45° slopes that meet under the roof, all along the car. It prints
  without support. Where the skin is lower than the vault, the wall is WALL thick.
- Each wheel has a room behind its arch, also with a 45° roof. Only the arch itself, WALL
  thick, hangs over the opening. It needs support, and so does the lower edge at the nose and
  at the tail, which is higher than the sills.
"""

from functools import cache

import numpy as np
from build123d import Box, Cylinder, Part, Polyline, Pos, Rot, Solid, Wire, extrude, make_face

from . import body
from . import params as P
from .car import Car
from .plate import Zone
from .surface import closed, inside

WALL = P.lines(4)  # 1.7 mm
ROOF = 1.6 * WALL  # from the ridge of the vault up to the skin
END = 2 * WALL  # the walls at the nose and at the tail
WHEEL_GAP = 0.9  # around the tyre, in the wheel's room (mm)
WHEEL_SIDE = 1.0  # behind the tyre (mm)
DEEP = 60.0  # lower than the lowest point of any model (mm)


@cache
def hollow(car: Car) -> Part:
    """Everything inside the skin: WALL away from it, END away from the nose and the tail."""
    length = car.mm(car.length)
    skin = closed(inside(body.grid(car), WALL))
    return Part() + skin & Pos(length / 2, 0, 0) * Box(length - 2 * END, body.WIDE, body.WIDE)


@cache
def vault(car: Car) -> Solid:
    """The room under a ridge that follows the roof, with 45° slopes to both sides."""
    grid = body.grid(car)
    middle = grid[:, grid.shape[1] // 2]
    xs = np.linspace(END / 2, car.mm(car.length) - END / 2, 40)
    wires = []
    for x, z in zip(xs, np.interp(xs, middle[:, 0], middle[:, 2]) - ROOF):
        wide = body.WIDE / 2
        wires.append(Wire.make_polygon(
            [(x, -wide, z - wide), (x, 0, z), (x, wide, z - wide),
             (x, wide, z - wide - DEEP), (x, -wide, z - wide - DEEP)], close=True))
    return Solid.loft(wires, ruled=True)


@cache
def wheel_rooms(car: Car) -> Part:
    """The rooms for the wheels, open downwards and to the outside: as wide as the arch, with
    a 45° roof that clears the tyre by WHEEL_GAP."""
    axle, tyre = car.mm(car.tyre_diameter / 2), car.mm(car.tyre_diameter / 2) + WHEEL_GAP
    rooms = []
    for (x, _, r), track in zip(car.arches, (car.front_track, car.rear_track)):
        x, r = car.mm(x), car.mm(r)
        back = car.mm(track / 2 - car.tyre[0] / 2) - WHEEL_SIDE
        top = axle + tyre * 2**0.5  # where the two slopes meet
        room = make_face(Polyline((x - r, 0, -DEEP), (x - r, 0, top - r), (x, 0, top),
                                  (x + r, 0, top - r), (x + r, 0, -DEEP), close=True))
        for side in (1, -1):
            rooms.append(Pos(0, side * back, 0)
                         * extrude(room, amount=body.WIDE / 2 - back, dir=(0, side, 0)))
    return Part() + rooms


@cache
def make_body(car: Car) -> Part:
    """The body in the frame of the car."""
    inner = hollow(car)
    openings = Part() + [Pos(car.mm(x), 0, car.mm(z)) * Rot(90, 0, 0)
                         * Cylinder(car.mm(r), body.WIDE) for x, z, r in car.arches]
    part = Part() + body.full(car) - ((wheel_rooms(car) + vault(car)) & inner)
    return part - (openings - inner)  # the arches go through the wall only


def floor(car: Car) -> float:
    """z of the bed in the frame of the car: the lowest edge of the body."""
    return make_body(car).bounding_box().min.Z


def print_pose(car: Car) -> Part:
    """Standing on the sills, the nose to the left."""
    return Pos(0, 0, -floor(car)) * make_body(car)


def support_zones(car: Car) -> tuple[Zone, ...]:
    """Where the body needs support, in its print pose: the four arches, and under the edge
    at the nose and at the tail."""
    down, wide = floor(car), body.WIDE / 2
    zones: list[Zone] = []
    for (x, _, r), track in zip(car.arches, (car.front_track, car.rear_track)):
        x, r = car.mm(x), car.mm(r)
        back = car.mm(track / 2 - car.tyre[0] / 2) - WHEEL_SIDE
        top = car.mm(car.height) * 0.62 - down  # above the arch, below the windows
        for y0, y1 in ((-wide, 8 - back), (back - 8, wide)):  # the feet of the branches too
            zones.append((x - r - 8, y0, 0, x + r + 8, y1, top))
    front, rear = (car.mm(x) for x, _, _ in car.arches)
    r = car.mm(car.arches[0][2])
    zones.append((-10, -wide, 0, front - r + 4, wide, car.mm(300) - down))
    zones.append((rear + r - 4, -wide, 0, car.mm(car.length) + 10, wide, car.mm(400) - down))
    return tuple(zones)
