"""Hyundai Ioniq 6, model year 2023 (before the facelift), as the owner ordered it.

Sources: Hyundai's EU press kit of January 2023 (length, width, height, wheelbase,
overhangs) and Hyundai Australia's Specification Guide of 2023 (tracks with 20-inch wheels,
clearance, tyres). The facelift (model years 2026 and 2027) is 70 to 80 mm longer: never
take numbers from its documents.
"""

from .car import Car

IONIQ6 = Car(
    name="ioniq6",
    title="Hyundai Ioniq 6 (2023), Nocturne Gray Metallic",
    length=4855,
    width=1880,
    height=1495,
    wheelbase=2950,
    front_overhang=850,
    rear_overhang=1055,
    front_track=1630,
    rear_track=1639,
    clearance=141,
    tyre=(245, 40, 20),
    body_colour="anthracite",
)
