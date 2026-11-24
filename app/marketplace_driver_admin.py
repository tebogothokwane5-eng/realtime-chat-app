"""
BLACK PILL — Administrator Driver Management API.

BLACKPILL_DRIVER_ADMIN_API_V1

All endpoints require active marketplace administrator
authorization.

This blueprint must be registered explicitly.
"""

from flask import Blueprint, jsonify, request
from flask_login import login_required

from app.extensions import db
from app.models import MarketplaceDriver
from app.marketplace_admin_auth import marketplace_admin_required


marketplace_driver_admin_bp = Blueprint(
    "marketplace_driver_admin",
    __name__,
    url_prefix="/api/marketplace/admin/drivers",
)


def serialize_admin_driver(driver):
    """Serialize a driver application for administrators."""

    return {
        "id": driver.id,
        "user_id": driver.user_id,
        "vehicle_type": driver.vehicle_type,
        "vehicle_registration": driver.vehicle_registration,
        "verification_status": driver.verification_status,
        "is_available": driver.is_available,
        "created_at": (
            driver.created_at.isoformat()
            if driver.created_at
            else None
        ),
    }


@marketplace_driver_admin_bp.get("")
@login_required
@marketplace_admin_required
def list_driver_applications():
    """
    List driver applications.

    Optional query parameter:
        status=pending|approved|rejected|suspended
    """

    status = request.args.get(
        "status",
        "",
        type=str,
    ).strip().lower()

    allowed_statuses = {
        "pending",
        "approved",
        "rejected",
        "suspended",
    }

    if status and status not in allowed_statuses:
        return jsonify({
            "error": "Invalid verification status."
        }), 400

    query = db.session.query(MarketplaceDriver)

    if status:
        query = query.filter_by(
            verification_status=status
        )

    drivers = query.order_by(
        MarketplaceDriver.id.desc()
    ).all()

    return jsonify({
        "drivers": [
            serialize_admin_driver(driver)
            for driver in drivers
        ],
        "count": len(drivers),
    }), 200


def update_driver_verification(driver_id, action):
    """
    Apply an administrator-controlled verification change.

    Allowed transitions:
        pending -> approved
        pending -> rejected
        approved -> suspended

    Other transitions require separate administrative
    procedures and are not silently permitted.
    """

    transitions = {
        "approve": ("pending", "approved"),
        "reject": ("pending", "rejected"),
        "suspend": ("approved", "suspended"),
    }

    expected_status, target_status = transitions[action]

    # Lock the driver record during the verification update.
    driver = (
        db.session.query(MarketplaceDriver)
        .filter_by(id=driver_id)
        .with_for_update()
        .first()
    )

    if driver is None:
        return jsonify({
            "error": "Driver application not found."
        }), 404

    if driver.verification_status != expected_status:
        db.session.rollback()

        return jsonify({
            "error": "Invalid driver verification transition.",
            "current_status": driver.verification_status,
            "required_status": expected_status,
        }), 409

    driver.verification_status = target_status

    # A verification change must never automatically
    # make a driver available for assignments.
    driver.is_available = False

    db.session.commit()

    return jsonify({
        "message": f"Driver {target_status}.",
        "driver": serialize_admin_driver(driver),
    }), 200


@marketplace_driver_admin_bp.patch("/<int:driver_id>/approve")
@login_required
@marketplace_admin_required
def approve_driver(driver_id):
    return update_driver_verification(
        driver_id,
        "approve",
    )


@marketplace_driver_admin_bp.patch("/<int:driver_id>/reject")
@login_required
@marketplace_admin_required
def reject_driver(driver_id):
    return update_driver_verification(
        driver_id,
        "reject",
    )


@marketplace_driver_admin_bp.patch("/<int:driver_id>/suspend")
@login_required
@marketplace_admin_required
def suspend_driver(driver_id):
    return update_driver_verification(
        driver_id,
        "suspend",
    )
