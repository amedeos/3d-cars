"""The thin black parts: the panels and the trim. They print flat and bend into pockets.

A panel is nearly a piece of a cylinder: unrolled, no distance on it changes by more than
about 1 % (skin.unroll). The strips round the nose and the tail change by up to 2 %. So a panel
prints flat, without the steps that layers draw on a sloping surface. A few layers of PETG bend
to the shape of the car, and glue holds them in a pocket.

Some strips of the trim print standing instead, already curved (`Band.standing`, standing.py). Their
pockets are the ones of this module.

The outer face is on top. The owner has only the textured sheet: on the bed, the glass would
come out rough. The rough side is the one with the glue.

The edges are cut at `Panel.draft`: the outer face is the larger one. The panel and the upper
edge of its pocket in the standing body are both steep enough to print without support. A panel
leans inwards, and 25 degrees are enough; the lower flank leans outwards and needs 50.
"""

from dataclasses import dataclass, replace
from functools import cache
from itertools import pairwise

import numpy as np
import shapely.affinity
from build123d import Face, Part, Plane, Polyline, Pos, Rot, Shell, Solid, Wire, extrude, make_face
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.geometry.base import BaseGeometry

from . import body, mirror
from . import params as P
from .car import Band, Car, Lamp, Panel
from .skin import skin, unroll
from .surface import closed, inside

GLUE = 0.1  # under a panel (mm)
# A strip of trim stands out of the body by one step, as on the real car. So its top step,
# the one that shows, lies outside the pocket, and only the step under it has to be smaller
# than the sloping edge of the pocket.
PROUD = P.LAYER
OVERHANG = P.LINE_W / 2  # of the top layer over the one below it, at most (mm)
# between the stations of a strip (mm). Straight lines join them, in the strip and in its pocket:
# round a corner of the car, the pocket is up to 0.13 mm off in between
SECTION = {"from_side": 6.0, "around_front": 3.0, "around_rear": 3.0}
LOWER_DRAFT = 25.0  # of the lower edge of a strip, which faces up in its pocket (degrees)
CLEAR = 0.15  # between the panel and the edge of its pocket, all round
STEP = 0.8  # between the points of an outline that is laid flat (mm)
GRID = 1e-3  # every corner of a flat part lies on it (mm)
CLOSE = 0.6  # stations of a strip are at least this far apart (mm)
FINE = 0.02  # how far the straight edges of a cutting tool may leave the outline (mm)
LONG = 6.0  # the longest of these edges (mm): the skin curves under them
# A cutting tool has edges at the draft from BELOW under the floor to OVER above the skin (mm).
# Then it goes straight on by ENDS, up and down: its ends are flat from edge to edge, but a
# panel is up to 3.5 mm higher in the middle, and the windscreen is hollow near its base
BELOW, OVER, ENDS = 0.2, 0.3, 6.0
THIN_SHARE = 0.05  # of a layer may be thinner than a line: its corners
# A lamp: the glass has windows, and rests on a ledge round the deeper pocket of the coloured
# piece under it (mm)
LIGHT_W = 0.5  # the least width of a window
BAR_W = 0.5  # the least width of the glass between two windows
LEDGE = 0.4
OVERLAP = 0.15  # of the coloured piece behind the glass, round every window
CRUMB = 0.05  # smaller pieces of a layer are left out (mm2)
GROOVE = (P.MIN_GAP, P.LAYER)  # width and depth of the lines in the outer face


@dataclass(frozen=True)
class Backing(Band):
    """The coloured piece under the glass of a lamp."""


def thick(panel: Panel | Band) -> float:
    return P.layers(panel.layers)


def outer(panel: Panel | Band) -> float:
    """How far the outer face of a panel lies under the skin."""
    if isinstance(panel, Backing):  # under the glass of its lamp, and the glue of the glass
        return P.layers(Band.layers) + GLUE - PROUD
    return -PROUD if isinstance(panel, Band) else 0.0


def depth(panel: Panel | Band) -> float:
    """Of the pocket."""
    return outer(panel) + thick(panel) + GLUE


def _shrink(panel: Panel | Band, h: float) -> float:
    """How much smaller the panel is all round, h under its outer face."""
    return h * np.tan(np.radians(panel.draft))


