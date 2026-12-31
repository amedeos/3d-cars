"""The repository is public: a photo from a phone holds the place where it was taken."""

from pathlib import Path

import pytest
from PIL import Image

DOCS = Path(__file__).parents[1] / "docs"
PICTURES = sorted(path for path in DOCS.rglob("*") if path.suffix.lower() not in ("", ".svg"))


@pytest.mark.parametrize("path", PICTURES, ids=[path.name for path in PICTURES])
def test_a_picture_holds_no_hidden_data(path):
    with Image.open(path) as image:
        assert image.format in ("PNG", "JPEG")
        assert len(image.getexif()) == 0
        assert not {"exif", "icc_profile", "xmp", "photoshop", "comment"} & set(image.info)
    data = path.read_bytes()
    assert not any(word in data for word in (b"Exif\0", b"GPSInfo", b"http://ns.adobe.com"))


def test_the_photos_are_small_enough_for_a_page():
    photos = list((DOCS / "photos").iterdir())
    assert photos and all(path.stat().st_size < 500_000 for path in photos)
