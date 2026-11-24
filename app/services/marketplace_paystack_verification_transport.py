"""
BLACKPILL_PAYSTACK_VERIFICATION_TRANSPORT_V1

Isolated Paystack verification transport.

SECURITY:
- No HTTP library imported.
- No default network transport.
- No environment variables accessed.
- No database access.
- No payment confirmation.
- Caller must supply a trusted transport.
- Successful structural validation is not payment authorization.
"""

from urllib.parse import quote

from app.services.marketplace_paystack_response_validator import (
    validate_paystack_response,
    PaystackResponseValidationError,
)


class PaystackTransportError(RuntimeError):
    pass


def verify_paystack_transaction_transport(
    *,
    transaction_reference,
    expected_amount_minor,
    secret_key,
    http_get,
):
    if (
        not isinstance(transaction_reference, str)
        or not transaction_reference
        or len(transaction_reference) > 100
        or any(
            not (
                character.isascii()
                and (
                    character.isalnum()
                    or character in "-_."
                )
            )
            for character in transaction_reference
        )
    ):
        raise PaystackTransportError(
            "Invalid transaction reference."
        )

    if (
        type(expected_amount_minor) is not int
        or expected_amount_minor <= 0
    ):
        raise PaystackTransportError(
            "Invalid expected amount."
        )

    if (
        not isinstance(secret_key, str)
        or not secret_key.startswith("sk_test_")
        or len(secret_key) <= len("sk_test_")
        or not secret_key.isascii()
        or not secret_key.isprintable()
        or any(character.isspace() for character in secret_key)
    ):
        raise PaystackTransportError(
            "Only explicit test credentials are accepted."
        )

    if not callable(http_get):
        raise PaystackTransportError(
            "Explicit HTTP transport required."
        )

    url = (
        "https://api.paystack.co/transaction/verify/"
        + quote(transaction_reference, safe="")
    )

    headers = {
        "Authorization": "Bearer " + secret_key,
        "Accept": "application/json",
    }

    try:
        response = http_get(
            url,
            headers=headers,
            timeout=10,
        )
    except Exception as exc:
        raise PaystackTransportError(
            "Provider transport failed."
        ) from exc

    if getattr(response, "status_code", None) != 200:
        raise PaystackTransportError(
            "Provider returned an unsuccessful HTTP response."
        )

    try:
        payload = response.json()
    except Exception as exc:
        raise PaystackTransportError(
            "Provider returned invalid JSON."
        ) from exc

    try:
        return validate_paystack_response(
            response=payload,
            expected_reference=transaction_reference,
            expected_amount_minor=expected_amount_minor,
        )
    except PaystackResponseValidationError as exc:
        raise PaystackTransportError(
            "Provider transaction validation failed."
        ) from exc
