"""Strips across the whole car that print standing on their lower edge, already curved.

They go round the corners of the nose or of the tail, so a flat strip would have to be bent there.
The lower edge of such a bar lies in a plane, which may lean a few degrees: on this plane it stands
on the bed, and drops into its pocket as it comes off the printer. The face that shows is the side
of a wall, so the textured sheet does not touch it. A light along the bar is a change of colour
with the height: glass, light, glass.

Every layer is a wall of two lines behind the outline of the car at its height. The pocket has a
floor parallel to the bed, along which the bar slides in from its end of the car, and a sloping
roof, because the body prints without support there.
"""

from functools import cache

import numpy as np
from build123d import Part, Pos, Rot, Solid, Wire
from shapely import set_precision
from shapely.geometry import Polygon

from . import params as P
from .car import Bar, Car
from .panels import CLEAR, CRUMB, FINE, GLUE, GRID, OVER, PROUD, _floor, _prism, edges, polygons
from .skin import skin

WALL = P.lines(2)
DEPTH = WALL + GLUE - PROUD  # of the pocket, along the normal of the skin
ROOF = 45.0  # of the pocket (degrees): PrusaSlicer wants support below 40
FLAT = 3.0  # how far the lower edge may leave its plane (real mm): table() puts it there
LEAST = 4  # the least number of layers of a bar without a light
CHORD = 0.03  # how far the straight edges of the pocket may leave the outline (mm)
STATION = 0.3  # between the points of a layer's outline (mm)


@cache
def plane(car: Car, bar: Bar) -> tuple[float, float]:
    """The plane of the bar's lower edge, z = slope * x + z0 (printed mm)."""
    lift = getattr(skin(car), bar.view)
    low = np.array([lift(a, z) for a, z, _ in edges(car, bar)])
    slope, z0 = np.polyfit(low[:, 0], low[:, 2], 1)
    off = np.abs(low[:, 2] - slope * low[:, 0] - z0).max() * car.scale
    if off > FLAT:
        raise ValueError(f"{bar.name}: the lower edge is {off:.1f} mm (real) off a plane")
    return float(slope), float(z0)


def _on_bed(car: Car, bar: Bar, points: np.ndarray) -> np.ndarray:
    """Points of the car as the bar stands on the bed: z is the height over its plane."""
    slope, z0 = plane(car, bar)
    t = np.arctan(slope)
    x, y, z = np.moveaxis(points, -1, 0)
    z = z - z0
    return np.stack([x * np.cos(t) + z * np.sin(t), y, z * np.cos(t) - x * np.sin(t)], axis=-1)


def _to_car(car: Car, bar: Bar):
    """From the bed back to the car."""
    slope, z0 = plane(car, bar)
    return Pos(0, 0, z0) * Rot(0, -np.degrees(np.arctan(slope)), 0)


@cache
def table(car: Car, bar: Bar) -> np.ndarray:
    """edges(), with the lower edge exactly in its plane, and with more stations round the
    corners: straight lines join them in the pocket, and the bar does not give way."""
    lift = getattr(skin(car), bar.view)
    slope, z0 = plane(car, bar)
    rows = list(edges(car, bar))
    k = 0
    while k < len(rows) - 1:
        a, b = rows[k], rows[k + 1]
        middle = (a + b) / 2
        off = max(np.linalg.norm(lift(*middle[[0, i]])
                                 - (lift(*a[[0, i]]) + lift(*b[[0, i]])) / 2) for i in (1, 2))
        if off > CHORD:
            rows.insert(k + 1, middle)
        else:
            k += 1
    out = np.array(rows)
    for row in out:
        for _ in range(5):
            row[1] = slope * lift(row[0], row[1])[0] + z0
    return out


@cache
def _fields(car: Car, bar: Bar):
    """For stations close together: the outer face of the bar as points on the bed for a row of
    heights (n, m, 3), the height of the pocket's edge over it, and where that edge is."""
    surface, rows = skin(car), table(car, bar)
    lift = getattr(surface, bar.view)
    end = rows[-1, 0]
    a = np.linspace(-end, end, 2 * round(end / STATION) + 1)
    low, high = (np.interp(a, rows[:, 0], rows[:, k]) for k in (1, 2))
    outer = np.array([[lift(b, z) + PROUD * surface.normal(bar.view, b, z)
                       for z in np.linspace(p - 0.3, q + 0.3, 13)] for b, p, q in zip(a, low, high)])
    edge = np.array([lift(b, q) for b, q in zip(a, high)])
    return _on_bed(car, bar, outer), _on_bed(car, bar, edge)


