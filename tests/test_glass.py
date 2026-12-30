import numpy as np
import pytest
from build123d import Plane, Rot
from shapely.geometry import LineString, Polygon

from cars3d import body, glass, shell
from cars3d import params as P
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


@WINDOWS
def test_a_bent_pane_is_not_too_wide_for_its_pocket(window):
    # measured along straight lines across the window, at the middle of the pane's thickness:
    # that is the length that does not change when the pane bends
    to_flat, _ = glass.flat(CAR, window)
    middle, shape = glass.half_way(CAR, window), glass.outline(CAR, window)
    x0, y0, x1, y1 = shape.bounds
    checked = 0
    for k in np.linspace(0.08, 0.92, 12):
        x, y = x0 + k * (x1 - x0), y0 + k * (y1 - y0)
        for line in (LineString([(x, y0 - 1), (x, y1 + 1)]), LineString([(x0 - 1, y), (x1 + 1, y)])):
            across = line.intersection(shape)
            if across.geom_type != "LineString" or across.length < 3:
                continue
            points = np.array(across.segmentize(0.4).coords)[1:-1]
            pane, pocket = to_flat(points), np.array([middle(a, b) for a, b in points])
            pane, pocket = (np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
                            for p in (pane, pocket))
            assert pane - pocket < 2 * glass.CLEAR - 0.1
            checked += 1
    assert checked >= 15


@WINDOWS
def test_a_pocket_leaves_a_wall_to_the_empty_inside(window):
    assert glass.pocket(CAR, window).distance_to(shell.void(CAR)) > 3 * P.LINE_W


def test_the_body_with_its_pockets_is_one_valid_part():
    part = shell.make_body(CAR)
    assert part.is_valid and len(part.solids()) == 1
    left = glass.pocket(CAR, SIDE)
    assert (part & left).volume == pytest.approx(0, abs=1e-3)
    assert (part & left.mirror(Plane.XZ)).volume == pytest.approx(0, abs=1e-3)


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
