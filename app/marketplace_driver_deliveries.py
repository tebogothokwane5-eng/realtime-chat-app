"""
BLACK PILL — Driver Delivery Management.

BLACKPILL_DRIVER_DELIVERY_ACCEPTANCE_API_V1

Authenticated independent drivers can view their assigned
deliveries and accept pending assignments.
"""

from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required, current_user

from app.extensions import db
from app.models import (
    MarketplaceDriver,
    MarketplaceDeliveryAssignment,
    MarketplaceDeliveryEvent,
    MarketplaceFulfillment,
    MarketplaceOrder,
)
from .marketplace_delivery_locks import lock_delivery_assignment_graph


marketplace_driver_deliveries_bp = Blueprint(
    "marketplace_driver_deliveries",
    __name__,
    url_prefix="/api/marketplace/drivers",
)


def serialize_driver_assignment(assignment):
    """Return assignment details without exposing other drivers."""

    fulfillment = assignment.fulfillment

    payload = {
        "id": assignment.id,
        "fulfillment_id": assignment.fulfillment_id,
        "driver_id": assignment.driver_id,
        "provider_type": assignment.provider_type,
        "status": assignment.status,
        "delivery_method": (
            fulfillment.method if fulfillment else None
        ),
        "fulfillment_status": (
            fulfillment.status if fulfillment else None
        ),
        "created_at": (
            assignment.created_at.isoformat()
            if assignment.created_at else None
        ),
    }


    # CANDY_DRIVER_MAP_ADDRESSES_V1
    # Only expose private delivery locations after acceptance.
    if (
        fulfillment is not None
        and assignment.status in (
            "accepted",
            "picked_up",
            "in_transit",
        )
    ):
        payload["pickup_location"] = fulfillment.pickup_location
        payload["delivery_address"] = fulfillment.delivery_address

    return payload


@marketplace_driver_deliveries_bp.route(
    "/assignments",
    methods=["GET"],
)
@login_required
def get_my_driver_assignments():
    """List only assignments belonging to the logged-in driver."""

    driver = MarketplaceDriver.query.filter_by(
        user_id=current_user.id
    ).first()

    if driver is None:
        return jsonify({
            "success": False,
            "error": "Driver profile not found.",
        }), 404

    if driver.verification_status != "approved":
        return jsonify({
            "success": False,
            "error": "Driver verification is required.",
        }), 403

    assignments = (
        db.session.query(MarketplaceDeliveryAssignment)
        .filter_by(
            driver_id=driver.id,
            provider_type="independent_driver",
        )
        .order_by(
            MarketplaceDeliveryAssignment.created_at.desc(),
            MarketplaceDeliveryAssignment.id.desc(),
        )
        .all()
    )

    return jsonify({
        "success": True,
        "driver_id": driver.id,
        "count": len(assignments),
        "assignments": [
            serialize_driver_assignment(assignment)
            for assignment in assignments
        ],
    }), 200


@marketplace_driver_deliveries_bp.route(
    "/assignments/<int:assignment_id>/accept",
    methods=["PATCH"],
)
@login_required
def accept_my_driver_assignment(assignment_id):
    """Accept only an eligible assignment owned by this driver."""

    if assignment_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid assignment ID.",
        }), 400

    if request.is_json:
        data = request.get_json(silent=True)

        if data != {}:
            return jsonify({
                "success": False,
                "error": "No request fields are accepted.",
            }), 400

    elif request.content_length not in (None, 0):
        return jsonify({
            "success": False,
            "error": "Request body must be empty.",
        }), 400

    try:
        # BLACKPILL_DRIVER_ACCEPT_CANONICAL_LOCKS_V1
        #
        # Lock the delivery graph in canonical order:
        # Order -> Fulfillment -> Driver -> Assignment.
        #
        # The helper revalidates relationships after locking.
        try:
            order, fulfillment, driver, assignment = (
                lock_delivery_assignment_graph(assignment_id)
            )
        except LookupError:
            return jsonify({
                "success": False,
                "error": "Assignment not found.",
            }), 404

        # Resolve ownership from the authenticated account,
        # never from a client-supplied driver ID.
        if driver.user_id != current_user.id:
            return jsonify({
                "success": False,
                "error": "Assignment not found.",
            }), 404

        if driver.verification_status != "approved":
            return jsonify({
                "success": False,
                "error": "Driver verification is required.",
            }), 403

        if assignment.status != "pending":
            return jsonify({
                "success": False,
                "error": "Assignment is no longer pending.",
            }), 409

        if (
            fulfillment.status not in {
                "pending",
                "searching",
            }
            or fulfillment.method not in {
                "instant_delivery",
                "delivery_bidding",
            }
        ):
            return jsonify({
                "success": False,
                "error": "Fulfillment is not eligible.",
            }), 409

        if order.payment_status != "paid":
            return jsonify({
                "success": False,
                "error": "Order is not paid.",
            }), 409

        assignment.status = "accepted"

        event = MarketplaceDeliveryEvent(
            assignment_id=assignment.id,
            actor_user_id=current_user.id,
            status="accepted",
            note="Delivery accepted by assigned driver.",
        )

        db.session.add(event)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Delivery accepted successfully.",
            "assignment": serialize_driver_assignment(
                assignment
            ),
        }), 200

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Driver delivery acceptance failed."
        )

        return jsonify({
            "success": False,
            "error": "Unable to accept delivery.",
        }), 500


