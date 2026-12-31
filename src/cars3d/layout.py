"""Where the parts of a plate lie on the bed: close together, round the middle.

The middle of the bed has the most even temperature, and a compact plate needs less travel. The
largest part goes first, and every other one to the best free place beside those before it. The
parts keep their direction, so that the lines of the ironing run the same way on all of them.
"""

import numpy as np
from scipy.signal import fftconvolve
from shapely import MultiPolygon, Polygon, affinity, contains_xy, union_all

from . import params as P

STEP = 1.0  # between the places that are tried (mm)
EDGE = 2.0  # what stays free along the edge of the bed (mm)
FINE = 0.05  # shadows are simplified by this (mm)


def shadow(part) -> MultiPolygon:
    """The outline of a part from above."""
    vertices, triangles = part.tessellate(0.05, 0.2)
    return _outline(np.array([(v.X, v.Y) for v in vertices]), triangles)


def _outline(points: np.ndarray, triangles) -> MultiPolygon:
    """The union of flat triangles. Another processor gives other last digits, and simplify()
    makes much larger differences of them: two mirrored parts would change places, and the maps in
    the README would name the wrong one. So the points are rounded first."""
    points = np.round(points, 4)
    flat = [Polygon(points[list(triangle)]) for triangle in triangles]
    shape = union_all([p for p in flat if p.area > 1e-6]).buffer(0.01).simplify(FINE)
    return shape if isinstance(shape, MultiPolygon) else MultiPolygon([shape])


def _by_size(shapes) -> list[int]:
    """The numbers of the shapes, the largest first. Shapes that differ by less than 1 %, like a
    left and a right part, keep their order."""
    size = [shape.convex_hull.area for shape in shapes]
    order, group = [], []
    for k in sorted(range(len(shapes)), key=lambda k: -size[k]):
        if group and size[k] < 0.99 * size[group[-1]]:
            order += sorted(group)
            group = []
        group.append(k)
    return order + sorted(group)


def _corners(shapes) -> np.ndarray:
    """The corners of the hulls of some shapes, seen from the middle of the bed."""
    return np.vstack([shape.convex_hull.exterior.coords for shape in shapes]) - np.array(
        P.BED[:2]) / 2


def reach(shapes) -> float:
    """How far the furthest corner is from the middle of the bed."""
    return float(np.hypot(*_corners(shapes).T).max())


def _free(shape, done, gap: float, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The places on the grid where the middle of a shape may go: on the bed, and `gap` away
    from the shapes in `done`."""
    x0, y0, x1, y1 = shape.bounds  # its middle is at 0, 0
    free = ((x + x0 >= EDGE) & (x + x1 <= P.BED[0] - EDGE)
            & (y + y0 >= EDGE) & (y + y1 <= P.BED[1] - EDGE))
    if not done:
        return free
    # slide the shape over the bed as an image, and count the points that it shares with the
    # others. One step more than the gap makes up for the grid
    taken = contains_xy(union_all(done).buffer(gap + STEP), x, y).astype(float)
    i0, j0 = int(np.floor(x0 / STEP)) - 1, int(np.floor(y0 / STEP)) - 1
    i, j = np.meshgrid(np.arange(i0, int(np.ceil(x1 / STEP)) + 2),
                       np.arange(j0, int(np.ceil(y1 / STEP)) + 2), indexing="ij")
    image = contains_xy(shape.buffer(STEP / 2), i * STEP, j * STEP).astype(float)
    shared = fftconvolve(taken, image[::-1, ::-1])
    # shared[a, b] belongs to the place a - (n - 1) - i0 on the grid
    a = np.arange(x.shape[0]) + image.shape[0] - 1 + i0
    b = np.arange(x.shape[1]) + image.shape[1] - 1 + j0
    inside = np.ix_((0 <= a) & (a < shared.shape[0]), (0 <= b) & (b < shared.shape[1]))
    clear = np.zeros_like(free)
    clear[inside] = shared[np.ix_(a[inside[0].ravel()], b[inside[1].ravel()])] < 0.5
    return free & clear


def _one_by_one(shapes, gap: float, way: str) -> list | None:
    """The shapes on the bed, or None if one finds no place. Each goes where the shapes so far
    stay closest to the middle ("round"), where the box round them stays smallest ("box"), or
    as far to the front left as it can ("corner")."""
    x, y = np.meshgrid(np.arange(0, P.BED[0] + STEP, STEP), np.arange(0, P.BED[1] + STEP, STEP),
                       indexing="ij")
    middle = np.array(P.BED[:2]) / 2
    at, done = {}, []
    for k in _by_size(shapes):
        x0, y0, x1, y1 = shapes[k].bounds
        shape = affinity.translate(shapes[k], -(x0 + x1) / 2, -(y0 + y1) / 2)
        free = _free(shape, done, gap, x, y)
        if not free.any():
            return None
        if way == "corner":
            size = 10 * y + x
        elif way == "box" and done:
            u, v = (x1 - x0) / 2, (y1 - y0) / 2
            a0, b0, a1, b1 = union_all(done).bounds
            size = np.hypot(np.maximum(a1, x + u) - np.minimum(a0, x - u),
                            np.maximum(b1, y + v) - np.minimum(b0, y - v)) / 2
        else:
            hull = _corners([shape]) + middle
            size = np.hypot(x[..., None] - middle[0] + hull[:, 0],
                            y[..., None] - middle[1] + hull[:, 1]).max(axis=-1)
            size = np.maximum(size, reach(done) if done else 0)
        # among equal places, the one nearest to the middle
        # rounded, so that of two equal places everybody takes the same one
        size = np.round(size + 0.05 * np.hypot(x - middle[0], y - middle[1]), 3)
        i, j = np.unravel_index(np.where(free, size, np.inf).argmin(), free.shape)
        at[k] = affinity.translate(shape, x[i, j], y[i, j])
        done.append(at[k])
    x0, y0, x1, y1 = union_all(done).bounds  # all together to the middle
    move = middle - [(x0 + x1) / 2, (y0 + y1) / 2]
    return [affinity.translate(at[k], *move) for k in range(len(shapes))]


def pack(shapes: list, gap: float) -> list | None:
    """The shapes on the bed, at least `gap` apart, or None if they do not fit. The best one of
    three ways: none is the best for every plate, and with a large part in the middle, a second
    large one has no place."""
    found = [layout for way in ("round", "box", "corner")
             if (layout := _one_by_one(shapes, gap, way)) is not None]
    return min(found, key=lambda layout: round(reach(layout), 2)) if found else None
