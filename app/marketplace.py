from flask import current_app
from flask import Blueprint, jsonify
from flask_login import login_required

from .extensions import db, socketio
from .models import MarketplaceProduct


marketplace_bp = Blueprint("marketplace", __name__, url_prefix="/api/marketplace")

# BLACKPILL_MARKETPLACE_REALTIME_BROADCAST_V1
def broadcast_marketplace_update():
    """
    Notify connected Marketplace browsers that product data changed.

    Clients retrieve the latest data through existing API endpoints.
    No private product information is included in this event.
    """
    try:
        socketio.emit(
            "marketplace_updated",
            {"action": "refresh"}
        )
    except Exception:
        from flask import current_app
        current_app.logger.exception(
            "Marketplace real-time broadcast failed."
        )






# BLACKPILL_MARKETPLACE_ORDER_NOTIFICATIONS_V1
def notify_marketplace_order_sellers(order_id, seller_ids):
    """
    Notify each seller after a successful checkout commit.

    Rooms are created by the authenticated Socket.IO
    connection handler in app/chat.py.

    Notification failures must never reverse a
    successfully committed Marketplace order.
    """
    for seller_id in sorted(set(seller_ids)):
        try:
            socketio.emit(
                "marketplace_new_order",
                {
                    "order_id": order_id,
                    "message": (
                        "You have received a new Marketplace order."
                    ),
                },
                to=f"user_{seller_id}",
            )
        except Exception:
            current_app.logger.exception(
                "Marketplace seller notification failed "
                "for order %s, seller %s.",
                order_id,
                seller_id,
            )


@marketplace_bp.route("/health", methods=["GET"])
@login_required
def marketplace_health():
    return jsonify({
        "success": True,
        "message": "Black Pill Marketplace API is ready."
    }), 200


# BLACKPILL_MARKETPLACE_CREATE_PRODUCT_V1
from decimal import Decimal, InvalidOperation

from flask import request
from flask_login import current_user

from .marketplace_media import (
    MARKETPLACE_UPLOAD_FOLDER,
    MAX_PRODUCT_IMAGE_SIZE,
    MarketplaceImageError,
    process_product_image,
)


@marketplace_bp.route("/products", methods=["POST"])
@login_required
def create_marketplace_product():

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "").strip()
    location = request.form.get("location", "").strip()
    price_text = request.form.get("price", "").strip()

    fields = {
        "title": (title, 150),
        "description": (description, 5000),
        "category": (category, 80),
        "location": (location, 150),
    }

    for field, (value, maximum) in fields.items():
        if not value:
            return jsonify({"error": f"{field} is required."}), 400

        if len(value) > maximum:
            return jsonify({
                "error": f"{field} exceeds {maximum} characters."
            }), 400

    try:
        price = Decimal(price_text)
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Enter a valid price."}), 400

    if not price.is_finite() or price < 0:
        return jsonify({"error": "Price must be zero or greater."}), 400

    if price > Decimal("9999999999.99"):
        return jsonify({"error": "Price exceeds the allowed maximum."}), 400

    if price.as_tuple().exponent < -2:
        return jsonify({"error": "Use at most two decimal places."}), 400

    upload = request.files.get("image")

    if upload is None or not upload.filename:
        return jsonify({"error": "A product photo is required."}), 400

    try:
        filename, image_data = process_product_image(upload)
    except MarketplaceImageError as exc:
        status_code = 413 if "10 MB limit" in str(exc) else 400
        return jsonify({"error": str(exc)}), status_code

    MARKETPLACE_UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    destination = MARKETPLACE_UPLOAD_FOLDER / filename

    try:
        with destination.open("xb") as image_file:
            image_file.write(image_data)

        product = MarketplaceProduct(
            seller_id=current_user.id,
            title=title,
            description=description,
            price=price,
            category=category,
            location=location,
            image_filename=filename,
            status="available",
        )

        db.session.add(product)
        db.session.commit()

        broadcast_marketplace_update()

    except Exception:
        db.session.rollback()
        destination.unlink(missing_ok=True)
        raise

    return jsonify({
        "success": True,
        "message": "Product listed successfully.",
        "product": {
            "id": product.id,
            "seller_id": product.seller_id,
            "title": product.title,
            "description": product.description,
            "price": str(product.price),
            "currency": "ZAR",
            "category": product.category,
            "location": product.location,
            "image_filename": product.image_filename,
            "status": product.status,
        }
    }), 201


# BLACKPILL_MARKETPLACE_LIST_PRODUCTS_V1

@marketplace_bp.route("/products", methods=["GET"])
@login_required
def list_marketplace_products():

    products = (
        MarketplaceProduct.query
        .filter_by(status="available")
        .order_by(
            MarketplaceProduct.created_at.desc(),
            MarketplaceProduct.id.desc()
        )
        .limit(50)
        .all()
    )

    product_list = []

    for product in products:
        product_list.append({
            "id": product.id,
            "seller_id": product.seller_id,
            "title": product.title,
            "description": product.description,
            "price": str(product.price),
            "currency": "ZAR",
            "category": product.category,
            "location": product.location,
            "image_filename": product.image_filename,
            "status": product.status,
            "created_at": (
                product.created_at.isoformat()
                if product.created_at else None
            )
        })

    return jsonify({
        "success": True,
        "count": len(product_list),
        "products": product_list
    }), 200


# BLACKPILL_MARKETPLACE_IMAGES_V1

from flask import send_from_directory, abort


@marketplace_bp.route("/images/<filename>", methods=["GET"])
@login_required
def marketplace_product_image(filename):

    # Only serve images referenced by existing products.
    product = MarketplaceProduct.query.filter_by(
        image_filename=filename
    ).first()

    if product is None:
        abort(404)

    if product.status != "available":
        abort(404)

    return send_from_directory(
        MARKETPLACE_UPLOAD_FOLDER,
        filename,
        mimetype="image/webp"
    )


# BLACKPILL_MARKETPLACE_SINGLE_PRODUCT_V1
@marketplace_bp.route("/products/<int:product_id>", methods=["GET"])
@login_required
def get_marketplace_product(product_id):
    """
    Retrieve one available Marketplace product by its database ID.
    """

    product = MarketplaceProduct.query.filter_by(
        id=product_id,
        status="available"
    ).first()

    if product is None:
        return jsonify({
            "success": False,
            "error": "Product not found or unavailable."
        }), 404

    return jsonify({
        "success": True,
        "product": {
            "id": product.id,
            "seller_id": product.seller_id,
            "title": product.title,
            "description": product.description,
            "price": str(product.price),
            "currency": "ZAR",
            "category": product.category,
            "location": product.location,
            "image_filename": product.image_filename,
            "status": product.status,
            "created_at": (
                product.created_at.isoformat()
                if product.created_at else None
            )
        }
    }), 200


# BLACKPILL_MY_LISTINGS_API_V1
@marketplace_bp.route("/my-listings", methods=["GET"])
@login_required
def get_my_marketplace_listings():
    """
    Return Marketplace products owned by the logged-in user.
    """

    products = (
        MarketplaceProduct.query
        .filter_by(seller_id=current_user.id)
        .filter(MarketplaceProduct.status != "deleted")
        .order_by(
            MarketplaceProduct.created_at.desc(),
            MarketplaceProduct.id.desc()
        )
        .all()
    )

    product_list = []

    for product in products:
        product_list.append({
            "id": product.id,
            "seller_id": product.seller_id,
            "title": product.title,
            "description": product.description,
            "price": str(product.price),
            "currency": "ZAR",
            "category": product.category,
            "location": product.location,
            "image_filename": product.image_filename,
            "status": product.status,
            "created_at": (
                product.created_at.isoformat()
                if product.created_at else None
            )
        })

    return jsonify({
        "success": True,
        "count": len(product_list),
        "products": product_list
    }), 200


# BLACKPILL_MARK_PRODUCT_SOLD_V1
@marketplace_bp.route(
    "/products/<int:product_id>/mark-sold",
    methods=["PATCH"]
)
@login_required
def mark_marketplace_product_sold(product_id):
    """
    Mark a Marketplace product as sold.

    Only the product owner can perform this action.
    """

    product = MarketplaceProduct.query.filter_by(
        id=product_id,
        seller_id=current_user.id
    ).first()

    if product is None:
        return jsonify({
            "success": False,
            "error": "Product not found or access denied."
        }), 404

    if product.status == "sold":
        return jsonify({
            "success": True,
            "message": "Product is already marked as sold.",
            "product_id": product.id,
            "status": "sold"
        }), 200

    if product.status != "available":
        return jsonify({
            "success": False,
            "error": "Only available products can be marked as sold."
        }), 409

    try:
        product.status = "sold"
        db.session.commit()

        broadcast_marketplace_update()

    except Exception:
        db.session.rollback()
        return jsonify({
            "success": False,
            "error": "Unable to update product status."
        }), 500

    return jsonify({
        "success": True,
        "message": "Product marked as sold successfully.",
        "product_id": product.id,
        "status": product.status
    }), 200


# BLACKPILL_MARK_PRODUCT_AVAILABLE_V1
@marketplace_bp.route(
    "/products/<int:product_id>/mark-available",
    methods=["PATCH"]
)
@login_required
def mark_marketplace_product_available(product_id):
    """
    Restore a sold Marketplace product to available status.

    Only the product owner can perform this action.
    """

    product = MarketplaceProduct.query.filter_by(
        id=product_id,
        seller_id=current_user.id
    ).first()

    if product is None:
        return jsonify({
            "success": False,
            "error": "Product not found or access denied."
        }), 404

    if product.status == "available":
        return jsonify({
            "success": True,
            "message": "Product is already available.",
            "product_id": product.id,
            "status": "available"
        }), 200

    if product.status != "sold":
        return jsonify({
            "success": False,
            "error": "Only sold products can be relisted."
        }), 409

    try:
        product.status = "available"
        db.session.commit()

        broadcast_marketplace_update()

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "Unable to restore product availability."
        }), 500

    return jsonify({
        "success": True,
        "message": "Product is now available in Marketplace.",
        "product_id": product.id,
        "status": product.status
    }), 200


