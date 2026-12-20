
import logging
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    Payment,
    Customer,
    BlockchainTransaction,
    Refund
)

from app.schemas.payment import PaymentCreate

from app.core.statuses import (
    PaymentStatus,
    RefundStatus,
    TransactionStatus,
    PAYMENT_TRANSITIONS,
    MANUAL_PAYMENT_TRANSITIONS,
    can_transition,
    ensure_transition
)

from app.config import MERCHANT_WALLET_ADDRESS

from app.blockchain import blockchain_service
from app.blockchain.blockchain_service import BlockchainUnavailableError

from app.services.transaction_guard import (
    ensure_transaction_hash_unused,
    TransactionHashAlreadyUsedError,
    TRANSACTION_NOT_FOUND_TIMEOUT
)

logger = logging.getLogger("app")


# ==============================
# Custom exceptions
# ==============================

class PaymentNotFoundError(Exception):
    pass


class InvalidPaymentStatusTransitionError(Exception):
    pass


class CustomerNotFoundError(Exception):
    pass


class CustomerWalletNotLinkedError(Exception):
    pass


class IdempotencyKeyConflictError(Exception):
    pass


__all__ = [
    "TransactionHashAlreadyUsedError",
    "BlockchainUnavailableError",
]


# ==============================
# Idempotency payload validation
# ==============================

def check_idempotency_payload(payment, payment_data):
    """Check whether an existing key belongs to the same request."""

    if (
        payment.customer_id != payment_data.customer_id
        or payment.order_id != payment_data.order_id
        or payment.amount != payment_data.amount
        or payment.currency != payment_data.currency
    ):
        logger.warning(
            "Idempotency key reused with different payment data"
        )

        raise IdempotencyKeyConflictError(
            "Idempotency key has already been used with different payment data"
        )

    return payment


# ==============================
# Create payment with idempotency
# ==============================

def create_payment(
    db: Session,
    payment_data: PaymentCreate,
    idempotency_key: str
):
    logger.info(
        "Payment creation requested: customer_id=%s",
        payment_data.customer_id
    )

    # Step 1: Check whether this key was already used
    existing_payment = db.scalar(
        select(Payment).where(
            Payment.idempotency_key == idempotency_key
        )
    )

    if existing_payment is not None:
        logger.info(
            "Existing payment returned for repeated request: payment_id=%s",
            existing_payment.payment_id
        )

        return check_idempotency_payload(
            existing_payment,
            payment_data
        )

    # Step 2: Find customer
    customer = db.scalar(
        select(Customer).where(
            Customer.id == payment_data.customer_id
        )
    )

    if customer is None:
        logger.warning(
            "Payment creation failed: customer not found"
        )

        raise CustomerNotFoundError("Customer not found")

    # Step 3: Ensure customer has a wallet verified by signature
    if (
        customer.wallet_address is None
        or customer.wallet_verified_at is None
    ):
        logger.warning(
            "Payment creation failed: customer wallet is not verified"
        )

        raise CustomerWalletNotLinkedError(
            "Customer has no verified wallet linked"
        )

    # Step 4: Create payment
    new_payment = Payment(
        payment_id=str(uuid4()),
        idempotency_key=idempotency_key,
        customer_id=customer.id,
        order_id=payment_data.order_id,
        amount=payment_data.amount,
        currency=payment_data.currency,
        wallet_address=customer.wallet_address,
        status=PaymentStatus.AWAITING_CUSTOMER_APPROVAL.value
    )

    try:
        db.add(new_payment)
        db.commit()
        db.refresh(new_payment)

        logger.info(
            "Payment created successfully: payment_id=%s, customer_id=%s",
            new_payment.payment_id,
            new_payment.customer_id
        )

        return new_payment

    except IntegrityError:
        db.rollback()

        logger.warning(
            "Payment creation integrity error"
        )

        # Another simultaneous request may have created this key
        existing_payment = db.scalar(
            select(Payment).where(
                Payment.idempotency_key == idempotency_key
            )
        )

        if existing_payment is not None:
            logger.info(
                "Existing payment returned after concurrent request: payment_id=%s",
                existing_payment.payment_id
            )

            return check_idempotency_payload(
                existing_payment,
                payment_data
            )

        raise


