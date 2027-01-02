"""Check the plates with the PrusaSlicer CLI and make each one a project.

Run `cars3d export` first, then `cars3d slice`. For every plate of plan.json it:

1. slices a copy of the plate without print settings, so an earlier slice never mixes with
   the profiles, and reports the print time and the filament. A plate with settings per
   object (a save in the GUI) is refused: they could switch the checks off;
2. checks the G-code against the design (plan.json, not the 3MF it is checking): every M600
   at its height and in its colour, and every listed ceiling printed as a bridge, in each
   object;
3. slices again with automatic supports on: they must create nothing. The MK4 profiles only
   build supports inside enforcers, so a normal slice can never show a missing support. In
   a part that lists no bridges, a bridge over air counts as a missing support too. A plate
   whose design lists supports prints with them (SUPPORTS): they must reach every overhang of
   the list, and neither they nor the probe may put any outside the zones of the design;
4. if all is well, replaces the plate with a PrusaSlicer project of the same name: the plate
   plus the full print settings. A plate with a problem stays as it was.

Why a project: the PrusaSlicer GUI loads the colour changes of a 3MF only when it loads its
settings (a double click on a project, File > Open project). File > Import, or a 3MF without
settings, gives the geometry only. The CLI always applies them, so an OK here says nothing
about what the GUI shows.

The settings come from the "; key = value" block at the end of the G-code: the CLI cannot
export projects on a machine without a display. PrusaSlicer shows the layers before the
first M600 in the filament profile's colour, so the project gets the plate's start filament
as its filament colour, and the GUI marks the preset as modified: that is expected.

Set PRUSA_SLICER to the command if `prusa-slicer` is not on the PATH. The MK4 profiles must
be installed in PrusaSlicer, or pass --datadir in PRUSA_SLICER (see AGENTS.md).
"""

import os
import re
import shlex
import shutil
import subprocess
import tempfile
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

from .car import Car
from .export import M600_ENTRY, PLAN, PlanError, read_plan
from .filaments import FILAMENTS, MATERIAL
from .params import OUT
from .plate import Box, Support

PRINTER = "Original Prusa MK4 Input Shaper 0.4 nozzle"
CONFIG_ENTRY = "Metadata/Slic3r_PE.config"
MODEL_ENTRY = "3D/3dmodel.model"
OBJECT_SETTINGS = "Metadata/Slic3r_PE_model.config"  # only a save in the GUI writes it
PART = ".part"  # the project goes there, beside the plate, just before it takes its place
# --raft-first-layer-expansion 0: the profile widens the first layer of every support by
# 3 mm, and that pad can stay on the bed where the support itself was trimmed to nothing. A
# real support still prints its first layer.
AUTO_SUPPORT = ("--support-material", "--support-material-auto",
                "--raft-first-layer-expansion", "0")
# A plate whose design lists supports prints with these. Organic: on the body of the Ioniq 6 it
# needs 4 g, in a few thin branches that you reach from outside. Snug and grid need 5 and 13 g,
# and put towers inside the body as well. From the bed only: no scars elsewhere.
SUPPORTS = ("--support-material", "--support-material-auto", "--support-material-style",
            "organic", "--support-material-buildplate-only")
# every top face: on a rim, the black one between the raised spokes shows too
IRONING = ("--ironing", "--ironing-type", "top")
# round the foot of every part, on both sides of a thin wall. The gap lets it break off
BRIM = ("--brim-type", "outer_only", "--brim-separation", "0.1", "--brim-width")
SKIP_BRIDGES, SUPPORT_BRIDGES = "--dont-support-bridges", "--no-dont-support-bridges"
# a plate that cannot be sliced is a problem of that plate, and the others go on (zlib.error
# and EOFError come from a damaged 3MF, like BadZipFile)
SLICE_ERRORS = (RuntimeError, ValueError, OSError, zipfile.BadZipFile, zlib.error, EOFError)

Change = tuple[float, str]  # (print_z, '#RRGGBB'): an M600 and the colour that follows it


class SetupError(Exception):
    """PrusaSlicer cannot run at all: every plate would fail the same way."""


