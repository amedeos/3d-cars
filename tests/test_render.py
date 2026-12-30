import numpy as np
from build123d import Box, Pos
from PIL import Image

from cars3d import render


def picture(path, items, **view):
    render.render(items, path, size=(200, 160), **view)
    with Image.open(path) as image:
        return np.array(image.convert("RGB")).astype(int)


def test_the_nearest_part_hides_the_others(tmp_path):
    red, blue = (Pos(0, 0, 0) * Box(10, 10, 10), "red"), (Pos(0, 0, -20) * Box(8, 8, 8), "blue")
    for order in ([red, blue], [blue, red]):  # whatever comes first
        r, _, b = picture(tmp_path / "a.png", order, elev=89, azim=-90)[80, 100]
        assert r > 1.5 * b


def test_big_and_small_triangles_leave_no_holes(tmp_path, monkeypatch):
    whole = picture(tmp_path / "a.png", [(Box(40, 30, 10), "red")], elev=30, azim=20)
    monkeypatch.setattr(render, "BATCH", 1000)  # many small batches: the same picture
    assert (picture(tmp_path / "b.png", [(Box(40, 30, 10), "red")], elev=30, azim=20)
            == whole).all()
    row = whole[80]
    red = np.nonzero(row[:, 0] > row[:, 2] + 25)[0]
    assert len(red) > 100 and (np.diff(red) <= 3).all()  # at most an edge line between them
