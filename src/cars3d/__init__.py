"""Parametric, 3D-printable scale models of real cars, printed in parts of their colours."""

import argparse
import sys


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cars3d", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for name, text in (
            ("list", "the plates, their filaments and the filaments still to buy"),
            ("export", "STL files and 3MF plates in out/<car>_<scale>; exit 1 on problems"),
            ("slice", "check the plates with the PrusaSlicer CLI and make them projects"),
            ("render", "PNG previews in out/<car>_<scale>/render")):
        sub = commands.add_parser(name, help=text, description=text)
        sub.add_argument("--scale", type=float, default=None, metavar="N",
                         help="scale 1:N (default 24)")
    return parser


def main(argv: list[str] | None = None) -> None:
    from dataclasses import replace

    from .ioniq6 import IONIQ6

    parser = _parser()
    args = parser.parse_args(argv)
    try:
        car = IONIQ6 if args.scale is None else replace(IONIQ6, scale=args.scale)
        sys.exit(_run(args.command, car))
    except ValueError as error:  # e.g. a part that does not fit the bed at this scale
        parser.exit(2, f"cars3d: {error}\n")


def _run(command: str, car) -> int:
    if command == "list":
        from . import bar, fin, mirror, seams, standing, wheels
        from .filaments import SHELF
        from .kit import plates
        from .panels import fits, lights

        print(f"{car.title}, 1:{car.scale:g}, {car.mm(car.length):.0f} mm long")
        used = []
        for plate in plates(car):
            colours = [plate.filament, *(c for _, c in plate.changes)]
            used += colours
            parts = ", ".join(i.name + (f" x{i.copies}" if i.copies > 1 else "")
                              for i in plate.items)
            print(f"{plate.name:40s} {' -> '.join(colours):20s} {parts}")
        missing = [p.name for p in car.panels if not fits(car, p)]
        missing += [strip.name for strip in car.bars if not bar.fits(car, strip)]
        missing += [seam.name for seam in car.seams if seam not in seams.used(car)]
        if car.fin and not fin.fits(car):
            missing.append("fin")
        if car.mirror and not mirror.fits(car):
            missing.append("door mirrors")
        if not wheels.fits(car):
            missing += ["wheels", "chassis"]
        if missing:
            print(f"left out, too small to print at 1:{car.scale:g}: {', '.join(missing)}")
        flat = [band.name for band in car.trim
                if band.standing and fits(car, band) and not standing.stands(car, band)]
        if flat:
            print(f"too low to stand at 1:{car.scale:g}, so they print flat and have to bend: "
                  f"{', '.join(flat)}")
        for lamp in car.lamps:
            if fits(car, lamp) and len(lights(car, lamp)) < len(lamp.lit):
                print(f"{lamp.name}: only {len(lights(car, lamp))} of its {len(lamp.lit)} lights "
                      f"can be printed at 1:{car.scale:g}")
        buy = sorted(set(used) - set(SHELF))
        print(f"to buy: {', '.join(buy) or 'nothing'}")
        return 0
    if command == "export":
        from .export import export_all

        return 1 if any(export_all(car).values()) else 0
    if command == "slice":
        from .slicer import slice_folder

        return slice_folder(car)
    from .render import images

    for path in images(car):
        print("wrote", path)
    return 0
