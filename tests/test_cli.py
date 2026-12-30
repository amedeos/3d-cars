import pytest
from PIL import Image

from cars3d import main, render


def run(monkeypatch, tmp_path, *args):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as stop:
        main(list(args))
    return stop.value.code


def test_list_names_the_filament_to_buy(monkeypatch, tmp_path, capsys):
    assert run(monkeypatch, tmp_path, "list") == 0
    out = capsys.readouterr().out
    assert "1:24, 202 mm long" in out and "to buy: anthracite" in out


def test_export_and_render(monkeypatch, tmp_path):
    assert run(monkeypatch, tmp_path, "export") == 0
    monkeypatch.setattr(render, "VIEWS", {"front": {"size": (300, 160)}})
    assert run(monkeypatch, tmp_path, "render") == 0
    images = list((tmp_path / "out/ioniq6_24/render").glob("*.png"))
    assert images
    for path in images:
        with Image.open(path) as image:
            assert len(image.getcolors(1 << 24)) > 100  # not an empty picture


def test_slice_before_export(monkeypatch, tmp_path, capsys):
    assert run(monkeypatch, tmp_path, "slice") == 1
    assert "run `cars3d export` first" in capsys.readouterr().out


@pytest.mark.parametrize("args", [["fly"], [], ["list", "--scale", "0"], ["list", "--scale", "x"]])
def test_wrong_use(monkeypatch, tmp_path, args):
    assert run(monkeypatch, tmp_path, *args) == 2
