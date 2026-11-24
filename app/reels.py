import re
import uuid
from io import BytesIO
from pathlib import Path

import magic
from PIL import Image, ImageOps, UnidentifiedImageError

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from .extensions import db, socketio
from .models import Reel, ReelLike, ReelComment
from .reels_video import validate_reel_video
from .reels_media import (
    REELS_UPLOAD_FOLDER,
    MAX_IMAGE_SIZE,
    MAX_VIDEO_SIZE,
    get_media_type,
)


reels_bp = Blueprint(
    "reels",
    __name__,
    url_prefix="/api/reels"
)


IMAGE_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

VIDEO_MIME_TYPES = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
}


@reels_bp.route("/upload", methods=["POST"])
@login_required
def upload_reel():

    upload = request.files.get("media")

    if upload is None or not upload.filename:
        return jsonify({
            "error": "Please select an image or video."
        }), 400

    media_type = get_media_type(upload.filename)

    if media_type is None:
        return jsonify({
            "error": "Unsupported media format."
        }), 400

    caption = request.form.get("caption", "").strip()

    if len(caption) > 1000:
        return jsonify({
            "error": "Caption cannot exceed 1000 characters."
        }), 400

    max_size = (
        MAX_IMAGE_SIZE
        if media_type == "image"
        else MAX_VIDEO_SIZE
    )

    # Read no more than the allowed size plus one byte.
    data = upload.stream.read(max_size + 1)

    if not data:
        return jsonify({
            "error": "Uploaded file is empty."
        }), 400

    if len(data) > max_size:
        return jsonify({
            "error": "Uploaded file exceeds the size limit."
        }), 413

    detected_mime = magic.from_buffer(
        data[:8192],
        mime=True
    )

    if media_type == "image":

        if detected_mime not in IMAGE_MIME_TYPES:
            return jsonify({
                "error": "Invalid image format."
            }), 400

        try:
            with Image.open(BytesIO(data)) as image:
                image.verify()

            with Image.open(BytesIO(data)) as image:
                if image.format not in ("JPEG", "PNG", "WEBP"):
                    raise ValueError("Unsupported image format.")

                # Reject extremely large image dimensions.
                if image.width * image.height > 40_000_000:
                    return jsonify({
                        "error": "Image dimensions are too large."
                    }), 400

                # Normalize orientation and remove metadata.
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

                data = output.getvalue()

                extension = ".webp"

        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
        ):
            return jsonify({
                "error": "Image could not be validated."
            }), 400

    else:

        if detected_mime not in VIDEO_MIME_TYPES:
            return jsonify({
                "error": "Invalid video format."
            }), 400

        extension = VIDEO_MIME_TYPES[detected_mime]

        # Validate the actual video stream using FFprobe.
        valid, details = validate_reel_video(
            data,
            extension
        )

        if not valid:
            return jsonify({
                "error": details
            }), 400

    filename = f"{uuid.uuid4().hex}{extension}"

    REELS_UPLOAD_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    destination = REELS_UPLOAD_FOLDER / filename

    try:
        # Exclusive creation prevents accidental overwriting.
        with destination.open("xb") as file:
            file.write(data)

        reel = Reel(
            user_id=current_user.id,
            media_filename=filename,
            media_type=media_type,
            caption=caption,
            is_public=True
        )

        db.session.add(reel)
        db.session.commit()

    except Exception:
        db.session.rollback()
        destination.unlink(missing_ok=True)
        raise

    return jsonify({
        "message": "Reel uploaded successfully.",
        "reel": {
            "id": reel.id,
            "media_type": reel.media_type,
            "caption": reel.caption,
            "filename": reel.media_filename
        }
    }), 201


