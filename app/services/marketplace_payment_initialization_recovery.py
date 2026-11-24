"""
BLACKPILL_PAYMENT_INITIALIZATION_RECOVERY_V1

Read-only validation of an existing pending payment attempt.

This module does not:
- Query a database
- Commit or roll back transactions
- Confirm payments
- Update orders
- Contact payment providers
- Enable real payment processing

The caller must independently establish database consistency,
buyer authorization, and transaction isolation.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


class PaymentInitializationRecoveryError(Exception):
    """Existing payment attempt cannot be safely reused."""


@dataclass(frozen=True)
class PaymentInitializationRecoveryDecision:
    reusable: bool
    state: str
    reason: str
    payment_id: int | None = None
    transaction_reference: str | None = None


def inspect_pending_payment_recovery(
    *,
    payment,
    order,
    buyer_id,
):
    """
    Validate an existing pending payment attempt.

    This function never authorizes payment confirmation.
    """

    if payment is None or order is None:
        raise PaymentInitializationRecoveryError(
            "Payment or order is missing."
        )

    if type(buyer_id) is not int or buyer_id <= 0:
        raise PaymentInitializationRecoveryError(
            "Invalid buyer identity."
        )

    order_id = getattr(order, "id", None)
    order_buyer = getattr(order, "buyer_id", None)

    payment_id = getattr(payment, "id", None)
    payment_order = getattr(payment, "order_id", None)
    payment_buyer = getattr(payment, "buyer_id", None)

    if (
        type(order_id) is not int
        or type(order_buyer) is not int
        or type(payment_id) is not int
        or type(payment_order) is not int
        or type(payment_buyer) is not int
        or min(
            order_id,
            order_buyer,
            payment_id,
            payment_order,
            payment_buyer,
        ) <= 0
    ):
        raise PaymentInitializationRecoveryError(
            "Invalid payment or order identity."
        )

    if (
        order_buyer != buyer_id
        or payment_buyer != buyer_id
        or payment_order != order_id
    ):
        raise PaymentInitializationRecoveryError(
            "Payment ownership mismatch."
        )

    if getattr(order, "payment_status", None) != "unpaid":
        raise PaymentInitializationRecoveryError(
            "Order is not unpaid."
        )

    if getattr(payment, "status", None) != "pending":
        raise PaymentInitializationRecoveryError(
            "Payment is not pending."
        )

    if getattr(payment, "provider", None) != "test_manual":
        raise PaymentInitializationRecoveryError(
            "Unexpected payment provider."
        )

    reference = getattr(
        payment,
        "transaction_reference",
        None,
    )

    if (
        not isinstance(reference, str)
        or not reference.startswith("BP-PAY-")
        or len(reference) != 39
        or not all(
            character in "0123456789ABCDEF"
            for character in reference[7:]
        )
    ):
        raise PaymentInitializationRecoveryError(
            "Invalid transaction reference."
        )

    if (
        getattr(order, "currency", None) != "ZAR"
        or getattr(payment, "currency", None) != "ZAR"
    ):
        raise PaymentInitializationRecoveryError(
            "Currency mismatch."
        )

    try:
        order_amount = Decimal(
            str(getattr(order, "total_amount", None))
        )

        payment_amount = Decimal(
            str(getattr(payment, "amount", None))
        )

    except (InvalidOperation, TypeError, ValueError):
        raise PaymentInitializationRecoveryError(
            "Invalid payment amount."
        )

    if (
        not order_amount.is_finite()
        or not payment_amount.is_finite()
        or order_amount <= 0
        or payment_amount <= 0
        or order_amount > Decimal("9999999999.99")
        or payment_amount > Decimal("9999999999.99")
        or order_amount != payment_amount
        or order_amount.as_tuple().exponent < -2
        or payment_amount.as_tuple().exponent < -2
    ):
        raise PaymentInitializationRecoveryError(
            "Payment amount mismatch."
        )

    return PaymentInitializationRecoveryDecision(
        reusable=True,
        state="existing_pending",
        reason=(
            "Existing pending test payment matches "
            "the unpaid order."
        ),
        payment_id=payment_id,
        transaction_reference=reference,
    )
