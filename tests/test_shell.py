import pytest
from build123d import Axis, Cylinder, Pos, Rot
from shapely import Polygon, union_all

from cars3d import body, panels, shell
from cars3d import params as P
from cars3d.ioniq6 import IONIQ6 as CAR

BODY = shell.make_body(CAR)


def test_the_body_is_one_valid_hollow_part():
    assert BODY.is_valid and len(BODY.solids()) == 1
    assert BODY.volume < 0.65 * body.full(CAR).volume


def test_the_outside_is_the_shape_of_the_car():
    bare, whole = BODY.bounding_box(), body.shape(CAR).bounding_box()
    # the trim at the nose and the tail lies in pockets: without it, the body is a bit shorter
    deepest = max(panels.depth(panel) for panel in CAR.trim)
    box = 0.05  # the boxes of curved solids are that much too large or too small (mm)
    assert whole.size.X - 2 * deepest - box < bare.size.X < whole.size.X + box
    assert whole.size.Y - 2 * deepest - box < bare.size.Y < whole.size.Y + box
    assert bare.size.Z == pytest.approx(whole.size.Z, abs=box)


def test_the_wheels_do_not_touch_the_body():
    radius = CAR.mm(CAR.tyre_diameter / 2)
    for x, track in zip(CAR.axles, (CAR.front_track, CAR.rear_track)):
        for side in (1, -1):
            tyre = (Pos(CAR.mm(x), side * CAR.mm(track) / 2, radius) * Rot(90, 0, 0)
                    * Cylinder(radius + 0.7, CAR.mm(CAR.tyre[0]) + 1))
            assert (BODY & tyre).volume == pytest.approx(0, abs=1e-6)


def test_no_overhang_lies_in_the_zone_of_another():
    supports = shell.supports(CAR)
    assert len({s.name for s in supports}) == 6
    for one in supports:
        for other in supports:
            a, b = one.reach, other.zone
            apart = any(a[k + 3] <= b[k] or b[k + 3] <= a[k] for k in range(3))
            assert one is other or apart, (one.name, other.name)


def test_only_the_zones_for_support_have_overhangs():
    part, zones = shell.print_pose(CAR), [s.zone for s in shell.supports(CAR)]
    vertices, triangles = part.tessellate(0.05, 0.1)
    outside = []
    for a, b, c in triangles:
        p, q, r = vertices[a], vertices[b], vertices[c]
        normal = (q - p).cross(r - p)
        if normal.length < 1e-4 or normal.normalized().dot(Axis.Z.direction) > -0.78:
            continue  # a sliver, or steeper than 39 degrees
        middle = (p + q + r) / 3
        if middle.Z < 0.15:  # on the bed
            continue
        if not any(z[0] <= middle.X <= z[3] and z[1] <= middle.Y <= z[4]
                   and z[2] <= middle.Z <= z[5] for z in zones):
            outside.append(Polygon([(v.X, v.Y) for v in (p, q, r)]))
    # hundreds of slivers, 0.02 mm wide, lie along the edges where two curved faces meet: only
    # what is wider than 0.1 mm counts, the step that one layer makes at 45 degrees
    spots = union_all(outside).buffer(-0.05).buffer(0.05)
    # half of the smallest spot that the nozzle can print, one line wide and one line long
    assert spots.area < P.LINE_W**2 / 2, spots.wkt[:500]