def _prism(shape: Polygon, height: float) -> Part:
    """A shape without holes, `height` tall, on z = 0."""
    face = make_face(Polyline(*[(*p, 0) for p in shape.exterior.coords[:-1]], close=True))
    return extrude(face, amount=height, dir=(0, 0, 1))


def polygons(shape: BaseGeometry) -> list[Polygon]:
    return [g for g in getattr(shape, "geoms", [shape]) if isinstance(g, Polygon)
            and not g.is_empty]


def _rounded(shape: Polygon, r: float) -> Polygon:
    """No corner sharper than the radius r, neither outwards nor inwards."""
    return shape.buffer(-r).buffer(2 * r).buffer(-r)


def _in_view(car: Car, view: str, points) -> list[tuple[float, float]]:
    """Real x, z (or x, y) -> the coordinates of the view (printed mm)."""
    points = [(car.mm(a), car.mm(b)) for a, b in points]
    if view.startswith("around"):
        return [(skin(car).turned(view, x, z), z) for x, z in points]
    return points


@cache
def edges(car: Car, band: Band) -> np.ndarray:
    """The stations of a strip: its first coordinate in its view, and z of the lower and of the
    upper edge there (printed mm). The strip and its pocket use the same ones."""
    curves, low, high = [], -np.inf, np.inf
    for points in (band.lower, band.upper):
        a, z = np.array(_in_view(car, band.view, points)).T
        if not band.pair:  # the other half: smooth across the centre line
            if a[0] != 0:
                raise ValueError(f"{band.name}: an edge must start on the centre line")
            a, z = np.r_[-a[:0:-1], a], np.r_[z[:0:-1], z]
        curves.append(PchipInterpolator(a, z))
        low, high = max(low, a[0]), min(high, a[-1])
    # at least one station every SECTION, and more where an edge bends. Without a pair, on the
    # right half only: the left half gets the same ones
    start = low if band.pair else 0.0
    fine = np.linspace(start, high, 801)
    wanted = set(np.linspace(start, high, max(5, round((high - start) / SECTION[band.view]) + 1)))
    for curve in curves:
        line = LineString(np.column_stack([fine, curve(fine)])).simplify(2 * FINE)
        wanted |= {a for a, _ in line.coords}
    kept = [high]  # from the end: both ends stay, and those too close to another one go
    for a in sorted(wanted)[::-1]:
        if kept[-1] - a > CLOSE and a - start > CLOSE:
            kept.append(a)
    stations = np.array([start, *kept[::-1]])
    if not band.pair:
        stations = np.r_[-stations[:0:-1], stations]
    return np.column_stack([stations, *(curve(stations) for curve in curves)])


@cache
def outline(car: Car, panel: Panel | Band) -> Polygon:
    """The edge of the pocket in the view of the panel (printed mm), counter-clockwise."""
    if isinstance(panel, Band):
        table = edges(car, panel)
        return Polygon([*table[:, [0, 1]], *table[::-1, [0, 2]]])
    points = _in_view(car, panel.view, panel.outline)
    if not panel.pair:  # the other half
        points += [(x, -y) for x, y in points[::-1] if y > 0]
    # the lowest ring of the cutting tool is smaller than the outline by _shrink(): a corner
    # must be rounder than that, or the ring folds over itself
    corner = max(0.6, _shrink(panel, depth(panel) + BELOW) + 0.1)
    shape = _rounded(Polygon(points), corner)
    if shape.geom_type != "Polygon" or shape.is_empty:
        raise ValueError(f"{panel.name} is too narrow to print at 1:{car.scale:g}")
    return shapely.geometry.polygon.orient(shape)