# BLACKPILL_EDIT_PRODUCT_API_V1
@marketplace_bp.route(
    "/products/<int:product_id>",
    methods=["PATCH"]
)
@login_required
def edit_marketplace_product(product_id):
    """
    Edit a Marketplace product owned by the current user.
    """

    product = MarketplaceProduct.query.filter_by(
        id=product_id,
        seller_id=current_user.id
    ).first()

    if product is None:
        return jsonify({
            "success": False,
            "error": "Product not found or access denied."
        }), 404

    # BLACKPILL_DELETED_PRODUCT_PROTECTION_V1
    if product.status == "deleted":
        return jsonify({
            "success": False,
            "error": "Deleted products cannot be edited."
        }), 409

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "A JSON object is required."
        }), 400

    allowed_fields = {
        "title": 150,
        "description": 5000,
        "category": 80,
        "location": 150
    }

    updates = {}

    for field, maximum in allowed_fields.items():

        if field not in data:
            continue

        value = data[field]

        if not isinstance(value, str):
            return jsonify({
                "success": False,
                "error": f"{field} must be text."
            }), 400

        value = value.strip()

        if not value:
            return jsonify({
                "success": False,
                "error": f"{field} is required."
            }), 400

        if len(value) > maximum:
            return jsonify({
                "success": False,
                "error": f"{field} exceeds {maximum} characters."
            }), 400

        updates[field] = value

    if "price" in data:

        raw_price = data["price"]

        if (
            isinstance(raw_price, bool)
            or not isinstance(raw_price, (str, int, float))
        ):
            return jsonify({
                "success": False,
                "error": "Enter a valid price."
            }), 400

        try:
            price = Decimal(str(raw_price))
        except (InvalidOperation, ValueError):
            return jsonify({
                "success": False,
                "error": "Enter a valid price."
            }), 400

        if not price.is_finite() or price < 0:
            return jsonify({
                "success": False,
                "error": "Price must be zero or greater."
            }), 400

        if price > Decimal("9999999999.99"):
            return jsonify({
                "success": False,
                "error": "Price exceeds the allowed maximum."
            }), 400

        if price.as_tuple().exponent < -2:
            return jsonify({
                "success": False,
                "error": "Use at most two decimal places."
            }), 400

        updates["price"] = price

    if not updates:
        return jsonify({
            "success": False,
            "error": "No editable fields provided."
        }), 400

    try:
        for field, value in updates.items():
            setattr(product, field, value)

        db.session.commit()

        broadcast_marketplace_update()

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "Unable to update product."
        }), 500

    return jsonify({
        "success": True,
        "message": "Product updated successfully.",
        "product": {
            "id": product.id,
            "seller_id": product.seller_id,
            "title": product.title,
            "description": product.description,
            "price": str(product.price),
            "currency": "ZAR",
            "category": product.category,
            "location": product.location,
            "image_filename": product.image_filename,
            "status": product.status
        }
    }), 200


# BLACKPILL_DELETE_PRODUCT_API_V1
@marketplace_bp.route(
    "/products/<int:product_id>",
    methods=["DELETE"]
)
@login_required
def delete_marketplace_product(product_id):
    """
    Soft-delete a Marketplace product.

    Only the authenticated product owner may delete it.
    Product records and images are preserved.
    """

    product = MarketplaceProduct.query.filter_by(
        id=product_id,
        seller_id=current_user.id
    ).first()

    if product is None:
        return jsonify({
            "success": False,
            "error": "Product not found or access denied."
        }), 404

    if product.status == "deleted":
        return jsonify({
            "success": True,
            "message": "Product is already deleted.",
            "product_id": product.id,
            "status": "deleted"
        }), 200

    if product.status not in ("available", "sold"):
        return jsonify({
            "success": False,
            "error": "Product cannot be deleted from its current status."
        }), 409

    try:
        product.status = "deleted"
        db.session.commit()

        broadcast_marketplace_update()

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "Unable to delete product."
        }), 500

    return jsonify({
        "success": True,
        "message": "Product deleted successfully.",
        "product_id": product.id,
        "status": product.status
    }), 200


# BLACKPILL_RESTORE_PRODUCT_API_V1
@marketplace_bp.route(
    "/products/<int:product_id>/restore",
    methods=["PATCH"]
)
@login_required
def restore_marketplace_product(product_id):
    """
    Restore a soft-deleted Marketplace product.

    Only the original seller can restore the listing.
    """

    product = MarketplaceProduct.query.filter_by(
        id=product_id,
        seller_id=current_user.id
    ).first()

    if product is None:
        return jsonify({
            "success": False,
            "error": "Product not found or access denied."
        }), 404

    if product.status == "available":
        return jsonify({
            "success": True,
            "message": "Product is already available.",
            "product_id": product.id,
            "status": product.status
        }), 200

    if product.status != "deleted":
        return jsonify({
            "success": False,
            "error": "Only deleted products can be restored."
        }), 409

    try:
        product.status = "available"
        db.session.commit()

        broadcast_marketplace_update()

    except Exception:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "Unable to restore product."
        }), 500

    return jsonify({
        "success": True,
        "message": "Product restored successfully.",
        "product_id": product.id,
        "status": product.status
    }), 200


# BLACKPILL_RECENTLY_DELETED_API_V1
@marketplace_bp.route(
    "/recently-deleted",
    methods=["GET"]
)
@login_required
def get_recently_deleted_marketplace_products():
    """
    Return soft-deleted Marketplace products owned
    by the authenticated seller.
    """

    products = (
        MarketplaceProduct.query
        .filter_by(
            seller_id=current_user.id,
            status="deleted"
        )
        .order_by(
            MarketplaceProduct.created_at.desc(),
            MarketplaceProduct.id.desc()
        )
        .all()
    )

    product_list = []

    for product in products:
        product_list.append({
            "id": product.id,
            "seller_id": product.seller_id,
            "title": product.title,
            "description": product.description,
            "price": str(product.price),
            "currency": "ZAR",
            "category": product.category,
            "location": product.location,
            "image_filename": product.image_filename,
            "status": product.status,
            "created_at": (
                product.created_at.isoformat()
                if product.created_at else None
            )
        })

    return jsonify({
        "success": True,
        "count": len(product_list),
        "products": product_list
    }), 200



# ============================================================
# BLACKPILL_MARKETPLACE_FAVORITES_API_V1
# ============================================================

from sqlalchemy.exc import IntegrityError
from .models import MarketplaceFavorite


@marketplace_bp.route("/favorites", methods=["GET"])
@login_required
def get_marketplace_favorites():

    favorites = (
        MarketplaceFavorite.query
        .join(
            MarketplaceProduct,
            MarketplaceFavorite.product_id == MarketplaceProduct.id
        )
        .filter(
            MarketplaceFavorite.user_id == current_user.id,
            MarketplaceProduct.status == "available"
        )
        .order_by(
            MarketplaceFavorite.created_at.desc(),
            MarketplaceFavorite.id.desc()
        )
        .all()
    )

    products = []

    for favorite in favorites:
        product = favorite.product

        products.append({
            "id": product.id,
            "seller_id": product.seller_id,
            "title": product.title,
            "description": product.description,
            "price": str(product.price),
            "currency": "ZAR",
            "category": product.category,
            "location": product.location,
            "image_filename": product.image_filename,
            "status": product.status,
            "created_at": (
                product.created_at.isoformat()
                if product.created_at else None
            ),
            "is_favorite": True
        })

    return jsonify({
        "success": True,
        "count": len(products),
        "products": products
    }), 200


@marketplace_bp.route(
    "/products/<int:product_id>/favorite",
    methods=["POST"]
)
@login_required
def add_marketplace_favorite(product_id):

    product = db.session.get(
        MarketplaceProduct,
        product_id
    )

    if product is None or product.status != "available":
        return jsonify({
            "success": False,
            "error": "Product not available."
        }), 404

    existing = MarketplaceFavorite.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()

    if existing:
        return jsonify({
            "success": True,
            "message": "Product already in favorites.",
            "is_favorite": True
        }), 200

    favorite = MarketplaceFavorite(
        user_id=current_user.id,
        product_id=product_id
    )

    db.session.add(favorite)

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        existing = MarketplaceFavorite.query.filter_by(
            user_id=current_user.id,
            product_id=product_id
        ).first()

        if existing:
            return jsonify({
                "success": True,
                "message": "Product already in favorites.",
                "is_favorite": True
            }), 200

        return jsonify({
            "success": False,
            "error": "Unable to save favorite."
        }), 409

    return jsonify({
        "success": True,
        "message": "Product added to favorites.",
        "is_favorite": True
    }), 201


@marketplace_bp.route(
    "/products/<int:product_id>/favorite",
    methods=["DELETE"]
)
@login_required
def remove_marketplace_favorite(product_id):

    favorite = MarketplaceFavorite.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()

    if favorite is None:
        return jsonify({
            "success": True,
            "message": "Product is not in favorites.",
            "is_favorite": False
        }), 200

    db.session.delete(favorite)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Product removed from favorites.",
        "is_favorite": False
    }), 200



# ============================================================
# BLACKPILL_MARKETPLACE_CART_API_V1
# ============================================================

from decimal import Decimal
from sqlalchemy.exc import IntegrityError
from .models import MarketplaceCartItem


def serialize_marketplace_cart_item(item):
    product = item.product

    price = Decimal(str(product.price))
    subtotal = price * item.quantity

    return {
        "id": item.id,
        "product_id": product.id,
        "seller_id": product.seller_id,
        "title": product.title,
        "description": product.description,
        "price": str(price),
        "currency": "ZAR",
        "quantity": item.quantity,
        "subtotal": str(subtotal),
        "image_filename": product.image_filename,
        "location": product.location,
        "status": product.status,
        "available": product.status == "available",
        "created_at": (
            item.created_at.isoformat()
            if item.created_at else None
        )
    }


@marketplace_bp.route("/cart", methods=["GET"])
@login_required
def get_marketplace_cart():

    items = (
        MarketplaceCartItem.query
        .filter_by(user_id=current_user.id)
        .order_by(
            MarketplaceCartItem.created_at.desc(),
            MarketplaceCartItem.id.desc()
        )
        .all()
    )

    cart_items = []
    total = Decimal("0.00")
    item_count = 0

    for item in items:
        data = serialize_marketplace_cart_item(item)

        cart_items.append(data)
        item_count += item.quantity

        if data["available"]:
            total += Decimal(data["subtotal"])

    return jsonify({
        "success": True,
        "items": cart_items,
        "count": len(cart_items),
        "item_count": item_count,
        "total": str(total),
        "currency": "ZAR"
    }), 200


@marketplace_bp.route("/cart/items", methods=["POST"])
@login_required
def add_marketplace_cart_item():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "Invalid JSON request."
        }), 400

    product_id = data.get("product_id")
    quantity = data.get("quantity", 1)

    if (
        type(product_id) is not int
        or product_id <= 0
        or type(quantity) is not int
        or not 1 <= quantity <= 99
    ):
        return jsonify({
            "success": False,
            "error": "Invalid product or quantity."
        }), 400

    product = db.session.get(
        MarketplaceProduct,
        product_id
    )

    if product is None or product.status != "available":
        return jsonify({
            "success": False,
            "error": "Product is not available."
        }), 404

    if product.seller_id == current_user.id:
        return jsonify({
            "success": False,
            "error": "You cannot add your own listing to cart."
        }), 403

    existing = MarketplaceCartItem.query.filter_by(
        user_id=current_user.id,
        product_id=product_id
    ).first()

    if existing:
        if existing.quantity + quantity > 99:
            return jsonify({
                "success": False,
                "error": "Maximum quantity is 99."
            }), 400

        existing.quantity += quantity
        item = existing
        status_code = 200

    else:
        item = MarketplaceCartItem(
            user_id=current_user.id,
            product_id=product_id,
            quantity=quantity
        )

        db.session.add(item)
        status_code = 201

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "Cart changed concurrently. Please retry."
        }), 409

    return jsonify({
        "success": True,
        "message": "Product added to cart.",
        "item": serialize_marketplace_cart_item(item)
    }), status_code


