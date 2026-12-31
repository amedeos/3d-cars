from dataclasses import replace

import numpy as np
import pytest
from build123d import Box, Part, Plane, Pos
from scipy.optimize import minimize
from shapely.geometry import Point, Polygon

from cars3d import body, chassis, export, kit, mirror, panels, plate, shell
from cars3d import params as P
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.skin import skin

WINDOW = next(window for window in CAR.windows if window.name == CAR.mirror.window)
HOUSING, ARM, GLASS = (part for part, _ in mirror.on_car(CAR))
ALONG = mirror._axes(CAR)[1]  # the arm goes in this way, backwards


@pytest.fixture(scope="module")
def door() -> Part:
    """The skin of the car near the mirror, filled: faster than the whole body."""
    x, y, z = ARM.bounding_box().center()
    return body.full(CAR) & Pos(x, y, z) * Box(14, 24, 12)


def in_the_way(moved: Part, door: Part) -> float:
    """How much of a part is in the door, but not in its hole or in the window's pocket."""
    hit = moved & door
    hit = hit - mirror.hole(CAR) - panels.pocket(CAR, WINDOW) if hit else None
    return hit.volume if hit else 0


def shared(a: Part, b: Part) -> float:
    """The volume that two parts have in common (mm3)."""
    common = a & b
    return common.volume if common else 0


@pytest.mark.parametrize("make", [mirror.make_housing, mirror.make_arm, mirror.make_glass])
def test_every_part_of_a_mirror_prints(make):
    part = make(CAR)
    assert export.check(part) == [] and export.mesh_problems(part) == []
    assert len(part.solids()) == 1 and part.bounding_box().min.Z == pytest.approx(0, abs=1e-6)


def test_the_housing_needs_no_support():
    for face in mirror.make_housing(CAR).faces():
        down = -face.normal_at().Z
        assert down < 0.72 or face.center().Z == pytest.approx(0, abs=1e-6)  # 45 degrees, or on the bed


def test_the_mirror_is_where_it_is_in_the_drawing():
    box = HOUSING.bounding_box()
    real = [v * CAR.scale for v in (box.min.X, box.max.X, box.max.Y, box.min.Z, box.max.Z)]
    assert real == pytest.approx([1556, 1772, 1090, 1002, 1141], abs=10)
    # the glass looks to the rear and a little to the car, and covers the side that lay on the bed
    face = max(GLASS.faces(), key=lambda f: (round(f.area, 3), f.normal_at().X))
    assert face.normal_at().X > 0.9 and face.normal_at().Y < 0
    assert GLASS.distance_to(HOUSING) < 1e-3 and shared(GLASS, HOUSING) < 1e-3
    rough = Polygon(mirror._section(CAR, 0.0)).area
    assert 0.75 * rough < GLASS.volume / mirror.GLASS_T < rough


def test_the_arm_fits_in_the_car_and_in_the_housing(door):
    assert shared(ARM, door) > 5  # the tongue is really in it
    assert in_the_way(ARM, door) < 1e-3
    assert shared(ARM, HOUSING) < 1e-3
    assert ARM.distance_to(HOUSING) < 0.02  # the shoulder touches
    out = Pos(*(2 * ALONG), 0)  # the arm goes in along itself, and so does the housing
    assert in_the_way(out * ARM, door) < 1e-3
    assert shared(out * HOUSING, ARM) < 1e-3


def test_the_housing_stays_clear_of_the_car():
    corners = [tuple(vertex) for vertex in HOUSING.vertices()]
    assert min(y - skin(CAR).from_side(x, z)[1] for x, y, z in corners) > 2
    assert GLASS.distance_to(ARM) > 0.1


def test_the_hole_ends_inside_the_wall(door):
    hole = mirror.hole(CAR) & door
    assert hole.is_valid and len(hole.solids()) == 1
    assert hole.distance_to(shell.void(CAR)) > 2 * P.LINE_W


def test_the_window_hides_the_hole(door):
    # what the hole takes outside the pocket of the window lies deep under the skin
    rest = (mirror.hole(CAR) & door) - panels.pocket(CAR, WINDOW)
    for x, y, z in (tuple(v) for v in rest.vertices()):
        assert y < skin(CAR).from_side(x, z)[1] - 0.5
    assert mirror.ROOF >= 55


