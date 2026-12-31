import pytest
from build123d import Box, Pos
from PIL import Image

from cars3d import export, figures, kit, main, render
from cars3d.ioniq6 import IONIQ6
from cars3d.plate import Item, Plate


def run(monkeypatch, tmp_path, *args):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as stop:
        main(list(args))
    return stop.value.code


def test_list_names_the_filament_to_buy(monkeypatch, tmp_path, capsys):
    assert run(monkeypatch, tmp_path, "list") == 0
    out = capsys.readouterr().out
    assert "1:24, 202 mm long" in out and "to buy: nothing" in out


def test_export_and_render(monkeypatch, tmp_path):
    # the parts have their own tests: here two small plates and a box for a car are enough
    box = Pos(0, 0, 2) * Box(30, 12, 4)
    small = [Plate("one", "black", (Item("a", box),)), Plate("two", "grey", (Item("b", box),))]
    monkeypatch.setattr(kit, "plates", lambda car: small)
    monkeypatch.setattr(export, "plates", lambda car: small)
    monkeypatch.setattr(render, "car_items", lambda car: [(box, "anthracite")])
    monkeypatch.setattr(render, "VIEWS", {"front": {"size": (300, 160)}})
    monkeypatch.setattr(figures, "complete", lambda car: False)  # they need the whole car
    assert run(monkeypatch, tmp_path, "export") == 0
    assert run(monkeypatch, tmp_path, "render") == 0
    images = sorted(path.name for path in (tmp_path / "out/ioniq6_24/render").glob("*.png"))
    assert images == ["car_front.png", "plate_one.png", "plate_two.png"]
    for name in images:
        with Image.open(tmp_path / "out/ioniq6_24/render" / name) as image:
            assert len(image.getcolors(1 << 24)) > 100  # not an empty picture


def test_the_views_show_the_whole_car():
    items = render.car_items(IONIQ6)
    pairs = sum(1 + panel.pair for panel in IONIQ6.panels)
    # the body, the chassis, the wing and the panels; two axles; and of each wheel the tyre, the
    # black and the grey part of its rim. A lamp is two parts: the glass and the white under it.
    # The light bar is three: glass, light, glass; the sensor bar is one.
    # A mirror is three: housing, arm, glass. And the fin
    lights = sum(1 + lamp.pair for lamp in IONIQ6.lamps)
    assert len(items) == 3 + pairs + lights + 3 + 1 + 2 * 3 + 1 + 2 + 4 * 3
    assert all(part.volume > 1 for part, _ in items)


def test_slice_before_export(monkeypatch, tmp_path, capsys):
    assert run(monkeypatch, tmp_path, "slice") == 1
    assert "run `cars3d export` first" in capsys.readouterr().out


@pytest.mark.parametrize("args", [["fly"], [], ["list", "--scale", "0"], ["list", "--scale", "x"]])
def test_wrong_use(monkeypatch, tmp_path, args):
    assert run(monkeypatch, tmp_path, *args) == 2
