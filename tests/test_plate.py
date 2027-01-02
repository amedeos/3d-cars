import pytest
from build123d import Box, Pos

from cars3d import params as P
from cars3d.plate import FINE, Item, Plate, Support, placed


def block(x, y, z=2.0):
    return Pos(30, -7, z / 2) * Box(x, y, z)  # off the origin: placed() must not assume it


def test_placed_parts_lie_on_the_bed_and_keep_their_distance():
    plate = Plate("p", "black", (Item("a", block(100, 40), copies=3), Item("b", block(60, 80))))
    objects = placed(plate)
    assert [o.name for o in objects] == ["a 1", "a 2", "a 3", "b"]
    boxes = [o.part.bounding_box() for o in objects]
    for bb in boxes:
        assert bb.min.X >= -1e-6 and bb.min.Y >= -1e-6 and abs(bb.min.Z) < 1e-6
        assert bb.max.X <= P.BED[0] + 1e-6 and bb.max.Y <= P.BED[1] + 1e-6
    for k, a in enumerate(boxes):
        for b in boxes[k + 1:]:
            gap = max(b.min.X - a.max.X, a.min.X - b.max.X, b.min.Y - a.max.Y,
                      a.min.Y - b.max.Y)
            assert gap >= P.PLATE_GAP - 1e-6


def test_the_brims_of_two_parts_do_not_touch():
    wall = Item("a", block(60, 1), copies=2)
    (one, two), (_, far) = (placed(Plate("p", "black", (wall,), brim=brim)) for brim in (0, 4))
    here, there, away = (o.part.bounding_box().center().Y for o in (one, two, far))
    assert abs(here - there) >= 1 + P.PLATE_GAP
    assert abs(away - P.BED[1] / 2) * 2 >= 1 + P.PLATE_GAP + 8
    with pytest.raises(ValueError, match="needs 245 x 10"):
        placed(Plate("p", "black", (Item("a", block(245, 10)),), brim=4))


def test_the_zones_for_support_move_with_the_part():
    end = (20, -12, 0, 25, -2, 1)  # its left end
    item = Item("a", block(20, 10), supports=(Support("end", end, end),))
    (one,) = placed(Plate("p", "black", (item,)))
    left = one.part.bounding_box().min
    moved = pytest.approx((left.X, left.Y, 0, left.X + 5, left.Y + 10, 1))
    assert one.supports[0].zone == moved and one.supports[0].reach == moved


def test_a_plate_that_does_not_fit_is_an_error():
    with pytest.raises(ValueError, match="bed is 250 x 210"):
        placed(Plate("p", "black", (Item("a", block(200, 120), copies=2),)))
    with pytest.raises(ValueError, match="needs 260 x 10"):
        placed(Plate("p", "black", (Item("a", block(260, 10)),)))


@pytest.mark.parametrize("kw, message", [
    ({"changes": ((1.1, "red"),)}, "off the"),
    ({"changes": ((1.0, "rde"),)}, "unknown filament rde"),
    ({"filament": "blak"}, "unknown filament blak"),
    ({"profile": "0.20mm"}, "unknown print profile"),
    ({"changes": ((2.0, "red"), (1.0, "white"))}, "must go up"),
    ({"changes": ((1.0, "red"),), "profile": FINE}, "grid"),
    ({"brim": -1}, "a brim of -1"),
])
def test_a_plate_that_cannot_print_as_designed_is_an_error(kw, message):
    with pytest.raises(ValueError, match=message):
        Plate(**{"name": "p", "filament": "black", "items": (Item("a", block(10, 10)),)} | kw)


def test_bridges_lie_on_the_layers_of_the_print_profile():
    item = Item("a", block(10, 10), bridges=(1.1,))
    assert Plate("p", "black", (item,), profile=FINE).bridges() == [1.1]
    with pytest.raises(ValueError, match="off the 0.2 mm"):
        Plate("p", "black", (item,))


def test_two_objects_with_one_name_are_an_error():
    with pytest.raises(ValueError, match="same name"):
        Plate("p", "black", (Item("a", block(9, 9), copies=2), Item("a 2", block(5, 5))))


def test_no_parts_and_no_copies_are_errors():
    with pytest.raises(ValueError, match="no parts"):
        Plate("p", "black", ())
    with pytest.raises(ValueError, match="at least one copy"):
        Item("a", block(1, 1), copies=0)
