from dataclasses import replace

import numpy as np
import pytest
from build123d import Plane, Rot
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon

from cars3d import body, export, kit, panels, seams, shell
from cars3d import params as P
from cars3d.car import Band
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.skin import skin, unroll
from cars3d.surface import closed

WHITE = tuple(panels.backing(CAR, lamp) for lamp in CAR.lamps)  # the pieces under the glass
FLAT = CAR.panels + WHITE
PANELS = pytest.mark.parametrize("panel", FLAT, ids=[p.name for p in FLAT])
SIDE = CAR.windows[0]
BANDS = CAR.trim + CAR.lamps + WHITE
STRIPS = pytest.mark.parametrize("band", BANDS, ids=[b.name for b in BANDS])
LAMPS = pytest.mark.parametrize("lamp", CAR.lamps, ids=[b.name for b in CAR.lamps])


@PANELS
def test_a_panel_bends_to_the_car_almost_without_stretching(panel):
    _, strain = panels.flat(CAR, panel)
    assert strain < 0.02


def smallest_radius(band, table) -> float:
    """Of the bends along the middle of a strip: `table` as in edges()."""
    a, low, high = table.T
    middle = panels.half_way(CAR, band)
    path = np.array([middle(b, np.interp(b, a, (low + high) / 2))
                     for b in np.linspace(a[0], a[-1], 200)])
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    even = np.arange(0, along[-1], 0.6)
    steps = np.diff(np.column_stack([np.interp(even, along, path[:, k]) for k in range(3)]), axis=0)
    steps /= np.linalg.norm(steps, axis=1, keepdims=True)
    if len(steps) < 3:
        return np.inf
    turn = np.arccos(np.clip((steps[2:] * steps[:-2]).sum(axis=1), -1, 1))
    return 2 * 0.6 / max(turn.max(), 1e-9)


@pytest.mark.parametrize("band", CAR.trim, ids=[b.name for b in CAR.trim])
def test_a_strip_is_thin_enough_for_its_sharpest_corner(band):
    # bent to a radius r, the faces of a strip stretch by half its thickness over r
    assert panels.thick(band) / 2 / smallest_radius(band, panels.edges(CAR, band)) < 0.04


def bend(band, a, z, d) -> float:
    """The largest curvature of the skin (1/mm) at a point of a strip's view, over 2 d."""
    surface = skin(CAR)
    at, normal = getattr(surface, band.view), lambda *p: surface.normal(band.view, *p)
    along = np.array([at(a + d, z) - at(a - d, z), at(a, z + d) - at(a, z - d)])
    turn = np.array([normal(a + d, z) - normal(a - d, z), normal(a, z + d) - normal(a, z - d)])
    second = turn @ along.T
    return np.abs(np.linalg.eigvals(np.linalg.solve(along @ along.T, second + second.T) / 2)).max()


@pytest.mark.parametrize("piece", CAR.lamps + WHITE, ids=[b.name for b in CAR.lamps + WHITE])
def test_both_pieces_of_a_lamp_bend_cold(piece):
    # the same limit as for the trim. No piece may need heat: the owner wants a simple assembly
    shape = panels.visible(CAR, piece).buffer(-0.3)
    x0, z0, x1, z1 = shape.bounds
    points = [(x, z) for x in np.linspace(x0, x1, 40) for z in np.linspace(z0, z1, 9)
              if shape.contains(Point(x, z))]
    assert len(points) > 100
    assert panels.thick(piece) / 2 * max(bend(piece, *p, 0.5) for p in points) < 0.041


@pytest.mark.parametrize("window", CAR.windows, ids=[w.name for w in CAR.windows])
def test_a_window_fills_its_pocket(window):
    cut = panels.pocket(CAR, window) & body.full(CAR)
    assert cut.is_valid and len(cut.solids()) == 1
    to_flat, _ = panels.flat(CAR, window)
    shape = Polygon(to_flat(panels._even(panels.outline(CAR, window))))
    deep, lost = panels.depth(window), panels._shrink(window, 1) / 2
    assert cut.volume == pytest.approx(shape.area * deep - shape.length * lost * deep**2,
                                       rel=0.01)


