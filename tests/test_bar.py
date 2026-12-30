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

SENSOR, LIGHT = CAR.bars
BARS = pytest.mark.parametrize("strip", CAR.bars, ids=[strip.name for strip in CAR.bars])


def layers(strip) -> list:
    return [union_all(shapes) for shapes in bar.layers(CAR, strip)]


def whole(strip) -> Part:
    return Part() + [part for part, _ in bar.on_car(CAR, strip)]


def outside(strip, *shifts) -> list[float]:
    """How much of the bar is not in its pocket (mm3), for every small shift."""
    placed, pocket = whole(strip), bar.pocket(CAR, strip)
    left = [Pos(*shift) * placed - pocket for shift in shifts]
    return [part.volume if part else 0 for part in left]


@BARS
def test_the_bar_is_one_part_that_stands_on_the_bed(strip):
    part, shapes = bar.make_bar(CAR, strip), layers(strip)
    assert export.check(part) == [] and export.mesh_problems(part) == []
    assert part.bounding_box().size.Z == pytest.approx(P.layers(len(shapes)))
    assert shapes[0].area == max(layer.area for layer in shapes)
    # nearly as high as its pocket: the rest is play, and the sloping roof
    a, low, high = bar.table(CAR, strip)[len(bar.table(CAR, strip)) // 2]
    assert a == 0 and 0.3 < high - low - P.layers(sum(len(s) == 1 for s in
                                                    bar.layers(CAR, strip))) < 0.62


@BARS
def test_every_layer_is_a_wall_of_whole_lines(strip):
    r, shapes = P.MIN_STROKE / 2, layers(strip)
    for layer in shapes:
        assert layer.area - layer.buffer(-r).buffer(r).area < 0.02 * layer.area
        assert layer.buffer(-bar.WALL / 2 - 0.02).is_empty  # never wider than two lines
    for layer in shapes[:4]:
        assert not layer.buffer(-bar.WALL / 2 + 0.02).is_empty


@BARS
def test_no_layer_needs_support(strip):
    reach = P.LAYER / np.tan(np.radians(43))
    for below, layer in pairwise(layers(strip)):
        assert layer.difference(below.buffer(reach)).area < 1e-3


def test_the_light_is_where_it_is_on_the_car():
    first, last = bar.lit(CAR, LIGHT)
    (red, colour), (black, glass) = bar.changes(CAR, LIGHT)
    assert (colour, glass) == ("red", "black")
    assert red == pytest.approx(P.layers(first) + P.LAYER)  # the first red layer ends here
    assert black - red == pytest.approx(P.layers(last - first))
    rows = bar.table(CAR, LIGHT)
    _, low, high = rows[len(rows) // 2]
    for layer, share in zip((first, last), LIGHT.light):
        assert (CLEAR + P.layers(layer)) / (high - low) == pytest.approx(share, abs=0.05)
    # it goes round both corners, and there is glass over it across the whole tail
    shapes = layers(LIGHT)
    y0, y1 = shapes[last - 1].bounds[1::2]
    assert y1 - y0 > 0.85 * CAR.mm(CAR.width) and shapes[last].bounds[3] > 0.8 * y1


def test_a_bar_without_a_light_has_one_colour():
    assert bar.changes(CAR, SENSOR) == ()
    assert [colour for _, colour in bar.on_car(CAR, SENSOR)] == ["black"]


@BARS
def test_the_bar_is_the_same_on_both_sides(strip):
    for layer in layers(strip):
        other = affinity.scale(layer, 1, -1, origin=(0, 0))
        assert layer.symmetric_difference(other).area / layer.length < 0.01  # mean, in mm


@BARS
def test_the_face_of_the_bar_stands_a_little_out_of_the_car(strip):
    place, shapes = bar._to_car(CAR, strip) * Pos(0, 0, CLEAR), layers(strip)
    whole_car = body.full(CAR)
    skin = whole_car.shells()[0]
    for k in (0, len(shapes) // 2):
        line = np.array(shapes[k].exterior.coords)[::9]
        points = [(place * Pos(x, y, P.layers(k) + P.LAYER / 2)).position for x, y in line]
        gaps = [Vertex(*p).distance_to(skin) * (-1 if whole_car.is_inside(p) else 1)
                for p in points]
        assert max(gaps) == pytest.approx(PROUD, abs=0.03)
        assert min(gaps) > -bar.DEPTH + 0.05  # the glue goes behind it


@BARS
def test_the_bar_fits_in_its_pocket_with_some_play(strip):
    assert max(outside(strip, (0, 0, 0), (0, 0.08, 0), (0, 0, 0.08), (0, 0, -0.08))) < 1e-3


@BARS
def test_the_bar_slides_in_from_its_end_of_the_car(strip):
    away = -1 if strip is SENSOR else 1
    for step in (0.5, 3.0):
        moved = Pos(away * step, 0, away * step * bar.plane(CAR, strip)[0]) * whole(strip)
        hit = (moved - bar.pocket(CAR, strip)) & body.shape(CAR)
        assert (hit.volume if hit else 0) < 1e-3


@BARS
def test_the_pocket_leaves_a_wall(strip):
    pocket = bar.pocket(CAR, strip)
    assert pocket.is_valid and len(pocket.solids()) == 1 and export.mesh_problems(pocket) == []
    assert (pocket & body.shape(CAR)).distance_to(shell.void(CAR)) > 2 * P.LINE_W


def test_the_light_bar_leaves_the_ducktail_whole():
    lip = Part() + spoiler.make_lip(CAR) - closed(body.grid(CAR))  # what stands out of the deck
    cut = lip & bar.pocket(CAR, LIGHT)
    assert (cut.volume if cut else 0) < 0.05


@pytest.mark.parametrize("scale, names", [
    (18, ["sensor_bar", "tail_light"]), (32, ["sensor_bar", "tail_light"]), (50, ["tail_light"]),
    (87, [])])
def test_the_bars_at_other_scales(scale, names):
    car = replace(CAR, scale=scale)
    assert [strip.name for strip in bar.used(car)] == names
    for strip in bar.used(car):
        part, pocket = bar.make_bar(car, strip), bar.pocket(car, strip)
        assert export.check(part) == [] and export.mesh_problems(part) == []
        assert pocket.is_valid and len(pocket.solids()) == 1


def test_a_lower_edge_that_is_not_flat_is_refused():
    bent = tuple((x, z - (30 if x < 4400 else 0)) for x, z in LIGHT.lower)
    with pytest.raises(ValueError, match="off a plane"):
        bar.plane(CAR, replace(LIGHT, lower=bent))
