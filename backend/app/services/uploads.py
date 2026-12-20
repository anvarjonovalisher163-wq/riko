"""Owner image uploads for template sites (logo, cover, product photos).

Every upload is decoded and re-encoded with Pillow: only real images are
kept, metadata such as phone GPS is dropped, and size is capped.
"""
import base64
import binascii
import io
import secrets

from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import MEDIA_DIR

MAX_SIDE = 1600
MAX_BYTES = 6 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 40_000_000


class UploadError(ValueError):
    pass


def save_image(b64: str) -> str:
    if b64.startswith("data:"):
        b64 = b64.split(",", 1)[-1]
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError) as e:
        raise UploadError("Rasm o'qilmadi") from e
    if len(raw) > MAX_BYTES:
        raise UploadError("Rasm juda katta (6 MB gacha)")
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        img.thumbnail((MAX_SIDE, MAX_SIDE))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise UploadError("Bu rasm emas") from e
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    out_dir = MEDIA_DIR / "u"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = secrets.token_urlsafe(12)
    if has_alpha:
        path = out_dir / f"{name}.png"
        img.convert("RGBA").save(path, "PNG", optimize=True)
    else:
        path = out_dir / f"{name}.jpg"
        img.convert("RGB").save(path, "JPEG", quality=84, optimize=True, progressive=True)
    return f"/media/u/{path.name}"
