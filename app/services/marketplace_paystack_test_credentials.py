"""
CANDY Marketplace — Server-Side Paystack Test Credentials.

DEVELOPMENT ONLY.

This module retrieves a Paystack TEST secret from the process
environment when explicitly called.

It does not:
- Read .env files.
- Print credential values.
- Connect to Paystack.
- Connect to PostgreSQL.
- Register Flask routes.
- Activate payment confirmation.

Never expose this function through an HTTP endpoint.
"""

import os


class PaystackTestCredentialError(Exception):
    """Paystack test credentials are unavailable or invalid."""


_ENVIRONMENT_KEY = "CANDY_PAYSTACK_TEST_SECRET_KEY"


def get_paystack_test_secret():
    """
    Return a validated test secret from the server process environment.

    Only trusted server-side application code may call this function.
    """

    secret = os.environ.get(_ENVIRONMENT_KEY)

    if (
        not isinstance(secret, str)
        or not secret.startswith("sk_test_")
        or len(secret) <= len("sk_test_")
        or not secret.isascii()
        or not secret.isprintable()
        or any(character.isspace() for character in secret)
    ):
        raise PaystackTestCredentialError(
            "Paystack test credentials are unavailable."
        )

    return secret
