"""Everything to print for a car: the plates, in the order in which to print them."""

from .car import Car, Panel
from .panels import pane
from .plate import FINE, Item, Plate
from .shell import print_pose, supports
from .spoiler import make_wing


def _panes(car: Car, panels: tuple[Panel, ...]) -> list[Item]:
    """The panels, the face that shows on top."""
    out = []
    for panel in panels:
        if panel.pair:
            out += [Item(f"{panel.name}_left", pane(car, panel)),
                    Item(f"{panel.name}_right", pane(car, panel, right=True))]
        else:
            out.append(Item(panel.name, pane(car, panel)))
    return out


def plates(car: Car) -> list[Plate]:
    colour = car.body_colour
    glass = _panes(car, car.windows)
    if car.wing:  # as thin and as smooth as the windows, and in the same black
        glass.append(Item("wing", make_wing(car)))
    return [
        Plate("glass_and_wing_black", "black", tuple(glass), ironing=True),
        Plate("trim_black", "black", tuple(_panes(car, car.trim)), ironing=True),
        Plate(f"body_{colour}", colour,
              (Item("body", print_pose(car), supports=supports(car)),), profile=FINE),
    ]
