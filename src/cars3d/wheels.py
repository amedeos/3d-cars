"""The wheels and the axles.

- A tyre prints lying on its outer side wall: the textured sheet makes it look like rubber.
- A rim prints with its face up, black first. After one colour change, the spokes and the
  outer ring rise in grey. That is the only colour change by height that such a part needs.
- An axle prints lying, so its layers run along it and it does not snap. It is round, with a
  flat on the bed and one on top. The rims sit tight on its ends, and the axle turns in the
  bearings of the chassis. The corners of the flats still lie on the circle, so the car does
  not limp: it moves up and down by less than 0.1 mm.
"""

from functools import cache

import numpy as np
from build123d import Cylinder, Part, Polyline, Pos, Rot, chamfer, extrude, make_face
from shapely import affinity, set_precision
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from . import params as P
from .car import Car

AXLE_D = 4.0  # mm
AXLE_H = P.layers(14)  # between its flats: at the flats, the round sides rise at 45 degrees
HUB_CLR = 0.15  # between an axle and the hole of a rim, per side: tight. From the fit gauge
TYRE_CLR = 0.10  # between a tyre and its rim, per side: in the first print it held without glue
FLANGE = (0.6, P.layers(3))  # the rim stops the tyre at the back: how far out, and its height
RECESS = P.layers(3)  # the face of the rim lies this far inside the tyre
SPOKES_H = P.layers(4)  # the grey layers
HUB_FLOOR = P.layers(8)  # least material between the end of the axle and the face of the rim
MIN_HOLE = P.layers(10)  # the shallowest hole that holds a rim on its axle
SHOULDER = 0.9  # chamfer of the tyre

# One fifth of the 20-inch rim, from Hyundai's photo of the side. The unit is the radius of the
# rim, the origin its centre, y points up. Two spokes leave the hub as a V. One runs straight to
# the edge; the other forks at JOINT into a short spoke and a wedge that gets wider outwards.
HUB = (0.016, -0.124)
JOINT = (-0.20, -0.652)
SPOKES = ((HUB, (0.048, -0.99)), (HUB, JOINT), (JOINT, (-0.168, -0.975)))
WEDGE = ((-0.828, -0.54), JOINT, (-0.608, -0.72), (-0.69, -0.71))
SPOKE_W, CAP_R, RING_W = 0.052, 0.135, 0.045


def rim_radius(car: Car) -> float:
    """Of the rim that you see: its edge is wider than the nominal size (printed mm)."""
    return car.mm(car.rim_diameter / 2 * 1.06)


def width(car: Car) -> float:
    """Of a tyre, in whole layers."""
    return P.layers(round(car.mm(car.tyre[0]) / P.LAYER))


def rim_height(car: Car) -> float:
    """From the back of the flange to the face of the spokes."""
    return round(FLANGE[1] + width(car) - RECESS, 6)


def hole_depth(car: Car) -> float:
    return round(min(P.layers(30), rim_height(car) - SPOKES_H - HUB_FLOOR), 6)


def back(car: Car) -> float:
    """|y| of the back of a rim on the car: the mean of both axles, so that they are equal."""
    return car.mm((car.front_track + car.rear_track) / 4) - width(car) / 2 - FLANGE[1]


def axle_length(car: Car) -> float:
    """Pushed on as far as they go, the wheels stand where they belong."""
    return 2 * (back(car) + hole_depth(car))


def fits(car: Car) -> bool:
    """The rims are thick enough for the axles. If not, the model has no wheels and no chassis:
    from about 1:55 on."""
    return hole_depth(car) >= MIN_HOLE


def _opened(shape: BaseGeometry, r: float) -> BaseGeometry:
    return shape.buffer(-r).buffer(r)


@cache
def spokes(car: Car) -> BaseGeometry:
    """The grey face of the rim in 2D: nothing thinner than a line, no gap narrower than one."""
    r = rim_radius(car) - 0.02  # not flush with the side of the black part
    line = max(SPOKE_W * r, P.LINE_W)
    parts: list[BaseGeometry] = [LineString([(a * r, b * r) for a, b in spoke]).buffer(line / 2)
                                 for spoke in SPOKES]
    parts.append(Polygon([(a * r, b * r) for a, b in WEDGE]).buffer(line / 4))
    fifth = unary_union(parts)
    edge = Point(0, 0).buffer(r, 64)
    ring = edge.difference(Point(0, 0).buffer(r - max(RING_W * r, P.LINE_W), 64))
    face = unary_union([ring, *(affinity.rotate(fifth, 72 * k, origin=(0, 0))
                                for k in range(5))])
    face = (face & edge).difference(Point(0, 0).buffer(CAP_R * r, 32))
    face = face.buffer(P.MIN_GAP / 2).buffer(-P.MIN_GAP / 2)  # fill gaps that would close
    return _opened(face, P.MIN_STROKE / 2).simplify(0.005) & edge


