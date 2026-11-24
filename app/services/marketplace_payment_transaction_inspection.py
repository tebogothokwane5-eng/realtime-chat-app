"""
BLACKPILL_PAYMENT_TRANSACTION_INSPECTION_V1

Read-only payment transaction inspection.

SECURITY:
- Does not authenticate payment-provider responses.
- Does not confirm payments.
- Does not modify payment or order status.
- Does not commit transactions.
- Does not enable seller payouts.
- Requires caller-managed transaction lifecycle.
"""

from dataclasses import dataclass

from app.services.marketplace_payment_verification import (
    inspect_payment_for_verification,
    PaymentVerificationRejected,
)


@dataclass(frozen=True)
class PaymentTransactionInspection:
    payment_id: int
    order_id: int
    transaction_reference: str
    eligible_for_confirmation: bool
    reason: str


def inspect_payment_transaction(
    *,
    payment_id,
    transaction_reference,
    expected_amount,
    expected_currency,
):
    """
    Inspect stored payment and order records.

    The underlying verification service locks the order
    before locking the payment transaction.

    This function does not authenticate provider evidence.

    It always reports confirmation as unavailable.

    Caller must explicitly commit or roll back the
    database transaction after inspection.
    """

    result = inspect_payment_for_verification(
        payment_id=payment_id,
        transaction_reference=transaction_reference,
        expected_amount=expected_amount,
        expected_currency=expected_currency,
    )

    if result.verified:
        raise PaymentVerificationRejected(
            "Unexpected verification result."
        )

    return PaymentTransactionInspection(
        payment_id=result.payment_id,
        order_id=result.order_id,
        transaction_reference=result.transaction_reference,
        eligible_for_confirmation=False,
        reason=result.reason,
    )