@pytest.mark.parametrize("scale", [22, 24, 43])
def test_the_pockets_of_the_trim_are_sound_at_every_scale(scale):
    car = replace(CAR, scale=scale)
    white = [piece for lamp in car.lamps if (piece := panels.backing(car, lamp))]
    for band in (*panels.used(car)[len(CAR.windows):], *white):
        pocket = panels.pocket(car, band)
        assert pocket.is_valid and len(pocket.solids()) == 1, band.name
        assert export.mesh_problems(pocket) == [], band.name
        if scale != CAR.scale:
            continue
        # as deep as designed. The pocket gets smaller inwards, and goes on where the strip stops
        cut = (pocket & body.shape(car)).volume
        to_flat, _ = panels.flat(car, band)
        area = Polygon(to_flat(panels._ring(car, band))).area
        assert 0.75 < cut / area / panels.depth(band) < 1.05, band.name


@pytest.mark.parametrize("scale", [18, 32, 43])
def test_the_flat_parts_print_at_every_scale(scale):
    car = replace(CAR, scale=scale)
    white = [piece for lamp in car.lamps if (piece := panels.backing(car, lamp))]
    assert bool(white) == (scale < 43)
    for panel in (*panels.used(car), *white):
        part = panels.pane(car, panel)
        assert export.check(part) == [] and export.mesh_problems(part) == [], panel.name


@STRIPS
def test_a_strip_is_the_same_on_both_sides(band):
    if band.pair:
        return  # the left one is made by mirroring the right one
    shape = panels.outline(CAR, band)
    other = affinity.scale(shape, -1, 1, origin=(0, 0))
    assert shape.symmetric_difference(other).area < 1e-3 * shape.area


@STRIPS
def test_the_strip_and_its_pocket_have_the_same_edges(band):
    # between two stations, the pocket is straight: so must be the strip
    table = panels.edges(CAR, band)
    assert 5 <= len(table) < 70 and (np.diff(table[:, 0]) > 0).all()
    ring = np.array(panels.outline(CAR, band).exterior.coords[:-1])
    assert len(ring) == 2 * len(table)


@STRIPS
def test_a_strip_does_not_hang_under_the_body(band):
    surface, table = skin(CAR), np.array(CAR.lines, float)
    for a, z in panels.visible(CAR, band).exterior.coords:
        x = getattr(surface, band.view)(a, z)[0]
        assert z > CAR.mm(np.interp(x * CAR.scale, table[:, 0], table[:, -1])) - 0.05


def test_the_ends_of_the_car_are_on_the_centre_line():
    surface = skin(CAR)
    assert surface.turned("around_front", 0.0, CAR.mm(400)) == 0
    assert surface.turned("around_rear", CAR.mm(CAR.length), CAR.mm(450)) == 0
    assert surface.turned("around_front", CAR.mm(20), CAR.mm(400)) > 1


@STRIPS
def test_the_layer_that_shows_has_the_next_one_under_it(band):
    top, *below = panels._layers(CAR, band)
    for layer in below:
        assert top.buffer(-panels.OVERHANG * 1.05).difference(layer).area < 0.02
        top = layer


@STRIPS
def test_a_strip_clears_the_sloping_edge_of_its_pocket(band):
    # under the skin, the pocket gets smaller by the draft at the upper edge
    layers = panels._layers(CAR, band)
    to_flat, _ = panels.flat(CAR, band)
    a, _, z = panels.edges(CAR, band).T
    edge = LineString(np.column_stack([a, z])) & panels.visible(CAR, band).buffer(0.01)
    edge = LineString(to_flat(np.array(edge.segmentize(0.5).coords)))
    for k, layer in enumerate(layers):
        under = max(0.0, (k + 1) * P.LAYER - panels.PROUD)
        play = layer.distance(edge) - panels._shrink(band, under)
        assert play > 0.1  # mm; the design has CLEAR, and corners take a little of it


