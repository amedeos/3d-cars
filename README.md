# 3d-cars: printable scale models of real cars 🚗

Parametric scale models of real cars, printed as separate parts in their real colours and then assembled. Everything is written in Python with [build123d](https://github.com/gumyr/build123d), for a Prusa MK4 with one extruder and Prusament PETG.

The first car is a **Hyundai Ioniq 6, model year 2023, in Nocturne Gray Metallic, at 1:24** (202 mm long).

**Status: work in progress.** The car itself is not there yet. You can already print the paint chip, a small test piece to compare the body filament with the real car.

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

## The paint chip

`test_paint_chip_anthracite` prints in about 10 minutes with 3 g of **Prusament PETG Anthracite Grey**, so a 25 g sample is enough. Hold it against the car in daylight before you buy a whole spool: no Prusament PETG is a metallic dark grey, so the colour is a choice and not a match. One half is flat, the other half is curved like the car's shoulder.

## License and trademarks

This repository is under **CC BY-SA 4.0** (see `LICENSE`).

This is a private, unofficial project. It is not made, approved or supported by Hyundai. Hyundai and IONIQ are trademarks of Hyundai Motor Company, and the models carry no Hyundai logo.
