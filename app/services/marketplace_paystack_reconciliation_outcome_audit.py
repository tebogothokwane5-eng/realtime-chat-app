"""Transactional audit logging for non-confirmation outcomes.

CANDY_PAYSTACK_NONCONFIRMATION_AUDIT_V1

This helper does not verify Paystack payments.
It does not change payment or order status.
It does not authorize administrators.

Authorization must be performed by the caller.
"""

from sqlalchemy import select

from .marketplace_paystack_reconciliation_audit import (
    stage_reconciliation_audit,
)


class ReconciliationOutcomeAuditError(Exception):
    """Non-confirmation audit could not be safely recorded."""


NONCONFIRMATION_OUTCOMES = frozenset({
    "already_successful",
    "unresolved",
    "requires_review",
    "rejected",
    "error",
})


def persist_nonconfirmation_audit(
    *,
    session_factory,
    payment_model,
    audit_model,
    administrator_id,
    payment_id,
    buyer_id,
    outcome,
    expected_status=None,
    expected_reference=None,
):
    """Persist an audit record without changing payment status.

    Locks the payment row and records its current status.
    The audit insertion commits with this transaction.

    This helper does not independently verify payment success.
    """

    if (
        type(administrator_id) is not int
        or administrator_id <= 0
    ):
        raise ReconciliationOutcomeAuditError(
            "Invalid administrator identity."
        )

    if (
        type(payment_id) is not int
        or payment_id <= 0
        or type(buyer_id) is not int
        or buyer_id <= 0
    ):
        raise ReconciliationOutcomeAuditError(
            "Invalid payment identity."
        )

    if outcome not in NONCONFIRMATION_OUTCOMES:
        raise ReconciliationOutcomeAuditError(
            "Unsupported non-confirmation outcome."
        )

    # CANDY_PAYSTACK_STALE_REVIEW_AUDIT_GUARD_V1
    # A review audit must match the status originally
    # observed by the reconciliation service.
    if outcome == "requires_review":
        if expected_status not in ("failed", "cancelled"):
            raise ReconciliationOutcomeAuditError(
                "Invalid expected review status."
            )

    elif expected_status is not None:
        raise ReconciliationOutcomeAuditError(
            "Unexpected expected_status parameter."
        )

    # CANDY_PAYSTACK_UNRESOLVED_REFERENCE_GUARD_V1
    # Only unresolved outcomes may supply a transaction
    # reference, and they must supply a valid one.
    if outcome == "unresolved":
        if (
            not isinstance(expected_reference, str)
            or not expected_reference.strip()
        ):
            raise ReconciliationOutcomeAuditError(
                "Invalid expected transaction reference."
            )

    elif expected_reference is not None:
        raise ReconciliationOutcomeAuditError(
            "Unexpected expected_reference parameter."
        )

    with session_factory() as session:
        with session.begin():
            payment = session.execute(
                select(payment_model)
                .where(
                    payment_model.id == payment_id,
                    payment_model.buyer_id == buyer_id,
                )
                .with_for_update()
            ).scalar_one_or_none()

            if payment is None:
                raise ReconciliationOutcomeAuditError(
                    "Payment not found."
                )

            current_status = payment.status

            if (
                outcome == "unresolved"
                and payment.transaction_reference != expected_reference
            ):
                raise ReconciliationOutcomeAuditError(
                    "Payment reference changed during reconciliation."
                )

            if (
                outcome == "requires_review"
                and current_status != expected_status
            ):
                raise ReconciliationOutcomeAuditError(
                    "Payment status changed during reconciliation."
                )

            if current_status not in (
                "pending",
                "successful",
                "failed",
                "cancelled",
            ):
                raise ReconciliationOutcomeAuditError(
                    "Unsupported payment status."
                )

            # An already-successful audit must reflect
            # a currently successful payment.
            if (
                outcome == "already_successful"
                and current_status != "successful"
            ):
                raise ReconciliationOutcomeAuditError(
                    "Payment is not currently successful."
                )

            # Do not claim a payment remains unresolved
            # if another transaction already confirmed it.
            if (
                outcome == "unresolved"
                and current_status != "pending"
            ):
                raise ReconciliationOutcomeAuditError(
                    "Payment status changed during reconciliation."
                )

            # CANDY_PAYSTACK_OUTCOME_STATUS_VALIDATION_V1
            # Manual review is appropriate only for
            # failed or cancelled payment transactions.
            if (
                outcome == "requires_review"
                and current_status not in ("failed", "cancelled")
            ):
                raise ReconciliationOutcomeAuditError(
                    "Payment status changed during reconciliation."
                )

            stage_reconciliation_audit(
                session=session,
                audit_model=audit_model,
                administrator_id=administrator_id,
                payment_id=payment.id,
                outcome=outcome,
                previous_status=current_status,
                resulting_status=current_status,
            )

    return {
        "payment_id": payment_id,
        "outcome": outcome,
        "audit_recorded": True,
    }


