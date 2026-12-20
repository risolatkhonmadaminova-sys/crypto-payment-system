
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Payment, Refund
from app.config import MERCHANT_WALLET_ADDRESS
from app.core.statuses import (
    PaymentStatus,
    RefundStatus,
    PAYMENT_TRANSITIONS,
    REFUND_TRANSITIONS,
    ensure_transition
)
from app.blockchain import blockchain_service
from app.blockchain.blockchain_service import (
    prepare_refund_transaction,
    BlockchainUnavailableError
)
from app.services.transaction_guard import (
    ensure_transaction_hash_unused,
    TransactionHashAlreadyUsedError,
    TRANSACTION_NOT_FOUND_TIMEOUT
)


logger = logging.getLogger("app")


# Lock order is always: payment, then refund.
# The same order in every function prevents deadlocks.

def _lock_payment(db: Session, payment_id: str):
    return db.scalar(
        select(Payment)
        .where(Payment.payment_id == payment_id)
        .with_for_update()
    )


def _lock_refund(db: Session, payment_id: str):
    return db.scalar(
        select(Refund)
        .where(Refund.payment_id == payment_id)
        .with_for_update()
    )


def _set_refund_status(refund, new_status: RefundStatus):
    ensure_transition(REFUND_TRANSITIONS, refund.status, new_status)
    refund.status = new_status.value


def _set_payment_status(payment, new_status: PaymentStatus):
    ensure_transition(PAYMENT_TRANSITIONS, payment.status, new_status)
    payment.status = new_status.value


def _refund_payload(refund, payment=None, message=None):
    return {
        "payment_id": refund.payment_id,
        "transaction_hash": refund.transaction_hash,
        "amount": str(refund.amount),
        "from_address": refund.from_address,
        "to_address": refund.to_address,
        "status": refund.status,
        "payment_status": payment.status if payment else None,
        "failure_reason": refund.failure_reason,
        "network": "sepolia",
        "message": message
    }


def create_refund(
    db: Session,
    payment_id: str
):
    try:
        # Step 1: Find and lock the original payment
        payment = _lock_payment(db, payment_id)

        if payment is None:
            raise ValueError("Payment not found")

        # Step 2: Only confirmed (paid) payments can be refunded
        if payment.status != PaymentStatus.CONFIRMED.value:
            raise ValueError(
                "Only confirmed payments can be refunded"
            )

        # Step 3: A payment can have only one refund
        existing_refund = db.scalar(
            select(Refund).where(Refund.payment_id == payment_id)
        )

        if existing_refund is not None:
            raise ValueError(
                "Refund already exists for this payment"
            )

        # Step 4: Create refund record (full amount back to the customer)
        refund = Refund(
            payment_id=payment.payment_id,
            amount=payment.amount,
            from_address=MERCHANT_WALLET_ADDRESS,
            to_address=payment.wallet_address,
            status=RefundStatus.PENDING.value
        )

        db.add(refund)
        db.commit()
        db.refresh(refund)

        logger.info("Refund created: payment_id=%s", payment_id)

        return refund

    except IntegrityError:
        # The unique constraint caught a concurrent duplicate.
        db.rollback()
        raise ValueError("Refund already exists for this payment")

    except Exception:
        db.rollback()
        raise


def prepare_refund(
    db: Session,
    payment_id: str
):
    # Step 1: Find refund
    refund = db.scalar(
        select(Refund).where(
            Refund.payment_id == payment_id
        )
    )

    if refund is None:
        raise ValueError("Refund not found")

    # Step 2: A transaction must not be prepared twice
    if refund.status == RefundStatus.PENDING_CONFIRMATION.value:
        raise ValueError(
            "Refund transaction has already been sent and is "
            "waiting for confirmation"
        )

    if refund.status != RefundStatus.PENDING.value:
        raise ValueError(
            "Refund is not awaiting processing"
        )

    # Step 3: Prepare blockchain transaction
    transaction_data = prepare_refund_transaction(
        recipient_address=refund.to_address,
        amount_eth=refund.amount
    )

    # Step 4: Return unsigned transaction
    return {
        "payment_id": refund.payment_id,
        "from": transaction_data["from"],
        "to": transaction_data["to"],
        "value_wei": transaction_data["value_wei"],
        "chain_id": transaction_data["chain_id"],
        "estimated_gas": transaction_data["estimated_gas"],
        "estimated_gas_fee_wei": (
            transaction_data["estimated_gas_fee_wei"]
        ),
        "status": "awaiting_merchant_approval",
        "network": "sepolia"
    }


def _check_refund(refund):
    return blockchain_service.check_transfer(
        transaction_hash=refund.transaction_hash,
        expected_sender=refund.from_address,
        expected_recipient=refund.to_address,
        expected_amount=refund.amount,
        not_before=refund.created_at
    )


