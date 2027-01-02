"""Headless previews: a small numpy z-buffer rasteriser (no OpenGL needed).

Smooth shading inside each CAD face, crisp edges between faces, outlines from depth and
normal discontinuities. Good enough to judge shapes and to make listing images.
The rasteriser comes from the owner's 3d-linux.
"""

from pathlib import Path

import numpy as np
from PIL import Image

from .car import Car, Lamp
from .filaments import rgb
from .params import OUT

# the normals come from the triangles: at 0.2 rad a smooth car body had triangles so large
# that their shading showed dents that are not there
ANGLE = 0.05  # rad


def _rgb(color) -> np.ndarray:
    return np.array(rgb(color) if isinstance(color, str) else color, dtype=float)


def _mesh(shape, tolerance: float):
    """Triangles plus per-vertex normals averaged within each CAD face."""
    tris, norms = [], []
    shapes = shape if isinstance(shape, (list, tuple)) else [shape]
    for face in (f for sh in shapes for f in sh.faces()):
        verts, idx = face.tessellate(tolerance, ANGLE)
        if not idx:
            continue
        v = np.array([[p.X, p.Y, p.Z] for p in verts])
        t = np.array(idx)
        fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        vn = np.zeros_like(v)
        for k in range(3):
            np.add.at(vn, t[:, k], fn)
        vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
        tris.append(v[t])
        norms.append(vn[t])
    if not tris:
        return np.zeros((0, 3, 3)), np.zeros((0, 3, 3))
    return np.concatenate(tris), np.concatenate(norms)


def _look_at(eye, target, up=(0, 0, 1)):
    f = np.asarray(target, float) - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return np.stack([r, u, -f])  # rows: camera x, y, z (camera looks along -z)


# at zoom 1, the object fills the image but for this share of its width or height on each
# side (whichever is tighter): render() fits what the camera really sees, so a wide object
# in an upright image is not cut off
MARGIN = 0.06
# render()'s camera and image when the caller gives none (gif() fits with the same ones)
ELEV, AZIM, SIZE, TOLERANCE = 28.0, -60.0, (900, 700), 0.08


def _meshes(items, tolerance: float = TOLERANCE) -> list:
    """(triangles, normals, colour) of every (shape, colour) item."""
    return [(*_mesh(s, tolerance), _rgb(c)) for s, c in items]


def _vertices(meshes) -> np.ndarray:
    """Every vertex of the meshes, as rows of x, y, z."""
    return np.concatenate([m[0].reshape(-1, 3) for m in meshes if len(m[0])])


def _points(items, tolerance: float = TOLERANCE) -> np.ndarray:
    """Every mesh vertex of [(shape, colour), ...], as rows of x, y, z."""
    return _vertices(_meshes(items, tolerance))


def _camera(pts, elev, azim, target=None, distance=None):
    """Eye, rotation (rows: camera x, y, z) and viewing direction for a camera that looks at
    the middle of the points (or at target) from these angles."""
    lo, hi = pts.min(0), pts.max(0)
    center = (lo + hi) / 2 if target is None else np.asarray(target, float)
    radius = np.linalg.norm(hi - lo) / 2
    el, az = np.radians(elev), np.radians(azim)
    direction = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    eye = center + direction * (distance or radius * 3.2)
    return eye, _look_at(eye, center), direction


def fit(pts, size, elev, azim, target=None, distance=None) -> float:
    """The focal length (pixels of an image of `size`) at which the points fill the image
    up to MARGIN on its tighter side, seen from this camera."""
    eye, rot, _ = _camera(pts, elev, azim, target, distance)
    cam = (pts - eye) @ rot.T
    z = np.maximum(-cam[:, 2], 1e-3)
    spread_x, spread_y = np.abs(cam[:, 0] / z).max(), np.abs(cam[:, 1] / z).max()
    return (1 - 2 * MARGIN) * min(size[0] / 2 / spread_x, size[1] / 2 / spread_y)


def projection(eye, rot, focal: float, size):
    """The function that turns points (n, 3) into pixels (n, 2) of an image of `size`: for lines
    and names over a render()."""
    def pixels(points) -> np.ndarray:
        cam = (np.atleast_2d(np.asarray(points, float)) - eye) @ rot.T
        return np.column_stack([size[0] / 2 - focal * cam[:, 0] / cam[:, 2],
                                size[1] / 2 + focal * cam[:, 1] / cam[:, 2]])
    return pixels


BATCH = 3_000_000  # pixels that _raster() looks at in one go: about 0.5 GB of memory


