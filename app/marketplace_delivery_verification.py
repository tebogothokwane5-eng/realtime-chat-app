# BLACKPILL_DELIVERY_CODE_GENERATION_API_V1

import hashlib
import hmac
import secrets

from datetime import datetime, timedelta, timezone

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request,
)

from flask_login import (
    current_user,
    login_required,
)

from sqlalchemy.exc import IntegrityError

from app.extensions import db

from app.models import (
    MarketplaceOrder,
    MarketplaceFulfillment,
    MarketplaceDeliveryAssignment,
    MarketplaceDeliveryVerification,
)
from .marketplace_delivery_locks import lock_delivery_assignment_graph


marketplace_delivery_verification_bp = Blueprint(
    "marketplace_delivery_verification",
    __name__,
    url_prefix="/api/marketplace/deliveries",
)


def delivery_code_secret():
    """
    Require a separate application secret for delivery codes.

    Do not use a hardcoded key or automatically fall back
    to an insecure development value.
    """
    import os

    secret = os.environ.get(
        "BLACKPILL_DELIVERY_CODE_SECRET"
    )

    if not secret or len(secret.encode("utf-8")) < 32:
        raise RuntimeError(
            "BLACKPILL_DELIVERY_CODE_SECRET must contain "
            "at least 32 UTF-8 bytes."
        )

    return secret.encode("utf-8")


def hash_delivery_code(assignment_id, code):
    message = (
        f"delivery:{assignment_id}:{code}"
    ).encode("utf-8")

    return hmac.new(
        delivery_code_secret(),
        message,
        hashlib.sha256,
    ).hexdigest()


def utc_now():
    return datetime.now(timezone.utc)


def as_utc(value):
    """
    PostgreSQL may return a naive datetime when the
    existing column is mapped without timezone support.
    Treat stored verification timestamps as UTC.
    """
    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


@marketplace_delivery_verification_bp.route(
    "/<int:assignment_id>/verification-code",
    methods=["POST"],
)
@login_required
def generate_customer_delivery_code(assignment_id):
    """
    Generate a one-time code for the authenticated buyer.

    The code is returned once to the buyer and only its
    keyed hash is persisted.
    """

    if assignment_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid delivery assignment.",
        }), 400

    if request.is_json:
        payload = request.get_json(silent=True)

        if payload != {}:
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
        # Fail closed if the dedicated code secret is absent.
        secret = delivery_code_secret()

        # BLACKPILL_BUYER_CODE_CANONICAL_LOCKS_V1
        #
        # Canonical lock order:
        # Order -> Fulfillment -> Driver -> Assignment.
        #
        # Verification is locked after the graph.
        try:
            order, fulfillment, driver, assignment = (
                lock_delivery_assignment_graph(assignment_id)
            )
        except LookupError:
            return jsonify({
                "success": False,
                "error": "Delivery not found.",
            }), 404

        if order.buyer_id != current_user.id:
            return jsonify({
                "success": False,
                "error": "Delivery not found.",
            }), 404

        if (
            order.payment_status != "paid"
            or assignment.status != "in_transit"
            or fulfillment.status != "in_transit"
            or fulfillment.method not in {
                "instant_delivery",
                "delivery_bidding",
            }
        ):
            return jsonify({
                "success": False,
                "error": (
                    "Delivery is not eligible "
                    "for code generation."
                ),
            }), 409

        existing = (
            db.session.query(MarketplaceDeliveryVerification)
            .filter_by(assignment_id=assignment.id)
            .with_for_update()
            .first()
        )

        now = utc_now()

        if existing is not None:
            if existing.verified_at is not None:
                return jsonify({
                    "success": False,
                    "error": "Delivery already verified.",
                }), 409

            if existing.attempt_count >= existing.max_attempts:
                return jsonify({
                    "success": False,
                    "error": (
                        "Verification attempt limit reached."
                    ),
                }), 429

            # BLACKPILL_DELIVERY_CODE_GENERATION_LIMIT_V1
            if existing.generation_count >= 3:
                return jsonify({
                    "success": False,
                    "error": (
                        "Maximum delivery code generations reached."
                    ),
                }), 429

            if as_utc(existing.expires_at) > now:
                return jsonify({
                    "success": False,
                    "error": (
                        "An active verification code "
                        "already exists."
                    ),
                }), 409

            # Expired code: replace its hash and reset attempts.
            verification = existing

        else:
            verification = MarketplaceDeliveryVerification(
                assignment_id=assignment.id,
            )

            db.session.add(verification)

        code = f"{secrets.randbelow(1000000):06d}"

        message = (
            f"delivery:{assignment.id}:{code}"
        ).encode("utf-8")

        verification.code_hash = hmac.new(
            secret,
            message,
            hashlib.sha256,
        ).hexdigest()

        verification.expires_at = (
            now + timedelta(minutes=15)
        )

        # Preserve cumulative failed attempts.
        if existing is None:
            verification.attempt_count = 0
            verification.max_attempts = 5
            verification.generation_count = 1
        else:
            verification.generation_count += 1

        verification.verified_at = None

        db.session.commit()

        response = jsonify({
            "success": True,
            "message": (
                "Delivery verification code generated."
            ),
            "assignment_id": assignment.id,
            "verification_code": code,
            "expires_in_seconds": 900,
        })

        response.headers["Cache-Control"] = (
            "no-store, private"
        )
        response.headers["Pragma"] = "no-cache"

        return response, 201

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "success": False,
            "error": (
                "A verification record already exists."
            ),
        }), 409

    except RuntimeError:
        db.session.rollback()

        current_app.logger.error(
            "Delivery code secret is not configured."
        )

        return jsonify({
            "success": False,
            "error": (
                "Delivery verification is unavailable."
            ),
        }), 503

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Customer delivery code generation failed."
        )

        return jsonify({
            "success": False,
            "error": (
                "Unable to generate delivery code."
            ),
        }), 500


