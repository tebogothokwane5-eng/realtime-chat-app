"""CANDY development-only secure payment coordinator.

This module does not confirm payments.

It validates payment details obtained through a trusted
repository interface and deliberately fails closed.

Do not expose this module as a production payment endpoint.
"""

from dataclasses import dataclass
from decimal import Decimal


class SecureTestPaymentError(Exception):
    pass


class SecureTestPaymentRejected(SecureTestPaymentError):
    pass


class SecureTestPaymentUnavailable(SecureTestPaymentError):
    pass


@dataclass(frozen=True)
class TrustedPaymentRecord:
    payment_id: int
    order_id: int
    buyer_id: int
    provider: str
    transaction_reference: str
    amount: Decimal
    currency: str
    status: str


def validate_trusted_payment(record):
    if not isinstance(record, TrustedPaymentRecord):
        raise SecureTestPaymentRejected(
            "Invalid trusted payment record."
        )

    for value in (
        record.payment_id,
        record.order_id,
        record.buyer_id,
    ):
        if type(value) is not int or value <= 0:
            raise SecureTestPaymentRejected(
                "Invalid payment identifier."
            )

    if record.provider != "paystack":
        raise SecureTestPaymentRejected(
            "Unsupported payment provider."
        )

    if record.status != "pending":
        raise SecureTestPaymentRejected(
            "Payment is not pending."
        )

    if record.currency != "ZAR":
        raise SecureTestPaymentRejected(
            "Unsupported currency."
        )

    if (
        not isinstance(record.amount, Decimal)
        or not record.amount.is_finite()
        or record.amount <= 0
        or record.amount * 100 != (
            record.amount * 100
        ).to_integral_value()
    ):
        raise SecureTestPaymentRejected(
            "Invalid payment amount."
        )

    reference = record.transaction_reference

    if (
        not isinstance(reference, str)
        or not reference
        or len(reference) > 100
        or not reference.isascii()
        or not all(
            character.isalnum()
            or character in "-_"
            for character in reference
        )
    ):
        raise SecureTestPaymentRejected(
            "Invalid transaction reference."
        )

    return record


def prepare_secure_test_payment(
    *,
    payment_id,
    trusted_repository,
):
    """Validate trusted payment data, then fail closed."""

    if type(payment_id) is not int or payment_id <= 0:
        raise SecureTestPaymentRejected(
            "Invalid payment identifier."
        )

    if trusted_repository is None:
        raise SecureTestPaymentRejected(
            "Trusted repository unavailable."
        )

    loader = getattr(
        trusted_repository,
        "get_payment_by_id",
        None,
    )

    if not callable(loader):
        raise SecureTestPaymentRejected(
            "Invalid trusted repository."
        )

    record = loader(payment_id)

    validate_trusted_payment(record)

    if record.payment_id != payment_id:
        raise SecureTestPaymentRejected(
            "Repository returned wrong payment."
        )

    raise SecureTestPaymentUnavailable(
        "Authenticated confirmation is not integrated."
    )
