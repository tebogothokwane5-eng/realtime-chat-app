import uuid
from io import BytesIO
from pathlib import Path

import magic
from PIL import Image, ImageOps, UnidentifiedImageError


MARKETPLACE_UPLOAD_FOLDER = Path(__file__).resolve().parent / "uploads" / "marketplace"

MAX_PRODUCT_IMAGE_SIZE = 10 * 1024 * 1024

ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


class MarketplaceImageError(ValueError):
    pass


def process_product_image(upload):
    """Validate a product image and convert it to WebP."""

    if upload is None or not upload.filename:
        raise MarketplaceImageError("Please select a product photo.")

    data = upload.stream.read(MAX_PRODUCT_IMAGE_SIZE + 1)

    if not data:
        raise MarketplaceImageError("Product photo is empty.")

    if len(data) > MAX_PRODUCT_IMAGE_SIZE:
        raise MarketplaceImageError("Product photo exceeds the 10 MB limit.")

    detected_mime = magic.from_buffer(data[:8192], mime=True)

    if detected_mime not in ALLOWED_IMAGE_MIME_TYPES:
        raise MarketplaceImageError("Unsupported product image format.")

    try:
        with Image.open(BytesIO(data)) as image:
            image.verify()

        with Image.open(BytesIO(data)) as image:

            if image.format not in ("JPEG", "PNG", "WEBP"):
                raise MarketplaceImageError("Unsupported product image format.")

            if image.width * image.height > 40_000_000:
                raise MarketplaceImageError("Product image dimensions are too large.")

            image = ImageOps.exif_transpose(image)
            image.load()

            if image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGBA")

            output = BytesIO()

            image.save(
                output,
                format="WEBP",
                quality=85
            )

            processed_data = output.getvalue()

    except MarketplaceImageError:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ) as exc:
        raise MarketplaceImageError(
            "Product image could not be validated."
        ) from exc

    filename = f"{uuid.uuid4().hex}.webp"

    return filename, processed_data
