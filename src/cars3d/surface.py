"""One smooth surface through a grid of points.

The body of a car is one bicubic B-spline that interpolates its grid. scipy computes it, and
OCCT only stores it. The two ways that OCCT offers did not work for a car: a loft through 60
sections had spikes at the nose and waves everywhere, and
`Face.make_surface_from_array_of_points` (an approximation) waved along the open edges.
"""

import numpy as np
from build123d import Edge, Face, Shell, Solid, Wire
from scipy.interpolate import RectBivariateSpline


def _knots(knots: np.ndarray):
    from nanocct.NCollection import NCollection_Array1

    values, counts = np.unique(knots, return_counts=True)
    where = NCollection_Array1[float](1, len(values))
    times = NCollection_Array1[int](1, len(values))
    for k, (value, count) in enumerate(zip(values, counts)):
        where.SetValue(k + 1, float(value))
        times.SetValue(k + 1, int(count))
    return where, times


def splines(grid: np.ndarray) -> list[RectBivariateSpline]:
    """x, y and z of the surface through a grid, as functions of u and v in 0..1."""
    u, v = np.linspace(0, 1, grid.shape[0]), np.linspace(0, 1, grid.shape[1])
    return [RectBivariateSpline(u, v, grid[..., k], s=0) for k in range(3)]


def bicubic(grid: np.ndarray) -> Face:
    """The bicubic surface through a grid of points, shape (n, m, 3). This function is the
    only one that uses build123d's CAD kernel directly."""
    from nanocct.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from nanocct.Geom import Geom_BSplineSurface
    from nanocct.gp import gp_Pnt
    from nanocct.NCollection import NCollection_Array2

    n, m, _ = grid.shape
    parts = splines(grid)
    poles = np.stack([s.get_coeffs().reshape(n, m) for s in parts], axis=-1)
    array = NCollection_Array2[gp_Pnt](1, n, 1, m)
    for i in range(n):
        for j in range(m):
            array.SetValue(i + 1, j + 1, gp_Pnt(*map(float, poles[i, j])))
    (ku, mu), (kv, mv) = (_knots(k) for k in parts[0].get_knots())
    surface = Geom_BSplineSurface(array, ku, kv, mu, mv, 3, 3)
    return Face(BRepBuilderAPI_MakeFace(surface, 1e-6).Face())


def closed(grid: np.ndarray) -> Solid:
    """The solid under a skin: grid[0] and grid[-1] lie in planes across x (the end caps),
    and a ruled face joins the two long edges, grid[:, 0] and grid[:, -1]."""
    skin = bicubic(grid)
    edges = sorted(skin.edges(), key=lambda e: e.bounding_box().size.X)
    ends, (a, b) = edges[:2], edges[2:]
    if (a @ 0 - b @ 0).length > (a @ 0 - b @ 1).length:
        b = b.reversed()
    caps = [Face(Wire([e, Edge.make_line(e @ 1, e @ 0)])) for e in ends]
    return Solid(Shell([skin, Face.make_surface_from_curves(a, b), *caps]))


def inside(grid: np.ndarray, wall: float) -> np.ndarray:
    """The grid moved `wall` inwards along its normals; the two ends stay in planes across x.
    Every point must keep its place in the grid, so the wall must be thinner than the
    smallest radius of the skin."""
    normal = np.cross(np.gradient(grid, axis=0), np.gradient(grid, axis=1))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    middle = grid.mean(axis=(0, 1))
    if np.sum(normal * (grid - middle), axis=2).mean() < 0:
        normal = -normal
    out = grid - wall * normal
    out[0, :, 0], out[-1, :, 0] = grid[0, 0, 0] + wall, grid[-1, 0, 0] - wall
    return out
