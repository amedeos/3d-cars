"""Printer and process constants shared by every part (printed millimetres).

These sizes never scale with the car. The shape of a car is in real millimetres and goes
through `Car.mm()` (car.py).

Every flat horizontal face must sit on a layer boundary when the part lies in its print
position, and thin walls are a whole number of extrusion lines (see `lines()`).
"""

from math import ceil, pi
from pathlib import Path

# --- printer / process: Prusa MK4, 0.4 mm nozzle, PrusaSlicer "0.20mm STRUCTURAL" -----
BED = (250.0, 210.0, 220.0)  # Prusa MK4 print volume
LAYER = 0.2  # layer height, first layer included
LINE_W = 0.45  # extrusion width (perimeters and infill)
# centre distance of two touching lines, as PrusaSlicer computes it
LINE_SPACING = LINE_W - LAYER * (1 - pi / 4)
MIN_STROKE = 0.85 * LINE_W  # Arachne drops walls thinner than this (min_bead_width)
MIN_GAP = LINE_W  # narrower gaps and grooves close up


def lines(n: int) -> float:
    """Width of a wall made of n touching extrusion lines."""
    return (n - 1) * LINE_SPACING + LINE_W


def layers(n: int) -> float:
    """Height of n layers."""
    return round(n * LAYER, 6)


def layer_top(z: float) -> float:
    """Top (print_z) of the first layer that starts at or above height z."""
    return layers(max(ceil(z / LAYER - 1e-9), 0) + 1)


def snap_up(z: float) -> float:
    """Smallest layer boundary at or above z."""
    return layers(max(ceil(z / LAYER - 1e-9), 0))


def on_grid(z: float, layer: float = LAYER) -> bool:
    """z is a layer boundary (floating-point noise allowed)."""
    return abs(z - round(z / layer) * layer) < 1e-6


# --- raised colour bands (relief.py) -------------------------------------------------
BAND_T = layers(4)  # 0.8 mm, enough for a light colour over black

# --- output --------------------------------------------------------------------------
OUT = Path("out")
PLATE_GAP = 6.0  # between the parts on a plate (mm)