def prusaslicer_command() -> list[str]:
    try:
        cmd = shlex.split(os.environ.get("PRUSA_SLICER", ""))
    except ValueError as error:  # an unclosed quote
        raise SetupError(f"PRUSA_SLICER is not a valid command: {error}") from error
    if cmd:
        return cmd
    for name in ("prusa-slicer", "PrusaSlicer"):
        if shutil.which(name):
            return [name]
    raise SetupError("PrusaSlicer not found: install it or set PRUSA_SLICER")


def slice_plate(cmd: list[str], plate: Path, gcode: Path, profile: str | None,
                extra: tuple[str, ...] = ()) -> None:
    """Slice to plain-text G-code. profile: the print profile; None: the 3MF's settings."""
    args = [] if profile is None else ["--printer-profile", PRINTER, "--print-profile", profile,
                                       "--material-profile", MATERIAL]
    try:
        # utf-8: once OCP is loaded, the default encoding can be ASCII
        result = subprocess.run([*cmd, *args, *extra, "--no-binary-gcode", "--export-gcode",
                                 "-o", str(gcode), str(plate)], capture_output=True,
                                encoding="utf-8", errors="replace", check=False)
    except OSError as error:  # not found, a folder, not executable
        raise SetupError(f"cannot run PrusaSlicer ({shlex.join(cmd)}): "
                         f"{error.strerror or error}") from error
    if "Configuration wasn't found" in result.stdout + result.stderr:
        raise SetupError("PrusaSlicer has no configuration with the MK4 profiles: install "
                         "them (Configuration Wizard), or pass --datadir in PRUSA_SLICER")
    if result.returncode or not gcode.is_file():
        raise RuntimeError(f"slicing {plate.name} failed:\n{result.stdout}\n{result.stderr}")


def summary(gcode: Path) -> dict:
    """What the checks and the report need from a G-code file."""
    text = gcode.read_text(encoding="utf-8", errors="replace")

    def value(key: str) -> str:
        m = re.search(rf"^; {re.escape(key)} = (.*)$", text, re.MULTILINE)
        return m.group(1).strip() if m else "?"

    m600_z, z = [], None
    for line in text.splitlines():
        if line.startswith(";Z:"):
            z = round(float(line[3:]), 2)
        elif line.startswith("M600"):
            m600_z.append(z)
    return {
        "m600_z": m600_z,
        "bridges": layers_with(text, "Bridge infill"),
        "supports": layers_with(text, "Support material"),
        "support_points": support_points(text),
        "time": value("estimated printing time (normal mode)"),
        "filament_g": value("filament used [g]"),
        "printer": value("printer_settings_id"),
        "print": value("print_settings_id"),
        "colour": value("filament_colour"),
        "ironed": ";TYPE:Ironing" in text,
        # what the G-code prints, not only what its settings say
        "brim": float(value("brim_width")) if ";TYPE:Skirt/Brim" in text else 0.0,
    }


# an extruding move: G1/G2/G3 that moves in X or Y with a positive E (relative extrusion).
# A move with E alone is the unretraction after a travel, not a printed line.
EXTRUDES = re.compile(r"^G[123] (?=.*\b[XY]-?[\d.])(?=.*\bE(\d*\.?\d+))")
# M486 S<id> (an object's moves start; S-1: they end), maybe with A<name> on the same line
LABEL = re.compile(r'S(-?\d+)(?:\s+A"?(.*?)"?)?\s*')


def layers_with(text: str, wanted: str) -> dict[str, list[float]]:
    """Object name -> print_z of every layer in which it prints the role `wanted` (or one
    that starts with it: "Support material interface"). PrusaSlicer labels the objects for the firmware: `M486 S<id>` starts an object's moves, `M486 S-1`
    ends them, and `M486 A<name>` names the id (an id is not a copy number). The role
    carries over an object change without a new ;TYPE line. Every labelled object is a key,
    also one without this role. A G-code without labels gives one key, "plate"."""
    names: dict[int, str] = {}
    found: dict[int | None, list[float]] = {None: []}
    obj = z = role = None
    for line in text.splitlines():
        if line.startswith(";Z:"):
            z = round(float(line[3:]), 2)
        elif line.startswith(";TYPE:"):
            role = line[6:].strip()
        elif line.startswith("M486 "):
            rest = line.split(";", 1)[0][5:].strip()
            m, name = LABEL.fullmatch(rest), None
            if m:
                obj = int(m.group(1)) if int(m.group(1)) >= 0 else None
                if obj is not None:
                    found.setdefault(obj, [])
                name = m.group(2)
            elif rest.startswith("A"):
                name = rest[1:].strip().strip('"')
            if name and obj is not None:
                names[obj] = name
        elif role is not None and role.startswith(wanted) and z is not None:
            m = EXTRUDES.match(line)
            if m and float(m.group(1)) > 0 and z not in found[obj]:
                found[obj].append(z)
    outside = found.pop(None)
    if not found:
        return {"plate": outside}
    out: dict[str, list[float]] = {}
    for n, heights in found.items():
        name = names.get(n, f"object {n}")
        out[name if name not in out else f"{name} (M486 S{n})"] = heights
    return out