@reels_bp.route("/feed", methods=["GET"])
@login_required
def get_reels_feed():
    """Return the newest public Reels."""

    reels = (
        Reel.query
        .filter_by(is_public=True)
        .order_by(Reel.created_at.desc(), Reel.id.desc())
        .limit(30)
        .all()
    )

    # Fetch emoji reaction counts for all Reels in one query.
    from sqlalchemy import func

    reel_ids = [reel.id for reel in reels]

    emojis = ("👍", "❤️", "😂", "😍", "😮", "😢", "😡", "🔥")

    reaction_counts = {
        reel_id: {emoji: 0 for emoji in emojis}
        for reel_id in reel_ids
    }

    my_reactions = {}

    if reel_ids:
        reaction_rows = (
            db.session.query(
                ReelLike.reel_id,
                ReelLike.emoji,
                func.count(ReelLike.id)
            )
            .filter(ReelLike.reel_id.in_(reel_ids))
            .group_by(ReelLike.reel_id, ReelLike.emoji)
            .all()
        )

        for reel_id, emoji, count in reaction_rows:
            if emoji in reaction_counts[reel_id]:
                reaction_counts[reel_id][emoji] = count

        my_rows = (
            db.session.query(
                ReelLike.reel_id,
                ReelLike.emoji
            )
            .filter(
                ReelLike.reel_id.in_(reel_ids),
                ReelLike.user_id == current_user.id
            )
            .all()
        )

        my_reactions = {
            reel_id: emoji
            for reel_id, emoji in my_rows
        }

    # BLACKPILL_REEL_FEED_VIEW_COUNTS_V1
    from .models import ReelView

    view_counts = {reel_id: 0 for reel_id in reel_ids}

    if reel_ids:
        view_rows = (
            db.session.query(
                ReelView.reel_id,
                func.count(ReelView.id)
            )
            .filter(ReelView.reel_id.in_(reel_ids))
            .group_by(ReelView.reel_id)
            .all()
        )

        for reel_id, count in view_rows:
            view_counts[reel_id] = count

    results = []

    for reel in reels:
        results.append({
            "id": reel.id,
            "caption": reel.caption,
            "media_type": reel.media_type,
            "creator": {
                "id": reel.creator.id,
                "username": reel.creator.username,
            },
            "created_at": reel.created_at.isoformat(),
            "media_url": f"/api/reels/media/{reel.id}",
            "view_count": view_counts[reel.id],
            "reaction_counts": reaction_counts[reel.id],
            "my_reaction": my_reactions.get(reel.id),
            "likes_count": reaction_counts[reel.id]["👍"],
            "liked_by_me": my_reactions.get(reel.id) == "👍",
        })

    return jsonify({
        "reels": results,
        "count": len(results),
    }), 200


@reels_bp.route("/media/<int:reel_id>", methods=["GET"])
@login_required
def serve_reel_media(reel_id):
    """Serve a Reel's media after checking access permissions."""

    from flask import abort, send_from_directory

    reel = db.session.get(Reel, reel_id)

    if reel is None:
        abort(404)

    # Public Reels are visible to authenticated users.
    # Private Reels are visible only to their creators.
    if not reel.is_public and reel.user_id != current_user.id:
        abort(404)

    filename = reel.media_filename

    # Only accept UUID-based filenames generated by Black Pill.
    if not re.fullmatch(
        r"[0-9a-f]{32}\.(webp|jpg|jpeg|png|mp4|webm)",
        filename
    ):
        abort(404)

    media_path = REELS_UPLOAD_FOLDER / filename

    if not media_path.is_file():
        abort(404)

    mime_types = {
        ".webp": "image/webp",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".mp4": "video/mp4",
        ".webm": "video/webm",
    }

    extension = Path(filename).suffix.lower()

    expected_type = (
        "image"
        if extension in (".webp", ".jpg", ".jpeg", ".png")
        else "video"
    )

    if reel.media_type != expected_type:
        abort(404)

    return send_from_directory(
        REELS_UPLOAD_FOLDER,
        filename,
        mimetype=mime_types[extension],
        conditional=True,
        as_attachment=False
    )



@reels_bp.route("/<int:reel_id>/like", methods=["POST"])
@login_required
def like_reel(reel_id):
    """Like a public Reel once per user."""

    from sqlalchemy import func
    from sqlalchemy.dialects.postgresql import insert

    reel = db.session.get(Reel, reel_id)

    if reel is None or not reel.is_public:
        return jsonify({
            "error": "Reel not found."
        }), 404

    statement = (
        insert(ReelLike)
        .values(
            reel_id=reel.id,
            user_id=current_user.id
        )
        .on_conflict_do_nothing(
            constraint="uq_reel_likes_reel_user"
        )
    )

    try:
        db.session.execute(statement)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Unable to like Reel."
        }), 500

    likes_count = db.session.query(
        func.count(ReelLike.id)
    ).filter(
        ReelLike.reel_id == reel.id
    ).scalar()

    return jsonify({
        "reel_id": reel.id,
        "liked": True,
        "likes_count": likes_count
    }), 200