def _apply_check_result(refund, payment, result):
    if result["state"] == blockchain_service.CONFIRMED:
        _set_refund_status(refund, RefundStatus.CONFIRMED)
        refund.failure_reason = None
        _set_payment_status(payment, PaymentStatus.REFUNDED)

        logger.info(
            "Refund confirmed on blockchain: payment_id=%s",
            refund.payment_id
        )
        return "Refund confirmed"

    if result["state"] == blockchain_service.REJECTED:
        # The merchant can send a correct refund transaction again.
        _set_refund_status(refund, RefundStatus.PENDING)
        refund.failure_reason = result["reason"]
        refund.transaction_hash = None
        refund.transaction_submitted_at = None

        logger.warning(
            "Refund transaction rejected: payment_id=%s, reason=%s",
            refund.payment_id,
            result["reason"]
        )
        return "Refund transaction rejected: " + result["reason"]

    return result["reason"] or "Waiting for blockchain confirmation"


def submit_refund_transaction(
    db: Session,
    payment_id: str,
    transaction_hash: str
):
    """
    Save the merchant's refund transaction hash without waiting.

    The refund moves to "pending_confirmation" and is confirmed by
    refresh_refund_status().
    """

    try:
        payment = _lock_payment(db, payment_id)
        refund = _lock_refund(db, payment_id)

        if refund is None:
            raise ValueError("Refund not found")

        if payment is None:
            raise ValueError("Payment not found")

        # Repeated request with the same hash: return the current state.
        if (
            refund.transaction_hash
            and refund.transaction_hash.lower() == transaction_hash.lower()
        ):
            db.rollback()
            return refresh_refund_status(db, payment_id)

        if refund.status == RefundStatus.PENDING_CONFIRMATION.value:
            raise ValueError(
                "Another refund transaction is already being confirmed"
            )

        if refund.status != RefundStatus.PENDING.value:
            raise ValueError(
                "Refund is not awaiting processing"
            )

        ensure_transaction_hash_unused(db, transaction_hash)

        try:
            result = blockchain_service.check_transfer(
                transaction_hash=transaction_hash,
                expected_sender=refund.from_address,
                expected_recipient=refund.to_address,
                expected_amount=refund.amount,
                not_before=refund.created_at
            )
        except BlockchainUnavailableError:
            result = None

        if result and result["state"] == blockchain_service.REJECTED:
            raise ValueError(result["reason"])

        refund.transaction_hash = transaction_hash
        refund.transaction_submitted_at = datetime.now(timezone.utc)
        refund.failure_reason = None
        _set_refund_status(refund, RefundStatus.PENDING_CONFIRMATION)

        message = "Waiting for blockchain confirmation"

        if result is not None:
            message = _apply_check_result(refund, payment, result)

        db.commit()
        db.refresh(refund)
        db.refresh(payment)

        return _refund_payload(refund, payment, message)

    except IntegrityError:
        db.rollback()
        raise TransactionHashAlreadyUsedError(
            "Transaction hash has already been used"
        )

    except Exception:
        db.rollback()
        raise


def refresh_refund_status(
    db: Session,
    payment_id: str
):
    """Check a pending refund transaction once, without waiting."""

    try:
        payment = _lock_payment(db, payment_id)
        refund = _lock_refund(db, payment_id)

        if refund is None:
            raise ValueError("Refund not found")

        if (
            refund.status != RefundStatus.PENDING_CONFIRMATION.value
            or not refund.transaction_hash
        ):
            db.rollback()
            return _refund_payload(refund, payment)

        try:
            result = _check_refund(refund)
        except BlockchainUnavailableError:
            db.rollback()
            return _refund_payload(
                refund,
                payment,
                "Blockchain service is temporarily unavailable"
            )

        submitted_at = refund.transaction_submitted_at

        if (
            result["state"] == blockchain_service.PENDING
            and "not visible" in (result["reason"] or "")
            and submitted_at is not None
        ):
            if submitted_at.tzinfo is None:
                submitted_at = submitted_at.replace(tzinfo=timezone.utc)

            if (
                datetime.now(timezone.utc) - submitted_at
                > TRANSACTION_NOT_FOUND_TIMEOUT
            ):
                result = {
                    **result,
                    "state": blockchain_service.REJECTED,
                    "reason": "Transaction was not found on Sepolia"
                }

        message = _apply_check_result(refund, payment, result)

        db.commit()
        db.refresh(refund)
        db.refresh(payment)

        return _refund_payload(refund, payment, message)

    except Exception:
        db.rollback()
        raise


def pending_refund_payment_ids(db: Session, limit: int = 50):
    return list(db.scalars(
        select(Refund.payment_id)
        .where(Refund.status == RefundStatus.PENDING_CONFIRMATION.value)
        .order_by(Refund.id)
        .limit(limit)
    ))
