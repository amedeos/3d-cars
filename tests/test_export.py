import json
import re
import zipfile

import numpy as np
import pytest
import trimesh
from build123d import Box, Part, Pos

from cars3d import export, kit, shell
from cars3d.filaments import FILAMENTS
from cars3d.ioniq6 import IONIQ6
from cars3d.plate import Item, Plate, placed
from cars3d.skin import Skin
from cars3d.slicer import stored_colour_changes

CUBE = Pos(0, 0, 2) * Box(10, 10, 4)


@pytest.fixture
def small_kit(monkeypatch):
    """Two plates of cubes instead of the car."""
    def use(*plates):
        monkeypatch.setattr(export, "plates", lambda car: list(plates))
    use(Plate("one", "black", (Item("cube", CUBE, copies=2, bridges=(2.0,)),),
              changes=((1.0, "red"),)),
        Plate("two", "white", (Item("cube", CUBE), Item("brick", Pos(0, 0, 1) * Box(8, 4, 2)))))
    return use


KIT = [item for plate in kit.plates(IONIQ6) for item in plate.items]


@pytest.mark.parametrize("item", KIT, ids=[item.name for item in KIT])
def test_every_part_of_the_kit_is_printable(item):
    assert export.check(item.part) == []
    assert export.mesh_problems(item.part) == []


def _stl(path):
    mesh = trimesh.load(path)
    return mesh.vertices, mesh.faces


def _3mf(path):
    with zipfile.ZipFile(path) as file:
        text = file.read("3D/3dmodel.model").decode("utf-8")
    vertices = re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', text)
    triangles = re.findall(r'<triangle v1="([^"]+)" v2="([^"]+)" v3="([^"]+)"', text)
    return np.array(vertices, float), np.array(triangles, int)


@pytest.mark.parametrize("kind", ["stl", "3mf"])
def test_the_files_follow_the_curve_of_the_roof(tmp_path, kind):
    # the roof is nearly flat, so an error of 0.1 mm moves the step of a layer by millimetres.
    # The first printed body was up to 0.3 mm off, and its steps were crooked polygons
    path, part = tmp_path / f"body.{kind}", shell.print_pose(IONIQ6)
    if kind == "stl":
        export.write_stl(part, path)
        vertices, triangles = _stl(path)
    else:
        plate = Plate("body", "anthracite", (Item("body", part),))
        export.write_3mf(path, plate, placed(plate))
        vertices, triangles = _3mf(path)
    vertices = vertices - vertices.min(axis=0) * [1, 1, 0]  # a plate lies round its middle
    half = np.ptp(vertices[:, 1]) / 2
    middles = vertices[triangles].mean(axis=1) - [0, half, 0]
    x, y, z = middles.T
    # between the windscreen and the fin there is nothing but the skin
    roof = middles[(x > 90) & (x < 125) & (abs(y) < 15) & (z > 50)]
    assert len(roof) > 20
    skin, lift = Skin(IONIQ6), shell.floor(IONIQ6)
    wrong = [skin.from_top(a, b)[2] - lift - c for a, b, c in roof]
    assert np.abs(wrong).max() < 0.02


def test_check_names_the_problem():
    assert "not on the bed" in export.check(Box(1, 1, 1))[0]
    assert "larger than the bed" in export.check(Pos(0, 0, 1) * Box(300, 1, 2))[0]
    assert "2 separate bodies" in export.check(Part() + [CUBE, Pos(20, 0, 0) * CUBE])[0]


