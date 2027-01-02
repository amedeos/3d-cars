from pathlib import Path
from xml.etree import ElementTree

import pytest
from build123d import Box, Cylinder
from shapely import Polygon, box

from cars3d import kit
from cars3d.ioniq6 import IONIQ6
from cars3d.maps import NUMBER, plate_map
from cars3d.plate import Item, Plate

SVG = "{http://www.w3.org/2000/svg}"
PLATE = Plate("trial_black", "black", (
    Item("long_left", Box(60, 5, 1)), Item("pin", Cylinder(3, 2), copies=2),
    Item("frame", Box(20, 20, 1) - Box(10, 10, 5))))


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


@pytest.fixture(scope="module")
def maps() -> dict[str, ElementTree.Element]:
    """The map of every plate of the car, with a block for the slow body."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(kit, "print_pose", lambda car: Box(202, 78, 54))
        patch.setattr(kit, "supports", lambda car: ())
        return {plate.name: ElementTree.fromstring(plate_map(plate)) for plate in kit.plates(IONIQ6)}


def words(root: ElementTree.Element) -> list[str]:
    return ["".join(node.itertext()) for node in root.iter(SVG + "text")]


def test_the_maps_of_the_readme_show_the_plates(maps):
    # after a change of the layout: `cars3d render`, and copy them to docs/ again
    shown = sorted((Path(__file__).parents[1] / "docs").glob("map_*.svg"))
    assert len(shown) == 5
    for path in shown:
        old, new = ElementTree.parse(path).getroot(), maps[path.stem.removeprefix("map_")]
        assert words(old) == words(new), path.name
        size = [[float(v) for v in root.get("viewBox").split()] for root in (old, new)]
        assert size[0] == pytest.approx(size[1], abs=0.5), path.name


def test_no_number_lies_on_another_one_or_on_a_part(maps):
    for name, root in maps.items():
        parts = [Polygon([tuple(float(v) for v in point.split())
                          for point in node.get("d").split("Z")[0].replace("M", "").split("L")])
                 for node in root.iter(SVG + "path")]
        numbers = []
        for node in root.iter(SVG + "text"):
            if node.get("text-anchor") == "middle":
                x, y, half = float(node.get("x")), float(node.get("y")), 1.2 * len(node.text)
                numbers.append(box(x - half, y - 0.7 * NUMBER, x + half, y))
        assert len(numbers) == len(parts)
        for k, number in enumerate(numbers):
            others = [*numbers[:k], *numbers[k + 1:], *parts[:k], *parts[k + 1:]]
            assert not any(number.intersects(other) for other in others), (name, k + 1)