def _section(clearance: float) -> Polygon:
    """An axle, or the hole for it, across its length: a circle with two flats."""
    r, half = AXLE_D / 2 + clearance, AXLE_H / 2 + clearance
    circle = Point(0, 0).buffer(r, 48)
    return circle & Polygon([(-9, -half), (9, -half), (9, half), (-9, half)])


def prism(shape: Polygon, height: float) -> Part:
    """A shape on the bed, `height` tall, with its holes. Its corners lie on a grid of a
    micron: closer ones make edges that OCCT cannot use."""
    shape = set_precision(shape, 1e-3)

    def face(ring):
        return make_face(Polyline(*[(x, y, 0) for x, y in ring.coords[:-1]], close=True))

    part = Part() + extrude(face(shape.exterior), amount=height, dir=(0, 0, 1))
    for hole in shape.interiors:
        part -= extrude(face(hole), amount=height, dir=(0, 0, 1))
    return part


@cache
def make_axle(car: Car, length: float | None = None) -> Part:
    """An axle on its flat, along x."""
    length = length or axle_length(car)
    body = Rot(0, 0, 90) * Rot(90, 0, 0) * prism(_section(0), length)  # its axis along x
    box = body.bounding_box()
    centre = box.center()
    return Pos(-centre.X, -centre.Y, -box.min.Z) * body


@cache
def make_tyre(car: Car) -> Part:
    """A tyre on its outer side wall."""
    r, hole, h = car.mm(car.tyre_diameter / 2), rim_radius(car) + TYRE_CLR, width(car)
    tyre = Pos(0, 0, h / 2) * Cylinder(r, h)
    edges = tyre.edges().filter_by(lambda e: abs(e.length - 2 * np.pi * r) < 0.01)
    tyre = chamfer(edges, min(SHOULDER, h / 6))
    return Part() + tyre - Pos(0, 0, h / 2) * Cylinder(hole, h + 1)


@cache
def rim_parts(car: Car) -> tuple[Part, Part]:
    """The black and the grey part of a rim, its face up."""
    r, h = rim_radius(car), rim_height(car)
    out, thick = FLANGE
    black = Pos(0, 0, (h - SPOKES_H) / 2) * Cylinder(r, h - SPOKES_H)
    black += Pos(0, 0, thick / 2) * Cylinder(r + out, thick)
    black = Part() + black - prism(_section(HUB_CLR), hole_depth(car))
    shape = spokes(car)
    grey = Part() + [prism(p, SPOKES_H) for p in getattr(shape, "geoms", [shape])]
    return black, Pos(0, 0, h - SPOKES_H) * grey


@cache
def make_rim(car: Car) -> Part:
    black, grey = rim_parts(car)
    return (Part() + black + grey).clean()


def colour_change(car: Car) -> tuple[float, str]:
    """The change to grey: before the first layer of the spokes."""
    return P.layer_top(rim_height(car) - SPOKES_H), "grey"


@cache
def on_car(car: Car) -> list[tuple[Part, str]]:
    """The four wheels and the two axles in the frame of the car, for the renders."""
    out = []
    z = car.mm(car.tyre_diameter / 2)
    black, grey = rim_parts(car)
    tyre = Pos(0, 0, FLANGE[1] + width(car)) * Rot(180, 0, 0) * make_tyre(car)
    for x in car.axles:
        for side in (1, -1):
            # the face of a rim points up in print: turn it outwards
            place = Pos(car.mm(x), side * back(car), z) * Rot(-90 * side, 0, 0)
            out += [(place * tyre, "black"), (place * black, "black"), (place * grey, "grey")]
        axle = make_axle(car)
        middle = Pos(0, 0, -AXLE_H / 2) * axle
        out.append((Pos(car.mm(x), 0, z) * Rot(0, 0, 90) * middle, "black"))
    return out




