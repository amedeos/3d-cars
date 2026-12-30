"""Everything to print for a car: the plates, in the order in which to print them."""

from .car import Car
from .plate import Item, Plate
from .shell import print_pose, support_zones


def plates(car: Car) -> list[Plate]:
    colour = car.body_colour
    return [
        Plate(f"body_{colour}", colour,
              (Item("body", print_pose(car), supports=support_zones(car)),)),
    ]
