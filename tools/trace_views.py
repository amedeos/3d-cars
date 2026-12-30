"""Compare the lines of the Ioniq 6 (src/cars3d/ioniq6.py) with Hyundai's drawings.

The drawings are under copyright, so they stay in refs/, which git ignores. Get them once:

    1. Save Hyundai's rescue sheet KMH-CE1-RSB-01-202206 (Ioniq 6, from July 2022) as
       refs/rescue_sheet_2022.pdf. The address, in December 2026, was
       https://dmassets.hyundai.com/is/content/hyundaiautoever/Hyundai_IONIQ+6__Sedan_2022_4d_Electric_ENpdf-1
    2. pdfimages -png -f 1 -l 1 refs/rescue_sheet_2022.pdf refs/rs

Then `uv run python tools/trace_views.py` prints how far the model's outline is from the
drawings and writes refs/compare_side.png and refs/compare_top.png: the drawings on a grid
in real millimetres, with the model's lines over them.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from cars3d import body
from cars3d.ioniq6 import IONIQ6 as CAR

REFS = Path("refs")
# the image and its mask in the PDF, and what was measured on it (pixels)
SIDE, TOP = ("rs-043.png", "rs-044.png"), ("rs-037.png", "rs-038.png")
SIDE_X = (39, 339, 1392, 1768)  # nose, axles, tail
SIDE_Z = (545, 13.5)  # ground, top of the roof
TOP_X, TOP_Y = (26, 1791), (411.5, 341)  # nose and tail; centre line, half the width
INK = 200  # darker than this is a line
SCALE = 0.5  # pixels per real millimetre in the comparison


def load(names: tuple[str, str]) -> np.ndarray:
    image, mask = (np.array(Image.open(REFS / n).convert("L")) for n in names)
    return np.where(mask == 0, 255, image).astype(float)


def side(x, z):
    """Real mm -> pixels of the side view (the wheels fix the scale along x)."""
    return (np.interp(x, (0, *CAR.axles, CAR.length), SIDE_X),
            np.interp(z, (0, CAR.height), SIDE_Z))


def top(x, y):
    return (np.interp(x, (0, CAR.length), TOP_X),
            TOP_Y[0] - np.asarray(y) * TOP_Y[1] / (CAR.width / 2))


def rectified(image: np.ndarray, to_px, low: float, high: float) -> Image.Image:
    """The drawing in real millimetres, x from -50 to 4900, with a grid."""
    xs, vs = np.arange(-50, 4900, 1 / SCALE), np.arange(high, low, -1 / SCALE)
    px, py = to_px(*np.meshgrid(xs, vs))
    rows = np.clip(py.round().astype(int), 0, image.shape[0] - 1)
    columns = np.clip(px.round().astype(int), 0, image.shape[1] - 1)
    out = Image.fromarray(image[rows, columns].astype("uint8")).convert("RGB")
    draw = ImageDraw.Draw(out)
    for x in range(0, 4900, 100):
        draw.line([((x + 50) * SCALE, 0), ((x + 50) * SCALE, out.height)], (205, 220, 250))
    for v in range(int(low // 100 + 1) * 100, int(high), 100):
        draw.line([(0, (high - v) * SCALE), (out.width, (high - v) * SCALE)], (205, 220, 250))
        draw.text((2, (high - v) * SCALE), str(v), (200, 0, 0))
    return out


def report(name: str, x: np.ndarray, off: np.ndarray) -> None:
    worst = np.abs(off).argmax()
    print(f"{name:22s} mean {off.mean():+5.1f}, typical {np.sqrt((off ** 2).mean()):4.1f}, "
          f"worst {off[worst]:+6.1f} mm at x = {x[worst]:.0f} (real mm; at 1:{CAR.scale:g}, "
          f"{abs(off[worst]) / CAR.scale:.2f} mm printed)")


def main() -> None:
    drawings = load(SIDE), load(TOP)
    grid = body.grid(CAR) * CAR.scale
    x, middle = grid[:, 0, 0], grid.shape[1] // 2
    # the outline of the model against the first line of ink from outside
    at = np.arange(150, 4000, 25.0)
    roof = np.interp(at, x, grid[:, middle, 2])
    px, _ = side(at, 0)
    ink = np.array([np.nonzero(drawings[0][:, round(c)] < INK)[0].min() for c in px])
    z = np.interp(ink, SIDE_Z[::-1], (CAR.height, 0))
    drawn = ~((at > 3350) & (at < 3650)) & (z > roof - 60)  # not the aerial; gaps in the line
    report("roof line, side view", at[drawn], (roof - z)[drawn])
    at = np.arange(50, 4800, 25.0)
    width = np.interp(at, x, grid[:, middle:, 1].max(axis=1))
    px, _ = top(at, 0)
    rows = [np.nonzero(drawings[1][:, round(c)] < INK)[0] for c in px]
    y = np.array([r.max() - r.min() for r in rows]) / 2 / TOP_Y[1] * CAR.width / 2
    clear = (at < 1500) | (at > 1800)  # not the mirrors
    report("outline, top view", at[clear], (width - y)[clear])
    images = (rectified(drawings[0], side, -20, 1560), rectified(drawings[1], top, -1000, 1000))
    splines = np.array([line(np.linspace(0, 1, 400)) for line in body.lines(CAR)])
    along = CAR.length * (1 - np.cos(np.pi * np.linspace(0, 1, 400))) / 2
    colours = ["red", "orange", "green", "blue", "magenta", "brown", "black"]
    for image, high, first in ((images[0], 1560, 0), (images[1], 1000, 1)):
        draw = ImageDraw.Draw(image)
        for k, colour in enumerate(colours):
            column = 0 if k == 0 else 2 * k - first  # z in the side view, y in the top view
            values = np.zeros(400) if first and k == 0 else splines[column]
            draw.line([((a + 50) * SCALE, (high - v) * SCALE) for a, v in zip(along, values)],
                      colour, 2)
    for image, name in zip(images, ("side", "top")):
        image.save(REFS / f"compare_{name}.png")
        print("wrote", REFS / f"compare_{name}.png")


if __name__ == "__main__":
    main()
