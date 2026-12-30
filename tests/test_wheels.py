from dataclasses import replace

import numpy as np
import pytest
from build123d import Box, Pos
from shapely import affinity

from cars3d import chassis, kit, shell, wheels
from cars3d import params as P
from cars3d.ioniq6 import IONIQ6 as CAR

GEAR = [part for part, _ in wheels.on_car(CAR)]


def test_the_spokes_can_be_printed():
    face = wheels.spokes(CAR)
    assert face.geom_type == "Polygon"  # one piece: the ring holds the spokes together
    lost = face.area - face.buffer(-P.MIN_STROKE / 2).buffer(P.MIN_STROKE / 2).area
    assert lost < 0.01 * face.area
    filled = face.buffer(P.MIN_GAP / 2 - 0.02).buffer(-P.MIN_GAP / 2 + 0.02).area
    assert filled - face.area < 0.01 * face.area


def test_the_rim_has_five_equal_parts():
    face = wheels.spokes(CAR)
    turned = affinity.rotate(face, 72, origin=(0, 0))
    assert face.symmetric_difference(turned).area < 0.02 * face.area
    assert face.symmetric_difference(affinity.scale(face, -1, 1)).area > 0.3 * face.area


def test_the_colour_changes_where_the_spokes_start():
    z, filament = wheels.colour_change(CAR)
    black, grey = wheels.rim_parts(CAR)
    assert filament == "grey"
    assert grey.bounding_box().min.Z == pytest.approx(z - P.LAYER)
    assert black.bounding_box().max.Z == pytest.approx(z - P.LAYER, abs=1e-3)


def test_the_wheels_stand_on_the_ground_and_have_the_track_of_the_car():
    tyres = GEAR[0::3][:2] + GEAR[7::3][:2]
    for tyre in tyres:
        box = tyre.bounding_box()
        assert box.min.Z == pytest.approx(0, abs=0.02)
        assert box.max.Z == pytest.approx(CAR.mm(CAR.tyre_diameter), abs=0.02)
        assert max(abs(box.min.Y), abs(box.max.Y)) < CAR.mm(CAR.width) / 2 + 0.05
    middle = abs(tyres[0].center().Y)
    assert 2 * middle == pytest.approx(CAR.mm(CAR.front_track), abs=0.3)


def test_the_axle_turns_without_a_limp():
    # it lies in the lower half of its bearing, on its round sides or on the edges of a flat
    axle = wheels._section(0)
    r = wheels.AXLE_D / 2 + chassis.BEARING_CLR
    heights = []
    for degrees in range(0, 180, 5):
        points = np.array(affinity.rotate(axle, degrees, origin=(0, 0)).exterior.coords)
        # the lowest place of its centre at which every point is still inside the hole
        inside = np.sqrt(np.maximum(r**2 - points[:, 0] ** 2, 0))
        heights.append((-inside - points[:, 1]).max())
    assert max(heights) - min(heights) < 0.1


def test_the_axle_fits_the_holes_of_the_rims():
    hole = wheels._section(wheels.HUB_CLR)
    assert hole.contains(wheels._section(0))
    assert hole.exterior.distance(wheels._section(0)) == pytest.approx(wheels.HUB_CLR, abs=0.01)
    # pushed on until the axle meets the bottom of the hole, a wheel is in its place
    assert wheels.back(CAR) + wheels.hole_depth(CAR) == pytest.approx(wheels.axle_length(CAR) / 2)
    assert chassis.BEARING_CLR in chassis.GAUGE_BEARING and wheels.HUB_CLR in chassis.GAUGE_HUB


def test_the_axles_and_the_wheels_turn_freely_in_the_chassis():
    floor = chassis.on_car(CAR)
    for part in GEAR:
        assert not (part & floor)
    for axle in (GEAR[6], GEAR[13]):
        assert floor.distance_to(axle) > 0.1  # the bearing, with the axle in its middle


@pytest.fixture(scope="module")
def corners():
    """The right half of the body around each axle, up to above the wheels: small solids, so
    that the many cuts below stay quick. The left half is its mirror image."""
    body = shell.make_body(CAR)
    return [body & Pos(CAR.mm(x), 25, 18) * Box(56, 50, 36) for x in CAR.axles]


def test_the_body_comes_down_over_the_wheels_and_the_chassis(corners):
    floor = chassis.on_car(CAR)
    for down in (0, 1, 2, 4, 7, 10, 14):  # the gear under the body, on its way in
        for near, first in zip(corners, (0, 7)):
            for part in (floor, *GEAR[first:first + 3], GEAR[first + 6]):
                assert not (near & (Pos(0, 0, -down) * part)), down


def test_the_wheels_rub_on_nothing_when_they_move_sideways(corners):
    # an axle slides until a rim meets the chassis; the body is still further away
    floor, play = chassis.on_car(CAR), chassis.PLAY
    for near, first in zip(corners, (0, 7)):
        right = GEAR[first:first + 3]  # tyre, black and grey part of the right wheel
        for part in right[:2]:
            assert not (near & (Pos(0, -play - 0.25, 0) * part))
        assert not (floor & (Pos(0, -play + 0.02, 0) * right[1]))
        assert (floor & (Pos(0, -play - 0.1, 0) * right[1])).volume > 0.1  # the chassis stops it


def test_the_chassis_can_only_sit_in_one_place(corners):
    # half a millimetre to the front, to the rear or to the right, and it hits the body
    floor = chassis.on_car(CAR)
    for dx, dy in ((0.5, 0), (-0.5, 0), (0, 0.5)):
        moved = Pos(dx, dy, 0) * floor
        assert sum((near & moved).volume for near in corners) > 0.02


def test_a_car_too_small_for_its_axles_has_no_wheels(monkeypatch):
    small = replace(CAR, scale=64)
    assert wheels.fits(CAR) and wheels.fits(replace(CAR, scale=43)) and not wheels.fits(small)
    # without the body and the windows, which have their own tests
    monkeypatch.setattr(kit, "print_pose", lambda car: Box(1, 1, 1))
    monkeypatch.setattr(kit, "supports", lambda car: ())
    bare = replace(small, windows=(), trim=(), lamps=(), bars=(), wing=None, mirror=None, seams=(), fin=None)
    names = [plate.name for plate in kit.plates(bare)]
    assert names == ["body_anthracite"]


@pytest.mark.parametrize("scale", [18, 32, 43])
def test_the_running_gear_exists_at_other_scales(scale):
    car = replace(CAR, scale=scale)
    for part in (wheels.make_rim(car), wheels.make_tyre(car), wheels.make_axle(car),
                 chassis.make_chassis(car)):
        assert part.is_valid and len(part.solids()) == 1
