"""CANDY development-only Paystack test initialization.

This service initializes a transaction using server-controlled
test credentials.

It does not create database records, register Flask routes,
or mark orders as paid.

Never use this module with live Paystack credentials.
"""

from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import urlparse

import requests

from app.services.marketplace_paystack_test_credentials import (
    get_paystack_test_secret,
)


class PaystackInitializationError(Exception):
    pass


class PaystackInitializationRejected(PaystackInitializationError):
    pass


@dataclass(frozen=True)
class PaystackInitializationResult:
    transaction_reference: str
    authorization_url: str
    access_code: str
    amount_minor: int
    currency: str


def initialize_paystack_test_transaction(
    *,
    email,
    amount,
    transaction_reference,
):
    """Initialize a Paystack test transaction."""

    if (
        not isinstance(email, str)
        or not email.strip()
        or len(email) > 254
        or "@" not in email
    ):
        raise PaystackInitializationRejected(
            "Invalid buyer email."
        )

    if not isinstance(amount, Decimal):
        raise PaystackInitializationRejected(
            "Amount must be Decimal."
        )

    if (
        not amount.is_finite()
        or amount <= 0
        or amount > Decimal("9999999999.99")
        or amount * 100 != (
            amount * 100
        ).to_integral_value()
    ):
        raise PaystackInitializationRejected(
            "Invalid payment amount."
        )

    if (
        not isinstance(transaction_reference, str)
        or not transaction_reference
        or len(transaction_reference) > 100
        or not transaction_reference.isascii()
        or not all(
            character.isalnum()
            or character in "-_"
            for character in transaction_reference
        )
    ):
        raise PaystackInitializationRejected(
            "Invalid transaction reference."
        )

    amount_minor = int(amount * 100)

    secret = get_paystack_test_secret()

    if (
        not isinstance(secret, str)
        or not secret.startswith("sk_test_")
    ):
        raise PaystackInitializationRejected(
            "Test credentials unavailable."
        )

    try:
        response = requests.post(
            "https://api.paystack.co/transaction/initialize",
            headers={
                "Authorization": f"Bearer {secret}",
                "Content-Type": "application/json",
            },
            json={
                "email": email.strip(),
                "amount": amount_minor,
                "currency": "ZAR",
                "reference": transaction_reference,
            },
            timeout=(5, 10),
            verify=True,
            allow_redirects=False,
        )

        response.raise_for_status()

        payload = response.json()

    except (
        requests.RequestException,
        ValueError,
    ) as error:
        raise PaystackInitializationError(
            "Paystack initialization failed."
        ) from error

    if (
        not isinstance(payload, dict)
        or payload.get("status") is not True
        or not isinstance(payload.get("data"), dict)
    ):
        raise PaystackInitializationRejected(
            "Invalid Paystack initialization response."
        )

    data = payload["data"]

    authorization_url = data.get("authorization_url")
    access_code = data.get("access_code")
    returned_reference = data.get("reference")

    if returned_reference != transaction_reference:
        raise PaystackInitializationRejected(
            "Paystack reference mismatch."
        )

    if (
        not isinstance(authorization_url, str)
        or not authorization_url
    ):
        raise PaystackInitializationRejected(
            "Missing authorization URL."
        )

    parsed = urlparse(authorization_url)

    if (
        parsed.scheme != "https"
        or parsed.hostname not in (
            "checkout.paystack.com",
        )
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
    ):
        raise PaystackInitializationRejected(
            "Invalid Paystack authorization URL."
        )

    if (
        not isinstance(access_code, str)
        or not access_code.strip()
    ):
        raise PaystackInitializationRejected(
            "Missing Paystack access code."
        )

    return PaystackInitializationResult(
        transaction_reference=transaction_reference,
        authorization_url=authorization_url,
        access_code=access_code,
        amount_minor=amount_minor,
        currency="ZAR",
    )