@cache
def _no_skin(car: Car, view: str) -> BaseGeometry:
    """Where the body has no skin, in the view: under its lower edge and in the arches."""
    if view == "from_top":
        return Polygon()
    edge = [(row[0], row[-1]) for row in car.lines]
    if view == "around_front":
        edge, arches = [p for p in edge if p[0] <= car.axles[0]], car.arches[:1]
    elif view == "around_rear":
        edge, arches = [p for p in edge[::-1] if p[0] >= car.axles[1]], car.arches[1:]
    else:
        arches = car.arches
    line = _in_view(car, view, edge)
    out = [Polygon([*line, (line[-1][0], -5), (line[0][0], -5)])]
    for x, z, r in arches:
        ring = Point(x, z).buffer(r, 32).exterior.coords[:-1]
        out.append(Polygon(_in_view(car, view, ring)).buffer(0))
    if view != "from_side":
        out += [shapely.affinity.scale(shape, -1, 1, origin=(0, 0)) for shape in out]
    return shapely.union_all(out)


def visible(car: Car, panel: Panel | Band) -> Polygon:
    """The part of the outline where the body has a skin: the shape of the panel itself."""
    rest = outline(car, panel).difference(_no_skin(car, panel.view))
    return shapely.geometry.polygon.orient(max(polygons(rest), key=lambda part: part.area))


def _corners(shape: Polygon) -> np.ndarray:
    return np.array(shape.exterior.coords[:-1])


def _even(shape: Polygon) -> np.ndarray:
    """Points about STEP apart: unroll() compares distances, and very short ones say little."""
    ring = shape.exterior
    count = round(ring.length / STEP)
    return np.array([ring.interpolate(k / count, normalized=True).coords[0]
                     for k in range(count)])


def _window_tool(car: Car, panel: Panel) -> Solid:
    """A solid that crosses the skin along the outline, with edges at the draft."""
    surface = skin(car)
    points = _corners(outline(car, panel).simplify(FINE).segmentize(LONG))
    lift = getattr(surface, panel.view)
    on = np.array([lift(a, b) for a, b in points])
    normal = np.array([surface.normal(panel.view, a, b) for a, b in points])
    ahead = np.roll(on, -1, axis=0) - on
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    across = np.cross(ahead + np.roll(ahead, 1, axis=0), normal)  # halves the angle
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    if np.sum(across * (on - on.mean(axis=0))) < 0:  # it points out of the panel
        across = -across
    slope = _shrink(panel, 1)
    floor, above = (on + h * (normal + slope * across) for h in (-depth(panel) - BELOW, OVER))
    straight = normal.mean(axis=0)
    straight *= ENDS / np.linalg.norm(straight)
    rings = [above + straight, above, floor, floor - straight]
    n, triangles = len(points), []
    for high, low in pairwise(rings):
        for k in range(n):
            m = (k + 1) % n
            triangles += [(high[k], high[m], low[k]), (high[m], low[m], low[k])]
    top, bottom = rings[0], rings[-1]
    index = {tuple(p): k for k, p in enumerate(points)}
    for t in shapely.constrained_delaunay_triangles(Polygon(points)).geoms:
        a, b, c = (index[p] for p in t.exterior.coords[:3])
        triangles += [(top[a], top[b], top[c]), (bottom[a], bottom[b], bottom[c])]
    return Solid(Shell([Face(Wire.make_polygon([tuple(p) for p in t], close=True))
                        for t in triangles]))


def _least(band: Band) -> float:
    """The least width of a strip: narrower, the slopes of its two edges meet above the floor of
    its pocket."""
    return 0.1 + 1.2 * depth(band) * sum(np.tan(np.radians(d)) for d in (band.draft, LOWER_DRAFT))


@cache
def fits(car: Car, panel: Panel | Band) -> bool:
    """The panel is wide enough to print at this scale: a strip is wider than _least(), and none
    of its layers is narrower than a line."""
    if not isinstance(panel, Band):
        return True
    lift = getattr(skin(car), panel.view)
    if any(np.linalg.norm(lift(a, high) - lift(a, low)) < _least(panel)
           for a, low, high in edges(car, panel)):
        return False
    for layer in _layers(car, panel):
        r = P.MIN_STROKE / 2
        wide = layer.buffer(-r).buffer(r)  # without the parts that the slicer would drop
        if len(polygons(wide)) != 1 or wide.area < (1 - THIN_SHARE) * layer.area:
            return False
    return True


def used(car: Car) -> tuple[Panel | Band, ...]:
    """The panels of the model: a strip too narrow to print at its scale is left out."""
    return tuple(panel for panel in car.panels if fits(car, panel))


