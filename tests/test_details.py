"""The gaps round the doors and the lids (seams.py), and the aerial (fin.py)."""

from dataclasses import replace
from itertools import pairwise

import numpy as np
import pytest

from cars3d import body, export, fin, seams, shell
from cars3d import params as P
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.skin import skin

SEAMS = pytest.mark.parametrize("seam", CAR.seams, ids=[seam.name for seam in CAR.seams])


@SEAMS
def test_a_groove_is_one_sound_solid(seam):
    cut = seams.groove(CAR, seam)
    assert cut.is_valid and len(cut.solids()) == 1 and export.mesh_problems(cut) == []


@SEAMS
def test_a_groove_follows_its_line_on_the_skin(seam):
    # half as deep as it is wide
    cut = seams.groove(CAR, seam)
    for a, b in np.array(seam.points, float)[1:-1] / CAR.scale:
        at, out = seams.on_skin(CAR, seam, a, b)
        assert cut.is_inside(tuple(at - 0.6 * seams.WIDE / 2 * out), 1e-3), (a, b)
        assert not cut.is_inside(tuple(at - 1.3 * seams.WIDE / 2 * out), 1e-3), (a, b)


@pytest.mark.parametrize("scale", [18, 24, 32])
def test_the_rings_leave_the_body_whole(scale):
    # tools that were sound, also when they were taken from a block, have destroyed the body
    car = replace(CAR, scale=scale)
    skin_only = body.shape(car)
    rings = [seam for seam in car.seams if seam.points[0] == seam.points[-1]]
    assert len(rings) == 3  # two handles and the charging door
    for seam in rings:
        left = skin_only - seams.groove(car, seam)
        assert left.is_valid and len(left.solids()) == 1, seam.name
        assert export.mesh_problems(left) == [], seam.name
        assert left.volume == pytest.approx(skin_only.volume, rel=1e-3), seam.name


def test_the_gaps_do_not_weaken_the_body():
    assert seams.WIDE / 2 < shell.WALL - 2 * P.LINE_W  # two lines are left behind every groove
    assert P.MIN_GAP < seams.WIDE


def test_the_seams_are_on_the_sides_where_they_belong():
    boxes = {seam.name: [cut.bounding_box() for cut in seams.grooves(replace(CAR, seams=(seam,)))]
             for seam in CAR.seams}
    # only the charging door has one side: the right one, y > 0
    assert [name for name, cuts in boxes.items() if len(cuts) == 1] == [
        "hood_front", "trunk_lid", "charging_door"]
    assert boxes["charging_door"][0].min.Y > 0
    for name, cuts in boxes.items():
        if name != "charging_door":
            assert min(box.min.Y for box in cuts) == pytest.approx(
                -max(box.max.Y for box in cuts), abs=0.01), name


def test_a_ring_too_small_for_the_scale_is_left_out():
    small = replace(CAR, scale=64)
    out = {seam.name for seam in CAR.seams} - {seam.name for seam in seams.used(small)}
    assert out == {"front_handle", "rear_handle"}
    assert seams.used(CAR) == CAR.seams


def test_the_fin_prints_and_gets_smaller_upwards():
    part = fin.make_fin(CAR)
    assert export.check(part) == [] and export.mesh_problems(part) == []
    assert len(part.solids()) == 1
    for below, layer in pairwise(fin.layers(CAR)):
        assert layer.difference(below.buffer(1e-6)).area < 1e-6
        assert layer.area - layer.buffer(-0.19).buffer(0.19).area < 0.12 * layer.area


def test_the_fin_stands_in_its_pocket():
    part, pocket = fin.on_car(CAR), fin.pocket(CAR)
    roof = body.full(CAR)
    inside = part & roof
    assert inside.volume > 0.5 * fin.SINK * fin.base(CAR).area
    left = inside - pocket
    assert not left or left.volume < 1e-3
    box = part.bounding_box()
    assert box.min.Y == pytest.approx(-box.max.Y, abs=1e-3)
    top = skin(CAR).from_top(CAR.mm(CAR.fin.rear), 0)[2] + CAR.mm(CAR.fin.height)
    assert top - 0.6 < box.max.Z < top + 0.1
    assert (pocket & roof).distance_to(shell.void(CAR)) > 2 * P.LINE_W


def test_a_car_without_them():
    plain = replace(CAR, seams=(), fin=None)
    assert not fin.fits(plain) and seams.used(plain) == ()
    assert not fin.fits(replace(CAR, scale=64))
