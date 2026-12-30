"""Find points on the skin of the car, and unroll pieces of it.

A panel is drawn as an outline in a view: from the side (x, z), from the top (x, y), or
around the nose or the tail (a, z), where a is an angle about a vertical axis inside the car,
as a length at the radius AROUND. `Skin` puts such a point on the surface. `unroll` flattens a piece of the skin, as you would flatten
a label: it keeps the distances between neighbouring points as well as it can.
"""

from functools import cache, lru_cache

import numpy as np
import shapely
from scipy.interpolate import LinearNDInterpolator
from scipy.optimize import least_squares
from scipy.sparse import coo_matrix
from shapely.geometry import Point, Polygon

from . import body
from .car import Car
from .surface import splines

AROUND = 800.0  # real mm
AXIS = {"around_front": -250.0, "around_rear": 500.0}  # x of the axis, from the axle (real mm)


class Skin:
    """The left half of the body's surface (printed mm), as functions of a view."""

    def __init__(self, car: Car) -> None:
        # the same surface as the body's, so fine that straight lines between its points are
        # enough. Straight lines between the stations of the grid were up to 0.2 mm off
        u, v = np.linspace(0, 1, 600), np.linspace(0.5, 1, 800)
        x, y, z = (part(u, v) for part in splines(body.grid(car)))
        self.x = x[:, 0]  # every section lies in a plane across x
        self.sections = np.stack([y, z], axis=1)
        # y of every section on a grid of heights, for the views around the nose and the tail
        self.heights = np.linspace(z[:, -1].max(), z.max(), 3000)
        self.widths = np.array([np.interp(-self.heights, -b, a) for a, b in zip(y, z)])
        self.tops = z[:, 0]
        self.radius = car.mm(AROUND)
        self.axis = {view: car.mm(axle + AXIS[view]) for view, axle in zip(AXIS, car.axles)}

    def _section(self, x: float) -> tuple[np.ndarray, np.ndarray]:
        k = int(np.clip(np.searchsorted(self.x, x) - 1, 0, len(self.x) - 2))
        t = (x - self.x[k]) / (self.x[k + 1] - self.x[k])
        y, z = (1 - t) * self.sections[k] + t * self.sections[k + 1]
        return y, z

    def from_side(self, x: float, z: float) -> np.ndarray:
        """The point of the left side at x and z. A section has one y for each z."""
        ys, zs = self._section(x)
        return np.array([x, np.interp(-z, -zs, ys), z])

    def from_top(self, x: float, y: float) -> np.ndarray:
        """The point of the roof side of the skin at x and y (y < 0 is the right side)."""
        ys, zs = self._section(x)
        roof = slice(0, int(ys.argmax()) + 1)
        return np.array([x, y, np.interp(abs(y), ys[roof], zs[roof])])

    @lru_cache(maxsize=20000)  # noqa: B019  (there is one Skin for each car)
    def _polar(self, view: str, z: float) -> tuple[np.ndarray, np.ndarray]:
        """The outline of the car at the height z, from the centre line at the nose or at the
        tail to the flank: angle about the axis, and distance from it."""
        k = int(np.clip(np.searchsorted(self.heights, z) - 1, 0, len(self.heights) - 2))
        t = (z - self.heights[k]) / (self.heights[k + 1] - self.heights[k])
        there = self.tops >= z  # the other stations are lower than z
        x = self.x[there]
        y = ((1 - t) * self.widths[there, k] + t * self.widths[there, k + 1])
        ahead = x - self.axis[view]
        if view == "around_front":
            ahead = -ahead
        else:
            y, ahead = y[::-1], ahead[::-1]
        near = ahead > -2 * self.radius
        y, ahead = y[near], ahead[near]
        # the end of the car is flat: from the centre line, in steps so small that the distance
        # from the axis may be interpolated between them
        flat = np.linspace(0, y[0], 60, endpoint=False)
        y, ahead = np.r_[flat, y], np.r_[np.full(60, ahead[0]), ahead]
        return np.arctan2(y, ahead), np.hypot(y, ahead)

    def _around(self, view: str, a: float, z: float) -> np.ndarray:
        angle = a / self.radius
        r = np.interp(abs(angle), *self._polar(view, z))
        forward = -1 if view == "around_front" else 1
        return np.array([self.axis[view] + forward * r * np.cos(angle), r * np.sin(angle), z])

    def around_front(self, a: float, z: float) -> np.ndarray:
        return self._around("around_front", a, z)

    def around_rear(self, a: float, z: float) -> np.ndarray:
        return self._around("around_rear", a, z)

    def turned(self, view: str, x: float, z: float) -> float:
        """a, for a view around the car, of the left point at x and z. At the ends of the car
        it is 0, the centre line."""
        if min(abs(x - self.x[0]), abs(x - self.x[-1])) < 1e-6:  # not ==: they are computed
            return 0.0
        ahead = (x - self.axis[view]) * (-1 if view == "around_front" else 1)
        return float(np.arctan2(self.from_side(x, z)[1], ahead)) * self.radius

    def normal(self, view: str, a: float, b: float) -> np.ndarray:
        """The unit normal that points out of the car."""
        at, step = getattr(self, view), 0.05 if view.startswith("from") else 0.3
        n = np.cross(at(a + step, b) - at(a - step, b), at(a, b + step) - at(a, b - step))
        n /= np.linalg.norm(n)
        here = at(a, b)
        middle = np.array([np.clip(here[0], *self.axis.values()), 0, 0.5 * self.heights[-1]])
        return n if n @ (here - middle) > 0 else -n