# CANDY_PAYSTACK_SUCCESSFUL_AUDIT_CONSISTENCY_V1
def persist_successful_payment_audit(
    *,
    session_factory,
    order_model,
    payment_model,
    audit_model,
    administrator_id,
    payment_id,
    buyer_id,
    expected_order_id,
):
    """Audit an already-confirmed payment and its paid order.

    Lock order first, then payment, matching the confirmation
    coordinator's transaction lock ordering.

    No payment or order status is changed here.
    """
    from decimal import Decimal, InvalidOperation

    if (
        type(administrator_id) is not int
        or administrator_id <= 0
        or type(payment_id) is not int
        or payment_id <= 0
        or type(buyer_id) is not int
        or buyer_id <= 0
        or type(expected_order_id) is not int
        or expected_order_id <= 0
    ):
        raise ReconciliationOutcomeAuditError(
            "Invalid successful audit identity."
        )

    if audit_model is None:
        raise ReconciliationOutcomeAuditError(
            "Audit model is required."
        )

    with session_factory() as session:
        with session.begin():
            # Preserve coordinator lock order: ORDER -> PAYMENT.
            order = session.execute(
                select(order_model)
                .where(
                    order_model.id == expected_order_id,
                    order_model.buyer_id == buyer_id,
                )
                .with_for_update()
            ).scalar_one_or_none()

            if order is None:
                raise ReconciliationOutcomeAuditError(
                    "Expected order not found."
                )

            payment = session.execute(
                select(payment_model)
                .where(
                    payment_model.id == payment_id,
                    payment_model.buyer_id == buyer_id,
                    payment_model.order_id == expected_order_id,
                )
                .with_for_update()
            ).scalar_one_or_none()

            if payment is None:
                raise ReconciliationOutcomeAuditError(
                    "Expected payment not found."
                )

            if (
                payment.status != "successful"
                or order.payment_status != "paid"
                or payment.provider != "paystack"
                or payment.currency != "ZAR"
                or order.currency != "ZAR"
                or payment.verified_at is None
                or not isinstance(
                    payment.transaction_reference, str
                )
                or not payment.transaction_reference.strip()
                or not isinstance(
                    payment.provider_reference, str
                )
                or not payment.provider_reference.strip()
            ):
                raise ReconciliationOutcomeAuditError(
                    "Successful payment consistency check failed."
                )

            try:
                payment_amount = Decimal(str(payment.amount))
                order_amount = Decimal(str(order.total_amount))
            except (InvalidOperation, ValueError, TypeError) as exc:
                raise ReconciliationOutcomeAuditError(
                    "Invalid successful payment amount."
                ) from exc

            if (
                not payment_amount.is_finite()
                or not order_amount.is_finite()
                or payment_amount <= 0
                or payment_amount != order_amount
                or (
                    payment_amount * 100
                    != (payment_amount * 100).to_integral_value()
                )
            ):
                raise ReconciliationOutcomeAuditError(
                    "Successful payment amount mismatch."
                )

            stage_reconciliation_audit(
                session=session,
                audit_model=audit_model,
                administrator_id=administrator_id,
                payment_id=payment.id,
                outcome="already_successful",
                previous_status="successful",
                resulting_status="successful",
            )

    return {
        "payment_id": payment_id,
        "order_id": expected_order_id,
        "outcome": "already_successful",
        "audit_recorded": True,
    }
