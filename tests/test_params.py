import pytest

from cars3d import params as P


@pytest.mark.parametrize("z, top", [(0, 0.2), (0.2, 0.4), (0.8, 1.0), (0.9, 1.2)])
def test_layer_top_is_the_first_layer_that_starts_at_or_above(z, top):
    assert P.layer_top(z) == pytest.approx(top)


def test_every_whole_number_of_layers_is_on_the_grid():
    assert all(P.on_grid(P.layers(n)) for n in range(1100))
    assert not P.on_grid(0.3)
    assert not P.on_grid(P.layers(5) + 0.01)


def test_snap_up_keeps_a_boundary():
    assert P.snap_up(P.layers(7)) == P.layers(7)
    assert P.snap_up(1.21) == pytest.approx(1.4)


def test_wall_of_two_lines():
    assert P.lines(1) == pytest.approx(0.45)
    assert P.lines(2) == pytest.approx(0.857, abs=1e-3)
