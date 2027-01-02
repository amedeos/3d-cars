"""What goes on the bed: parts in their print pose, one plate per print job."""

from dataclasses import dataclass

from build123d import Part, Pos

from . import params as P
from .filaments import FILAMENTS
from .layout import pack, shadow

STRUCTURAL = "0.20mm STRUCTURAL @MK4IS 0.4"  # the layer grid of params.LAYER
FINE = "0.10mm FAST DETAIL @MK4IS 0.4"  # only for plates without colour changes
# layer height (mm) of each print profile; the first layer is 0.2 mm in both
PROFILES = {STRUCTURAL: P.LAYER, FINE: 0.1}

Box = tuple[float, float, float, float, float, float]  # x0, y0, z0, x1, y1, z1


@dataclass(frozen=True)
class Support:
    """An overhang that prints on support, with two boxes in the frame of the part."""

    name: str
    zone: Box  # support may be here, its foot on the bed included
    reach: Box  # support must get here: just under the overhang, and in no other zone's way

    def moved(self, dx: float, dy: float) -> "Support":
        def move(box: Box) -> Box:
            x0, y0, z0, x1, y1, z1 = box
            return x0 + dx, y0 + dy, z0, x1 + dx, y1 + dy, z1
        return Support(self.name, move(self.zone), move(self.reach))


@dataclass(frozen=True)
class Item:
    """A part in its print pose (z = 0 on the bed), printed `copies` times.

    `bridges` lists the print_z of its ceilings that must print as bridges. List every one:
    `slice` refuses any bridge over air in a part that lists none, but in a part that lists
    some it cannot tell a forgotten one from the others.

    `supports` lists the overhangs that need support. Leave it empty: only the owner allows an
    exception. Then PrusaSlicer builds supports on this plate, and `slice` wants them to reach
    every overhang of the list, and no need for support anywhere else.
    """

    name: str
    part: Part
    copies: int = 1
    bridges: tuple[float, ...] = ()
    supports: tuple[Support, ...] = ()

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
    `ironing` passes the hot nozzle once more over the top faces: for flat faces that show.
    `brim` is the width of the flat rim (mm) that holds thin, tall parts on the bed. It has to be
    cut off after the print.
    """

    name: str
    filament: str
    items: tuple[Item, ...]
    changes: tuple[tuple[float, str], ...] = ()
    profile: str = STRUCTURAL
    ironing: bool = False
    brim: float = 0.0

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
        if self.brim < 0:
            raise ValueError(f"plate {self.name}: a brim of {self.brim} mm")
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


@dataclass(frozen=True)
class Placed:
    """One object on the bed."""

    name: str
    part: Part
    supports: tuple[Support, ...]  # on the bed too


def placed(plate: Plate, gap: float = P.PLATE_GAP) -> list[Placed]:
    """Every copy on the bed, in the order of the plate, close together round the middle
    (layout.py), `gap` from brim to brim. Raises ValueError if they do not fit."""
    copies = [(name, item) for item in plate.items for name in item.labels()]
    boxes = [item.part.bounding_box() for _, item in copies]
    large = max(boxes, key=lambda bb: max(bb.size.X / P.BED[0], bb.size.Y / P.BED[1])).size
    rim = 2 * plate.brim
    if large.X + rim > P.BED[0] or large.Y + rim > P.BED[1]:
        raise ValueError(f"plate {plate.name} needs {large.X:.0f} x {large.Y:.0f} mm: the bed is "
                         f"{P.BED[0]:.0f} x {P.BED[1]:.0f} mm")
    if len(copies) == 1:
        moves = [(P.BED[0] / 2 - boxes[0].center().X, P.BED[1] / 2 - boxes[0].center().Y)]
    else:
        shapes = {id(item): shadow(item.part) for item in plate.items}
        shapes = [shapes[id(item)] for _, item in copies]
        layout = pack(shapes, gap + rim)
        if layout is None:
            raise ValueError(f"plate {plate.name}: its parts do not fit on the bed together, the "
                             f"bed is {P.BED[0]:.0f} x {P.BED[1]:.0f} mm")
        moves = [(there.bounds[0] - here.bounds[0], there.bounds[1] - here.bounds[1])
                 for here, there in zip(shapes, layout)]
    return [Placed(name, Pos(dx, dy, 0) * item.part, tuple(s.moved(dx, dy) for s in item.supports))
            for (name, item), (dx, dy) in zip(copies, moves)]