def _raster(meshes, eye, rot, focal: float, w: int, h: int):
    """Depth, normal and colour of the nearest triangle at every pixel. numpy works on whole
    batches of triangles whose bounding boxes have about the same size: a loop over the
    100,000 triangles of a car took minutes."""
    zbuf, nbuf, cbuf = np.full(w * h, np.inf), np.zeros((w * h, 3)), np.zeros((w * h, 3))
    for tri, normals, colour in meshes:
        cam = (tri - eye) @ rot.T  # (n, 3, 3) camera space
        z = -cam[..., 2]
        ok = (z > 1e-3).all(axis=1)
        cam, z, normals = cam[ok], z[ok], normals[ok]
        x, y = w / 2 + focal * cam[..., 0] / z, h / 2 - focal * cam[..., 1] / z
        x0 = np.clip(np.floor(x.min(axis=1)), 0, w).astype(int)
        y0 = np.clip(np.floor(y.min(axis=1)), 0, h).astype(int)
        x1 = np.clip(np.ceil(x.max(axis=1)), -1, w - 1).astype(int)
        y1 = np.clip(np.ceil(y.max(axis=1)), -1, h - 1).astype(int)
        area = ((y[:, 1] - y[:, 2]) * (x[:, 0] - x[:, 2])
                + (x[:, 2] - x[:, 1]) * (y[:, 0] - y[:, 2]))
        visible = (x1 >= x0) & (y1 >= y0) & (np.abs(area) > 1e-9)
        side = np.maximum(x1 - x0, y1 - y0) + 1
        size, smaller = 2, 0
        while smaller < max(w, h):
            chosen = np.nonzero(visible & (side <= size) & (side > smaller))[0]
            down, right = np.divmod(np.arange(size * size), size)
            step = max(1, BATCH // (size * size))
            for k in range(0, len(chosen), step):
                i = chosen[k:k + step]
                px, py = x0[i, None] + right, y0[i, None] + down
                gx, gy = px + 0.5 - x[i, 2, None], py + 0.5 - y[i, 2, None]
                l0 = ((y[i, 1] - y[i, 2])[:, None] * gx
                      + (x[i, 2] - x[i, 1])[:, None] * gy) / area[i, None]
                l1 = ((y[i, 2] - y[i, 0])[:, None] * gx
                      + (x[i, 0] - x[i, 2])[:, None] * gy) / area[i, None]
                l2 = 1 - l0 - l1
                a, b = np.nonzero((l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
                                  & (px <= x1[i, None]) & (py <= y1[i, None]))
                t, at = i[a], py[a, b] * w + px[a, b]
                weights = np.stack([l0[a, b], l1[a, b], l2[a, b]], axis=1) / z[t]
                inverse = weights.sum(axis=1)  # perspective-correct depth
                np.minimum.at(zbuf, at, 1 / inverse)
                win = 1 / inverse <= zbuf[at]
                at, t = at[win], t[win]
                nbuf[at] = np.einsum("ij,ijk->ik", weights[win], normals[t])
                cbuf[at] = colour
            size, smaller = 2 * size, size
    nbuf /= np.linalg.norm(nbuf, axis=1, keepdims=True) + 1e-12
    return zbuf.reshape(h, w), nbuf.reshape(h, w, 3), cbuf.reshape(h, w, 3)


def render(items, path, elev=ELEV, azim=AZIM, zoom=1.0, size=SIZE, ss=2, target=None,
           distance=None, tolerance=TOLERANCE, focal=None, meshes=None,
           background=((0.93, 0.92, 0.95), (0.72, 0.70, 0.76))):
    """Render [(shape, colour), ...] to `path`. Angles in degrees, azim around +z.

    focal: the focal length at zoom 1, in pixels of the image; None fits the object into
    the image (fit()). gif() gives every frame the same one, so the object keeps its size.
    meshes: _meshes(items) made already (gif() tessellates a turn's items only once).
    Returns the projection() of the image.
    """
    meshes = _meshes(items, tolerance) if meshes is None else meshes
    pts = _vertices(meshes)
    eye, rot, direction = _camera(pts, elev, azim, target, distance)
    w, h = size[0] * ss, size[1] * ss
    if focal is None:
        focal = fit(pts, size, elev, azim, target, distance)
    pixels = projection(eye, rot, focal * zoom, size)
    focal *= ss * zoom

    light = rot.T @ np.array([-0.45, 0.65, 0.62])
    light /= np.linalg.norm(light)
    fill = rot.T @ np.array([0.6, -0.2, 0.75])
    fill /= np.linalg.norm(fill)

    zbuf, nbuf, cbuf = _raster(meshes, eye, rot, focal, w, h)
    hit = np.isfinite(zbuf)
    n = nbuf
    view = direction  # towards the camera
    flip = (n @ view) < 0
    n[flip] *= -1
    diff = np.clip(n @ light, 0, 1)
    diff2 = np.clip(n @ fill, 0, 1)
    half = light + view
    half /= np.linalg.norm(half)
    spec = np.clip(n @ half, 0, 1) ** 40
    shade = 0.28 + 0.62 * diff + 0.18 * diff2
    img = cbuf * shade[..., None] + 0.22 * spec[..., None]

    # outlines from depth / normal discontinuities
    zf = np.where(hit, zbuf, zbuf[hit].max() * 1.5 if hit.any() else 1)
    edge = np.zeros_like(zf, dtype=bool)
    for axis in (0, 1):  # compare each pixel with its next neighbour (no wrap-around)
        a = [slice(None)] * 2
        b = [slice(None)] * 2
        a[axis], b[axis] = slice(None, -1), slice(1, None)
        a, b = tuple(a), tuple(b)
        dz = np.abs(zf[a] - zf[b])
        dn = 1 - np.sum(n[a] * n[b], axis=2)
        edge[a] |= (dz > 0.004 * zf[a]) | ((dn > 0.35) & hit[a])
    img[edge & hit] *= 0.35

    top, bottom = (np.array(c) for c in background)
    t = np.linspace(0, 1, h)[:, None, None]
    bg = top * (1 - t) + bottom * t
    out = np.where(hit[..., None], img, np.broadcast_to(bg, img.shape))
    out = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(out).resize(size, Image.LANCZOS).save(path)
    return pixels


def gif(frames_items, path, duration=80, per_frame=None, bounce=True, **kw):
    """Render an iterable of item lists into an animated GIF that plays forth and back
    (bounce=False: it only plays forth, for a full turn).

    per_frame: optional list of extra render() arguments, one dict per frame (camera moves).
    Every frame gets the focal length that fits the object in all of them, so it does not
    grow and shrink as the camera turns.
    """
    frames = list(frames_items)
    if not frames:
        raise ValueError("gif() needs at least one frame")
    path = Path(path)
    tmp_paths = [path.with_suffix(f".{k:03d}.png") for k in range(len(frames))]
    views = [{**kw, **(per_frame[k] if per_frame else {})} for k in range(len(frames))]
    made = {}  # the frames of a turn share one item list: tessellate it once (~2 s)

    def meshes(items, view):
        key = (id(items), view.get("tolerance", TOLERANCE))
        if key not in made:
            made[key] = _meshes(items, key[1])
        return made[key]

    focal = min(fit(_vertices(meshes(items, v)), v.get("size", SIZE), v.get("elev", ELEV),
                    v.get("azim", AZIM), v.get("target"), v.get("distance"))
                for items, v in zip(frames, views))
    try:
        images = []
        for items, view, tmp in zip(frames, views, tmp_paths):
            render(items, tmp, **{"focal": focal, "meshes": meshes(items, view), **view})
            images.append(Image.open(tmp).convert("P", palette=Image.ADAPTIVE))
        seq = images + images[-2:0:-1] if bounce else images
        seq[0].save(path, save_all=True, append_images=seq[1:], duration=duration, loop=0)
    finally:
        for tmp in tmp_paths:
            tmp.unlink(missing_ok=True)


# the car: from the front and the rear left (the light comes from there), and from the left
# side with nearly parallel rays
VIEWS = {
    "front": {"elev": 9, "azim": 218, "size": (1200, 640), "distance": 320},
    "rear": {"elev": 11, "azim": -42, "size": (1200, 640), "distance": 320},
    "tail": {"elev": 14, "azim": -38, "size": (1200, 640), "distance": 260},
    "side": {"elev": 0, "azim": 270, "size": (1400, 520), "distance": 4000},
}


def car_items(car: Car) -> list:
    """(solid, filament) of every part, in its place on the car."""
    from build123d import Plane

    from . import bar, chassis, fin, mirror, wheels
    from .panels import lights, lights_on_car, used
    from .shell import make_body
    from .spoiler import fitted as fitted_wing
    from .standing import fitted

    items = [(make_body(car), car.body_colour)]
    if wheels.fits(car):
        items += [(chassis.on_car(car), "black"), *wheels.on_car(car)]
    for panel in used(car):
        parts = [(fitted(car, panel), "black")]
        if isinstance(panel, Lamp) and lights(car, panel):
            parts.append((lights_on_car(car, panel), panel.colour))
        items += parts
        if panel.pair:
            items += [(part.mirror(Plane.XZ), colour) for part, colour in parts]
    for strip in bar.used(car):
        items += bar.on_car(car, strip)
    if fin.fits(car):
        items.append((fin.on_car(car), "black"))
    if mirror.fits(car):
        for part, colour in mirror.on_car(car):
            items += [(part, colour), (part.mirror(Plane.XZ), colour)]
    if car.wing:
        items.append((fitted_wing(car), "black"))
    return items


def images(car: Car, out: Path = OUT):
    """Every image of a car, each path as soon as it is written: the car from VIEWS, the
    figures of the assembly guide, every plate, and a map of it with the names of its parts."""
    from . import figures
    from .kit import plates
    from .maps import plate_map
    from .plate import placed
    from .shell import make_body

    folder = out / car.folder / "render"
    folder.mkdir(parents=True, exist_ok=True)
    items = car_items(car)
    meshes = _meshes(items, 0.02)  # the views share it
    for name, view in VIEWS.items():
        path = folder / f"car_{name}.png"
        render(items, path, meshes=meshes, **view)
        yield path
    if figures.complete(car):
        yield from figures.write(car, make_body(car), folder)
    for plate in plates(car):
        path = folder / f"plate_{plate.name}.png"
        render([(item.part, plate.filament) for item in placed(plate)], path, elev=40)
        yield path
        path = folder / f"map_{plate.name}.svg"
        path.write_text(plate_map(plate), encoding="utf-8")
        yield path
