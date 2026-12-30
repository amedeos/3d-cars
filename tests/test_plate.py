import pytest
from build123d import Box, Pos

from cars3d import params as P
from cars3d.plate import FINE, Item, Plate, placed


def block(x, y, z=2.0):
    return Pos(30, -7, z / 2) * Box(x, y, z)  # off the origin: placed() must not assume it


def test_placed_parts_lie_on_the_bed_and_keep_their_distance():
    plate = Plate("p", "black", (Item("a", block(100, 40), copies=3), Item("b", block(60, 80))))
    objects = placed(plate)
    assert [n for n, _ in objects] == ["b", "a 1", "a 2", "a 3"]
    boxes = [p.bounding_box() for _, p in objects]
    for bb in boxes:
        assert bb.min.X >= -1e-6 and bb.min.Y >= -1e-6 and abs(bb.min.Z) < 1e-6
        assert bb.max.X <= P.BED[0] + 1e-6 and bb.max.Y <= P.BED[1] + 1e-6
    for k, a in enumerate(boxes):
        for b in boxes[k + 1:]:
            gap = max(b.min.X - a.max.X, a.min.X - b.max.X, b.min.Y - a.max.Y,
                      a.min.Y - b.max.Y)
            assert gap >= P.PLATE_GAP - 1e-6


def test_a_plate_that_does_not_fit_is_an_error():
    with pytest.raises(ValueError, match="bed is 250 x 210"):
        placed(Plate("p", "black", (Item("a", block(200, 120), copies=2),)))
    with pytest.raises(ValueError, match="needs 260 x 10"):
        placed(Plate("p", "black", (Item("a", block(260, 10)),)))


@pytest.mark.parametrize("kw, message", [
    ({"changes": ((1.1, "red"),)}, "off the"),
    ({"bridges": (1.1,)}, "off the"),
    ({"changes": ((2.0, "red"), (1.0, "white"))}, "must go up"),
    ({"changes": ((1.0, "red"),), "profile": FINE}, "grid"),
])
def test_a_plate_that_cannot_print_as_designed_is_an_error(kw, message):
    with pytest.raises(ValueError, match=message):
        Plate("p", "black", (Item("a", block(10, 10)),), **kw)


def test_no_parts_and_no_copies_are_errors():
    with pytest.raises(ValueError, match="no parts"):
        Plate("p", "black", ())
    with pytest.raises(ValueError, match="at least one copy"):
        Item("a", block(1, 1), copies=0)
