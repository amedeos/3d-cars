# 3d-cars: printable scale models of real cars 🚗

Parametric scale models of real cars, printed as separate parts in their real colours and then assembled. Everything is written in Python with [build123d](https://github.com/gumyr/build123d), for a Prusa MK4 with one extruder and Prusament PETG.

The first car is a **Hyundai Ioniq 6, model year 2023, in Nocturne Gray Metallic, at 1:24** (202 mm long).

**Status: work in progress.** The body, the windows, the spoilers, the black trim, the wheels, the lamps, the door mirrors, the gaps round the doors and the aerial are there. The last checks come next, and they may still change the body. Do not print it yet.

## Requirements and commands

[uv](https://docs.astral.sh/uv/) and Python 3.14 (3.13 also works). PrusaSlicer 2.9 is optional, for `cars3d slice`.

```sh
uv sync
uv run cars3d list      # the plates, their filaments and what to buy
uv run cars3d export    # STL files and 3MF plates in out/ioniq6_24
uv run cars3d slice     # optional: checks the plates and turns them into PrusaSlicer projects
uv run cars3d render    # PNG previews
```

Open the plates in `out/ioniq6_24/3mf/` after `slice`, with a double click or **File > Open project**. **File > Import** drops the colour changes.

## Print this first: the fit gauge

`fit_gauge_black` takes 20 minutes and 5 g of black **Prusament PETG**. It tells you two clearances, which depend on your printer and your filament. It has four columns, marked with 1 to 4 dots, and a short piece of axle.

- **The holes in the base** are the hubs of the wheels, with 0.05, 0.10, 0.15 and 0.20 mm of play on each side. Push the axle in, end first. Take the column where it goes in by hand with some force and does not fall out.
- **The holes in the wall** are the bearings, with 0.10, 0.15, 0.20 and 0.30 mm. Take the first column in which the axle turns freely.

Write the two values into `HUB_CLR` in `src/cars3d/wheels.py` and `BEARING_CLR` in `src/cars3d/chassis.py`. The model uses 0.10 and 0.20 mm.

## The wheels and the chassis

`running_gear_black` holds the chassis, two axles and four tyres (1 h 32 min, 37 g). `rims_black_grey` holds the four rims: black, with one change to grey for the spokes (47 min, 9 g).

1. Glue each rim into a tyre from behind, until its flange stops.
2. Push the axles through the bearings of the chassis.
3. Push a wheel onto each end, as far as it goes. They sit tight; use a drop of glue if they come off.
4. Put the body over the chassis. The keys beside the front axle find their slots. Try it dry, and glue it only at the very end.

## The body

`body_anthracite` is one hollow part in **Prusament PETG Anthracite Grey**, 202 x 78 x 54 mm. No Prusament PETG is a metallic dark grey: this is the closest to Nocturne Gray Metallic. It prints standing on its sills, in about 8 hours with 120 g (PrusaSlicer 2.9.8 estimate). It uses the finer **0.10mm FAST DETAIL** profile: the hood and the roof are nearly flat, and at 0.20 mm every layer shows there as a step.

It is the only part with **supports**: about 4 g, in the four wheel arches and under the edge at the nose and at the tail. The project that `slice` writes has them already set: organic, from the bed only. Let the part cool down, then break the branches off by hand from outside; pliers help in the arches.

## The windows and the wing

`glass_and_wing_black` holds five thin plates in black **Prusament PETG**: the windscreen, the rear window, the two side windows with their pillars, and the wing behind the rear window. It takes 1 h 20 min and 5 g.

The plates print flat, 0.6 mm thick (the wing 0.8 mm), with the outer face on top. The nozzle passes over that face once more (**ironing**) to make it smooth and even; without it the plate takes 12 minutes, but the lines of the last layer show. Clean the nozzle before you start: when PETG is ironed, some of it can stick there. The side on the bed gets the glue, so the textured sheet is right for it.

Each pane bends into its pocket in the body. Try it dry first, with the smooth, wider face outwards. Then put a thin line of glue on the floor of the pocket, press the pane in from the middle to the edges, and hold it for a minute. In the names of the parts, left and right are those of the driver. The two side panes are not the same: the thin tip points to the rear, and the small bevel on the edges faces the car.

The wing goes on the step behind the rear window, with its straighter long edge towards the window. It reaches over the step on every side, most of all at the rear.

## The black trim

`trim_black` holds the black trim in **Prusament PETG**. Seven strips are only 0.4 mm thick: two sills, the grille, two side vents, the front lip and the cladding of the rear bumper. The eighth part, the sensor bar across the nose, prints standing, already curved. The black glass of the two headlights is on this plate too (see below). It takes 32 minutes and 1 g.

The thin strips print flat, with the smooth face on top, and go into their pockets like the windows, but stand out by 0.2 mm, like the trim of the real car. The front lip and the rear cladding bend round the corners of the car: glue the middle first, let it hold, and then work towards the ends. Strips of masking tape hold the ends until the glue is dry. The sensor bar needs no bending: slide it in from the front, dry first, and then glue it.

## The lamps

**The light bar across the tail** (`tail_light_black_red`) prints standing on its lower edge, already curved like the tail: nothing to bend. The plate changes colour twice, black, red and black again, and takes 2 minutes. Slide the bar in from behind, dry first. It must go in without force and stand out by 0.2 mm. Then put a thin line of glue on the floor of the pocket and push it in again.

**Each headlight** is two flat pieces:

1. A small white piece from `headlight_white`, a plate of 2 minutes. Glue it into the deep part of the pocket, the smooth face outwards.
2. The black glass with eight small windows, from `trim_black`. Glue it over the white piece, which then shows through the windows.

The two sides are not the same. On the glass, the long, thin tip points to the rear, along the fender. Try each piece dry first: they are thin, and bend by hand.

## The door mirrors

Each mirror has three parts that plug together:

1. **The arm,** a small flat part from `glass_and_wing_black`, the same for both sides (turn it over for the other one). Glue the side window into its pocket first. Then push the longer tongue (5 mm) through the slot of the window into the hole behind it, until the shoulders of the arm lie against the window. Seen from above, the arm steps towards the front of the car on its way out: if it steps to the rear, turn it over.
2. **The housing** from `mirrors_anthracite`. Push it onto the short tongue. The flat side looks to the rear.
3. **The glass,** a small black plate from `glass_and_wing_black`. Glue it onto the flat side of the housing, the smooth face outwards.

Try all of it dry first. A drop of glue in each hole is enough.

## The aerial

The small black fin from `trim_black` stands in the shallow pocket at the rear of the roof, the high end to the rear. Glue it last, because it is easy to knock off.

## License and trademarks

This repository is under **CC BY-SA 4.0** (see `LICENSE`).

This is a private, unofficial project. It is not made, approved or supported by Hyundai. Hyundai and IONIQ are trademarks of Hyundai Motor Company, and the models carry no Hyundai logo.
