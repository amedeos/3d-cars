"""The body as it prints: one hollow part, standing on its lower edge.

- The outside is body.shape(). There is no seam: the owner chose one part, with supports, over
  four parts without (AGENTS.md).
- The inside is a vault: two slopes of SLOPE that meet under the roof, all along the car. It
  prints without support. Where the skin is lower than the vault, the wall is WALL thick.
- Each wheel has a room behind its arch, with a sloping roof too. Only the arch itself, WALL
  thick, hangs over the opening. It needs support, and so does the lower edge at the nose and
  at the tail, which is higher than the sills.
"""

from functools import cache

import numpy as np
from build123d import (
    Box,
    Cylinder,
    Part,
    Plane,
    Polyline,
    Pos,
    Rot,
    Solid,
    Wire,
    extrude,
    make_face,
)

from . import bar, body, fin, mirror, seams
from . import params as P
from .car import Car
from .panels import pockets
from .plate import Support
from .surface import closed, inside

WALL = P.lines(4)  # 1.7 mm
SLOPE = 50.0  # degrees. At 45, PrusaSlicer wants support under the ridge at 0.2 mm layers
ROOF = 1.6 * WALL  # from the ridge of the vault up to the skin
END = 2 * WALL  # the walls at the nose and at the tail
WHEEL_GAP = 0.8  # around the tyre, in the wheel's room (mm)
WHEEL_SIDE = 1.4  # behind the tyre (mm): the wheels move sideways by chassis.PLAY
DEEP = 60.0  # lower than the lowest point of any model (mm)


@cache
def hollow(car: Car) -> Part:
    """Everything inside the skin: WALL away from it, END away from the nose and the tail."""
    length = car.mm(car.length)
    skin = closed(inside(body.grid(car), WALL))
    return Part() + skin & Pos(length / 2, 0, 0) * Box(length - 2 * END, body.WIDE, body.WIDE)


