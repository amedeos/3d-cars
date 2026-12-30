import numpy as np
import pytest
from build123d import Plane, Rot
from shapely.geometry import LineString, Point, Polygon

from cars3d import body, panels, shell
from cars3d import params as P
from cars3d.car import Band
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.skin import skin, unroll
from cars3d.surface import closed

PANELS = pytest.mark.parametrize("panel", CAR.panels, ids=[p.name for p in CAR.panels])
SIDE = CAR.windows[0]


@PANELS
def test_a_panel_bends_to_the_car_almost_without_stretching(panel):
    _, strain = panels.flat(CAR, panel)
    assert strain < 0.02


@pytest.mark.parametrize("band", CAR.trim, ids=[b.name for b in CAR.trim])
def test_a_strip_is_thin_enough_for_its_sharpest_corner(band):
    # bent to a radius r, the faces of a strip stretch by half its thickness over r
    lower, upper, low, high = panels.edges(CAR, band)
    middle = panels.half_way(CAR, band)
    path = np.array([middle(a, float(lower(a) + upper(a)) / 2)
                     for a in np.linspace(low, high, max(9, round((high - low) / 1.5)))])
    steps = np.diff(path, axis=0)
    length = np.linalg.norm(steps, axis=1)
    turn = np.arccos(np.clip((steps[1:] * steps[:-1]).sum(axis=1) / length[1:] / length[:-1],
                             -1, 1))
    radius = ((length[1:] + length[:-1]) / 2 / np.maximum(turn, 1e-9)).min()
    assert panels.thick(band) / 2 / radius < 0.04


@PANELS
def test_the_pocket_is_as_deep_everywhere_as_the_panel_and_its_glue(panel):
    cut = panels.pocket(CAR, panel) & body.full(CAR)
    assert cut.is_valid and len(cut.solids()) == 1
    to_flat, _ = panels.flat(CAR, panel)
    if isinstance(panel, Band):  # a strip goes on where the body ends: measure the whole
        outline = panels.outline(CAR, panel)
        middle = panels.half_way(CAR, panel)
        points = panels._even(outline)
        to_flat, _ = unroll(points, middle, 3 * panels.STEP)
        area = Polygon(to_flat(points)).area
        reach = panels.pocket(CAR, panel)  # above the skin, below the lower edge too
        assert reach.volume > area * panels.depth(panel) * 0.6
        return
    shape = Polygon(to_flat(panels._even(panels.outline(CAR, panel))))
    deep, lost = panels.depth(panel), panels._shrink(panel, 1) / 2
    assert cut.volume == pytest.approx(shape.area * deep - shape.length * lost * deep**2,
                                       rel=0.01)


@PANELS
def test_a_panel_fills_its_place_and_not_more(panel):
    pane, thick = panels.pane(CAR, panel), panels.thick(panel)
    assert pane.bounding_box().size.Z == pytest.approx(thick)
    top = max(pane.faces(), key=lambda f: (round(f.center().Z, 3), f.area))
    to_flat, _ = panels.flat(CAR, panel)
    place = Polygon(to_flat(panels._corners(
        Polygon(panels._even(panels.visible(CAR, panel))).buffer(-panels.FINE))))
    assert top.area == pytest.approx(place.area - place.length * panels.CLEAR, rel=0.08)


