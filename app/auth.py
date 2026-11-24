from flask import Blueprint, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user

from . import limiter
from .extensions import db
from .models import User


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({
            "error": "Username, email and password are required."
        }), 400

    if len(password) < 8:
        return jsonify({
            "error": "Password must be at least 8 characters."
        }), 400

    if User.query.filter_by(username=username).first():
        return jsonify({
            "error": "Username already exists."
        }), 409

    if User.query.filter_by(email=email).first():
        return jsonify({
            "error": "Email already exists."
        }), 409

    user = User(
        username=username,
        email=email
    )

    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    return jsonify({
        "message": "Account created successfully.",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email
        }
    }), 201


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "error": "Email and password are required."
        }), 400

    user = User.query.filter_by(email=email).first()

    if user is None or not user.check_password(password):
        return jsonify({
            "error": "Invalid email or password."
        }), 401

    login_user(user)

    return jsonify({
        "message": "Login successful.",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email
        }
    }), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    return jsonify({
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email
        }
    }), 200


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()

    return jsonify({
        "message": "Logout successful."
    }), 200


# ========================================
# BLACK PILL — USER PROFILE API
# ========================================

@auth_bp.route("/profile", methods=["GET"])
@login_required
def get_profile():
    return jsonify({
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email,
            "display_name": current_user.display_name,
            "bio": current_user.bio,
            "profile_picture": current_user.profile_picture
        }
    }), 200


@auth_bp.route("/profile", methods=["PATCH"])
@login_required
def update_profile():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required."
        }), 400

    allowed_fields = {"display_name", "bio"}

    if not any(field in data for field in allowed_fields):
        return jsonify({
            "error": "Provide display_name or bio."
        }), 400

    if "display_name" in data:
        display_name = data["display_name"]

        if not isinstance(display_name, str):
            return jsonify({
                "error": "Display name must be text."
            }), 400

        display_name = display_name.strip()

        if len(display_name) > 100:
            return jsonify({
                "error": "Display name cannot exceed 100 characters."
            }), 400

        current_user.display_name = display_name or None

    if "bio" in data:
        bio = data["bio"]

        if not isinstance(bio, str):
            return jsonify({
                "error": "Bio must be text."
            }), 400

        bio = bio.strip()

        if len(bio) > 500:
            return jsonify({
                "error": "Bio cannot exceed 500 characters."
            }), 400

        current_user.bio = bio or None

    db.session.commit()

    return jsonify({
        "message": "Profile updated successfully.",
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email,
            "display_name": current_user.display_name,
            "bio": current_user.bio,
            "profile_picture": current_user.profile_picture
        }
    }), 200


# ============================================================
# BLACK PILL — PROFILE PICTURE UPLOAD
# ============================================================

@auth_bp.route("/profile/picture", methods=["POST"])
@login_required
def upload_profile_picture():
    import io
    import uuid
    from pathlib import Path

    from PIL import Image, ImageOps, UnidentifiedImageError

    upload = request.files.get("picture")

    if upload is None or not upload.filename:
        return jsonify({
            "error": "Please select a profile picture."
        }), 400

    allowed_formats = {
        "JPEG": ".jpg",
        "PNG": ".png",
        "WEBP": ".webp"
    }

    max_file_size = 5 * 1024 * 1024

    # Read at most 5 MB plus one byte.
    image_data = upload.stream.read(max_file_size + 1)

    if not image_data:
        return jsonify({
            "error": "The selected image is empty."
        }), 400

    if len(image_data) > max_file_size:
        return jsonify({
            "error": "Profile pictures must be 5 MB or smaller."
        }), 400

    try:
        # Check the image before processing it.
        with Image.open(io.BytesIO(image_data)) as image:
            image_format = image.format
            image.verify()

        if image_format not in allowed_formats:
            return jsonify({
                "error": "Only JPG, PNG, and WebP images are supported."
            }), 400

        # Decode and normalize the image.
        with Image.open(io.BytesIO(image_data)) as image:
            image.load()
            image = ImageOps.exif_transpose(image)

            # Limit the decoded dimensions before further processing.
            if image.width > 8000 or image.height > 8000:
                return jsonify({
                    "error": "Image dimensions are too large."
                }), 400

            image.thumbnail((512, 512))

            # Convert all profile pictures to RGB JPEG.
            if image.mode in ("RGBA", "LA"):
                background = Image.new(
                    "RGBA",
                    image.size,
                    (255, 255, 255, 255)
                )
                background.alpha_composite(image.convert("RGBA"))
                image = background.convert("RGB")
            else:
                image = image.convert("RGB")

            output = io.BytesIO()
            image.save(
                output,
                format="JPEG",
                quality=85,
                optimize=True
            )

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError
    ):
        return jsonify({
            "error": "The uploaded file is not a valid image."
        }), 400

    upload_directory = (
        Path(__file__).resolve().parent
        / "uploads"
        / "profile_pictures"
    )

    upload_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    filename = f"{uuid.uuid4().hex}.jpg"
    file_path = upload_directory / filename

    try:
        file_path.write_bytes(output.getvalue())

        current_user.profile_picture = filename

        db.session.commit()

    except Exception:
        db.session.rollback()
        file_path.unlink(missing_ok=True)
        raise

    return jsonify({
        "message": "Profile picture uploaded successfully.",
        "profile_picture": filename,
        "picture_url": f"/auth/profile/pictures/{filename}"
    }), 200


# ============================================================
# BLACK PILL — PROFILE PICTURE DISPLAY
# ============================================================

@auth_bp.route("/profile/pictures/<filename>", methods=["GET"])
@login_required
def serve_profile_picture(filename):
    from pathlib import Path
    from flask import send_from_directory, abort

    import re

    # Uploaded profile pictures use UUID-based JPEG filenames.
    if not re.fullmatch(r"[0-9a-f]{32}\.jpg", filename):
        abort(404)

    upload_directory = (
        Path(__file__).resolve().parent
        / "uploads"
        / "profile_pictures"
    )

    return send_from_directory(
        upload_directory,
        filename,
        mimetype="image/jpeg",
        conditional=True
    )
