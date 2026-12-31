"""The repository is public, and a photo from a phone holds the place where it was taken. So a
picture in docs/ may hold only what is needed to draw it: everything else is refused, also what
nobody has thought of here."""

from pathlib import Path

import pytest

DOCS = Path(__file__).parents[1] / "docs"
PICTURES = sorted(path for path in DOCS.rglob("*") if path.is_file())
# the segments of a JPEG that draw it: tables, frame, scan; APP0 is the JFIF header
DRAWS = {0xDB, 0xC0, 0xC2, 0xC4, 0xDD, 0xDA, 0xE0}
CHUNKS = {b"IHDR", b"PLTE", b"tRNS", b"gAMA", b"sRGB", b"pHYs", b"IDAT", b"IEND"}


def hidden(data: bytes) -> list[str]:
    """What a picture holds beyond its image."""
    if data.startswith(b"\xff\xd8"):
        return _hidden_in_jpeg(data)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return _hidden_in_png(data)
    if data.startswith(b"<svg"):
        text = data.decode("utf-8").lower()
        return [word for word in ("<metadata", "<image", "data:", "<!--", "<desc") if word in text]
    return ["not a JPEG, a PNG or an SVG"]


def _hidden_in_jpeg(data: bytes) -> list[str]:
    out, at = [], 2
    while data[at] == 0xFF and data[at + 1] != 0xD9:
        kind, size = data[at + 1], int.from_bytes(data[at + 2:at + 4])
        if kind not in DRAWS or (kind == 0xE0 and (data[at + 4:at + 9] != b"JFIF\0" or size != 16)):
            out.append(f"segment {kind:02X}")
        at += 2 + size
        if kind == 0xDA:  # the image itself, up to the next marker that is not part of it
            while data[at] != 0xFF or data[at + 1] == 0 or 0xD0 <= data[at + 1] <= 0xD7:
                at += 1
    if data[at:at + 2] != b"\xff\xd9" or len(data) != at + 2:
        out.append("something after the end")
    return out


def _hidden_in_png(data: bytes) -> list[str]:
    out, at, kind = [], 8, b""
    while kind != b"IEND" and at < len(data):
        size, kind = int.from_bytes(data[at:at + 4]), data[at + 4:at + 8]
        if kind not in CHUNKS:
            out.append(f"chunk {kind!r}")
        at += 12 + size
    if len(data) != at:
        out.append("something after the end")
    return out


@pytest.mark.parametrize("path", PICTURES, ids=[path.name for path in PICTURES])
def test_a_picture_holds_nothing_but_its_image(path):
    assert hidden(path.read_bytes()) == []


def segment(kind: int, body: bytes) -> bytes:
    return bytes((0xFF, kind)) + (len(body) + 2).to_bytes(2) + body


def test_hidden_data_is_found_wherever_it_is():
    jpeg = (DOCS / "photos/fit_gauge.jpg").read_bytes()
    png = (DOCS / "step_wheels.png").read_bytes()
    svg = (DOCS / "map_trim_black.svg").read_bytes()
    text = b"Comment\0some place"
    chunk = len(text).to_bytes(4) + b"tEXt" + text + bytes(4)
    for bad in (
            jpeg[:2] + segment(0xE1, b"Exif\0\0") + jpeg[2:], jpeg[:2] + segment(0xFE, b"me") + jpeg[2:],
            jpeg[:2] + segment(0xE5, b"some place") + jpeg[2:], jpeg + b"Image_UTC_Data", jpeg + jpeg,
            png[:33] + chunk + png[33:], png + b"some place", svg.replace(b"<title>", b"<metadata>"),
            svg.replace(b"<rect", b'<image href="data:image/jpeg;base64,"/><rect'), b"some text"):
        assert hidden(bad)
    assert hidden(jpeg) == hidden(png) == hidden(svg) == []


def test_the_photos_are_small_enough_for_a_page():
    photos = list((DOCS / "photos").iterdir())
    assert photos and all(path.stat().st_size < 500_000 for path in photos)
