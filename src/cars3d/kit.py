"""Everything to print for a car: the plates, in the order in which to print them."""

from build123d import Plane

from . import bar, fin, mirror, standing
from . import params as P
from .car import Car, Panel
from .chassis import gauge_axle, make_chassis, make_gauge
from .panels import backing, lights, pane, used
from .plate import FINE, Item, Plate
from .shell import print_pose, supports
from .spoiler import make_wing
from .wheels import colour_change, hole_depth, make_axle, make_rim, make_tyre
from .wheels import fits as wheels_fit


def _panes(car: Car, panels: tuple[Panel, ...]) -> list[Item]:
    """The panels: flat, the face that shows on top, or standing (standing.py)."""
    out = []
    for panel in panels:
        make = standing.make_strip if standing.stands(car, panel) else pane
        if panel.pair:
            out += [Item(f"{panel.name}_right", make(car, panel)),
                    Item(f"{panel.name}_left", make(car, panel, left=True))]
        else:
            out.append(Item(panel.name, make(car, panel)))
    return out


def _running_gear(car: Car) -> list[Plate]:
    """The fit gauge first: it decides how the rest is printed."""
    # the hole for the axle ends under a flat ceiling, 4 mm wide
    rim = Item("rim", make_rim(car), copies=4, bridges=(P.layer_top(hole_depth(car)),))
    return [
        Plate("fit_gauge_black", "black",
              (Item("fit_gauge", make_gauge()), Item("fit_gauge_axle", gauge_axle(car)))),
        Plate("running_gear_black", "black",
              (Item("chassis", make_chassis(car)), Item("tyre", make_tyre(car), copies=4),
               Item("axle", make_axle(car), copies=2))),
        Plate("rims_black_grey", "black", (rim,), changes=(colour_change(car),), ironing=True),
    ]


def plates(car: Car) -> list[Plate]:
    colour = car.body_colour
    thin_parts = [panel for panel in used(car) if panel not in car.windows]
    tall = [band for band in thin_parts if standing.stands(car, band) and band.brim]
    glass, trim = (_panes(car, tuple(group)) for group in (
        car.windows, [band for band in thin_parts if band not in tall]))
    if car.wing:  # as thin and as smooth as the windows, and in the same black
        glass.append(Item("wing", make_wing(car)))
    mirrors = []
    if mirror.fits(car):  # the arm is the same on both sides, turned over
        plate = mirror.make_glass(car)
        glass += [Item("mirror_arm", mirror.make_arm(car), copies=2),
                  Item("mirror_glass_right", plate),
                  Item("mirror_glass_left", plate.mirror(Plane.YZ))]
        housing = mirror.make_housing(car)
        mirrors = [Plate(f"mirrors_{colour}", colour,
                         (Item("mirror_right", housing),
                          Item("mirror_left", housing.mirror(Plane.YZ))), profile=FINE)]
    lamps = [Plate(f"{lamp.name}_{lamp.colour}", lamp.colour,
                   tuple(_panes(car, (backing(car, lamp),))), profile=FINE)
             for lamp in car.lamps if lamp in used(car) and lights(car, lamp)]
    for strip in bar.used(car):
        item = Item(strip.name, bar.make_bar(car, strip))
        if strip.light:
            lamps.append(Plate(f"{strip.name}_black_{strip.colour}", "black", (item,),
                               changes=bar.changes(car, strip)))
        else:
            trim.append(item)
    if fin.fits(car):
        trim.append(Item("fin", fin.make_fin(car)))
    thin = []
    if glass:
        thin.append(Plate("glass_and_wing_black", "black", tuple(glass), ironing=True))
    if trim:  # not ironed: that left threads on the strips, and PETG in the small windows
        thin.append(Plate("trim_black", "black", tuple(trim), profile=FINE))
    if tall:  # thin walls that would fall over without a brim
        thin.append(Plate("trim_with_brim_black", "black", tuple(_panes(car, tuple(tall))),
                          profile=FINE, brim=max(band.brim for band in tall)))
    gear = _running_gear(car) if wheels_fit(car) else []
    return [
        *gear,
        *thin,
        *lamps,
        *mirrors,
        Plate(f"body_{colour}", colour,
              (Item("body", print_pose(car), supports=supports(car)),), profile=FINE),
    ]