def test_the_side_window_has_a_slot_for_the_arm():
    slot = mirror.slot(CAR)
    for left in (False, True):
        whole = panels.pane(replace(CAR, mirror=None), WINDOW, left=left)
        pane = panels.pane(CAR, WINDOW, left=left)
        assert len(pane.solids()) == 1
        lost = (whole.volume - pane.volume) / panels.thick(WINDOW)
        assert lost == pytest.approx(slot.area, rel=0.15)  # the side view is not square to it


def test_the_arm_passes_through_the_slot_of_the_real_window():
    # the pane is cut straight through, and stands square to the skin when it is in its pocket. So
    # a point of the tongue inside the pane passes where the nearest point of the skin is
    slot, surface = mirror.slot(CAR), skin(CAR)
    corners = [np.array(tuple(v)) for v in ARM.vertices()]
    corners = sorted(corners, key=lambda p: p @ [*ALONG, 0])[:4]  # the end inside the car
    checked = 0
    for corner in corners:
        for step in np.linspace(0, 8, 81):  # along the edges of the tongue, outwards
            point = corner + step * np.array([*ALONG, 0])
            near = minimize(lambda q, p=point: np.sum((surface.from_side(*q) - p) ** 2),
                            point[[0, 2]], method="Nelder-Mead", options={"xatol": 1e-4})
            deep = np.sqrt(near.fun) * (1 if point[1] < surface.from_side(*point[[0, 2]])[1] else -1)
            if 0 <= deep <= panels.thick(WINDOW):
                assert slot.contains(Point(near.x))
                assert slot.exterior.distance(Point(near.x)) > 0.1
                checked += 1
    assert checked > 16


def test_the_window_keeps_two_lines_round_the_slot():
    to_flat, _ = panels.flat(CAR, WINDOW)
    opening = Polygon(to_flat(np.array(mirror.slot(CAR).exterior.coords)))
    for layer in panels._layers(CAR, WINDOW):
        assert layer.contains(opening)
        assert layer.exterior.distance(opening) > P.lines(2)


def test_the_mirrors_sit_tighter_than_an_axle_that_turns():
    # their holes print lying, like the bearings in the gauge, and not upright like the hubs
    assert mirror.CLR == pytest.approx(chassis.BEARING_CLR - 0.05)
    assert mirror.CLR > 0


def test_the_two_ends_of_the_arm_cannot_be_confused():
    assert mirror.INTO_CAR - mirror.INTO_HOUSING > 1.5


def test_the_plates_hold_both_mirrors(monkeypatch):
    # without the body, which has its own tests
    monkeypatch.setattr(kit, "print_pose", lambda car: Box(1, 1, 1))
    monkeypatch.setattr(kit, "supports", lambda car: ())
    made = {p.name: p for p in kit.plates(CAR)}
    housings = made["mirrors_anthracite"]
    assert housings.profile == plate.FINE and not housings.changes
    right, left = (item.part for item in housings.items)
    assert [item.name for item in housings.items] == ["mirror_right", "mirror_left"]
    # one is the mirror image of the other. (A boolean of two equal parts takes gigabytes.)
    assert left.volume == pytest.approx(right.volume)
    for part in (left, right):
        assert part.center().Y == pytest.approx(left.center().Y)
        assert part.center().Z == pytest.approx(left.center().Z)
    assert left.center().X == pytest.approx(-right.center().X)
    names = [label for item in made["glass_and_wing_black"].items for label in item.labels()]
    assert {"mirror_arm 1", "mirror_arm 2", "mirror_glass_left", "mirror_glass_right"} <= set(names)


def test_the_arm_turned_over_is_the_arm_of_the_other_side():
    arm = mirror.make_arm(CAR)
    turned = arm.mirror(Plane.XY).moved(Pos(0, 0, mirror.TONGUE[1]))
    assert shared(arm, turned) == pytest.approx(arm.volume, rel=1e-6)


def test_a_small_model_has_no_mirrors():
    assert mirror.fits(CAR) and mirror.fits(replace(CAR, scale=18))
    assert not mirror.fits(replace(CAR, scale=43)) and not mirror.fits(replace(CAR, mirror=None))