def _band_tool(car: Car, band: Band, table: np.ndarray | None = None) -> Solid:
    """A solid that crosses the skin along a strip: upright sections, joined to each other.
    In a section, both edges lean from the normal of the skin towards the middle of
    the strip, the upper one by the draft."""
    surface = skin(car)
    lift = getattr(surface, band.view)
    up, down = (np.tan(np.radians(d)) for d in (band.draft, LOWER_DRAFT))
    wires = []
    for a, low, high in edges(car, band) if table is None else table:
        points = np.array([lift(a, z) for z in np.linspace(low, high, 9)])
        first, last = points[0], points[-1]
        axis = np.array([first[0], 0, 0]) if band.view == "from_side" else np.array(
            [surface.axis[band.view], 0, 0])
        away = (points[4] - axis) * [1, 1, 0]
        away /= np.linalg.norm(away)
        # in the upright plane of the section: along the skin, upwards, and out of the car
        height = np.linalg.norm([(last - first) @ away, last[2] - first[2]])
        along = (away * ((last - first) @ away) + [0, 0, last[2] - first[2]]) / height
        out = away * along[2] - [0, 0, along @ away]
        # inwards past the floor, but not so far that the two edges meet
        deep = min(4 * depth(band), (height - 0.1) / (up + down))
        over = ((points - first) @ out).max() + OVER
        corners = ((deep * down, -deep), (height - deep * up, -deep),
                   (height + over * up, over), (-over * down, over))
        wires.append(Wire.make_polygon([tuple(first + s * along + n * out) for s, n in corners],
                                       close=True))
    # straight from section to section. Smooth surfaces swung to and fro near the flat tail, and
    # at some scales the pocket fell apart
    solid = Solid.loft(wires, ruled=True)
    return solid if solid.volume > 0 else Solid.loft(wires[::-1], ruled=True)


@cache
def _floor(car: Car, deep: float) -> Solid:
    """The body up to the floor of the pockets of this depth."""
    return closed(inside(body.grid(car), deep))


@cache
def pocket(car: Car, panel: Panel | Band) -> Part:
    """What the pocket takes from the body (on the right side, for a pair), a little higher
    than the skin."""
    tool = _band_tool if isinstance(panel, Band) else _window_tool
    return Part() + tool(car, panel) - _floor(car, depth(panel))


@cache
def pockets(car: Car) -> Part:
    out = Part()
    for panel in used(car):
        pieces = [panel]
        if isinstance(panel, Lamp) and lights(car, panel):
            pieces.append(backing(car, panel))
        for piece in pieces:
            cut = pocket(car, piece)
            out += [cut, cut.mirror(Plane.XZ)] if piece.pair else cut
    return out


def half_way(car: Car, panel: Panel | Band):
    """The function that puts a point of the view on the middle of the pane in its pocket."""
    surface = skin(car)
    lift = getattr(surface, panel.view)
    below = depth(panel) - (GLUE + thick(panel)) / 2  # of the skin
    return lambda a, b: lift(a, b) - below * surface.normal(panel.view, a, b)


def _ring(car: Car, panel: Panel | Band) -> np.ndarray:
    """The points of the panel's edge that are laid flat. A strip has sharp corners, and they
    must be among the points; a window is round, with many points close together, and gets even
    ones."""
    shape = visible(car, panel)
    if isinstance(panel, Band):
        return _corners(shape.segmentize(STEP))
    return _even(shape)


@cache
def flat(car: Car, panel: Panel | Band):
    """The function that lays the panel flat, and the strain that bending it back needs.

    A pane bends about the middle of its thickness: its outer face stretches, its inner face
    shrinks. So the surface to unroll is the one half-way down the pocket. Unrolled from the
    skin, the windscreen, which turns by up to 84 degrees, was 0.4 mm too wide."""
    return unroll(_ring(car, panel), half_way(car, panel), 3 * STEP)