def test_export_writes_parts_plates_and_plan(tmp_path, small_kit):
    report = export.export_all(IONIQ6, tmp_path)
    folder = tmp_path / "ioniq6_24"
    assert report == {"cube": [], "brick": []}
    assert sorted(p.name for p in (folder / "stl").iterdir()) == ["brick.stl", "cube.stl"]
    assert json.loads((folder / "3mf/plan.json").read_text(encoding="utf-8"))["one"] == {
        "start": "black", "changes": [[1.0, "red"]],
        "bridges": {"cube 1": [2.0], "cube 2": [2.0]}, "supports": [],
        "profile": "0.20mm STRUCTURAL @MK4IS 0.4", "ironing": False, "brim": 0.0,
        "problems": []}
    assert stored_colour_changes(folder / "3mf/one.3mf") == [(1.0, FILAMENTS["red"].upper())]
    assert stored_colour_changes(folder / "3mf/two.3mf") == []


def test_the_plan_records_the_parts_that_failed(tmp_path, small_kit):
    small_kit(Plate("one", "black", (Item("sunk", Box(9, 9, 9)), Item("cube", CUBE))))
    assert export.export_all(IONIQ6, tmp_path)["sunk"]
    problems = export.read_plan(tmp_path / "ioniq6_24/3mf/plan.json")["one"]["problems"]
    assert problems == ["sunk: not on the bed (zmin=-4.500)"]


@pytest.mark.parametrize("second, message", [
    (Plate("one", "red", (Item("other", CUBE),)), "two plates"),
    (Plate("two", "red", (Item("cube", Pos(0, 0, 1) * Box(1, 1, 2)),)), "the name cube"),
])
def test_names_that_would_overwrite_each_other_stop_the_export(tmp_path, small_kit, second,
                                                               message):
    small_kit(Plate("one", "black", (Item("cube", CUBE),)), second)
    with pytest.raises(ValueError, match=message):
        export.export_all(IONIQ6, tmp_path)
    assert not list(tmp_path.iterdir())


def test_the_colour_changes_name_the_bed_where_prusaslicer_reads_it(tmp_path, small_kit):
    export.export_all(IONIQ6, tmp_path)
    with zipfile.ZipFile(tmp_path / "ioniq6_24/3mf/one.3mf") as z:
        xml = z.read(export.M600_ENTRY).decode()
    assert '<custom_gcodes_per_print_z bed_idx="0">' in xml
    assert xml.count("<code ") == 1 and xml.count("<mode ") == 1


def test_a_new_export_removes_the_plates_the_kit_dropped_and_nothing_else(tmp_path, small_kit):
    export.export_all(IONIQ6, tmp_path)
    folder = tmp_path / "ioniq6_24/3mf"
    (folder / "my own copy.3mf").write_text("mine")
    small_kit(Plate("one", "black", (Item("cube", CUBE),)))
    export.export_all(IONIQ6, tmp_path)
    assert sorted(p.name for p in folder.iterdir()) == ["my own copy.3mf", "one.3mf", "plan.json"]


def test_a_broken_plan_does_not_stop_the_export(tmp_path, small_kit, capsys):
    folder = tmp_path / "ioniq6_24/3mf"
    folder.mkdir(parents=True)
    (folder / "plan.json").write_text("{half")
    export.export_all(IONIQ6, tmp_path)
    assert "written again" in capsys.readouterr().out
    assert set(export.read_plan(folder / "plan.json")) == {"one", "two"}


def test_an_export_that_stops_half_way_leaves_no_plan(tmp_path, small_kit, monkeypatch):
    export.export_all(IONIQ6, tmp_path)

    def broken(*args):
        raise RuntimeError("3mf mesh is invalid")
    monkeypatch.setattr(export, "write_3mf", broken)
    with pytest.raises(RuntimeError):
        export.export_all(IONIQ6, tmp_path)
    assert not (tmp_path / "ioniq6_24/3mf/plan.json").exists()


def test_nothing_is_written_if_a_plate_does_not_fit(tmp_path, small_kit):
    small_kit(Plate("one", "black", (Item("long", Pos(0, 0, 1) * Box(260, 4, 2)),)))
    with pytest.raises(ValueError, match="bed"):
        export.export_all(IONIQ6, tmp_path)
    assert not list(tmp_path.iterdir())