@marketplace_bp.route(
    "/cart/items/<int:item_id>",
    methods=["PATCH"]
)
@login_required
def update_marketplace_cart_item(item_id):

    item = MarketplaceCartItem.query.filter_by(
        id=item_id,
        user_id=current_user.id
    ).first()

    if item is None:
        return jsonify({
            "success": False,
            "error": "Cart item not found."
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "Invalid JSON request."
        }), 400

    quantity = data.get("quantity")

    if type(quantity) is not int or not 1 <= quantity <= 99:
        return jsonify({
            "success": False,
            "error": "Quantity must be between 1 and 99."
        }), 400

    if item.product.status != "available":
        return jsonify({
            "success": False,
            "error": "This product is no longer available."
        }), 409

    item.quantity = quantity

    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Cart quantity updated.",
        "item": serialize_marketplace_cart_item(item)
    }), 200


@marketplace_bp.route(
    "/cart/items/<int:item_id>",
    methods=["DELETE"]
)
@login_required
def remove_marketplace_cart_item(item_id):

    item = MarketplaceCartItem.query.filter_by(
        id=item_id,
        user_id=current_user.id
    ).first()

    if item is None:
        return jsonify({
            "success": False,
            "error": "Cart item not found."
        }), 404

    db.session.delete(item)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Product removed from cart."
    }), 200

# ============================================================
# BLACKPILL_MARKETPLACE_CHECKOUT_API_V1
# ============================================================

from uuid import uuid4
from sqlalchemy import select
from .models import (
    User,
    MarketplaceOrder,
    MarketplaceOrderItem,
    MarketplaceFulfillment,
    MarketplaceFulfillmentItem,
)


def serialize_marketplace_order(order, reviewed_item_ids=None):
    return {
        "id": order.id,
        "order_number": order.order_number,
        "buyer_id": order.buyer_id,
        "total_amount": str(order.total_amount),
        "currency": order.currency,
        "payment_status": order.payment_status,
        "created_at": (
            order.created_at.isoformat()
            if order.created_at else None
        ),
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "seller_id": item.seller_id,
                "title": item.product_title,
                "unit_price": str(item.unit_price),
                "quantity": item.quantity,
                "subtotal": str(item.subtotal),
                "status": item.status,
                # BLACKPILL_BUYER_REVIEW_STATUS_V1
                "already_reviewed": (
                    item.id in reviewed_item_ids
                    if reviewed_item_ids is not None
                    else False
                ),
            }
            for item in order.items
        ],
    }



# BLACKPILL_CHECKOUT_DELIVERY_VALIDATION_V1

BLACKPILL_DELIVERY_METHODS = frozenset({
    "seller_delivery",
    "instant_delivery",
    "delivery_bidding",
    "collection",
})


def validate_blackpill_delivery_selections(raw):
    """Validate structure; cart ownership is checked separately."""

    if not isinstance(raw, list) or not 1 <= len(raw) <= 100:
        raise ValueError(
            "Choose a delivery method for every seller."
        )

    selections = {}

    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("Invalid delivery selection.")

        if set(entry) != {
            "seller_id", "method", "delivery_address"
        }:
            raise ValueError("Invalid delivery selection fields.")

        seller_id = entry["seller_id"]
        method = entry["method"]
        address = entry["delivery_address"]

        if type(seller_id) is not int or seller_id <= 0:
            raise ValueError("Invalid seller ID.")

        if seller_id in selections:
            raise ValueError("Duplicate seller delivery selection.")

        # BLACKPILL_DELIVERY_METHOD_TYPE_SAFETY_V1
        if (
            not isinstance(method, str)
            or method not in BLACKPILL_DELIVERY_METHODS
        ):
            raise ValueError("Unsupported delivery method.")

        if method == "collection":
            if address is not None:
                raise ValueError(
                    "Collection must not contain a delivery address."
                )
            address = None
        else:
            if not isinstance(address, str):
                raise ValueError("Delivery address is required.")

            address = address.strip()

            if not 5 <= len(address) <= 500:
                raise ValueError(
                    "Delivery address must contain 5 to 500 characters."
                )

        selections[seller_id] = {
            "method": method,
            "delivery_address": address,
        }

    return selections


@marketplace_bp.route("/checkout", methods=["POST"])
@login_required
def checkout_marketplace_cart():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "Invalid JSON request."
        }), 400

    key = data.get("idempotency_key")

    if (
        not isinstance(key, str)
        or not 1 <= len(key) <= 64
        or not key.isascii()
        or not all(
            char.isalnum() or char in "-_"
            for char in key
        )
    ):
        return jsonify({
            "success": False,
            "error": "Invalid checkout idempotency key."
        }), 400


    try:
        delivery_selections = validate_blackpill_delivery_selections(
            data.get("delivery_selections")
        )
    except ValueError as error:
        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    buyer_id = current_user.id

    try:
        # Serialize checkout operations for this buyer.
        buyer = db.session.execute(
            select(User)
            .where(User.id == buyer_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()

        if buyer is None:
            db.session.rollback()
            return jsonify({
                "success": False,
                "error": "Buyer account not found."
            }), 404

        existing = MarketplaceOrder.query.filter_by(
            buyer_id=buyer_id,
            idempotency_key=key
        ).first()

        if existing is not None:
            original_fulfillments = MarketplaceFulfillment.query.filter_by(
                order_id=existing.id
            ).all()

            original_selections = {
                fulfillment.seller_id: {
                    "method": fulfillment.method,
                    "delivery_address": fulfillment.delivery_address,
                }
                for fulfillment in original_fulfillments
            }

            if original_selections != delivery_selections:
                db.session.rollback()
                return jsonify({
                    "success": False,
                    "error": (
                        "This checkout key was already used with "
                        "different delivery selections."
                    )
                }), 409

            result = serialize_marketplace_order(existing)
            db.session.rollback()

            return jsonify({
                "success": True,
                "already_processed": True,
                "order": result
            }), 200

        cart_items = (
            MarketplaceCartItem.query
            .filter_by(user_id=buyer_id)
            .order_by(MarketplaceCartItem.id.asc())
            .with_for_update()
            .all()
        )

        if not cart_items:
            db.session.rollback()
            return jsonify({
                "success": False,
                "error": "Your shopping cart is empty."
            }), 400

        product_ids = sorted({
            item.product_id
            for item in cart_items
        })

        products = (
            MarketplaceProduct.query
            .filter(MarketplaceProduct.id.in_(product_ids))
            .order_by(MarketplaceProduct.id.asc())
            .with_for_update()
            .all()
        )

        product_map = {
            product.id: product
            for product in products
        }

        prepared = []
        total = Decimal("0.00")

        for cart_item in cart_items:

            product = product_map.get(cart_item.product_id)

            if product is None or product.status != "available":
                db.session.rollback()
                return jsonify({
                    "success": False,
                    "error": "A cart product is no longer available."
                }), 409

            if product.seller_id == buyer_id:
                db.session.rollback()
                return jsonify({
                    "success": False,
                    "error": "You cannot purchase your own listing."
                }), 403

            quantity = cart_item.quantity

            if (
                type(quantity) is not int
                or not 1 <= quantity <= 99
            ):
                db.session.rollback()
                return jsonify({
                    "success": False,
                    "error": "Invalid cart quantity."
                }), 409

            unit_price = Decimal(str(product.price))
            subtotal = unit_price * quantity

            prepared.append({
                "product": product,
                "quantity": quantity,
                "unit_price": unit_price,
                "subtotal": subtotal,
            })

            total += subtotal


        # Validate against seller IDs derived from locked products.
        actual_seller_ids = {
            entry["product"].seller_id
            for entry in prepared
        }

        if set(delivery_selections) != actual_seller_ids:
            db.session.rollback()
            return jsonify({
                "success": False,
                "error": (
                    "Delivery selections must match "
                    "the sellers in your cart."
                )
            }), 400

        if total > Decimal("9999999999.99"):
            db.session.rollback()
            return jsonify({
                "success": False,
                "error": "Order total exceeds the allowed maximum."
            }), 400

        order = MarketplaceOrder(
            buyer_id=buyer_id,
            order_number="BP-" + uuid4().hex.upper(),
            idempotency_key=key,
            total_amount=total,
            currency="ZAR",
            payment_status="unpaid",
        )

        db.session.add(order)

        for entry in prepared:
            product = entry["product"]

            order.items.append(
                MarketplaceOrderItem(
                    product_id=product.id,
                    seller_id=product.seller_id,
                    product_title=product.title,
                    unit_price=entry["unit_price"],
                    quantity=entry["quantity"],
                    subtotal=entry["subtotal"],
                    status="pending",
                )
            )


        db.session.flush()

        # BLACKPILL_CHECKOUT_FULFILLMENT_INTEGRATION_V1
        # Create one fulfillment per seller in the same transaction.
        # Use the buyer's validated seller-specific selections.

        seller_fulfillments = {}

        for order_item in order.items:

            seller_id = order_item.seller_id

            if seller_id not in seller_fulfillments:

                fulfillment = MarketplaceFulfillment(
                    order_id=order.id,
                    seller_id=seller_id,
                    method=delivery_selections[seller_id]["method"],
                    status="pending",
                    delivery_address=delivery_selections[seller_id][
                        "delivery_address"
                    ],
                    delivery_fee=0,
                )

                db.session.add(fulfillment)

                seller_fulfillments[seller_id] = fulfillment

            fulfillment = seller_fulfillments[seller_id]

            fulfillment.items.append(
                MarketplaceFulfillmentItem(
                    order_item=order_item
                )
            )

        db.session.flush()

        for cart_item in cart_items:
            db.session.delete(cart_item)

        db.session.commit()

        # Notify sellers only after the new order is committed.
        # A repeated idempotency key returns earlier without
        # sending another notification.
        seller_ids = {
            entry["product"].seller_id
            for entry in prepared
        }

        notify_marketplace_order_sellers(
            order.id,
            seller_ids,
        )

        return jsonify({
            "success": True,
            "already_processed": False,
            "message": "Order placed successfully.",
            "order": serialize_marketplace_order(order)
        }), 201

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "Checkout conflict. Retry with the same key."
        }), 409

    except Exception:
        db.session.rollback()

        from flask import current_app

        current_app.logger.exception(
            "Marketplace checkout failed."
        )

        return jsonify({
            "success": False,
            "error": "Checkout failed. Please try again."
        }), 500