@cache
def skin(car: Car) -> Skin:
    return Skin(car)


def triangulated(outline: np.ndarray, spacing: float) -> tuple[np.ndarray, np.ndarray]:
    """A triangle mesh of a shape: its nodes (n, 2), the points of the outline first, then a
    grid of points `spacing` apart inside; and the triangles (m, 3), as indices of nodes."""
    area = Polygon(outline)
    low, high = outline.min(axis=0), outline.max(axis=0)
    inner = area.buffer(-0.5 * spacing)
    grid = [(a, b) for a in np.arange(low[0], high[0], spacing)
            for b in np.arange(low[1], high[1], spacing) if inner.contains(Point(a, b))]
    nodes = np.vstack([outline, np.array(grid).reshape(-1, 2)])
    index = {tuple(p): k for k, p in enumerate(nodes)}
    near = area.buffer(1e-6)
    triangles = [[index[p] for p in t.exterior.coords[:3]]
                 for t in shapely.delaunay_triangles(shapely.MultiPoint(nodes)).geoms
                 if near.contains(t.representative_point())]
    return nodes, np.array(triangles)


def unroll(outline: np.ndarray, lift, spacing: float):
    """The flat shape of a piece of skin: `outline` holds its points (n, 2) in a view, and
    `lift` puts such a point on the skin. Returns the function that lays points of the view
    flat, near their place in the view, and the largest strain: how much a distance inside the
    piece has to change."""
    flat, triangles = triangulated(outline, spacing)
    edges = {tuple(sorted(e)) for a, b, c in triangles.tolist() for e in ((a, b), (b, c), (c, a))}
    i, j = np.array(sorted(edges)).T
    solid = np.array([lift(a, b) for a, b in flat])
    length = np.linalg.norm(solid[i] - solid[j], axis=1)
    n, m = len(flat), len(i)
    rows = np.repeat(np.arange(m), 4)
    columns = np.stack([2 * i, 2 * i + 1, 2 * j, 2 * j + 1], axis=1).ravel()

    def error(p: np.ndarray) -> np.ndarray:
        d = p.reshape(n, 2)
        return np.linalg.norm(d[i] - d[j], axis=1) - length

    def slope(p: np.ndarray) -> coo_matrix:
        d = p.reshape(n, 2)
        u = d[i] - d[j]
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        return coo_matrix((np.hstack([u, -u]).ravel(), (rows, columns)), (m, 2 * n)).tocsr()

    result = least_squares(error, flat.ravel(), slope, method="trf", x_scale=1.0, xtol=1e-10)
    # a very short distance says little: a hair of change is a large share of it
    long = length > 0.25 * spacing
    strain = np.abs(result.fun[long]) / length[long]
    laid, count = result.x.reshape(n, 2), len(outline)
    inside = LinearNDInterpolator(flat, laid)

    def to_flat(points: np.ndarray) -> np.ndarray:
        points = np.asarray(points, float)
        out = inside(points)
        # a point on the edge can fall just outside the triangles: take the nearest point of the
        # edge. (The nearest node instead made a saw of the edge, 0.13 mm deep.)
        start, step = flat[:count], np.roll(flat[:count], -1, axis=0) - flat[:count]
        after = np.roll(laid[:count], -1, axis=0)
        for k in np.nonzero(np.isnan(out[:, 0]))[0]:
            t = np.clip(((points[k] - start) * step).sum(axis=1) / (step**2).sum(axis=1), 0, 1)
            off = np.linalg.norm(start + t[:, None] * step - points[k], axis=1)
            near = off.argmin()
            if off[near] > 0.1:
                raise ValueError("a point outside the piece cannot be laid flat")
            out[k] = (1 - t[near]) * laid[near] + t[near] * after[near]
        return out

    return to_flat, float(strain.max())