@cache
def layers(car: Car, bar: Bar) -> list[list[Polygon]]:
    """The shape of every layer on the bed, from the lowest one up."""
    outer, edge = _fields(car, bar)
    # the pocket ends in upright planes through the axis of the view: so does the bar
    surface, end = skin(car), table(car, bar)[-1, 0]
    x, turn = surface.axis[bar.view], end / surface.radius
    x = _on_bed(car, bar, np.array([x, 0, plane(car, bar)[0] * x + plane(car, bar)[1]]))[0]
    ahead = -1 if bar.view == "around_front" else 1
    side = 2 * car.mm(car.width) * np.array([ahead * np.cos(turn), np.sin(turn)])
    far = ahead * 4 * car.mm(car.width)
    room = Polygon([(x, 0), (x + side[0], side[1]), (x + far, side[1]), (x + far, -side[1]),
                    (x + side[0], -side[1])]).buffer(-CLEAR, join_style="mitre")
    out = []
    for k in range(200):
        middle, top = CLEAR + (k + 0.5) * P.LAYER, CLEAR + (k + 1) * P.LAYER
        line = np.array([[np.interp(middle, face[:, 2], face[:, i]) for i in (0, 1)]
                         for face in outer])
        along = np.gradient(line, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        inwards = ahead * np.column_stack([-along[:, 1], along[:, 0]])
        # how far the layer may go in under the sloping roof of the pocket
        under = edge[:, 2] - CLEAR / np.cos(np.radians(ROOF)) - top
        wide = ((line - edge[:, :2]) * -inwards).sum(axis=1) + under / np.tan(np.radians(ROOF))
        wide = np.where(top <= edge[:, 2], np.minimum(wide, WALL), 0)
        fits = wide >= P.MIN_STROKE
        inner = line + inwards * wide[:, None]
        shapes = []
        for run in np.split(np.arange(len(line)), np.nonzero(np.diff(fits))[0] + 1):
            if fits[run[0]] and len(run) > 3:
                ring = Polygon([*line[run], *inner[run[::-1]]]).buffer(0) & room
                shapes += [s.simplify(FINE / 2) for s in polygons(ring) if s.area > CRUMB]
        if not shapes:
            break
        out.append(shapes)
    return out


def fits(car: Car, bar: Bar) -> bool:
    """Whether the bar can be printed at this scale: whole from tip to tip up to the last layer
    of its light, and with glass on top of it. Without a light, most of its layers are whole."""
    shapes = layers(car, bar)
    if bar.light is None:
        return len(shapes) >= LEAST and all(len(shape) == 1 for shape in shapes[:LEAST])
    first, last = lit(car, bar)
    return (0 < first < last < len(shapes)
            and all(len(shape) == 1 for shape in shapes[:last]))


@cache
def lit(car: Car, bar: Bar) -> tuple[int, int]:
    """The layers of the light: the first one, and the first one after it."""
    rows = table(car, bar)
    middle = rows[len(rows) // 2]
    lift = getattr(skin(car), bar.view)
    high = _on_bed(car, bar, lift(middle[0], middle[2]))[2]
    first, last = (round((t * high - CLEAR) / P.LAYER) for t in bar.light)
    return first, max(last, first + 1)


def changes(car: Car, bar: Bar) -> tuple[tuple[float, str], ...]:
    """The colour changes of the bar's plate: into the light, and back to the glass."""
    if bar.light is None:
        return ()
    first, last = lit(car, bar)
    return (P.layers(first + 1), bar.colour), (P.layers(last + 1), "black")


def _stack(car: Car, bar: Bar, first: int, last: int | None) -> Part:
    out = []
    for k, shapes in enumerate(layers(car, bar)):
        if first <= k and (last is None or k < last):
            for shape in shapes:
                # corners a hair apart would become edges that short, and open the mesh
                for piece in polygons(set_precision(shape, GRID)):
                    out.append(Pos(0, 0, k * P.LAYER) * _prism(piece, P.LAYER))
    return Part() + out


@cache
def make_bar(car: Car, bar: Bar) -> Part:
    """The bar as it prints, standing on its lower edge."""
    part = _stack(car, bar, 0, None)
    centre = part.bounding_box().center()
    return Pos(-centre.X, -centre.Y, 0) * part


@cache
def on_car(car: Car, bar: Bar) -> list[tuple[Part, str]]:
    """The bar in its place, a solid for each colour, as it prints."""
    place = _to_car(car, bar) * Pos(0, 0, CLEAR)
    if bar.light is None:
        return [(place * _stack(car, bar, 0, None), "black")]
    first, last = lit(car, bar)
    return [(place * _stack(car, bar, 0, first), "black"),
            (place * _stack(car, bar, first, last), bar.colour),
            (place * _stack(car, bar, last, None), "black")]


@cache
def pocket(car: Car, bar: Bar) -> Part:
    """What the pocket takes from the body: upright sections joined by straight faces, as for
    the strips (panels.py), with a level floor and a roof at ROOF."""
    surface = skin(car)
    lift, slope = getattr(surface, bar.view), plane(car, bar)[0]
    axis = np.array([surface.axis[bar.view], 0, 0])
    wires = []
    for a, low, high in table(car, bar):
        first, last = lift(a, low), lift(a, high)
        away = (lift(a, (low + high) / 2) - axis) * [1, 1, 0]
        away /= np.linalg.norm(away)
        floor = away + [0, 0, slope * away[0]]  # along the bed
        # ROOF is meant across the flank; on the way to the axis, the roof is less steep
        flank = surface.normal(bar.view, a, (low + high) / 2) * [1, 1, 0]
        roof = away + [0, 0, np.tan(np.radians(ROOF)) * (away @ flank) / np.linalg.norm(flank)]
        # inwards past the floor of the pocket, but not so far that the roof meets the bed
        back = (first - last) @ away  # the flank leans back: its upper edge is further in
        deep = min(max(0.0, back) + 3 * DEPTH,
                   0.9 * ((last - first)[2] + back * roof[2]) / (roof - floor)[2])
        over = max(0.0, back) + PROUD + OVER
        corners = (first - deep * floor, last - (deep - back) * roof,
                   last + over * roof, first + over * floor)
        wires.append(Wire.make_polygon([tuple(p) for p in corners], close=True))
    solid = Solid.loft(wires, ruled=True)
    solid = solid if solid.volume > 0 else Solid.loft(wires[::-1], ruled=True)
    return Part() + solid - _floor(car, DEPTH)


def used(car: Car) -> tuple[Bar, ...]:
    """The bars of the model: one that cannot be printed at its scale is left out."""
    return tuple(bar for bar in car.bars if fits(car, bar))


@cache
def pockets(car: Car) -> Part:
    return Part() + [pocket(car, bar) for bar in used(car)]
