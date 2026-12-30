from dataclasses import replace

import pytest

from cars3d.filaments import FILAMENTS, SHELF
from cars3d.ioniq6 import IONIQ6


def test_the_dimensions_are_those_before_the_facelift():
    assert (IONIQ6.length, IONIQ6.width, IONIQ6.height) == (4855, 1880, 1495)
    assert (IONIQ6.front_overhang, IONIQ6.rear_overhang) == (850, 1055)


def test_printed_size_at_1_24():
    assert IONIQ6.mm(IONIQ6.length) == pytest.approx(202.3, abs=0.05)
    assert IONIQ6.mm(IONIQ6.tyre_diameter) == pytest.approx(29.33, abs=0.01)


def test_the_tyres_stay_inside_the_body():
    for track in (IONIQ6.front_track, IONIQ6.rear_track):
        assert track + IONIQ6.tyre[0] <= IONIQ6.width + 5


def test_overhangs_must_add_up_to_the_length():
    with pytest.raises(ValueError, match="add up"):
        replace(IONIQ6, rear_overhang=1070)  # the facelift's


@pytest.mark.parametrize("scale", [0, -24, float("nan")])
def test_bad_scale(scale):
    with pytest.raises(ValueError, match="scale"):
        replace(IONIQ6, scale=scale)


def test_the_body_filament_exists_and_is_to_buy():
    assert IONIQ6.body_colour in FILAMENTS
    assert IONIQ6.body_colour not in SHELF
