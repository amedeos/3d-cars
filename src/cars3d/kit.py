"""Everything to print for a car: the plates, in the order in which to print them."""

from .car import Car
from .plate import FINE, Item, Plate
from .shell import print_pose, supports


def plates(car: Car) -> list[Plate]:
    colour = car.body_colour
    return [
        Plate(f"body_{colour}", colour,
              (Item("body", print_pose(car), supports=supports(car)),), profile=FINE),
    ]