# BLACKPILL_DRIVER_PICKUP_CONFIRMATION_API_V1

@marketplace_driver_deliveries_bp.route(
    "/assignments/<int:assignment_id>/pickup",
    methods=["PATCH"],
)
@login_required
def confirm_driver_package_pickup(assignment_id):
    """
    Confirm package collection by the assigned driver.

    Only an approved driver may transition their own
    accepted assignment to picked_up.

    Assignment, fulfillment and audit event changes
    are committed atomically.
    """

    if assignment_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid assignment ID.",
        }), 400

    if request.is_json:
        data = request.get_json(silent=True)

        if data != {}:
            return jsonify({
                "success": False,
                "error": "No request fields are accepted.",
            }), 400

    elif request.content_length not in (None, 0):
        return jsonify({
            "success": False,
            "error": "Request body must be empty.",
        }), 400

    try:
        # BLACKPILL_DRIVER_PICKUP_CANONICAL_LOCKS_V1
        #
        # Canonical lock order:
        # Order -> Fulfillment -> Driver -> Assignment.
        try:
            order, fulfillment, driver, assignment = (
                lock_delivery_assignment_graph(assignment_id)
            )
        except LookupError:
            return jsonify({
                "success": False,
                "error": "Assignment not found.",
            }), 404

        if driver.user_id != current_user.id:
            return jsonify({
                "success": False,
                "error": "Assignment not found.",
            }), 404

        if driver.verification_status != "approved":
            return jsonify({
                "success": False,
                "error": "Driver verification is required.",
            }), 403

        if assignment.status != "accepted":
            return jsonify({
                "success": False,
                "error": (
                    "Only accepted assignments "
                    "can be marked as picked up."
                ),
            }), 409

        if (
            fulfillment.method not in {
                "instant_delivery",
                "delivery_bidding",
            }
            or fulfillment.status not in {
                "pending",
                "searching",
                "accepted",
                "preparing",
            }
        ):
            return jsonify({
                "success": False,
                "error": (
                    "Fulfillment is not eligible "
                    "for pickup confirmation."
                ),
            }), 409

        if order.payment_status != "paid":
            return jsonify({
                "success": False,
                "error": "Order must be paid.",
            }), 409

        assignment.status = "picked_up"
        fulfillment.status = "in_transit"

        event = MarketplaceDeliveryEvent(
            assignment_id=assignment.id,
            actor_user_id=current_user.id,
            status="picked_up",
            note=(
                "Package pickup confirmed "
                "by assigned driver."
            ),
        )

        db.session.add(event)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Package pickup confirmed.",
            "assignment": serialize_driver_assignment(
                assignment
            ),
        }), 200

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Driver package pickup confirmation failed."
        )

        return jsonify({
            "success": False,
            "error": "Unable to confirm package pickup.",
        }), 500


# BLACKPILL_DRIVER_IN_TRANSIT_API_V1

@marketplace_driver_deliveries_bp.route(
    "/assignments/<int:assignment_id>/in-transit",
    methods=["PATCH"],
)
@login_required
def confirm_driver_in_transit(assignment_id):
    """
    Confirm that a collected package is in transit.

    Only the assigned, approved driver may perform this
    transition.

    The assignment must already be picked up.
    """

    if assignment_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid assignment ID.",
        }), 400

    if request.is_json:
        data = request.get_json(silent=True)

        if data != {}:
            return jsonify({
                "success": False,
                "error": "No request fields are accepted.",
            }), 400

    elif request.content_length not in (None, 0):
        return jsonify({
            "success": False,
            "error": "Request body must be empty.",
        }), 400

    try:
        # BLACKPILL_DRIVER_TRANSIT_CANONICAL_LOCKS_V1
        #
        # Canonical lock order:
        # Order -> Fulfillment -> Driver -> Assignment.
        try:
            order, fulfillment, driver, assignment = (
                lock_delivery_assignment_graph(assignment_id)
            )
        except LookupError:
            return jsonify({
                "success": False,
                "error": "Assignment not found.",
            }), 404

        if driver.user_id != current_user.id:
            return jsonify({
                "success": False,
                "error": "Assignment not found.",
            }), 404

        if driver.verification_status != "approved":
            return jsonify({
                "success": False,
                "error": "Driver verification is required.",
            }), 403

        if assignment.status != "picked_up":
            return jsonify({
                "success": False,
                "error": (
                    "Only picked-up assignments "
                    "can transition to in_transit."
                ),
            }), 409

        if (
            fulfillment.method not in {
                "instant_delivery",
                "delivery_bidding",
            }
            or fulfillment.status != "in_transit"
        ):
            return jsonify({
                "success": False,
                "error": "Fulfillment is not in transit.",
            }), 409

        if order.payment_status != "paid":
            return jsonify({
                "success": False,
                "error": "Order must be paid.",
            }), 409

        assignment.status = "in_transit"

        event = MarketplaceDeliveryEvent(
            assignment_id=assignment.id,
            actor_user_id=current_user.id,
            status="in_transit",
            note="Delivery marked in transit by assigned driver.",
        )

        db.session.add(event)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Delivery is now in transit.",
            "assignment": serialize_driver_assignment(
                assignment
            ),
        }), 200

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Driver in-transit confirmation failed."
        )

        return jsonify({
            "success": False,
            "error": "Unable to confirm delivery transit.",
        }), 500

