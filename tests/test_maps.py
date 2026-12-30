from xml.etree import ElementTree

import pytest
from build123d import Box, Cylinder, Pos

from cars3d.maps import outline, plate_map
from cars3d.plate import Item, Plate

SVG = "{http://www.w3.org/2000/svg}"
PLATE = Plate("trial_black", "black", (
    Item("long_left", Box(60, 5, 1)), Item("pin", Cylinder(3, 2), copies=2),
    Item("frame", Box(20, 20, 1) - Box(10, 10, 5))))


def test_an_outline_is_the_shadow_of_the_part():
    part = Pos(5, 0, 0) * Box(10, 4, 1) + Pos(5, 0, 2) * Box(4, 10, 3)
    assert outline(part).area == pytest.approx(10 * 4 + 4 * 6, rel=0.01)
    ring = outline(Box(20, 20, 1) - Box(10, 10, 5))
    assert ring.area == pytest.approx(300, rel=0.01)  # the hole stays open


def test_a_map_names_every_part_and_every_copy():
    root = ElementTree.fromstring(plate_map(PLATE))
    texts = ["".join(node.itertext()) for node in root.iter(SVG + "text")]
    names = [text for text in texts if "  " in text]
    assert {name.split("  ")[1] for name in names} == {"long left", "pin 1", "pin 2", "frame"}
    numbers = [name.split("  ")[0] for name in names]
    assert numbers == ["1", "2", "3", "4"]
    assert sorted(text for text in texts if "  " not in text) == numbers  # one on every part
    assert len(list(root.iter(SVG + "path"))) == 4


def test_everything_is_inside_the_picture():
    root = ElementTree.fromstring(plate_map(PLATE))
    _, _, width, height = (float(v) for v in root.get("viewBox").split())
    for node in root.iter(SVG + "path"):
        for ring in node.get("d").split("Z")[:-1]:
            for point in ring.replace("M", "").split("L"):
                x, y = (float(v) for v in point.split())
                assert 0 < x < width and 0 < y < height
    assert all(0 < float(node.get("y")) < height for node in root.iter(SVG + "text"))
