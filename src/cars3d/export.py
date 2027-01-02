"""Export the plates of a car into out/<car>_<scale>/.

- stl/: one STL per part, already in its print pose.
- 3mf/: one 3MF per plate, centred on the Prusa MK4 bed, with names, colours and the colour
  changes (M600) as PrusaSlicer metadata. It has no print settings yet, and the PrusaSlicer
  GUI then drops the colour changes: `cars3d slice` turns each plate into a project.
- 3mf/plan.json: what the design wants from each plate (start filament, colour changes,
  the bridges of each object, the supports, print profile), and the problems of
  its parts. slicer.py checks the real G-code against it, not against the 3MF.
"""

import json
import tempfile
import zipfile
from pathlib import Path

import trimesh
from build123d import Color, Mesher, Part, Pos, export_stl

from . import params as P
from .car import Car
from .filaments import FILAMENTS
from .kit import plates
from .plate import Placed, Plate, placed

# How far the triangles may be from the real surface. build123d reads the first number as a share
# of the size of a face, not as millimetres: with 0.01 the roof of the printed body was up to
# 0.3 mm off, and its steps were crooked polygons. With 0.0002 it is about 0.01 mm.
STL_TOLERANCE = (0.0002, 0.1)  # linear (share of the size), angular (rad)
PLAN = "plan.json"
M600_ENTRY = "Metadata/Prusa_Slicer_custom_gcode_per_print_z.xml"


def check(part: Part) -> list[str]:
    """Problems with the CAD solid itself (empty list = fine)."""
    problems = []
    bb = part.bounding_box()
    if not part.is_valid:
        problems.append("invalid solid")
    if abs(bb.min.Z) > 1e-3:
        problems.append(f"not on the bed (zmin={bb.min.Z:.3f})")
    if any(size > bed for size, bed in zip(bb.size, P.BED)):
        problems.append(f"larger than the bed ({bb.size.X:.0f} x {bb.size.Y:.0f} x "
                        f"{bb.size.Z:.0f} mm)")
    if len(part.solids()) != 1:
        problems.append(f"{len(part.solids())} separate bodies")
    return problems


def write_stl(part: Part, path: Path) -> list[str]:
    """Write the STL and check the mesh that a slicer will actually load."""
    export_stl(part, path, tolerance=STL_TOLERANCE[0], angular_tolerance=STL_TOLERANCE[1])
    return [] if trimesh.load(path).is_watertight else ["mesh not watertight"]


def mesh_problems(part: Part) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        return write_stl(part, Path(tmp) / "part.stl")


def m600_metadata(changes) -> str:
    """PrusaSlicer's colour-change list, as stored inside its 3MF files."""
    # PrusaSlicer 2.9 keeps the colour changes per bed: it reads the bed from the bed_idx of
    # this element and ignores it on <code> and <mode>
    codes = "".join(
        f'<code print_z="{z:.2f}" type="0" extruder="1" '
        f'color="{FILAMENTS[c]}" extra="" gcode="M600"/>\n' for z, c in changes)
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<custom_gcodes_per_print_z bed_idx="0">\n'
            f'{codes}<mode value="SingleExtruder"/>\n'
            '</custom_gcodes_per_print_z>\n')


