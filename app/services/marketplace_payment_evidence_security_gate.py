"""
BLACKPILL_PAYMENT_EVIDENCE_SECURITY_GATE_V1

Fail-closed payment evidence security boundary.

This module does not authenticate payments.

All payment authorization attempts are rejected until
independently authenticated provider verification is implemented.

No database access.
No network requests.
No payment confirmation.
"""

from dataclasses import dataclass


class PaymentEvidenceSecurityError(RuntimeError):
    pass


class PaymentEvidenceRejected(PaymentEvidenceSecurityError):
    pass


class PaymentAuthorizationUnavailable(PaymentEvidenceSecurityError):
    pass


@dataclass(frozen=True)
class PaymentEvidenceSecurityPolicy:
    reject_simulated_results: bool = True
    reject_client_success_claims: bool = True
    reject_untrusted_dictionaries: bool = True
    reject_untrusted_objects: bool = True
    reject_boolean_success_flags: bool = True
    require_provider_authentication: bool = True
    require_server_side_transaction_lookup: bool = True
    require_exact_amount_match: bool = True
    require_exact_currency_match: bool = True
    require_exact_reference_match: bool = True
    require_replay_protection: bool = True
    require_atomic_confirmation: bool = True
    payment_authorization_disabled: bool = True


def get_payment_evidence_security_policy():
    return PaymentEvidenceSecurityPolicy()


def inspect_untrusted_payment_evidence(*, evidence):
    """
    Classify an untrusted payment-evidence object.

    Classification is informational only.
    It never authenticates or authorizes payments.
    """

    if evidence is None:
        return "missing"

    if isinstance(evidence, bool):
        return "boolean_claim"

    if isinstance(evidence, dict):
        return "untrusted_dictionary"

    if isinstance(evidence, (str, bytes, int, float)):
        return "untrusted_scalar"

    evidence_type = type(evidence)

    if evidence_type.__name__ == "SimulatedServerVerificationResult":
        return "simulated_verification_result"

    if evidence_type.__name__ == "SimulatedPaystackVerificationResult":
        return "simulated_verification_result"

    return "untrusted_object"


def authorize_payment_evidence(*, evidence):
    """
    Deliberately disabled.

    Classification is not authentication.
    Every input must be rejected.
    """

    classification = inspect_untrusted_payment_evidence(
        evidence=evidence
    )

    raise PaymentEvidenceRejected(
        "Payment evidence is not authenticated. "
        "Classification: " + classification
    )


def authorize_marketplace_payment_confirmation(
    *,
    payment_id,
    evidence,
):
    """
    Deliberately disabled.

    No payment confirmation service is called.
    """

    raise PaymentAuthorizationUnavailable(
        "Marketplace payment authorization is disabled."
    )
