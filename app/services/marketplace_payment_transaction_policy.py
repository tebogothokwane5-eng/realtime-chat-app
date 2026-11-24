"""
BLACKPILL_PAYMENT_TRANSACTION_POLICY_V1

Marketplace payment confirmation transaction policy.

This module defines security requirements for a future
payment confirmation implementation.

SECURITY:
- No database connections.
- No database writes.
- No provider HTTP requests.
- No payment confirmation.
- No seller payouts.

A policy object is not authorization to confirm a payment.
"""

from dataclasses import dataclass


class PaymentTransactionPolicyError(Exception):
    """Payment transaction policy validation failed."""


@dataclass(frozen=True)
class PaymentTransactionPolicy:
    lock_order_before_payment: bool = True
    require_authenticated_provider: bool = True
    require_matching_transaction_reference: bool = True
    require_matching_provider_reference: bool = True
    require_matching_buyer: bool = True
    require_matching_order: bool = True
    require_exact_amount: bool = True
    require_matching_currency: bool = True
    require_pending_payment: bool = True
    require_unpaid_order: bool = True
    require_unique_successful_payment: bool = True
    require_atomic_status_updates: bool = True
    require_rollback_on_failure: bool = True
    require_idempotent_duplicate_handling: bool = True
    require_audit_record: bool = True


REQUIRED_POLICY_FIELDS = (
    "lock_order_before_payment",
    "require_authenticated_provider",
    "require_matching_transaction_reference",
    "require_matching_provider_reference",
    "require_matching_buyer",
    "require_matching_order",
    "require_exact_amount",
    "require_matching_currency",
    "require_pending_payment",
    "require_unpaid_order",
    "require_unique_successful_payment",
    "require_atomic_status_updates",
    "require_rollback_on_failure",
    "require_idempotent_duplicate_handling",
    "require_audit_record",
)


def validate_transaction_policy(policy):
    """
    Validate that all mandatory security rules are enabled.

    This validates policy configuration only.

    It does not authenticate provider evidence,
    inspect the database, or authorize payment confirmation.
    """

    if type(policy) is not PaymentTransactionPolicy:
        raise PaymentTransactionPolicyError(
            "Invalid payment transaction policy."
        )

    for field in REQUIRED_POLICY_FIELDS:
        if getattr(policy, field) is not True:
            raise PaymentTransactionPolicyError(
                f"Required security rule disabled: {field}"
            )

    return True


def authorize_payment_confirmation(*, policy):
    """
    Fail closed until authenticated provider verification
    and atomic payment confirmation are implemented.
    """

    validate_transaction_policy(policy)

    raise PaymentTransactionPolicyError(
        "Payment confirmation is unavailable. "
        "Transaction policy validation is not authorization."
    )
