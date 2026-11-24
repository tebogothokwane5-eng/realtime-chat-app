import json
import subprocess
import tempfile
from pathlib import Path


MAX_VIDEO_DURATION = 180
MAX_VIDEO_WIDTH = 1920
MAX_VIDEO_HEIGHT = 1920

SUPPORTED_CODECS = {
    ".mp4": {"h264", "hevc", "av1"},
    ".webm": {"vp8", "vp9", "av1"},
}

SUPPORTED_CONTAINERS = {
    ".mp4": {"mov", "mp4", "m4a", "3gp", "3g2", "mj2"},
    ".webm": {"matroska", "webm"},
}


def validate_reel_video(data, extension):
    """
    Validate uploaded video bytes with FFprobe.

    Returns (True, details) for accepted videos,
    or (False, error_message) for rejected videos.
    """

    extension = extension.lower()

    if extension not in SUPPORTED_CODECS:
        return False, "Unsupported video extension."

    if not data:
        return False, "Video file is empty."

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=extension,
            prefix="blackpill_reel_",
            delete=False
        ) as temporary:
            temporary.write(data)
            temporary_path = Path(temporary.name)

        command = [
            "ffprobe",
            "-v", "error",
            "-protocol_whitelist", "file",
            "-show_entries",
            "format=format_name,duration:"
            "stream=codec_type,codec_name,width,height",
            "-of", "json",
            str(temporary_path),
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

        if result.returncode != 0:
            return False, "Invalid or unreadable video."

        metadata = json.loads(result.stdout)

        container = metadata.get("format", {})
        container_names = set(
            container.get("format_name", "").split(",")
        )

        if not (
            container_names
            & SUPPORTED_CONTAINERS[extension]
        ):
            return False, "Video container does not match its extension."

        streams = metadata.get("streams", [])

        video_streams = [
            stream
            for stream in streams
            if stream.get("codec_type") == "video"
        ]

        if not video_streams:
            return False, "No video stream found."

        video = video_streams[0]

        codec = video.get("codec_name", "")

        if codec not in SUPPORTED_CODECS[extension]:
            return False, "Unsupported video codec."

        width = int(video.get("width") or 0)
        height = int(video.get("height") or 0)

        if not (
            1 <= width <= MAX_VIDEO_WIDTH
            and 1 <= height <= MAX_VIDEO_HEIGHT
        ):
            return False, "Video dimensions are unsupported."

        duration = float(container.get("duration") or 0)

        if not 1 <= duration <= MAX_VIDEO_DURATION:
            return False, (
                "Video duration must be between "
                "1 and 180 seconds."
            )

        return True, {
            "codec": codec,
            "width": width,
            "height": height,
            "duration": round(duration, 2),
        }

    except (
        subprocess.TimeoutExpired,
        ValueError,
        TypeError,
        json.JSONDecodeError,
        OSError,
    ):
        return False, "Video validation failed."

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