@cache
def _layers(car: Car, panel: Panel | Band) -> list[BaseGeometry]:
    """The flat shape of every layer, the outer face first. One step for each layer, as it
    prints: a tapered solid fails where a strip is thin."""
    to_flat, _ = flat(car, panel)
    shape = Polygon(to_flat(_ring(car, panel)))

    def smaller(by: float) -> BaseGeometry:
        return shape.buffer(-by, join_style="mitre").simplify(FINE / 2)

    if not isinstance(panel, Band):
        return [smaller(CLEAR + (_shrink(panel, (k + 0.5) * P.LAYER) if k else 0))
                for k in range(panel.layers)]
    # the pocket slopes by the draft at the upper edge of a strip, by LOWER_DRAFT at the others
    a, _, z = edges(car, panel).T
    # only where the strip is: in a wheel arch, its edge goes on without it
    top = LineString(np.column_stack([a, z])).segmentize(STEP) & visible(car, panel).buffer(FINE)
    top = shapely.union_all([LineString(to_flat(np.array(line.coords)))
                             for line in getattr(top, "geoms", [top])])
    layers = []
    for k in range(panel.layers):
        lowest = max(0.0, outer(panel) + (k + 1) * P.LAYER)  # of this layer, under the skin
        layers.append((CLEAR + lowest * np.tan(np.radians(LOWER_DRAFT)),
                       CLEAR + _shrink(panel, lowest)))
    # nor may a layer reach further over the next one than the nozzle can print
    for k in range(panel.layers - 2, -1, -1):
        layers[k] = tuple(max(mine, below - OVERHANG)
                          for mine, below in zip(layers[k], layers[k + 1]))
    return [smaller(rest) - top.buffer(at_top) for rest, at_top in layers]


@cache
def backing(car: Car, lamp: Lamp) -> Backing | None:
    """The coloured piece under the glass of a lamp: only as large as its windows need, because
    it is thicker than the glass, and the fender bends most round the upper edge of a headlight.
    None on a model so small that it does not fit: then the lamp is plain black glass."""
    a, low, high = edges(car, lamp).T
    lift, scale, length = getattr(skin(car), lamp.view), car.scale, a[-1] - a[0]
    windows = MultiPoint([(s, t) for s0, t0, s1, t1 in lamp.lit for s in (s0, s1)
                          for t in (t0, t1)]).convex_hull
    s0, _, s1, _ = windows.bounds
    # its outer face is smaller than its pocket, by the play and by the slopes of the pocket
    deep = P.layers(Band.layers) + GLUE - PROUD + P.LAYER
    around = CLEAR + OVERLAP + 0.2
    under, over = (around + deep * np.tan(np.radians(d)) for d in (LOWER_DRAFT, lamp.draft))
    piece = Backing(f"{lamp.name}_light", lamp.view, (), (), pair=lamp.pair,
                    layers=lamp.light_layers, draft=lamp.draft)
    least = _least(piece) + 0.3
    lower, upper = [], []
    for s in np.linspace(s0 - under / length, s1 + under / length, 15):
        b = a[0] + s * length
        cut = windows & LineString([(np.clip(s, s0, s1), -1), (np.clip(s, s0, s1), 2)])
        p, q = np.interp(b, a, low), np.interp(b, a, high)
        tall = np.linalg.norm(lift(b, q) - lift(b, p))
        t0, t1 = cut.bounds[1] - under / tall, cut.bounds[3] + over / tall
        more = max(0.0, least / tall - (t1 - t0)) / 2
        t0, t1 = max(t0 - more, LEDGE / tall), min(t1 + more, 1 - LEDGE / tall)
        if not (0 < s < 1 and t0 < t1):
            return None
        for edge, t in ((lower, t0), (upper, t1)):
            z = p + t * (q - p)
            edge.append((float(lift(b, z)[0]) * scale, float(z) * scale))
    piece = replace(piece, lower=tuple(lower), upper=tuple(upper))
    return piece if fits(car, piece) else None


def _light(car: Car, lamp: Lamp, light: tuple[float, float, float, float]) -> np.ndarray:
    """A window of a lamp as a strip of its own, in the same form as edges(), at least a little
    wider than a line everywhere."""
    s0, t0, s1, t1 = light
    a, low, high = edges(car, lamp).T
    at = np.linspace(a[0] + s0 * (a[-1] - a[0]), a[0] + s1 * (a[-1] - a[0]),
                     max(3, round((s1 - s0) * (a[-1] - a[0]) / 1.5) + 1))
    low, high = np.interp(at, a, low), np.interp(at, a, high)
    low, high = low + t0 * (high - low), low + t1 * (high - low)
    lift = half_way(car, lamp)
    wide = np.array([np.linalg.norm(lift(b, h) - lift(b, g)) for b, g, h in zip(at, low, high)])
    more = np.maximum(LIGHT_W / wide, 1) * (high - low) / 2
    middle = (low + high) / 2
    return np.column_stack([at, middle - more, middle + more])


