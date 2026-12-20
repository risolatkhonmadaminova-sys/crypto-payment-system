"""
Merchant refund lifecycle and concurrency on a real database.

The blockchain is replaced by FakeChain (see conftest.py).
Concurrency tests need PostgreSQL (TEST_DATABASE_URL); on SQLite they
are skipped because SQLite does not support row locks.

Covers test cases:
TC-MR-001, TC-MR-003, TC-MR-004, TC-MR-014, TC-MR-015,
TC-MR-017 … TC-MR-020
"""

import threading

import pytest

from app.blockchain import blockchain_service
from app.services.refund_service import (
    create_refund,
    prepare_refund,
    submit_refund_transaction,
    refresh_refund_status
)
from app.services.payment_service import submit_payment_transaction

from tests.conftest import TEST_DATABASE_URL, tx_hash


CONFIRMED = blockchain_service.CONFIRMED
REJECTED = blockchain_service.REJECTED

postgres_only = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="Concurrency tests need PostgreSQL (set TEST_DATABASE_URL)"
)


# TC-MR-001: Create refund for a confirmed payment
def test_tc_mr_001_create_refund(db_session, make_payment):
    payment = make_payment(status="confirmed")

    refund = create_refund(db_session, payment.payment_id)

    assert refund.status == "pending"
    assert refund.amount == payment.amount
    assert refund.to_address == payment.wallet_address


# TC-MR-003: Only confirmed payments can be refunded
@pytest.mark.parametrize(
    "status",
    ["awaiting_customer_approval", "pending_confirmation", "failed", "refunded"]
)
def test_tc_mr_003_refund_requires_confirmed_payment(
    db_session,
    make_payment,
    status
):
    payment = make_payment(status=status)

    with pytest.raises(ValueError, match="Only confirmed payments"):
        create_refund(db_session, payment.payment_id)


# TC-MR-004: Second refund for the same payment
def test_tc_mr_004_second_refund_rejected(db_session, make_payment):
    payment = make_payment(status="confirmed")
    create_refund(db_session, payment.payment_id)

    with pytest.raises(ValueError, match="Refund already exists"):
        create_refund(db_session, payment.payment_id)


# TC-MR-017: After the refund transaction is sent, a second
# transaction cannot be prepared ("Continue Refund" only checks status)
def test_tc_mr_017_no_second_refund_transaction_while_pending(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment(status="confirmed")
    create_refund(db_session, payment.payment_id)

    result = submit_refund_transaction(
        db_session,
        payment.payment_id,
        tx_hash("f")
    )
    assert result["status"] == "pending_confirmation"

    with pytest.raises(ValueError, match="already been sent"):
        prepare_refund(db_session, payment.payment_id)

    with pytest.raises(ValueError, match="already being confirmed"):
        submit_refund_transaction(
            db_session,
            payment.payment_id,
            tx_hash("9")
        )


# TC-MR-018 / TC-MR-015: Refund confirmed -> payment refunded
def test_tc_mr_018_refund_confirmation_marks_payment_refunded(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment(status="confirmed")
    create_refund(db_session, payment.payment_id)
    submit_refund_transaction(db_session, payment.payment_id, tx_hash("f"))

    fake_chain.set(tx_hash("f"), CONFIRMED)
    result = refresh_refund_status(db_session, payment.payment_id)

    assert result["status"] == "confirmed"
    assert result["payment_status"] == "refunded"

    db_session.refresh(payment)
    assert payment.status == "refunded"


# TC-MR-019: Rejected refund transaction
def test_tc_mr_019_rejected_refund_can_be_sent_again(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment(status="confirmed")
    create_refund(db_session, payment.payment_id)
    submit_refund_transaction(db_session, payment.payment_id, tx_hash("f"))

    fake_chain.set(tx_hash("f"), REJECTED, "Transaction failed on the blockchain")
    result = refresh_refund_status(db_session, payment.payment_id)

    assert result["status"] == "pending"
    assert result["transaction_hash"] is None
    assert result["failure_reason"] == "Transaction failed on the blockchain"
    assert result["payment_status"] == "confirmed"

    # The merchant may send a new refund transaction.
    fake_chain.set(tx_hash("7"), CONFIRMED)
    result = submit_refund_transaction(
        db_session,
        payment.payment_id,
        tx_hash("7")
    )

    assert result["status"] == "confirmed"
    assert result["payment_status"] == "refunded"


# TC-MR-014: Confirmed refund cannot be processed again
def test_tc_mr_014_confirmed_refund_cannot_be_processed(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment(status="confirmed")
    create_refund(db_session, payment.payment_id)
    fake_chain.set(tx_hash("f"), CONFIRMED)
    submit_refund_transaction(db_session, payment.payment_id, tx_hash("f"))

    with pytest.raises(ValueError, match="not awaiting processing"):
        prepare_refund(db_session, payment.payment_id)


# TC-MR-019: A payment transaction hash cannot be used as a refund
def test_tc_mr_019_payment_hash_cannot_be_reused_for_refund(
    db_session,
    make_payment,
    fake_chain
):
    payment = make_payment()
    fake_chain.set(tx_hash("1"), CONFIRMED)
    submit_payment_transaction(db_session, payment.payment_id, tx_hash("1"))

    create_refund(db_session, payment.payment_id)

    with pytest.raises(ValueError, match="already been used"):
        submit_refund_transaction(
            db_session,
            payment.payment_id,
            tx_hash("1")
        )


# --------------------------------------------------
# Concurrency (PostgreSQL)
# --------------------------------------------------

def run_in_parallel(function, count):
    """Run function(i) in `count` threads that start at the same moment."""

    barrier = threading.Barrier(count)
    results = [None] * count

    def worker(index):
        barrier.wait()
        try:
            results[index] = ("ok", function(index))
        except Exception as error:
            results[index] = ("error", error)

    threads = [
        threading.Thread(target=worker, args=(i,))
        for i in range(count)
    ]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    return results


# TC-MR-020: Concurrent refund requests create only one refund
@postgres_only
def test_tc_mr_020_concurrent_refunds_create_one_refund(
    session_factory,
    make_payment
):
    payment = make_payment(status="confirmed")

    def request_refund(_):
        session = session_factory()
        try:
            return create_refund(session, payment.payment_id).id
        finally:
            session.close()

    results = run_in_parallel(request_refund, 5)

    successes = [r for r in results if r[0] == "ok"]
    errors = [r for r in results if r[0] == "error"]

    assert len(successes) == 1
    assert len(errors) == 4
    assert all("Refund already exists" in str(e[1]) for e in errors)


# TC-CP-027 (concurrency): the same payment is submitted in parallel
# with different transactions; only one can be accepted
@postgres_only
def test_tc_cp_027_concurrent_submissions_accept_one_transaction(
    session_factory,
    make_payment,
    fake_chain
):
    payment = make_payment()

    def submit(index):
        session = session_factory()
        try:
            return submit_payment_transaction(
                session,
                payment.payment_id,
                tx_hash("abcde"[index])
            )
        finally:
            session.close()

    results = run_in_parallel(submit, 5)

    successes = [r for r in results if r[0] == "ok"]

    assert len(successes) == 1
    assert successes[0][1]["status"] == "pending_confirmation"
