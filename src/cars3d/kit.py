"""Everything to print for a car: the plates, in the order in which to print them."""

from .car import Car
from .coupon import paint_chip
from .plate import Item, Plate


def plates(car: Car) -> list[Plate]:
    colour = car.body_colour
    return [
        Plate(f"test_paint_chip_{colour}", colour, (Item("paint_chip", paint_chip()),)),
    ]
