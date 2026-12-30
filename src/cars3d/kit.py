"""Everything to print for a car: the plates, in the order in which to print them."""

from .car import Car
from .glass import pane
from .plate import FINE, Item, Plate
from .shell import print_pose, supports
from .spoiler import make_wing


def panes(car: Car) -> tuple[Item, ...]:
    """Every pane, and the wing: the face that shows is on top."""
    out = []
    for window in car.windows:
        if window.pair:
            out += [Item(f"{window.name}_left", pane(car, window)),
                    Item(f"{window.name}_right", pane(car, window, right=True))]
        else:
            out.append(Item(window.name, pane(car, window)))
    if car.wing:  # as thin and as smooth as the panes, and in the same black
        out.append(Item("wing", make_wing(car)))
    return tuple(out)


def plates(car: Car) -> list[Plate]:
    colour = car.body_colour
    return [
        Plate("glass_and_wing_black", "black", panes(car), ironing=True),
        Plate(f"body_{colour}", colour,
              (Item("body", print_pose(car), supports=supports(car)),), profile=FINE),
    ]
