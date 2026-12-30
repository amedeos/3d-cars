from dataclasses import replace
from itertools import pairwise

import numpy as np
import pytest
from build123d import Part, Pos, Vertex
from shapely import affinity, union_all

from cars3d import bar, body, export, shell, spoiler
from cars3d import params as P
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.panels import CLEAR, PROUD
from cars3d.surface import closed

LAYERS = [union_all(shapes) for shapes in bar.layers(CAR)]


def outside(moved: Part) -> float:
    """How much of the bar, moved a little, is not in its pocket (mm3)."""
    left = moved - bar.pocket(CAR)
    return left.volume if left else 0


def whole() -> Part:
    return Part() + [part for part, _ in bar.on_car(CAR)]


def test_the_bar_is_one_part_that_stands_on_the_bed():
    part = bar.make_bar(CAR)
    assert export.check(part) == [] and export.mesh_problems(part) == []
    assert part.bounding_box().size.Z == pytest.approx(P.layers(len(LAYERS)))
    assert LAYERS[0].area == max(layer.area for layer in LAYERS)


def test_every_layer_is_a_wall_of_whole_lines():
    r = P.MIN_STROKE / 2
    for layer in LAYERS:
        assert layer.area - layer.buffer(-r).buffer(r).area < 0.02 * layer.area
        assert layer.buffer(-bar.WALL / 2 - 0.02).is_empty  # never wider than two lines
    for layer in LAYERS[:bar.lit(CAR)[1]]:  # the glass under the light, and the light
        assert not layer.buffer(-bar.WALL / 2 + 0.02).is_empty


def test_no_layer_needs_support():
    reach = P.LAYER / np.tan(np.radians(43))
    for below, layer in pairwise(LAYERS):
        assert layer.difference(below.buffer(reach)).area < 1e-3


def test_the_light_is_where_it_is_on_the_car():
    first, last = bar.lit(CAR)
    (red, colour), (black, glass) = bar.changes(CAR)
    assert (colour, glass) == ("red", "black")
    assert red == pytest.approx(P.layers(first) + P.LAYER)  # the first red layer ends here
    assert black - red == pytest.approx(P.layers(last - first))
    rows = bar.table(CAR)
    a, low, high = rows[len(rows) // 2]
    assert a == 0
    for layer, share in zip((first, last), CAR.bar.light):
        assert (CLEAR + P.layers(layer)) / (high - low) == pytest.approx(share, abs=0.05)
    # it goes round both corners, and there is glass over it across the whole tail
    y0, y1 = LAYERS[last - 1].bounds[1::2]
    assert y1 - y0 > 0.85 * CAR.mm(CAR.width) and LAYERS[last].bounds[3] > 0.8 * y1


def test_the_bar_is_the_same_on_both_sides():
    for layer in LAYERS:
        other = affinity.scale(layer, 1, -1, origin=(0, 0))
        assert layer.symmetric_difference(other).area / layer.length < 0.01  # mean, in mm


def test_the_face_of_the_bar_stands_a_little_out_of_the_car():
    place = bar._to_car(CAR) * Pos(0, 0, CLEAR)
    skin = body.full(CAR).shells()[0]
    for k in (0, len(LAYERS) // 2, bar.lit(CAR)[1]):
        line = np.array(LAYERS[k].exterior.coords)[::9]
        points = [(place * Pos(x, y, P.layers(k) + P.LAYER / 2)).position for x, y in line]
        gaps = [Vertex(*p).distance_to(skin) * (-1 if body.full(CAR).is_inside(p) else 1)
                for p in points]
        assert max(gaps) == pytest.approx(PROUD, abs=0.03)
        assert min(gaps) > -bar.DEPTH + 0.05  # the glue goes behind it


def test_the_bar_fits_in_its_pocket_with_some_play():
    placed = whole()
    assert outside(placed) < 1e-3
    for shift in ((0, 0.08, 0), (0, 0, 0.08), (0, 0, -0.08)):
        assert outside(Pos(*shift) * placed) < 1e-3


@pytest.mark.parametrize("back", [0.5, 3.0])
def test_the_bar_slides_in_from_behind(back):
    moved = Pos(back, 0, back * bar.plane(CAR)[0]) * whole()
    hit = (moved - bar.pocket(CAR)) & body.shape(CAR)
    assert (hit.volume if hit else 0) < 1e-3


def test_the_pocket_leaves_a_wall_and_the_ducktail():
    pocket = bar.pocket(CAR)
    assert pocket.is_valid and len(pocket.solids()) == 1 and export.mesh_problems(pocket) == []
    assert (pocket & body.shape(CAR)).distance_to(shell.void(CAR)) > 2 * P.LINE_W
    lip = Part() + spoiler.make_lip(CAR) - closed(body.grid(CAR))  # what stands out of the deck
    cut = lip & pocket
    assert (cut.volume if cut else 0) < 0.05


@pytest.mark.parametrize("scale, there", [(18, True), (32, True), (50, True), (87, False)])
def test_the_bar_at_other_scales(scale, there):
    car = replace(CAR, scale=scale)
    assert bar.fits(car) == there
    if there:
        part = bar.make_bar(car)
        assert export.check(part) == [] and export.mesh_problems(part) == []
        assert bar.pocket(car).is_valid and len(bar.pocket(car).solids()) == 1


def test_a_lower_edge_that_is_not_flat_is_refused():
    bent = tuple((x, z - (30 if x < 4400 else 0)) for x, z in CAR.bar.lower)
    with pytest.raises(ValueError, match="off a plane"):
        bar.plane(replace(CAR, bar=replace(CAR.bar, lower=bent)))