def bridge_issues(found: dict[str, list[float]], wanted: dict[str, list[float]]) -> list[str]:
    """What the G-code (`found`) gets wrong against the design (`wanted`), both object name
    -> print_z: objects that are missing or unknown, and listed ceilings that an object does
    not print as bridges."""
    if len(found) == len(wanted) == 1:  # PrusaSlicer names a lone object after the file
        found = dict(zip(wanted, found.values()))
    if set(found) != set(wanted):
        printed, designed = ", ".join(sorted(found)), ", ".join(sorted(wanted))
        return [f"the G-code prints {printed}; the design has {designed}"]
    issues = []
    for name, ceilings in sorted(wanted.items()):
        missing = [z for z in ceilings if z not in found[name]]
        if missing:
            issues.append(f"no bridge infill at Z {missing} in {name}")
    return issues


def support_issues(cmd: list[str], plain: Path, want: "Wanted", tmp: Path) -> list[str]:
    """Overhangs that need support, for each object. The first probe supports bridges too:
    an object that lists none must get no support at all. If an object needs support there
    but lists bridges, a second probe without them tells the bridges from the overhangs.
    On a plate whose design lists supports, one probe looks outside their zones."""
    gcode = tmp / "probe.gcode"
    if want.supports:
        listed = any(want.bridges.values())
        slice_plate(cmd, plain, gcode, want.profile,
                    (*AUTO_SUPPORT, SKIP_BRIDGES if listed else SUPPORT_BRIDGES))
        return ["probe: " + issue
                for issue in outside_issues(summary(gcode)["support_points"], want.supports)]

    def probe(bridges: str) -> dict[str, list[float]]:
        slice_plate(cmd, plain, gcode, want.profile, (*AUTO_SUPPORT, bridges))
        found = {name: z for name, z in summary(gcode)["supports"].items() if z}
        # PrusaSlicer names a lone object after the file
        return {next(iter(want.bridges)): z for z in found.values()} if (
            len(want.bridges) == 1) else found

    found = probe(SUPPORT_BRIDGES)
    issues = [f"{name} needs support, or has a bridge that the design does not list (support "
              f"up to Z {max(z):.2f})" for name, z in sorted(found.items())
              if not want.bridges.get(name)]
    if any(want.bridges.get(name) for name in found):
        issues += [f"{name} needs support (up to Z {max(z):.2f})"
                   for name, z in sorted(probe(SKIP_BRIDGES).items()) if want.bridges.get(name)]
    return issues


NUMBER = re.compile(r"([XYE])(-?\d*\.?\d+)")


def support_points(text: str) -> list[tuple[float, float, float]]:
    """x, y and print_z of every move that prints support."""
    points, role, z, x, y = [], "", 0.0, 0.0, 0.0
    for line in text.splitlines():
        if line.startswith(";Z:"):
            z = float(line[3:])
        elif line.startswith(";TYPE:"):
            role = line[6:]
        elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            to = {k: float(v) for k, v in NUMBER.findall(line.split(";", 1)[0])}
            new = to.get("X", x), to.get("Y", y)
            if role.startswith("Support") and to.get("E", 0) > 0 and new != (x, y):
                points.append((*new, z))
            x, y = new
    return points


Point = tuple[float, float, float]


def _within(p: Point, box: Box) -> bool:
    return all(a <= v <= b for a, v, b in zip(box[:3], p, box[3:]))


