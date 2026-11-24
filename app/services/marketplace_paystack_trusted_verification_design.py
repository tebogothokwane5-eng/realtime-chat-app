"""
BLACKPILL_PAYSTACK_TRUSTED_VERIFICATION_DESIGN_V1

Security requirements for future server-side Paystack verification.

IMPORTANT:
- Requirements are documentation, not implemented controls.
- No real Paystack requests.
- No database connections.
- No environment access.
- No payment confirmation.
"""

from dataclasses import dataclass


class TrustedPaystackVerificationUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class PaystackVerificationRequirements:
    server_side_verification_required: bool = True
    trusted_database_reference_required: bool = True
    trusted_database_amount_required: bool = True
    trusted_database_currency_required: bool = True
    secure_secret_key_required: bool = True
    authenticated_https_required: bool = True
    fixed_provider_endpoint_required: bool = True
    redirect_protection_required: bool = True
    request_timeout_required: bool = True
    provider_response_validation_required: bool = True
    exact_reference_match_required: bool = True
    exact_amount_match_required: bool = True
    currency_match_required: bool = True
    successful_status_required: bool = True
    provider_transaction_id_required: bool = True
    replay_protection_required: bool = True
    idempotency_required: bool = True
    atomic_database_transaction_required: bool = True
    audit_record_required: bool = True
    fail_closed_required: bool = True
    client_payment_claims_rejected: bool = True
    payment_confirmation_requires_separate_authorization: bool = True


def get_paystack_verification_requirements():
    return PaystackVerificationRequirements()


def verify_trusted_paystack_transaction(
    *,
    transaction_reference,
):
    """
    Future trusted Paystack verification entry point.

    Deliberately disabled.

    No HTTP requests, database access, or payment confirmation.
    """

    raise TrustedPaystackVerificationUnavailable(
        "Trusted Paystack verification is not implemented."
    )
