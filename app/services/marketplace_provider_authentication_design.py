"""
BLACKPILL_PROVIDER_AUTHENTICATION_DESIGN_V1

Security architecture for future Paystack and PayFast
payment-provider authentication.

This module documents requirements only.

It does not:
- Read API credentials.
- Contact payment providers.
- Authenticate transactions.
- Connect to PostgreSQL.
- Confirm payments.
- Modify financial records.
"""

from dataclasses import dataclass


class ProviderAuthenticationUnavailable(Exception):
    """Provider authentication is not implemented."""


@dataclass(frozen=True)
class ProviderAuthenticationRequirements:
    server_side_credentials_required: bool = True
    secure_credential_storage_required: bool = True
    authoritative_provider_verification_required: bool = True
    tls_verification_required: bool = True
    request_timeout_required: bool = True
    provider_identity_validation_required: bool = True
    transaction_reference_validation_required: bool = True
    provider_reference_validation_required: bool = True
    exact_amount_validation_required: bool = True
    currency_validation_required: bool = True
    successful_status_required: bool = True
    webhook_authentication_required: bool = True
    webhook_replay_protection_required: bool = True
    transaction_replay_protection_required: bool = True
    idempotency_required: bool = True
    duplicate_confirmation_prevention_required: bool = True
    client_success_claims_rejected: bool = True
    test_manual_confirmation_forbidden: bool = True
    audit_logging_required: bool = True
    fail_closed_required: bool = True


SUPPORTED_PROVIDERS = frozenset({
    "paystack",
    "payfast",
})


def get_provider_authentication_requirements():
    """
    Return immutable authentication requirements.

    These requirements are not proof of implementation.
    """

    return ProviderAuthenticationRequirements()


def authenticate_provider_transaction(
    *,
    provider,
    transaction_reference,
):
    """
    Reserved future authentication entry point.

    Authentication remains deliberately disabled.
    """

    raise ProviderAuthenticationUnavailable(
        "Authenticated payment-provider verification "
        "is not implemented."
    )