@STRIPS
def test_the_printed_edge_of_a_strip_is_even(band):
    # against the points that unroll() itself laid flat: nothing is interpolated between them
    to_flat, _ = panels.flat(CAR, band)
    ring = Polygon(to_flat(panels._ring(CAR, band)))
    top, *below = panels._layers(CAR, band)
    assert top.distance(ring.exterior) > panels.CLEAR - 0.02
    if not band.pair:  # the strip as it prints, not only its outline, is the same on both sides
        for layer in (top, *below):
            other = affinity.scale(layer, -1, 1, origin=(0, 0))
            gap = layer.symmetric_difference(other).area / layer.length  # mean, in mm
            assert gap < 0.03


def test_a_point_beside_the_piece_goes_to_the_edge():
    square = np.array(Polygon([(0, 0), (8, 0), (8, 8), (0, 8)]).segmentize(1).exterior.coords[:-1])
    to_flat, _ = unroll(square, lambda a, b: np.array([a, b, 0.0]), 2)
    beside = np.array([[3.3, -0.02], [3.7, -0.02], [8.03, 5.5]])
    assert np.allclose(to_flat(beside), [[3.3, 0], [3.7, 0], [8, 5.5]], atol=1e-6)
    with pytest.raises(ValueError, match="outside"):
        to_flat(np.array([[4.0, -1.0]]))


@pytest.mark.parametrize("scale, out", [
    (24, set()), (43, {"front_lip"}),
    (64, {"front_lip", "side_vent"})])
def test_a_strip_too_narrow_for_the_scale_is_left_out(scale, out):
    car = replace(CAR, scale=scale)
    used = panels.used(car)
    lamps = {lamp.name for lamp in CAR.lamps}  # they go too, somewhere between these scales
    missing = {panel.name for panel in CAR.panels} - {panel.name for panel in used}
    assert missing - lamps == out
    assert scale != CAR.scale or not missing
    for band in used[len(CAR.windows):]:
        for layer in panels._layers(car, band):  # what is left when a line cannot fit
            lost = layer.area - layer.buffer(-P.MIN_STROKE / 2).buffer(P.MIN_STROKE / 2).area
            assert lost < 0.05 * layer.area, band.name