@cache
def lights(car: Car, lamp: Lamp) -> list[tuple[np.ndarray, Polygon]]:
    """The windows that can be printed at this scale: each as a strip on the car, and laid flat
    with the glass. One that is not wholly over the coloured piece, or too close to a window
    before it, is left out."""
    piece = backing(car, lamp)
    if piece is None:
        return []
    on_glass, on_piece = flat(car, lamp)[0], flat(car, piece)[0]
    room = _layers(car, piece)[0].buffer(-OVERLAP)
    kept: list[tuple[np.ndarray, Polygon]] = []
    for light in lamp.lit:
        table = _light(car, lamp, light)
        ring = _corners(Polygon([*table[:, [0, 1]], *table[::-1, [0, 2]]]).segmentize(STEP))
        shape = Polygon(on_glass(ring))
        if (visible(car, piece).contains(Polygon(ring))  # else it cannot be laid flat with it
                and room.contains(Polygon(on_piece(ring)))
                and all(shape.distance(other) >= BAR_W for _, other in kept)):
            kept.append((table, shape))
    return kept


@cache
def lights_on_car(car: Car, lamp: Lamp) -> Part:
    """The coloured piece in its place, for the renders: it fills its pocket up to the glass."""
    return pocket(car, backing(car, lamp)) & _floor(car, depth(lamp))


@cache
def pane(car: Car, panel: Panel | Band, left: bool = False) -> Part:
    """A pane as it prints: the outer face on top. `left`: the left one of a pair."""
    to_flat, _ = flat(car, panel)
    layers = []
    for k, step in enumerate(_layers(car, panel)):
        # corners a hair apart would become edges that short, and open the mesh
        for piece in polygons(shapely.set_precision(step.simplify(FINE / 2), GRID)):
            if piece.area > CRUMB:
                layers.append(Pos(0, 0, k * P.LAYER) * _prism(piece, P.LAYER))
    part = Part() + layers
    wide, deep = GROOVE
    for line in panel.lines:
        dense = LineString([[car.mm(v) for v in p] for p in line]).segmentize(STEP)
        path = LineString(to_flat(np.array(dense.coords))).buffer(wide / 2, cap_style="flat")
        cut = make_face(Polyline(*[(*p, 0) for p in path.exterior.coords[:-1]], close=True))
        part -= extrude(cut, amount=deep, dir=(0, 0, 1))
    if car.mirror and panel.name == car.mirror.window and mirror.fits(car):  # for its arm
        ring = Polygon(to_flat(_corners(mirror.slot(car).segmentize(STEP))))
        part -= Pos(0, 0, -1) * _prism(shapely.set_precision(ring, GRID), thick(panel) + 2)
    if isinstance(panel, Lamp):
        part -= [Pos(0, 0, -1) * _prism(shapely.set_precision(shape, GRID), thick(panel) + 2)
                 for _, shape in lights(car, panel)]
    # Now the outer face is at z = 0. From outside, the right flank has the front of the car on
    # its right; seen from the inside, as here from above, on its left, as x runs.
    if left:
        part = part.mirror(Plane.YZ)
    part = Pos(0, 0, thick(panel)) * Rot(180, 0, 0) * part  # turned over: the outer face on top
    centre = part.bounding_box().center()
    return Pos(-centre.X, -centre.Y, 0) * part


@cache
def fitted(car: Car, panel: Panel | Band) -> Part:
    """The pane in its pocket, for the renders: exactly the space of the pocket."""
    part = pocket(car, panel) & body.full(car)
    if isinstance(panel, Lamp) and lights(car, panel):
        part -= [_band_tool(car, panel, table) for table, _ in lights(car, panel)]
    return part if panel.view == "from_top" else part - body.arches(car)
