"""A car: its real dimensions, the scale, and the frame that every module uses.

Frame (printed mm, after the scale): x runs from the nose (x = 0) to the tail, y from the
car's left side (y < 0) to its right side (y > 0), z up from the ground (z = 0). The car is
symmetric about y = 0.
"""

from dataclasses import dataclass

INCH = 25.4


@dataclass(frozen=True)
class Panel:
    """A window with its black frame: a thin part that lies on the skin (real mm).

    `outline` is drawn in a view: "from_side" (x, z of the right flank) or "from_top" (x, y; the
    right half, and the panel goes on across the centre line).
    """

    name: str
    view: str
    outline: tuple[tuple[float, float], ...]
    pair: bool = False  # one on each side
    lines: tuple[tuple[tuple[float, float], ...], ...] = ()  # grooves, such as the pillars
    layers: int = 3
    draft: float = 25.0  # degrees between its edges and the normal of the skin


@dataclass(frozen=True)
class Band:
    """A piece of black trim: a thin strip between a lower and an upper edge (real mm).

    Both edges are points (x, z) along the right side. `view` says what the strip follows: the
    flank ("from_side"), or the corner round the nose or the tail ("around_front",
    "around_rear"). There, x = 0 or x = length is the centre line, and without `pair` the strip
    goes on across it. An edge may lie under the body or in a wheel arch: the strip stops where
    the body does.
    """

    name: str
    view: str
    lower: tuple[tuple[float, float], ...]
    upper: tuple[tuple[float, float], ...]
    pair: bool = False
    layers: int = 2  # thin, to bend round a corner
    draft: float = 50.0  # of the upper edge: the lower flank leans outwards
    lines: tuple = ()
    standing: bool = False  # it prints on its lower edge, already curved (standing.py)
    brim: float = 0.0  # round its foot (printed mm): then the strip has a plate of its own


@dataclass(frozen=True)
class Lamp(Band):
    """A strip of black glass with windows, over a piece in another filament that shines through
    them. Both are thin and bend on their own.

    `lit` holds the windows as rectangles (s0, t0, s1, t1): s runs along the strip from 0 to 1, from the front
    to the rear of the right side, or from the left to the right across the car; t runs from the
    lower edge (0) to the upper one (1). The most important ones come first: on a small model,
    a window too close to one before it is left out.
    """

    colour: str = "white"
    light_layers: int = 4  # of the piece underneath: white needs them on a dark body
    lit: tuple[tuple[float, float, float, float], ...] = ()


@dataclass(frozen=True)
class Bar(Band):
    """A strip of black across the whole car that prints standing on its lower edge, already
    curved. So this edge must lie in a plane.

    `light` is the part of the height that shines, in the middle of the car: from its lower
    edge (0) to its upper one (1). None: the bar is plain black.
    """

    colour: str = "red"  # of the light
    light: tuple[float, float] | None = None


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

    outline: tuple[tuple[float, float], ...]  # the right half in the top view: x, y
    front: tuple[float, float]  # x, z of the upper face on the centre line
    rear: tuple[float, float]
    crown: tuple[float, float]  # y, and how much lower the face is there


@dataclass(frozen=True)
class Seam:
    """A narrow groove in the body: the gap round a door or a lid (real mm).

    `view` says what the points are: x and z of the right side ("from_side"), x and y seen from
    above ("from_top"), or y and z seen from behind ("from_rear"). A line that starts on the
    centre line (y = 0) goes on across it.
    """

    name: str
    view: str
    points: tuple[tuple[float, float], ...]
    side: str = "both"  # or "right": only there
    smooth: bool = True  # else straight from point to point, with sharp corners


@dataclass(frozen=True)
class Fin:
    """The aerial on the roof, on the centre line, in black (real mm)."""

    front: float  # x of its two ends
    rear: float
    width: float
    height: float  # over the roof


@dataclass(frozen=True)
class Mirror:
    """A door mirror on a flat arm (real mm). The right one; the left one is its mirror image."""

    window: str  # the name of the side window through which the arm goes
    glass: tuple[tuple[float, float], tuple[float, float]]  # x, y of its inner and outer end
    arm: float  # z of the middle of the arm
    # the housing, from the glass forwards: how far ahead of the glass; from where to where
    # along it, counted from its inner end; from which z to which
    sections: tuple[tuple[float, float, float, float, float], ...]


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
    windows: tuple[Panel, ...] = ()
    trim: tuple[Band, ...] = ()
    lamps: tuple[Lamp, ...] = ()
    bars: tuple[Bar, ...] = ()
    lip: Lip | None = None
    wing: Wing | None = None
    mirror: Mirror | None = None
    seams: tuple[Seam, ...] = ()
    fin: Fin | None = None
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
    def panels(self) -> tuple[Panel | Band, ...]:
        return self.windows + self.trim + self.lamps

    @property
    def folder(self) -> str:
        """The output folder: one per car and scale, so two scales never mix."""
        return f"{self.name}_{self.scale:g}"
