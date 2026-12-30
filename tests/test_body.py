from dataclasses import replace

import numpy as np
import pytest

from cars3d import body, surface
from cars3d.ioniq6 import IONIQ6 as CAR

SHAPE = body.shape(CAR)
BOX = SHAPE.bounding_box()


def test_the_body_is_one_valid_solid():
    assert SHAPE.is_valid and len(SHAPE.solids()) == 1


@pytest.mark.parametrize("printed, real", [
    (BOX.size.X, CAR.length), (BOX.size.Y, CAR.width), (BOX.max.Z, CAR.height)])
def test_the_body_has_the_size_of_the_car(printed, real):
    assert printed == pytest.approx(CAR.mm(real), abs=0.1)


def test_the_body_scales_with_the_car():
    small = body.full(replace(CAR, scale=48))
    assert small.is_valid
    assert small.volume * 8 == pytest.approx(body.full(CAR).volume, rel=1e-3)


def test_the_two_sides_are_mirror_images():
    grid = body.grid(CAR)
    assert np.allclose(grid, grid[:, ::-1] * [1, -1, 1], atol=1e-9)


def test_smoothing_moves_the_lines_by_a_hair():
    table = np.array(CAR.lines, float)
    u = body._u(table[:, 0], CAR.length)
    moved = np.array([line(u) for line in body.lines(CAR)]).T - table[:, 1:]
    edge = (table[:, 0] > 4600) & (table[:, 0] < 4750)  # the edge of the tail gets round
    assert np.abs(moved[edge]).max() < 9  # real mm: 0.4 mm printed
    assert np.abs(moved[~edge]).max() < 3
    assert np.abs(moved).mean() < 0.5


def test_a_section_never_overshoots_its_lines():
    for u in np.linspace(0, 1, 40):
        values = np.array([line(u) for line in body.lines(CAR)])
        half = body.section(values)
        assert half[:, 0].max() <= values[1::2].max() + 1e-6
        assert half[:, 1].max() <= values[0] + 1e-6


def test_the_wheels_fit_into_their_arches():
    radius = CAR.tyre_diameter / 2
    for (x, z, r), axle in zip(CAR.arches, CAR.axles):
        assert x == axle
        gap = CAR.mm(r - radius - abs(z - radius))  # the tyre stands on the ground
        assert gap >= 1.5


def test_the_surface_goes_through_its_grid():
    grid = body.grid(CAR)
    skin = surface.bicubic(grid)
    for i, j in ((3, 10), (30, 60), (50, 90), (66, 40)):
        assert skin.distance_to(tuple(grid[i, j])) < 1e-4


def test_the_inside_grid_keeps_the_wall():
    grid, wall = body.grid(CAR), 1.5
    distance = np.linalg.norm(surface.inside(grid, wall) - grid, axis=2)
    assert np.allclose(distance[1:-1], wall)
    middle = grid.shape[1] // 2
    assert surface.inside(grid, wall)[35, middle, 2] < grid[35, middle, 2]  # inwards