@PANELS
def test_the_points_of_the_outline_lie_on_the_body(panel):
    whole = closed(body.grid(CAR)).shells()[0]  # with the flat ends at the nose and the tail
    lift = getattr(skin(CAR), panel.view)
    points = panels._even(panels.visible(CAR, panel))
    for a, b in points[::max(1, len(points) // 12)]:
        assert whole.distance_to(tuple(lift(a, b))) < 0.02


def test_the_views_around_the_car_agree_with_the_side_view():
    surface = skin(CAR)
    for view, x, z in (("around_front", 300, 400), ("around_front", 465, 600),
                       ("around_rear", 4400, 450), ("around_rear", 4790, 590)):
        x, z = CAR.mm(x), CAR.mm(z)
        there = getattr(surface, view)(surface.turned(view, x, z), z)
        assert np.linalg.norm(there - surface.from_side(x, z)) < 0.05


def test_a_strip_stops_where_the_body_ends():
    sill = next(band for band in CAR.trim if band.name == "sill")
    shape = panels.visible(CAR, sill)
    x0, z0, x1, _ = shape.bounds
    front, rear = CAR.arches
    assert z0 == pytest.approx(CAR.mm(200), abs=0.05)  # the lower edge of the body
    assert x0 > CAR.mm(front[0]) and x1 < CAR.mm(rear[0])
    for x, z, r in CAR.arches:
        assert shape.distance(Point(CAR.mm(x), CAR.mm(z))) > CAR.mm(r) - 0.05


@pytest.mark.parametrize("right, turn", [(False, Rot(90, 0, 0)), (True, Rot(90, 0, 180))])
def test_the_left_and_the_right_pane_are_not_swapped(right, turn):
    # stand the pane up with its outer face, the top one, away from the car: turning is all
    # you can do with a real pane. Its shape must then be the window's
    pane = panels.pane(CAR, SIDE, right=right)
    top, bottom = (max(pane.faces(), key=lambda f, s=s: (s * f.center().Z, f.area))
                   for s in (1, -1))
    assert top.area > bottom.area and top.normal_at().Z == pytest.approx(1)
    standing = turn * Rot(180, 0, 0) * pane
    outer = max(standing.faces(), key=lambda f: f.center().Y * (-1 if right else 1))
    assert outer.normal_at().Y == pytest.approx(-1 if right else 1)
    outline = panels.outline(CAR, SIDE)
    x0, _, x1, _ = outline.bounds
    wanted = (outline.centroid.x - x0) / (x1 - x0)
    assert abs(wanted - 0.5) > 0.02  # the window has a front and a rear
    box = standing.bounding_box()
    assert (standing.center().X - box.min.X) / box.size.X == pytest.approx(wanted, abs=0.01)


@PANELS
def test_a_bent_pane_is_not_too_wide_for_its_pocket(panel):
    # measured along straight lines across the window, at the middle of the pane's thickness:
    # that is the length that does not change when the pane bends
    to_flat, _ = panels.flat(CAR, panel)
    middle, shape = panels.half_way(CAR, panel), panels.visible(CAR, panel)
    x0, y0, x1, y1 = shape.bounds
    checked = 0
    for k in np.linspace(0.08, 0.92, 12):
        x, y = x0 + k * (x1 - x0), y0 + k * (y1 - y0)
        for line in (LineString([(x, y0 - 1), (x, y1 + 1)]), LineString([(x0 - 1, y), (x1 + 1, y)])):
            across = line.intersection(shape)
            if across.geom_type != "LineString" or across.length < 1.5:
                continue
            points = np.array(across.segmentize(0.4).coords)[1:-1]
            pane, pocket = to_flat(points), np.array([middle(a, b) for a, b in points])
            pane, pocket = (np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
                            for p in (pane, pocket))
            assert pane - pocket < 2 * panels.CLEAR - 0.1
            checked += 1
    assert checked >= 8


@PANELS
def test_a_pocket_leaves_a_wall_to_the_empty_inside(panel):
    # the vault is far from the windows; behind the trim are the rooms for the wheels
    lines = 2 if isinstance(panel, Band) else 3
    pocket = panels.pocket(CAR, panel) & body.shape(CAR)
    assert pocket.distance_to(shell.void(CAR)) > lines * P.LINE_W


def test_the_body_with_its_pockets_is_one_valid_part():
    part = shell.make_body(CAR)
    assert part.is_valid and len(part.solids()) == 1
    left = panels.pocket(CAR, SIDE)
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