# ============================================================
# BLACKPILL_BUYER_SELLER_ORDERS_API_V1
# ============================================================


def get_marketplace_reviewed_item_ids(order_ids):
    """Return reviewed order-item IDs for the supplied orders."""
    from sqlalchemy import select
    from .models import MarketplaceOrderItem, MarketplaceReview

    if not order_ids:
        return set()

    rows = db.session.execute(
        select(MarketplaceReview.order_item_id)
        .join(
            MarketplaceOrderItem,
            MarketplaceReview.order_item_id
            == MarketplaceOrderItem.id
        )
        .where(MarketplaceOrderItem.order_id.in_(order_ids))
    ).scalars().all()

    return set(rows)


@marketplace_bp.route("/orders", methods=["GET"])
@login_required
def get_marketplace_buyer_orders():
    """Return orders belonging to the authenticated buyer."""

    orders = (
        MarketplaceOrder.query
        .filter_by(buyer_id=current_user.id)
        .order_by(MarketplaceOrder.created_at.desc())
        .all()
    )

    # BLACKPILL_REVIEW_LOOKUP_RESTORED_V1
    reviewed_item_ids = get_marketplace_reviewed_item_ids(
        [order.id for order in orders]
    )

    return jsonify({
        "success": True,
        "orders": [
            serialize_marketplace_order(
                order,
                reviewed_item_ids=reviewed_item_ids
            )
            for order in orders
        ],
    }), 200


@marketplace_bp.route("/orders/<int:order_id>", methods=["GET"])
@login_required
def get_marketplace_buyer_order(order_id):
    """Return one order, restricted to its buyer."""

    order = MarketplaceOrder.query.filter_by(
        id=order_id,
        buyer_id=current_user.id,
    ).first()

    if order is None:
        return jsonify({
            "success": False,
            "message": "Order not found.",
        }), 404

    reviewed_item_ids = get_marketplace_reviewed_item_ids(
        [order.id]
    )

    return jsonify({
        "success": True,
        "order": serialize_marketplace_order(
            order,
            reviewed_item_ids=reviewed_item_ids
        ),
    }), 200


def serialize_marketplace_seller_order_item(item):
    """Serialize only the authenticated seller's item."""

    order = item.order

    return {
        "id": item.id,
        "order_id": item.order_id,
        "order_number": order.order_number,
        "buyer_id": order.buyer_id,
        "product_id": item.product_id,
        "title": item.product_title,
        "unit_price": str(item.unit_price),
        "quantity": item.quantity,
        "subtotal": str(item.subtotal),
        "currency": order.currency,
        "payment_status": order.payment_status,
        "status": item.status,
        "created_at": (
            item.created_at.isoformat()
            if item.created_at else None
        ),
    }


@marketplace_bp.route("/seller/orders", methods=["GET"])
@login_required
def get_marketplace_seller_orders():
    """Return order items belonging to the authenticated seller."""

    items = (
        MarketplaceOrderItem.query
        .filter_by(seller_id=current_user.id)
        .order_by(MarketplaceOrderItem.created_at.desc())
        .all()
    )

    return jsonify({
        "success": True,
        "orders": [
            serialize_marketplace_seller_order_item(item)
            for item in items
        ],
    }), 200


@marketplace_bp.route(
    "/seller/order-items/<int:item_id>/status",
    methods=["PATCH"],
)
@login_required
def update_marketplace_seller_order_item_status(item_id):
    """Allow sellers to manage only their own order items."""

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "A JSON object is required.",
        }), 400

    new_status = data.get("status")

    if not isinstance(new_status, str):
        return jsonify({
            "success": False,
            "message": "A valid status is required.",
        }), 400

    new_status = new_status.strip().lower()

    allowed_transitions = {
        "pending": {"accepted", "rejected"},
        "accepted": {"completed"},
        "rejected": set(),
        "completed": set(),
    }

    if new_status not in {
        "accepted", "rejected", "completed"
    }:
        return jsonify({
            "success": False,
            "message": "Invalid order item status.",
        }), 400

    try:
        item = db.session.execute(
            select(MarketplaceOrderItem)
            .where(
                MarketplaceOrderItem.id == item_id,
                MarketplaceOrderItem.seller_id == current_user.id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if item is None:
            db.session.rollback()

            return jsonify({
                "success": False,
                "message": "Order item not found.",
            }), 404

        current_status = item.status

        permitted = allowed_transitions.get(
            current_status, set()
        )

        if new_status not in permitted:
            db.session.rollback()

            return jsonify({
                "success": False,
                "message": (
                    f"Cannot change order item status "
                    f"from {current_status} to {new_status}."
                ),
            }), 409

        item.status = new_status

        # Capture the buyer before committing.
        buyer_id = item.order.buyer_id
        order_id = item.order_id
        product_title = item.product_title

        db.session.commit()

        # BLACKPILL_BUYER_ORDER_STATUS_SOCKET_V1
        # Socket.IO notification is best-effort.
        # A notification failure must not undo a committed status update.
        try:
            socketio.emit(
                "marketplace_order_status_updated",
                {
                    "order_id": order_id,
                    "item_id": item.id,
                    "product_title": product_title,
                    "status": new_status,
                },
                to=f"user_{buyer_id}",
            )
        except Exception:
            current_app.logger.exception(
                "Buyer order status notification failed "
                "for order item %s.",
                item.id,
            )

        return jsonify({
            "success": True,
            "message": "Order item status updated.",
            "item": serialize_marketplace_seller_order_item(item),
        }), 200

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Seller order item status update failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to update order item status.",
        }), 500

# END BLACKPILL_BUYER_SELLER_ORDERS_API_V1


# ============================================================
# BLACKPILL_MARKETPLACE_REVIEW_SUBMISSION_API_V1
# ============================================================

@marketplace_bp.route("/reviews", methods=["POST"])
@login_required
def submit_marketplace_review():
    """Submit a review for a completed Marketplace order item."""

    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError

    from .models import (
        MarketplaceOrderItem,
        MarketplaceReview,
    )

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "A JSON object is required."
        }), 400

    order_item_id = data.get("order_item_id")
    product_rating = data.get("product_rating")
    seller_rating = data.get("seller_rating")
    comment = data.get("comment", "")

    def valid_integer(value):
        return type(value) is int

    if (
        not valid_integer(order_item_id)
        or order_item_id <= 0
    ):
        return jsonify({
            "success": False,
            "error": "Invalid order item ID."
        }), 400

    for name, value in (
        ("product_rating", product_rating),
        ("seller_rating", seller_rating),
    ):
        if not valid_integer(value) or not 1 <= value <= 5:
            return jsonify({
                "success": False,
                "error": f"{name} must be an integer between 1 and 5."
            }), 400

    if comment is None:
        comment = ""

    if not isinstance(comment, str):
        return jsonify({
            "success": False,
            "error": "Review comment must be text."
        }), 400

    comment = comment.strip()

    if len(comment) > 2000:
        return jsonify({
            "success": False,
            "error": "Review comment cannot exceed 2000 characters."
        }), 400

    try:
        order_item = db.session.execute(
            select(MarketplaceOrderItem)
            .where(MarketplaceOrderItem.id == order_item_id)
        ).scalar_one_or_none()

        if order_item is None:
            return jsonify({
                "success": False,
                "error": "Order item not found."
            }), 404

        if order_item.order.buyer_id != current_user.id:
            return jsonify({
                "success": False,
                "error": "You cannot review this order item."
            }), 403

        if order_item.seller_id == current_user.id:
            return jsonify({
                "success": False,
                "error": "You cannot review your own product."
            }), 403

        if order_item.status != "completed":
            return jsonify({
                "success": False,
                "error": "Only completed order items can be reviewed."
            }), 400

        existing_review = db.session.execute(
            select(MarketplaceReview)
            .where(
                MarketplaceReview.order_item_id == order_item_id
            )
        ).scalar_one_or_none()

        if existing_review is not None:
            return jsonify({
                "success": False,
                "error": "This order item has already been reviewed."
            }), 409

        review = MarketplaceReview(
            order_item_id=order_item.id,
            product_id=order_item.product_id,
            seller_id=order_item.seller_id,
            buyer_id=current_user.id,
            product_rating=product_rating,
            seller_rating=seller_rating,
            comment=comment or None,
        )

        db.session.add(review)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "Review already exists or violates a database constraint."
        }), 409

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Marketplace review submission failed."
        )

        return jsonify({
            "success": False,
            "error": "Unable to submit review."
        }), 500

    return jsonify({
        "success": True,
        "message": "Review submitted successfully.",
        "review": {
            "id": review.id,
            "order_item_id": review.order_item_id,
            "product_id": review.product_id,
            "seller_id": review.seller_id,
            "buyer_id": review.buyer_id,
            "product_rating": review.product_rating,
            "seller_rating": review.seller_rating,
            "comment": review.comment,
        }
    }), 201



# ================================================================
# BLACKPILL_MARKETPLACE_REVIEWS_DISPLAY_API_V1
# ================================================================

@marketplace_bp.route(
    "/products/<int:product_id>/reviews",
    methods=["GET"]
)
def get_marketplace_product_reviews(product_id):
    """Return public reviews and rating summary for a product."""

    from sqlalchemy import select, func
    from .models import MarketplaceProduct, MarketplaceReview

    if product_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid product ID."
        }), 400

    product = db.session.get(
        MarketplaceProduct,
        product_id
    )

    if product is None:
        return jsonify({
            "success": False,
            "error": "Product not found."
        }), 404

    summary = db.session.execute(
        select(
            func.count(MarketplaceReview.id),
            func.avg(MarketplaceReview.product_rating),
        ).where(
            MarketplaceReview.product_id == product_id
        )
    ).one()

    review_count = int(summary[0] or 0)

    average_rating = (
        round(float(summary[1]), 2)
        if summary[1] is not None
        else None
    )

    reviews = db.session.execute(
        select(MarketplaceReview)
        .where(MarketplaceReview.product_id == product_id)
        .order_by(
            MarketplaceReview.created_at.desc(),
            MarketplaceReview.id.desc()
        )
    ).scalars().all()

    return jsonify({
        "success": True,
        "product_id": product_id,
        "average_product_rating": average_rating,
        "review_count": review_count,
        "reviews": [
            {
                "id": review.id,
                "buyer_id": review.buyer_id,
                "buyer_username": (
                    review.buyer.username
                    if review.buyer is not None
                    else None
                ),
                "product_rating": review.product_rating,
                "seller_rating": review.seller_rating,
                "comment": review.comment,
                "created_at": (
                    review.created_at.isoformat()
                    if review.created_at
                    else None
                ),
                "updated_at": (
                    review.updated_at.isoformat()
                    if review.updated_at
                    else None
                ),
            }
            for review in reviews
        ],
    }), 200


