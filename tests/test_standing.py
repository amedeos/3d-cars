from dataclasses import replace
from itertools import pairwise

import numpy as np
import pytest
import trimesh
from build123d import Box, Cylinder, Plane, Pos, Rot, Vertex
from shapely import Point, Polygon, affinity, union_all

from cars3d import body, chassis, export, kit, panels, standing, wheels
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.panels import CLEAR, PROUD
from cars3d.skin import skin

BANDS = {band.name: band for band in CAR.trim if band.standing}
STRIPS = pytest.mark.parametrize("name", BANDS)
LAYER = 0.1  # of the plates (mm)


def layers(mesh: trimesh.Trimesh) -> list:
    """The shape of every layer, in its middle."""
    out = []
    for z in np.arange(LAYER / 2, mesh.bounds[1][2], LAYER):
        cut = mesh.section(plane_origin=(0, 0, z), plane_normal=(0, 0, 1))
        out.append(union_all([Polygon(ring[:, :2]) for ring in cut.discrete]))
    return out


@pytest.fixture(scope="module")
def meshes(tmp_path_factory) -> dict[str, trimesh.Trimesh]:
    """The strips as the slicer gets them."""
    path, out = tmp_path_factory.mktemp("standing") / "strip.stl", {}
    for name, band in BANDS.items():
        part = standing.make_strip(CAR, band)
        assert export.check(part) == [] and export.write_stl(part, path) == []
        out[name] = trimesh.load(path)
    return out


def test_these_strips_stand():
    assert set(BANDS) == {"grille", "side_vent", "front_lip", "rear_cladding"}
    assert {panel.name for panel in CAR.panels if standing.stands(CAR, panel)} == set(BANDS)


@STRIPS
def test_a_strip_stands_on_its_whole_lower_edge(name, meshes):
    mesh = meshes[name]
    foot = mesh.area_faces[(mesh.triangles[:, :, 2] < 1e-3).all(axis=1)].sum()
    assert foot == pytest.approx(layers(mesh)[0].area, rel=0.03)


@STRIPS
def test_every_layer_is_a_wall_of_one_line(name, meshes):
    # from 0.34 mm, so that PrusaSlicer does not drop it, to 0.5 mm: not two lines
    shapes = layers(meshes[name])
    assert all(layer.buffer(-0.25).is_empty for layer in shapes)
    for layer, above in pairwise(shapes):
        thin = layer - layer.buffer(-0.17).buffer(0.18)
        assert (thin & above).area < 0.1  # only the upper edge, with nothing over it, is thinner


@STRIPS
def test_a_strip_across_the_car_is_the_same_on_both_sides(name, meshes):
    # it is joined from two halves: one of them could get lost without an error
    if not BANDS[name].pair:
        for layer in layers(meshes[name]):
            other = affinity.scale(layer, 1, -1, origin=(0, 0))
            assert layer.symmetric_difference(other).area < 0.01 * layer.area + 0.01


@STRIPS
def test_no_layer_needs_support(name, meshes):
    reach = LAYER / np.tan(np.radians(40))
    for below, layer in pairwise(layers(meshes[name])):
        assert layer.difference(below.buffer(reach)).area < 0.02


@STRIPS
def test_a_strip_fits_in_its_pocket_with_some_play(name):
    strip, pocket = standing.on_car(CAR, BANDS[name]), panels.pocket(CAR, BANDS[name])
    for up in (0, 0.08, -0.08):
        outside = Pos(0, 0, up) * strip - pocket
        hit = outside & body.shape(CAR) if outside else None
        assert (hit.volume if hit else 0) < 1e-3