@cache
def vault(car: Car) -> Solid:
    """The room under a ridge that follows the roof, with slopes of SLOPE to both sides."""
    wide = body.WIDE / 2
    low = wide * np.tan(np.radians(SLOPE))
    grid = body.grid(car)
    middle = grid[:, grid.shape[1] // 2]
    xs = np.linspace(END / 2, car.mm(car.length) - END / 2, 40)
    wires = []
    for x, z in zip(xs, np.interp(xs, middle[:, 0], middle[:, 2]) - ROOF):
        wires.append(Wire.make_polygon(
            [(x, -wide, z - low), (x, 0, z), (x, wide, z - low),
             (x, wide, z - low - DEEP), (x, -wide, z - low - DEEP)], close=True))
    return Solid.loft(wires, ruled=True)


def _behind_arch(car: Car, x: float, z: float) -> float:
    """y of the inner side of the wall at x and z (printed mm, frame of the car)."""
    grid = inside(body.grid(car), WALL)[:, body.grid(car).shape[1] // 2:]  # the right half
    ys, zs = (np.array([np.interp(x, column[:, 0], column[:, k]) for column in
                        grid.transpose(1, 0, 2)]) for k in (1, 2))
    down = slice(0, int(ys.argmax()) + 1)  # from the roof to the widest point
    return float(np.interp(-z, -zs[down], ys[down]))


@cache
def wheel_rooms(car: Car) -> Part:
    """The rooms for the wheels, open downwards and to the outside, as wide as the arch. The
    roof clears the tyre by WHEEL_GAP and has slopes on three sides: 45° to the front and to
    the rear, and SLOPE down to the top of the arch. Without the last one, the low fender
    over a front wheel cut the ridge off and left a flat ceiling."""
    axle, tyre = car.mm(car.tyre_diameter / 2), car.mm(car.tyre_diameter / 2) + WHEEL_GAP
    wide, rooms = body.WIDE / 2, []
    for (x, z, r), track in zip(car.arches, (car.front_track, car.rear_track)):
        x, r, arch = car.mm(x), car.mm(r), car.mm(z + r)
        back = car.mm(track / 2 - car.tyre[0] / 2) - WHEEL_SIDE
        top = axle + tyre * 2**0.5  # where the slopes to the front and to the rear meet
        along = make_face(Polyline((x - r, 0, -DEEP), (x - r, 0, top - r), (x, 0, top),
                                   (x + r, 0, top - r), (x + r, 0, -DEEP), close=True))
        wall = _behind_arch(car, x, arch)
        high = arch + (wall - back) * np.tan(np.radians(SLOPE))
        for side in (1, -1):
            across = make_face(Polyline(
                *[(x, side * y, h) for y, h in ((back, -DEEP), (back, high), (wall, arch),
                                                (wide, arch), (wide, -DEEP))], close=True))
            rooms.append(Pos(0, side * back, 0) * extrude(along, amount=wide - back,
                                                          dir=(0, side, 0))
                         & extrude(across, amount=r + 1, both=True))
    return Part() + rooms


@cache
def void(car: Car) -> Part:
    """What is empty inside the body: the vault, the rooms for the wheels, and the slots for
    the axles."""
    from . import wheels
    from .chassis import tunnels  # it needs the constants of this module

    rooms = wheel_rooms(car) + vault(car)
    return (rooms + tunnels(car) if wheels.fits(car) else rooms) & hollow(car)


@cache
def make_body(car: Car) -> Part:
    """The body in the frame of the car."""
    inner = hollow(car)
    openings = Part() + [Pos(car.mm(x), 0, car.mm(z)) * Rot(90, 0, 0)
                         * Cylinder(car.mm(r), body.WIDE) for x, z, r in car.arches]
    part = Part() + body.full(car) - void(car)
    part -= openings - inner  # the arches go through the wall only
    part = part - pockets(car) - bar.pockets(car)
    if mirror.fits(car):
        part -= [mirror.hole(car), mirror.hole(car).mirror(Plane.XZ)]
    if fin.fits(car):
        part -= fin.pocket(car)
    return part - list(seams.grooves(car)) if car.seams else part


def floor(car: Car) -> float:
    """z of the bed in the frame of the car: the lowest edge of the body."""
    return make_body(car).bounding_box().min.Z


def print_pose(car: Car) -> Part:
    """Standing on the sills, the nose to the left."""
    return Pos(0, 0, -floor(car)) * make_body(car)


def _edge(car: Car, x: float) -> float:
    """z of the lower edge of the body at x, both printed mm in the frame of the car."""
    table = np.array(car.lines, float)
    return car.mm(np.interp(x * car.scale, table[:, 0], table[:, -1]))


def supports(car: Car) -> tuple[Support, ...]:
    """The overhangs of the body in its print pose: the top of the four arches, and the lower
    edge at the nose and at the tail."""
    down, wide, length = floor(car), body.WIDE / 2, car.mm(car.length)
    out = []
    for (x, z, r), track, end in zip(car.arches, (car.front_track, car.rear_track),
                                     ("front", "rear")):
        x, r, top = car.mm(x), car.mm(r), car.mm(z + r) - down
        back = car.mm(track / 2 - car.tyre[0] / 2) - WHEEL_SIDE
        for side, y0, y1 in (("left", -wide, -back), ("right", back, wide)):
            foot = (y0, y1 + 8) if y1 < 0 else (y0 - 8, y1)  # the branches lean inwards
            out.append(Support(f"{end} {side} arch",
                               (x - r - 8, foot[0], 0, x + r + 8, foot[1], top + 0.5),
                               (x - 4, y0, top - 1.5, x + 4, y1, top + 0.1)))
    front, rear = (car.mm(x) for x, _, _ in car.arches)
    r = car.mm(car.arches[0][2])
    for name, x0, x1, at in (("edge at the nose", -10, front - r + 4, 2.0),
                             ("edge at the tail", rear + r - 4, length + 10, length - 5)):
        z = _edge(car, at) - down
        highest = max(_edge(car, x) for x in np.linspace(max(x0, 0), min(x1, length), 50)) - down
        out.append(Support(name, (x0, -wide, 0, x1, wide, highest + 1),
                           (at - 2, -wide, z - 1.2, at + 2, wide, z + 0.2)))
    return tuple(out)