@marketplace_bp.route(
    "/sellers/<int:seller_id>/reviews",
    methods=["GET"]
)
def get_marketplace_seller_reviews(seller_id):
    """Return public seller-service reviews and rating summary."""

    from sqlalchemy import select, func
    from .models import User, MarketplaceReview

    if seller_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid seller ID."
        }), 400

    seller = db.session.get(User, seller_id)

    if seller is None:
        return jsonify({
            "success": False,
            "error": "Seller not found."
        }), 404

    summary = db.session.execute(
        select(
            func.count(MarketplaceReview.id),
            func.avg(MarketplaceReview.seller_rating),
        ).where(
            MarketplaceReview.seller_id == seller_id
        )
    ).one()

    review_count = int(summary[0] or 0)

    average_rating = (
        round(float(summary[1]), 2)
        if summary[1] is not None
        else None
    )

    reviews = db.session.execute(
        select(MarketplaceReview)
        .where(MarketplaceReview.seller_id == seller_id)
        .order_by(
            MarketplaceReview.created_at.desc(),
            MarketplaceReview.id.desc()
        )
    ).scalars().all()

    return jsonify({
        "success": True,
        "seller_id": seller_id,
        "seller_username": seller.username,
        "average_seller_rating": average_rating,
        "review_count": review_count,
        "reviews": [
            {
                "id": review.id,
                "product_id": review.product_id,
                "buyer_id": review.buyer_id,
                "buyer_username": (
                    review.buyer.username
                    if review.buyer is not None
                    else None
                ),
                "product_rating": review.product_rating,
                "seller_rating": review.seller_rating,
                "comment": review.comment,
                "created_at": (
                    review.created_at.isoformat()
                    if review.created_at
                    else None
                ),
                "updated_at": (
                    review.updated_at.isoformat()
                    if review.updated_at
                    else None
                ),
            }
            for review in reviews
        ],
    }), 200

# ============================================================
# BLACKPILL_MARKETPLACE_SELLER_PROFILE_API_V1
# ============================================================

@marketplace_bp.route(
    "/sellers/<int:seller_id>/profile",
    methods=["GET"]
)
@login_required
def get_marketplace_seller_profile(seller_id):
    """Return public Marketplace seller profile information."""

    from sqlalchemy import select, func
    from .models import User, MarketplaceProduct, MarketplaceReview

    if seller_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid seller ID."
        }), 400

    seller = db.session.get(User, seller_id)

    if seller is None:
        return jsonify({
            "success": False,
            "error": "Seller not found."
        }), 404

    products = db.session.execute(
        select(MarketplaceProduct)
        .where(
            MarketplaceProduct.seller_id == seller_id,
            MarketplaceProduct.status == "available"
        )
        .order_by(
            MarketplaceProduct.created_at.desc(),
            MarketplaceProduct.id.desc()
        )
        .limit(50)
    ).scalars().all()

    summary = db.session.execute(
        select(
            func.count(MarketplaceReview.id),
            func.avg(MarketplaceReview.seller_rating)
        )
        .where(
            MarketplaceReview.seller_id == seller_id
        )
    ).one()

    review_count = int(summary[0] or 0)

    average_rating = (
        round(float(summary[1]), 2)
        if summary[1] is not None
        else None
    )

    total_available_listings = db.session.scalar(
        select(func.count(MarketplaceProduct.id))
        .where(
            MarketplaceProduct.seller_id == seller_id,
            MarketplaceProduct.status == "available"
        )
    ) or 0

    return jsonify({
        "success": True,
        "seller": {
            "id": seller.id,
            "username": seller.username,
            "display_name": seller.display_name,
            "bio": seller.bio,
            "profile_picture": seller.profile_picture,
            "joined_at": (
                seller.created_at.isoformat()
                if seller.created_at
                else None
            ),
            "average_seller_rating": average_rating,
            "review_count": review_count,
            "available_listings_count": int(
                total_available_listings
            )
        },
        "products": [
            {
                "id": product.id,
                "seller_id": product.seller_id,
                "title": product.title,
                "description": product.description,
                "price": str(product.price),
                "currency": "ZAR",
                "category": product.category,
                "location": product.location,
                "image_filename": product.image_filename,
                "status": product.status
            }
            for product in products
        ],
        "returned_products_count": len(products)
    }), 200


# ============================================================
# BLACKPILL_SELLER_DASHBOARD_API_V1
# ============================================================

@marketplace_bp.route("/seller/dashboard", methods=["GET"])
@login_required
def get_marketplace_seller_dashboard():
    """Return private business statistics for the current seller."""

    from decimal import Decimal
    from collections import defaultdict
    from sqlalchemy import select, func

    from .models import (
        MarketplaceProduct,
        MarketplaceOrder,
        MarketplaceOrderItem,
        MarketplaceReview,
    )

    seller_id = current_user.id

    products = db.session.execute(
        select(MarketplaceProduct)
        .where(MarketplaceProduct.seller_id == seller_id)
    ).scalars().all()

    items = db.session.execute(
        select(MarketplaceOrderItem)
        .where(MarketplaceOrderItem.seller_id == seller_id)
        .order_by(MarketplaceOrderItem.created_at.desc())
    ).scalars().all()

    reviews_summary = db.session.execute(
        select(
            func.count(MarketplaceReview.id),
            func.avg(MarketplaceReview.seller_rating),
        )
        .where(MarketplaceReview.seller_id == seller_id)
    ).one()

    review_count = int(reviews_summary[0] or 0)

    average_rating = (
        round(float(reviews_summary[1]), 2)
        if reviews_summary[1] is not None
        else None
    )

    status_counts = {
        "pending": 0,
        "accepted": 0,
        "rejected": 0,
        "completed": 0,
    }

    confirmed_revenue = Decimal("0.00")
    pending_order_value = Decimal("0.00")

    order_ids = set()

    product_stats = defaultdict(
        lambda: {
            "completed_sales": 0,
            "units_sold": 0,
            "confirmed_revenue": Decimal("0.00"),
        }
    )

    for item in items:

        order_ids.add(item.order_id)

        if item.status in status_counts:
            status_counts[item.status] += 1

        order = item.order

        if order is None:
            continue

        if item.status in {"pending", "accepted"}:
            pending_order_value += item.subtotal

        if item.status == "completed":

            product_stats[item.product_id][
                "completed_sales"
            ] += 1

            product_stats[item.product_id][
                "units_sold"
            ] += item.quantity

            if order.payment_status == "paid":

                confirmed_revenue += item.subtotal

                product_stats[item.product_id][
                    "confirmed_revenue"
                ] += item.subtotal

    product_performance = []

    for product in products:

        stats = product_stats[product.id]

        product_performance.append({
            "product_id": product.id,
            "title": product.title,
            "status": product.status,
            "price": str(product.price),
            "completed_sales": stats["completed_sales"],
            "units_sold": stats["units_sold"],
            "confirmed_revenue": str(
                stats["confirmed_revenue"].quantize(
                    Decimal("0.01")
                )
            ),
        })

    product_performance.sort(
        key=lambda product: (
            Decimal(product["confirmed_revenue"]),
            product["completed_sales"],
        ),
        reverse=True,
    )

    active_listings = sum(
        1 for product in products
        if product.status == "available"
    )

    return jsonify({
        "success": True,
        "seller_id": seller_id,
        "currency": "ZAR",

        "summary": {
            "total_orders": len(order_ids),

            "pending_orders": status_counts["pending"],

            "accepted_orders": status_counts["accepted"],

            "rejected_orders": status_counts["rejected"],

            "completed_sales": status_counts["completed"],

            "confirmed_revenue": str(
                confirmed_revenue.quantize(
                    Decimal("0.01")
                )
            ),

            "pending_order_value": str(
                pending_order_value.quantize(
                    Decimal("0.01")
                )
            ),

            "active_listings": active_listings,

            "total_listings": len(products),

            "average_seller_rating": average_rating,

            "review_count": review_count,
        },

        "product_performance": product_performance,
    }), 200


# ============================================================
# BLACKPILL_SELLER_ANALYTICS_API_V1
# ============================================================

