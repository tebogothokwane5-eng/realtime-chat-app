from pathlib import Path

# Black Pill Reels media configuration.

REELS_UPLOAD_FOLDER = (
    Path(__file__).resolve().parent / "uploads" / "reels"
)

ALLOWED_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

ALLOWED_VIDEO_EXTENSIONS = {
    ".mp4",
    ".webm",
}

MAX_IMAGE_SIZE = 10 * 1024 * 1024

MAX_VIDEO_SIZE = 50 * 1024 * 1024


def get_media_type(filename):
    """
    Identify a supported media category by extension.

    Extension checks are only the first validation step.
    Actual uploaded file contents must also be validated.
    """
    extension = Path(filename).suffix.lower()

    if extension in ALLOWED_IMAGE_EXTENSIONS:
        return "image"

    if extension in ALLOWED_VIDEO_EXTENSIONS:
        return "video"

    return None