@PANELS
def test_the_points_of_the_outline_lie_on_the_body(panel):
    whole = closed(body.grid(CAR)).shells()[0]  # with the flat ends at the nose and the tail
    lift = getattr(skin(CAR), panel.view)
    points = panels._even(panels.visible(CAR, panel))
    for a, b in points[::max(1, len(points) // 60)]:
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


@pytest.mark.parametrize("left, turn", [(False, Rot(90, 0, 0)), (True, Rot(90, 0, 180))])
def test_the_left_and_the_right_pane_are_not_swapped(left, turn):
    # stand the pane up with its outer face, the top one, away from the car: turning is all
    # you can do with a real pane. Its shape must then be the window's
    pane = panels.pane(CAR, SIDE, left=left)
    top, bottom = (max(pane.faces(), key=lambda f, s=s: (s * f.center().Z, f.area))
                   for s in (1, -1))
    assert top.area > bottom.area and top.normal_at().Z == pytest.approx(1)
    standing = turn * Rot(180, 0, 0) * pane
    outer = max(standing.faces(), key=lambda f: f.center().Y * (-1 if left else 1))
    assert outer.normal_at().Y == pytest.approx(-1 if left else 1)
    outline = panels.outline(CAR, SIDE)
    x0, _, x1, _ = outline.bounds
    wanted = (outline.centroid.x - x0) / (x1 - x0)
    assert abs(wanted - 0.5) > 0.02  # the window has a front and a rear
    box = standing.bounding_box()
    assert (standing.center().X - box.min.X) / box.size.X == pytest.approx(wanted, abs=0.01)


def test_the_sides_have_the_names_that_the_driver_gives_them():
    # the driver looks to the nose (-x), up is z: this is where the right hand points
    assert tuple(np.cross((-1, 0, 0), (0, 0, 1))) == (0, 1, 0)
    # the test above turns these two into the windows at y > 0 and at y < 0
    parts = {item.name: item.part for item in kit._panes(CAR, (SIDE,))}
    assert parts["side_window_right"] is panels.pane(CAR, SIDE)
    assert parts["side_window_left"] is panels.pane(CAR, SIDE, left=True)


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
    # a tool that ran over its own start once took the whole body and left its groove
    whole, rest = body.shape(CAR).bounding_box().size, part.bounding_box().size
    assert (rest.X, rest.Y, rest.Z) == pytest.approx((whole.X, whole.Y, whole.Z), abs=1.0)
    right = panels.pocket(CAR, SIDE)
    assert (part & right).volume == pytest.approx(0, abs=1e-3)
    assert (part & right.mirror(Plane.XZ)).volume == pytest.approx(0, abs=1e-3)


def test_every_gap_is_really_in_the_body():
    # joining the tools once lost half of the line round the trunk, without an error
    part = shell.make_body(CAR)
    for seam in CAR.seams:
        for a, b in np.array(seam.points, float)[1:-1] / CAR.scale:
            at, out = seams.on_skin(CAR, seam, a, b)
            x, y, z = at - 0.25 * seams.WIDE * out  # half-way to the bottom of the groove
            assert not part.is_inside((x, y, z)), (seam.name, a, b)
            assert part.is_inside((x, -y, z)) == (seam.side == "right"), (seam.name, a, b)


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


@LAMPS
def test_the_pieces_of_a_lamp_are_as_long_as_their_places(lamp):
    # each one is laid flat at its own depth: how far the middle of the piece lies under the
    # skin, counted here from the outside, with the glue between the pieces and under them
    piece, layer = panels.backing(CAR, lamp), P.LAYER
    glass = -panels.PROUD + layer * lamp.layers / 2
    white = -panels.PROUD + layer * lamp.layers + panels.GLUE + layer * piece.layers / 2
    surface = skin(CAR)
    for band, under in ((lamp, glass), (piece, white)):
        a, low, high = panels.edges(CAR, band).T
        path = np.column_stack([a, (low + high) / 2])
        flat = np.linalg.norm(np.diff(panels.flat(CAR, band)[0](path), axis=0), axis=1).sum()
        place = np.array([getattr(surface, band.view)(*p)
                          - under * surface.normal(band.view, *p) for p in path])
        assert flat == pytest.approx(np.linalg.norm(np.diff(place, axis=0), axis=1).sum(), abs=0.1)


@pytest.mark.parametrize("scale, count", [(18, 8), (24, 8), (32, 3), (43, 0)])
def test_the_windows_of_a_lamp_can_be_printed(scale, count):
    car = replace(CAR, scale=scale)
    for lamp in car.lamps:
        shapes = [shape for _, shape in panels.lights(car, lamp)]
        assert len(shapes) == count and panels.fits(car, lamp)  # without them, plain black glass
        glass = panels._layers(car, lamp)[0]
        for k, light in enumerate(shapes):
            open_ = light.buffer(-P.MIN_GAP / 2).buffer(P.MIN_GAP / 2)
            assert open_.area > 0.95 * light.area  # it does not close up
            assert all(light.distance(other) >= panels.BAR_W for other in shapes[k + 1:])
            assert glass.contains(light)
            assert light.distance(glass.exterior) > P.LINE_W


@LAMPS
def test_the_glass_has_its_windows_and_the_white_is_behind_them(lamp):
    glass, piece = panels.pane(CAR, lamp), panels.backing(CAR, lamp)
    area = sum(shape.area for _, shape in panels.lights(CAR, lamp))
    closed_glass = panels.pane(CAR, replace(lamp, lit=lamp.lit[:1]))
    first = panels.lights(CAR, lamp)[0][1].area
    lost = closed_glass.volume - glass.volume
    assert lost == pytest.approx((area - first) * panels.thick(lamp), rel=0.01)
    assert panels.thick(piece) >= P.BAND_T  # white covers the dark body
    # seen on the car: the white fills its place up to the glass, and no window shows the body
    white, front = panels.lights_on_car(CAR, lamp), panels.fitted(CAR, lamp)
    assert len(white.solids()) == 1 and len(front.solids()) == 1
    assert not (white & front) or (white & front).volume < 1e-3
    surface = skin(CAR)
    for table, _ in panels.lights(CAR, lamp):
        for a, low, high in table:
            for z in (low, high):
                n = surface.normal(lamp.view, a, z)
                behind = getattr(surface, lamp.view)(a, z) - (panels.depth(lamp) + 0.05) * n
                assert white.is_inside(tuple(behind))