def write_3mf(path: Path, plate: Plate, objects: list[Placed]) -> None:
    mesher = Mesher()
    for item in objects:
        part = item.part.moved(Pos())  # a copy: the cached parts must not be changed
        part.label, part.color = item.name, Color(FILAMENTS[plate.filament])
        mesher.add_shape(part, linear_deflection=STL_TOLERANCE[0],
                         angular_deflection=STL_TOLERANCE[1])
    mesher.write(str(path))
    if plate.changes:
        with zipfile.ZipFile(path, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr(M600_ENTRY, m600_metadata(plate.changes))


def plan(layout: list[tuple[Plate, list[Placed]]], report: dict[str, list[str]],
         ) -> dict[str, dict]:
    """plate name -> what the design wants from its G-code, and what the checks of its
    parts found: slice never makes a project of a part that failed (JSON friendly)."""
    return {p.name: {"start": p.filament,
                     "changes": [[round(z, 2), c] for z, c in p.changes],
                     "bridges": {label: [round(z, 2) for z in item.bridges]
                                 for item in p.items for label in item.labels()},
                     "supports": [{"name": s.name, "zone": [round(v, 2) for v in s.zone],
                                   "reach": [round(v, 2) for v in s.reach]}
                                  for o in objects for s in o.supports],
                     "profile": p.profile, "ironing": p.ironing, "brim": p.brim,
                     "problems": [f"{item.name}: {problem}" for item in p.items
                                  for problem in report[item.name]]}
            for p, objects in layout}


def _unique_parts(kit: list[Plate]) -> dict[str, Part]:
    """part name -> part. The files are named after the plates and the parts, so two plates,
    or two different parts, with one name would overwrite each other."""
    names = [p.name for p in kit]
    if len(set(names)) < len(names):
        raise ValueError("two plates of the kit have the same name")
    parts: dict[str, Part] = {}
    for item in (item for p in kit for item in p.items):
        if parts.setdefault(item.name, item.part) is not item.part:
            raise ValueError(f"two different parts have the name {item.name}")
    return parts


class PlanError(ValueError):
    """plan.json cannot be read, or holds no plan of plates."""


def read_plan(path: Path) -> dict:
    """plan.json ({} if there is none)."""
    if not path.is_file():
        return {}
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:  # ValueError: not JSON, or not UTF-8
        raise PlanError(f"cannot read {path} ({error})") from error
    if not isinstance(content, dict):
        raise PlanError(f"{path} is not a plan written by export")
    return content


def _remove_outdated(folder: Path, names: set[str]) -> None:
    """Remove the plates that an earlier export wrote and this one no longer makes (the old
    plan.json names them; any other file stays): `slice` would still print them."""
    try:
        old = read_plan(folder / PLAN)
    except PlanError as error:
        print(f"{error}: written again")
        return
    for name in sorted(set(old) - names):
        path = folder / f"{name}.3mf"
        if path.is_file():
            path.unlink()
            print(f"removed {path}: the kit no longer has this plate")


def export_all(car: Car, out: Path = P.OUT) -> dict[str, list[str]]:
    """Write every part and plate; return the problems of every part."""
    kit = plates(car)
    parts = _unique_parts(kit)
    layout = {p.name: placed(p) for p in kit}  # a plate that does not fit stops here
    folder = out / car.folder
    stl_dir, mf_dir = folder / "stl", folder / "3mf"
    stl_dir.mkdir(parents=True, exist_ok=True)
    mf_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, list[str]] = {}
    for name, part in parts.items():
        report[name] = check(part) + write_stl(part, stl_dir / f"{name}.stl")
        print(f"{name:28s} {part.volume / 1000:6.1f} cm3  {'; '.join(report[name]) or 'OK'}")
    _remove_outdated(mf_dir, set(layout))
    # the new plan comes last: if this run stops half-way there is no plan, and slice cannot
    # check new plates against an old one
    (mf_dir / PLAN).unlink(missing_ok=True)
    for p in kit:
        write_3mf(mf_dir / f"{p.name}.3mf", p, layout[p.name])
        note = ", ".join(f"Z {z:.2f} -> {c}" for z, c in p.changes)
        print(f"{p.name + '.3mf':48s} {f'M600 at {note}' if note else 'no colour change'}")
    (mf_dir / PLAN).write_text(json.dumps(plan([(p, layout[p.name]) for p in kit], report), indent=1, sort_keys=True) + "\n",
                               encoding="utf-8")
    if any(report.values()):
        print("\nSome parts failed their checks (see above): `cars3d slice` refuses their plates")
    else:
        print("\nNow run `cars3d slice`: it checks the plates and turns them into "
              "PrusaSlicer projects, which keep their colour changes in the GUI")
    return report