# ==============================
# Get all payments
# ==============================

def get_payments(
    db: Session,
    skip: int = 0,
    limit: int = 10
):
    return (
        db.query(Payment)
        .order_by(Payment.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


# ==============================
# Get one payment
# ==============================

def get_payment(
    db: Session,
    payment_id: str,
    lock: bool = False
):
    query = db.query(Payment).filter(Payment.payment_id == payment_id)

    if lock:
        # Lock the row until commit so that concurrent requests
        # cannot change the same payment at the same time.
        query = query.with_for_update()

    payment = query.first()

    if payment is None:
        logger.warning(
            "Payment not found: payment_id=%s",
            payment_id
        )

        raise PaymentNotFoundError("Payment not found")

    return payment

def get_merchant_payments(
    db: Session,
    skip: int = 0,
    limit: int = 20,
    search: str | None = None
):
    filters = []

    if search:
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                Payment.payment_id.ilike(search_term),
                Payment.order_id.ilike(search_term)
            )
        )

    total = db.scalar(
        select(func.count(Payment.id)).where(*filters)
    ) or 0

    payments = db.scalars(
        select(Payment)
        .where(*filters)
        .order_by(Payment.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()

    if not payments:
        return {
            "items": [],
            "total": total,
            "skip": skip,
            "limit": limit
        }

    payment_ids = [payment.payment_id for payment in payments]

    transactions = db.scalars(
        select(BlockchainTransaction)
        .where(
            BlockchainTransaction.payment_id.in_(payment_ids)
        )
        .order_by(BlockchainTransaction.id.desc())
    ).all()

    refunds = db.scalars(
        select(Refund)
        .where(Refund.payment_id.in_(payment_ids))
        .order_by(Refund.id.desc())
    ).all()

    # Keep the latest transaction and refund for each payment.
    transaction_map = {}
    for transaction in transactions:
        transaction_map.setdefault(
            transaction.payment_id,
            transaction
        )

    refund_map = {}
    for refund in refunds:
        refund_map.setdefault(refund.payment_id, refund)

    items = []

    for payment in payments:
        transaction = transaction_map.get(payment.payment_id)
        refund = refund_map.get(payment.payment_id)

        refund_status = refund.status if refund else None

        items.append({
            "payment_id": payment.payment_id,
            "customer_id": payment.customer_id,
            "order_id": payment.order_id,
            "amount": payment.amount,
            "currency": payment.currency,
            "wallet_address": payment.wallet_address,
            "status": payment.status,
            "created_at": payment.created_at,

            "transaction_hash": (
                transaction.transaction_hash if transaction else None
            ),
            "network": transaction.network if transaction else None,

            "refund_status": refund_status,
            "refund_transaction_hash": (
                refund.transaction_hash if refund else None
            ),
            "refund_created_at": (
                refund.created_at if refund else None
            ),

            "can_refund": (
                payment.status == PaymentStatus.CONFIRMED.value
                and refund is None
            ),
            # Refund created, no transaction sent yet
            "can_continue_refund": (
                refund_status == RefundStatus.PENDING.value
            ),
            # Refund transaction sent, waiting for blockchain confirmation
            "can_check_refund": (
                refund_status == RefundStatus.PENDING_CONFIRMATION.value
            )
        })

    return {
        "items": items,
        "total": total,
        "skip": skip,
        "limit": limit
    }

# ==============================
# Update payment status manually
# ==============================

def update_payment_status(
    db: Session,
    payment_id: str,
    new_status
):
    """
    Manual status change by an API client.

    Only cancelling a payment that is awaiting customer approval is
    allowed. "confirmed" and "refunded" are set only after blockchain
    verification.
    """

    payment = get_payment(db, payment_id, lock=True)

    requested_status = getattr(new_status, "value", new_status)

    try:
        requested = PaymentStatus(requested_status)
    except ValueError:
        requested = None

    if requested is None or not can_transition(
        MANUAL_PAYMENT_TRANSITIONS,
        payment.status,
        requested
    ):
        db.rollback()

        logger.warning(
            "Invalid payment status transition: payment_id=%s, from=%s, to=%s",
            payment_id,
            payment.status,
            requested_status
        )

        raise InvalidPaymentStatusTransitionError(
            f"Cannot change status from {payment.status} to {requested_status}"
        )

    old_status = payment.status

    payment.status = requested.value

    try:
        db.commit()
        db.refresh(payment)

        logger.info(
            "Payment status updated: payment_id=%s, from=%s, to=%s",
            payment.payment_id,
            old_status,
            payment.status
        )

    except Exception:
        db.rollback()

        logger.exception(
            "Failed to update payment status: payment_id=%s",
            payment_id
        )

        raise

    return payment


# ==============================
# Payment transaction: submit and confirm
# ==============================

def _latest_transaction(db: Session, payment_id: str):
    return db.scalar(
        select(BlockchainTransaction)
        .where(BlockchainTransaction.payment_id == payment_id)
        .order_by(BlockchainTransaction.id.desc())
        .limit(1)
    )


def _set_payment_status(payment, new_status: PaymentStatus):
    ensure_transition(PAYMENT_TRANSITIONS, payment.status, new_status)
    payment.status = new_status.value


def _status_payload(payment, transaction, message=None):
    return {
        "payment_id": payment.payment_id,
        "status": payment.status,
        "transaction_hash": (
            transaction.transaction_hash if transaction else None
        ),
        "transaction_status": transaction.status if transaction else None,
        "failure_reason": (
            transaction.failure_reason if transaction else None
        ),
        "network": "sepolia",
        "message": message
    }


def _apply_check_result(payment, transaction, result):
    """Apply a blockchain check result to the payment and transaction."""

    if result["state"] == blockchain_service.CONFIRMED:
        transaction.status = TransactionStatus.CONFIRMED.value
        transaction.failure_reason = None
        transaction.from_address = result["from_address"]
        transaction.to_address = result["to_address"]
        _set_payment_status(payment, PaymentStatus.CONFIRMED)

        logger.info(
            "Payment confirmed on blockchain: payment_id=%s",
            payment.payment_id
        )
        return "Payment confirmed"

    if result["state"] == blockchain_service.REJECTED:
        transaction.status = TransactionStatus.REJECTED.value
        transaction.failure_reason = result["reason"]

        # The customer can pay again with a valid transaction.
        _set_payment_status(
            payment,
            PaymentStatus.AWAITING_CUSTOMER_APPROVAL
        )

        logger.warning(
            "Payment transaction rejected: payment_id=%s, reason=%s",
            payment.payment_id,
            result["reason"]
        )
        return "Transaction rejected: " + result["reason"]

    return result["reason"] or "Waiting for blockchain confirmation"


def _check_transaction(payment, transaction):
    return blockchain_service.check_transfer(
        transaction_hash=transaction.transaction_hash,
        expected_sender=payment.wallet_address,
        expected_recipient=MERCHANT_WALLET_ADDRESS,
        expected_amount=payment.amount,
        not_before=payment.created_at
    )


def submit_payment_transaction(
    db: Session,
    payment_id: str,
    transaction_hash: str
):
    """
    Save the customer's transaction hash and start confirmation.

    The request does not wait for the transaction to be mined.
    The payment moves to "pending_confirmation" and is confirmed by
    refresh_payment_status() (status polling or background check).
    """

    logger.info(
        "Payment transaction submitted: payment_id=%s",
        payment_id
    )

    try:
        payment = get_payment(db, payment_id, lock=True)
        transaction = _latest_transaction(db, payment_id)

        # Repeated request with the same hash: return the current state.
        if (
            transaction is not None
            and transaction.transaction_hash
            and transaction.transaction_hash.lower()
            == transaction_hash.lower()
            and transaction.status != TransactionStatus.REJECTED.value
        ):
            db.rollback()
            return refresh_payment_status(db, payment_id)

        if payment.status == PaymentStatus.PENDING_CONFIRMATION.value:
            raise ValueError(
                "Another transaction is already being confirmed "
                "for this payment"
            )

        if payment.status != PaymentStatus.AWAITING_CUSTOMER_APPROVAL.value:
            raise ValueError(
                "Payment is not awaiting customer approval"
            )

        ensure_transaction_hash_unused(db, transaction_hash)

        # Quick check: reject a wrong transaction immediately.
        # If the RPC provider is unavailable, the hash is still saved
        # and checked later.
        try:
            result = blockchain_service.check_transfer(
                transaction_hash=transaction_hash,
                expected_sender=payment.wallet_address,
                expected_recipient=MERCHANT_WALLET_ADDRESS,
                expected_amount=payment.amount,
                not_before=payment.created_at
            )
        except BlockchainUnavailableError:
            result = None

        if result and result["state"] == blockchain_service.REJECTED:
            raise ValueError(result["reason"])

        transaction = BlockchainTransaction(
            payment_id=payment.payment_id,
            transaction_hash=transaction_hash,
            from_address=payment.wallet_address,
            to_address=MERCHANT_WALLET_ADDRESS,
            amount=payment.amount,
            network="sepolia",
            status=TransactionStatus.PENDING.value
        )
        db.add(transaction)

        _set_payment_status(payment, PaymentStatus.PENDING_CONFIRMATION)

        message = "Waiting for blockchain confirmation"

        if result is not None:
            message = _apply_check_result(payment, transaction, result)

        db.commit()
        db.refresh(payment)
        db.refresh(transaction)

        return _status_payload(payment, transaction, message)

    except IntegrityError:
        db.rollback()
        raise TransactionHashAlreadyUsedError(
            "Transaction hash has already been used"
        )

    except (ValueError, PaymentNotFoundError) as error:
        # Expected business errors: answered with HTTP 400 / 404
        db.rollback()

        logger.warning(
            "Payment transaction rejected: payment_id=%s, reason=%s",
            payment_id,
            error
        )

        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Payment transaction submission failed: payment_id=%s",
            payment_id
        )

        raise


def refresh_payment_status(
    db: Session,
    payment_id: str
):
    """
    Check a pending payment transaction once, without waiting.

    Safe to call many times and from several places at once:
    the payment row is locked while it is updated.
    """

    try:
        payment = get_payment(db, payment_id, lock=True)
        transaction = _latest_transaction(db, payment_id)

        if (
            payment.status != PaymentStatus.PENDING_CONFIRMATION.value
            or transaction is None
            or transaction.status != TransactionStatus.PENDING.value
        ):
            db.rollback()
            return _status_payload(payment, transaction)

        try:
            result = _check_transaction(payment, transaction)
        except BlockchainUnavailableError:
            db.rollback()
            return _status_payload(
                payment,
                transaction,
                "Blockchain service is temporarily unavailable"
            )

        if (
            result["state"] == blockchain_service.PENDING
            and "not visible" in (result["reason"] or "")
            and transaction.created_at is not None
        ):
            submitted_at = transaction.created_at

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

        message = _apply_check_result(payment, transaction, result)

        db.commit()
        db.refresh(payment)
        db.refresh(transaction)

        return _status_payload(payment, transaction, message)

    except Exception:
        db.rollback()
        raise


def pending_payment_ids(db: Session, limit: int = 50):
    return list(db.scalars(
        select(Payment.payment_id)
        .where(Payment.status == PaymentStatus.PENDING_CONFIRMATION.value)
        .order_by(Payment.id)
        .limit(limit)
    ))
