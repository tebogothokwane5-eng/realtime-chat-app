"""CANDY administrator-controlled Paystack reconciliation API.

CANDY_PAYSTACK_ADMIN_RECONCILIATION_API_V1

This blueprint is intentionally not registered yet.
"""

from flask import Blueprint, current_app, jsonify, request
from flask_login import login_required, current_user
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.extensions import db
from app.models import (
    MarketplaceOrder,
    MarketplacePaymentTransaction,
    MarketplacePaymentReconciliationAudit,
)
from app.marketplace_admin_auth import marketplace_admin_required
from app.services.marketplace_paystack_admin_reconciliation import (
    PaystackReconciliationError,
    PaystackReconciliationRequest,
    reconcile_paystack_payment,
)


marketplace_paystack_admin_bp = Blueprint(
    "marketplace_paystack_admin",
    __name__,
    url_prefix="/api/marketplace/admin/payments",
)


@marketplace_paystack_admin_bp.route(
    "/paystack-test/reconcile",
    methods=["POST"],
)
@login_required
@marketplace_admin_required
def reconcile_marketplace_paystack_test():
    # CANDY_PAYSTACK_ADMIN_RECONCILIATION_API_V1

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

    # CANDY_PAYSTACK_ADMIN_IDENTITY_WIRING_V1
    # Administrator identity comes from Flask-Login.
    # Never accept administrator_id from request JSON.
    administrator_id = current_user.id

    if (
        type(administrator_id) is not int
        or administrator_id <= 0
    ):
        return jsonify({
            "success": False,
            "error": "Invalid administrator identity.",
        }), 403

    session_factory = sessionmaker(bind=db.engine)

    try:
        # Resolve buyer identity from trusted database records.
        with session_factory() as session:
            payment = session.execute(
                select(MarketplacePaymentTransaction).where(
                    MarketplacePaymentTransaction.id == payment_id
                )
            ).scalar_one_or_none()

            if payment is None:
                return jsonify({
                    "success": False,
                    "error": "Payment not found.",
                }), 404

            buyer_id = payment.buyer_id

        if type(buyer_id) is not int or buyer_id <= 0:
            return jsonify({
                "success": False,
                "error": "Invalid payment ownership.",
            }), 409

        result = reconcile_paystack_payment(
            session_factory=session_factory,
            order_model=MarketplaceOrder,
            payment_model=MarketplacePaymentTransaction,
            request=PaystackReconciliationRequest(
                payment_id=payment_id,
                buyer_id=buyer_id,
            ),
            # CANDY_PAYSTACK_ADMIN_ROUTE_AUDIT_WIRING_V1
            administrator_id=administrator_id,
            audit_model=MarketplacePaymentReconciliationAudit,
        )

        current_app.logger.info(
            "Paystack admin reconciliation completed: "
            "payment_id=%s outcome=%s",
            payment_id,
            result["outcome"],
        )

        return jsonify({
            "success": True,
            **result,
        }), 200

    except PaystackReconciliationError:
        current_app.logger.warning(
            "Paystack reconciliation inconclusive: payment_id=%s",
            payment_id,
        )

        return jsonify({
            "success": False,
            "error": "Payment reconciliation requires review.",
        }), 409

    except Exception:
        current_app.logger.exception(
            "Paystack admin reconciliation failed: payment_id=%s",
            payment_id,
        )

        return jsonify({
            "success": False,
            "error": "Payment reconciliation failed.",
        }), 500
