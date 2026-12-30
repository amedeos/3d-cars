"""A car: its real dimensions, the scale, and the frame that every module uses.

Frame (printed mm, after the scale): x runs from the nose (x = 0) to the tail, y from the
car's right side (y < 0) to its left side (y > 0), z up from the ground (z = 0). The car is
symmetric about y = 0.
"""

from dataclasses import dataclass

INCH = 25.4


@dataclass(frozen=True)
class Window:
    """A piece of glass with its black frame, drawn on the skin in one view (real mm)."""

    name: str
    view: str  # "from_side": points (x, z), one window on each side; "from_top": (x, y)
    outline: tuple[tuple[float, float], ...]  # "from_top": the left half, y >= 0
    lines: tuple[tuple[tuple[float, float], ...], ...] = ()  # grooves, such as the pillars

    @property
    def pair(self) -> bool:
        """The car has one on each side."""
        return self.view == "from_side"


@dataclass(frozen=True)
class Lip:
    """A ducktail: a lip at the end of the deck, in the colour of the body (real mm)."""

    # y, x, z of the trailing edge, from the centre line to where it is inside the body
    edge: tuple[tuple[float, float, float], ...]
    length: float  # from where it leaves the deck to the edge
    thickness: float  # of the edge


@dataclass(frozen=True)
class Wing:
    """A wing behind the rear window, in black (real mm). Its upper face is straight along
    the car, from `front` to `rear`, and curved across it."""

    outline: tuple[tuple[float, float], ...]  # the left half in the top view: x, y
    front: tuple[float, float]  # x, z of the upper face on the centre line
    rear: tuple[float, float]
    crown: tuple[float, float]  # y, and how much lower the face is there


@dataclass(frozen=True)
class Car:
    """The real dimensions (mm) of a car and the scale of the model."""

    name: str  # in file names
    title: str
    length: float
    width: float  # without the mirrors
    height: float
    wheelbase: float
    front_overhang: float
    rear_overhang: float
    front_track: float  # between the middles of the tyres
    rear_track: float
    clearance: float  # ground clearance
    tyre: tuple[float, float, float]  # width (mm), aspect (%), rim diameter (inches)
    body_colour: str  # a filament
    lines: tuple[tuple[float, ...], ...]  # the shape: one row per station (body.py)
    arches: tuple[tuple[float, float, float], ...]  # x, z, radius of each wheel arch
    windows: tuple[Window, ...] = ()
    lip: Lip | None = None
    wing: Wing | None = None
    scale: float = 24.0  # 24 means 1:24

    def __post_init__(self) -> None:
        if not self.scale > 0:  # also refuses nan
            raise ValueError(f"scale must be positive, not {self.scale}")
        total = self.front_overhang + self.wheelbase + self.rear_overhang
        if abs(total - self.length) > 1:
            raise ValueError(f"{self.name}: overhangs and wheelbase add up to {total} mm, "
                             f"not to the length {self.length} mm")

    def mm(self, real: float) -> float:
        """Real millimetres -> printed millimetres."""
        return real / self.scale

    @property
    def tyre_diameter(self) -> float:
        """Outer diameter of the tyre (real mm)."""
        width, aspect, rim = self.tyre
        return rim * INCH + 2 * width * aspect / 100

    @property
    def rim_diameter(self) -> float:
        """Nominal diameter of the rim (real mm)."""
        return self.tyre[2] * INCH

    @property
    def axles(self) -> tuple[float, float]:
        """x of the front and rear axle (real mm)."""
        return self.front_overhang, self.front_overhang + self.wheelbase

    @property
    def folder(self) -> str:
        """The output folder: one per car and scale, so two scales never mix."""
        return f"{self.name}_{self.scale:g}"
