"""
BLACKPILL_CANONICAL_DELIVERY_LOCKS_V1

Shared PostgreSQL row-lock acquisition for independent-driver
delivery operations.

Canonical order:
    MarketplaceOrder
    MarketplaceFulfillment
    MarketplaceDriver
    MarketplaceDeliveryAssignment

Callers must acquire any additional order-item or verification
locks in a consistent, documented order.

This module does not commit or roll back transactions.
"""

from sqlalchemy import select

from .extensions import db
from .models import (
    MarketplaceOrder,
    MarketplaceFulfillment,
    MarketplaceDriver,
    MarketplaceDeliveryAssignment,
)


def lock_delivery_assignment_graph(assignment_id, *, lock_order_items=False):
    """
    Lock an existing delivery assignment and its related rows.

    The initial lookup does not acquire row locks.

    The caller must perform authorization and state checks
    against the returned locked records.

    Returns:
        (order, fulfillment, driver, assignment)

    Raises:
        LookupError: Required record missing or relationship changed.
    """

    if type(assignment_id) is not int or assignment_id <= 0:
        raise ValueError("Invalid assignment ID.")

    # Resolve relationships without acquiring explicit row locks.
    # These identifiers are only hints until revalidated.
    identity = db.session.execute(
        select(
            MarketplaceDeliveryAssignment.fulfillment_id,
            MarketplaceDeliveryAssignment.driver_id,
            MarketplaceFulfillment.order_id,
        )
        .join(
            MarketplaceFulfillment,
            MarketplaceFulfillment.id
            == MarketplaceDeliveryAssignment.fulfillment_id,
        )
        .where(
            MarketplaceDeliveryAssignment.id == assignment_id,
            MarketplaceDeliveryAssignment.provider_type
            == "independent_driver",
        )
    ).first()

    if identity is None:
        raise LookupError("Delivery assignment not found.")

    fulfillment_id, driver_id, order_id = identity

    if driver_id is None:
        raise LookupError("Delivery driver not found.")

    # 1. Lock the order.
    order = db.session.execute(
        select(MarketplaceOrder)
        .where(MarketplaceOrder.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    if order is None:
        raise LookupError("Delivery order not found.")

    # 2. Lock the fulfillment.
    fulfillment = db.session.execute(
        select(MarketplaceFulfillment)
        .where(MarketplaceFulfillment.id == fulfillment_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    if (
        fulfillment is None
        or fulfillment.order_id != order.id
    ):
        raise LookupError("Delivery relationship changed.")

    # BLACKPILL_CANONICAL_ORDER_ITEM_LOCKS_V1
    #
    # Optional lock sequence:
    # Order -> Fulfillment -> OrderItems -> Driver -> Assignment.
    #
    # Existing callers retain their original behavior.
    if type(lock_order_items) is not bool:
        raise ValueError("lock_order_items must be boolean.")

    if lock_order_items:
        from app.models import (
            MarketplaceOrderItem,
            MarketplaceFulfillmentItem,
        )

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
            .order_by(MarketplaceOrderItem.id.asc())
            .with_for_update(of=MarketplaceOrderItem)
            .populate_existing()
            .all()
        )

        if not fulfillment_items:
            raise LookupError(
                "Delivery fulfillment has no order items."
            )

        if any(
            item.order_id != order.id
            or item.seller_id != fulfillment.seller_id
            for item in fulfillment_items
        ):
            raise LookupError(
                "Delivery fulfillment item relationship changed."
            )

    # 3. Lock the driver.
    driver = db.session.execute(
        select(MarketplaceDriver)
        .where(MarketplaceDriver.id == driver_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    if driver is None:
        raise LookupError("Delivery driver not found.")

    # 4. Lock the assignment.
    assignment = db.session.execute(
        select(MarketplaceDeliveryAssignment)
        .where(
            MarketplaceDeliveryAssignment.id == assignment_id,
            MarketplaceDeliveryAssignment.provider_type
            == "independent_driver",
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    if (
        assignment is None
        or assignment.fulfillment_id != fulfillment.id
        or assignment.driver_id != driver.id
    ):
        raise LookupError("Delivery assignment changed.")

    return order, fulfillment, driver, assignment