def outside_issues(points: list[Point], supports: list[Support]) -> list[str]:
    """Support outside the zones of the design."""
    outside = [p for p in points if not any(_within(p, s.zone) for s in supports)]
    if not outside:
        return []
    x, y, z = max(outside, key=lambda p: p[2])
    highest = f"Z {z:.2f} at X {x:.0f} Y {y:.0f}"
    return [f"{len(outside)} support moves outside the zones of the design, up to {highest}"]


def reach_issues(points: list[Point], supports: list[Support]) -> list[str]:
    """Overhangs of the design that no support reaches."""
    return [f"no support reaches the {s.name}" for s in supports
            if not any(_within(p, s.reach) for p in points)]


def config_from_gcode(gcode: Path) -> str:
    """The print settings that PrusaSlicer appends to every G-code file."""
    lines = gcode.read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        start = lines.index("; prusaslicer_config = begin")
        end = lines.index("; prusaslicer_config = end")
    except ValueError:
        raise ValueError(f"{gcode.name}: PrusaSlicer wrote no configuration block") from None
    header = lines[0] if lines[0].startswith("; generated by PrusaSlicer") else ""
    # we sliced to text only to read the file; MK4 users normally get binary G-code
    body = ["; binary_gcode = 1" if line.startswith("; binary_gcode =") else line
            for line in lines[start + 1:end] if line.startswith("; ")]
    return "\n".join([header, *body]) + "\n"


def stored_colour_changes(plate: Path) -> list[Change]:
    """The colour changes written into a 3MF."""
    with zipfile.ZipFile(plate) as z:
        if M600_ENTRY not in z.namelist():
            return []
        xml = z.read(M600_ENTRY).decode("utf-8")
    return [(float(z), c.upper())
            for z, c in re.findall(r'print_z="([\d.]+)"[^>]*?\scolor="([^"]*)"', xml)]


@dataclass(frozen=True)
class Wanted:
    """What the design wants from a plate (colours as '#RRGGBB'), from plan.json."""

    start: str
    changes: list[Change]
    bridges: dict[str, list[float]]  # object name -> print_z
    supports: list[Support]  # on the bed
    profile: str
    ironing: bool
    brim: float
    problems: list[str]  # of its parts, found by export


def plan_entry(plan: dict, name: str) -> Wanted:
    """Raises ValueError if plan.json does not say everything about the plate."""
    try:
        entry = plan[name]
        return Wanted(FILAMENTS[entry["start"]].upper(),
                      [(round(float(z), 2), FILAMENTS[c].upper()) for z, c in entry["changes"]],
                      {str(label): [round(float(z), 2) for z in heights]
                       for label, heights in entry["bridges"].items()},
                      [Support(str(s["name"]), tuple(map(float, s["zone"])),
                               tuple(map(float, s["reach"]))) for s in entry["supports"]],
                      str(entry["profile"]), bool(entry["ironing"]), float(entry["brim"]),
                      [str(p) for p in entry["problems"]])
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ValueError(f"no complete entry in {PLAN} ({type(error).__name__}: {error}): "
                         "export again") from error


def make_project(plate: Path, config: str | None, out: Path) -> None:
    """The plate with `config` as its print settings, or without any (None). Settings that
    are already in the plate go: a second entry with the same name would be ambiguous."""
    if out.exists() and out.samefile(plate):
        raise ValueError(f"make_project would overwrite {plate} while it reads it")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(plate) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            if item.filename == CONFIG_ENTRY:
                continue
            # a new entry, not a copy: item.extra may hold a ZIP64 field (lib3mf writes one)
            # with the sizes of the old file
            entry = zipfile.ZipInfo(item.filename, date_time=item.date_time)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = item.external_attr
            dst.writestr(entry, src.read(item))
        if config is not None:
            dst.writestr(CONFIG_ENTRY, config)


def replace_plate(project: Path, plate: Path) -> None:
    """Put the project in the plate's place in one step: a run that stops half-way, or a
    power cut, leaves the old plate or the whole project."""
    part = plate.with_name(plate.name + PART)
    try:
        with open(project, "rb") as src, open(part, "wb") as dst:
            shutil.copyfileobj(src, dst)
            dst.flush()
            os.fsync(dst.fileno())
        os.replace(part, plate)
    finally:
        part.unlink(missing_ok=True)


