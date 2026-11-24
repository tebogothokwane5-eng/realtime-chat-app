
"""Development-only Paystack confirmation transaction coordinator.

Not connected to Flask routes.

The caller must supply an isolated SQLAlchemy session factory.
Never pass a shared or already-active session.

This component performs no network or database operations
until its function is explicitly called.
"""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select

from app.services.marketplace_paystack_test_trusted_bridge import (
    verify_test_payment,
)

from app.services.marketplace_payment_confirmation_database import (
    prepare_atomic_confirmation,
)


class PaystackTransactionError(Exception):
    pass


@dataclass(frozen=True)
class PaystackTransactionRequest:
    payment_id: int
    buyer_id: int



def confirm_paystack_transaction(
    *,
    session_factory,
    order_model,
    payment_model,
    request,
    audit_callback=None,
):
    # CANDY_PAYSTACK_IDEMPOTENT_CONFIRMATION_V1
    # CANDY_PAYSTACK_ATOMIC_AUDIT_CALLBACK_V1
    from decimal import Decimal
    from sqlalchemy import select

    if audit_callback is not None and not callable(audit_callback):
        raise PaystackTransactionError(
            "Invalid audit callback."
        )

    if not isinstance(request, PaystackTransactionRequest):
        raise PaystackTransactionError(
            "Invalid confirmation request."
        )

    if (
        type(request.payment_id) is not int
        or request.payment_id <= 0
        or type(request.buyer_id) is not int
        or request.buyer_id <= 0
    ):
        raise PaystackTransactionError(
            "Invalid payment identity."
        )

    def money(value):
        amount = Decimal(str(value))
        if not amount.is_finite() or amount <= 0:
            raise PaystackTransactionError(
                "Invalid payment amount."
            )
        if amount * 100 != (amount * 100).to_integral_value():
            raise PaystackTransactionError(
                "Invalid payment precision."
            )
        return amount

    def successful_result(payment, order):
        if (
            payment.status != "successful"
            or order.payment_status != "paid"
            or payment.provider != "paystack"
            or payment.order_id != order.id
            or payment.buyer_id != request.buyer_id
            or order.buyer_id != request.buyer_id
            or payment.currency != "ZAR"
            or order.currency != "ZAR"
            or money(payment.amount) != money(order.total_amount)
            or payment.verified_at is None
            or not isinstance(payment.provider_reference, str)
            or not payment.provider_reference.strip()
            or not isinstance(payment.transaction_reference, str)
            or not payment.transaction_reference.strip()
        ):
            raise PaystackTransactionError(
                "Previously confirmed payment is inconsistent."
            )

        return {
            "success": True,
            "payment_id": payment.id,
            "order_id": order.id,
            "status": "successful",
            "already_confirmed": True,
        }

    # Phase 1: Read the payment and order.
    # This session closes before external HTTPS verification.
    with session_factory() as session:
        payment = session.execute(
            select(payment_model).where(
                payment_model.id == request.payment_id,
                payment_model.buyer_id == request.buyer_id,
            )
        ).scalar_one_or_none()

        if payment is None:
            raise PaystackTransactionError(
                "Payment not found."
            )

        order = session.execute(
            select(order_model).where(
                order_model.id == payment.order_id,
                order_model.buyer_id == request.buyer_id,
            )
        ).scalar_one_or_none()

        if order is None:
            raise PaystackTransactionError(
                "Order not found."
            )

        if payment.status == "successful":
            return successful_result(payment, order)

        if (
            payment.status != "pending"
            or payment.provider != "paystack"
            or payment.currency != "ZAR"
            or order.currency != "ZAR"
            or order.payment_status != "unpaid"
        ):
            raise PaystackTransactionError(
                "Payment is not eligible."
            )

        amount = money(payment.amount)

        if money(order.total_amount) != amount:
            raise PaystackTransactionError(
                "Payment amount mismatch."
            )

        reference = payment.transaction_reference
        order_id = order.id
        amount_minor = int(amount * 100)

        if (
            not isinstance(reference, str)
            or not reference
            or len(reference) > 100
            or not reference.isascii()
            or not all(
                character.isalnum() or character in "-_"
                for character in reference
            )
        ):
            raise PaystackTransactionError(
                "Invalid payment reference."
            )

    # Phase 2: Verify directly with Paystack.
    # No database session remains open during HTTPS.
    verified = verify_test_payment(
        transaction_reference=reference,
        expected_amount_minor=amount_minor,
    )

    if (
        verified.successful is not True
        or verified.transaction_reference != reference
        or verified.amount_minor != amount_minor
        or verified.currency != "ZAR"
    ):
        raise PaystackTransactionError(
            "Paystack verification failed."
        )

    provider_reference = str(
        verified.provider_transaction_id
    )

    if (
        not provider_reference.strip()
        or len(provider_reference) > 150
    ):
        raise PaystackTransactionError(
            "Invalid provider transaction identifier."
        )

    confirmation_request = type(
        "ConfirmationRequest",
        (),
        {
            "payment_id": request.payment_id,
            "order_id": order_id,
            "buyer_id": request.buyer_id,
            "provider": "paystack",
            "transaction_reference": reference,
        },
    )()

    confirmation_evidence = type(
        "ConfirmationEvidence",
        (),
        {
            "provider": "paystack",
            "transaction_reference": reference,
            "provider_reference": provider_reference,
            "amount": amount,
            "currency": "ZAR",
            "successful": True,
        },
    )()

    # Phase 3: Serialize final confirmation.
    # Lock order first, then payment, matching the
    # existing database confirmation helper.
    with session_factory() as session:
        with session.begin():
            locked_order = session.execute(
                select(order_model)
                .where(order_model.id == order_id)
                .with_for_update()
            ).scalar_one_or_none()

            if locked_order is None:
                raise PaystackTransactionError(
                    "Order not found."
                )

            locked_payment = session.execute(
                select(payment_model)
                .where(payment_model.id == request.payment_id)
                .with_for_update()
            ).scalar_one_or_none()

            if locked_payment is None:
                raise PaystackTransactionError(
                    "Payment not found."
                )

            # Another request may have confirmed this
            # transaction while we contacted Paystack.
            if locked_payment.status == "successful":
                if (
                    locked_payment.transaction_reference != reference
                    or locked_payment.provider_reference
                    != provider_reference
                ):
                    raise PaystackTransactionError(
                        "Confirmed transaction mismatch."
                    )

                return successful_result(
                    locked_payment,
                    locked_order,
                )

            if (
                locked_payment.status != "pending"
                or locked_order.payment_status != "unpaid"
            ):
                raise PaystackTransactionError(
                    "Payment state changed."
                )

            result = prepare_atomic_confirmation(
                session=session,
                order_model=order_model,
                payment_model=payment_model,
                request=confirmation_request,
                verified_provider_result=confirmation_evidence,
            )

            # Stage audit before transaction commit.
            # The callback must not commit or roll back.
            # Any exception aborts the confirmation transaction.
            if audit_callback is not None:
                audit_callback(
                    session=session,
                    payment=locked_payment,
                    order=locked_order,
                    outcome="confirmed",
                    previous_status="pending",
                    resulting_status="successful",
                )

    return {
        "success": True,
        "payment_id": result["payment_id"],
        "order_id": result["order_id"],
        "status": "successful",
        "already_confirmed": False,
    }
