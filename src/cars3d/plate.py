"""What goes on the bed: parts in their print pose, one plate per print job."""

from dataclasses import dataclass

from build123d import Part, Pos

from . import params as P
from .filaments import FILAMENTS

STRUCTURAL = "0.20mm STRUCTURAL @MK4IS 0.4"  # the layer grid of params.LAYER
FINE = "0.10mm FAST DETAIL @MK4IS 0.4"  # only for plates without colour changes
# layer height (mm) of each print profile; the first layer is 0.2 mm in both
PROFILES = {STRUCTURAL: P.LAYER, FINE: 0.1}


@dataclass(frozen=True)
class Item:
    """A part in its print pose (z = 0 on the bed), printed `copies` times.

    `bridges` lists the print_z of its ceilings that must print as bridges. List every one:
    on a plate that lists none, `slice` refuses any bridge over air, but on a plate that
    lists some it cannot tell a forgotten one from the others.
    """

    name: str
    part: Part
    copies: int = 1
    bridges: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        if self.copies < 1:
            raise ValueError(f"{self.name}: at least one copy, not {self.copies}")

    def labels(self) -> list[str]:
        """The object name of every copy."""
        if self.copies == 1:
            return [self.name]
        return [f"{self.name} {k + 1}" for k in range(self.copies)]


@dataclass(frozen=True)
class Plate:
    """One print job: it starts in one filament; every change is an M600.

    A change is (print_z, filament): the M600 comes before the layer whose top is print_z.
    """

    name: str
    filament: str
    items: tuple[Item, ...]
    changes: tuple[tuple[float, str], ...] = ()
    profile: str = STRUCTURAL

    def __post_init__(self) -> None:
        if not self.items:
            raise ValueError(f"plate {self.name} has no parts")
        labels = [label for item in self.items for label in item.labels()]
        if len(set(labels)) < len(labels):
            raise ValueError(f"plate {self.name}: two parts have the same name")
        unknown = sorted({self.filament, *(c for _, c in self.changes)} - set(FILAMENTS))
        if unknown:
            raise ValueError(f"plate {self.name}: unknown filament {', '.join(unknown)}")
        if self.profile not in PROFILES:
            raise ValueError(f"plate {self.name}: unknown print profile {self.profile!r}")
        heights = [z for z, _ in self.changes]
        if heights != sorted(set(heights)):
            raise ValueError(f"plate {self.name}: the colour changes must go up")
        if self.changes and self.profile != STRUCTURAL:
            raise ValueError(f"plate {self.name}: colour changes need the {P.LAYER} mm grid")
        layer = PROFILES[self.profile]
        if not all(P.on_grid(z, layer) for z in (*heights, *self.bridges())):
            raise ValueError(f"plate {self.name}: a colour change or a bridge is off the "
                             f"{layer} mm layer grid")

    def bridges(self) -> list[float]:
        """Every bridge height of the plate."""
        return sorted({z for item in self.items for z in item.bridges})


def placed(plate: Plate, gap: float = P.PLATE_GAP) -> list[tuple[str, Part]]:
    """(object name, part on the bed) for every copy: rows of parts, the deepest first,
    centred on the bed. Raises ValueError if they do not fit."""
    copies = []
    for item in plate.items:
        size = item.part.bounding_box().size
        for name in item.labels():
            copies.append((name, item.part, size.X, size.Y))
    copies.sort(key=lambda c: -c[3])  # stable: copies of one part stay together
    rows: list[list] = []
    for c in copies:
        if rows and sum(d[2] + gap for d in rows[-1]) + c[2] <= P.BED[0]:
            rows[-1].append(c)
        else:
            rows.append([c])
    widths = [sum(c[2] for c in row) + gap * (len(row) - 1) for row in rows]
    depths = [row[0][3] for row in rows]
    total = sum(depths) + gap * (len(rows) - 1)
    if max(widths) > P.BED[0] or total > P.BED[1]:
        raise ValueError(f"plate {plate.name} needs {max(widths):.0f} x {total:.0f} mm: the "
                         f"bed is {P.BED[0]:.0f} x {P.BED[1]:.0f} mm")
    out, y = [], (P.BED[1] + total) / 2  # the first row at the back
    for row, width, depth in zip(rows, widths, depths):
        x = (P.BED[0] - width) / 2
        for name, part, w, d in row:
            bb = part.bounding_box()
            out.append((name, Pos(x - bb.min.X, y - (depth + d) / 2 - bb.min.Y, 0) * part))
            x += w + gap
        y -= depth + gap
    return out
