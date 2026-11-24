"""CANDY Paystack administrator reconciliation audit writer.

CANDY_PAYSTACK_RECONCILIATION_AUDIT_WRITER_V1

This service stages an audit record in a caller-owned
SQLAlchemy transaction.

It does not independently commit or roll back.

The administrator identity must originate from an
authenticated and authorized administrator route.

This module does not verify payments or authorize
payment confirmation.
"""


class ReconciliationAuditError(Exception):
    """Invalid reconciliation audit request."""


ALLOWED_OUTCOMES = frozenset({
    "confirmed",
    "already_successful",
    "unresolved",
    "requires_review",
    "rejected",
    "error",
})

ALLOWED_STATUSES = frozenset({
    "pending",
    "successful",
    "failed",
    "cancelled",
})


def stage_reconciliation_audit(
    *,
    session,
    audit_model,
    administrator_id,
    payment_id,
    outcome,
    previous_status,
    resulting_status,
):
    """Stage an audit record without committing.

    The caller owns the transaction.

    This function does not determine whether a payment
    is successful. It records the caller's supplied
    reconciliation outcome after validation.
    """

    if session is None:
        raise ReconciliationAuditError(
            "An active database session is required."
        )

    if audit_model is None:
        raise ReconciliationAuditError(
            "An audit model is required."
        )

    if (
        type(administrator_id) is not int
        or administrator_id <= 0
    ):
        raise ReconciliationAuditError(
            "Invalid administrator identity."
        )

    if (
        type(payment_id) is not int
        or payment_id <= 0
    ):
        raise ReconciliationAuditError(
            "Invalid payment identity."
        )

    if outcome not in ALLOWED_OUTCOMES:
        raise ReconciliationAuditError(
            "Unsupported reconciliation outcome."
        )

    if previous_status not in ALLOWED_STATUSES:
        raise ReconciliationAuditError(
            "Invalid previous payment status."
        )

    if resulting_status not in ALLOWED_STATUSES:
        raise ReconciliationAuditError(
            "Invalid resulting payment status."
        )

    if outcome == "confirmed":
        if (
            previous_status != "pending"
            or resulting_status != "successful"
        ):
            raise ReconciliationAuditError(
                "Confirmed outcome requires pending-to-successful transition."
            )

    if outcome != "confirmed":
        if previous_status != resulting_status:
            raise ReconciliationAuditError(
                "Non-confirmation outcomes must not change payment status."
            )

    record = audit_model(
        payment_id=payment_id,
        administrator_id=administrator_id,
        action="reconcile",
        outcome=outcome,
        previous_status=previous_status,
        resulting_status=resulting_status,
    )

    session.add(record)

    return record
