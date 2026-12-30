"""Find points on the skin of the car, and unroll pieces of it.

A window is drawn as an outline in the side view (x, z) or in the top view (x, y). `Skin`
puts such a point on the surface. `unroll` flattens a piece of the skin, as you would flatten
a label: it keeps the distances between neighbouring points as well as it can.
"""

from functools import cache

import numpy as np
import shapely
from scipy.interpolate import LinearNDInterpolator
from scipy.optimize import least_squares
from scipy.sparse import coo_matrix
from shapely.geometry import Point, Polygon

from . import body
from .car import Car
from .surface import splines


class Skin:
    """The left half of the body's surface (printed mm), as functions of a view."""

    def __init__(self, car: Car) -> None:
        # the same surface as the body's, so fine that straight lines between its points are
        # enough. Straight lines between the stations of the grid were up to 0.2 mm off
        u, v = np.linspace(0, 1, 600), np.linspace(0.5, 1, 800)
        x, y, z = (part(u, v) for part in splines(body.grid(car)))
        self.x = x[:, 0]  # every section lies in a plane across x
        self.sections = np.stack([y, z], axis=1)

    def _section(self, x: float) -> tuple[np.ndarray, np.ndarray]:
        k = int(np.clip(np.searchsorted(self.x, x) - 1, 0, len(self.x) - 2))
        t = (x - self.x[k]) / (self.x[k + 1] - self.x[k])
        y, z = (1 - t) * self.sections[k] + t * self.sections[k + 1]
        return y, z

    def from_side(self, x: float, z: float) -> np.ndarray:
        """The point of the left flank, above the widest line, at x and z."""
        ys, zs = self._section(x)
        flank = slice(0, int(ys.argmax()) + 1)
        return np.array([x, np.interp(-z, -zs[flank], ys[flank]), z])

    def from_top(self, x: float, y: float) -> np.ndarray:
        """The point of the roof side of the skin at x and y (y < 0 is the right side)."""
        ys, zs = self._section(x)
        roof = slice(0, int(ys.argmax()) + 1)
        return np.array([x, y, np.interp(abs(y), ys[roof], zs[roof])])

    def normal(self, view: str, a: float, b: float, step: float = 0.05) -> np.ndarray:
        """The unit normal that points out of the car."""
        at = getattr(self, view)
        n = np.cross(at(a + step, b) - at(a - step, b), at(a, b + step) - at(a, b - step))
        n /= np.linalg.norm(n)
        out = np.array([0, 1, 0.2]) if view == "from_side" else np.array([0, 0, 1])
        return n if n @ out > 0 else -n


@cache
def skin(car: Car) -> Skin:
    return Skin(car)


def unroll(outline: np.ndarray, lift, spacing: float):
    """The flat shape of a piece of skin: `outline` holds its points (n, 2) in a view, and
    `lift` puts such a point on the skin. Returns the function that lays points of the view
    flat, near their place in the view, and the largest strain: how much a distance inside the
    piece has to change."""
    area = Polygon(outline)
    low, high = outline.min(axis=0), outline.max(axis=0)
    inner = area.buffer(-0.4 * spacing)
    grid = [(a, b) for a in np.arange(low[0], high[0], spacing)
            for b in np.arange(low[1], high[1], spacing) if inner.contains(Point(a, b))]
    flat = np.vstack([outline, np.array(grid).reshape(-1, 2)])
    triangles = shapely.delaunay_triangles(shapely.MultiPoint(flat))
    index = {tuple(p): k for k, p in enumerate(flat)}
    edges = set()
    for t in triangles.geoms:
        if area.buffer(1e-6).contains(t.representative_point()):
            a, b, c = (index[p] for p in t.exterior.coords[:3])
            edges |= {tuple(sorted(e)) for e in ((a, b), (b, c), (c, a))}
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
    strain = np.abs(result.fun) / length
    return LinearNDInterpolator(flat, result.x.reshape(n, 2)), float(strain.max())