@marketplace_bp.route("/seller/analytics", methods=["GET"])
@login_required
def get_marketplace_seller_analytics():
    """Private seller analytics grouped by original order dates."""

    from collections import Counter, defaultdict
    from datetime import datetime, timedelta, timezone
    from decimal import Decimal
    from sqlalchemy import select

    from .models import (
        MarketplaceOrder,
        MarketplaceOrderItem,
        MarketplaceReview,
    )

    seller_id = current_user.id
    now = datetime.now(timezone.utc)

    items = db.session.execute(
        select(MarketplaceOrderItem)
        .where(MarketplaceOrderItem.seller_id == seller_id)
        .order_by(MarketplaceOrderItem.created_at.desc())
    ).scalars().all()

    reviews = db.session.execute(
        select(MarketplaceReview)
        .where(MarketplaceReview.seller_id == seller_id)
    ).scalars().all()

    status_counts = {
        "pending": 0,
        "accepted": 0,
        "rejected": 0,
        "completed": 0,
    }

    daily = defaultdict(
        lambda: {
            "completed_sales": 0,
            "units_sold": 0,
            "confirmed_revenue": Decimal("0.00"),
        }
    )

    weekly = defaultdict(
        lambda: {
            "completed_sales": 0,
            "units_sold": 0,
            "confirmed_revenue": Decimal("0.00"),
        }
    )

    monthly = defaultdict(
        lambda: {
            "completed_sales": 0,
            "units_sold": 0,
            "confirmed_revenue": Decimal("0.00"),
        }
    )

    products = defaultdict(
        lambda: {
            "title": "",
            "completed_sales": 0,
            "units_sold": 0,
            "confirmed_revenue": Decimal("0.00"),
        }
    )

    buyer_orders = defaultdict(set)

    total_revenue = Decimal("0.00")
    completed_sales = 0
    completed_units = 0

    def money(value):
        return str(Decimal(value).quantize(Decimal("0.01")))

    def normalize_datetime(value):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    for item in items:

        if item.status in status_counts:
            status_counts[item.status] += 1

        order = item.order

        if order is None:
            continue

        buyer_orders[order.buyer_id].add(order.id)

        if item.status != "completed":
            continue

        completed_sales += 1
        completed_units += item.quantity

        product = products[item.product_id]

        product["title"] = item.product_title
        product["completed_sales"] += 1
        product["units_sold"] += item.quantity

        # Revenue requires BOTH a completed item and paid order.
        revenue = (
            item.subtotal
            if order.payment_status == "paid"
            else Decimal("0.00")
        )

        total_revenue += revenue
        product["confirmed_revenue"] += revenue

        # Historical grouping uses original order placement date.
        # It is NOT a payment or completion timestamp.
        placed_at = normalize_datetime(order.created_at)

        day_key = placed_at.date().isoformat()

        week_start = (
            placed_at.date()
            - timedelta(days=placed_at.weekday())
        )
        week_key = week_start.isoformat()

        month_key = placed_at.strftime("%Y-%m")

        for bucket in (
            daily[day_key],
            weekly[week_key],
            monthly[month_key],
        ):
            bucket["completed_sales"] += 1
            bucket["units_sold"] += item.quantity
            bucket["confirmed_revenue"] += revenue

    def format_bucket(key, value):
        return {
            "period": key,
            "completed_sales": value["completed_sales"],
            "units_sold": value["units_sold"],
            "confirmed_revenue": money(
                value["confirmed_revenue"]
            ),
        }

    def build_daily():
        result = []
        for offset in range(29, -1, -1):
            key = (
                now.date() - timedelta(days=offset)
            ).isoformat()
            result.append(format_bucket(key, daily[key]))
        return result

    def build_weekly():
        result = []

        current_week = (
            now.date()
            - timedelta(days=now.weekday())
        )

        for offset in range(11, -1, -1):
            key = (
                current_week - timedelta(weeks=offset)
            ).isoformat()
            result.append(format_bucket(key, weekly[key]))

        return result

    def build_monthly():
        result = []

        for offset in range(11, -1, -1):
            year = now.year
            month = now.month - offset

            while month <= 0:
                month += 12
                year -= 1

            key = f"{year:04d}-{month:02d}"

            result.append(format_bucket(key, monthly[key]))

        return result

    best_sellers = []

    for product_id, stats in products.items():

        best_sellers.append({
            "product_id": product_id,
            "title": stats["title"],
            "completed_sales": stats["completed_sales"],
            "units_sold": stats["units_sold"],
            "confirmed_revenue": money(
                stats["confirmed_revenue"]
            ),
        })

    best_sellers.sort(
        key=lambda row: (
            row["units_sold"],
            Decimal(row["confirmed_revenue"]),
            row["completed_sales"],
        ),
        reverse=True,
    )

    rating_counts = {
        str(rating): 0
        for rating in range(1, 6)
    }

    for review in reviews:
        key = str(review.seller_rating)
        if key in rating_counts:
            rating_counts[key] += 1

    unique_customers = len(buyer_orders)

    repeat_customers = sum(
        1
        for order_ids in buyer_orders.values()
        if len(order_ids) >= 2
    )

    average_rating = (
        round(
            sum(review.seller_rating for review in reviews)
            / len(reviews),
            2,
        )
        if reviews
        else None
    )

    return jsonify({
        "success": True,
        "seller_id": seller_id,
        "currency": "ZAR",
        "date_basis": "original_order_created_at_utc",
        "revenue_rule": "completed_items_in_paid_orders",
        "summary": {
            "completed_sales": completed_sales,
            "completed_units": completed_units,
            "confirmed_revenue": money(total_revenue),
            "unique_customers": unique_customers,
            "repeat_customers": repeat_customers,
            "review_count": len(reviews),
            "average_seller_rating": average_rating,
        },
        "sales_trends": {
            "daily": build_daily(),
            "weekly": build_weekly(),
            "monthly": build_monthly(),
        },
        "best_selling_products": best_sellers[:10],
        "order_status_distribution": status_counts,
        "rating_distribution": rating_counts,
    }), 200


# ============================================================
# BLACKPILL_SELLER_FINANCIAL_API_V1
# ============================================================

@marketplace_bp.route("/seller/financials", methods=["GET"])
@login_required
def get_marketplace_seller_financials():
    """Return read-only financial records for the logged-in seller."""

    from collections import defaultdict
    from decimal import Decimal
    from datetime import timezone
    from sqlalchemy import select

    from .models import MarketplaceOrderItem

    seller_id = current_user.id

    items = db.session.execute(
        select(MarketplaceOrderItem)
        .where(MarketplaceOrderItem.seller_id == seller_id)
        .order_by(
            MarketplaceOrderItem.created_at.desc(),
            MarketplaceOrderItem.id.desc(),
        )
    ).scalars().all()

    zero = Decimal("0.00")

    confirmed_revenue = zero
    outstanding_completed_value = zero
    open_order_value = zero
    rejected_order_value = zero

    completed_sales = 0
    completed_units = 0

    monthly = defaultdict(lambda: Decimal("0.00"))
    transactions = []

    def money(value):
        return str(
            Decimal(value).quantize(Decimal("0.01"))
        )

    def utc_datetime(value):
        if value is None:
            return None

        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    for item in items:

        order = item.order

        if order is None:
            continue

        amount = Decimal(str(item.subtotal))
        status = item.status
        payment_status = order.payment_status

        if status == "completed":

            completed_sales += 1
            completed_units += item.quantity

            if payment_status == "paid":

                confirmed_revenue += amount

                placed_at = utc_datetime(order.created_at)

                if placed_at is not None:
                    month_key = placed_at.strftime("%Y-%m")
                    monthly[month_key] += amount

            else:
                outstanding_completed_value += amount

        elif status in ("pending", "accepted"):

            open_order_value += amount

        elif status == "rejected":

            rejected_order_value += amount

        transactions.append({
            "order_id": order.id,
            "order_number": order.order_number,
            "order_item_id": item.id,
            "product_id": item.product_id,
            "product_title": item.product_title,
            "quantity": item.quantity,
            "unit_price": money(item.unit_price),
            "subtotal": money(amount),
            "item_status": status,
            "payment_status": payment_status,
            "order_created_at": (
                utc_datetime(order.created_at).isoformat()
                if order.created_at is not None
                else None
            ),
        })

    monthly_earnings = [
        {
            "month": month,
            "confirmed_revenue": money(amount),
        }
        for month, amount in sorted(monthly.items())
    ]

    return jsonify({
        "success": True,
        "seller_id": seller_id,
        "currency": "ZAR",
        "date_basis": "original_order_created_at_utc",
        "revenue_rule": "completed_items_in_paid_orders",
        "payout_tracking_available": False,
        "summary": {
            "confirmed_revenue": money(confirmed_revenue),
            "outstanding_completed_value": money(
                outstanding_completed_value
            ),
            "open_order_value": money(open_order_value),
            "rejected_order_value": money(rejected_order_value),
            "completed_sales": completed_sales,
            "completed_units": completed_units,
        },
        "monthly_earnings": monthly_earnings,
        "transaction_history": transactions,
    }), 200

# ============================================================
# BLACKPILL_SELLER_PAYOUT_BALANCE_API_V1
# ============================================================

@marketplace_bp.route("/seller/payout-balance", methods=["GET"])
@login_required
def get_marketplace_seller_payout_balance():
    """Read-only seller payout balance in ZAR."""

    from decimal import Decimal
    from sqlalchemy import select

    from .models import (
        MarketplaceOrderItem,
        MarketplaceSellerPayout,
        MarketplaceSellerPayoutItem,
    )

    seller_id = current_user.id
    zero = Decimal("0.00")

    def money(value):
        return str(
            Decimal(str(value)).quantize(Decimal("0.01"))
        )

    eligible_items = db.session.execute(
        select(MarketplaceOrderItem)
        .where(
            MarketplaceOrderItem.seller_id == seller_id,
            MarketplaceOrderItem.status == "completed",
        )
    ).scalars().all()

    confirmed_earnings = zero
    eligible_item_ids = set()

    for item in eligible_items:
        order = item.order

        if order is None:
            continue

        if order.payment_status != "paid":
            continue

        confirmed_earnings += Decimal(str(item.subtotal))
        eligible_item_ids.add(item.id)

    payout_items = db.session.execute(
        select(MarketplaceSellerPayoutItem)
        .join(
            MarketplaceSellerPayout,
            MarketplaceSellerPayoutItem.payout_id
            == MarketplaceSellerPayout.id,
        )
        .where(
            MarketplaceSellerPayout.seller_id == seller_id,
            MarketplaceSellerPayoutItem.reservation_status.in_(
                ("reserved", "settled")
            ),
        )
    ).scalars().all()

    reserved_balance = zero
    settled_balance = zero

    for payout_item in payout_items:

        amount = Decimal(str(payout_item.amount))

        if payout_item.reservation_status == "reserved":
            reserved_balance += amount

        elif payout_item.reservation_status == "settled":
            settled_balance += amount

    available_balance = (
        confirmed_earnings
        - reserved_balance
        - settled_balance
    )

    # A negative balance signals inconsistent financial
    # state, such as refunds after funds were allocated.
    # Do not report negative funds as withdrawable.
    withdrawable_balance = max(
        available_balance,
        zero
    )

    return jsonify({
        "success": True,
        "seller_id": seller_id,
        "currency": "ZAR",
        "revenue_rule": "completed_items_in_paid_orders",
        "confirmed_earnings": money(confirmed_earnings),
        "reserved_balance": money(reserved_balance),
        "settled_balance": money(settled_balance),
        "available_balance": money(withdrawable_balance),
        "balance_shortfall": money(
            max(-available_balance, zero)
        ),
        "payout_requests_enabled": False,
        "automatic_bank_transfers_enabled": False,
    }), 200


# ============================================================
# BLACKPILL_PAYMENT_INITIALIZATION_API_V1
#
# TEST-ONLY PAYMENT INITIALIZATION FOUNDATION.
#
# No external payment provider is contacted.
# No order is marked as paid.
# No refund or seller withdrawal is initiated.
#
# Disabled by default.
# ============================================================