@reels_bp.route("/<int:reel_id>/like", methods=["DELETE"])
@login_required
def unlike_reel(reel_id):
    """Remove the current user's like."""

    from sqlalchemy import func

    reel = db.session.get(Reel, reel_id)

    if reel is None or not reel.is_public:
        return jsonify({
            "error": "Reel not found."
        }), 404

    try:
        ReelLike.query.filter_by(
            reel_id=reel.id,
            user_id=current_user.id
        ).delete(
            synchronize_session=False
        )

        db.session.commit()

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Unable to unlike Reel."
        }), 500

    likes_count = db.session.query(
        func.count(ReelLike.id)
    ).filter(
        ReelLike.reel_id == reel.id
    ).scalar()

    return jsonify({
        "reel_id": reel.id,
        "liked": False,
        "likes_count": likes_count
    }), 200


# BLACKPILL_REEL_EMOJI_REACTIONS_V1

REEL_EMOJIS = (
    "👍", "❤️", "😂", "😍", "😮", "😢", "😡", "🔥"
)


def reel_reaction_response(reel_id):
    """Return reaction totals and the current user's reaction."""

    from sqlalchemy import func

    rows = (
        db.session.query(
            ReelLike.emoji,
            func.count(ReelLike.id)
        )
        .filter(ReelLike.reel_id == reel_id)
        .group_by(ReelLike.emoji)
        .all()
    )

    counts = {emoji: 0 for emoji in REEL_EMOJIS}

    for emoji, count in rows:
        if emoji in counts:
            counts[emoji] = count

    mine = ReelLike.query.filter_by(
        reel_id=reel_id,
        user_id=current_user.id
    ).first()

    return {
        "reel_id": reel_id,
        "reaction_counts": counts,
        "my_reaction": mine.emoji if mine else None
    }


