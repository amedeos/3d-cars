"""The figures of the assembly guide: for every step, the parts apart from the car, each with a
line to its place and its name. They come from the model, so they are right after a change too.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from build123d import Box, Part, Plane, Pos, Solid
from PIL import Image, ImageDraw, ImageFont

from . import bar, chassis, fin, mirror, panels, standing, wheels
from .car import Car
from .render import _meshes, _vertices, fit, render
from .skin import skin

# the body is lighter than in reality: black parts show on it
COLOURS = {"black": (0.13, 0.13, 0.14), "grey": (0.72, 0.73, 0.75), "white": (0.97, 0.97, 0.95),
           "red": (0.80, 0.10, 0.12), "support": (0.95, 0.55, 0.10), "bed": (0.86, 0.86, 0.88)}
BODY = (0.62, 0.64, 0.67)
SIZE = (1000, 600)
LINE, INK, TEXT, HALO = 2, (176, 0, 32), 22, 4  # pixels
NOTE = (60, 60, 64)
AWAY = 14  # from a part to its name (pixels)
MARGIN = 0.80  # the parts of the step fill this share of the image

Coloured = tuple[Part, str]


@dataclass(frozen=True)
class Piece:
    """A part of this step: where it belongs, and how far away from there the figure shows it."""

    name: str
    parts: tuple[Coloured, ...]  # in their place on the car
    move: tuple[float, float, float]  # mm
    onto: tuple[float, float, float] = (0, 0, 0)  # the move of the part to which it goes
    label: tuple[int, int] | None = None  # which way its name lies: right, down. Else: outwards
    # where its line starts and ends: "outside", in the middle of the side that shows; "tip", at the
    # end that goes in first; "axis", in the middle of that end; "middle", in the middle of the
    # part; or "none"
    line: str = "outside"


@dataclass(frozen=True)
class Figure:
    name: str
    there: tuple[Coloured, ...]  # what is on the car already
    pieces: tuple[Piece, ...]
    elev: float
    azim: float
    whole: bool = False  # show the whole car, not only the parts of the step
    room: float = 0.0  # more of the car round the parts (mm)
    note: str = ""  # at the lower edge: what the figure cannot show


def complete(car: Car) -> bool:
    """Whether the car has every part at this scale. The figures show them all."""
    return (len(panels.used(car)) == len(car.panels) and len(bar.used(car)) == len(car.bars) == 2
            and all(len(panels.lights(car, lamp)) == len(lamp.lit) for lamp in car.lamps)
            and mirror.fits(car) and fin.fits(car) and wheels.fits(car) and car.wing is not None)


def _left(part: Part) -> Part:
    return part.mirror(Plane.XZ)


def figures(car: Car, body: Part) -> list[Figure]:
    """One figure for every step of the README."""
    names = {panel.name: panel for panel in panels.used(car)}
    lamp = next(panel for panel in car.lamps if panel.name in names)
    sensors, light = bar.used(car)
    paint = car.body_colour

    def black(name: str) -> Coloured:
        return standing.fitted(car, names[name]), "black"

    def left(name: str) -> Coloured:
        return _left(black(name)[0]), "black"

    from .spoiler import fitted as wing

    side = panels.fitted(car, names["side_window"]) - mirror.hole(car)  # with the slot
    windows = (black("windscreen"), black("rear_window"), (side, "black"), (_left(side), "black"),
               (wing(car), "black"))
    front = [black(name) for name in ("grille", "side_vent", "front_lip", "sill")]
    front += [left(name) for name in ("side_vent", "sill")] + bar.on_car(car, sensors)
    white = _left(panels.lights_on_car(car, lamp)), lamp.colour
    glass = _left(panels.fitted(car, lamp)), "black"
    housing, arm, plate = ((_left(part), colour) for part, colour in mirror.on_car(car))
    details = white, glass, housing, arm, plate  # on the left; their mirror images on the right
    gear, floor = wheels.on_car(car), (chassis.on_car(car), "black")
    shell = (body, paint)
    return [
        _supports(car, shell),
        Figure("windows", (shell,), (
            # its place is behind the roof: a line would end on the wrong spot
            Piece("side window right", windows[2:3], (-4, 62, 8), label=(0, -1), line="none"),
            Piece("windscreen", windows[:1], (-20, 0, 26)),
            Piece("rear window", windows[1:2], (12, 0, 30), label=(0, -1)),
            Piece("side window left", windows[3:4], (0, -40, 0)),
            # its trailing edge hangs over the seat: the line goes to the middle
            Piece("wing", windows[4:], (34, 0, 22), label=(1, 0), line="middle")),
            38, 246, whole=True,
            note="Side window right: on the far side of the car, in the same way."),
        Figure("trim", (shell, *windows), (
            Piece("sensor bar", tuple(bar.on_car(car, sensors)), (-24, 0, 0), label=(-1, 0)),
            Piece("grille", (black("grille"),), (-34, 0, -4), label=(-1, 0)),
            Piece("front lip", (black("front_lip"),), (-34, 0, -18), label=(-1, 0)),
            Piece("side vent left", (left("side_vent"),), (-18, -22, -4)),
            Piece("sill left", (left("sill"),), (0, -26, -8))), 16, 218,
            note="Side vent right and sill right: in the same way on the other side."),
        Figure("tail", (shell, *windows, *front), (
            Piece("rear cladding", (black("rear_cladding"),), (26, 0, -10)),
            Piece("light bar", tuple(bar.on_car(car, light)), (26, 0, 3))), 20, -48),
        Figure("headlight", (shell, *windows, *front), (
            Piece("white piece", (white,), (-11, -5, 9), label=(-1, 0)),
            Piece("black glass", (glass,), (-27, -10, 19), onto=(-11, -5, 9), label=(0, -1))),
            20, 262, note="Left headlight. The right one in the same way, as a mirror image."),
        Figure("mirror", (shell, *windows), (
            Piece("arm", (arm,), _along(car, 10), label=(0, 1), line="tip"),
            Piece("housing", (housing,), _along(car, 21), onto=_along(car, 10), label=(-1, 0),
                  line="tip"),
            Piece("glass", (plate,), tuple(np.add(_along(car, 21), (10, -3, 0))),
                  onto=_along(car, 21), label=(1, 0))), 24, -36,
            note="Left mirror. The right one in the same way, as a mirror image."),
        _wheel(car, gear, floor),
        Figure("body", (floor, *gear), (
            Piece("body", (shell, *windows, *front, black("rear_cladding"),
                           *bar.on_car(car, light), *details,
                           *((_left(part), colour) for part, colour in details)), (0, 0, 40),
                  label=(-1, 0), line="none"),), 14, 222, whole=True),
        Figure("aerial", (shell, *windows), (
            Piece("fin", ((fin.on_car(car), "black"),), (0, 0, 12), label=(1, 0), line="tip"),),
            34, -58, room=16),
    ]


# An organic support in an arch, as PrusaSlicer 2.9.8 builds it: limbs from a point to another one,
# (x, height) with their radii. x counts from the middle of the arch, and a height above 1 is one
# in mm; 0 is the bed and 1 the arch. The other half is the mirror image.
TREE = (((0, 0), (0, 2.0), 1.6, 1.3), ((0, 2.0), (6.0, 11.5), 1.1, 0.9),
        ((6.0, 11.5), (3.6, 17.0), 0.8, 0.6), ((6.0, 11.5), (8.6, 15.5), 0.8, 0.6),
        ((3.6, 17.0), (1.0, 1), 0.5, 0.35), ((3.6, 17.0), (2.8, 1), 0.5, 0.35),
        ((3.6, 17.0), (4.8, 1), 0.5, 0.35), ((8.6, 15.5), (6.8, 1), 0.5, 0.35),
        ((8.6, 15.5), (8.8, 1), 0.5, 0.35), ((8.6, 15.5), (11.0, 1), 0.5, 0.35))
# and the second row in a rear arch, further in: its height over the bed where it starts and ends,
# counted from the middle of the arch, and how far it stands from the middle of the car (mm)
INNER, INNER_Y = ((-11.0, 14.5), (17.0, 5.0)), 27.0


def _limb(start, end, thick: float, thin: float) -> Part:
    """A branch between two points."""
    start, end = np.array(start, float), np.array(end, float)
    way = end - start
    way *= 1 + 0.4 * thin / np.linalg.norm(way)  # a little into the next one
    return Part() + Solid.make_cone(thick, thin, float(np.linalg.norm(way)),
                                    Plane(origin=tuple(start), z_dir=tuple(way)))


def _supports(car: Car, body: Coloured) -> Figure:
    """The body on the bed with its organic supports: a tree in every arch, a second row further
    in in the rear arches, and low rows of twigs along the edges of the nose and of the tail."""
    from .shell import _edge

    floor, half = body[0].bounding_box().min.Z, car.mm(car.width) / 2
    trees, rows = [], {"around_front": [], "around_rear": []}
    for x, z, r in car.arches:
        x, z, r = car.mm(x), car.mm(z), car.mm(r)

        def at(point, side, x=x, z=z, r=r):
            across, height = point
            top = z + np.sqrt(r**2 - across**2) - 0.3
            up = top if height == 1 else floor + height
            lean = 2.5 * (up - floor) / (z + r - floor)  # the crown stands further in
            return x + side * across, lean - half + 1.0, up
        tree = [_limb(at(start, side), at(end, side), thick, thin)
                for side in (1, -1) for start, end, thick, thin in TREE]
        if x > car.mm(car.length) / 2:
            (x0, high), (x1, low) = INNER
            tree += [_limb((x + k, -INNER_Y, floor),
                           (x + k, -INNER_Y, floor + np.interp(k, (x0, x1), (high, low))), 0.8, 0.4)
                     for k in np.linspace(x0, x1, 9)]
        trees += [(part, "support") for one in tree for part in (one, _left(one))]
    surface = skin(car)
    for view, row in rows.items():
        for a in np.arange(-44, 45, 2.0):
            x, y, _ = getattr(surface, view)(a, floor + 6)
            inwards = 1.2 if view == "around_front" else -1.2
            top = _edge(car, x + inwards)
            if top - floor > 0.5:
                row.append((_limb((x + inwards, 0.97 * y, floor), (x + inwards, 0.97 * y, top),
                                  0.7, 0.4), "support"))
    bed = Pos(car.mm(car.length) / 2, 0, floor - 1) * Box(car.mm(car.length) + 24, 2 * half + 24, 2)
    return Figure("supports", ((bed, "bed"), body), (
        Piece("supports in the arches", tuple(trees), (0, 0, 0), label=(0, 1), line="none"),
        Piece("supports under the nose", tuple(rows["around_front"]), (0, 0, 0), label=(0, 1),
              line="none"),
        Piece("under the tail", tuple(rows["around_rear"]), (0, 0, 0), label=(1, 0), line="none")),
        9, 240, whole=True, note="Also on the right side. In both rear arches, a second row stands further in.")


def _along(car: Car, far: float) -> tuple[float, float, float]:
    """The way out of the left door for the arm of the mirror."""
    along = mirror._axes(car)[1]
    return far * along[0], -far * along[1], 0.0


def _wheel(car: Car, gear, floor) -> Figure:
    """The front left wheel apart; the others are in their place."""
    right, (tyre, black, grey), axle = gear[:3], gear[3:6], gear[6]
    return Figure("wheels", (floor, *gear[7:]), (
        # the rim goes into the tyre from behind, and then the wheel onto the axle
        Piece("axle", (axle,), (0, -46, 0), label=(0, 1), line="axis"),
        Piece("rim", (black, grey), (0, -74, 0), onto=(0, -46, 0), label=(0, 1), line="axis"),
        Piece("tyre", (tyre,), (0, -104, 0), onto=(0, -74, 0), label=(0, 1), line="axis"),
        Piece("wheel", tuple(right), (0, 26, 0), label=(0, -1), line="axis")), 28, 236,
        note="Front left wheel. The other three in the same way.")


def _anchor(points: np.ndarray, move: np.ndarray, line: str) -> np.ndarray:
    """The point of a part at which its line starts and ends (Piece.line)."""
    way = move / max(np.linalg.norm(move), 1e-9) * (1 if line == "outside" else -1)
    middle = (points.min(axis=0) + points.max(axis=0)) / 2
    if line == "middle":
        return middle
    end = middle + way * ((points - middle) @ way).max()
    if line == "axis":
        return end
    return points[np.linalg.norm(points - end, axis=1).argmin()]


def draw(figure: Figure, path: Path) -> None:
    def coloured(parts):
        return [(part, COLOURS.get(colour, BODY)) for part, colour in parts]

    there = _meshes(coloured(figure.there), 0.03)
    moved, interest = [], []
    for piece in figure.pieces:
        own = _meshes(coloured(piece.parts), 0.03)
        points, move = _vertices(own), np.array(piece.move, float)
        moved += [(triangles + move, normals, colour) for triangles, normals, colour in own]
        interest.append((piece, points, move))
    seen = np.vstack([points + way for piece, points, move in interest
                      for way in (np.array(piece.onto, float), move)])
    everything = [*there, *moved]
    if figure.whole:
        seen = _vertices(everything)
    seen = np.vstack([seen, seen - figure.room, seen + figure.room])
    middle = (seen.min(axis=0) + seen.max(axis=0)) / 2
    far = 3.2 * np.linalg.norm(np.ptp(seen, axis=0)) / 2
    view = {"elev": figure.elev, "azim": figure.azim, "target": middle, "distance": far}
    pixels = render(None, path, size=SIZE, meshes=everything, background=((1, 1, 1), (0.90,) * 3),
                    focal=MARGIN / 0.88 * fit(seen, SIZE, **view), **view)
    with Image.open(path) as image:
        image = image.convert("RGB")
    pen, font = ImageDraw.Draw(image), ImageFont.load_default(size=TEXT)
    for piece, points, move in interest:
        onto = np.array(piece.onto, float)
        start = _anchor(points, move - onto, piece.line)
        a, b = pixels([start + onto, start + move])
        if piece.line != "none":
            pen.line([tuple(a), tuple(b)], fill=INK, width=LINE)
            pen.ellipse([*(a - 4), *(a + 4)], fill=INK)
        # the name lies beyond the part
        outline = pixels(points + move)
        way = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        if piece.label:
            way, b = np.array(piece.label, float), (outline.min(axis=0) + outline.max(axis=0)) / 2
        beyond = b + way * (((outline - b) @ way).max() + AWAY)
        level = abs(way[0]) > 0.6
        place = ("l" if way[0] > 0 else "r") + "m" if level else "m" + ("a" if way[1] > 0 else "d")
        half = pen.textlength(piece.name, font=font) / 2
        left = {"l": 0, "m": half, "r": 2 * half}[place[0]]
        beyond[0] = np.clip(beyond[0], left + 6, SIZE[0] - 2 * half + left - 6)
        beyond[1] = np.clip(beyond[1], TEXT, SIZE[1] - TEXT)
        pen.text(tuple(beyond), piece.name, font=font, fill=INK, anchor=place, stroke_width=HALO,
                 stroke_fill="white")
    pen.text((14, SIZE[1] - 12), figure.note, font=font, fill=NOTE, anchor="ld",
             stroke_width=HALO, stroke_fill="white")
    image.quantize(256, dither=Image.Dither.NONE).save(path, optimize=True)


def write(car: Car, body: Part, folder: Path) -> Iterator[Path]:
    """Every figure of the guide, each path as soon as it is written."""
    for figure in figures(car, body):
        path = folder / f"step_{figure.name}.png"
        draw(figure, path)
        yield path
