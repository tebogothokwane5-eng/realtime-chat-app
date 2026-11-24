"""
CANDY development-only Paystack verification bridge.

This module is for isolated test-mode verification.
It does not authorize database payment confirmation.
It must not be used as production payment evidence.
"""

from dataclasses import dataclass

from .marketplace_paystack_test_verification import (
    verify_paystack_test_transaction,
)


class TestPaymentBridgeError(Exception):
    pass


@dataclass(frozen=True)
class TestPaymentVerificationResult:
    transaction_reference: str
    provider_transaction_id: str
    amount_minor: int
    currency: str
    successful: bool


def verify_test_payment(
    *,
    transaction_reference: str,
    expected_amount_minor: int,
) -> TestPaymentVerificationResult:
    """
    Verify a Paystack test transaction using server-side
    test credentials and the existing HTTPS adapter.

    This function never updates orders or payments.
    """

    if (
        not isinstance(transaction_reference, str)
        or not transaction_reference
        or len(transaction_reference) > 100
        or not transaction_reference.isascii()
        or not all(
            character.isalnum() or character in "-_"
            for character in transaction_reference
        )
    ):
        raise TestPaymentBridgeError(
            "Invalid transaction reference."
        )

    if (
        type(expected_amount_minor) is not int
        or expected_amount_minor <= 0
    ):
        raise TestPaymentBridgeError(
            "Invalid expected payment amount."
        )

    try:
        result = verify_paystack_test_transaction(
            transaction_reference=transaction_reference,
            expected_amount_minor=expected_amount_minor,
        )
    except Exception:
        raise TestPaymentBridgeError(
            "Test payment verification failed."
        ) from None

    if (
        result.reference != transaction_reference
        or result.amount_minor != expected_amount_minor
        or result.currency != "ZAR"
        or result.status != "success"
        or not result.provider_transaction_id
    ):
        raise TestPaymentBridgeError(
            "Test payment verification failed."
        )

    return TestPaymentVerificationResult(
        transaction_reference=result.reference,
        provider_transaction_id=result.provider_transaction_id,
        amount_minor=result.amount_minor,
        currency=result.currency,
        successful=True,
    )
