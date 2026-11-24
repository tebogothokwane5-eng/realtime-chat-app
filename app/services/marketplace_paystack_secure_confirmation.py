"""Development-only Paystack confirmation coordinator.

This module is not a production payment endpoint.

It retrieves payment details from database models, requests
server-controlled Paystack test verification, and stages an
atomic confirmation.

The caller owns the database transaction and must commit or
roll back appropriately.

Do not expose this coordinator to production routes before
integration, authorization, and concurrency testing.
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


class SecurePaystackConfirmationError(Exception):
    pass


class SecurePaystackConfirmationRejected(
    SecurePaystackConfirmationError
):
    pass


@dataclass(frozen=True)
class SecurePaystackConfirmationRequest:
    payment_id: int
    buyer_id: int


def confirm_paystack_test_payment(
    *,
    session,
    order_model,
    payment_model,
    request,
):
    """Stage a verified test payment without committing."""

    if not isinstance(
        request,
        SecurePaystackConfirmationRequest,
    ):
        raise SecurePaystackConfirmationRejected(
            "Invalid confirmation request."
        )

    if (
        type(request.payment_id) is not int
        or request.payment_id <= 0
        or type(request.buyer_id) is not int
        or request.buyer_id <= 0
    ):
        raise SecurePaystackConfirmationRejected(
            "Invalid payment or buyer identifier."
        )

    payment = session.execute(
        select(payment_model)
        .where(
            payment_model.id == request.payment_id,
            payment_model.buyer_id == request.buyer_id,
        )
    ).scalar_one_or_none()

    if payment is None:
        raise SecurePaystackConfirmationRejected(
            "Payment not found."
        )

    if payment.provider != "paystack":
        raise SecurePaystackConfirmationRejected(
            "Unsupported payment provider."
        )

    if payment.status != "pending":
        raise SecurePaystackConfirmationRejected(
            "Payment is not pending."
        )

    if payment.currency != "ZAR":
        raise SecurePaystackConfirmationRejected(
            "Unsupported currency."
        )

    amount = Decimal(str(payment.amount))

    if (
        not amount.is_finite()
        or amount <= 0
        or amount * 100 != (
            amount * 100
        ).to_integral_value()
    ):
        raise SecurePaystackConfirmationRejected(
            "Invalid payment amount."
        )

    amount_minor = int(amount * 100)

    reference = payment.transaction_reference

    if (
        not isinstance(reference, str)
        or not reference
        or len(reference) > 100
        or not reference.isascii()
        or not all(
            character.isalnum()
            or character in "-_"
            for character in reference
        )
    ):
        raise SecurePaystackConfirmationRejected(
            "Invalid payment reference."
        )

    order = session.execute(
        select(order_model)
        .where(
            order_model.id == payment.order_id,
            order_model.buyer_id == request.buyer_id,
        )
    ).scalar_one_or_none()

    if order is None:
        raise SecurePaystackConfirmationRejected(
            "Order not found."
        )

    if order.payment_status != "unpaid":
        raise SecurePaystackConfirmationRejected(
            "Order is not unpaid."
        )

    if (
        order.currency != "ZAR"
        or Decimal(str(order.total_amount)) != amount
    ):
        raise SecurePaystackConfirmationRejected(
            "Order and payment amount mismatch."
        )

    verified = verify_test_payment(
        transaction_reference=reference,
        expected_amount_minor=amount_minor,
    )

    if verified.successful is not True:
        raise SecurePaystackConfirmationRejected(
            "Paystack verification was unsuccessful."
        )

    if (
        verified.transaction_reference != reference
        or verified.amount_minor != amount_minor
        or verified.currency != "ZAR"
    ):
        raise SecurePaystackConfirmationRejected(
            "Paystack verification mismatch."
        )

    provider_reference = str(
        verified.provider_transaction_id
    )

    if not provider_reference.strip():
        raise SecurePaystackConfirmationRejected(
            "Missing provider transaction identifier."
        )

    confirmation_request = type(
        "ConfirmationRequest",
        (),
        {
            "payment_id": payment.id,
            "order_id": order.id,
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

    return prepare_atomic_confirmation(
        session=session,
        order_model=order_model,
        payment_model=payment_model,
        request=confirmation_request,
        verified_provider_result=confirmation_evidence,
    )
