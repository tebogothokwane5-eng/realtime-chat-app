"""
CANDY Marketplace — Server-Controlled Paystack HTTPS Adapter.

DEVELOPMENT ONLY — NOT PRODUCTION READY.

This adapter:
- Uses a fixed Paystack HTTPS endpoint.
- Uses an internally selected HTTP client.
- Does not accept caller-supplied HTTP functions.
- Accepts only explicit Paystack test credentials.
- Enforces HTTPS certificate verification.
- Uses explicit connection and read timeouts.
- Does not create database connections.
- Does not commit payment transactions.
- Does not register Flask routes.

Do not connect this adapter to public payment routes.
"""

from urllib.parse import quote

from app.services.marketplace_paystack_response_validator import (
    validate_paystack_response,
    PaystackResponseValidationError,
)


class PaystackHTTPSAdapterError(Exception):
    """Paystack HTTPS verification failed."""


def verify_paystack_https_test(
    *,
    transaction_reference,
    expected_amount_minor,
    secret_key,
):
    """
    Verify a Paystack transaction using server-selected HTTPS transport.

    TEST CREDENTIALS ONLY.

    The caller must be trusted server-side code.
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
        raise PaystackHTTPSAdapterError(
            "Invalid transaction reference."
        )

    if (
        type(expected_amount_minor) is not int
        or expected_amount_minor <= 0
    ):
        raise PaystackHTTPSAdapterError(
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
        raise PaystackHTTPSAdapterError(
            "Only explicit test credentials are accepted."
        )

    # Importing requests does not perform a network request.
    import requests

    url = (
        "https://api.paystack.co/transaction/verify/"
        + quote(transaction_reference, safe="")
    )

    headers = {
        "Authorization": "Bearer " + secret_key,
        "Accept": "application/json",
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=(5, 10),
            verify=True,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise PaystackHTTPSAdapterError(
            "Provider HTTPS request failed."
        ) from exc

    if response.status_code != 200:
        raise PaystackHTTPSAdapterError(
            "Provider returned an unsuccessful HTTP response."
        )

    try:
        payload = response.json()
    except (ValueError, TypeError) as exc:
        raise PaystackHTTPSAdapterError(
            "Provider returned invalid JSON."
        ) from exc

    try:
        return validate_paystack_response(
            response=payload,
            expected_reference=transaction_reference,
            expected_amount_minor=expected_amount_minor,
        )
    except PaystackResponseValidationError as exc:
        raise PaystackHTTPSAdapterError(
            "Provider transaction validation failed."
        ) from exc
