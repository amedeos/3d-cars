from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from build123d import Box, Pos
from PIL import Image
from shapely import Point

from cars3d import figures, shell, spoiler
from cars3d.figures import INK, SIZE, Figure, Piece
from cars3d.ioniq6 import IONIQ6 as CAR

ROOT = Path(__file__).parents[1]
# every kind of part on the plates, and its name in the figures
NAMES = {
    "side_window": "side window left", "windscreen": "windscreen", "rear_window": "rear window",
    "wing": "wing", "sill": "sill left", "grille": "grille", "side_vent": "side vent left",
    "front_lip": "front lip", "rear_cladding": "rear cladding", "sensor_bar": "sensor bar",
    "tail_light": "light bar", "headlight": "black glass", "headlight_light": "white piece",
    "mirror_arm": "arm", "mirror": "housing", "mirror_glass": "glass", "axle": "axle",
    "rim": "rim", "tyre": "tyre", "body": "body", "fin": "fin"}


@pytest.fixture(scope="module")
def guide() -> dict[str, Figure]:
    """The figures of the car, with a block for the slow body."""
    low = min(row[-1] for row in CAR.lines) / CAR.scale
    body = Pos(100, 0, low + 25) * Box(200, 78, 50)
    return {figure.name: figure for figure in figures.figures(CAR, body)}


def pieces(figure: Figure) -> dict[str, Piece]:
    return {piece.name: piece for piece in figure.pieces}


def test_every_part_of_the_plates_is_in_a_figure(guide):
    from cars3d import kit

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(kit, "print_pose", lambda car: Box(1, 1, 1))
        patch.setattr(kit, "supports", lambda car: ())
        plates = kit.plates(CAR)
    kinds = {item.name.removesuffix("_left").removesuffix("_right") for plate in plates
             for item in plate.items if plate.name != "fit_gauge_black"}
    assert kinds - {"chassis"} == set(NAMES)  # everything goes onto the chassis
    shown = {name for figure in guide.values() for name in pieces(figure)}
    assert shown == {*NAMES.values(), "wheel", "side window right", "supports in the arches",
                     "supports under the nose", "under the tail"}


def test_every_right_part_is_shown_or_named(guide):
    for name, figure in guide.items():
        lefts = [piece for piece in pieces(figure) if piece.endswith(" left")]
        for left in lefts:
            right = left.replace(" left", " right")
            assert right in pieces(figure) or right in figure.note.lower(), (name, right)
    for name in ("headlight", "mirror"):  # all their parts are left ones
        assert "right one in the same way" in guide[name].note


def test_the_finished_body_has_both_sides(guide):
    boxes = [part.bounding_box() for part, _ in pieces(guide["body"])["body"].parts]
    for side in (1, -1):  # both pieces of a headlight, over the side vents, and a mirror
        lamp = [box for box in boxes if box.max.X < 26 and box.min.Z > 26
                and min(side * box.min.Y, side * box.max.Y) > 10]
        assert len(lamp) == 2
        assert max(side * box.min.Y if side < 0 else box.max.Y for box in boxes) > 44


def test_the_line_of_the_wing_ends_on_its_seat(guide):
    wing = pieces(guide["windows"])["wing"]
    points = np.array([tuple(v) for v in wing.parts[0][0].vertices()])
    x, y, _ = figures._anchor(points, np.array(wing.move), wing.line)
    assert spoiler.seat_plan(CAR).contains(Point(x, y))


def test_the_supports_stand_where_the_design_has_them(guide):
    # the figure draws them by hand, like the organic ones of PrusaSlicer. The bed is where the
    # block stands that takes the place of the body here
    zones = [support.zone for support in shell.supports(CAR)]
    bed = guide["supports"].there[1][0].bounding_box().min.Z
    reached = set()
    for piece in guide["supports"].pieces:
        for branch, _ in piece.parts:
            box = branch.bounding_box()
            x, y, z = box.center()
            inside = [k for k, (a, b, _, d, e, _) in enumerate(zones) if a <= x <= d and b <= y <= e]
            assert inside, piece.name
            assert box.min.Z > bed - 1.5 and z - bed < max(zones[k][5] for k in inside) + 1
            reached |= set(inside)
    assert len(reached) == len(zones)
    # the second row in the rear arches, where the axle goes: on both sides, behind the trees
    arches = pieces(guide["supports"])["supports in the arches"].parts
    inner = [box.center() for box in (part.bounding_box() for part, _ in arches)
             if abs(box.center().Y) < 30]
    assert {np.sign(c.Y) for c in inner} == {-1, 1}
    assert all(abs(c.X - CAR.mm(CAR.axles[1])) < 20 for c in inner)


def test_the_rim_goes_into_the_tyre_from_behind(guide):
    # and not from outside: its flange stops at the back of the tyre
    wheel = pieces(guide["wheels"])
    out = {name: -piece.move[1] for name, piece in wheel.items()}  # to the left, off the car
    assert out["axle"] < out["rim"] < out["tyre"]
    assert wheel["tyre"].onto == wheel["rim"].move and wheel["rim"].onto == wheel["axle"].move


def test_the_left_parts_are_on_the_left_side(guide):
    for figure in guide.values():
        for name, piece in pieces(figure).items():
            if name.endswith("left") or name in ("arm", "housing", "glass", "white piece",
                                                 "black glass", "tyre", "rim"):
                assert all(part.bounding_box().max.Y < 0 for part, _ in piece.parts), name
            if name.endswith("right"):
                assert all(part.bounding_box().min.Y > 0 for part, _ in piece.parts), name


def test_the_readme_shows_every_figure(guide):
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert sorted(path.stem for path in (ROOT / "docs").glob("step_*.png")) == sorted(
        f"step_{name}" for name in guide)
    for name in guide:
        assert text.count(f"docs/step_{name}.png") == 1
        with Image.open(ROOT / f"docs/step_{name}.png") as image:
            assert image.size == SIZE


def test_a_figure_shows_the_part_its_line_and_its_name(tmp_path):
    base, lid = Box(40, 30, 10), Pos(0, 0, 6) * Box(20, 20, 2)
    figure = Figure("trial", ((base, "anthracite"),), (Piece("lid", ((lid, "black"),), (0, 0, 20)),),
                    20, -60, whole=True)
    figures.draw(figure, tmp_path / "with.png")
    with Image.open(tmp_path / "with.png") as image:
        pixels = np.array(image.convert("RGB")).astype(int)
    assert pixels.shape == (SIZE[1], SIZE[0], 3)
    red = np.argwhere(np.abs(pixels - INK).sum(axis=2) < 40)
    assert len(red) > 300
    # the line runs upright from the place to the part, and the name stands over both
    line = [row for row in range(SIZE[1]) if 1 <= (red[:, 0] == row).sum() <= 4]
    assert max(line) - min(line) > 60
    dark = np.argwhere(pixels.sum(axis=2) < 150)
    assert red[:, 0].min() < dark[:, 0].min()


def test_a_line_starts_where_the_part_goes_in():
    points = np.array([(x, y, z) for x in (0, 10) for y in (0, 2) for z in (0, 4)], float)
    move = np.array([20.0, 0, 0])
    assert figures._anchor(points, move, "axis") == pytest.approx((0, 1, 2))
    assert figures._anchor(points, move, "tip")[0] == 0
    assert figures._anchor(points, move, "outside")[0] == 10


def test_a_car_without_every_part_has_no_figures():
    assert figures.complete(CAR)
    assert not figures.complete(replace(CAR, scale=43))
    assert not figures.complete(replace(CAR, fin=None))