# BLACKPILL_VERIFIED_DELIVERY_COMPLETION_API_V1

@marketplace_delivery_verification_bp.route(
    "/<int:assignment_id>/confirm-delivery",
    methods=["PATCH"],
)
@login_required
def confirm_verified_delivery(assignment_id):
    """
    Complete delivery only after validating the
    customer's one-time confirmation code.

    The assigned driver submits the code.

    Failed attempts are committed so that the attempt
    limit cannot be bypassed by repeated requests.
    """

    from app.models import (
        MarketplaceDriver,
        MarketplaceDeliveryEvent,
    )

    if assignment_id <= 0:
        return jsonify({
            "success": False,
            "error": "Invalid delivery assignment.",
        }), 400

    if not request.is_json:
        return jsonify({
            "success": False,
            "error": "JSON body required.",
        }), 400

    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({
            "success": False,
            "error": "Invalid JSON body.",
        }), 400

    if set(payload) != {"verification_code"}:
        return jsonify({
            "success": False,
            "error": (
                "Only verification_code is accepted."
            ),
        }), 400

    code = payload["verification_code"]

    if (
        not isinstance(code, str)
        or len(code) != 6
        or not code.isascii()
        or not code.isdigit()
    ):
        return jsonify({
            "success": False,
            "error": (
                "Verification code must contain "
                "exactly six ASCII digits."
            ),
        }), 400

    try:
        # Require the dedicated verification secret.
        delivery_code_secret()

        # BLACKPILL_DRIVER_COMPLETION_CANONICAL_LOCKS_V1
        #
        # Canonical lock order:
        # Order -> Fulfillment -> Driver -> Assignment.
        #
        # BLACKPILL_VERIFIED_DELIVERY_ITEM_LOCKS_V1
        # Lock fulfillment order items before the driver
        # and assignment, then lock verification.
        # Verification is locked after the graph.
        try:
            order, fulfillment, driver, assignment = (
                lock_delivery_assignment_graph(
                    assignment_id,
                    lock_order_items=True,
                )
            )
        except LookupError:
            return jsonify({
                "success": False,
                "error": "Delivery not found.",
            }), 404

        if driver.user_id != current_user.id:
            return jsonify({
                "success": False,
                "error": "Delivery not found.",
            }), 404

        if driver.verification_status != "approved":
            return jsonify({
                "success": False,
                "error": "Driver is not approved.",
            }), 403

        if (
            order.payment_status != "paid"
            or assignment.status != "in_transit"
            or fulfillment.status != "in_transit"
            or fulfillment.method not in {
                "instant_delivery",
                "delivery_bidding",
            }
        ):
            return jsonify({
                "success": False,
                "error": (
                    "Delivery is not eligible "
                    "for completion."
                ),
            }), 409

        verification = (
            db.session.query(MarketplaceDeliveryVerification)
            .filter_by(assignment_id=assignment.id)
            .with_for_update()
            .first()
        )

        if verification is None:
            return jsonify({
                "success": False,
                "error": (
                    "Delivery verification code "
                    "has not been generated."
                ),
            }), 409

        if verification.verified_at is not None:
            return jsonify({
                "success": False,
                "error": "Delivery already verified.",
            }), 409

        if (
            verification.attempt_count
            >= verification.max_attempts
        ):
            return jsonify({
                "success": False,
                "error": (
                    "Verification attempt limit reached."
                ),
            }), 429

        now = utc_now()

        if as_utc(verification.expires_at) <= now:
            return jsonify({
                "success": False,
                "error": "Verification code expired.",
            }), 410

        expected_hash = hash_delivery_code(
            assignment.id,
            code,
        )

        if not hmac.compare_digest(
            verification.code_hash,
            expected_hash,
        ):
            verification.attempt_count += 1

            remaining = max(
                0,
                verification.max_attempts
                - verification.attempt_count,
            )

            db.session.commit()

            return jsonify({
                "success": False,
                "error": "Incorrect verification code.",
                "attempts_remaining": remaining,
            }), 429 if remaining == 0 else 400

        # BLACKPILL_VERIFIED_DELIVERY_AUTO_COMPLETE_ITEMS_V1
        #
        # The canonical helper already locked these order
        # items before locking the driver and assignment.
        # Re-read through the current transaction and
        # validate ownership and accepted status before
        # completing anything.
        from app.models import (
            MarketplaceOrderItem,
            MarketplaceFulfillmentItem,
        )

        completion_items = (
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
            .order_by(MarketplaceOrderItem.id.asc())
            .populate_existing()
            .all()
        )

        if not completion_items:
            return jsonify({
                "success": False,
                "error": (
                    "Delivery fulfillment has no order items."
                ),
            }), 409

        if any(
            item.order_id != order.id
            or item.seller_id != fulfillment.seller_id
            or item.status != "accepted"
            for item in completion_items
        ):
            return jsonify({
                "success": False,
                "error": (
                    "All delivery items must be accepted "
                    "and belong to the correct fulfillment."
                ),
            }), 409

        for item in completion_items:
            item.status = "completed"

        # Successful confirmation: all updates must
        # commit together.
        verification.verified_at = now

        assignment.status = "delivered"
        fulfillment.status = "delivered"

        event = MarketplaceDeliveryEvent(
            assignment_id=assignment.id,
            actor_user_id=current_user.id,
            status="delivered",
            note="Customer verification code confirmed.",
        )

        db.session.add(event)

        db.session.commit()

        response = jsonify({
            "success": True,
            "message": (
                "Delivery completed and verified."
            ),
            "assignment_id": assignment.id,
            "fulfillment_id": fulfillment.id,
            "assignment_status": assignment.status,
            "fulfillment_status": fulfillment.status,
            "verified": True,
        })

        response.headers["Cache-Control"] = (
            "no-store, private"
        )

        return response, 200

    except RuntimeError:
        db.session.rollback()

        current_app.logger.error(
            "Delivery verification secret unavailable."
        )

        return jsonify({
            "success": False,
            "error": (
                "Delivery verification is unavailable."
            ),
        }), 503

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Verified delivery completion failed."
        )

        return jsonify({
            "success": False,
            "error": (
                "Unable to confirm delivery."
            ),
        }), 500

