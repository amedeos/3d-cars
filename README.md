# 3d-cars: printable scale models of real cars 🚗

Parametric scale models of real cars, printed as separate parts in their real colours and then assembled. Everything is written in Python with [build123d](https://github.com/gumyr/build123d), for a Prusa MK4 with one extruder and Prusament PETG.

The first car is a **Hyundai Ioniq 6, model year 2023, in Nocturne Gray Metallic, at 1:24** (202 mm long).

**Status: work in progress.** The body, the windows, the spoilers, the black trim, the wheels and the lamps are there. The mirrors and small details come next, and they will change the body. Do not print it yet.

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

Each pane bends into its pocket in the body. Try it dry first, with the smooth, wider face outwards. Then put a thin line of glue on the floor of the pocket, press the pane in from the middle to the edges, and hold it for a minute. The side panes are not the same: the thin tip points to the rear, and the small bevel on the edges faces the car.

The wing goes on the step behind the rear window, with its straighter long edge towards the window. It reaches over the step on every side, most of all at the rear.

## The black trim

`trim_black` holds eight strips in black **Prusament PETG**, only 0.4 mm thick: two sills, the sensor bar across the nose, the grille, two side vents, the front lip and the cladding of the rear bumper. It takes 30 minutes and 1 g.

They print flat, with the smooth face on top, and go into their pockets like the windows, but stand out by 0.2 mm, like the trim of the real car. The sensor bar, the front lip and the rear cladding bend round the corners of the car: glue the middle first, let it hold, and then work towards the ends. If a strip springs back, warm it for a few seconds with a hair dryer.

## The lamps

`headlight_black_white` holds both headlights, and `tail_light_black_red` the light bar across the tail. Each takes 3 minutes and less than 1 g, with one colour change: black glass first, then the lights. They go into their pockets like the black trim.

The two headlights are not the same: the long, thin tip points to the rear, along the fender.

**Warm all three lamps before you bend them.** Their lights make them twice to three times as thick as the trim, and they lie on corners with a radius of 5 to 10 mm. Hold a lamp in hot water (80 to 90 °C) for a few seconds, or in front of a hair dryer. Bend it with the lights outwards: a headlight on the car itself, in its pocket, the tail light over a pen. Let it cool down in shape, and only then glue it. If one breaks, print it again: a plate takes 3 minutes.

## License and trademarks

This repository is under **CC BY-SA 4.0** (see `LICENSE`).

This is a private, unofficial project. It is not made, approved or supported by Hyundai. Hyundai and IONIQ are trademarks of Hyundai Motor Company, and the models carry no Hyundai logo.
