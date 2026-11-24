"""
BLACK PILL — Independent Driver Assignment API.

BLACKPILL_DELIVERY_ASSIGNMENT_ADMIN_API_V1

Administrator-controlled assignment of verified independent
drivers to eligible marketplace fulfillments.

This blueprint must be registered explicitly.
"""

from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    MarketplaceOrder,
    MarketplaceOrderItem,
    MarketplaceFulfillment,
    MarketplaceFulfillmentItem,
    MarketplaceDriver,
    MarketplaceDeliveryAssignment,
    MarketplaceDeliveryEvent,
)
from app.marketplace_admin_auth import marketplace_admin_required


marketplace_delivery_admin_bp = Blueprint(
    "marketplace_delivery_admin",
    __name__,
    url_prefix="/api/marketplace/admin/deliveries",
)


def serialize_delivery_assignment(assignment):
    """Return non-sensitive assignment information."""

    return {
        "id": assignment.id,
        "fulfillment_id": assignment.fulfillment_id,
        "provider_type": assignment.provider_type,
        "driver_id": assignment.driver_id,
        "status": assignment.status,
        "created_at": (
            assignment.created_at.isoformat()
            if assignment.created_at
            else None
        ),
    }


@marketplace_delivery_admin_bp.route(
    "/assign",
    methods=["POST"],
)
@login_required
@marketplace_admin_required
def assign_independent_marketplace_driver():
    """
    Assign an approved, online independent driver.

    Eligibility:
      - paid order
      - accepted fulfillment items
      - supported delivery method
      - dispatchable fulfillment status
      - no existing assignment
      - approved and available driver

    Assignment and audit event are committed atomically.
    """

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "error": "A JSON object is required.",
        }), 400

    if set(data) != {
        "fulfillment_id",
        "driver_id",
    }:
        return jsonify({
            "success": False,
            "error": (
                "Provide fulfillment_id and driver_id only."
            ),
        }), 400

    fulfillment_id = data["fulfillment_id"]
    driver_id = data["driver_id"]

    if (
        type(fulfillment_id) is not int
        or fulfillment_id <= 0
        or type(driver_id) is not int
        or driver_id <= 0
    ):
        return jsonify({
            "success": False,
            "error": "IDs must be positive integers.",
        }), 400

    try:
        # BLACKPILL_ADMIN_CANONICAL_LOCK_ORDER_V1
        #
        # Resolve the parent order without acquiring a row lock.
        # The relationship is revalidated after locking.
        order_id = (
            db.session.query(MarketplaceFulfillment.order_id)
            .filter_by(id=fulfillment_id)
            .scalar()
        )

        if order_id is None:
            return jsonify({
                "success": False,
                "error": "Fulfillment not found.",
            }), 404

        # Lock order first to match payment processing.
        order = (
            db.session.query(MarketplaceOrder)
            .filter_by(id=order_id)
            .with_for_update()
            .first()
        )

        if order is None:
            return jsonify({
                "success": False,
                "error": "The order must be paid before dispatch.",
            }), 409

        # Lock fulfillment second.
        fulfillment = (
            db.session.query(MarketplaceFulfillment)
            .filter_by(id=fulfillment_id)
            .with_for_update()
            .first()
        )

        if (
            fulfillment is None
            or fulfillment.order_id != order.id
        ):
            return jsonify({
                "success": False,
                "error": "Fulfillment not found.",
            }), 404

        if fulfillment is None:
            return jsonify({
                "success": False,
                "error": "Fulfillment not found.",
            }), 404

        if fulfillment.method not in {
            "instant_delivery",
            "delivery_bidding",
        }:
            return jsonify({
                "success": False,
                "error": (
                    "This fulfillment is not eligible "
                    "for independent driver assignment."
                ),
            }), 409

        if fulfillment.status not in {
            "pending",
            "searching",
        }:
            return jsonify({
                "success": False,
                "error": (
                    "Fulfillment is not dispatchable."
                ),
            }), 409


        if (
            order is None
            or order.payment_status != "paid"
        ):
            return jsonify({
                "success": False,
                "error": (
                    "The order must be paid before dispatch."
                ),
            }), 409

        fulfillment_items = (
            db.session.query(MarketplaceOrderItem)
            .join(
                MarketplaceFulfillmentItem,
                MarketplaceFulfillmentItem.order_item_id
                == MarketplaceOrderItem.id,
            )
            .filter(
                MarketplaceFulfillmentItem.fulfillment_id
                == fulfillment.id
            )
            .order_by(MarketplaceOrderItem.id)
            .with_for_update(
                of=MarketplaceOrderItem
            )
            .all()
        )

        if not fulfillment_items:
            return jsonify({
                "success": False,
                "error": (
                    "Fulfillment has no order items."
                ),
            }), 409

        if any(
            item.status != "accepted"
            or item.order_id != order.id
            or item.seller_id != fulfillment.seller_id
            for item in fulfillment_items
        ):
            return jsonify({
                "success": False,
                "error": (
                    "All fulfillment items must be "
                    "accepted by the correct seller."
                ),
            }), 409

        existing = (
            db.session.query(MarketplaceDeliveryAssignment)
            .filter_by(fulfillment_id=fulfillment.id)
            .first()
        )

        if existing is not None:
            return jsonify({
                "success": False,
                "error": (
                    "Fulfillment already has a "
                    "delivery assignment."
                ),
            }), 409

        driver = (
            db.session.query(MarketplaceDriver)
            .filter_by(id=driver_id)
            .with_for_update()
            .first()
        )

        if driver is None:
            return jsonify({
                "success": False,
                "error": "Driver not found.",
            }), 404

        if (
            driver.verification_status != "approved"
            or driver.is_available is not True
        ):
            return jsonify({
                "success": False,
                "error": (
                    "Driver must be approved and online."
                ),
            }), 409

        assignment = MarketplaceDeliveryAssignment(
            fulfillment_id=fulfillment.id,
            provider_type="independent_driver",
            driver_id=driver.id,
            courier_name=None,
            status="pending",
        )

        db.session.add(assignment)
        db.session.flush()

        event = MarketplaceDeliveryEvent(
            assignment_id=assignment.id,
            actor_user_id=current_user.id,
            status="pending",
            note="Driver assigned by marketplace administrator.",
        )

        db.session.add(event)

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Driver assigned successfully.",
            "assignment": serialize_delivery_assignment(
                assignment
            ),
        }), 201

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": (
                "Delivery assignment conflict."
            ),
        }), 409

    except Exception:
        db.session.rollback()

        from flask import current_app

        current_app.logger.exception(
            "Independent driver assignment failed."
        )

        return jsonify({
            "success": False,
            "error": "Driver assignment failed.",
        }), 500
