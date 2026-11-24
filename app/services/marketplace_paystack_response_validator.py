"""
BLACKPILL_PAYSTACK_RESPONSE_VALIDATOR_V1

Validate fields from a future trusted Paystack verification response.

IMPORTANT:
- This module does not authenticate response origin.
- It must not receive untrusted client-submitted payment claims.
- It does not contact Paystack.
- It does not authorize payment confirmation.
- It does not access the database.
"""

from dataclasses import dataclass


class PaystackResponseValidationError(ValueError):
    pass


@dataclass(frozen=True)
class ValidatedPaystackResponse:
    reference: str
    provider_transaction_id: str
    amount_minor: int
    currency: str
    status: str


def validate_paystack_response(
    *,
    response,
    expected_reference,
    expected_amount_minor,
):
    if not isinstance(response, dict):
        raise PaystackResponseValidationError(
            "Invalid provider response."
        )

    if response.get("status") is not True:
        raise PaystackResponseValidationError(
            "Provider verification request was not successful."
        )

    data = response.get("data")

    if not isinstance(data, dict):
        raise PaystackResponseValidationError(
            "Missing transaction data."
        )

    if (
        not isinstance(expected_reference, str)
        or not expected_reference.strip()
        or len(expected_reference) > 100
    ):
        raise PaystackResponseValidationError(
            "Invalid expected reference."
        )

    if (
        type(expected_amount_minor) is not int
        or expected_amount_minor <= 0
    ):
        raise PaystackResponseValidationError(
            "Invalid expected amount."
        )

    reference = data.get("reference")

    if (
        not isinstance(reference, str)
        or reference != expected_reference
    ):
        raise PaystackResponseValidationError(
            "Transaction reference mismatch."
        )

    if data.get("status") != "success":
        raise PaystackResponseValidationError(
            "Transaction was not successful."
        )

    amount = data.get("amount")

    if (
        type(amount) is not int
        or amount != expected_amount_minor
    ):
        raise PaystackResponseValidationError(
            "Transaction amount mismatch."
        )

    if data.get("currency") != "ZAR":
        raise PaystackResponseValidationError(
            "Unsupported transaction currency."
        )

    transaction_id = data.get("id")

    if (
        type(transaction_id) is not int
        or transaction_id <= 0
    ):
        raise PaystackResponseValidationError(
            "Invalid provider transaction identifier."
        )

    return ValidatedPaystackResponse(
        reference=reference,
        provider_transaction_id=str(transaction_id),
        amount_minor=amount,
        currency="ZAR",
        status="success",
    )
