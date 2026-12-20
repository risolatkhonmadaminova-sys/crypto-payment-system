"""
Customer payment lifecycle on a real database (SQLite or PostgreSQL).

The blockchain is replaced by FakeChain (see conftest.py), so the tests
control whether a transaction is pending, confirmed or rejected.

Covers test cases:
TC-CP-017, TC-CP-018, TC-CP-019, TC-CP-022 … TC-CP-030, TC-CP-032, TC-CP-033
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.blockchain import blockchain_service
from app.db.models import BlockchainTransaction
from app.schemas.payment import PaymentCreate
from app.services import payment_service, reconciler
from app.services.payment_service import (
    create_payment,
    submit_payment_transaction,
    refresh_payment_status,
    update_payment_status,
    CustomerWalletNotLinkedError,
    InvalidPaymentStatusTransitionError
)
from app.services.transaction_guard import TransactionHashAlreadyUsedError

from tests.conftest import tx_hash, OTHER_WALLET


CONFIRMED = blockchain_service.CONFIRMED
REJECTED = blockchain_service.REJECTED


def transactions_of(db_session, payment):
    return db_session.scalars(
        select(BlockchainTransaction)
        .where(BlockchainTransaction.payment_id == payment.payment_id)
        .order_by(BlockchainTransaction.id)
    ).all()


# --------------------------------------------------
# Creating payments
# --------------------------------------------------

# TC-CP-022: Wallet declared but not verified by signature
def test_tc_cp_022_payment_requires_verified_wallet(
    db_session,
    make_customer
):
    customer = make_customer(verified=False)

    with pytest.raises(CustomerWalletNotLinkedError):
        create_payment(
            db_session,
            PaymentCreate(
                customer_id=customer.id,
                order_id="ORDER-1",
                amount=Decimal("0.01"),
                currency="ETH"
            ),
            "key-unverified"
        )


# TC-CP-022 (positive): verified wallet can pay
def test_tc_cp_022_payment_created_for_verified_wallet(
    db_session,
    make_customer
):
    customer = make_customer(verified=True)

    payment = create_payment(
        db_session,
        PaymentCreate(
            customer_id=customer.id,
            order_id="ORDER-2",
            amount=Decimal("0.01"),
            currency="ETH"
        ),
        "key-verified"
    )

    assert payment.status == "awaiting_customer_approval"
    assert payment.wallet_address == customer.wallet_address


# --------------------------------------------------
# Submitting and confirming the transaction
# --------------------------------------------------

# TC-CP-023: Hash of a transaction that is not mined yet
def test_tc_cp_023_submit_returns_immediately_as_pending(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()

    result = submit_payment_transaction(
        db_session,
        payment.payment_id,
        tx_hash("a")
    )

    assert result["status"] == "pending_confirmation"
    assert result["transaction_status"] == "pending"

    db_session.refresh(payment)
    assert payment.status == "pending_confirmation"
    assert len(transactions_of(db_session, payment)) == 1


# TC-CP-024: Status check after the transaction is mined
def test_tc_cp_024_status_check_confirms_payment(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    submit_payment_transaction(db_session, payment.payment_id, tx_hash("a"))

    # Still pending
    result = refresh_payment_status(db_session, payment.payment_id)
    assert result["status"] == "pending_confirmation"

    # Mined and valid
    fake_chain.set(tx_hash("a"), CONFIRMED)
    result = refresh_payment_status(db_session, payment.payment_id)

    assert result["status"] == "confirmed"
    assert result["transaction_status"] == "confirmed"


# TC-CP-024: Already mined at submit time -> confirmed at once
def test_tc_cp_024_already_mined_transaction_confirmed_at_submit(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    fake_chain.set(tx_hash("b"), CONFIRMED)

    result = submit_payment_transaction(
        db_session,
        payment.payment_id,
        tx_hash("b")
    )

    assert result["status"] == "confirmed"


# TC-CP-025: Transaction rejected during confirmation
def test_tc_cp_025_rejected_transaction_returns_payment_to_customer(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    submit_payment_transaction(db_session, payment.payment_id, tx_hash("a"))

    fake_chain.set(tx_hash("a"), REJECTED, "Transaction failed on the blockchain")
    result = refresh_payment_status(db_session, payment.payment_id)

    assert result["status"] == "awaiting_customer_approval"
    assert result["transaction_status"] == "rejected"
    assert result["failure_reason"] == "Transaction failed on the blockchain"

    # The customer can pay again with a new transaction.
    fake_chain.set(tx_hash("c"), CONFIRMED)
    result = submit_payment_transaction(
        db_session,
        payment.payment_id,
        tx_hash("c")
    )

    assert result["status"] == "confirmed"
    assert len(transactions_of(db_session, payment)) == 2


# TC-CP-026: Wrong transaction is rejected at submit time
def test_tc_cp_026_wrong_transaction_rejected_immediately(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    fake_chain.set(
        tx_hash("d"),
        REJECTED,
        "Transaction amount does not match the expected amount"
    )

    with pytest.raises(ValueError, match="amount does not match"):
        submit_payment_transaction(
            db_session,
            payment.payment_id,
            tx_hash("d")
        )

    db_session.refresh(payment)
    assert payment.status == "awaiting_customer_approval"
    assert transactions_of(db_session, payment) == []


# TC-CP-027: The same hash is submitted twice (retry)
def test_tc_cp_027_repeated_submit_is_idempotent(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()

    submit_payment_transaction(db_session, payment.payment_id, tx_hash("a"))
    result = submit_payment_transaction(
        db_session,
        payment.payment_id,
        tx_hash("a")
    )

    assert result["status"] == "pending_confirmation"
    assert len(transactions_of(db_session, payment)) == 1


# TC-CP-027: A different hash while one is being confirmed
def test_tc_cp_027_second_transaction_rejected_while_pending(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    submit_payment_transaction(db_session, payment.payment_id, tx_hash("a"))

    with pytest.raises(ValueError, match="already being confirmed"):
        submit_payment_transaction(
            db_session,
            payment.payment_id,
            tx_hash("b")
        )


# TC-CP-028: A hash already used by another payment
def test_tc_cp_028_hash_used_by_another_payment(
    db_session,
    make_payment,
    make_customer,
    fake_chain
):
    first = make_payment()
    second = make_payment(
        customer=make_customer(
            wallet_address="0x4444444444444444444444444444444444444444"
        )
    )

    submit_payment_transaction(db_session, first.payment_id, tx_hash("a"))

    with pytest.raises(TransactionHashAlreadyUsedError):
        submit_payment_transaction(
            db_session,
            second.payment_id,
            tx_hash("A")  # same hash in upper case
        )


# TC-CP-028: A hash already used by a refund
def test_tc_cp_028_hash_used_by_refund(
    db_session,
    make_payment,
    make_customer,
    make_refund,
    fake_chain
):
    refunded = make_payment(status="confirmed")
    make_refund(
        refunded,
        status="pending_confirmation",
        transaction_hash=tx_hash("e")
    )

    payment = make_payment(customer=make_customer(wallet_address=OTHER_WALLET))

    with pytest.raises(TransactionHashAlreadyUsedError):
        submit_payment_transaction(
            db_session,
            payment.payment_id,
            tx_hash("e")
        )


# TC-CP-029: RPC provider unavailable at submit time
def test_tc_cp_029_hash_saved_when_blockchain_unavailable(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    fake_chain.fail()

    result = submit_payment_transaction(
        db_session,
        payment.payment_id,
        tx_hash("a")
    )

    # The hash is not lost; it is checked later.
    assert result["status"] == "pending_confirmation"

    result = refresh_payment_status(db_session, payment.payment_id)
    assert result["status"] == "pending_confirmation"
    assert "temporarily unavailable" in result["message"]

    fake_chain.unavailable = False
    fake_chain.set(tx_hash("a"), CONFIRMED)

    result = refresh_payment_status(db_session, payment.payment_id)
    assert result["status"] == "confirmed"


# TC-CP-030: Transaction never appears on the blockchain
def test_tc_cp_030_dropped_transaction_rejected_after_timeout(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    submit_payment_transaction(db_session, payment.payment_id, tx_hash("a"))

    fake_chain.set(
        tx_hash("a"),
        blockchain_service.PENDING,
        "Transaction is not visible on Sepolia yet"
    )

    # Not visible, but submitted recently: still pending
    result = refresh_payment_status(db_session, payment.payment_id)
    assert result["status"] == "pending_confirmation"

    # Submitted 31 minutes ago
    transaction = transactions_of(db_session, payment)[0]
    transaction.created_at = datetime.now(timezone.utc) - timedelta(minutes=31)
    db_session.commit()

    result = refresh_payment_status(db_session, payment.payment_id)
    assert result["status"] == "awaiting_customer_approval"
    assert result["failure_reason"] == "Transaction was not found on Sepolia"


# TC-CP-032: Background check confirms payments without the browser
def test_tc_cp_032_background_check_confirms_pending_payments(
    db_session,
    session_factory,
    make_payment,
    fake_chain,
    monkeypatch
):
    payment = make_payment()
    submit_payment_transaction(db_session, payment.payment_id, tx_hash("a"))
    fake_chain.set(tx_hash("a"), CONFIRMED)

    monkeypatch.setattr(reconciler, "SessionLocal", session_factory)

    checked = reconciler.reconcile_once()

    assert checked == 1
    db_session.expire_all()
    assert db_session.get(type(payment), payment.id).status == "confirmed"


# --------------------------------------------------
# Manual status changes
# --------------------------------------------------

# TC-CP-017: Payment cannot be confirmed by hand
@pytest.mark.parametrize(
    "requested",
    ["confirmed", "pending_confirmation", "refunded"]
)
def test_tc_cp_017_manual_confirmation_rejected(
    db_session,
    make_payment,
    requested
):
    payment = make_payment()

    with pytest.raises(InvalidPaymentStatusTransitionError):
        update_payment_status(db_session, payment.payment_id, requested)

    db_session.refresh(payment)
    assert payment.status == "awaiting_customer_approval"


# TC-CP-018: Cancel a payment awaiting customer approval
def test_tc_cp_018_cancel_awaiting_payment(db_session, make_payment):
    payment = make_payment()

    result = update_payment_status(db_session, payment.payment_id, "failed")

    assert result.status == "failed"


# TC-CP-019: Final statuses cannot change
@pytest.mark.parametrize("status", ["confirmed", "refunded", "failed"])
def test_tc_cp_019_final_status_cannot_change(
    db_session,
    make_payment,
    status
):
    payment = make_payment(status=status)

    with pytest.raises(InvalidPaymentStatusTransitionError):
        update_payment_status(db_session, payment.payment_id, "failed")

    db_session.refresh(payment)
    assert payment.status == status


# TC-CP-033: A payment cannot be cancelled after the transaction was sent
def test_tc_cp_033_pending_payment_cannot_be_cancelled(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    submit_payment_transaction(db_session, payment.payment_id, tx_hash("a"))

    with pytest.raises(InvalidPaymentStatusTransitionError):
        update_payment_status(db_session, payment.payment_id, "failed")

    db_session.refresh(payment)
    assert payment.status == "pending_confirmation"


# Only pending payments are checked in the background
def test_pending_payment_ids_lists_only_pending(
    db_session,
    make_payment,
    fake_chain
):
    pending = make_payment()
    make_payment(status="confirmed")
    submit_payment_transaction(db_session, pending.payment_id, tx_hash("a"))

    assert payment_service.pending_payment_ids(db_session) == [
        pending.payment_id
    ]
