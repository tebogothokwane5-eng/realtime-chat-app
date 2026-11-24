"""
BLACKPILL_PAYMENT_IDEMPOTENCY_V1

Read-only marketplace payment idempotency decisions.

SECURITY:
- Does not authenticate payment-provider evidence.
- Does not query the database.
- Does not update payment or order status.
- Does not authorize payment confirmation.
- Does not enable seller payouts.

The caller must independently authenticate provider
evidence and lock current database records before using
these decisions in any future confirmation workflow.
"""

from dataclasses import dataclass


class PaymentIdempotencyError(Exception):
    """Invalid payment idempotency state."""


@dataclass(frozen=True)
class PaymentIdempotencyDecision:
    state: str
    should_process: bool
    already_confirmed: bool
    reason: str


def inspect_payment_idempotency(*, payment, order):
    """
    Classify the current payment and order state.

    This function never authorizes confirmation.
    """

    if payment is None or order is None:
        raise PaymentIdempotencyError(
            "Payment or order is missing."
        )

    payment_id = getattr(payment, "id", None)
    order_id = getattr(order, "id", None)

    if (
        type(payment_id) is not int
        or type(order_id) is not int
        or payment_id <= 0
        or order_id <= 0
    ):
        raise PaymentIdempotencyError(
            "Invalid payment or order identity."
        )

    if getattr(payment, "order_id", None) != order_id:
        raise PaymentIdempotencyError(
            "Payment order mismatch."
        )

    payment_buyer = getattr(payment, "buyer_id", None)
    order_buyer = getattr(order, "buyer_id", None)

    if (
        type(payment_buyer) is not int
        or type(order_buyer) is not int
        or payment_buyer <= 0
        or payment_buyer != order_buyer
    ):
        raise PaymentIdempotencyError(
            "Payment buyer mismatch."
        )

    payment_status = getattr(payment, "status", None)
    order_status = getattr(order, "payment_status", None)

    valid_payment_statuses = {
        "pending",
        "successful",
        "failed",
        "cancelled",
    }

    valid_order_statuses = {
        "unpaid",
        "paid",
        "refunded",
    }

    if (
        payment_status not in valid_payment_statuses
        or order_status not in valid_order_statuses
    ):
        raise PaymentIdempotencyError(
            "Unsupported payment or order status."
        )

    if (
        payment_status == "pending"
        and order_status == "unpaid"
    ):
        return PaymentIdempotencyDecision(
            state="pending",
            should_process=False,
            already_confirmed=False,
            reason=(
                "Payment is pending. Independent provider "
                "authentication is still required."
            ),
        )

    if (
        payment_status == "successful"
        and order_status == "paid"
    ):
        return PaymentIdempotencyDecision(
            state="already_confirmed",
            should_process=False,
            already_confirmed=True,
            reason=(
                "Stored statuses indicate an existing "
                "confirmation. Provider identity and "
                "references must still be authenticated."
            ),
        )

    if payment_status in {"failed", "cancelled"}:
        return PaymentIdempotencyDecision(
            state="terminal",
            should_process=False,
            already_confirmed=False,
            reason=(
                "Failed or cancelled payment cannot "
                "be confirmed."
            ),
        )

    return PaymentIdempotencyDecision(
        state="conflict",
        should_process=False,
        already_confirmed=False,
        reason=(
            "Payment and order statuses are inconsistent "
            "or require separate reconciliation."
        ),
    )
