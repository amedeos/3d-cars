from itertools import combinations

import numpy as np
import pytest
from build123d import Box, Cylinder, Pos
from shapely import affinity, box, union_all

from cars3d import kit, layout
from cars3d import params as P
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.plate import FINE, Item, Plate, placed

MIDDLE = P.BED[0] / 2, P.BED[1] / 2


def least_gap(shapes) -> float:
    return min(a.distance(b) for a, b in combinations(shapes, 2))


def is_on_the_bed(shape) -> bool:
    return box(0, 0, *P.BED[:2]).contains(shape)


@pytest.fixture(scope="module")
def plates() -> list[Plate]:
    """The plates of the car, with a block for the body: its shape has its own tests."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(kit, "print_pose", lambda car: Box(202, 78, 54))
        patch.setattr(kit, "supports", lambda car: ())
        return kit.plates(CAR)


def test_every_plate_is_compact_and_in_the_middle(plates):
    for plate in plates:
        shapes = [layout.shadow(one.part) for one in placed(plate)]
        assert all(is_on_the_bed(shape) for shape in shapes), plate.name
        if len(shapes) > 1:
            assert least_gap(shapes) >= P.PLATE_GAP + 2 * plate.brim, plate.name
            # in rows, three plates reached 110 to 128 mm from the middle
            assert layout.reach(shapes) < 95, plate.name
        x0, y0, x1, y1 = union_all(shapes).bounds
        assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx(MIDDLE, abs=0.1), plate.name


def test_which_plates_are_ironed_and_which_have_fine_layers(plates):
    # from the first prints: see "How the trim is built" in AGENTS.md
    assert {p.name for p in plates if p.ironing} == {"rims_black_grey", "glass_and_wing_black"}
    assert {p.name for p in plates if p.profile == FINE} == {
        "trim_black", "trim_with_brim_black", "headlight_white", "mirrors_anthracite", "body_anthracite"}


def test_the_parts_only_move(plates):
    for plate in plates:
        before = {name: item.part for item in plate.items for name in item.labels()}
        after = placed(plate)
        assert [one.name for one in after] == list(before)
        for one in after:
            here, there = before[one.name].bounding_box(), one.part.bounding_box()
            assert tuple(there.size) == pytest.approx(tuple(here.size), abs=1e-6)
            assert there.min.Z == pytest.approx(here.min.Z, abs=1e-9)
            assert one.part.volume == pytest.approx(before[one.name].volume)


def test_the_true_shapes_nest():
    # a small square goes into the bay of an L, not outside the box round it
    shapes = [box(0, 0, 100, 100) - box(30, 30, 100, 100), box(0, 0, 20, 20)]
    ell, square = layout.pack(shapes, 6.0)
    assert ell.distance(square) >= 6
    assert box(*ell.bounds).contains(square)


def test_four_discs_lie_two_by_two():
    disc = Item("disc", Pos(50, 20, 1) * Cylinder(12, 2), copies=4)
    shapes = [layout.shadow(one.part) for one in placed(Plate("p", "black", (disc,)))]
    x0, y0, x1, y1 = union_all(shapes).bounds
    assert max(x1 - x0, y1 - y0) < 70  # in a row: 114


@pytest.mark.parametrize("noise", [1e-13, 1e-10, 1e-7])
def test_the_last_digits_do_not_change_a_plate(plates, noise):
    # another processor gives other last digits. They go into the points of the mesh, where they
    # come from: simplify() makes them much larger
    random = np.random.default_rng(7)
    for plate in plates:
        meshes = [item.part.tessellate(0.05, 0.2) for item in plate.items for _ in item.labels()]
        if len(meshes) == 1:
            continue
        points = [np.array([(v.X, v.Y) for v in vertices]) for vertices, _ in meshes]

        def packed(size, points=points, meshes=meshes):
            return layout.pack([layout._outline(p + random.normal(0, size, p.shape), triangles)
                                for p, (_, triangles) in zip(points, meshes)], 6.0)
        calm = packed(0)
        for _ in range(3):
            for one, two in zip(calm, packed(noise)):
                assert one.bounds == pytest.approx(two.bounds, abs=0.01), plate.name


def test_a_left_and_a_right_part_keep_their_order():
    shapes = [box(0, 0, 10, 10), box(0, 0, 30, 30), box(0, 0, 10, 10.01), box(0, 0, 10, 9)]
    assert layout._by_size(shapes) == [1, 0, 2, 3]


def test_shapes_that_do_not_fit_are_refused():
    half = box(0, 0, P.BED[0] - 10, P.BED[1] / 2)
    assert layout.pack([half, half], 6.0) is None
    assert layout.pack([affinity.scale(half, 1, 0.9)] * 2, 6.0) is not None


def test_a_shadow_is_the_outline_from_above():
    part = Pos(5, 0, 0) * Box(10, 4, 1) + Pos(5, 0, 2) * Box(4, 10, 3)
    assert layout.shadow(part).area == pytest.approx(10 * 4 + 4 * 6, rel=0.01)
    ring = layout.shadow(Box(20, 20, 1) - Box(10, 10, 5))
    assert ring.area == pytest.approx(300, rel=0.01)  # the hole stays open


def test_free_places_agree_with_the_distance():
    x, y = np.meshgrid(np.arange(0, 251.0), np.arange(0, 211.0), indexing="ij")
    shape, other = affinity.rotate(box(-30, -4, 30, 4), 20), box(100, 80, 150, 130)
    free = layout._free(shape, [other], 6.0, x, y)
    for i, j in np.random.default_rng(1).integers((40, 30), (210, 180), (300, 2)):
        gap = affinity.translate(shape, x[i, j], y[i, j]).distance(other)
        assert gap >= 6 if free[i, j] else gap < 9
