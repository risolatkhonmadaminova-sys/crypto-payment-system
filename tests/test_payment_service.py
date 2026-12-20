

import pytest

from decimal import Decimal
from types import SimpleNamespace
from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.services.payment_service import (
    check_idempotency_payload,
    IdempotencyKeyConflictError,
    create_payment,
    CustomerNotFoundError,
    CustomerWalletNotLinkedError,
    get_merchant_payments
)

from app.schemas.payment import PaymentCreate

from app.db.models import (
    Payment,
    BlockchainTransaction,
    Refund
)


# Test 1: Same payment data
def test_idempotency_accepts_same_payment_data():

    existing_payment = SimpleNamespace(
        customer_id=1,
        order_id="ORDER-001",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    new_payment_data = SimpleNamespace(
        customer_id=1,
        order_id="ORDER-001",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    result = check_idempotency_payload(
        existing_payment,
        new_payment_data
    )

    assert result is existing_payment


# Test 2: Different payment amount
def test_idempotency_rejects_different_amount():

    existing_payment = SimpleNamespace(
        customer_id=1,
        order_id="ORDER-001",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    new_payment_data = SimpleNamespace(
        customer_id=1,
        order_id="ORDER-001",
        amount=Decimal("0.002"),
        currency="ETH"
    )

    with pytest.raises(IdempotencyKeyConflictError):
        check_idempotency_payload(
            existing_payment,
            new_payment_data
        )


# Test 3: Different order ID
def test_idempotency_rejects_different_order():

    existing_payment = SimpleNamespace(
        customer_id=1,
        order_id="ORDER-001",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    new_payment_data = SimpleNamespace(
        customer_id=1,
        order_id="ORDER-002",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    with pytest.raises(IdempotencyKeyConflictError):
        check_idempotency_payload(
            existing_payment,
            new_payment_data
        )

# Test 4: Successful payment creation
def test_create_payment_successfully():

    db = MagicMock()

    customer = SimpleNamespace(
        id=1,
        wallet_address="0x1234567890123456789012345678901234567890",
        wallet_verified_at=datetime.now(timezone.utc)
    )

    # First query: no existing payment
    # Second query: customer found
    db.scalar.side_effect = [None, customer]

    payment_data = PaymentCreate(
        customer_id=1,
        order_id="ORDER-TEST-001",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    result = create_payment(
        db,
        payment_data,
        "test-key-001"
    )

    assert result.customer_id == 1
    assert result.order_id == "ORDER-TEST-001"
    assert result.amount == Decimal("0.001")
    assert result.currency == "ETH"
    assert result.status == "awaiting_customer_approval"

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once()


# Test 5: Customer does not exist
def test_create_payment_customer_not_found():

    db = MagicMock()

    db.scalar.side_effect = [None, None]

    payment_data = PaymentCreate(
        customer_id=999,
        order_id="ORDER-TEST-002",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    with pytest.raises(CustomerNotFoundError):
        create_payment(
            db,
            payment_data,
            "test-key-002"
        )

    db.add.assert_not_called()
    db.commit.assert_not_called()


# Test 6: Customer has no linked wallet
def test_create_payment_without_wallet():

    db = MagicMock()

    customer = SimpleNamespace(
        id=1,
        wallet_address=None
    )

    db.scalar.side_effect = [None, customer]

    payment_data = PaymentCreate(
        customer_id=1,
        order_id="ORDER-TEST-003",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    with pytest.raises(CustomerWalletNotLinkedError):
        create_payment(
            db,
            payment_data,
            "test-key-003"
        )

    db.add.assert_not_called()
    db.commit.assert_not_called()


# Test 7: Existing idempotency key returns existing payment
def test_create_payment_returns_existing_payment():

    db = MagicMock()

    existing_payment = SimpleNamespace(
        payment_id="existing-payment-001",
        customer_id=1,
        order_id="ORDER-TEST-004",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    db.scalar.return_value = existing_payment

    payment_data = PaymentCreate(
        customer_id=1,
        order_id="ORDER-TEST-004",
        amount=Decimal("0.001"),
        currency="ETH"
    )

    result = create_payment(
        db,
        payment_data,
        "test-key-004"
    )

    assert result is existing_payment

    db.add.assert_not_called()
    db.commit.assert_not_called()


# Status transitions (manual confirmation, cancel, final statuses)
# are tested on a real database in tests/test_payment_flow.py.


# --------------------------------------------------
# Merchant Dashboard service tests
# --------------------------------------------------

def test_merchant_payments_empty_result():

    db = MagicMock()
    db.scalar.return_value = 0
    db.scalars.return_value.all.return_value = []

    result = get_merchant_payments(db)

    assert result == {
        "items": [],
        "total": 0,
        "skip": 0,
        "limit": 20
    }


def test_merchant_payment_can_be_refunded():

    db = MagicMock()

    payment = SimpleNamespace(
        payment_id="payment-merchant-001",
        customer_id=1,
        order_id="ORDER-001",
        amount=Decimal("0.001"),
        currency="ETH",
        wallet_address="0x1234567890123456789012345678901234567890",
        status="confirmed",
        created_at=datetime(2026, 11, 30, tzinfo=timezone.utc)
    )

    transaction = SimpleNamespace(
        payment_id=payment.payment_id,
        transaction_hash="0x" + "a" * 64,
        network="sepolia",
        id=1
    )

    db.scalar.return_value = 1
    db.scalars.return_value.all.side_effect = [
        [payment],
        [transaction],
        []
    ]

    result = get_merchant_payments(db)

    item = result["items"][0]

    assert item["payment_id"] == payment.payment_id
    assert item["transaction_hash"] == transaction.transaction_hash
    assert item["network"] == "sepolia"
    assert item["can_refund"] is True
    assert item["can_continue_refund"] is False


def test_merchant_payment_can_continue_pending_refund():

    db = MagicMock()

    payment = SimpleNamespace(
        payment_id="payment-merchant-002",
        customer_id=1,
        order_id="ORDER-002",
        amount=Decimal("0.001"),
        currency="ETH",
        wallet_address="0x1234567890123456789012345678901234567890",
        status="confirmed",
        created_at=datetime(2026, 11, 30, tzinfo=timezone.utc)
    )

    refund = SimpleNamespace(
        payment_id=payment.payment_id,
        status="pending",
        transaction_hash=None,
        created_at=datetime(2026, 11, 30, tzinfo=timezone.utc),
        id=1
    )

    db.scalar.return_value = 1
    db.scalars.return_value.all.side_effect = [
        [payment],
        [],
        [refund]
    ]

    result = get_merchant_payments(db)

    item = result["items"][0]

    assert item["refund_status"] == "pending"
    assert item["can_refund"] is False
    assert item["can_continue_refund"] is True