@marketplace_bp.route(
    "/payments/initialize",
    methods=["POST"],
)
@login_required
def initialize_marketplace_payment():
    from decimal import Decimal
    from uuid import uuid4

    from flask import current_app, jsonify, request
    from flask_login import current_user
    from sqlalchemy import select

    from .extensions import db
    from .models import (
        MarketplaceOrder,
        MarketplacePaymentTransaction,
    )

    if (
        current_app.config.get(
            "BLACKPILL_TEST_PAYMENT_INITIALIZATION_ENABLED",
            False,
        )
        is not True
    ):
        return jsonify({
            "success": False,
            "error": "Payment initialization is not enabled.",
        }), 503

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "A JSON request is required.",
        }), 400

    # The buyer supplies only the order ID.
    # Amount, currency, provider and payment status
    # are never trusted from the request body.
    if set(data.keys()) != {"order_id"}:
        return jsonify({
            "success": False,
            "error": "Only order_id is accepted.",
        }), 400

    order_id = data["order_id"]

    if (
        isinstance(order_id, bool)
        or not isinstance(order_id, int)
        or order_id <= 0
    ):
        return jsonify({
            "success": False,
            "error": "Invalid order_id.",
        }), 400

    buyer_id = int(current_user.id)

    try:
        # Lock the order to serialize concurrent attempts
        # against the same order.
        order = db.session.execute(
            select(MarketplaceOrder)
            .where(
                MarketplaceOrder.id == order_id,
                MarketplaceOrder.buyer_id == buyer_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()

        if order is None:
            db.session.rollback()

            return jsonify({
                "success": False,
                "error": "Order not found.",
            }), 404

        if order.payment_status != "unpaid":
            db.session.rollback()

            return jsonify({
                "success": False,
                "error": "Order is not eligible for payment.",
            }), 409

        amount = Decimal(str(order.total_amount))

        if (
            amount <= Decimal("0.00")
            or amount > Decimal("9999999999.99")
            or order.currency != "ZAR"
        ):
            db.session.rollback()

            return jsonify({
                "success": False,
                "error": "Invalid order payment details.",
            }), 409

        provider = "test_manual"

        # BLACKPILL_PAYMENT_DUPLICATE_PENDING_GUARD_V1
        # Detect multiple pending attempts before reusing one.
        existing_payments = db.session.execute(
            select(MarketplacePaymentTransaction)
            .where(
                MarketplacePaymentTransaction.order_id
                == order.id,
                MarketplacePaymentTransaction.buyer_id
                == buyer_id,
                MarketplacePaymentTransaction.provider
                == provider,
                MarketplacePaymentTransaction.status
                == "pending",
            )
            .order_by(
                MarketplacePaymentTransaction.id.desc()
            )
            .limit(2)
            .with_for_update()
        ).scalars().all()

        if len(existing_payments) > 1:
            db.session.rollback()

            return jsonify({
                "success": False,
                "error": (
                    "Multiple pending payment attempts detected. "
                    "Payment initialization cannot continue."
                ),
            }), 409

        existing = (
            existing_payments[0]
            if existing_payments
            else None
        )

        if existing is not None:
            # BLACKPILL_PAYMENT_REFERENCE_VALIDATION_V1
            # Reject malformed references before reusing an attempt.
            reference = existing.transaction_reference

            if (
                not isinstance(reference, str)
                or not reference.startswith("BP-PAY-")
                or len(reference) != 39
                or not all(
                    character in "0123456789ABCDEF"
                    for character in reference[7:]
                )
            ):
                db.session.rollback()

                return jsonify({
                    "success": False,
                    "error": (
                        "Existing payment attempt has "
                        "an invalid transaction reference."
                    ),
                }), 409

            # Do not reuse an attempt whose stored financial
            # details disagree with the current order.
            if (
                Decimal(str(existing.amount)) != amount
                or existing.currency != order.currency
            ):
                db.session.rollback()

                return jsonify({
                    "success": False,
                    "error": (
                        "Existing payment attempt has "
                        "inconsistent financial details."
                    ),
                }), 409

            response = {
                "success": True,
                "already_initialized": True,
                "payment_id": existing.id,
                "order_id": order.id,
                "transaction_reference": (
                    existing.transaction_reference
                ),
                "amount": str(existing.amount),
                "currency": existing.currency,
                "status": existing.status,
                "provider": existing.provider,
                "payment_processing_enabled": False,
                "payment_url": None,
            }

            db.session.rollback()

            return jsonify(response), 200

        payment = MarketplacePaymentTransaction(
            order_id=order.id,
            buyer_id=buyer_id,
            provider=provider,
            amount=amount,
            currency="ZAR",
            status="pending",
            transaction_reference=(
                "BP-PAY-" + uuid4().hex.upper()
            ),
        )

        db.session.add(payment)
        db.session.flush()

        response = {
            "success": True,
            "already_initialized": False,
            "payment_id": payment.id,
            "order_id": order.id,
            "transaction_reference": (
                payment.transaction_reference
            ),
            "amount": str(payment.amount),
            "currency": payment.currency,
            "status": payment.status,
            "provider": payment.provider,
            "payment_processing_enabled": False,
            "payment_url": None,
        }

        # Capture immutable payment identity before commit.
        expected_payment_id = response["payment_id"]
        expected_reference = response["transaction_reference"]
        expected_order_id = response["order_id"]
        expected_buyer_id = buyer_id

        try:
            db.session.commit()

        except Exception:
            current_app.logger.exception(
                "Marketplace payment commit outcome is uncertain."
            )

            # Release the original scoped session before recovery.
            cleanup_failed = False

            try:
                db.session.rollback()
            except Exception:
                cleanup_failed = True
                current_app.logger.exception(
                    "Marketplace payment rollback failed."
                )

            try:
                db.session.remove()
            except Exception:
                cleanup_failed = True
                current_app.logger.exception(
                    "Marketplace payment session removal failed."
                )

            if cleanup_failed:
                return jsonify({
                    "success": False,
                    "error": "Payment initialization outcome is uncertain.",
                }), 500

            try:
                from .services.marketplace_payment_recovery_identity_session import (
                    recover_expected_payment,
                )

                recovery = recover_expected_payment(
                    engine=db.engines[None],
                    order_model=MarketplaceOrder,
                    payment_model=MarketplacePaymentTransaction,
                    order_id=expected_order_id,
                    buyer_id=expected_buyer_id,
                    expected_transaction_reference=expected_reference,
                    expected_payment_id=expected_payment_id,
                )

                if (
                    recovery.recovered is True
                    and recovery.status == "identity_verified"
                    and recovery.payment_id == expected_payment_id
                    and recovery.transaction_reference == expected_reference
                ):
                    return jsonify(response), 201

            except Exception:
                current_app.logger.exception(
                    "Marketplace payment recovery failed."
                )

            return jsonify({
                "success": False,
                "error": "Payment initialization outcome is uncertain.",
            }), 500

        return jsonify(response), 201

    except Exception:
        try:
            db.session.rollback()
        except Exception:
            current_app.logger.exception(
                "Marketplace payment outer rollback failed."
            )

        current_app.logger.exception(
            "Marketplace test payment initialization failed."
        )

        return jsonify({
            "success": False,
            "error": "Payment initialization failed.",
        }), 500



# BLACKPILL_DRIVER_REGISTRATION_API_V1

from sqlalchemy.exc import IntegrityError as DriverIntegrityError

from .models import MarketplaceDriver


BLACKPILL_DRIVER_VEHICLE_TYPES = frozenset({
    "motorcycle",
    "car",
    "bakkie",
    "van",
    "truck",
    "bicycle",
})


def serialize_blackpill_driver(driver):
    """Return non-sensitive driver profile information."""

    return {
        "id": driver.id,
        "vehicle_type": driver.vehicle_type,
        "vehicle_registration": driver.vehicle_registration,
        "verification_status": driver.verification_status,
        "is_available": driver.is_available,
        "created_at": (
            driver.created_at.isoformat()
            if driver.created_at else None
        ),
    }


@marketplace_bp.route(
    "/drivers/register",
    methods=["POST"],
)
@login_required
def register_marketplace_driver():
    """
    Register the authenticated user as an independent driver.

    Approval and dispatch are separate administrative workflows.
    """

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "A JSON object is required.",
        }), 400

    allowed_fields = {
        "vehicle_type",
        "vehicle_registration",
    }

    if set(data) != allowed_fields:
        return jsonify({
            "success": False,
            "error": (
                "Provide vehicle_type and "
                "vehicle_registration only."
            ),
        }), 400

    vehicle_type = data.get("vehicle_type")
    vehicle_registration = data.get("vehicle_registration")

    if (
        not isinstance(vehicle_type, str)
        or vehicle_type not in BLACKPILL_DRIVER_VEHICLE_TYPES
    ):
        return jsonify({
            "success": False,
            "error": "Unsupported vehicle type.",
        }), 400

    if vehicle_registration is not None:
        if not isinstance(vehicle_registration, str):
            return jsonify({
                "success": False,
                "error": "Invalid vehicle registration.",
            }), 400

        vehicle_registration = vehicle_registration.strip()

        if not vehicle_registration:
            vehicle_registration = None

        elif len(vehicle_registration) > 30:
            return jsonify({
                "success": False,
                "error": (
                    "Vehicle registration cannot exceed "
                    "30 characters."
                ),
            }), 400

    if (
        vehicle_type != "bicycle"
        and vehicle_registration is None
    ):
        return jsonify({
            "success": False,
            "error": (
                "Vehicle registration is required "
                "for motor vehicles."
            ),
        }), 400

    existing = MarketplaceDriver.query.filter_by(
        user_id=current_user.id
    ).first()

    if existing is not None:
        return jsonify({
            "success": False,
            "error": "You already have a driver profile.",
        }), 409

    driver = MarketplaceDriver(
        user_id=current_user.id,
        vehicle_type=vehicle_type,
        vehicle_registration=vehicle_registration,
        verification_status="pending",
        is_available=False,
    )

    try:
        db.session.add(driver)
        db.session.commit()

    except DriverIntegrityError:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": "You already have a driver profile.",
        }), 409

    except Exception:
        db.session.rollback()

        from flask import current_app

        current_app.logger.exception(
            "Marketplace driver registration failed."
        )

        return jsonify({
            "success": False,
            "error": "Driver registration failed.",
        }), 500

    return jsonify({
        "success": True,
        "message": (
            "Driver registration submitted. "
            "Administrator verification is required."
        ),
        "driver": serialize_blackpill_driver(driver),
    }), 201


@marketplace_bp.route(
    "/drivers/me",
    methods=["GET"],
)
@login_required
def get_my_marketplace_driver_profile():
    """Return only the authenticated user's driver profile."""

    driver = MarketplaceDriver.query.filter_by(
        user_id=current_user.id
    ).first()

    if driver is None:
        return jsonify({
            "success": False,
            "error": "Driver profile not found.",
        }), 404

    return jsonify({
        "success": True,
        "driver": serialize_blackpill_driver(driver),
    }), 200


# ============================================================
# BLACKPILL_DRIVER_AVAILABILITY_API_V1
# Independent Driver Online / Offline Availability
# ============================================================

@marketplace_bp.route(
    "/drivers/availability",
    methods=["PATCH"],
)
@login_required
def update_marketplace_driver_availability():
    """
    Allow a registered driver to change their own availability.

    Only approved drivers may become available.

    Pending, rejected and suspended drivers may only
    remain offline.

    PostgreSQL row-level locking serializes availability
    changes with administrator verification updates.
    """

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "A JSON object is required.",
        }), 400

    if set(data) != {"is_available"}:
        return jsonify({
            "success": False,
            "error": (
                "Provide is_available only."
            ),
        }), 400

    requested_availability = data["is_available"]

    if type(requested_availability) is not bool:
        return jsonify({
            "success": False,
            "error": (
                "is_available must be a JSON boolean."
            ),
        }), 400

    driver = (
        db.session.query(MarketplaceDriver)
        .filter_by(user_id=current_user.id)
        .with_for_update()
        .first()
    )

    if driver is None:
        return jsonify({
            "success": False,
            "error": "Driver profile not found.",
        }), 404

    if (
        requested_availability
        and driver.verification_status != "approved"
    ):
        return jsonify({
            "success": False,
            "error": (
                "Only approved drivers can go online."
            ),
            "verification_status": driver.verification_status,
        }), 403

    driver.is_available = requested_availability

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()

        from flask import current_app

        current_app.logger.exception(
            "Driver availability update failed."
        )

        return jsonify({
            "success": False,
            "error": "Could not update driver availability.",
        }), 500

    return jsonify({
        "success": True,
        "message": (
            "Driver is now online."
            if driver.is_available
            else "Driver is now offline."
        ),
        "driver": serialize_blackpill_driver(driver),
    }), 200


