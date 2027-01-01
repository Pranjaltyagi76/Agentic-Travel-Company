"""Make an uploaded photo small, and safe to show to others."""

from io import BytesIO

# Vercel refuses bodies over 4.5 MB; the site shrinks photos before sending.
MAX_UPLOAD = 4 * 1024 * 1024
MAX_PIXELS = 50_000_000
LONGEST_SIDE = 1280
TARGET_BYTES = 250 * 1024


class BadPhoto(Exception):
    """Not a picture we can read."""


def shrink(data):
    """Redraw as a JPEG, leaving out where and when it was taken."""
    from PIL import Image, ImageOps   # Slow to load and rarely needed.

    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            # Read from the header, before anything is unpacked.
            if image.width * image.height > MAX_PIXELS:
                raise BadPhoto
            image.draft("RGB", (LONGEST_SIDE, LONGEST_SIDE))
            photo = ImageOps.exif_transpose(image).convert("RGB")
    except BadPhoto:
        raise
    except Exception:
        raise BadPhoto from None
    photo.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    photo.info.clear()
    for quality in (78, 62, 45):
        out = BytesIO()
        photo.save(out, "JPEG", quality=quality, optimize=True)
        if out.tell() <= TARGET_BYTES:
            break
    return out.getvalue()
