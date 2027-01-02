# AGENTS.md

Guidance for coding agents working in this repository. `CLAUDE.md` is a link to this file.

## Project

Parametric, printable scale models of real cars, printed as separate parts in their real colours and then assembled. The first car is the owner's **Hyundai Ioniq 6, model year 2023** (the version before the facelift), in **Nocturne Gray Metallic**, at **1:24**. The Python package and command are `cars3d`. It follows the owner's earlier projects `/workspace/3d-linux` (github.com/amedeos/3d-linux) and `/workspace/3d-rh1-2027` (github.com/amedeos/3d-rh1-2027), from which `params.py`, `export.py`, `slicer.py` and `render.py` come.

- **Printer:** Prusa MK4 (Input Shaper firmware) with **one extruder**: no MMU, no INDX. Colours come from separate parts, or from M600 colour changes by layer height.
- **Slicer profile:** PrusaSlicer "Original Prusa MK4 Input Shaper 0.4 nozzle", "0.20mm STRUCTURAL @MK4IS 0.4", "Prusament PETG @PGIS". 0.2 mm layers (first layer too), 0.45 mm lines. **No supports**, with one exception that the owner allowed: the body. The body prints with "0.10mm FAST DETAIL @MK4IS 0.4" (the owner's choice: its nearly flat hood and roof would show the 0.2 mm steps), and so do the mirrors, the trim and the white pieces of the headlights. Every other plate uses the 0.2 mm profile, and a plate with colour changes must.
- **Print sheet:** the owner has **only the textured sheet**. A face on the bed comes out rough: never put a face there that should look smooth.
- **Material:** **Prusament PETG only**. The owner's filaments: black, white, red, yellow gold, green, orange, violet, grey, blue, and **Anthracite Grey** for the body of this car. The choice is final, without a test print. Do not add other colours or materials without asking.
- **License:** CC BY-SA 4.0.

## The car: the owner's choices (December 2026)

- Scale 1:24, as a parameter. 20-inch wheels (245/40 R20). The roof in body colour (no glass roof). Conventional door mirrors, not the digital ones. Black windows, no interior. Wheels that turn.
- **The body is one part, printed standing on its sills, with supports only in the wheel arches and under the edge at the nose and at the tail** (the owner's choice, 30 December 2026). Without supports it would be four parts with seams along the flanks: the arch of a wheel hangs over in every pose, and a cut at the top of the arches splits the lower half into nose, doors and tail.
- The car arrives around the end of January 2027. Until then the shape comes from Hyundai's official drawings and photos. The front and the rear exist only in three-quarter views, so they are the least exact part: correct them, and the body colour, with the owner's photos after the delivery.

## Reference data

| Dimension | Real (mm) | 1:24 (mm) |
|---|---|---|
| Length / width (without mirrors) / height | 4855 / 1880 / 1495 | 202.3 / 78.3 / 62.3 |
| Wheelbase | 2950 | 122.9 |
| Front / rear overhang | 850 / 1055 | 35.4 / 44.0 |
| Front / rear track, 20-inch wheels | 1630 / 1639 | 67.9 / 68.3 |
| Ground clearance | 141 | 5.9 |
| Tyre 245/40 R20, diameter / width | 704 / 245 | 29.3 / 10.2 |

- **Sources:** Hyundai's EU press kit (January 2023) for the length, the wheelbase and the overhangs; Hyundai Australia's Specification Guide (2023) for the tracks, the clearance, the tyres and the colours of the trim.
- **The shape:** Hyundai's rescue sheet `KMH-CE1-RSB-01-202206` (June 2022) has side, top and underside views of the right version.
- **Never use the facelift's data** (model years 2026 and 2027): 4925 or 4935 mm long, overhangs 905 / 1070 mm. The drawings on Hyundai's current web pages show that car.

## Language

- Write all repository text in **English at B2/C1 level**: README, docstrings, comments, commit messages, issues and pull requests. Use clear, short sentences and common words.
- In Markdown, write each paragraph and each list item on **one line** (no hard wraps).
- The owner chats in Italian.

## Design rules

- **Real sizes scale, printing sizes do not.** The shape of the car is in real millimetres and goes through the scale. Wall thicknesses, clearances, grooves and layer heights are in printed millimetres.
- **Assembly must be simple** (the owner's rule, 30 December 2026). No step may need heat, force or special skill. First choice: a part prints in its real shape and drops into place, if it can stand on the bed without support. Second choice: split it into simple pieces. Bending cold is the last choice, and a calculated stretch says too little about it: the owner got the flat strips of the nose and of the tail neither to follow their corners nor to stay there, although their faces stretch by 3.5 % at most (2 January 2027). The windscreen went in, but only with patience. `test_no_flat_part_bends_more_sharply_than_the_windscreen` names the radius of every flat part: none may get worse.
- **Colours by part.** Use an M600 only on small parts: nearly flat ones that print face up (the rims), or ones where a level line of colour is the design (the light bar). On the body it would draw horizontal stripes.
- **The slicer grid.** Every flat horizontal face lies on a layer boundary. Walls are a whole number of lines. Raised details are at least 85 % of a line wide, and grooves at least one line.
- **A plate is compact and in the middle of the bed** (`layout.py`): the bed is warmest there, and the owner publishes the plates. The parts keep their direction, and stay 6 mm apart.
- **No supports.** The proof is a second slice with automatic supports turned on: it must create none. A part that the owner has excepted lists its overhangs in `Item.supports`: the supports must reach each of them, and neither they nor the probe may put any outside the zones. Do not add an overhang without asking.
- **Do the difficult geometry before OCCT**, in numpy or shapely. The inside of a shell comes from the same function as the outside, with the wall taken off, not from an OCCT offset.
- **A thin wall that stands needs a brim when it is tall** (`Plate.brim`): the rear cladding is 13 mm high and one line wide, and the side vents are 8.5 mm high and 7 mm long. The grille and the front lip, 3 mm high, held on the sheet without one. A brim has to be cut off by hand, so use none where the owner does not need it. Parts with a brim have a plate of their own.
- **Tolerances come from a printed gauge**, not from a guess.

## Environment and commands

- Python 3.14 (3.13 also works), [uv](https://docs.astral.sh/uv/), [build123d](https://github.com/gumyr/build123d) 0.15 (its CAD kernel is OCCT 8, module `nanocct`), numpy, scipy, shapely 2.

```sh
uv sync
uv run ruff check
uv run pytest                       # ~4 min. Not with pytest-xdist: every worker starts many threads, and it takes longer
uv run cars3d list                  # the plates and the filaments to buy
uv run cars3d export [--scale N]    # STL files and 3MF plates; exit 1 if a part has a problem
uv run cars3d slice [--scale N]     # optional, PrusaSlicer CLI: checks, and plates become projects
uv run cars3d render [--scale N]    # PNG previews
```

- The output goes to `out/<car>_<scale>/`: `stl/`, `3mf/` (the plates and `plan.json`) and `render/`.
- The pictures of the README are copies in `docs/`: `car_front.png`, `car_rear.png` (made as `car_tail.png`), the maps of the four plates that hold left and right parts, and the nine figures of the assembly (`step_*.png`). After a change that shows, run `cars3d render` and copy them again.
- `docs/photos/` holds photos of the real prints, only those that the owner has approved. Remove the hidden data (place, date, phone) before you commit one.
- When a print time or a weight changes, correct the table of the plates in the README too.
- PrusaSlicer has no data directory on a headless machine ("Configuration wasn't found"). Make a folder with `vendor/PrusaResearch.ini` (copied from `/usr/share/PrusaSlicer/profiles/`) and a `PrusaSlicer.ini` with `[presets]` (`filament`, `print` and `printer`: the three profile names above) and `[vendor:PrusaResearch]` / `model:MK4IS = 0.4`, then run `PRUSA_SLICER="prusa-slicer --datadir <folder>" uv run cars3d slice`.
- GitHub runs `ruff` and `pytest` on every pull request (`.github/workflows/checks.yml`). It has no PrusaSlicer: run `cars3d slice` yourself before every merge, and write the result in the pull request.

## Layout

| File | Role |
|---|---|
| `src/cars3d/params.py` | Printed millimetres that never scale: the layer grid (`LAYER`, `layers()`, `layer_top()`, `snap_up()`, `on_grid()`), line widths (`lines()`, `MIN_STROKE`, `MIN_GAP`), the bed, `OUT` |
| `filaments.py` | The filaments (name → hex, not measured), `SHELF` (those the owner has), the PrusaSlicer material profile |
| `car.py` | `Car` (frozen dataclass): the real dimensions, the scale, `mm()` (real → printed), and the frame; `Panel`, a window drawn as an outline; `Band`, a strip of trim between two edges; `Lamp`, a strip with windows; `Bar`, a strip of two lines that prints standing and curved; `Mirror`, a door mirror; `Seam`, a gap; `Fin`, the aerial; `Lip` and `Wing`, the spoilers |
| `ioniq6.py` | The numbers of the Ioniq 6 and their sources; `LINES`, the shape: one row per station, seven lines of the body from the roof to the sill; `WINDOWS`, `TRIM`, `LAMPS`, `BARS`, `DUCKTAIL`, `WING`, `MIRROR`, `SEAMS`, `FIN` |
| `body.py` | From `Car.lines` to a solid: smoothing splines along the car (`lines()`), sections (`section()`), the skin as points (`grid()`), `full()` (no wheel arches), `shape()` (with them) |
| `surface.py` | One bicubic surface through a grid (`bicubic()`, the only function that uses the CAD kernel directly), the solid under it (`closed()`), the grid moved inwards for a shell (`inside()`) |
| `skin.py` | Finds points of a view on the surface (`Skin.from_side()`, `from_top()`, and `around_front()` and `around_rear()` for strips that bend round the nose and the tail), and lays a piece of the surface flat (`unroll()`, which also returns the strain) |
| `panels.py` | The thin black parts, windows and trim: `outline()`, `visible()` (where the body has a skin), the pocket in the body (`pocket()`, `pockets()`), the flat part as it prints (`pane()`), and the part in its place for the renders (`fitted()`); for a lamp, the windows (`lights()`) and the white piece (`backing()`) |
| `standing.py` | The strips of trim that print standing, already curved (`Band.standing`): the plane of the bed (`bed()`), the sections (`_section()`), the strip in its place (`on_car()`) and as it prints (`make_strip()`); `stands()`, whether it is high enough at this scale; `fitted()`, every part in its place for the renders |
| `bar.py` | The sensor bar and the light bar, which print standing and curved: the layers (`layers()`), the colours (`changes()`), the part (`make_bar()`), the pocket, and `on_car()` for the renders |
| `spoiler.py` | The ducktail (`make_lip()`, joined to the body in `body.full()`), and the wing: a flat plate (`make_wing()`) on a seat of the body (`make_seat()`); `fitted()` for the renders |
| `seams.py` | The gaps round the doors and the lids, the handles and the charging door: V grooves that follow the skin (`groove()`, `grooves()`) |
| `fin.py` | The aerial: a fin that prints standing (`make_fin()`), its pocket in the roof (`pocket()`) |
| `mirror.py` | The door mirrors: the housing, the arm with its two tongues, the glass, the hole in the body (`hole()`), the slot in the side window (`slot()`); `on_car()` for the renders |
| `wheels.py` | Tyres, rims (`spokes()`, one fifth of the rim as numbers; black, then grey after one M600), axles; `on_car()` for the renders |
| `chassis.py` | The floor with the bearings of the axles, the slots for the axles in the body (`tunnels()`), and the fit gauge |
| `shell.py` | The body as it prints (`make_body()`, `print_pose()`): hollow, with a vault inside (`SLOPE`, 50°: at 45° PrusaSlicer wants support under its ridge at 0.2 mm layers) and a room for each wheel; `supports()`, its overhangs |
| `plate.py` | `Item` (a part in its print pose, with copies, the bridges it must print and its supports), `Support` (an overhang: the `zone` where support may be, and `reach`, the box just under it where support must arrive), `Plate` (one print job: start filament, colour changes, print profile, ironing; it refuses what cannot print), `placed()` (the `Placed` objects on the bed) |
| `layout.py` | Where the parts of a plate lie: close together round the middle of the bed, by their true outlines (`shadow()`, `pack()`) |
| `kit.py` | `plates(car)`: everything to print, in order |
| `export.py` | Checks, STL files, 3MF plates with the M600s, `plan.json` |
| `slicer.py` | PrusaSlicer CLI: M600s, supports and bridges against `plan.json`; a plate that passes becomes a project |
| `render.py` | numpy z-buffer renderer (no OpenGL, from 3d-linux) |
| `figures.py` | The figures of the assembly guide: for each step the parts apart from the car (`Piece`), with a line to their place and a name. `cars3d render` draws them, if the car has every part at its scale (`complete()`) |
| `maps.py` | A map of a plate as SVG: the outlines of the parts from above, with numbers and names. The README shows four of them, from `docs/` |
| `__init__.py` | The `cars3d` command |
| `tools/trace_views.py` | Compares the model's lines with Hyundai's drawings in `refs/` (its docstring says how to get them) |
| `tests/` | pytest suite. Keep it green. `test_slicer.py` uses a fake PrusaSlicer |

**Frame:** x from the nose (0) to the tail, y from the left side (< 0) to the right side (> 0), z up from the ground (0). Left and right are those of the driver. The numbers of the car describe the right half, and the car is symmetric about y = 0. (At first the two sides had each other's names: with the nose at the left and z up, y points to the right side.)

## Checks after any change

1. `uv run ruff check` and `uv run pytest`.
2. `uv run cars3d export`: every part must print `OK`.
3. `uv run cars3d slice`: every plate must say `OK` (M600s, no support, bridges).
4. `uv run cars3d render`, and look at the images.

## 3MF and PrusaSlicer notes (from 3d-linux and 3d-rh1-2027)

- The M600s travel in `Metadata/Prusa_Slicer_custom_gcode_per_print_z.xml`: one `<code>` per change, one `<mode>`. PrusaSlicer 2.9 reads the bed from `bed_idx` on the outer element.
- **The CLI always applies the colour changes of a 3MF; the GUI only when it loads the file's print settings** (a double click on a project, File > Open project). File > Import, or a 3MF without settings, gives the geometry only. That is why `slice` turns the plates into projects.
- PrusaSlicer ignores the object colours of a 3MF and shows the first layers in the filament profile's colour. So `slice` passes the start filament with `--filament-colour`. The GUI then marks the filament preset as "(modified)": this is expected.
- **Supports, where allowed, are organic and start from the bed only** (`slicer.SUPPORTS`). Measured on the body with PrusaSlicer 2.9.8: organic 4 g, snug 5 g, grid 13 g, and the last two also build towers inside the body, up to the ridge of the vault. A few thin branches stand in each arch, and you can reach them from outside. A zone ends 0.5 mm above the edge of its arch: a zone that went higher hid a branch that grew to the roof of the wheel's room. `slice` writes these settings into the project.
- `slice` refuses a plate with `Metadata/Slic3r_PE_model.config` (settings per object, from a save in the GUI): they can switch the support check off. It also refuses a plate whose parts failed the checks of `export` (`problems` in `plan.json`).
- The CLI crashes on `--export-3mf` without a display. So `slicer.py` slices to text G-code, copies its settings block into `Metadata/Slic3r_PE.config` and sets `binary_gcode = 1` again.
- The MK4 profiles build supports only inside support enforcers, so a normal slice never shows a missing support. The probe (`AUTO_SUPPORT`) turns automatic supports on. Ceilings that must print as bridges go into `Item.bridges`, and the G-code must bridge them in every copy. In a part that lists none, the probe also refuses a bridge over air; in a part that lists some it cannot, so list every one.

## How the body is built

- **Two views give a 3D line.** The rescue sheet's side and top drawings are parallel projections: their proportions agree with the official dimensions within 0.5 %. A line that shows in both (the edge of the roof, the top of the side windows, the beltline) gives y from the top view and z from the side view. `LINES` holds them at 47 stations. Check every change with `tools/trace_views.py`: the outline is typically 10 mm (real) from the drawing in the side view and 5 mm in the top view, 0.4 and 0.2 mm printed.
- **The grid is as coarse as the shape allows** (48 x 67 points, closer together at the edge of the tail). It is 0.15 mm at most from a grid twice as fine in both directions, 0.01 mm on average. Every boolean with the surface pays for its size: with 70 x 123 points the windows took ten times as long.
- **The lines must be smooth along the car, not exact.** A line that follows the outline of a lamp makes a dent in the hood. Look at the renders after every change of a number.
- **The surface is interpolated in scipy, not in OCCT.** A loft through 60 sections had spikes at the nose, and `Face.make_surface_from_array_of_points` waved along its open edges. The sections go on below the car, and the real lower edge cuts them off.
- **Shading is not shape.** The renderer takes the normals from the mesh: with large triangles it showed dents that were not there (`render.ANGLE`).

## How the windows are built

- **A pane prints flat, its outer face on top,** 0.6 mm thick, and bends into a pocket in the body. Printed in its real shape, it would show the steps of the layers. The rough side, from the textured sheet, takes the glue. The top is ironed (`Plate.ironing`): 1 h 15 min instead of 12 min. Prusa says that PETG irons well, but that more of it sticks to the nozzle. This works because each window is nearly a piece of a cylinder: `unroll()` finds that no distance on it changes by more than 1.3 %. Check the strain of a new piece first: above about 2 % it needs another way.
- **A pane bends about the middle of its thickness,** so `flat()` unrolls the surface half-way down the pocket, not the skin. From the skin, the windscreen came out 0.4 mm too wide: it turns by up to 84°.
- **Edges at `DRAFT` (25°), the outer face larger.** So the pane prints without support, and the upper edge of a pocket in the flank is steep enough for the body, which prints standing up.
- **Do not swap the left and the right pane.** `test_panels.py` turns both printed panes into their windows, as you would by hand.
- **The tool that cuts a pocket** follows the normals of the skin only near the skin, and then goes straight up and straight down. Three versions failed: a flat top passed under the crown of the windscreen and left slivers; normals crossed over the hollow cowl; and a flat bottom lay above the floor of the pocket there, which opened the mesh. After a change, look at the depth of the pockets (the test compares volumes) and count the solids of the body.

## How the trim is built

- **Every piece of trim, and every headlight, is a strip between two edges** (`Band`): the sills, the grille, the side vents, the front lip, the rear cladding. Its pocket is made for a strip of two flat steps of 0.2 mm.
- **The grille, the side vents, the front lip and the rear cladding print standing, already curved** (`Band.standing`, `standing.py`; the owner's idea, 2 January 2027). Flat, they had to bend round the corners of the car, and sprang back. Now each is a wall of one line (0.45 mm) that follows the skin: 0.20 mm stand out, 0.25 mm lie in the pocket, and 0.05 mm are left for the glue. The owner printed the grille, the lip and the cladding, and they fit the body of 1 January. **The pockets did not change:** keep it so, or the printed body no longer fits.
- **Under the sloping upper edge of its pocket, a standing strip leans outwards** and gets a little thinner (`RIM`, 0.39 mm). A wall of one line cannot taper, and a strip that ended below the slope would show a gap of half a millimetre.
- **A standing strip needs a flat lower edge.** In its pocket it stands just over the lower edge: the side vents, whose edge is a curve, are up to 0.37 mm away from it. Where the body ends above the strip, the bed lies wholly under the edge of the body: the front lip hangs 1.1 mm under it in the middle, and the rear cladding 2.8 mm. The bed may lean by 8.5° at most (`SLOPES`), because the wall leans with it.
- **Join a standing strip from two halves.** One loft over all sections turned a part of the grille inside out: valid, closed, and with half of its volume. So compare volumes and layers, not only `is_valid`.
- **A strip that is too low to stand at a small scale prints flat** (`stands()`), as the side vents do at 1:43. `cars3d list` names it.
- **The trim prints with 0.10 mm layers and is not ironed** (1 January 2027). The owner printed it both ways. Ironed, it had threads on the strips, unclear windows in the headlights, and a blob on the sensor bar where the ironing ended. With fine layers and no ironing it was clean, and took 9 minutes instead of 32. The white pieces of the headlights print the same way, and came out clean too. The windows and the rims are still ironed: nobody has printed them without.
- **A strip stands out of the body by one step** (`PROUD`, 0.2 mm), as on the real car. So the step that shows lies above the pocket, and only the one under it has to clear the sloping edge. No step reaches more than half a line over the next one: an earlier strip had up to 0.56 mm of its visible edge in the air.
- **The strip and its pocket share their stations** (`edges()`), chosen on the right half and mirrored. When each had its own, they differed by 0.13 mm on the side vent, and the nose was lopsided.
- **The tool that cuts a strip's pocket joins upright sections with straight faces.** Smooth faces swung to and fro near the flat tail, and at 1:18 and 1:22 the pocket fell apart. A tool of flat triangles, as for the windows, was slow, and its booleans failed.
- **A strip that is too narrow at a small scale is left out** (`fits()`, `used()`): every layer must be as wide as a line. `cars3d list` names it. At 1:36 all of them are there, at 1:43 the sensor bar and the front lip are not.
- **Check a flat strip against the points that `unroll()` laid flat,** not against its own interpolation: an edge with teeth of 0.13 mm passed a test that used the same function twice.
- **The upper edge of a pocket must slope by 40° or more in the standing body.** The flanks lean outwards, so the draft of the strips is 42 to 62°. If `slice` finds a new overhang there, raise the `draft` of that strip.
- **An edge may lie under the body or in a wheel arch.** The pocket goes on there, and the strip itself stops where the skin does (`visible()`).

## How the lamps are built

- **The light bar and the sensor bar print standing, already curved** (`Bar`, `bar.py`). A flat strip would have to bend round the corners of the tail, with a radius of 5 mm, and twist by 19° where the flat end of the nose begins. The lower edge of a bar lies in a plane, within 2 mm (real): at the tail it leans by 6°. The bar stands on it, and every layer is a wall of two lines behind the outline of the car at its height. The colours of the light bar change with the height, so the red line is level with the bed. It goes on round the corners until it meets the upper edge.
- **Which strips can stand:** those that lean back by 40° at most. The bars need a lower edge in a plane, because it shows. The trim stands too, with an edge that is cut flat (`standing.py`).
- **The bar is stiff, so its pocket must be exact.** Its floor is parallel to the bed, and the bar slides in along it. Its roof is at 45° across the flank. Three mistakes left up to 38 mm³ of the bar in the body while every part was valid: a missing term in the change of frame, and twice a section that stopped before the floor of the pocket. `test_bar.py` puts the bar in its place, moves it, and measures how far its face stands out.
- **A headlight is two flat pieces that bend on their own:** black glass with windows (`Lamp`), and a white piece under it (`backing()`), 0.8 mm thick to cover the dark body. In one piece, 1.2 mm thick, it would have to be warm to bend. The glass rests on a ledge round the deeper pocket of the white piece. `lit` gives the windows as rectangles in shares of the strip's length and height.
- **A headlight cannot print standing like the bar:** it leans back by up to 51°, and its lower edge rises by 5 mm.
- **Measure a bend by the curvature of the skin** (`bend()` in `test_panels.py`), not by the path of a line on it: where the outline of a lamp turns, the flat piece has the same turn.
- **A window is at least 0.5 mm wide,** and so is the glass between two of them. The white lies 0.5 mm behind the face, so a narrow window looks half dark from the side.
- **On a small model, a window that does not fit is left out** (`lights()`), and `cars3d list` says how many are left. From about 1:43 on, the white piece does not fit either, and the headlight is plain black glass. The bar fits down to 1:64.
- **At 1:24 a pixel is smaller than a line.** So a group of daytime running lights is one dash, and the red pixels are one line. No "IONIQ 6" letters over it: their strokes would be 0.2 mm.
- **In the views around the car, a ray meets a straight line between two points of the outline.** An earlier version interpolated angles and distances: under the edge of the tail, where the outline gets wide at once, it was 0.8 mm off, and the tail light came out wavy. The test measures 60 points of every strip against the surface.
- **The upper edge of the headlights is 10 mm (real) too low on purpose,** see the comment at `LAMPS`.

## How the wheels turn

- **Everything goes in from below.** The axles go through the bearings of the chassis, the wheels are pushed onto their ends, and the body comes down over it. The legs of the body beside the front wheels have a slot for the axle, open downwards, and two keys of the chassis fill the lower part of the slots. `test_wheels.py` moves the gear out downwards step by step, and nothing may touch.
- **The chassis stops the wheels, not the body.** A wheel goes onto its axle as far as it can, and stands where it belongs. The axle then slides sideways by `chassis.PLAY` (0.4 mm) until a rim meets a key of the chassis; the body is at least 0.25 mm further away. Test the place that the owner gets by pushing, not only the drawn one: the rear wheels once rubbed on the body.
- **From about 1:55 on, the rims are too thin for the axles** (`wheels.fits()`): the model has no wheels and no chassis, and `cars3d list` says so.
- **An axle prints lying,** so that its layers run along it. It has a flat on the bed and one on top. The edges of the flats lie on the circle, so the axle moves up and down by less than 0.1 mm as it turns.
- **Two clearances come from the fit gauge,** which the owner printed on 31 December 2026: `HUB_CLR` is 0.15 mm per side (column 3; at 0.10 the axle went in only with force, and was hard to pull out), and `BEARING_CLR` is 0.15 mm (column 2: the axle turns freely). After a change of printer or filament, the gauge comes first again. The first real wheels confirmed them: they hold on the axles without glue, and so do the rims in the tyres (`TYRE_CLR`, 0.10 mm per side). Do not change these three without a new print.
- **A tyre lies on its outer side wall:** the textured sheet makes it look like rubber. A rim has its face on top.
- **A horizontal hole has a pointed 45° roof.** A roof cut flat, only 0.3 mm wide, wanted support when it fell between two layers.

## How the spoilers are built

- **The ducktail is a solid of its own, joined to the body.** The surface of the body has one height for each point of the plan, so it cannot hang over. The lower side of the lip rises at `UNDER` (43°): PrusaSlicer wants support below 40°. The real one is flatter, so the light bar under it must start about 1 mm lower than in reality.
- **The lip starts `DIVE` under the deck.** When it started exactly on the deck, the two surfaces met almost without an angle, and the joined solid was not valid.
- **The wing is black** (the photos show it; it is not in the colour of the body) and prints flat with the panes. Its upper face is part of a cylinder by design, so the plate bends to it without strain. Its seat is grey, and stays `SHADOW` (4.5 mm) back from the trailing edge, so that you do not see it from behind.

## How the door mirrors are built

- **Three parts plug together** (`mirror.py`): nothing bends, and nothing is cut to length. The housing prints with the side of the glass on the bed and gets smaller upwards, so it needs no support. A black plate hides that rough side.
- **The arm runs parallel to the glass,** 21° off the axis across the car. So the hole in the housing is level when it prints. Its tongue for the car lies 2.5 mm further back than the one for the housing: there the side window is higher, and two lines of it are left round the slot in its smallest layer. It is also longer, so that nobody confuses the two ends.
- **The slot lies where the normals of the skin put it,** not at the x and z of the arm: the pane is laid flat along the normals and cut straight through, but the window leans. With plain x and z, the arm was 0.1 mm too high for the slot at the inner face.
- **The real arm stands on the door, under the window.** Here it goes through the window: black on black, and the window hides the hole in the body. The roof of this hole stands at 55°: at 45° it passed the probe when the tongue was short, and failed when it was longer, and at 50° it depended on where the layers fell. To try such a thing, cut the part out and probe only that: seconds instead of minutes.
- **The holes follow the bearings, 0.05 mm tighter** (`mirror.CLR`, 0.10 mm now), not the hubs. They print lying, like the bearings in the wall of the gauge: there 0.15 mm was free, while the same value was tight in the upright holes of its base. A mirror must sit tight. The first printed housing confirmed it (1 January 2027): the arm goes in well. The hole in the body has the same clearance.
- **From about 1:28 on, the walls round the holes are too thin** (`fits()`), and the model has no mirrors.

## How the gaps and the aerial are built

- **A gap is a V groove,** 0.55 mm wide and half as deep, with sides at 45°. So it prints without support in every direction, also where it runs level along the flank. Where the flank leans in, the V stays level. At 13 mm (real) it is much wider than the real gap: narrower grooves close up.
- **Where the lines come from:** the doors and the handles from the side view and an official photo from the side, the charging door (on the right side only) and the lids from three-quarter photos. Those are the least exact: compare them with the owner's photos after the delivery.
- **A tool must not run over its own start.** The ring of the charging door did, for 30°. The tool was "valid", also when it was taken from a block, but the body from which it was taken lost everything but the ring. A ring comes in two halves now, and a handle in four straight sides. One solid ring of flat triangles was sound too, and destroyed the body as well: try every tool on the body, not on a block. `test_panels.py` compares the size of the body.
- **Do not join the tools before the cut.** Two halves of a line that met on the centre line did not join, and one of them got lost without an error. So a line that crosses the car is one tool, and `grooves()` gives the tools one by one. `test_every_gap_is_really_in_the_body` looks at both sides of the finished body.
- **Every gap ends in a pocket or an arch, and crosses its edge at 30° or more.** A line beside a pocket leaves a rib that the nozzle cannot print, and `slice` does not see that. `test_a_gap_meets_the_pockets_and_the_arches_cleanly` measures it.
- **The fin prints standing on its base,** and every layer lies inside the one below. It stands 0.4 mm deep in the roof.

## build123d gotchas

- **Always pass `dir=(0, 0, 1)` when you extrude a face.** A clockwise polygon extrudes downwards.
- Parts are cached (`functools.cache`). Never change a returned part in place: `Pos(...) * part` or `part.moved(...)` gives a copy, but `Shape.clean()` works in place.
- **`export_stl()`, `Mesher` and `tessellate()` read a tolerance as a share of the size of each face,** not as millimetres. With `STL_TOLERANCE` at 0.01, meant as 0.01 mm, the roof, the hood and the floors of the large pockets of the first printed body (1 January 2027) were up to 0.3 mm off, and the steps on its roof were crooked polygons. The edges of the pockets and all the other parts were exact. 0.0002 gives about 0.01 mm. `test_the_files_follow_the_curve_of_the_roof` measures the files against the surface itself, not against another mesh. Smaller values cost a lot: 0.0001 doubles the file, and a measurement with 0.00005 ran out of memory (8 GB).
- Once OCP is loaded, Python's default text encoding can become ASCII. Always pass `encoding="utf-8"`.

## Git and GitHub

- **Never work on `main`.** Every change has its own branch: `feature/<name>` for something new, `fix/<name>` for a correction. The only commit made directly on `main` is the first one, because a pull request needs a base.
- **What an agent may do without asking:** create these branches, commit, push them, open issues and pull requests, and merge a pull request that has passed the review below. Never force-push `main` and never rewrite its history.
- **Merge** with a merge commit, then delete the branch.
- **Commit messages** say what changed and why. The co-author line is `Co-Authored-By: Claude Opus <noreply@anthropic.com>`, without a version number.

### Code review before every merge

The review removes important bugs. It must not become a loop.

1. **Round 1:** run the `code-review` skill at level `high` on the whole diff of the pull request.
2. **Check each finding** before you act on it. Fix only the **important** ones that are real: a wrong or unprintable part, a crash, a check that passes when it should fail, lost files, a leaked secret. Collect the others (style, small improvements, unlikely cases) in one GitHub issue, or drop them.
3. **Round 2:** review only the diff of the fixes, not the whole pull request again.
4. **Merge** when no important bug is left, `ruff` and `pytest` pass, and the checks on GitHub are green.
5. **Three rounds at most.** If round 3 still finds an important bug, stop and ask the owner. Do not start another round to look for smaller problems.

Documentation-only changes need one round at most.

### The repository is public

- Never commit or print a token or a password. Give a token only to the command that needs it, through its environment or its input: not in a file, a remote URL, the git configuration, a commit, an issue or a log.
- Never commit the car's number plate, its VIN, the owner's address, or photos the owner has not approved.
- Never commit Hyundai's drawings and photos: they are under copyright. Keep them in `refs/` (ignored by git). Commit only the tables of numbers measured from them, and name the source.
- **No Hyundai logo** on the models, in the renders or in the docs. Hyundai and IONIQ are trademarks of Hyundai Motor Company: the README says that this project is not official.
