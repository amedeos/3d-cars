"""The door mirrors: a housing, a flat arm, and the glass. Nothing bends, and nothing is cut to
length: the arm has a tongue at each end, one for the car and one for the housing.

- The housing is in the colour of the body. It prints with the side of the glass on the bed and
  gets smaller upwards, so it needs no support.
- The black glass hides that rough side. It is a flat plate, like the windows.
- The arm is flat too. It runs parallel to the glass, so that both holes for its tongues are level
  when they print; each has a pointed roof. The hole in the body lies behind the side window, and
  the window has a slot for the tongue. The shoulders of the arm set the distance.

The right mirror is drawn; the left one is its mirror image. The frame of a mirror: u along the
glass, away from the car, w from the glass forwards, and z upwards.
"""

from functools import cache

import numpy as np
from build123d import Part, Plane, Polyline, Pos, Solid, Wire, extrude, make_face
from scipy.interpolate import PchipInterpolator
from shapely.geometry import MultiPoint, Point, Polygon

from . import params as P
from .car import Car
from .chassis import BEARING_CLR
from .skin import skin

# Between a tongue and its hole, per side: tight. Both holes print lying, like the bearings in the
# wall of the fit gauge, and not upright like the hubs: so they follow the bearings, one step tighter
CLR = round(BEARING_CLR - 0.05, 3)
TONGUE = (1.6, P.layers(6))  # along w and z (mm)
BACK = 2.5  # the tongue for the car lies this much further back, where the window is higher (mm)
SHOULDER = 0.45  # the arm is wider than its tongues by this, on both sides
# of the hole in the body (degrees). At 45, 50 and 52, PrusaSlicer wanted support under the ridge
# at some heights of the layers; at 55 at none of ten
ROOF = 55.0
INTO_CAR, INTO_HOUSING = 5.0, 3.4  # the length of the tongues (mm): easy to tell apart
END = 0.3  # the holes are deeper by this
SKIN = P.lines(2)  # the least wall of the housing round the hole, and between it and the glass
FLOOR = 0.9  # the hole starts this high over the glass (mm)
GLASS_T, GLASS_IN = P.layers(2), 0.35  # the plate, and how far it stays inside the housing's edge
SECTIONS, POINTS = 22, 64
SLOT_CLR = 0.15  # round the tongue in the side window
PANE = 0.7  # the slot goes this deep under the skin: the window and its glue (mm)
RIM = P.lines(2)  # the least width of the window round the slot, in its smallest layer


def _axes(car: Car):
    """The inner end of the glass, and the directions u and w, in the top view."""
    (x0, y0), (x1, y1) = car.mirror.glass
    u = np.array([x1 - x0, y1 - y0]) / np.hypot(x1 - x0, y1 - y0)
    return np.array([x0, y0]) / car.scale, u, np.array([-u[1], u[0]])


def to_car(car: Car) -> Plane:
    """The plane of the glass: from the print pose of the housing (x = u, y = z, z = w) to its
    place on the right side of the car."""
    origin, u, w = _axes(car)
    # y of the print pose runs down: a frame with y up would be the mirror image
    return Plane(origin=(*origin, 0), x_dir=(*u, 0), z_dir=(*w, 0))


def _shape(car: Car):
    """u from ... to and z from ... to of the housing, as functions of w (printed mm)."""
    rows = np.array(car.mirror.sections, float) / car.scale
    return PchipInterpolator(rows[:, 0], rows[:, 1:]), rows[-1, 0]


def arm_w() -> float:
    """w of the middle of the tongue in the housing."""
    return FLOOR + CLR + TONGUE[0] / 2


def _section(car: Car, w: float) -> np.ndarray:
    """The outline of the housing at w: points (u, z)."""
    shape, end = _shape(car)
    u0, u1, z0, z1 = shape(w)
    a = np.linspace(0, 2 * np.pi, POINTS, endpoint=False)
    power = 0.45 + 0.4 * (w / end) ** 2  # nearly a rectangle at the glass, round in front
    c, s = (np.sign(f(a)) * np.abs(f(a)) ** power for f in (np.cos, np.sin))
    return np.column_stack([(u0 + u1) / 2 + c * (u1 - u0) / 2, (z0 + z1) / 2 + s * (z1 - z0) / 2])


@cache
def make_housing(car: Car) -> Part:
    """As it prints: x = u, y = -z of the car, z = w; the side of the glass on the bed."""
    _, end = _shape(car)
    wires = []
    for w in np.linspace(0, end, SECTIONS):
        ring = _section(car, float(w))
        wires.append(Wire.make_polygon([(u, -z, w) for u, z in ring], close=True))
    solid = Solid.loft(wires, ruled=True)
    part = Part() + (solid if solid.volume > 0 else Solid.loft(wires[::-1], ruled=True))
    z, (wide, high) = car.mm(car.mirror.arm), TONGUE
    a, low, top = high / 2 + CLR, FLOOR, FLOOR + wide + 2 * CLR
    profile = Polyline(*[(0, -z + y, w) for y, w in ((-a, low), (a, low), (a, top), (0, top + a),
                                                     (-a, top))], close=True)
    start = float(_shape(car)[0](arm_w())[0])
    length = 20 + INTO_HOUSING + END
    return part - Pos(start - 20, 0, 0) * extrude(make_face(profile), amount=length, dir=(1, 0, 0))


@cache
def make_glass(car: Car) -> Part:
    ring = Polygon(_section(car, 0.0)).buffer(-GLASS_IN).simplify(0.005)
    face = make_face(Polyline(*[(u, z, 0) for u, z in ring.exterior.coords[:-1]], close=True))
    return Part() + extrude(face, amount=GLASS_T, dir=(0, 0, 1))


