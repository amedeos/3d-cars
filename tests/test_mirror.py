from dataclasses import replace

import pytest
from build123d import Box, Part, Plane, Pos
from shapely.geometry import Point, Polygon

from cars3d import body, export, kit, mirror, panels, plate, shell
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


def test_the_side_window_has_a_slot_for_the_arm(door):
    slot = mirror.slot(CAR)
    assert slot.distance(panels.outline(CAR, WINDOW).exterior) > mirror.RIM
    for right in (False, True):
        whole = panels.pane(replace(CAR, mirror=None), WINDOW, right=right)
        pane = panels.pane(CAR, WINDOW, right=right)
        assert len(pane.solids()) == 1
        lost = (whole.volume - pane.volume) / panels.thick(WINDOW)
        assert lost == pytest.approx(slot.area, rel=0.15)  # the side view is not square to it
    # on the car, the arm goes through this slot. (Its shoulders touch the window from outside,
    # so only what lies a little under the skin counts.)
    corners = [tuple(v) for v in (ARM & door & panels.pocket(CAR, WINDOW)).vertices()]
    inside = [(x, z) for x, y, z in corners if y < skin(CAR).from_side(x, z)[1] - 0.05]
    assert len(inside) >= 4
    assert all(slot.contains(Point(p)) for p in inside)


def test_the_plates_hold_both_mirrors(monkeypatch):
    # without the body, which has its own tests
    monkeypatch.setattr(kit, "print_pose", lambda car: Box(1, 1, 1))
    monkeypatch.setattr(kit, "supports", lambda car: ())
    made = {p.name: p for p in kit.plates(CAR)}
    housings = made["mirrors_anthracite"]
    assert housings.profile == plate.FINE and not housings.changes
    left, right = (item.part for item in housings.items)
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
