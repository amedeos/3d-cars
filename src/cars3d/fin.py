"""The aerial on the roof: a small black fin that stands in a shallow pocket.

It prints standing on its base, and every layer lies inside the one below it.
"""

from functools import cache

import numpy as np
import shapely.affinity
from build123d import Part, Plane, Polyline, Pos, extrude, make_face
from shapely.geometry import Polygon, box

from . import params as P
from .car import Car
from .skin import skin

SINK = P.layers(2)  # how deep the fin stands in the roof (mm)
CLR = 0.12  # round the fin in its pocket (mm)
GLUE = 0.1
NOSE = 0.45  # the share of the length over which the fin gets wide
SHORTEST = 1.2  # of the top layer (mm)


@cache
def frame(car: Car) -> tuple[Plane, float]:
    """On the roof: x to the rear along the fin, z out of the roof; and the length of the fin."""
    front, rear = (skin(car).from_top(car.mm(x), 0.0) for x in (car.fin.front, car.fin.rear))
    along = (rear - front) / np.linalg.norm(rear - front)
    return (Plane(origin=tuple(front), x_dir=tuple(along), z_dir=(-along[2], 0, along[0])),
            float(np.linalg.norm(rear - front)))


@cache
def base(car: Car) -> Polygon:
    """The outline at the roof: pointed in front, a little narrower at the rear."""
    length, half = frame(car)[1], car.mm(car.fin.width) / 2
    s = np.r_[np.linspace(0, NOSE, 12), 1.0]
    wide = half * np.r_[np.sqrt(1 - (1 - s[:-1] / NOSE) ** 2), 0.8]
    return Polygon([*zip(s * length, wide), *zip(s[::-1] * length, -wide[::-1])])


@cache
def layers(car: Car) -> list[Polygon]:
    length, high = frame(car)[1], car.mm(car.fin.height)
    out = []
    while True:
        over = (len(out) + 0.5) * P.LAYER - SINK  # the middle of the layer, over the roof
        share = max(0.0, over / high)
        start = length * share ** 0.6  # the front edge rises slowly, and then steeply
        if share >= 1 or length - start < SHORTEST:
            return out
        slim = max(1 - 0.55 * share, P.LINE_W / car.mm(car.fin.width))
        shape = shapely.affinity.scale(base(car), 1, slim, origin=(0, 0))
        out.append(shape & box(start, -length, length, length))


def _prism(shape: Polygon, height: float) -> Part:
    ring = shape.simplify(0.005).exterior.coords[:-1]
    return Part() + extrude(make_face(Polyline(*[(*p, 0) for p in ring], close=True)),
                            amount=height, dir=(0, 0, 1))


@cache
def fits(car: Car) -> bool:
    return bool(car.fin) and car.mm(car.fin.width) > 2 * P.LINE_W and len(layers(car)) >= 5


@cache
def make_fin(car: Car) -> Part:
    return Part() + [Pos(0, 0, k * P.LAYER) * _prism(shape, P.LAYER)
                     for k, shape in enumerate(layers(car))]


@cache
def pocket(car: Car) -> Part:
    """What the pocket takes from the roof."""
    deep = SINK + GLUE
    return frame(car)[0].location * Pos(0, 0, -deep) * _prism(base(car).buffer(CLR), deep + 2)


@cache
def on_car(car: Car) -> Part:
    return frame(car)[0].location * Pos(0, 0, -SINK) * make_fin(car)