def _skin_u(car: Car, w: float, z: float, under: float = 0.0) -> float:
    """u where the line parallel to the arm at w and z meets the skin (or `under` it)."""
    origin, along, ahead = _axes(car)
    u = 0.0
    for _ in range(30):
        x, y = origin + u * along + w * ahead
        u += (float(skin(car).from_side(x, z)[1]) - under - y) / along[1]
    return u


@cache
def arm_outline(car: Car) -> Polygon:
    """The arm from above, on the right side: points (u, w)."""
    w, z = arm_w(), car.mm(car.mirror.arm)
    half, wide = TONGUE[0] / 2, TONGUE[0] / 2 + SHOULDER
    low = z - TONGUE[1] / 2  # the door leans in: the arm meets it with its lower edge
    shape = _shape(car)[0]

    def door(d: float) -> tuple[float, float]:
        return _skin_u(car, w - BACK + d, low), w - BACK + d

    def housing(d: float) -> tuple[float, float]:
        return float(shape(max(0.0, w + d))[0]), w + d

    inner, outer = door(0)[0] - INTO_CAR, housing(0)[0] + INTO_HOUSING
    return Polygon([
        (inner, w - BACK - half), door(-half), door(-wide), housing(-wide), housing(-half),
        (outer, w - half), (outer, w + half), housing(half), housing(wide), door(wide),
        door(half), (inner, w - BACK + half)])


@cache
def make_arm(car: Car) -> Part:
    """The arm lies flat. Turned over, it is the arm of the other side."""
    points = [(u, w, 0) for u, w in arm_outline(car).exterior.coords[:-1]]
    return Part() + extrude(make_face(Polyline(*points, close=True)), amount=TONGUE[1],
                            dir=(0, 0, 1))


@cache
def hole(car: Car) -> Part:
    """The hole for the tongue in the right side of the body, from outside the skin inwards."""
    origin, along, ahead = _axes(car)
    w, z = arm_w() - BACK, car.mm(car.mirror.arm)
    half, a = TONGUE[0] / 2 + CLR, TONGUE[1] / 2 + CLR
    outer = _skin_u(car, w + half, z - a) + 2
    inner = arm_outline(car).bounds[0] - END
    peak = a + half * np.tan(np.radians(ROOF))
    profile = ((-half, -a), (half, -a), (half, a), (0, peak), (-half, a))
    points = [(*(origin + outer * along + (w + d) * ahead), z + h) for d, h in profile]
    return Part() + extrude(make_face(Polyline(*points, close=True)), amount=outer - inner,
                            dir=(*-along, 0))


def _over(car: Car, point: np.ndarray) -> tuple[float, float]:
    """The point (x, z) of the side view whose normal goes through a point under the skin. The
    pane is laid flat along the normals, and cut straight through."""
    x, z = float(point[0]), float(point[2])
    for _ in range(30):
        at, out = skin(car).from_side(x, z), skin(car).normal("from_side", x, z)
        off = point - (at - ((at - point) @ out) * out)
        x, z = x + float(off[0]), z + float(off[2])
    return x, z


@cache
def slot(car: Car) -> Polygon:
    """The slot for the tongue in the right side window: points (x, z) of the side view."""
    origin, along, ahead = _axes(car)
    w, z = arm_w() - BACK, car.mm(car.mirror.arm)
    half, a = TONGUE[0] / 2 + SLOT_CLR, TONGUE[1] / 2 + SLOT_CLR
    points = []
    for d in (-half, half):
        for h in (-a, 0, a):
            for under in (0.0, PANE / 2, PANE):  # the arm goes through at an angle
                u = _skin_u(car, w + d, z + h, under)
                points.append(_over(car, np.array([*(origin + u * along + (w + d) * ahead), z + h])))
    return MultiPoint(points).convex_hull


@cache
def fits(car: Car) -> bool:
    """Whether the car has mirrors, and the walls round their holes are thick enough at this
    scale."""
    from . import panels  # it needs slot()

    if not car.mirror:
        return False
    window = next(panel for panel in car.windows if panel.name == car.mirror.window)
    if not panels.visible(car, window).buffer(-0.05).contains(slot(car)):  # nor laid flat
        return False
    opening = Polygon(panels.flat(car, window)[0](np.array(slot(car).exterior.coords)))
    if not panels._layers(car, window)[-1].buffer(-RIM).contains(opening):
        return False
    shape, end = _shape(car)
    z, a = car.mm(car.mirror.arm), TONGUE[1] / 2 + CLR
    top = FLOOR + TONGUE[0] + 2 * CLR
    if top + a + SKIN > end:
        return False
    deepest = float(shape(arm_w())[0]) + INTO_HOUSING + END
    for w, high in ((FLOOR, a), (arm_w(), a), (top, a), (top + a, 0.0)):
        room = Polygon(_section(car, w)).buffer(-SKIN)
        if not all(room.contains(Point(u, z + h)) for h in (-high, high)
                   for u in (deepest - 1.0, deepest)):
            return False
    return True


@cache
def on_car(car: Car) -> list[tuple[Part, str]]:
    """Housing, arm and glass of the right mirror in their places, for the renders."""
    place = to_car(car).location
    origin, along, ahead = _axes(car)
    z = car.mm(car.mirror.arm)
    lying = Plane(origin=(*origin, z - TONGUE[1] / 2), x_dir=(*along, 0), z_dir=(0, 0, 1)).location
    back = Plane(origin=(*(origin - GLASS_T * ahead), 0), x_dir=(*along, 0),
                 z_dir=(*ahead, 0)).location
    glass = make_glass(car).mirror(Plane.XZ)
    return [(place * make_housing(car), car.body_colour), (lying * make_arm(car), "black"),
            (back * glass, "black")]