def check_plate(cmd: list[str], plate: Path, plan: dict,
                tmp: Path) -> tuple[dict, list[str], Path]:
    """Slice a plate and its project: the summary, the problems and the project (in tmp)."""
    want = plan_entry(plan, plate.stem)
    issues = list(want.problems)
    with zipfile.ZipFile(plate) as z:
        if OBJECT_SETTINGS in z.namelist():
            raise ValueError("saved from the PrusaSlicer GUI, with settings per object that "
                             "could switch the checks off: export it again")
    plain = tmp / "plates" / plate.name
    make_project(plate, None, plain)
    if (stored := stored_colour_changes(plain)) != want.changes:
        issues.append(f"the 3MF stores the colour changes {stored}, the design says "
                      f"{want.changes}")
    gcode = tmp / f"{plate.stem}.gcode"
    slice_plate(cmd, plain, gcode, want.profile,
                ("--filament-colour", want.start, *(SUPPORTS if want.supports else ()),
                 *(IRONING if want.ironing else ()),
                 *((*BRIM, f"{want.brim:g}") if want.brim else ())))
    info = summary(gcode)
    issues += support_issues(cmd, plain, want, tmp)
    # the project alone (no profile options) is what gets printed: the same checks again
    project = tmp / "projects" / plate.name
    make_project(plain, config_from_gcode(gcode), project)
    again = tmp / f"{plate.stem}.project.gcode"
    slice_plate(cmd, project, again, None)
    loaded = summary(again)
    heights = [z for z, _ in want.changes]
    for what, found in (("", info), ("project: ", loaded)):
        if found["m600_z"] != heights:
            issues.append(f"{what}expected M600 at {heights}, found {found['m600_z']}")
        issues += [what + i for i in bridge_issues(found["bridges"], want.bridges)]
        if found["ironed"] != want.ironing:
            issues.append(f"{what}{'irons' if found['ironed'] else 'does not iron'} the top faces")
        if found["brim"] != want.brim:
            issues.append(f"{what}a brim of {found['brim']:g} mm, the design wants {want.brim:g}")
        points = found["support_points"]
        issues += [what + i for i in (*outside_issues(points, want.supports),
                                      *reach_issues(points, want.supports))]
    for key in ("printer", "print"):
        if loaded[key] != info[key]:
            issues.append(f"the project does not carry the {key} settings")
    if loaded["colour"].upper() != want.start:
        issues.append(f"the project starts in {loaded['colour']}, the design in {want.start}")
    return info, issues, project


def slice_folder(car: Car, out: Path = OUT) -> int:
    """Check every plate of a car and make it a project: 0 if every plate is OK, else 1."""
    folder = out / car.folder / "3mf"
    try:
        plan = read_plan(folder / PLAN)
    except PlanError as error:
        print(f"{error}: run `cars3d export` again")
        return 1
    if not plan:
        print(f"no plates in {folder}: run `cars3d export` first")
        return 1
    problems, shown = 0, set()  # shown: PrusaSlicer's output, printed once
    try:
        cmd = prusaslicer_command()
        for name in sorted(plan):
            plate, details, info = folder / f"{name}.3mf", [], None
            # a folder for each plate: the G-code of one body takes 100 MB, and /tmp is small
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    info, issues, project = check_plate(cmd, plate, plan, Path(tmp))
                    if not issues:  # a project known to be wrong never replaces the plate
                        replace_plate(project, plate)
                except SLICE_ERRORS as error:
                    first, *details = str(error).strip().splitlines() or [type(error).__name__]
                    issues = [first]
            problems += bool(issues)
            numbers = f"{info['time']:>12s} {info['filament_g']:>7s} g  " if info else ""
            print(f"{name:44s} {numbers}{'; '.join(issues) or 'OK'}")
            text = "\n".join(f"    {line}" for line in details if line.strip())
            if text and text not in shown:
                shown.add(text)
                print(text)
    except SetupError as error:
        print(f"\n{error}\nslice stopped: the plates it did not reach stay as they were")
        return 1
    if problems:
        print(f"\n{problems} of {len(plan)} plates have problems and stay as they were")
    else:
        print(f"\nThe plates in {folder} are PrusaSlicer projects now: open them with a double "
              "click or File > Open project, not with File > Import, which drops the colour "
              "changes")
    return 1 if problems else 0
