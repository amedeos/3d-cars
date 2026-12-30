import numpy as np
import pytest
from build123d import Plane, Rot
from shapely.geometry import Polygon

from cars3d import body, glass, shell
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.skin import skin, unroll
from cars3d.surface import bicubic

WINDOWS = pytest.mark.parametrize("window", CAR.windows, ids=[w.name for w in CAR.windows])
SIDE = CAR.windows[0]


@WINDOWS
def test_a_pane_bends_to_the_car_almost_without_stretching(window):
    _, strain = glass.flat(CAR, window)
    assert strain < 0.02


@WINDOWS
def test_the_pocket_is_as_deep_everywhere_as_the_pane_and_its_glue(window):
    pane = glass.pane(CAR, window)
    cut = glass.fitted(CAR, window)
    assert cut.is_valid and len(cut.solids()) == 1
    # both have edges at DRAFT: compare the volumes over the areas of the outer faces
    to_flat, _ = glass.flat(CAR, window)
    area = Polygon(to_flat(glass._even(glass.outline(CAR, window)))).area
    edges = Polygon(to_flat(glass._even(glass.outline(CAR, window)))).length
    lost = np.tan(np.radians(glass.DRAFT)) / 2
    assert cut.volume == pytest.approx(area * glass.DEPTH - edges * lost * glass.DEPTH**2,
                                       rel=0.01)
    grooves = 0.03 if window.lines else 0
    assert pane.volume == pytest.approx(
        (area - edges * glass.CLEAR) * glass.THICK - edges * lost * glass.THICK**2,
        rel=0.01 + grooves)


@WINDOWS
def test_the_points_of_the_outline_lie_on_the_body(window):
    face = bicubic(body.grid(CAR))
    lift = getattr(skin(CAR), window.view)
    for a, b in glass._even(glass.outline(CAR, window))[::12]:
        assert face.distance_to(tuple(lift(a, b))) < 0.01


@pytest.mark.parametrize("right, turn", [(False, Rot(90, 0, 0)), (True, Rot(90, 0, 180))])
def test_the_left_and_the_right_pane_are_not_swapped(right, turn):
    # stand the pane up with its outer face, the top one, away from the car: turning is all
    # you can do with a real pane. Its shape must then be the window's
    pane = glass.pane(CAR, SIDE, right=right)
    top, bottom = (max(pane.faces(), key=lambda f, s=s: (s * f.center().Z, f.area))
                   for s in (1, -1))
    assert top.area > bottom.area and top.normal_at().Z == pytest.approx(1)
    standing = turn * Rot(180, 0, 0) * pane
    outer = max(standing.faces(), key=lambda f: f.center().Y * (-1 if right else 1))
    assert outer.normal_at().Y == pytest.approx(-1 if right else 1)
    outline = glass.outline(CAR, SIDE)
    x0, _, x1, _ = outline.bounds
    wanted = (outline.centroid.x - x0) / (x1 - x0)
    assert abs(wanted - 0.5) > 0.02  # the window has a front and a rear
    box = standing.bounding_box()
    assert (standing.center().X - box.min.X) / box.size.X == pytest.approx(wanted, abs=0.01)


def test_the_pockets_do_not_reach_the_inside():
    cut = shell.make_body(CAR)
    assert cut.is_valid and len(cut.solids()) == 1
    for window in CAR.windows:
        pocket = glass.pocket(CAR, window)
        assert (cut & pocket).volume == pytest.approx(0, abs=1e-3)
        if window.pair:
            assert (cut & pocket.mirror(Plane.XZ)).volume == pytest.approx(0, abs=1e-3)
    hollow = body.full(CAR).volume - cut.volume
    assert hollow < body.full(CAR).volume * 0.6


def test_unroll_keeps_a_cylinder_and_reports_a_sphere():
    square = np.array([(a, b) for a, b in ((0, 0), (20, 0), (20, 20), (0, 20))], float)
    square = np.array(Polygon(square).segmentize(2).exterior.coords[:-1])
    r = 30.0
    to_flat, strain = unroll(square, lambda a, b: np.array(
        [r * np.sin(a / r), b, r * np.cos(a / r)]), 3)
    assert strain < 1e-3
    assert Polygon(to_flat(square)).area == pytest.approx(400, rel=2e-3)
    _, strain = unroll(square, lambda a, b: np.array(
        [a, b, np.sqrt(r**2 - (a - 10) ** 2 - (b - 10) ** 2)]), 3)
    assert strain > 0.01
