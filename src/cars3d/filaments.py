"""The filaments and the PrusaSlicer material profile: Prusament PETG only.

The hex values are close to the real filaments, not measured. They colour the 3MF objects,
the M600 entries and the renders.
"""

FILAMENTS = {
    # the owner has these
    "black": "#1c1a1e",
    "white": "#ece8dc",
    "red": "#c62127",
    "gold": "#e8b10e",
    "green": "#3e9b35",
    "orange": "#f07318",
    "violet": "#5e4a9c",
    "grey": "#7b7c80",
    "blue": "#1f6fd1",
    # to buy, for the body in Nocturne Gray Metallic. No Prusament PETG is a metallic dark
    # grey: compare the paint chip (coupon.py) with the real car before printing the body
    "anthracite": "#45474b",
}
SHELF = ("black", "white", "red", "gold", "green", "orange", "violet", "grey", "blue")

# PrusaSlicer filament profile for the Prusa MK4 Input Shaper printer profile
MATERIAL = "Prusament PETG @PGIS"


def rgb(name: str) -> tuple[float, float, float]:
    """The colour of a filament as (r, g, b) in 0..1."""
    h = FILAMENTS[name].lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