@reels_bp.route("/<int:reel_id>/reaction", methods=["POST"])
@login_required
def set_reel_reaction(reel_id):
    """Add or replace the current user's Reel reaction."""

    from sqlalchemy.dialects.postgresql import insert

    reel = db.session.get(Reel, reel_id)

    if reel is None or not reel.is_public:
        return jsonify({"error": "Reel not found."}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required."}), 400

    emoji = data.get("emoji")

    if not isinstance(emoji, str) or emoji not in REEL_EMOJIS:
        return jsonify({"error": "Unsupported reaction."}), 400

    statement = (
        insert(ReelLike)
        .values(
            reel_id=reel.id,
            user_id=current_user.id,
            emoji=emoji
        )
        .on_conflict_do_update(
            constraint="uq_reel_likes_reel_user",
            set_={"emoji": emoji}
        )
    )

    try:
        db.session.execute(statement)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to save reaction."}), 500

    broadcast_reel_reactions(reel.id)
    return jsonify(reel_reaction_response(reel.id)), 200


@reels_bp.route("/<int:reel_id>/reaction", methods=["DELETE"])
@login_required
def remove_reel_reaction(reel_id):
    """Remove the current user's Reel reaction."""

    reel = db.session.get(Reel, reel_id)

    if reel is None or not reel.is_public:
        return jsonify({"error": "Reel not found."}), 404

    try:
        ReelLike.query.filter_by(
            reel_id=reel.id,
            user_id=current_user.id
        ).delete(synchronize_session=False)

        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to remove reaction."}), 500

    broadcast_reel_reactions(reel.id)
    return jsonify(reel_reaction_response(reel.id)), 200

# BLACKPILL_REEL_VIEW_API_V1
@reels_bp.route("/<int:reel_id>/view", methods=["POST"])
@login_required
def record_reel_view(reel_id):
    """Record one unique view per authenticated user."""

    from .models import ReelView
    from sqlalchemy import func
    from sqlalchemy.dialects.postgresql import insert

    reel = db.session.get(Reel, reel_id)

    if reel is None or not reel.is_public:
        return jsonify({
            "error": "Reel not found."
        }), 404

    statement = (
        insert(ReelView)
        .values(
            reel_id=reel.id,
            user_id=current_user.id
        )
        .on_conflict_do_nothing(
            constraint="uq_reel_views_reel_user"
        )
    )

    try:
        result = db.session.execute(statement)

        db.session.commit()

        total_views = (
            db.session.query(func.count(ReelView.id))
            .filter(ReelView.reel_id == reel.id)
            .scalar()
        )

    except Exception:
        db.session.rollback()

        return jsonify({
            "error": "Unable to record Reel view."
        }), 500

    return jsonify({
        "reel_id": reel.id,
        "views": total_views,
        "new_view": result.rowcount > 0
    }), 200


# BLACKPILL_REEL_COMMENTS_API_V1

def serialize_reel_comment(comment):
    """Convert a Reel comment into a JSON-compatible dictionary."""
    return {
        "id": comment.id,
        "reel_id": comment.reel_id,
        "content": comment.content,
        "created_at": comment.created_at.isoformat(),
        "user": {
            "id": comment.user.id,
            "username": comment.user.username,
        },
        "can_delete": comment.user_id == current_user.id,
    }


@reels_bp.route("/<int:reel_id>/comments", methods=["GET"])
@login_required
def get_reel_comments(reel_id):
    """Retrieve comments for a public Reel."""

    reel = db.session.get(Reel, reel_id)

    if reel is None or not reel.is_public:
        return jsonify({"error": "Reel not found."}), 404

    comments = (
        ReelComment.query
        .filter_by(reel_id=reel.id)
        .order_by(
            ReelComment.created_at.asc(),
            ReelComment.id.asc()
        )
        .limit(100)
        .all()
    )

    return jsonify({
        "comments": [
            serialize_reel_comment(comment)
            for comment in comments
        ],
        "count": ReelComment.query.filter_by(reel_id=reel.id).count(),
    }), 200


@reels_bp.route("/<int:reel_id>/comments", methods=["POST"])
@login_required
def create_reel_comment(reel_id):
    """Publish a comment on a public Reel."""

    reel = db.session.get(Reel, reel_id)

    if reel is None or not reel.is_public:
        return jsonify({"error": "Reel not found."}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required."}), 400

    content = data.get("content")

    if not isinstance(content, str):
        return jsonify({"error": "Comment must be text."}), 400

    content = content.strip()

    if not content or len(content) > 1000:
        return jsonify({
            "error": "Comment must contain 1 to 1000 characters."
        }), 400

    comment = ReelComment(
        reel_id=reel.id,
        user_id=current_user.id,
        content=content
    )

    try:
        db.session.add(comment)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to publish comment."}), 500

    # BLACKPILL_REEL_SOCKETIO_COMMENTS_V1
    socketio.emit(
        "reel_comment_created",
        {
            "reel_id": reel.id,
            "comment_id": comment.id
        }
    )

    return jsonify({
        "message": "Comment published.",
        "comment": serialize_reel_comment(comment),
    }), 201


@reels_bp.route("/comments/<int:comment_id>", methods=["DELETE"])
@login_required
def delete_reel_comment(comment_id):
    """Delete a comment owned by the current user."""

    comment = db.session.get(ReelComment, comment_id)

    if comment is None:
        return jsonify({"error": "Comment not found."}), 404

    if comment.user_id != current_user.id:
        return jsonify({
            "error": "You can only delete your own comments."
        }), 403

    reel_id = comment.reel_id

    try:
        db.session.delete(comment)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to delete comment."}), 500

    socketio.emit(
        "reel_comment_deleted",
        {
            "reel_id": reel_id,
            "comment_id": comment_id
        }
    )

    return jsonify({"message": "Comment deleted."}), 200



# BLACKPILL_REEL_SOCKETIO_REACTIONS_V1
def broadcast_reel_reactions(reel_id):
    """Broadcast public reaction totals without exposing user-specific data."""

    from sqlalchemy import func

    rows = (
        db.session.query(
            ReelLike.emoji,
            func.count(ReelLike.id)
        )
        .filter(ReelLike.reel_id == reel_id)
        .group_by(ReelLike.emoji)
        .all()
    )

    counts = {
        emoji: 0
        for emoji in REEL_EMOJIS
    }

    for emoji, count in rows:
        if emoji in counts:
            counts[emoji] = int(count)

    socketio.emit(
        "reel_reactions_updated",
        {
            "reel_id": reel_id,
            "reaction_counts": counts
        }
    )
