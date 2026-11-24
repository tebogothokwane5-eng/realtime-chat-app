"""Administrator-controlled Paystack reconciliation.

CANDY_PAYSTACK_ADMIN_RECONCILIATION_V1

This service does not expose an HTTP endpoint.

Authorization must be enforced by the calling administrator
route before invoking this service.

Provider verification is performed server-side.
"""

from dataclasses import dataclass


class PaystackReconciliationError(Exception):
    """Reconciliation could not establish a safe outcome."""


@dataclass(frozen=True)
class PaystackReconciliationRequest:
    payment_id: int
    buyer_id: int


def reconcile_paystack_payment(
    *,
    session_factory,
    order_model,
    payment_model,
    request,
    administrator_id,
    audit_model,
):
    """Reconcile one payment without trusting caller-supplied status.

    The caller must already have verified administrator authority.

    This function deliberately does not reset uncertain
    initialization states or create new payment references.
    """

    # CANDY_PAYSTACK_ADMIN_RECONCILIATION_V1
    # CANDY_PAYSTACK_RECONCILIATION_AUDIT_PARAMETERS_V1

    if (
        type(administrator_id) is not int
        or administrator_id <= 0
    ):
        raise PaystackReconciliationError(
            "Invalid administrator identity."
        )

    if audit_model is None:
        raise PaystackReconciliationError(
            "Reconciliation audit model is required."
        )

    from decimal import Decimal
    from sqlalchemy import select

    from .marketplace_paystack_test_trusted_bridge import (
        verify_test_payment,
    )
    from .marketplace_paystack_transaction_coordinator import (
        PaystackTransactionRequest,
        confirm_paystack_transaction,
    )
    from .marketplace_paystack_reconciliation_audit import (
        stage_reconciliation_audit,
    )
    from .marketplace_paystack_reconciliation_outcome_audit import (
        persist_nonconfirmation_audit,
        persist_successful_payment_audit,
    )

    if not isinstance(request, PaystackReconciliationRequest):
        raise PaystackReconciliationError(
            "Invalid reconciliation request."
        )

    if (
        type(request.payment_id) is not int
        or request.payment_id <= 0
        or type(request.buyer_id) is not int
        or request.buyer_id <= 0
    ):
        raise PaystackReconciliationError(
            "Invalid payment identity."
        )

    # Read-only inspection; close session before HTTPS.
    with session_factory() as session:
        payment = session.execute(
            select(payment_model).where(
                payment_model.id == request.payment_id,
                payment_model.buyer_id == request.buyer_id,
            )
        ).scalar_one_or_none()

        if payment is None:
            raise PaystackReconciliationError(
                "Payment not found."
            )

        order = session.execute(
            select(order_model).where(
                order_model.id == payment.order_id,
                order_model.buyer_id == request.buyer_id,
            )
        ).scalar_one_or_none()

        if order is None:
            raise PaystackReconciliationError(
                "Order not found."
            )

        if payment.provider != "paystack":
            raise PaystackReconciliationError(
                "Unsupported provider."
            )

        if payment.currency != "ZAR" or order.currency != "ZAR":
            raise PaystackReconciliationError(
                "Unsupported currency."
            )

        amount = Decimal(str(payment.amount))

        if (
            not amount.is_finite()
            or amount <= 0
            or amount * 100 != (amount * 100).to_integral_value()
            or Decimal(str(order.total_amount)) != amount
        ):
            raise PaystackReconciliationError(
                "Payment amount mismatch."
            )

        reference = payment.transaction_reference
        amount_minor = int(amount * 100)
        status = payment.status
        initialization_status = payment.initialization_status
        order_id = order.id

        if not isinstance(reference, str) or not reference.strip():
            raise PaystackReconciliationError(
                "Invalid transaction reference."
            )

        # Defer successful-payment consistency checks until
        # the initial read-only session has closed.
        # CANDY_PAYSTACK_RECONCILIATION_SESSION_FIX_V1
        if status == "pending" and initialization_status not in (
            "initializing",
            "initialized",
            "failed",
        ):
            raise PaystackReconciliationError(
                "Payment is not eligible for reconciliation."
            )

    # The initial read-only session is now closed.

    # CANDY_PAYSTACK_REQUIRES_REVIEW_SESSION_FIX_V1
    # Non-pending payment states require manual review.
    # Do not change payment or order status.
    if status not in ("successful", "pending"):
        # CANDY_PAYSTACK_REQUIRES_REVIEW_AUDIT_V1
        # Record the outcome without changing payment status.
        persist_nonconfirmation_audit(
            session_factory=session_factory,
            payment_model=payment_model,
            audit_model=audit_model,
            administrator_id=administrator_id,
            payment_id=request.payment_id,
            buyer_id=request.buyer_id,
            outcome="requires_review",
            expected_status=status,
        )

        return {
            "payment_id": request.payment_id,
            "order_id": order_id,
            "outcome": "requires_review",
            "action": "none",
        }

    if status == "successful":
        # CANDY_PAYSTACK_RECONCILIATION_CONSISTENCY_V2
        result = confirm_paystack_transaction(
            session_factory=session_factory,
            order_model=order_model,
            payment_model=payment_model,
            request=PaystackTransactionRequest(
                payment_id=request.payment_id,
                buyer_id=request.buyer_id,
            ),
        )

        if result.get("already_confirmed") is not True:
            raise PaystackReconciliationError(
                "Previously successful payment is inconsistent."
            )

        # CANDY_PAYSTACK_REMAINING_OUTCOME_AUDIT_V1
        # Record the administrator's reconciliation attempt.
        persist_successful_payment_audit(
            session_factory=session_factory,
            order_model=order_model,
            payment_model=payment_model,
            audit_model=audit_model,
            administrator_id=administrator_id,
            payment_id=request.payment_id,
            buyer_id=request.buyer_id,
            expected_order_id=result["order_id"],
        )

        return {
            "payment_id": result["payment_id"],
            "order_id": result["order_id"],
            "outcome": "already_successful",
            "action": "none",
        }

    # Verify directly with Paystack after closing the session.
    try:
        verified = verify_test_payment(
            transaction_reference=reference,
            expected_amount_minor=amount_minor,
        )
    except Exception as exc:
        raise PaystackReconciliationError(
            "Provider verification unavailable or inconclusive."
        ) from exc

    if verified.successful is not True:
        # Keep payment pending; do not confirm an
        # unverified transaction.
        persist_nonconfirmation_audit(
            session_factory=session_factory,
            payment_model=payment_model,
            audit_model=audit_model,
            administrator_id=administrator_id,
            payment_id=request.payment_id,
            buyer_id=request.buyer_id,
            outcome="unresolved",
            expected_reference=reference,
        )

        return {
            "payment_id": request.payment_id,
            "order_id": order_id,
            "outcome": "unresolved",
            "action": "none",
        }

    if (
        verified.transaction_reference != reference
        or verified.amount_minor != amount_minor
        or verified.currency != "ZAR"
        or not str(verified.provider_transaction_id).strip()
    ):
        raise PaystackReconciliationError(
            "Provider verification mismatch."
        )

    # CANDY_PAYSTACK_RECONCILIATION_ATOMIC_AUDIT_V1
    # The coordinator owns the transaction.
    # The audit writer stages a record without committing.
    def atomic_audit_callback(
        *,
        session,
        payment,
        order,
        outcome,
        previous_status,
        resulting_status,
    ):
        if payment.id != request.payment_id:
            raise PaystackReconciliationError(
                "Audit payment identity mismatch."
            )

        if order.id != payment.order_id:
            raise PaystackReconciliationError(
                "Audit order identity mismatch."
            )

        stage_reconciliation_audit(
            session=session,
            audit_model=audit_model,
            administrator_id=administrator_id,
            payment_id=payment.id,
            outcome=outcome,
            previous_status=previous_status,
            resulting_status=resulting_status,
        )

    # Reuse the trusted confirmation coordinator.
    # That coordinator independently verifies Paystack again
    # and performs the database confirmation transaction.
    result = confirm_paystack_transaction(
        session_factory=session_factory,
        order_model=order_model,
        payment_model=payment_model,
        request=PaystackTransactionRequest(
            payment_id=request.payment_id,
            buyer_id=request.buyer_id,
        ),
        audit_callback=atomic_audit_callback,
    )

    already_confirmed = result.get("already_confirmed")

    if type(already_confirmed) is not bool:
        raise PaystackReconciliationError(
            "Invalid confirmation coordinator result."
        )

    # The coordinator's atomic callback records newly
    # confirmed payments. If another transaction already
    # confirmed this payment, record this reconciliation
    # attempt separately without changing payment status.
    if already_confirmed:
        persist_successful_payment_audit(
            session_factory=session_factory,
            order_model=order_model,
            payment_model=payment_model,
            audit_model=audit_model,
            administrator_id=administrator_id,
            payment_id=request.payment_id,
            buyer_id=request.buyer_id,
            expected_order_id=result["order_id"],
        )

    return {
        "payment_id": result["payment_id"],
        "order_id": result["order_id"],
        "outcome": (
            "already_successful"
            if already_confirmed
            else "confirmed"
        ),
        "action": (
            "none"
            if already_confirmed
            else "payment_confirmed"
        ),
    }
