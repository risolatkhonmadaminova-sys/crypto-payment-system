
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services import refund_service


MERCHANT_WALLET = refund_service.MERCHANT_WALLET_ADDRESS


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def confirmed_payment():
    return SimpleNamespace(
        payment_id="payment-123",
        amount=0.05,
        wallet_address="0x1234567890123456789012345678901234567890",
        status="confirmed"
    )


@pytest.fixture
def pending_refund():
    return SimpleNamespace(
        payment_id="payment-123",
        amount=0.05,
        from_address=MERCHANT_WALLET,
        to_address="0x1234567890123456789012345678901234567890",
        transaction_hash=None,
        status="pending"
    )


# CREATE REFUND

def test_create_refund_payment_not_found(db):
    db.scalar.return_value = None

    with pytest.raises(ValueError, match="Payment not found"):
        refund_service.create_refund(db, "payment-123")

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_refund_only_confirmed_payment(
    db,
    confirmed_payment
):
    confirmed_payment.status = "pending"
    db.scalar.return_value = confirmed_payment

    with pytest.raises(
        ValueError,
        match="Only confirmed payments can be refunded"
    ):
        refund_service.create_refund(db, "payment-123")

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_refund_already_exists(
    db,
    confirmed_payment
):
    existing_refund = SimpleNamespace(
        payment_id="payment-123"
    )

    db.scalar.side_effect = [
        confirmed_payment,
        existing_refund
    ]

    with pytest.raises(
        ValueError,
        match="Refund already exists"
    ):
        refund_service.create_refund(db, "payment-123")

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_refund_success(
    db,
    confirmed_payment
):
    db.scalar.side_effect = [
        confirmed_payment,
        None
    ]

    created_refunds = []

    def capture_refund(refund):
        created_refunds.append(refund)

    db.add.side_effect = capture_refund
    db.refresh.side_effect = lambda refund: None

    result = refund_service.create_refund(
        db,
        "payment-123"
    )

    assert result.payment_id == "payment-123"
    assert result.amount == confirmed_payment.amount
    assert result.from_address == MERCHANT_WALLET
    assert result.to_address == confirmed_payment.wallet_address
    assert result.status == "pending"

    assert len(created_refunds) == 1

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(result)


# PREPARE REFUND

def test_prepare_refund_not_found(db):
    db.scalar.return_value = None

    with pytest.raises(ValueError, match="Refund not found"):
        refund_service.prepare_refund(db, "payment-123")


def test_prepare_refund_not_pending(
    db,
    pending_refund
):
    pending_refund.status = "confirmed"
    db.scalar.return_value = pending_refund

    with pytest.raises(
        ValueError,
        match="not awaiting processing"
    ):
        refund_service.prepare_refund(db, "payment-123")


def test_prepare_refund_success(
    db,
    pending_refund,
    monkeypatch
):
    db.scalar.return_value = pending_refund

    transaction_data = {
        "from": MERCHANT_WALLET,
        "to": pending_refund.to_address,
        "value_wei": 50000000000000000,
        "chain_id": 11155111,
        "estimated_gas": 21000,
        "estimated_gas_fee_wei": 100000000000000
    }

    prepare_mock = MagicMock(
        return_value=transaction_data
    )

    monkeypatch.setattr(
        refund_service,
        "prepare_refund_transaction",
        prepare_mock
    )

    result = refund_service.prepare_refund(
        db,
        "payment-123"
    )

    assert result["payment_id"] == "payment-123"
    assert result["from"] == MERCHANT_WALLET
    assert result["to"] == pending_refund.to_address
    assert result["value_wei"] == 50000000000000000
    assert result["chain_id"] == 11155111
    assert result["status"] == "awaiting_merchant_approval"
    assert result["network"] == "sepolia"

    prepare_mock.assert_called_once_with(
        recipient_address=pending_refund.to_address,
        amount_eth=pending_refund.amount
    )


# SAVE REFUND TRANSACTION

def test_save_refund_not_found(db):
    db.scalar.return_value = None

    with pytest.raises(ValueError, match="Refund not found"):
        refund_service.save_refund_transaction(
            db,
            "payment-123",
            "0x" + "a" * 64
        )

    db.commit.assert_not_called()


def test_save_refund_not_pending(
    db,
    pending_refund
):
    pending_refund.status = "confirmed"
    db.scalar.return_value = pending_refund

    with pytest.raises(
        ValueError,
        match="not awaiting processing"
    ):
        refund_service.save_refund_transaction(
            db,
            "payment-123",
            "0x" + "a" * 64
        )

    db.commit.assert_not_called()


def test_save_refund_payment_not_found(
    db,
    pending_refund
):
    db.scalar.side_effect = [
        pending_refund,
        None
    ]

    with pytest.raises(ValueError, match="Payment not found"):
        refund_service.save_refund_transaction(
            db,
            "payment-123",
            "0x" + "a" * 64
        )

    db.commit.assert_not_called()


def test_save_refund_verification_failure(
    db,
    pending_refund,
    confirmed_payment,
    monkeypatch
):
    db.scalar.side_effect = [
        pending_refund,
        confirmed_payment
    ]

    monkeypatch.setattr(
        refund_service,
        "verify_refund_transaction",
        MagicMock(side_effect=ValueError("Invalid refund transaction"))
    )

    with pytest.raises(
        ValueError,
        match="Invalid refund transaction"
    ):
        refund_service.save_refund_transaction(
            db,
            "payment-123",
            "0x" + "a" * 64
        )

    assert pending_refund.status == "pending"
    assert confirmed_payment.status == "confirmed"
    db.commit.assert_not_called()


def test_save_refund_transaction_success(
    db,
    pending_refund,
    confirmed_payment,
    monkeypatch
):
    transaction_hash = "0x" + "a" * 64

    db.scalar.side_effect = [
        pending_refund,
        confirmed_payment
    ]

    verify_mock = MagicMock(
        return_value={
            "transaction_hash": transaction_hash
        }
    )

    monkeypatch.setattr(
        refund_service,
        "verify_refund_transaction",
        verify_mock
    )

    result = refund_service.save_refund_transaction(
        db,
        "payment-123",
        transaction_hash
    )

    assert result.transaction_hash == transaction_hash
    assert result.status == "confirmed"
    assert confirmed_payment.status == "refunded"

    verify_mock.assert_called_once_with(
        transaction_hash=transaction_hash,
        expected_sender=pending_refund.from_address,
        expected_recipient=pending_refund.to_address,
        expected_amount=pending_refund.amount
    )

    db.commit.assert_called_once()
    assert db.refresh.call_count == 2
