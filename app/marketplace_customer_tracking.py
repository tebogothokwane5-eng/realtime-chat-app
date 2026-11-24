# BLACKPILL_CUSTOMER_TRACKING_API_V1
#
# Buyer-authorized, read-only delivery tracking.
# Does not change payment or fulfillment state.

from flask import Blueprint, jsonify
from flask_login import current_user, login_required

from .models import (
    MarketplaceOrder,
    MarketplaceFulfillment,
    MarketplaceDeliveryAssignment,
)

marketplace_customer_tracking_bp = Blueprint(
    "marketplace_customer_tracking",
    __name__,
    url_prefix="/api/marketplace/deliveries",
)


def serialize_customer_delivery(
    order,
    fulfillment,
    assignment,
):
    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "payment_status": order.payment_status,
        "fulfillment_id": fulfillment.id,
        "delivery_method": fulfillment.method,
        "fulfillment_status": fulfillment.status,
        "assignment_id": (
            assignment.id if assignment else None
        ),
        "assignment_status": (
            assignment.status if assignment else None
        ),
        "provider_type": (
            assignment.provider_type if assignment else None
        ),
    }


@marketplace_customer_tracking_bp.route(
    "/my-tracking",
    methods=["GET"],
)
@login_required
def get_my_marketplace_delivery_tracking():
    """Return deliveries belonging only to the signed-in buyer."""

    rows = (
        MarketplaceFulfillment.query
        .join(
            MarketplaceOrder,
            MarketplaceFulfillment.order_id
            == MarketplaceOrder.id,
        )
        .outerjoin(
            MarketplaceDeliveryAssignment,
            MarketplaceDeliveryAssignment.fulfillment_id
            == MarketplaceFulfillment.id,
        )
        .with_entities(
            MarketplaceOrder,
            MarketplaceFulfillment,
            MarketplaceDeliveryAssignment,
        )
        .filter(
            MarketplaceOrder.buyer_id == current_user.id
        )
        .order_by(
            MarketplaceOrder.created_at.desc(),
            MarketplaceFulfillment.id.desc(),
        )
        .all()
    )

    deliveries = [
        serialize_customer_delivery(
            order,
            fulfillment,
            assignment,
        )
        for order, fulfillment, assignment in rows
    ]

    response = jsonify({
        "success": True,
        "deliveries": deliveries,
    })

    response.headers["Cache-Control"] = "no-store"

    return response, 200