# CANDY_PAYSTACK_TEST_INITIALIZATION_ROUTE_V1

@marketplace_bp.route(
    "/payments/paystack-test/initialize",
    methods=["POST"],
)
@login_required

def initialize_marketplace_paystack_test():
    # CANDY_PAYSTACK_CHECKOUT_RECOVERY_V1

    from datetime import datetime, timezone
    from decimal import Decimal
    from urllib.parse import urlsplit
    from uuid import uuid4

    from flask import current_app, jsonify, request
    from flask_login import current_user
    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError

    from .extensions import db
    from .models import (
        MarketplaceOrder,
        MarketplacePaymentTransaction,
    )
    from .services.marketplace_paystack_test_initialization import (
        initialize_paystack_test_transaction,
    )

    def respond(message, code):
        return jsonify({
            "success": False,
            "error": message,
        }), code

    def valid_checkout_url(value):
        if not isinstance(value, str):
            return False

        if len(value) > 2048 or value != value.strip():
            return False

        try:
            parsed = urlsplit(value)

            return (
                parsed.scheme == "https"
                and parsed.hostname == "checkout.paystack.com"
                and parsed.port in (None, 443)
                and parsed.username is None
                and parsed.password is None
                and bool(parsed.path)
                and not parsed.fragment
                and not any(
                    ord(character) < 32
                    for character in value
                )
            )
        except ValueError:
            return False

    if current_app.config.get(
        "CANDY_PAYSTACK_TEST_PAYMENTS_ENABLED",
        False,
    ) is not True:
        return respond(
            "Paystack test payments are disabled.",
            503,
        )

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or set(data) != {"order_id"}:
        return respond("Only order_id is accepted.", 400)

    order_id = data["order_id"]

    if type(order_id) is not int or order_id <= 0:
        return respond("Invalid order identifier.", 400)

    try:
        buyer_id = int(current_user.id)
    except (TypeError, ValueError, AttributeError):
        return respond("Invalid buyer identity.", 403)

    if buyer_id <= 0:
        return respond("Invalid buyer identity.", 403)

    # Phase 1: Claim initialization under database locks.
    # No provider request is made while locks are held.
    try:
        order = db.session.execute(
            select(MarketplaceOrder)
            .where(
                MarketplaceOrder.id == order_id,
                MarketplaceOrder.buyer_id == buyer_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if order is None:
            db.session.rollback()
            return respond("Order not found.", 404)

        if (
            order.payment_status != "unpaid"
            or order.currency != "ZAR"
        ):
            db.session.rollback()
            return respond("Order is not eligible.", 409)

        amount = Decimal(str(order.total_amount))

        if (
            not amount.is_finite()
            or amount <= 0
            or amount > Decimal("9999999999.99")
            or amount * 100 != (amount * 100).to_integral_value()
        ):
            db.session.rollback()
            return respond("Invalid order amount.", 409)

        existing = db.session.execute(
            select(MarketplacePaymentTransaction)
            .where(
                MarketplacePaymentTransaction.order_id == order.id,
                MarketplacePaymentTransaction.provider == "paystack",
                MarketplacePaymentTransaction.status == "pending",
            )
            .with_for_update()
        ).scalars().all()

        if len(existing) > 1:
            db.session.rollback()
            return respond("Conflicting pending payments.", 409)

        if existing:
            payment = existing[0]

            if (
                payment.buyer_id != buyer_id
                or payment.currency != "ZAR"
                or Decimal(str(payment.amount)) != amount
            ):
                db.session.rollback()
                return respond("Existing payment mismatch.", 409)

            state = payment.initialization_status

            if state == "initialized":
                if (
                    payment.initialized_at is None
                    or not valid_checkout_url(
                        payment.authorization_url
                    )
                ):
                    db.session.rollback()
                    return respond(
                        "Stored checkout requires reconciliation.",
                        409,
                    )

                result = {
                    "success": True,
                    "payment_id": payment.id,
                    "order_id": order_id,
                    "transaction_reference":
                        payment.transaction_reference,
                    "amount": str(amount),
                    "currency": "ZAR",
                    "provider": "paystack",
                    "already_initialized": True,
                    "payment_processing_enabled": True,
                    "payment_url": payment.authorization_url,
                    "status": "pending",
                }

                db.session.rollback()
                return jsonify(result), 200

            if state == "initializing":
                db.session.rollback()
                return respond(
                    "Initialization in progress or awaiting "
                    "provider reconciliation.",
                    409,
                )

            if state == "failed":
                db.session.rollback()
                return respond(
                    "Previous initialization requires "
                    "provider reconciliation.",
                    409,
                )

            if state != "not_started":
                db.session.rollback()
                return respond(
                    "Unknown initialization state.",
                    409,
                )

            if (
                payment.authorization_url is not None
                or payment.initialized_at is not None
            ):
                db.session.rollback()
                return respond(
                    "Inconsistent initialization record.",
                    409,
                )

        else:
            payment = MarketplacePaymentTransaction(
                order_id=order.id,
                buyer_id=buyer_id,
                provider="paystack",
                amount=amount,
                currency="ZAR",
                status="pending",
                transaction_reference=(
                    "BP-PAY-" + uuid4().hex.upper()
                ),
                initialization_status="not_started",
            )

            db.session.add(payment)
            db.session.flush()

        email = current_user.email

        if not isinstance(email, str) or not email.strip():
            db.session.rollback()
            return respond("Buyer email unavailable.", 409)

        # Claim before sending the external request.
        payment.initialization_status = "initializing"

        payment_id = payment.id
        reference = payment.transaction_reference

        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return respond(
            "Concurrent initialization detected.",
            409,
        )

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Paystack initialization database error."
        )
        return respond("Payment initialization failed.", 500)

    # Phase 2: Contact Paystack after committing the claim.
    try:
        initialized = initialize_paystack_test_transaction(
            email=email,
            amount=amount,
            transaction_reference=reference,
        )

        checkout_url = initialized.authorization_url

        if not valid_checkout_url(checkout_url):
            raise ValueError(
                "Invalid Paystack checkout URL."
            )

        if initialized.transaction_reference != reference:
            raise ValueError(
                "Paystack transaction reference mismatch."
            )

    except Exception:
        current_app.logger.exception(
            "Paystack initialization outcome uncertain."
        )

        # Deliberately leave the state as 'initializing'.
        # The provider may have accepted the request.
        return respond(
            "Checkout initialization outcome is uncertain. "
            "Reconciliation is required before retrying.",
            502,
        )

    # Phase 3: Persist checkout details atomically.
    try:
        order = db.session.execute(
            select(MarketplaceOrder)
            .where(MarketplaceOrder.id == order_id)
            .with_for_update()
        ).scalar_one_or_none()

        if order is None:
            db.session.rollback()
            return respond("Order not found.", 409)

        payment = db.session.execute(
            select(MarketplacePaymentTransaction)
            .where(
                MarketplacePaymentTransaction.id == payment_id
            )
            .with_for_update()
        ).scalar_one_or_none()

        if (
            payment is None
            or order.buyer_id != buyer_id
            or order.payment_status != "unpaid"
            or order.currency != "ZAR"
            or Decimal(str(order.total_amount)) != amount
            or payment.order_id != order_id
            or payment.buyer_id != buyer_id
            or payment.provider != "paystack"
            or payment.status != "pending"
            or payment.currency != "ZAR"
            or Decimal(str(payment.amount)) != amount
            or payment.transaction_reference != reference
            or payment.initialization_status != "initializing"
            or payment.authorization_url is not None
        ):
            db.session.rollback()
            return respond(
                "Payment state changed during initialization.",
                409,
            )

        payment.authorization_url = checkout_url
        payment.initialized_at = datetime.now(timezone.utc)
        payment.initialization_status = "initialized"

        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Unable to persist Paystack checkout."
        )
        return respond(
            "Checkout persistence failed. "
            "Reconciliation is required.",
            500,
        )

    return jsonify({
        "success": True,
        "payment_id": payment_id,
        "order_id": order_id,
        "transaction_reference": reference,
        "amount": str(amount),
        "currency": "ZAR",
        "provider": "paystack",
        "already_initialized": False,
        "payment_processing_enabled": True,
        "payment_url": checkout_url,
        "status": "pending",
    }), 201



# END CANDY_PAYSTACK_TEST_INITIALIZATION_ROUTE_V1


# CANDY_PAYSTACK_CONFIRMATION_ROUTE_V1

@marketplace_bp.route(
    "/payments/paystack-test/confirm",
    methods=["POST"],
)
@login_required

def confirm_marketplace_paystack_test():
    # CANDY_PAYSTACK_CONFIRMATION_INTEGRATION_V1

    from flask import current_app, jsonify, request
    from flask_login import current_user
    from sqlalchemy.orm import sessionmaker

    from .extensions import db
    from .models import (
        MarketplaceOrder,
        MarketplacePaymentTransaction,
    )

    from .services.marketplace_paystack_transaction_coordinator import (
        PaystackTransactionRequest,
        PaystackTransactionError,
        confirm_paystack_transaction,
    )

    if current_app.config.get(
        "CANDY_PAYSTACK_TEST_PAYMENTS_ENABLED",
        False,
    ) is not True:
        return jsonify({
            "success": False,
            "error": "Paystack test payments are disabled.",
        }), 503

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or set(data) != {"payment_id"}:
        return jsonify({
            "success": False,
            "error": "Only payment_id is accepted.",
        }), 400

    payment_id = data["payment_id"]

    if type(payment_id) is not int or payment_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid payment identifier.",
        }), 400

    buyer_id = int(current_user.id)

    # Create independent sessions rather than reusing
    # Flask-SQLAlchemy's request-scoped session.
    session_factory = sessionmaker(
        bind=db.engine,
        expire_on_commit=False,
    )

    try:
        result = confirm_paystack_transaction(
            session_factory=session_factory,
            order_model=MarketplaceOrder,
            payment_model=MarketplacePaymentTransaction,
            request=PaystackTransactionRequest(
                payment_id=payment_id,
                buyer_id=buyer_id,
            ),
        )

    except PaystackTransactionError as exc:
        return jsonify({
            "success": False,
            "error": str(exc),
        }), 409

    except Exception:
        current_app.logger.exception(
            "Paystack confirmation failed."
        )
        return jsonify({
            "success": False,
            "error": "Payment confirmation failed.",
        }), 502

    return jsonify(result), 200


# END CANDY_PAYSTACK_CONFIRMATION_ROUTE_V1
