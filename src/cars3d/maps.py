"""A map of a plate: the outlines of its parts from above, with numbers and names. Many of the
small parts look alike, and after the print nobody knows which one is the left one."""

from shapely import Polygon, union_all
from shapely.geometry import MultiPolygon

from .filaments import FILAMENTS
from .plate import Plate, placed

MARGIN = 6.0  # round the parts (mm)
NUMBER, TEXT = 4.0, 4.0  # the size of the numbers and of the names (mm)
LINE = 6.5  # from one name to the next (mm)
FINE = 0.05  # the outlines are simplified by this (mm)


def outline(part) -> MultiPolygon:
    """The shadow of a part on the bed."""
    vertices, triangles = part.tessellate(0.05, 0.2)
    flat = [Polygon([(vertices[k].X, vertices[k].Y) for k in triangle]) for triangle in triangles]
    shape = union_all([p for p in flat if p.area > 1e-6]).buffer(0.01).simplify(FINE)
    return shape if isinstance(shape, MultiPolygon) else MultiPolygon([shape])


def plate_map(plate: Plate) -> str:
    """The map as SVG, as you see the plate from above: the front of the bed is at the bottom."""
    parts = [(item.name, outline(item.part)) for item in placed(plate)]
    parts.sort(key=lambda p: (-round(p[1].bounds[3]), p[1].bounds[0]))  # by rows, as you read
    x0, y0, x1, y1 = union_all([shape for _, shape in parts]).bounds
    names = max(len(name) for name, _ in parts) * TEXT * 0.62 + 10
    width = x1 - x0 + 3 * MARGIN + names
    height = max(y1 - y0 + 2 * MARGIN + NUMBER, len(parts) * LINE + 2 * MARGIN)

    def at(x: float, y: float) -> tuple[float, float]:
        return x - x0 + MARGIN, y1 - y + MARGIN + NUMBER

    fill = FILAMENTS[plate.filament]
    out = [(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.1f} {height:.1f}" '
           f'width="{4 * width:.0f}" font-family="sans-serif">'),
           f"<title>{plate.name}</title>",
           f'<rect width="{width:.1f}" height="{height:.1f}" fill="#f4f3f6"/>']
    for k, (name, shape) in enumerate(parts, 1):
        rings = [ring for piece in shape.geoms for ring in (piece.exterior, *piece.interiors)]
        path = " ".join("M" + " L".join(f"{u:.2f} {v:.2f}" for u, v in (at(*p) for p in ring.coords))
                        + "Z" for ring in rings)
        out.append(f'<path d="{path}" fill="{fill}" stroke="#777" stroke-width="0.2" '
                   f'fill-rule="evenodd"/>')
        left, _, right, top = shape.bounds
        u, v = at((left + right) / 2, top)
        out.append(f'<text x="{u:.1f}" y="{v - 1:.1f}" font-size="{NUMBER}" fill="#b00020" '
                   f'text-anchor="middle" font-weight="bold">{k}</text>')
        out.append(f'<text x="{x1 - x0 + 2 * MARGIN:.1f}" y="{MARGIN + k * LINE - 2:.1f}" '
                   f'font-size="{TEXT}" fill="#222"><tspan fill="#b00020" font-weight="bold">{k}'
                   f'</tspan>  {name.replace("_", " ")}</text>')
    return "\n".join([*out, "</svg>", ""])
