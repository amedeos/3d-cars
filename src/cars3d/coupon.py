"""Small test prints.

The paint chip shows how the body filament looks, before you buy a whole spool: print it
from a 25 g sample and hold it against the car, in daylight. One half is flat. The other has
a ridge like the car's shoulder: it shows how the light and the layer lines fall on a round
surface.
"""

from functools import cache

from build123d import Box, Cylinder, Part, Pos, Rot

from . import params as P

CHIP = (45.0, 26.0, P.layers(7))  # mm
RIDGE_R = 14.0  # radius of the ridge (mm)
RIDGE_H = 6.0  # how high it stands on the chip (mm)


@cache
def paint_chip() -> Part:
    """A chip lying on the bed, with a round ridge along x on its right half."""
    w, d, t = CHIP
    chip = Pos(0, 0, t / 2) * Box(w, d, t)
    ridge = Pos(w / 4, 0, t + RIDGE_H - RIDGE_R) * Rot(0, 90, 0) * Cylinder(RIDGE_R, w / 2)
    return chip + (ridge & Pos(0, 0, t + RIDGE_H / 2 - 0.05) * Box(w, d, RIDGE_H + 0.1))
