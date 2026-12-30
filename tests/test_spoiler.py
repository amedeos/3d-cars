from dataclasses import replace

import numpy as np
import pytest
from build123d import Box, Pos
from shapely.geometry import Point

from cars3d import body, export, panels, spoiler
from cars3d import params as P
from cars3d.ioniq6 import IONIQ6 as CAR
from cars3d.skin import skin


def test_the_ducktail_reaches_its_edge_and_belongs_to_the_body():
    full = body.full(CAR)
    assert full.is_valid
    for y, x, z in CAR.lip.edge[:4]:
        tip = Pos(CAR.mm(x - 6), CAR.mm(y), CAR.mm(z - 12)) * Box(0.3, 0.3, 0.3)
        beyond = Pos(CAR.mm(x + 12), CAR.mm(y), CAR.mm(z - 12)) * Box(0.3, 0.3, 0.3)
        assert (full & tip).volume == pytest.approx(0.027, rel=0.05)
        assert not (full & beyond)


def test_the_ends_of_the_ducktail_disappear_in_the_body():
    y, x, z = CAR.lip.edge[-1]
    deck = skin(CAR).from_top(CAR.mm(x), CAR.mm(y))[2]
    assert CAR.mm(z) < deck - 0.5


def test_the_body_is_not_longer_or_higher_with_its_spoilers():
    box = body.full(CAR).bounding_box()
    assert box.size.X == pytest.approx(CAR.mm(CAR.length), abs=0.1)
    assert box.max.Z == pytest.approx(CAR.mm(CAR.height), abs=0.1)


def test_the_wing_bends_without_stretching():
    shape, strain = spoiler.flat(CAR)
    assert strain < 1e-3
    assert spoiler.make_wing(CAR).volume == pytest.approx(shape.area * spoiler.WING_T, rel=0.01)


def test_the_wing_lies_on_its_seat_and_touches_nothing_else():
    wing, full = spoiler.fitted(CAR), body.full(CAR)
    assert not (wing & full)  # an empty intersection
    assert wing.distance_to(spoiler.make_seat(CAR)) == pytest.approx(spoiler.SEAT_GLUE, abs=0.02)
    rear_window = CAR.windows[-1]
    assert rear_window.name == "rear_window"
    assert not (wing & panels.fitted(CAR, rear_window))


def test_the_seat_stays_in_the_shadow_of_the_wing():
    wing, seat = spoiler._plan(CAR.wing.outline, CAR), spoiler.seat_plan(CAR)
    assert wing.buffer(-P.LINE_W / 2).contains(seat)
    assert wing.bounds[2] - seat.bounds[2] > 4  # under the trailing edge
    assert seat.area > 0.4 * wing.area  # enough for the glue


@pytest.mark.parametrize("scale", [18, 24, 32, 43, 64])
def test_the_wing_clears_the_deck_at_every_scale(scale):
    car = replace(CAR, scale=scale)
    deck, plan = skin(car), spoiler._plan(car.wing.outline, car)
    x0, y0, x1, y1 = plan.bounds
    inside = [(x, y) for x in np.linspace(x0, x1, 25) for y in np.linspace(y0, y1, 41)
              if plan.contains(Point(x, y))]
    gap = min(spoiler._top(car, x, y) - spoiler.WING_T - deck.from_top(x, y)[2]
              for x, y in inside)
    assert gap > spoiler.SEAT_GLUE - 0.02
    assert (spoiler._lift(car) == 0) == (scale <= 24)  # the owner's model is as drawn
    seat = spoiler.make_seat(car)
    assert seat.is_valid and len(seat.solids()) == 1


def test_a_wing_too_small_for_its_seat_is_an_error():
    with pytest.raises(ValueError, match="1:400 the wing is too small"):
        spoiler.seat_plan(replace(CAR, scale=400))


def test_the_wing_prints_flat():
    wing = spoiler.make_wing(CAR)
    assert export.check(wing) == [] and export.mesh_problems(wing) == []
    assert wing.bounding_box().size.Z == pytest.approx(spoiler.WING_T)
    outline = np.array(spoiler._plan(CAR.wing.outline, CAR).exterior.coords)
    assert np.allclose(np.sort(outline[:, 1]), np.sort(-outline[:, 1]), atol=0.02)