@STRIPS
def test_the_faces_of_a_strip_lie_where_they_belong(name):
    band = BANDS[name]
    whole, table = body.full(CAR).shells()[0], panels.edges(CAR, band)
    back, front = [], []
    for a in standing._stations(CAR, band)[1:-1:2]:
        ring, _ = standing._section(CAR, band, a)
        middles = (ring[1:] + ring[:-1]) / 2
        for inner, outer in zip(middles[:len(ring) // 2], middles[::-1]):
            z = (inner[2] + outer[2]) / 2
            if (z < np.interp(a, table[:, 0], table[:, 2]) - 0.9  # the rim leans outwards
                    and panels._no_skin(CAR, band.view).distance(Point(a, z)) > 0.5):
                back.append(panels.depth(band) - Vertex(*inner).distance_to(whole))
                front.append(Vertex(*outer).distance_to(whole))
    assert len(back) >= 10
    assert 0.03 < min(back) and max(back) < 0.10  # the room for the glue on the floor
    assert min(front) > PROUD - 0.02 and max(front) < PROUD + 0.02


@pytest.mark.parametrize("name", ["front_lip", "rear_cladding"])
def test_a_strip_ends_before_the_wheel_arch(name):
    strip = standing.on_car(CAR, BANDS[name])
    for x, z, r in CAR.arches:
        arch = Pos(CAR.mm(x), 0, CAR.mm(z)) * Rot(90, 0, 0) * Cylinder(CAR.mm(r), 200)
        assert strip.distance_to(arch) > CLEAR - 0.01


@STRIPS
def test_a_strip_stays_away_from_the_wheels_and_the_chassis(name):
    gear = [part for part, _ in wheels.on_car(CAR)] + [chassis.on_car(CAR)]
    assert min(standing.on_car(CAR, BANDS[name]).distance_to(part) for part in gear) > 2


def over_the_bed(name, edge: float | None = None) -> np.ndarray:
    """How far the lower edge of the pocket, or of the body, lies over the bed of a strip (mm),
    all along or only at `edge`."""
    band = BANDS[name]
    (p, q, z0), lift = standing.bed(CAR, band), getattr(skin(CAR), band.view)
    shape, (start, end, _) = panels.visible(CAR, band), standing._spread(CAR, band)
    out = []
    for a in np.linspace(start, min(end, shape.bounds[2] - 0.4), 60) if edge is None else [edge]:
        z = (Polygon([(a - 1e-3, 0), (a + 1e-3, 0), (a + 1e-3, 99), (a - 1e-3, 99)]) & shape).bounds[1]
        x, y, _ = lift(a, z)
        out.append(z - p * x - q * y - z0)
    return np.array(out)


@pytest.mark.parametrize("name, most", [("grille", 0.1), ("side_vent", 0.4)])
def test_a_strip_in_its_pocket_shows_little_of_it_at_the_bottom(name, most):
    gap = -over_the_bed(name) - standing.UNDER
    assert gap.min() > -0.01 and gap.max() < most


@pytest.mark.parametrize("name, middle", [("front_lip", 1.1), ("rear_cladding", 2.8)])
def test_a_strip_hangs_a_little_under_the_body(name, middle):
    # the bed needs a flat edge, and the lower edge of the body is not level
    assert over_the_bed(name).min() > -0.01  # the body is covered everywhere
    assert over_the_bed(name, 0.0)[0] == pytest.approx(middle, abs=0.1)
    lowest = standing.on_car(CAR, BANDS[name]).bounding_box().min.Z
    assert lowest > CAR.mm(CAR.clearance) + 1  # far from the ground


def test_the_two_vents_are_mirror_images():
    right, left = (standing.make_strip(CAR, BANDS["side_vent"], left=side)
                   for side in (False, True))
    other = right.mirror(Plane.XZ) - left
    assert (other.volume if other else 0) < 1e-3
    assert (right & left).volume < 0.5 * right.volume  # so they can be swapped by mistake
    assert standing.on_car(CAR, BANDS["side_vent"]).bounding_box().min.Y > 0  # the right one


def test_the_strips_with_a_brim_have_a_plate_of_their_own():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(kit, "print_pose", lambda car: Box(1, 1, 1))
        patch.setattr(kit, "supports", lambda car: ())
        plates = {plate.name: plate for plate in kit.plates(CAR)}
    tall, trim = plates["trim_with_brim_black"], plates["trim_black"]
    assert [item.name for item in tall.items] == ["side_vent_right", "side_vent_left",
                                                  "rear_cladding"]
    assert (tall.brim, tall.profile, tall.ironing) == (4, trim.profile, False)
    assert {"grille", "front_lip"} < {item.name for item in trim.items}
    assert all(plate.brim == 0 for plate in plates.values() if plate is not tall)


@pytest.mark.parametrize("scale, flat", [(18, set()), (32, set()), (43, {"side_vent"})])
def test_a_strip_that_is_too_low_to_stand_prints_flat(scale, flat):
    car = replace(CAR, scale=scale)
    used = [band for band in panels.used(car) if band.name in BANDS]
    assert {band.name for band in used if not standing.stands(car, band)} == flat
    for band in used:
        part = kit._panes(car, (band,))[0].part
        assert export.check(part) == [] and export.mesh_problems(part) == [], band.name
        assert (part.bounding_box().size.Z < 0.5) == (band.name in flat)


def test_the_pockets_are_still_the_ones_of_flat_strips():
    # the owner's first body (1 January 2027) has them
    for band in BANDS.values():
        flat = replace(band, standing=False, brim=0)
        assert (panels.edges(CAR, flat) == panels.edges(CAR, band)).all()
        assert panels.depth(flat) == panels.depth(band)
