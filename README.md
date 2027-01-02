# 3d-cars: printable scale models of real cars 🚗

Parametric scale models of real cars, printed as separate parts in their real colours and then assembled. Everything is written in Python with [build123d](https://github.com/gumyr/build123d), for a Prusa MK4 with one extruder and Prusament PETG.

The first car is a **Hyundai Ioniq 6, model year 2023, in Nocturne Gray Metallic, at 1:24** (202 mm long).

![The model from the front](docs/car_front.png)

![The model from the rear](docs/car_rear.png)

**Status:** the model is complete and every plate passes the checks in PrusaSlicer. **The first print is under way** (see [below](#the-first-print)). Print the fit gauge first, and then one plate at a time, in the order of the table. The front, the rear and the lids come from three-quarter photos, and will be compared with the real car at the beginning of 2027.

## Requirements and commands

[uv](https://docs.astral.sh/uv/) and Python 3.14 (3.13 also works). PrusaSlicer 2.9 is optional, for `cars3d slice`.

```sh
uv sync
uv run cars3d list      # the plates, their filaments and what to buy
uv run cars3d export    # STL files and 3MF plates in out/ioniq6_24
uv run cars3d slice     # optional: checks the plates and turns them into PrusaSlicer projects
uv run cars3d render    # PNG previews, and a map of every plate with the names of its parts
```

Open the plates in `out/ioniq6_24/3mf/` after `slice`, with a double click or **File > Open project**. **File > Import** drops the colour changes.

## The plates, in the order to print them

All in **Prusament PETG**, on the textured sheet. Times and weights are estimates of PrusaSlicer 2.9.8 for the Prusa MK4 Input Shaper: 13 hours and 180 g together.

| | Plate | Filament | Time | Weight | What it holds |
|---|---|---|---|---|---|
| 1 | `fit_gauge_black` | black | 20 min | 5 g | the gauge for the two clearances |
| 2 | `running_gear_black` | black | 1 h 32 min | 37 g | the chassis, two axles, four tyres |
| 3 | `rims_black_grey` | black, then grey | 47 min | 9 g | four rims |
| 4 | `glass_and_wing_black` | black | 1 h 24 min | 5 g | the windows, the wing, the arms and the glasses of the mirrors |
| 5 | `trim_black` | black | 7 min | 0.8 g | the sills, the grille, the front lip, the sensor bar, the glass of the headlights, the aerial |
| 6 | `trim_with_brim_black` | black | 18 min | 1.1 g | the rear cladding and the side vents |
| 7 | `headlight_white` | white | 1 min | 0.1 g | the white pieces of the headlights |
| 8 | `tail_light_black_red` | black, red, black | 2 min | 0.3 g | the light bar across the tail |
| 9 | `mirrors_anthracite` | Anthracite Grey | 8 min | 0.5 g | the housings of the mirrors |
| 10 | `body_anthracite` | Anthracite Grey | 8 h 29 min | 120 g | the body |

- **Ironing:** on plates 3 and 4 the nozzle passes over the top faces once more, to make them smooth. Clean the nozzle before you start: when PETG is ironed, some of it can stick there.
- **Supports:** only the body has them, about 4 g, in the wheel arches and under the edge at the nose and at the tail. The project that `slice` writes has them already set: organic, from the bed only.
- **Brim:** plate 6 prints thin walls, one line wide and up to 13 mm high. A brim of 4 mm holds them on the sheet, and the project has it already set. Plate 5 has the same walls, but only 3 mm high, and needs none: wash the sheet before you print it.
- **Layers:** plates 5, 6, 7, 9 and 10 use the finer **0.10mm FAST DETAIL** profile. The hood and the roof of the body are nearly flat, and at 0.20 mm every layer shows there as a step. The trim came out cleaner with fine layers and no ironing than ironed (see the photos below).
- **The colour of the body:** no Prusament PETG is a metallic dark grey. Anthracite Grey is the closest to Nocturne Gray Metallic.

Many of the small parts look alike. Take them off the sheet one by one, with these maps beside you. **Left and right are those of the driver.**

![Map of the plate with the windows](docs/map_glass_and_wing_black.svg)

![Map of the plate with the trim](docs/map_trim_black.svg)

![Map of the plate with the rear cladding and the side vents](docs/map_trim_with_brim_black.svg)

![Map of the plate with the white pieces of the headlights](docs/map_headlight_white.svg)

![Map of the plate with the housings of the mirrors](docs/map_mirrors_anthracite.svg)

## Print this first: the fit gauge

`fit_gauge_black` takes 20 minutes and 5 g of black **Prusament PETG**. It tells you two clearances, which depend on your printer and your filament. It has four columns, marked with 1 to 4 dots, and a short piece of axle.

- **The holes in the base** are the hubs of the wheels, with 0.05, 0.10, 0.15 and 0.20 mm of play on each side. Push the axle in, end first. Take the column where it goes in by hand with some force and does not fall out.
- **The holes in the wall** are the bearings, with 0.10, 0.15, 0.20 and 0.30 mm. Take the first column in which the axle turns freely.

Write the two values into `HUB_CLR` in `src/cars3d/wheels.py` and `BEARING_CLR` in `src/cars3d/chassis.py`, and run `export` and `slice` again. The door mirrors follow the bearings. The model uses 0.15 mm for both: that is what the first gauge gave, column 3 for the hubs and column 2 for the bearings. Your printer may give other values.

## The first print

Printed on a Prusa MK4 in Prusament PETG, since 31 December 2026.

![The fit gauge and its piece of axle](docs/photos/fit_gauge.jpg)

The fit gauge gave 0.15 mm for the hubs (column 3) and for the bearings (column 2).

![The chassis, two axles and four tyres on the print sheet](docs/photos/running_gear.jpg)

The running gear: the chassis, two axles and four tyres, as they came off the printer. The axle turns freely in its bearings.

![The four rims on the print sheet, black with light grey spokes](docs/photos/rims.jpg)

The rims, as they came off the printer and **before cleaning**: black, and then grey after one colour change. The spokes are in Urban Grey here, which is lighter than the grey of the table. The thin threads between them are stringing, which is common with PETG. They must come off before the assembly (see [step 6](#6-the-wheels-and-the-chassis)); the next photo shows the rims after cleaning.

![The chassis with its axles and four wheels](docs/photos/wheels.jpg)

The wheels on the chassis, put together without glue: the rims hold in the tyres, and the wheels on the axles.

![The windows, the wing and the small parts of the mirrors, with a blob on the windscreen](docs/photos/glass_before.jpg)

The windows, the wing, and the arms and glasses of the mirrors, as they came off the printer and **before cleaning**. This plate is ironed, and PETG sticks to the hot nozzle: it left a blob on the edge of the windscreen, just where the ironing ends, and thin threads on the faces.

![The same parts without the blob](docs/photos/glass_after.jpg)

The same parts after some cleaning: the blob is gone, and so are most of the threads.

![The black trim, the glass of the headlights, the sensor bar and the aerial on the print sheet](docs/photos/trim_before.jpg)

The black trim with the glass of the headlights, the curved sensor bar and the small aerial. This is the first try, **ironed** and before cleaning: there are threads on the wide strip, and the small windows of the headlights are not clean.

![The same plate without ironing](docs/photos/trim_fine.jpg)

The same plate **without ironing and with 0.10 mm layers**, straight from the printer. The fine diagonal lines of the top layer show, but the windows of the headlights are clear, and the threads are gone from the strip. The plate `trim_black` prints this way now.

![The rear cladding, the front lip and the grille on the print sheet, standing in a brim](docs/photos/trim_standing.jpg)

The rear cladding, the front lip and the grille, **standing and already curved**: walls of one line, 0.45 mm thick, in a brim. Flat, as in the two photos before, they did not want to stay in their pockets round the corners of the car. These drop into place.

![The front lip and the grille on the print sheet, without a brim](docs/photos/grille_and_lip.jpg)

The front lip and the grille once more, without the brim: they are low enough to hold on the sheet alone, and there is nothing to cut off.

![The curved light bar, black with a red line](docs/photos/tail_light.jpg)

The light bar of the tail: black, red and black again, with two colour changes. It prints standing and already curved, so nothing has to bend.

![The two housings of the door mirrors in Anthracite Grey](docs/photos/mirrors.jpg)

The housings of the door mirrors in Anthracite Grey, **before cleaning**: each is about 11 mm long. So close up, you can see the 0.10 mm layers on the faces that are nearly flat, and a few thin threads.

![The two white pieces of the headlights on the print sheet](docs/photos/headlight_white.jpg)

The white pieces that lie under the glass of the headlights, as they came off the printer. Each is about 11 mm long. They print with 0.10 mm layers and without ironing, like the trim.

![The body on the printer, with its roof still open](docs/photos/body_printing.jpg)

The body after about eight hours, at 49 mm of 54. The roof is still open, so you can see the infill and the hollow inside. The organic supports stand in the wheel arches, and under the edges at the nose and at the tail.

![The finished body on the print sheet, with its supports](docs/photos/body_supports.jpg)

The finished body from the right, **before the supports come off**. The steps on its roof are crooked polygons, because the triangles in the file of this print were too large. This is corrected: with the files of today, the steps follow the curve of the roof. They do not go away, because the roof is nearly flat.

![The body from below, without its supports](docs/photos/body_below.jpg)

The same body from below, without its supports and **before the last cleaning**; the nose is on the right. The edges at the nose and at the tail stay rough where the supports touched them, but they are under the car.

## Assembly

The figures show the parts of each step apart from the car. A red line leads from every part to its place. Where they show only the left part of a pair, the right one goes in the same way, as a mirror image.

You need a superglue gel, tweezers and some masking tape. Three rules:

- **Try every part dry before you glue it.** Nothing needs heat, and only the windows and the glass of the headlights have to bend. If a part does not go in, look for a rest of support or a thread of plastic first.
- **Use little glue,** on the floor of the pocket and not on the part. Superglue can leave a white haze on black parts.
- **The smooth face looks outwards** on every flat part, black or white. The rough one, from the textured sheet, is the one with the glue. **The tyres are the other way round:** their rough side looks outwards, because it looks like rubber.

### 1. The body

![Where the supports of the body stand](docs/step_supports.png)

Let it cool down, and break the branches of the supports off by hand from outside. They stand in the four arches, and under the edge at the nose and at the tail. They are organic supports: a thin tree in every arch, a second row about 1 cm further in in the two rear arches, and low rows of twigs under the two edges. **Do not forget the second row:** it stands where the rear axle and the rear wheels go, and it is hard to see from outside. Look from below. In the figure they are orange; on the print they have the colour of the body. Pliers help in the arches. The last photo [above](#the-first-print) shows the body after this step. Then scrape the rests off the inner edge of the two rear arches, where the wheels turn, and pull the threads out of the two slots for the front axle.

### 2. The windows and the wing

![The windows and the wing apart from the body](docs/step_windows.png)

1. Bend the two **side edges** of the windscreen and of the rear window first, between your fingers and a little at a time, the smooth face outwards. In the middle these windows are nearly flat, but in the last 5 mm on each side the windscreen turns by about 35°. You cannot bend it that much in the pocket. Flat, it looks a little too wide: that is right.
2. Put in the windscreen, the rear window, `side_window_left` and `side_window_right`. Press each one in from the middle to the edges, hold the corners down with masking tape, and leave it until the glue is dry. On the side windows, the slot for the mirror is in front, and the thin tip points to the rear. The small bevel on the edges faces the car.
3. Glue the wing onto the step behind the rear window, with its straighter long edge towards the window. It reaches over the step on every side, most of all at the rear.

### 3. The trim

![The trim of the nose and a sill apart from the body](docs/step_trim.png)

The sensor bar, the grille, the side vents, the front lip and the rear cladding have their shape already: nothing has to bend. The edge that stood on the print sheet is always **the lower one**. It feels a little rough, and the upper one leans outwards a little.

1. Cut the **brim** off the rear cladding and the side vents: run a sharp knife along the foot of the wall, on both sides, and break the brim off in short pieces. Hold the part by its brim, and do not pull at the thin wall.
2. Slide the **sensor bar** into the nose from the front.
3. Glue in the **grille** and the two **side vents**, each vent on its own side.
4. Slide the **front lip** onto the nose from the front, and the **rear cladding** onto the tail from behind. Glue the middle first, and then the ends beside the wheels. Masking tape holds them until the glue is dry.
5. Glue in the two **sills**. They are flat, and each has its own side.

In the middle, the front lip hangs 1.1 mm under the body, and the rear cladding almost 3 mm. This is on purpose: they need a level edge to stand on the print sheet, and they hide the edge of the body that was rough from the supports.

All of them stand out of the body by 0.2 mm, like the trim of the real car.

### 4. The lamps

![The light bar and the rear cladding apart from the tail](docs/step_tail.png)

![The white piece and the black glass of a headlight, in the order in which they go in](docs/step_headlight.png)

1. Slide the **light bar** into the tail from behind. It has its shape already, and must go in without force. Then take it out, put a thin line of glue on the floor of the pocket, and push it in again.
2. Glue a **white piece** into the deep part of the pocket of each headlight, on the left and on the right. The two pieces are mirror images of each other: the map tells which one belongs on the left and which one on the right.
3. Glue the **black glass** of the headlight over it. It is flat and only 0.4 mm thick: bend it a little between your fingers first, like the windscreen. The long, thin tip points to the rear, along the fender. The white shows through the eight small windows.

### 5. The door mirrors

![The arm, the housing and the glass of a mirror, in the order in which they plug together](docs/step_mirror.png)

Do this on both sides. The figure shows the left mirror.

1. Push the longer tongue (5 mm) of an **arm** through the slot of the side window into the hole behind it, until the shoulders of the arm lie against the window. Seen from above, the arm steps towards the front of the car on its way out: if it steps to the rear, turn it over. The arms are the same for both sides.
2. Push the **housing** onto the short tongue. Its flat side looks to the rear. The two housings are mirror images too, and the wrong one also goes onto the arm, but upside down. Check before you glue: the hole is nearer to the lower edge of the housing.
3. Glue the small black **glass** onto that side.

A drop of glue in each hole is enough.

### 6. The wheels and the chassis

![An axle, a rim and a tyre apart from the chassis](docs/step_wheels.png)

1. Clean the stringing off the rims: pull the threads between the spokes out with tweezers, brush the face with a stiff toothbrush, and make sure that the hole for the axle is free.
2. Push each rim into a tyre from behind, until its flange stops. The rough side of the tyre looks outwards, with the spokes, and the rim goes in from the smooth side.
3. Push the axles through the bearings of the chassis.
4. Push a wheel onto each end, as far as it goes. In the first print the rims and the wheels held without glue. If yours come off, use a small drop, and keep it away from the bearings.
5. Put the body over the chassis. The keys beside the front axle find their slots. Try it dry, turn the wheels, and glue it at the very end.

![The body over the chassis](docs/step_body.png)

### 7. The aerial

![The fin over its pocket in the roof](docs/step_aerial.png)

Glue the small black **fin** into the shallow pocket at the rear of the roof, the high end to the rear. It comes last, because it is easy to knock off.

## License and trademarks

This repository is under **CC BY-SA 4.0** (see `LICENSE`).

This is a private, unofficial project. It is not made, approved or supported by Hyundai. Hyundai and IONIQ are trademarks of Hyundai Motor Company, and the models carry no Hyundai logo.
