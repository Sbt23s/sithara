"""One place that accepts any common picture format and turns it into a normal JPG."""
import io
import os
from fastapi import HTTPException

IMAGE_EXTS = {".jpg", ".jpeg", ".jfif", ".jpe", ".jif", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".ico", ".avif", ".heic", ".heif"}
FRIENDLY = "PDF or a picture (JPG, JFIF, PNG, WEBP, GIF, BMP, TIFF)"


def is_image_name(name):
    return os.path.splitext(name or "")[1].lower() in IMAGE_EXTS


def to_jpg(content: bytes, max_side: int = 4000, quality: int = 90) -> bytes:
    """Any picture -> RGB JPEG (transparent areas become white, phone rotation is applied, huge photos are scaled down)."""
    from PIL import Image, ImageOps
    try:
        img = Image.open(io.BytesIO(content))
        img.load()
        img = ImageOps.exif_transpose(img)
        if getattr(img, "n_frames", 1) > 1:
            img.seek(0)
        if img.mode in ("RGBA", "LA", "P"):
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            img = bg
        else:
            img = img.convert("RGB")
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=quality, optimize=True)
        return out.getvalue()
    except Exception:
        raise HTTPException(400, "This picture could not be read. Please choose a valid picture file "
                                 "(HEIC/iPhone photos: change the camera format to 'Most Compatible', or take a screenshot).")
